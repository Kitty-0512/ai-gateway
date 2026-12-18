"""电商内置演示数据：商品、订单和订单明细。数据为合成数据。"""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy import text

from app.services.sql.db_utils import get_db_sync
from app.services.sql.seed_seo_data import _create_and_fill_table

logger = logging.getLogger(__name__)

BUILTIN_ECOMMERCE_DATASETS = {
    "products": {
        "file_name": "__builtin__:ecommerce_products",
        "table_name": "ds_ec_products",
        "display_name": "电商商品（内置）",
        "schema": [
            {"name": "product_id", "type": "BIGINT", "comment": "商品编号"},
            {"name": "product_name", "type": "VARCHAR(100)", "comment": "商品名称"},
            {"name": "category", "type": "VARCHAR(50)", "comment": "商品类目"},
            {"name": "unit_price", "type": "DECIMAL(10,2)", "comment": "商品标价"},
        ],
    },
    "orders": {
        "file_name": "__builtin__:ecommerce_orders",
        "table_name": "ds_ec_orders",
        "display_name": "电商订单（内置）",
        "schema": [
            {"name": "order_id", "type": "BIGINT", "comment": "订单编号"},
            {"name": "user_id", "type": "BIGINT", "comment": "用户编号（合成）"},
            {"name": "order_date", "type": "DATE", "comment": "下单日期"},
            {"name": "status", "type": "VARCHAR(20)", "comment": "订单状态：paid/refunded/cancelled"},
            {"name": "paid_amount", "type": "DECIMAL(10,2)", "comment": "订单实付金额；退款订单不计入销售额"},
        ],
    },
    "order_items": {
        "file_name": "__builtin__:ecommerce_order_items",
        "table_name": "ds_ec_order_items",
        "display_name": "电商订单明细（内置）",
        "schema": [
            {"name": "order_id", "type": "BIGINT", "comment": "关联 ds_ec_orders.order_id"},
            {"name": "product_id", "type": "BIGINT", "comment": "关联 ds_ec_products.product_id"},
            {"name": "quantity", "type": "BIGINT", "comment": "购买数量"},
            {"name": "line_amount", "type": "DECIMAL(10,2)", "comment": "明细实付金额"},
        ],
    },
}


def _frames() -> dict[str, pd.DataFrame]:
    products = [
        {"product_id": i, "product_name": name, "category": cat, "unit_price": price}
        for i, (name, cat, price) in enumerate([
            ("无线耳机", "数码", 199), ("蓝牙音箱", "数码", 299),
            ("保温杯", "家居", 89), ("台灯", "家居", 159),
            ("运动水壶", "运动", 69), ("瑜伽垫", "运动", 129),
        ], start=1)
    ]
    orders, items = [], []
    for n in range(1, 181):
        product = products[(n * 7) % len(products)]
        quantity = n % 3 + 1
        amount = product["unit_price"] * quantity
        status = "refunded" if n % 17 == 0 else ("cancelled" if n % 23 == 0 else "paid")
        orders.append({
            "order_id": n, "user_id": n % 42 + 1,
            "order_date": date.today() - timedelta(days=180 - n),
            "status": status, "paid_amount": amount if status != "cancelled" else 0,
        })
        items.append({
            "order_id": n, "product_id": product["product_id"],
            "quantity": quantity, "line_amount": amount if status != "cancelled" else 0,
        })
    return {
        "products": pd.DataFrame(products),
        "orders": pd.DataFrame(orders),
        "order_items": pd.DataFrame(items),
    }


def get_ecommerce_dataset_ids() -> list[int]:
    db = get_db_sync()
    try:
        rows = db.execute(text(
            "SELECT id, file_name FROM datasets WHERE file_name IN "
            "('__builtin__:ecommerce_products','__builtin__:ecommerce_orders',"
            "'__builtin__:ecommerce_order_items') AND status = 1"
        )).fetchall()
        by_name = {row[1]: int(row[0]) for row in rows}
        return [by_name[s["file_name"]] for s in BUILTIN_ECOMMERCE_DATASETS.values()
                if s["file_name"] in by_name]
    finally:
        db.close()


def ensure_ecommerce_builtin_datasets() -> list[int]:
    """首次启动时创建合成数据；后续启动保留已有数据。"""
    db = get_db_sync()
    try:
        frames = _frames()
        ids = []
        for key, spec in BUILTIN_ECOMMERCE_DATASETS.items():
            existing = db.execute(text(
                "SELECT id FROM datasets WHERE file_name = :name AND status = 1 LIMIT 1"
            ), {"name": spec["file_name"]}).fetchone()
            if existing:
                ids.append(int(existing[0]))
                continue
            count = _create_and_fill_table(db, spec["table_name"], spec["schema"], frames[key])
            db.execute(text("""
                INSERT INTO datasets
                (file_name, file_path, file_size, table_name, schema_json,
                 row_count, file_type, uploaded_by, status)
                VALUES (:file_name, '', 0, :table_name, :schema_json,
                        :row_count, 'builtin', 1, 1)
            """), {
                "file_name": spec["file_name"], "table_name": spec["table_name"],
                "schema_json": json.dumps(spec["schema"], ensure_ascii=False),
                "row_count": count,
            })
            db.commit()
            ids.append(int(db.execute(text("SELECT LAST_INSERT_ID()")).scalar()))
        return ids
    except Exception as exc:
        db.rollback()
        logger.warning("电商演示数据初始化失败: %s", exc)
        return []
    finally:
        db.close()
