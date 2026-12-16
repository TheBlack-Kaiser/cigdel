from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.entities import DeviceToken, User
from app.models import DeviceTokenRegistration
from app.security import get_current_user

router = APIRouter()


@router.post("/device-token", status_code=204)
def register_device_token(
    payload: DeviceTokenRegistration,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    registration = db.scalar(
        select(DeviceToken).where(DeviceToken.token == payload.token)
    )
    if registration is None:
        registration = DeviceToken(
            user_id=user.id,
            token=payload.token,
            platform=payload.platform,
        )
        db.add(registration)
    else:
        registration.user_id = user.id
        registration.platform = payload.platform
    db.commit()


@router.delete("/device-token", status_code=204)
def remove_device_token(
    token: str = Query(min_length=20, max_length=4096),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    registration = db.scalar(
        select(DeviceToken).where(
            DeviceToken.user_id == user.id,
            DeviceToken.token == token,
        )
    )
    if registration is None:
        raise HTTPException(status_code=404, detail="Device token not found")
    db.delete(registration)
    db.commit()
