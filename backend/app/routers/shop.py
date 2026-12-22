"""Public demo storefront backed by the same commerce tables as analytics."""
from __future__ import annotations

import secrets
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.services.sql.db_utils import get_db_sync
from app.core.config import get_settings

router = APIRouter(prefix="/api/shop", tags=["演示商城"])


class CartItem(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=10)


class CheckoutIn(BaseModel):
    items: list[CartItem] = Field(min_length=1, max_length=20)


@router.get("/products")
def products():
    db = get_db_sync()
    try:
        rows = db.execute(text("SELECT product_id, product_name, category, unit_price FROM ds_ec_products ORDER BY product_id")).mappings().all()
        return {"items": [{**dict(row), "unit_price": float(row["unit_price"])} for row in rows]}
    finally:
        db.close()


@router.post("/checkout")
def checkout(payload: CheckoutIn):
    if not get_settings().shop_demo_checkout_enabled:
        raise HTTPException(403, "演示下单未启用；请在本地 backend/.env 设置 SHOP_DEMO_CHECKOUT_ENABLED=true")
    quantities = {}
    for item in payload.items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
        if quantities[item.product_id] > 10:
            raise HTTPException(422, "每种商品最多购买 10 件")
    db = get_db_sync()
    try:
        ids = list(quantities)
        placeholders = ",".join(f":p{i}" for i in range(len(ids)))
        rows = db.execute(text(f"SELECT product_id, unit_price FROM ds_ec_products WHERE product_id IN ({placeholders})"), {f"p{i}": value for i, value in enumerate(ids)}).mappings().all()
        prices = {int(row["product_id"]): Decimal(str(row["unit_price"])) for row in rows}
        if len(prices) != len(ids):
            raise HTTPException(422, "购物车中有商品已下架，请刷新后重试")
        total = sum((prices[pid] * qty for pid, qty in quantities.items()), Decimal("0"))
        order_id = secrets.randbits(52)
        customer_id = secrets.randbits(52)
        db.execute(text("INSERT INTO ds_ec_orders (order_id, user_id, order_date, status, paid_amount) VALUES (:id, :user, :day, 'paid', :amount)"), {"id": order_id, "user": customer_id, "day": date.today(), "amount": total})
        for product_id, quantity in quantities.items():
            db.execute(text("INSERT INTO ds_ec_order_items (order_id, product_id, quantity, line_amount) VALUES (:order_id, :product_id, :quantity, :amount)"), {"order_id": order_id, "product_id": product_id, "quantity": quantity, "amount": prices[product_id] * quantity})
        db.commit()
        return {"order_id": order_id, "total": float(total), "status": "paid", "demo_payment": True}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
