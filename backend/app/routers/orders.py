from fastapi import APIRouter, HTTPException
from app.database import get_conn
from app.models import OrderCreate, OrderOut, OrderItemOut
from app.services.upi import generate_upi_qr, generate_qr_code_url
from app.routers.users import require_age_verified

router = APIRouter()

UPI_ID = "cigerrate@upi"

@router.post("", response_model=OrderOut)
def create_order(order: OrderCreate, user_id: int):
    require_age_verified(user_id)
    with get_conn() as conn:
        total = 0
        for item in order.items:
            product = conn.execute("SELECT * FROM products WHERE id = ?", (item.product_id,)).fetchone()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
            if product["stock_qty"] < item.qty:
                raise HTTPException(status_code=400, detail=f"Insufficient stock for {product['brand']}")
            total += product["price_cents"] * item.qty

        cur = conn.execute(
            "INSERT INTO orders (user_id, total_cents, payment_mode, delivery_address, qr_url) VALUES (?, ?, ?, ?, ?)",
            (user_id, total, order.payment_mode, order.delivery_address, None),
        )
        order_id = cur.lastrowid

        for item in order.items:
            product = conn.execute("SELECT price_cents FROM products WHERE id = ?", (item.product_id,)).fetchone()
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, qty, unit_price_cents) VALUES (?, ?, ?, ?)",
                (order_id, item.product_id, item.qty, product["price_cents"]),
            )
            conn.execute("UPDATE products SET stock_qty = stock_qty - ? WHERE id = ?", (item.qty, item.product_id))

        qr_url = None
        if order.payment_mode == "upi":
            upi_url = generate_upi_qr(UPI_ID, total, order_id)
            qr_url = generate_qr_code_url(upi_url)
            conn.execute("UPDATE orders SET qr_url = ? WHERE id = ?", (qr_url, order_id))

        conn.commit()

        rows = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        items = [OrderItemOut(**dict(r)) for r in rows]
        order_row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()

    return OrderOut(**dict(order_row), items=items)

@router.get("", response_model=list[OrderOut])
def list_orders(user_id: int = None):
    with get_conn() as conn:
        if user_id:
            rows = conn.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
    result = []
    for row in rows:
        oid = row["id"]
        items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (oid,)).fetchall()
        result.append(OrderOut(**dict(row), items=[OrderItemOut(**dict(i)) for i in items]))
    return result

@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")
    items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
    return OrderOut(**dict(row), items=[OrderItemOut(**dict(i)) for i in items])

@router.patch("/{order_id}/status")
def update_order_status(order_id: int, status: str):
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found")
        delivered_at = None
        if status == "delivered":
            from datetime import datetime
            delivered_at = datetime.utcnow().isoformat()
        conn.execute("UPDATE orders SET status = ?, delivered_at = ? WHERE id = ?", (status, delivered_at, order_id))
        conn.commit()
    return {"message": f"status updated to {status}"}
