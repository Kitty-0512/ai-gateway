"""运行电商 Text-to-SQL 评测。需要已启动的后端、MySQL 和有效模型密钥。"""
from __future__ import annotations

import json
import os
import time
import urllib.request
import http.cookiejar
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

from app.services.sql.db_utils import get_db_sync
from app.core.config import get_settings

BASE = os.getenv("EVAL_API_BASE", "http://127.0.0.1:8000")
CASES = json.loads((Path(__file__).parent / "ecommerce_cases.json").read_text(encoding="utf-8"))
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def normalize(rows):
    """比较结果内容，忽略行序及数值字段名，保留维度值。"""
    normalized = []
    for row in rows:
        values = []
        for value in row.values():
            if isinstance(value, (int, float, Decimal)):
                values.append(round(float(value), 2))
            else:
                values.append(str(value))
        normalized.append(tuple(sorted(map(str, values))))
    return sorted(normalized)


def request_json(path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if data is None else "POST",
    )
    with OPENER.open(req, timeout=120) as response:
        return json.load(response)


def main():
    settings = get_settings()
    role = "analyst" if settings.ecommerce_analyst_password else "admin"
    password = settings.ecommerce_analyst_password or settings.ecommerce_admin_token
    if not password:
        raise RuntimeError("请先在 backend/.env 配置登录密码")
    request_json("/api/auth/login", {"role": role, "password": password})
    datasets = request_json("/api/sql/ecommerce-datasets")
    ids = datasets["dataset_ids"]
    if len(ids) != 3:
        raise RuntimeError("电商数据集不完整")
    db = get_db_sync()
    records = []
    try:
        for case in CASES:
            expected = [dict(r) for r in db.execute(text(case["reference_sql"])).mappings().all()]
            started = time.perf_counter()
            try:
                output = request_json("/api/sql/query", {
                    "question": case["question"], "dataset_ids": ids,
                })
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                actual = output.get("result") or []
                success = bool(output.get("sql")) and isinstance(actual, list)
                correct = success and normalize(actual) == normalize(expected)
                records.append({
                    "question": case["question"], "style": case.get("style", "standard"), "execution_success": success,
                    "result_correct": correct, "elapsed_ms": elapsed_ms,
                    "generated_sql": output.get("sql"),
                })
            except Exception as exc:
                records.append({
                    "question": case["question"], "style": case.get("style", "standard"), "execution_success": False,
                    "result_correct": False, "error": str(exc),
                })
    finally:
        db.close()
    total = len(records)
    style_summary = {}
    for style in {x["style"] for x in records}:
        subset = [x for x in records if x["style"] == style]
        style_summary[style] = {
            "case_count": len(subset),
            "execution_success_rate": sum(x["execution_success"] for x in subset) / len(subset),
            "result_accuracy": sum(x["result_correct"] for x in subset) / len(subset),
        }
    summary = {
        "case_count": total,
        "execution_success_rate": sum(x["execution_success"] for x in records) / total,
        "result_accuracy": sum(x["result_correct"] for x in records) / total,
        "mean_latency_ms": round(sum(x.get("elapsed_ms", 0) for x in records) / total, 1),
        "by_style": style_summary,
        "results": records,
    }
    out = Path(__file__).parent / "ecommerce_results.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"},
                     ensure_ascii=False, indent=2))
    print("明细已写入", out)


if __name__ == "__main__":
    main()
