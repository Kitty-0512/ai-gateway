# 电商智能数据查询系统（毕业设计改造分支）

本分支在原 Data Agent 项目中增加**电商订单问数演示**。前端为 Vue 3，后端为 FastAPI，MySQL 存储演示数据；通过现有 Text-to-SQL 链路查询电商商品、订单和订单明细，并展示表格、SQL 与图表。

**双视角演示：**打开 `/` 即进入公开商城前台（`/shop`），可浏览商品、加入购物车。仅在本地 `backend/.env` 设置 `SHOP_DEMO_CHECKOUT_ENABLED=true` 后允许提交演示订单；订单写入同一 MySQL 业务表，登录后的 `/dashboard` 经营概览、`/ecommerce-admin` 订单管理与 `/analysis` 问数均可读取。演示结算直接记为已支付，不接入真实支付、配送或用户账户。线上默认关闭演示下单。

启动 MySQL 后，后端首次启动会生成合成的电商演示数据。在「新建会话 → 数据分析」中选择「使用内置电商演示数据集」，即可尝试“最近 30 天每天的销售额趋势如何”“哪些商品销量最高”等问题。接口 `GET /api/sql/ecommerce-datasets` 返回三个数据集的 ID。具体数据库与模型环境变量仍按下文配置。

**启动前先配置 `backend/.env`：**从 `.env.example` 复制后，把 `MYSQL_USER`、`MYSQL_PASSWORD` 换成已在本机 MySQL 创建且对 `ai_analyzer` 有权限的真实账号。`your-mysql-password` 和 `sk-your-key-here` 都只是占位符。`/api/health/live` 只说明进程存活；访问 `/api/health/ready` 并看到 `status: ready`，才表示电商数据表可用。自然语言问数还需有效的 `OPENAI_API_KEY`。

**当前范围：**配置 MySQL 后，统一问数会话及消息会写入 `app_sessions` 和 `app_session_messages`，前端也在本机浏览器保存展示状态。登录后按角色开放页面和 API：管理员可管理商品和订单，分析员可查询，访客只读经营概览。模型使用外部大语言模型接口，未进行本地训练或微调。论文的模型正确率与响应时间须按下述评测脚本实测，不应预填结果。选题与改造说明见 [电商毕设改造方案](docs/ecommerce-thesis-plan.md)。

### 电商功能使用

1. 在 `backend/.env` 配置 MySQL、模型密钥和随机生成的 `ECOMMERCE_ADMIN_TOKEN`。可选填 `ECOMMERCE_ANALYST_PASSWORD` 与 `ECOMMERCE_VIEWER_PASSWORD` 启用分析员和访客登录；空密码对应角色不可登录。首次启动后端时创建电商演示数据。管理员登录使用现有 `ECOMMERCE_ADMIN_TOKEN`，不要把密码提交到 Git。
2. 打开 `http://localhost:3000/analysis`，新建数据分析会话并选择内置电商数据集；可查询销售额、订单数、商品销量等。
3. 打开 `http://localhost:3000/ecommerce-admin`，输入管理员口令后管理商品、查看订单并修改订单状态。已有订单明细的商品不能删除。

### 效果测试

先运行不依赖数据库与模型的参考查询测试：

```powershell
cd backend
.\\venv\\Scripts\\python.exe -m unittest discover -s tests -p test_ecommerce_dataset.py
```

启动 MySQL 与后端并配置有效模型密钥后，运行完整 Text-to-SQL 评测：

```powershell
cd backend
.\\venv\\Scripts\\python.exe -m eval.run_ecommerce_eval
```

脚本使用 `backend/eval/ecommerce_cases.json` 中的标准问法与口语化改写问题，对比模型查询结果与参考 SQL，输出总体及分组执行成功率、结果正确率和平均耗时，并写入 `backend/eval/ecommerce_results.json`。脚本会用 `backend/.env` 中配置的分析员或管理员密码登录；测试结果受模型、数据和运行环境影响，提交论文时应记录模型名称、运行日期、样本量及失败案例。

---

# Data Agent 智能问数与经营分析平台

面向业务人员的 Data Agent：用自然语言完成智能问数与经营分析。统一入口经意图路由与一次性规划（Planner）调度 Text-to-SQL / 日志诊断，结合 MCP、LLM 与 SSE 流式交互，输出可解释结论与执行轨迹。

**在线访问**：[https://ai-gateway-production-74c4.up.railway.app](https://ai-gateway-production-74c4.up.railway.app)



**技术栈**：FastAPI · LangChain · MCP SDK · Vue 3 · Element Plus · ECharts · MySQL

---

## 界面演示（全功能）

侧边栏四个入口：**数据概览 → 分析中心 → SQL 工作台 → 日志诊断**。

### 1. 数据概览（控制台）

首页统计分析任务 / 查询记录 / 诊断报告 / 数据集，并提供「新建分析」「日志诊断」「SQL 工作台」快捷入口。

![07 数据概览](docs/screenshots/07-dashboard.png)

### 2. 分析中心（空状态）

会话列表 + 主工作区。新建会话后可选择「数据分析」或「日志诊断」。

![08 分析中心](docs/screenshots/08-analysis-home.png)

### 3. 新建会话：上传数据或内置 SEO 数据集

数据分析模式支持上传 Excel / CSV，或一键加载**内置 SEO 演示数据集**（多站点 × 约 60 天流量 + 关键词排名），无需自备文件即可演示经营问数。

![08b 新建会话](docs/screenshots/08b-analysis-new-session.png)

### 4. 主 Demo：自然语言问数「最近30天SEO流量为什么下降？」

完整链路：提问 → Router / Planner 多步规划 → 生成 SQL → 数据表 / 图表 → **核心结论**（含部分失败步骤的诚实说明）。

**4.1 输入问题**

![01 提问](docs/screenshots/01-question.png)

**4.2 分析流程（执行轨迹）**

SSE 流式展示意图路由、一次性规划、工具步骤与耗时。

![02 分析流程](docs/screenshots/02-flow.png)

**4.3 生成 SQL**

![03 生成 SQL](docs/screenshots/03-sql.png)

**4.4 数据表结果**

![04 数据表](docs/screenshots/04-table.png)

**4.5 图表可视化**

![05 图表](docs/screenshots/05-chart.png)

**4.6 核心结论（经营解读）**

结论卡片置于表/图上方，综合多步结果给出业务判断，并对缺字段等失败步骤给出边界说明。

![06 核心结论](docs/screenshots/06-conclusion.png)

### 5. SQL 工作台

独立 SQL 编辑器：编写 / 格式化 / 复制 / 执行查询，结果区支持表格与导出。适合已熟悉表结构时的直接探查（自然语言问数仍推荐走「分析中心」）。

![09 SQL 输入](docs/screenshots/09-sql-workspace-input.png)

![09b SQL 结果区](docs/screenshots/09b-sql-workspace-result.png)

### 6. 日志诊断

上传 `.log` / `.txt` / `.out`，或直接粘贴错误日志；自动输出风险等级、严重度、异常类型、根因、关键证据与排查建议（LLM 结构化诊断）。

**6.1 粘贴日志并开始诊断**

![10 日志输入](docs/screenshots/10-log-diagnosis-input.png)

**6.2 诊断报告**

![10b 诊断报告](docs/screenshots/10b-log-diagnosis-result.png)

### 7. 应用壳层（品牌与导航）

全局侧栏品牌 **Data Agent / 智能问数与经营分析**，四模块导航与系统状态。

![11 应用壳层](docs/screenshots/11-app-shell.png)

截图索引见 [`docs/screenshots/README.md`](docs/screenshots/README.md)。

---

## 功能实现说明

| 功能 | 怎么用 | 实现要点 |
|------|--------|----------|
| 数据概览 | 首页查看统计与快捷入口 | `DashboardView` + Pinia 会话统计 |
| 分析中心问数 | 新建会话 → 上传 CSV/Excel 或内置 SEO → 自然语言提问 | Text-to-SQL + SSE Pipeline；结果 Tab：表 / 图 / SQL；可导出 |
| 执行轨迹 | 分析过程中右侧/流程区查看 | Router → Planner(≤3 步) → Tool →（多工具）Synthesizer |
| SQL 工作台 | 直接编写并执行 SQL | `SQLWorkspaceView` 经统一 chat 入口执行 |
| 日志诊断 | 上传或粘贴日志 → 开始诊断 | 解析 / 脱敏 / 严重度 / 根因报告；支持追问 |
| 内置 SEO 数据 | 新建会话勾选内置数据集 | 种子表 `ds_seo_site_traffic_daily` 等，滚动约 60 天 |

---

## 核心链路（统一编排）

```
用户问题
   ↓
统一入口 /api/chat/stream
   ↓
Intent Router（意图初判）
   ↓
One-shot Planner（一次性规划，≤3 步）
   ↓
Tool Registry ── SQL Tool / Log Tool（MCP 可选辅助）
   ↓
Tool Observations
   ↓
单工具 → 直接返回 ；多工具 → LLM Synthesizer 综合
   ↓
Execution Trace + SSE 流式响应
   ↓
Vue 分析控制台
```

### 技术特性

- **统一 SSE 入口** `POST /api/chat/stream`：事件含 `routing / plan / stage / sql / tool_done / delta / trace / result / error`
- **一次性 Planner（非 ReAct）**：最多 3 步；解析失败 fallback 到 Router 单工具，不无限循环
- **Tool Registry 解耦**：业务层只认工具名，执行层复用既有 SQL / Log pipeline
- **两层容错**：SQL 逻辑错由底层自愈（≤3 次）；编排层仅对基础设施失败重试（≤2 次）；多工具允许部分成功
- **可观测 Trace**：前端时间线展示每步工具状态与耗时

### 能力边界（刻意约束）

| 已有能力 | 本次编排层 | 明确不做 |
|---|---|---|
| Text-to-SQL / SQL 自愈 | Unified SSE + Router + Planner | Multi-Agent / ReAct Loop |
| 日志诊断 / 脱敏评分 | Tool Registry + Synthesizer | 无限 Planner / Model Router |
| MCP Client / Vue 控制台 | 轻量 Trace | Token Billing / 完整 OTel |

> 定位为「多工具统一智能分析平台」，而非模型网关（LiteLLM 类）。

---

## 目录结构

```
ai-gateway/
├── backend/                     FastAPI 后端
│   ├── app/
│   │   ├── main.py              统一 /api/chat 与 /api/chat/stream、MCP 暴露
│   │   ├── core/                编排：orchestrator / planner / synthesizer / trace / tools
│   │   ├── services/sql/        SQL 生成、校验、重试、SEO 种子数据
│   │   └── services/log/        日志解析、脱敏、诊断报告
│   ├── demo/                    示例日志与数据
│   └── .env.example
└── frontend/                    Vue 3 前端
    ├── src/views/               数据概览 / 分析中心 / SQL 工作台 / 日志诊断
    ├── src/components/          AppLayout、ExecutionTrace、NewSessionDialog
    └── vite.config.js           开发代理 /api → http://127.0.0.1:8000
```

---

## 本地运行

### 环境要求

- Python 3.10+
- Node.js 18+
- MySQL 8.0（SQL 问数需要；纯日志诊断可不配库）

### 后端

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env    # 填入 API Key 与 MySQL（如需）
uvicorn app.main:app --reload --port 8000
```

API 文档：`http://127.0.0.1:8000/docs`

### 前端

```bash
cd frontend
npm install
npm run dev
```

前端：`http://localhost:3000`。开发代理将 `/api` 转到 `http://127.0.0.1:8000`（见 `vite.config.js`）。

### 环境变量（`backend/.env`）

| 变量 | 说明 | 必填 |
|---|---|---|
| `OPENAI_API_KEY` | DeepSeek 或 OpenAI 兼容 Key | 是 |
| `OPENAI_BASE_URL` | 默认 `https://api.deepseek.com/v1` | 是 |
| `OPENAI_MODEL` | 默认 `deepseek-chat` | 是 |
| `MYSQL_*` | 数据库连接（SQL 模式） | 否 |
| `MYSQL_SSL_ENABLED` | 托管库强制 TLS 时设 `true` | 否 |
| `CORS_ORIGINS` | 允许的前端来源 | 是 |
| `LLM_FALLBACK_MOCK` | LLM 不可用时规则模板回退 | 否 |

---

## 部署

单服务 Docker：多阶段构建前端进 `static/`，由 FastAPI 同源托管（利于 SSE）。

```bash
docker build -t ai-gateway .
docker run -p 7860:7860 -e OPENAI_API_KEY=sk-xxx ai-gateway
```

SQL 模式可用 [TiDB Cloud](https://tidbcloud.com/) 等免费 MySQL 兼容库，并设置 `MYSQL_SSL_ENABLED=true`。

---

## 评测与失败案例

产品迭代中保留了部分已知失败（如校验器误伤 SQL 函数、跨表关键词、拒答边界），详见：

- [`eval/evaluation_results.md`](eval/evaluation_results.md)
- [`eval/metrics_summary.md`](eval/metrics_summary.md)
- [`docs/failure_cases.md`](docs/failure_cases.md)

---

## 许可证

MIT License
