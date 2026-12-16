import hashlib
import hmac
import os
import time
from datetime import timedelta

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.entities import Order, Payment, User, utc_now
from app.models import PaymentCheckoutOut
from app.security import get_current_user, require_roles
from app.services.firebase import publish_order_update

router = APIRouter()


def _razorpay_credentials() -> tuple[str, str]:
    key_id = os.getenv("RAZORPAY_KEY_ID")
    key_secret = os.getenv("RAZORPAY_KEY_SECRET")
    if not key_id or not key_secret:
        raise HTTPException(status_code=503, detail="Razorpay credentials are not configured")
    return key_id, key_secret


@router.post("/checkout/{order_id}", response_model=PaymentCheckoutOut)
def create_checkout(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None or (user.role == "customer" and order.user_id != user.id):
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customers only")
    if order.payment_mode != "upi":
        raise HTTPException(status_code=409, detail="This order does not use UPI")
    if order.status != "pending":
        raise HTTPException(status_code=409, detail="This order is not awaiting payment")
    if order.gateway_order_id and order.qr_url:
        return PaymentCheckoutOut(
            order_id=order.id,
            gateway_order_id=order.gateway_order_id,
            amount_cents=order.total_cents,
            qr_url=order.qr_url,
        )

    key_id, key_secret = _razorpay_credentials()
    request_data = {
        "type": "upi_qr",
        "name": f"Chocolate order {order.id}",
        "usage": "single_use",
        "fixed_amount": True,
        "payment_amount": order.total_cents,
        "description": f"Order {order.id}",
        "close_by": int(time.time()) + 24 * 60 * 60,
        "notes": {"order_id": str(order.id)},
    }
    try:
        response = httpx.post(
            "https://api.razorpay.com/v1/payments/qr_codes",
            json=request_data,
            auth=(key_id, key_secret),
            timeout=15,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail="Razorpay could not create the payment QR") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not reach Razorpay") from exc

    gateway_qr = response.json()
    qr_id = gateway_qr.get("id")
    qr_url = gateway_qr.get("image_url")
    if not isinstance(qr_id, str) or not isinstance(qr_url, str):
        raise HTTPException(status_code=502, detail="Razorpay returned an invalid QR response")
    order.gateway_order_id = qr_id
    order.qr_url = qr_url
    db.commit()
    return PaymentCheckoutOut(
        order_id=order.id,
        gateway_order_id=qr_id,
        amount_cents=order.total_cents,
        qr_url=qr_url,
    )


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
):
    webhook_secret = os.getenv("RAZORPAY_WEBHOOK_SECRET")
    if not webhook_secret:
        raise HTTPException(status_code=503, detail="Razorpay webhook secret is not configured")
    body = await request.body()
    expected_signature = hmac.new(
        webhook_secret.encode(), body, hashlib.sha256
    ).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    try:
        event_payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON") from exc
    if event_payload.get("event") != "qr_code.credited":
        return {"received": True, "ignored": True}

    payload = event_payload.get("payload", {})
    qr_entity = payload.get("qr_code", {}).get("entity", {})
    payment_entity = payload.get("payment", {}).get("entity", {})
    qr_id = qr_entity.get("id")
    payment_id = payment_entity.get("id")
    if not qr_id or not payment_id:
        raise HTTPException(status_code=400, detail="Webhook is missing QR or payment details")

    order = db.scalar(select(Order).where(Order.gateway_order_id == qr_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order for payment QR was not found")
    if int(payment_entity.get("amount", -1)) != order.total_cents:
        raise HTTPException(status_code=400, detail="Payment amount does not match the order")
    if payment_entity.get("currency") != "INR":
        raise HTTPException(status_code=400, detail="Payment currency does not match the order")
    if order.status == "paid":
        return {"received": True, "already_paid": True}
    if order.status != "pending":
        raise HTTPException(status_code=409, detail="Order is not awaiting payment")

    existing_payment = db.scalar(
        select(Payment).where(Payment.gateway_payment_id == payment_id)
    )
    if existing_payment is None:
        db.add(
            Payment(
                order_id=order.id,
                amount_cents=order.total_cents,
                gateway_payment_id=payment_id,
                status="success",
            )
        )
    order.status = "paid"
    order.promised_at = utc_now() + timedelta(minutes=10)
    db.commit()
    publish_order_update(db, order)
    return {"received": True, "order_id": order.id, "status": "paid"}


@router.get("/{order_id}")
def get_payment(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None or (user.role == "customer" and order.user_id != user.id):
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role not in {"customer", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    payment = db.scalar(
        select(Payment).where(Payment.order_id == order_id).order_by(Payment.created_at.desc())
    )
    if payment is None:
        return {"order_id": order_id, "status": "pending"}
    return {
        "order_id": order_id,
        "amount_cents": payment.amount_cents,
        "gateway_payment_id": payment.gateway_payment_id,
        "status": payment.status,
    }
