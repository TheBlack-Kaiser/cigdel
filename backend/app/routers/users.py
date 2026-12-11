from fastapi import APIRouter, HTTPException, Depends
from app.database import get_conn, init_db
from app.models import UserCreate, UserOut
from app.services.otp import generate_otp, verify_otp, is_verified, send_otp_sms

router = APIRouter()

init_db()

@router.post("/send-otp")
def send_otp(user: UserCreate):
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE phone = ?", (user.phone,)).fetchone()
        if not existing:
            conn.execute("INSERT INTO users (phone, name) VALUES (?, ?)", (user.phone, user.name))
            conn.commit()
    otp = generate_otp(user.phone)
    send_otp_sms(user.phone, otp)
    return {"message": "OTP sent", "phone": user.phone}

@router.post("/verify-otp", response_model=UserOut)
def verify_otp_endpoint(phone: str, otp: str):
    if not verify_otp(phone, otp):
        raise HTTPException(status_code=400, detail="Invalid or expired OTP")
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
    return UserOut(**dict(user))

@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int):
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut(**dict(user))

@router.post("/{user_id}/age-verify")
def age_verify(user_id: int, verified: bool):
    with get_conn() as conn:
        conn.execute("UPDATE users SET age_verified = ? WHERE id = ?", (1 if verified else 0, user_id))
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut(**dict(user))

def require_age_verified(user_id: int):
    with get_conn() as conn:
        user = conn.execute("SELECT age_verified FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user or not user["age_verified"]:
        raise HTTPException(status_code=403, detail="Age verification required (18+)")
