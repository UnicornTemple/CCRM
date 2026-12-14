"""Authentication routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginRequest, TokenResponse, UserOut
from ..security import create_access_token, login_throttle, token_expiry_iso, verify_password
from ..services import audit

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse, summary="Exchange credentials for a JWT")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    throttle_key = email
    if login_throttle.is_blocked(throttle_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again in 5 minutes.",
            headers={"Retry-After": "300"},
        )

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        login_throttle.record_failure(throttle_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled")

    login_throttle.record_success(throttle_key)
    user.last_login_at = utcnow()
    audit(db, user, "LOGIN", "user", user.id, f"{user.name} signed in", request.headers.get("user-agent"))
    db.commit()
    db.refresh(user)
    token, expires_in = create_access_token(user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        expires_at=token_expiry_iso(expires_in),
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut, summary="Current user profile")
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", summary="Client-side logout acknowledgement")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    audit(db, user, "LOGOUT", "user", user.id, f"{user.name} signed out")
    db.commit()
    return {"status": "ok"}


@router.get("/demo-accounts", summary="Demo credentials for the showcase environment")
def demo_accounts():
    from ..config import settings

    if not settings.demo_mode:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Demo mode is disabled")
    return {
        "accounts": [
            {"role": "ADMIN", "name": "Ananya Rao", "email": "admin@nexusccrm.in", "password": "Admin@123"},
            {"role": "MANAGER", "name": "Priya Menon", "email": "priya@nexusccrm.in", "password": "Manager@123"},
            {"role": "OFFICER", "name": "Arjun Iyer", "email": "arjun@nexusccrm.in", "password": "Officer@123"},
            {"role": "VIEWER", "name": "Kabir Shah", "email": "viewer@nexusccrm.in", "password": "Viewer@123"},
        ]
    }
