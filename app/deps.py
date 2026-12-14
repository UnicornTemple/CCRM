"""Shared FastAPI dependencies and helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, TypeVar

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import ROLE_RANK, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)
T = TypeVar("T")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    user = db.scalar(select(User).where(User.email == payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive or missing")
    return user


def require_role(minimum: str):
    """Dependency factory enforcing the minimum role for a route."""

    def _guard(user: User = Depends(get_current_user)) -> User:
        if ROLE_RANK.get(user.role, 0) < ROLE_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {minimum.lower()} role or higher",
            )
        return user

    return _guard


@dataclass
class PageParams:
    page: int = Query(1, ge=1, description="1-based page number")
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)")
    sort: str | None = Query(None, description="Field to sort by")
    order: Literal["asc", "desc"] = Query("desc", description="Sort direction")


def paginate(db: Session, stmt: Select, params: PageParams) -> tuple[list, int, int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)).all()
    pages = max(1, math.ceil(total / params.page_size))
    return list(items), total, pages


def apply_sort(stmt: Select, model, params: PageParams, allowed: set[str], default: str):
    field_name = params.sort if params.sort in allowed else default
    column = getattr(model, field_name)
    return stmt.order_by(column.asc() if params.order == "asc" else column.desc(), model.id.desc())


def get_or_404(db: Session, model, entity_id: int, label: str | None = None):
    obj = db.get(model, entity_id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{label or model.__name__} {entity_id} not found",
        )
    return obj


def ensure_related(db: Session, model, entity_id: int | None, label: str) -> None:
    if entity_id is not None and db.get(model, entity_id) is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Unknown {label} {entity_id}")
