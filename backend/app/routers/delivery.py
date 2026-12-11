from fastapi import APIRouter, HTTPException
from app.database import get_conn
from app.models import DeliveryUpdate

router = APIRouter()

@router.patch("/order")
def update_delivery(delivery: DeliveryUpdate):
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM orders WHERE id = ?", (delivery.order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found")
        values = [delivery.status]
        sql = "UPDATE orders SET status = ?"
        if delivery.assigned_to is not None:
            sql += ", assigned_to = ?"
            values.append(delivery.assigned_to)
        if delivery.status == "delivered":
            from datetime import datetime
            sql += ", delivered_at = ?"
            values.append(datetime.utcnow().isoformat())
        sql += " WHERE id = ?"
        values.append(delivery.order_id)
        conn.execute(sql, values)
        conn.commit()
    return {"message": f"delivery status updated to {delivery.status}"}

@router.get("/orders")
def list_delivery_orders(status: str = None):
    with get_conn() as conn:
        if status:
            rows = conn.execute("SELECT * FROM orders WHERE status = ? ORDER BY created_at ASC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders WHERE status IN ('paid','preparing','out_for_delivery') ORDER BY created_at ASC").fetchall()
    return [dict(r) for r in rows]
