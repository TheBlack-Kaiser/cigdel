import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.entities import Order, User
from app.models import DeliveryOtpVerify, OrderOut
from app.security import require_roles
from app.services.firebase import publish_order_update
from app.services.otp import generate_otp, hash_otp, otp_matches, send_otp_sms

router = APIRouter()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@router.get("/orders", response_model=list[OrderOut])
def list_open_orders(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    query = query.where(
        (Order.status.in_(("paid", "preparing", "out_for_delivery")))
        | ((Order.status == "pending") & (Order.payment_mode == "cod"))
    )
    return db.scalars(query).all()


@router.post("/orders/{order_id}/delivery-otp")
def start_admin_delivery(
    order_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.customer))
        .where(Order.id == order_id)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    ready_for_delivery = order.status in {"paid", "preparing", "out_for_delivery"} or (
        order.status == "pending" and order.payment_mode == "cod"
    )
    if not ready_for_delivery:
        raise HTTPException(
            status_code=409,
            detail="UPI payment must be confirmed before delivery",
        )

    if order.status != "out_for_delivery":
        order.status = "out_for_delivery"
    otp = generate_otp()
    order.delivery_otp_hash = hash_otp(order.customer.phone, otp)
    order.delivery_otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    send_otp_sms(order.customer.phone, otp)
    return {"message": "Delivery OTP sent"}


@router.post("/orders/{order_id}/complete", response_model=OrderOut)
def complete_admin_delivery(
    order_id: int,
    payload: DeliveryOtpVerify,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.id == order_id)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "out_for_delivery":
        raise HTTPException(status_code=409, detail="Order is not out for delivery")
    if (
        not order.delivery_otp_hash
        or not order.delivery_otp_expires_at
        or _as_utc(order.delivery_otp_expires_at) < datetime.now(timezone.utc)
        or not otp_matches(order.customer.phone, payload.otp, order.delivery_otp_hash)
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired delivery OTP")
    order.status = "delivered"
    order.delivered_at = datetime.now(timezone.utc)
    order.worker_earning_cents = 0
    order.delivery_otp_hash = None
    order.delivery_otp_expires_at = None
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


def _sales_rows(db: Session):
    earned = (
        ((Order.payment_mode == "upi") & (Order.status.in_(("paid", "preparing", "out_for_delivery", "delivered"))))
        | ((Order.payment_mode == "cod") & (Order.status == "delivered"))
    )
    return db.scalars(select(Order).where(earned).order_by(Order.created_at)).all()


def _period_key(created_at: datetime, period: Literal["daily", "weekly", "monthly"]) -> str:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if period == "daily":
        return created_at.date().isoformat()
    if period == "weekly":
        year, week, _ = created_at.isocalendar()
        return f"{year}-W{week:02d}"
    return created_at.strftime("%Y-%m")


@router.get("/reports/sales")
def sales_report(
    period: Literal["daily", "weekly", "monthly"] = "daily",
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    totals: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for order in _sales_rows(db):
        key = _period_key(order.created_at, period)
        totals[key] += order.total_cents
        counts[key] += 1
    return [
        {"period": key, "orders": counts[key], "revenue_cents": totals[key]}
        for key in sorted(totals)
    ]


@router.get("/reports/sales.csv")
def export_sales_report(
    period: Literal["daily", "weekly", "monthly"] = "daily",
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    report = sales_report(period=period, _=None, db=db)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["period", "orders", "revenue_cents"])
    writer.writeheader()
    writer.writerows(report)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="sales-{period}.csv"'},
    )


@router.get("/low-stock")
def low_stock(
    threshold: int = 5,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if threshold < 0 or threshold > 10000:
        raise HTTPException(status_code=422, detail="Threshold must be between 0 and 10000")
    from app.entities import Product

    products = db.scalars(
        select(Product)
        .where(Product.active.is_(True), Product.stock_qty <= threshold)
        .order_by(Product.stock_qty, Product.brand)
    ).all()
    return [
        {
            "id": product.id,
            "brand": product.brand,
            "type": product.type,
            "stock_qty": product.stock_qty,
        }
        for product in products
    ]
