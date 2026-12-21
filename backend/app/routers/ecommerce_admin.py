"""电商演示数据后台管理接口。写操作需要管理员口令。"""
from __future__ import annotations

import secrets
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.core.config import get_settings
from app.services.sql.db_utils import get_db_sync

router = APIRouter(prefix="/api/ecommerce/admin", tags=["电商后台管理"])


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    expected = get_settings().ecommerce_admin_token
    if not expected:
        raise HTTPException(status_code=503, detail="尚未配置 ECOMMERCE_ADMIN_TOKEN")
    if not x_admin_token or not secrets.compare_digest(x_admin_token, expected):
        raise HTTPException(status_code=401, detail="管理员口令错误")


class ProductIn(BaseModel):
    product_name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=50)
    unit_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class OrderStatusIn(BaseModel):
    status: str = Field(pattern="^(paid|refunded|cancelled)$")


@router.get("/products", dependencies=[Depends(require_admin)])
def list_products(page: int = 1, page_size: int = 20):
    page, page_size = max(1, page), min(100, max(1, page_size))
    db = get_db_sync()
    try:
        total = int(db.execute(text("SELECT COUNT(*) FROM ds_ec_products")).scalar() or 0)
        rows = db.execute(text(
            "SELECT product_id, product_name, category, unit_price "
            "FROM ds_ec_products ORDER BY product_id LIMIT :limit OFFSET :offset"
        ), {"limit": page_size, "offset": (page - 1) * page_size}).mappings().all()
        return {"total": total, "items": [dict(r) for r in rows]}
    finally:
        db.close()


@router.post("/products", dependencies=[Depends(require_admin)])
def create_product(payload: ProductIn):
    db = get_db_sync()
    try:
        product_id = int(db.execute(text(
            "SELECT COALESCE(MAX(product_id), 0) + 1 FROM ds_ec_products"
        )).scalar())
        db.execute(text(
            "INSERT INTO ds_ec_products (product_id, product_name, category, unit_price) "
            "VALUES (:id, :name, :category, :price)"
        ), {"id": product_id, "name": payload.product_name.strip(),
            "category": payload.category.strip(), "price": payload.unit_price})
        db.commit()
        return {"product_id": product_id}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@router.put("/products/{product_id}", dependencies=[Depends(require_admin)])
def update_product(product_id: int, payload: ProductIn):
    db = get_db_sync()
    try:
        result = db.execute(text(
            "UPDATE ds_ec_products SET product_name = :name, category = :category, "
            "unit_price = :price WHERE product_id = :id"
        ), {"id": product_id, "name": payload.product_name.strip(),
            "category": payload.category.strip(), "price": payload.unit_price})
        if not result.rowcount:
            db.rollback()
            raise HTTPException(status_code=404, detail="商品不存在")
        db.commit()
        return {"product_id": product_id}
    finally:
        db.close()


@router.delete("/products/{product_id}", dependencies=[Depends(require_admin)])
def delete_product(product_id: int):
    db = get_db_sync()
    try:
        used = db.execute(text(
            "SELECT 1 FROM ds_ec_order_items WHERE product_id = :id LIMIT 1"
        ), {"id": product_id}).fetchone()
        if used:
            raise HTTPException(status_code=409, detail="商品已有订单明细，不能删除")
        result = db.execute(text(
            "DELETE FROM ds_ec_products WHERE product_id = :id"
        ), {"id": product_id})
        if not result.rowcount:
            db.rollback()
            raise HTTPException(status_code=404, detail="商品不存在")
        db.commit()
        return {"deleted": True}
    finally:
        db.close()


@router.get("/orders", dependencies=[Depends(require_admin)])
def list_orders(page: int = 1, page_size: int = 20):
    page, page_size = max(1, page), min(100, max(1, page_size))
    db = get_db_sync()
    try:
        total = int(db.execute(text("SELECT COUNT(*) FROM ds_ec_orders")).scalar() or 0)
        rows = db.execute(text(
            "SELECT order_id, user_id, order_date, status, paid_amount "
            "FROM ds_ec_orders ORDER BY order_id DESC LIMIT :limit OFFSET :offset"
        ), {"limit": page_size, "offset": (page - 1) * page_size}).mappings().all()
        return {"total": total, "items": [dict(r) for r in rows]}
    finally:
        db.close()


@router.patch("/orders/{order_id}/status", dependencies=[Depends(require_admin)])
def update_order_status(order_id: int, payload: OrderStatusIn):
    db = get_db_sync()
    try:
        result = db.execute(text(
            "UPDATE ds_ec_orders SET status = :status WHERE order_id = :id"
        ), {"id": order_id, "status": payload.status})
        if not result.rowcount:
            db.rollback()
            raise HTTPException(status_code=404, detail="订单不存在")
        db.commit()
        return {"order_id": order_id, "status": payload.status}
    finally:
        db.close()
