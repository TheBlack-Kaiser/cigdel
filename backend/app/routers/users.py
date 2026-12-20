from datetime import datetime, timedelta, timezone
import os
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.entities import OtpChallenge, User
from app.models import AuthResponse, FirebaseAuthRequest, OTPVerify, UserCreate, UserOut
from app.security import create_access_token, get_current_user
from app.services.firebase import (
    FirebaseAdminUnavailable,
    InvalidFirebaseIdToken,
    create_firebase_custom_token,
    verify_firebase_id_token,
)
from app.services.otp import generate_otp, hash_otp, otp_matches, send_otp_sms

router = APIRouter()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@router.post("/send-otp", status_code=status.HTTP_200_OK)
def send_otp(payload: UserCreate, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None:
        user = User(phone=phone, name=payload.name, role="customer")
        db.add(user)
        db.flush()
    elif user.role not in {"customer", "admin"}:
        raise HTTPException(status_code=403, detail="This account role is no longer supported")
    elif not user.active:
        raise HTTPException(status_code=403, detail="This account is disabled")
    elif payload.name and not user.name:
        user.name = payload.name

    now = datetime.now(timezone.utc)
    challenge = db.scalar(select(OtpChallenge).where(OtpChallenge.phone == phone))
    if challenge and (now - _as_utc(challenge.created_at)).total_seconds() < 60:
        raise HTTPException(status_code=429, detail="Please wait before requesting another OTP")

    otp = generate_otp()
    if challenge is None:
        challenge = OtpChallenge(phone=phone, code_hash=hash_otp(phone, otp), expires_at=now)
        db.add(challenge)
    else:
        challenge.code_hash = hash_otp(phone, otp)
        challenge.expires_at = now
        challenge.attempts = 0
        challenge.consumed = False
    challenge.expires_at = now + timedelta(minutes=5)
    challenge.created_at = now
    db.commit()
    send_otp_sms(phone, otp)
    return {"message": "OTP sent", "phone": phone}


@router.post("/verify-otp", response_model=AuthResponse)
def verify_otp(payload: OTPVerify, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    challenge = db.scalar(select(OtpChallenge).where(OtpChallenge.phone == phone))
    user = db.scalar(select(User).where(User.phone == phone))
    now = datetime.now(timezone.utc)
    if (
        challenge is None
        or user is None
        or challenge.consumed
        or challenge.attempts >= 5
        or _as_utc(challenge.expires_at) < now
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    challenge.attempts += 1
    if not otp_matches(phone, payload.otp, challenge.code_hash):
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")

    challenge.consumed = True
    db.commit()
    return AuthResponse(
        access_token=create_access_token(user),
        user=UserOut.model_validate(user),
        firebase_custom_token=create_firebase_custom_token(user.id, user.role),
    )


@router.post("/firebase-login", response_model=AuthResponse)
def firebase_login(payload: FirebaseAuthRequest, db: Session = Depends(get_db)):
    try:
        claims = verify_firebase_id_token(payload.id_token)
    except InvalidFirebaseIdToken:
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase sign-in")
    except FirebaseAdminUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Firebase sign-in verification is temporarily unavailable",
        )

    phone = claims.get("phone_number")
    if not isinstance(phone, str) or not re.fullmatch(r"\+[1-9]\d{7,14}", phone):
        raise HTTPException(status_code=401, detail="Firebase account has no verified phone number")

    user = db.scalar(select(User).where(User.phone == phone))
    if user is None:
        role = "admin" if phone == os.getenv("ADMIN_PHONE") else "customer"
        user = User(phone=phone, name=payload.name, role=role)
        db.add(user)
        db.flush()
    elif user.role not in {"customer", "admin"}:
        raise HTTPException(status_code=403, detail="This account role is no longer supported")
    elif not user.active:
        raise HTTPException(status_code=403, detail="This account is disabled")
    elif payload.name and not user.name:
        user.name = payload.name

    db.commit()
    return AuthResponse(
        access_token=create_access_token(user),
        user=UserOut.model_validate(user),
        firebase_custom_token=create_firebase_custom_token(user.id, user.role),
    )


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.id != user_id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user
