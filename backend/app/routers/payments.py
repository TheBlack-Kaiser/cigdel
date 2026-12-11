from fastapi import APIRouter, HTTPException
from app.database import get_conn
from app.models import PaymentVerify

router = APIRouter()

@router.post("/verify")
def verify_payment(payment: PaymentVerify):
    with get_conn() as conn:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (payment.order_id,)).fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        if order["status"] == "paid":
            return {"message": "already paid", "order_id": payment.order_id}
        conn.execute(
            "INSERT INTO payments (order_id, amount_cents, upi_ref, status) VALUES (?, ?, ?, 'success')",
            (payment.order_id, order["total_cents"], payment.upi_ref),
        )
        conn.execute("UPDATE orders SET status = 'paid' WHERE id = ?", (payment.order_id,))
        conn.commit()
    return {"message": "payment verified", "order_id": payment.order_id, "status": "paid"}

@router.get("/{order_id}")
def get_payment(order_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM payments WHERE order_id = ? ORDER BY created_at DESC LIMIT 1", (order_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    return dict(row)
