from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.entities import Order, User
from app.security import get_current_user
from app.services.otp import generate_otp, hash_otp, send_otp_sms

router = APIRouter()


@router.post("/orders/{order_id}/delivery-otp")
def request_delivery_otp(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customers only")
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "out_for_delivery":
        raise HTTPException(
            status_code=409,
            detail="Delivery OTP is available when the order is out for delivery",
        )

    otp = generate_otp()
    order.delivery_otp_hash = hash_otp(user.phone, otp)
    order.delivery_otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.commit()
    send_otp_sms(user.phone, otp)
    return {"message": "Delivery OTP sent"}
