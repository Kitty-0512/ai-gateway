"""
Data Agent 智能问数与经营分析平台。

面向企业业务数据查询与应用运维排查的多工具智能分析平台。
统一入口 → Router → 一次性 Planner → Tool Registry(SQL/Log) → 单工具直返/多工具 Synthesizer → SSE。

合并两个子服务：
- SQL 数据分析（Text-to-SQL）：routers/sql_analyze.py
- 日志诊断（LogSense）：routers/log_diagnose.py

统一入口：POST /api/chat
    - 自动路由：文件后缀 → 日志格式特征 → 关键词 → LLM 分类 → 兜底
    - 也可手动指定 mode="sql"|"log" 跳过自动路由

MCP Server 暴露：通过 fastapi_mcp 把核心端点包装为 MCP 工具，
    供外部 AI Agent（Claude Desktop / etc.）直接调用。
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.orchestrator import run_stream
from app.core.router import resolve_tool
from app.core.session_store import store
from app.core.sse_utils import sse_event_generator
from app.routers import ecommerce_admin, ecommerce_overview, log_diagnose, sql_analyze, shop
from app.core.auth import router as auth_router, role_from_request, allowed

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"=== {settings.app_name} 启动 ===")
    logger.info(f"  LLM: {'已配置' if settings.llm_configured else '未配置'}")
    logger.info(f"  Model: {settings.openai_model}")
    if settings.mysql_host:
        logger.info(f"  MySQL: {settings.mysql_host}:{settings.mysql_port}/{settings.mysql_database}")

    # ── 自动建表（元数据表）──
    if settings.mysql_host and settings.mysql_password:
        try:
            from sqlalchemy import text
            from app.services.sql.db_utils import get_db_sync
            db = get_db_sync()
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS datasets (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    file_name VARCHAR(255) NOT NULL,
                    file_path VARCHAR(500) NOT NULL,
                    file_size BIGINT NOT NULL DEFAULT 0,
                    table_name VARCHAR(128) NOT NULL,
                    schema_json TEXT,
                    row_count INT NOT NULL DEFAULT 0,
                    file_type VARCHAR(20) NOT NULL,
                    uploaded_by INT NOT NULL DEFAULT 1,
                    status INT NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(200) NOT NULL DEFAULT '新对话',
                    user_id INT NOT NULL DEFAULT 1,
                    dataset_ids TEXT,
                    status INT NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS messages (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    conversation_id BIGINT NOT NULL,
                    role VARCHAR(50) NOT NULL,
                    content TEXT NOT NULL,
                    sql_generated TEXT,
                    sql_result TEXT,
                    chart_config TEXT,
                    chart_type VARCHAR(50),
                    token_usage INT NOT NULL DEFAULT 0,
                    status INT NOT NULL DEFAULT 1,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS app_sessions (
                    session_id VARCHAR(32) PRIMARY KEY,
                    mode VARCHAR(20) NOT NULL,
                    created_at VARCHAR(40) NOT NULL,
                    meta_json TEXT NOT NULL
                )
            """))
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS app_session_messages (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    session_id VARCHAR(32) NOT NULL,
                    role VARCHAR(20) NOT NULL,
                    content LONGTEXT NOT NULL,
                    created_at VARCHAR(40) NOT NULL,
                    INDEX idx_session_message (session_id, id)
                )
            """))
            db.commit()
            db.close()
            logger.info("  元数据表: ✅ 已就绪 (datasets, conversations, messages)")

            # 内置电商合成数据集（商品、订单、订单明细）
            try:
                from app.services.sql.seed_ecommerce_data import ensure_ecommerce_builtin_datasets
                ecommerce_ids = ensure_ecommerce_builtin_datasets()
                if ecommerce_ids:
                    logger.info("  内置电商数据集: ✅ dataset_ids=%s", ecommerce_ids)
            except Exception as seed_exc:
                logger.warning("  内置电商数据集: ⚠️ %s", seed_exc)

            # 内置 SEO 演示数据集（Site 流量 + 关键词排名）
            try:
                from app.services.sql.seed_seo_data import ensure_seo_builtin_datasets

                seo_ids = ensure_seo_builtin_datasets()
                if seo_ids:
                    logger.info("  内置 SEO 数据集: ✅ dataset_ids=%s", seo_ids)
            except Exception as seed_exc:
                logger.warning("  内置 SEO 数据集: ⚠️ %s", seed_exc)
        except Exception as e:
            logger.warning("  元数据表: ⚠️ 建表失败 — %s", e)

    # ── MCP Server 健康检查 ──
    try:
        from app.core.mcp_client import get_mcp_client
        mcp = get_mcp_client()
        if mcp.is_available:
            status = mcp.health_check()
            if status["ok"]:
                logger.info(
                    "  MCP Server (MySQL): ✅ 可用 (%d 工具, %dms): %s",
                    len(status["tools"]), status["latency_ms"], status["tools"],
                )
            else:
                logger.warning(
                    "  MCP Server (MySQL): ⚠️ 不可用 — %s",
                    status.get("error", "未知错误"),
                )
        else:
            logger.info("  MCP Server (MySQL): ⊘ 已禁用或 SDK 未安装")
    except Exception as e:
        logger.warning("  MCP Server (MySQL): ⚠️ 健康检查异常 — %s", e)

    # ── Filesystem MCP Server 健康检查 ──
    try:
        from app.core.fs_mcp_client import get_fs_mcp_client
        fs = get_fs_mcp_client()
        if fs.is_available:
            fs_status = fs.health_check()
            if fs_status["ok"]:
                logger.info(
                    "  MCP Server (Filesystem): ✅ 可用 (%dms), 沙箱: %s",
                    fs_status["latency_ms"], settings.fs_sandbox_root,
                )
            else:
                logger.warning(
                    "  MCP Server (Filesystem): ⚠️ 不可用 — %s",
                    fs_status.get("error", "未知错误"),
                )
        else:
            logger.info("  MCP Server (Filesystem): ⊘ 已禁用或 SDK 未安装")
    except Exception as e:
        logger.warning("  MCP Server (Filesystem): ⚠️ 健康检查异常 — %s", e)

    # ── 沙箱清理调度器 ──
    try:
        from app.core.sandbox import start_cleanup_scheduler
        start_cleanup_scheduler(interval_seconds=300)
        logger.info(
            "  沙箱清理: ✅ 已启动 (TTL %dmin, 目录: %s)",
            settings.fs_session_ttl_minutes, settings.fs_sandbox_root,
        )
    except Exception as e:
        logger.warning("  沙箱清理: ⚠️ 启动失败 — %s", e)

    yield

    # ── 关闭清理 ──
    try:
        from app.core.sandbox import stop_cleanup_scheduler
        stop_cleanup_scheduler()
    except Exception:
        pass
    logger.info(f"=== {settings.app_name} 关闭 ===")


app = FastAPI(
    title=settings.app_name,
    description="面向企业业务数据查询与应用运维排查的多工具智能分析平台（Text-to-SQL + 日志诊断，统一编排）",
    version="3.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and not (path.startswith("/api/auth/") or path.startswith("/api/health/") or path.startswith("/api/shop/")):
        role = role_from_request(request)
        if not role:
            return JSONResponse({"detail": "请先登录"}, status_code=401)
        if not allowed(role, path, request.method):
            return JSONResponse({"detail": "当前角色无权执行此操作"}, status_code=403)
        request.state.role = role
    return await call_next(request)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册子路由（保留专门的端点供直接调用）
app.include_router(auth_router)
app.include_router(shop.router)
app.include_router(sql_analyze.router)
app.include_router(ecommerce_admin.router)
app.include_router(ecommerce_overview.router)
app.include_router(log_diagnose.router)

# ═══ MCP Server 暴露（#7） ═══
_mcp_enabled = False
try:
    from fastapi_mcp import FastApiMCP

    _mcp_enabled = True
    mcp = FastApiMCP(
        app,
        name="Data Agent 智能问数与经营分析平台 MCP Server",
        description="Text-to-SQL 数据分析 + 日志诊断 统一网关",
        describe_all_responses=True,
        include_operations=[
            # SQL 分析
            "query_data_api_sql_query_post",
            "query_data_stream_api_sql_query_stream_post",
            "upload_file_api_sql_upload_post",
            # 日志诊断
            "health_api_log_health_get",
            "analyze_api_log_analyze_post",
            "analyze_stream_api_log_analyze_stream_post",
            "analyze_upload_api_log_upload_post",
            "export_report_api_log_report_post",
        ],
        headers=["Authorization", "X-Forwarded-For", "X-Real-IP"],
    )
    mcp._base_url = settings.mcp_base_url
    logger.info("MCP Server: fastapi_mcp 已加载, base_url=%s, %d 个工具", settings.mcp_base_url, 8)
except ImportError:
    logger.info("MCP Server: fastapi_mcp 未安装，跳过 MCP 暴露。安装: pip install fastapi-mcp")


# ---- 统一入口 ChatRequest ----

class ChatRequest(BaseModel):
    """统一聊天请求。mode 可选，不传则自动路由。"""
    mode: str | None = Field(None, description="手动指定模式: sql | log，留空则自动路由")
    session_id: str | None = None
    question: str | None = None
    content: str | None = None
    file_name: str | None = Field(None, description="附件文件名，用于辅助路由判断")
    dataset_ids: list[int] = []
    conversation_id: int | None = None
    history: list[dict] = []
    log_type: str | None = None
    extra_context: str | None = None


@app.post("/api/chat")
async def unified_chat(payload: ChatRequest):
    """
    统一聊天入口 — 自动路由版。

    mode 为可选字段：
    - mode="sql" 或 mode="log"  → 直接路由（跳过自动判断）
    - mode 留空                   → 自动路由：
        1. file_name 后缀 (.xlsx/.csv → sql, .log/.txt → log)
        2. content/question 内容匹配日志格式特征
        3. 关键词匹配
        4. LLM 轻量意图分类
        5. 兜底 → sql

    响应中 always 包含 routed_tool 字段，说明实际路由结果和原因。
    """
    body = payload.model_dump()

    # ---- 1. 决定路由目标 ----
    if body.get("mode"):
        # 手动指定：跳过自动检测
        tool = body["mode"].strip().lower()
        routing = None  # 标记为手动
    else:
        # 自动路由：取 question 或 content 作为文本，file_name 辅助判断
        user_text = body.get("question") or body.get("content") or ""
        routing = await resolve_tool(
            text=user_text,
            file_name=body.get("file_name"),
        )
        tool = routing.tool

    if tool not in ("sql", "log"):
        raise HTTPException(status_code=400, detail=f"不支持的模式: {tool}，可用: sql, log")

    # ---- 2. 构建路由信息（统一格式） ----
    if routing:
        # 自动路由
        routed_tool = {
            "tool": routing.tool,
            "reason": routing.reason,
            "confidence": routing.confidence,
        }
        if routing.file_name:
            routed_tool["file_name"] = routing.file_name
    else:
        # 手动指定
        routed_tool = {
            "tool": tool,
            "reason": "用户手动指定 mode",
            "confidence": "high",
        }

    # ---- 3. 会话管理 ----
    session_id = body.get("session_id")
    sess = store.get_or_create(session_id, tool)

    logger.info(f"路由决策: tool={tool}, reason={routed_tool['reason']}, session={sess['session_id']}")

    # ---- 4. 分发执行 ----
    if tool == "sql":
        if not body.get("question"):
            raise HTTPException(status_code=400, detail="SQL 模式需要提供 question 字段")
        if not body.get("dataset_ids"):
            raise HTTPException(status_code=400, detail="SQL 模式需要提供 dataset_ids 字段")

        store.append_message(sess["session_id"], "user", body["question"])
        result = sql_analyze.handle_sql_chat(body)
        store.append_message(sess["session_id"], "assistant", result.get("answer", ""))
        store.update(sess["session_id"], meta={"last_tool": "sql"})

        return {
            "session_id": sess["session_id"],
            "routed_tool": routed_tool,
            **result,
        }

    elif tool == "log":
        if not body.get("content"):
            raise HTTPException(status_code=400, detail="日志模式需要提供 content 字段")

        store.append_message(sess["session_id"], "user", body["content"][:500])
        result = await log_diagnose.handle_log_chat(body)
        store.append_message(
            sess["session_id"], "assistant",
            json.dumps(result.get("result", {}), ensure_ascii=False, default=str)[:1000],
        )
        store.update(sess["session_id"], meta={"last_tool": "log"})

        return {
            "session_id": sess["session_id"],
            "routed_tool": routed_tool,
            **result,
        }


@app.post("/api/chat/stream")
async def unified_chat_stream(payload: ChatRequest):
    """
    统一分析入口（SSE 流式）—— 编排层主流程。

    Router → Planner（一次性，≤3 步）→ Tool Registry（SQL/Log）
          → 单工具直接返回 / 多工具 Synthesizer → 统一 SSE。

    事件类型：routing / plan / stage / sql / tool_done / delta / trace / result / error
    """
    body = payload.model_dump()

    # 会话管理（沿用内存会话，先建/取会话）
    sess = store.get_or_create(body.get("session_id"), body.get("mode") or "sql")
    session_id = sess["session_id"]

    async def producer():
        user_text = body.get("question") or body.get("content") or ""
        if user_text:
            store.append_message(session_id, "user", str(user_text)[:12000])
        yield "session", {"session_id": session_id}
        async for event, data in run_stream(body):
            if event == "result" and isinstance(data, dict):
                answer = data.get("answer") or data.get("result") or ""
                if answer:
                    store.append_message(
                        session_id, "assistant",
                        answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False, default=str),
                    )
            yield event, data

    return StreamingResponse(
        sse_event_generator(producer()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---- 会话管理 ----

@app.get("/api/sessions")
async def list_sessions(mode: str | None = None):
    """列出所有会话。"""
    return {"sessions": store.list_sessions(mode)}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """获取会话详情。"""
    sess = store.get(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="会话不存在")
    return sess


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除会话。"""
    store.delete(session_id)
    return {"message": "已删除"}


# ---- 存活探针（无依赖，Render 健康检查用）----

@app.get("/api/health/live")
async def health_live():
    """存活探针：不依赖 DB / MCP / LLM，只返回 ok。"""
    return {"status": "ok"}


@app.get("/api/health/ready")
async def health_ready():
    """检查电商问数所需的 MySQL 与三张演示数据表。"""
    from sqlalchemy import text
    from app.services.sql.db_utils import get_db_sync

    try:
        db = get_db_sync()
        try:
            tables = ["ds_ec_products", "ds_ec_orders", "ds_ec_order_items"]
            counts = {name: int(db.execute(text(f"SELECT COUNT(*) FROM `{name}`")).scalar() or 0)
                      for name in tables}
        finally:
            db.close()
    except Exception as exc:
        logger.warning("电商服务未就绪: %s", exc)
        raise HTTPException(status_code=503, detail="电商数据库未就绪，请检查 MySQL 连接和数据表") from exc
    return {"status": "ready", "tables": counts}


# ---- 服务信息 & 异常处理 ----

@app.get("/api/info")
async def service_info():
    return {
        "service": settings.app_name,
        "version": "3.0.0",
        "tools": ["sql", "log"],
        "docs": "/docs",
        "unified_chat": "/api/chat",
        "endpoints": {
            "sql": [
                "/api/sql/query",
                "/api/sql/query/stream",
                "/api/sql/upload",
                "/api/sql/health",
            ],
            "log": [
                "/api/log/analyze",
                "/api/log/analyze/stream",
                "/api/log/upload",
                "/api/log/report",
                "/api/log/health",
            ],
        },
        "sessions": "/api/sessions",
    }


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    logger.warning(f"请求参数错误 [{request.method} {request.url.path}]: {exc}")
    return JSONResponse(status_code=400, content={"detail": str(exc), "code": "BAD_REQUEST"})


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.exception(f"服务内部错误 [{request.method} {request.url.path}]")
    return JSONResponse(status_code=500, content={"detail": "服务器内部错误", "code": "INTERNAL_ERROR"})


# ---- 前端托管（单服务部署）----
# 必须注册在所有 API 路由之后，否则通配路由会抢先匹配掉接口请求。

_static_dir = Path(settings.static_dir)

if _static_dir.is_dir():
    _static_root = _static_dir.resolve()
    _index_file = _static_root / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_frontend(full_path: str):
        """命中真实文件则直接返回，否则回退 index.html 交给前端路由处理。"""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="接口不存在")
        candidate = (_static_root / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(_static_root):
            return FileResponse(candidate)
        return FileResponse(_index_file)

    logger.info("前端静态资源: 已挂载 %s", _static_root)
else:
    @app.get("/")
    async def root():
        return await service_info()

    logger.info("前端静态资源: 未找到 %s，仅提供 API", _static_dir)
