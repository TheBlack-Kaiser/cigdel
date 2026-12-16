import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import DATABASE_URL, get_db
from app.entities import User


JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "local-development-only-change-this-secret")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "720"))
bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None or not user.active:
        raise unauthorized
    return user


def require_roles(*roles: str):
    def role_dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return role_dependency


def validate_production_secrets() -> None:
    if os.getenv("RENDER"):
        if not os.getenv("JWT_SECRET_KEY"):
            raise RuntimeError("JWT_SECRET_KEY must be configured on Render")
        if JWT_SECRET_KEY == "local-development-only-change-this-secret":
            raise RuntimeError("JWT_SECRET_KEY must not use the local development default")
        if DATABASE_URL.startswith("sqlite:"):
            raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL database on Render")
        if not os.getenv("ADMIN_PHONE"):
            raise RuntimeError("Set ADMIN_PHONE to provision the administrator account on Render")
    try:
        worker_earning_cents = int(os.getenv("WORKER_EARNING_CENTS", "0"))
    except ValueError as error:
        raise RuntimeError("WORKER_EARNING_CENTS must be a non-negative integer") from error
    if worker_earning_cents < 0:
        raise RuntimeError("WORKER_EARNING_CENTS must be a non-negative integer")
