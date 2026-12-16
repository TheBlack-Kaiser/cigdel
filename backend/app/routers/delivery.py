from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.entities import Order, User
from app.models import DeliveryProof, DeliveryStatusUpdate, OrderOut
from app.security import get_current_user, require_roles
from app.services.firebase import (
    load_delivery_proof,
    publish_order_update,
    save_delivery_proof,
)
from app.services.otp import generate_otp, hash_otp, otp_matches, send_otp_sms

router = APIRouter()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@router.get("/orders", response_model=list[OrderOut])
def list_delivery_orders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"worker", "admin"}:
        raise HTTPException(status_code=403, detail="Workers or admins only")
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.asc())
    if user.role == "worker":
        query = query.where(
            or_(
                (Order.assigned_to_id == user.id)
                & Order.status.in_(("pending", "paid", "preparing", "out_for_delivery")),
                (Order.assigned_to_id.is_(None))
                & (
                    (Order.status == "paid")
                    | ((Order.status == "pending") & (Order.payment_mode == "cod"))
                ),
            ),
        )
    return db.scalars(query).all()


@router.get("/history", response_model=list[OrderOut])
def delivery_history(
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    query = (
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.assigned_to_id == user.id, Order.status == "delivered")
        .order_by(Order.delivered_at.desc())
    )
    return db.scalars(query).all()


@router.get("/earnings")
def delivery_earnings(
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    completed = db.scalar(
        select(func.count(Order.id)).where(
            Order.assigned_to_id == user.id,
            Order.status == "delivered",
        )
    )
    total_cents = db.scalar(
        select(func.coalesce(func.sum(Order.worker_earning_cents), 0)).where(
            Order.assigned_to_id == user.id,
            Order.status == "delivered",
        )
    )
    return {"completed_deliveries": completed or 0, "earnings_cents": total_cents or 0}


@router.post("/orders/{order_id}/accept", response_model=OrderOut)
def accept_order(
    order_id: int,
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.assigned_to_id not in {None, user.id}:
        raise HTTPException(status_code=409, detail="Order has already been claimed")
    if order.status == "pending" and order.payment_mode != "cod":
        raise HTTPException(status_code=409, detail="UPI payment must be confirmed before acceptance")
    if order.status not in {"pending", "paid"}:
        raise HTTPException(status_code=409, detail="Order is not available for acceptance")
    order.assigned_to_id = user.id
    order.status = "preparing"
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


@router.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_delivery_status(
    order_id: int,
    payload: DeliveryStatusUpdate,
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.assigned_to_id != user.id:
        raise HTTPException(status_code=403, detail="Order is not assigned to this worker")
    if order.status != "preparing" or payload.status != "out_for_delivery":
        raise HTTPException(status_code=409, detail="Invalid delivery status transition")
    order.status = payload.status
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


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
        raise HTTPException(status_code=409, detail="Delivery OTP is available when the order is out for delivery")
    otp = generate_otp()
    order.delivery_otp_hash = hash_otp(user.phone, otp)
    order.delivery_otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.commit()
    send_otp_sms(user.phone, otp)
    return {"message": "Delivery OTP sent"}


@router.post("/orders/{order_id}/complete", response_model=OrderOut)
def complete_delivery(
    order_id: int,
    payload: DeliveryProof,
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.assigned_to_id != user.id:
        raise HTTPException(status_code=403, detail="Order is not assigned to this worker")
    if order.status != "out_for_delivery":
        raise HTTPException(status_code=409, detail="Order is not out for delivery")
    if (
        not order.delivery_otp_hash
        or not order.delivery_otp_expires_at
        or _as_utc(order.delivery_otp_expires_at) < datetime.now(timezone.utc)
        or not otp_matches(order.customer.phone, payload.otp, order.delivery_otp_hash)
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired delivery OTP")
    if not order.proof_photo_url:
        raise HTTPException(status_code=400, detail="Delivery proof photo is required")
    order.status = "delivered"
    order.delivered_at = datetime.now(timezone.utc)
    order.worker_earning_cents = int(os.getenv("WORKER_EARNING_CENTS", "0"))
    order.delivery_otp_hash = None
    order.delivery_otp_expires_at = None
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


@router.post("/orders/{order_id}/proof-photo")
async def upload_delivery_proof(
    order_id: int,
    photo: UploadFile = File(...),
    user: User = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.assigned_to_id != user.id:
        raise HTTPException(status_code=403, detail="Order is not assigned to this worker")
    if order.status != "out_for_delivery":
        raise HTTPException(status_code=409, detail="Order is not out for delivery")
    extensions = {
        "image/jpeg": ("jpeg", b"\xff\xd8\xff"),
        "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
        "image/webp": ("webp", b"RIFF"),
    }
    image_type = extensions.get(photo.content_type or "")
    if image_type is None:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP image")
    content = await photo.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Proof photo must be 5 MB or smaller")
    extension, signature = image_type
    if not content.startswith(signature) or (extension == "webp" and content[8:12] != b"WEBP"):
        raise HTTPException(status_code=415, detail="File content is not a valid image")
    try:
        proof_url, storage_key = save_delivery_proof(order.id, content, extension)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    order.proof_photo_url = proof_url
    order.proof_photo_storage_key = storage_key
    db.commit()
    return {"proof_photo_url": proof_url}


@router.get("/orders/{order_id}/proof-photo", response_model=None)
def get_delivery_proof(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    order = db.get(Order, order_id)
    if order is None or not order.proof_photo_url:
        raise HTTPException(status_code=404, detail="Delivery proof not found")
    if user.role == "customer" and order.user_id != user.id:
        raise HTTPException(status_code=404, detail="Delivery proof not found")
    if user.role == "worker" and order.assigned_to_id != user.id:
        raise HTTPException(status_code=403, detail="Order is not assigned to this worker")
    if order.proof_photo_storage_key is None:
        return RedirectResponse(order.proof_photo_url)
    if order.proof_photo_storage_key.startswith("firebase:"):
        try:
            content, content_type = load_delivery_proof(order.proof_photo_storage_key)
        except RuntimeError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        return Response(content=content, media_type=content_type)
    upload_dir = Path(
        os.getenv(
            "LOCAL_UPLOAD_DIR",
            str(Path(__file__).resolve().parents[2] / "uploads" / "delivery-proofs"),
        )
    ).resolve()
    photo_path = (upload_dir / order.proof_photo_storage_key).resolve()
    if photo_path.parent != upload_dir or not photo_path.is_file():
        raise HTTPException(status_code=404, detail="Delivery proof file not found")
    return FileResponse(photo_path)
