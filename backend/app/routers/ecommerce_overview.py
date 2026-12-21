"""电商经营概览：指标由 MySQL 实时聚合，口径与问数语义层一致。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.services.sql.db_utils import get_db_sync

router = APIRouter(prefix="/api/ecommerce", tags=["电商经营分析"])


@router.get("/overview")
def ecommerce_overview():
    db = get_db_sync()
    try:
        kpi = db.execute(text("""
            SELECT COUNT(*) AS all_orders,
                   SUM(status = 'paid') AS paid_orders,
                   SUM(status = 'refunded') AS refunded_orders,
                   COALESCE(SUM(CASE WHEN status = 'paid' THEN paid_amount ELSE 0 END), 0) AS sales_amount,
                   COUNT(DISTINCT CASE WHEN status = 'paid' THEN user_id END) AS paying_users
            FROM ds_ec_orders
        """)).mappings().one()
        trend = db.execute(text("""
            SELECT order_date AS day,
                   ROUND(SUM(paid_amount), 2) AS sales_amount,
                   COUNT(*) AS order_count
            FROM ds_ec_orders
            WHERE status = 'paid' AND order_date >= CURDATE() - INTERVAL 29 DAY
            GROUP BY order_date ORDER BY order_date
        """)).mappings().all()
        categories = db.execute(text("""
            SELECT p.category,
                   ROUND(SUM(i.line_amount), 2) AS sales_amount,
                   SUM(i.quantity) AS units_sold
            FROM ds_ec_order_items i
            JOIN ds_ec_orders o ON o.order_id = i.order_id
            JOIN ds_ec_products p ON p.product_id = i.product_id
            WHERE o.status = 'paid'
            GROUP BY p.category ORDER BY sales_amount DESC
        """)).mappings().all()
        paid = int(kpi["paid_orders"] or 0)
        refunded = int(kpi["refunded_orders"] or 0)
        return {
            "kpi": {
                "sales_amount": float(kpi["sales_amount"]),
                "paid_orders": paid,
                "paying_users": int(kpi["paying_users"] or 0),
                "avg_order_value": round(float(kpi["sales_amount"]) / paid, 2) if paid else 0,
                "refund_rate": round(refunded / (paid + refunded) * 100, 2) if paid + refunded else 0,
                "all_orders": int(kpi["all_orders"] or 0),
            },
            "trend": [{"day": str(row["day"]), "sales_amount": float(row["sales_amount"]),
                       "order_count": int(row["order_count"])} for row in trend],
            "categories": [{"category": row["category"], "sales_amount": float(row["sales_amount"]),
                            "units_sold": int(row["units_sold"])} for row in categories],
            "metric_note": "销售额、订单数和客单价仅统计已支付订单；退款率=已退款订单数/(已支付+已退款订单数)。",
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail="电商经营数据暂不可用") from exc
    finally:
        db.close()
