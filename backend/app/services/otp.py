import hashlib
import hmac
import logging
import os
import secrets


logger = logging.getLogger(__name__)


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(phone: str, otp: str) -> str:
    secret = (
        os.getenv("OTP_HASH_SECRET")
        or os.getenv("JWT_SECRET_KEY")
        or "local-development-only-change-this-secret"
    )
    return hmac.new(secret.encode(), f"{phone}:{otp}".encode(), hashlib.sha256).hexdigest()


def otp_matches(phone: str, otp: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(phone, otp), expected_hash)


def send_otp_sms(phone: str, otp: str) -> None:
    provider = os.getenv("OTP_PROVIDER", "console").lower()
    if provider == "console":
        logger.warning(
            "Development OTP for %s: %s. Configure a production SMS provider before public launch.",
            phone,
            otp,
        )
        return
    raise RuntimeError(f"Unsupported OTP_PROVIDER: {provider}")
