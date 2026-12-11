import random
from datetime import datetime, timedelta

_otp_store = {}

def generate_otp(phone: str) -> str:
    otp = f"{random.randint(100000, 999999)}"
    _otp_store[phone] = {
        "otp": otp,
        "expires_at": datetime.utcnow() + timedelta(minutes=5),
        "verified": False,
    }
    return otp

def verify_otp(phone: str, otp: str) -> bool:
    record = _otp_store.get(phone)
    if not record:
        return False
    if datetime.utcnow() > record["expires_at"]:
        return False
    if record["otp"] != otp:
        return False
    record["verified"] = True
    return True

def is_verified(phone: str) -> bool:
    record = _otp_store.get(phone)
    return bool(record and record["verified"])

def send_otp_sms(phone: str, otp: str):
    print(f"[SMS] To {phone}: Your Cigerrate OTP is {otp}. Valid for 5 minutes.")
