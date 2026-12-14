"""User administration routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import User
from ..schemas import Page, UserCreate, UserOut, UserUpdate
from ..security import hash_password
from ..services import audit

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=Page[UserOut], summary="List users")
def list_users(
    params: PageParams = Depends(),
    q: str | None = None,
    role: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(User)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.name.ilike(like), User.email.ilike(like)))
    if role:
        stmt = stmt.where(User.role == role.upper())
    stmt = apply_sort(stmt, User, params, {"name", "email", "role", "created_at"}, "created_at")
    users, total, pages = paginate(db, stmt, params)
    return Page(items=[UserOut.model_validate(u) for u in users], total=total, page=params.page,
                page_size=params.page_size, pages=pages)


@router.post("", response_model=UserOut, status_code=201, summary="Create a user (admin)")
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("ADMIN")),
):
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with this email already exists")
    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        title=payload.title,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    audit(db, actor, "CREATE", "user", user.id, f"Created user {user.name} ({user.role})")
    db.commit()
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserOut, summary="Get a user")
def get_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return get_or_404(db, User, user_id, "User")


@router.patch("/{user_id}", response_model=UserOut, summary="Update a user (admin)")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("ADMIN")),
):
    user = get_or_404(db, User, user_id, "User")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data:
        user.password_hash = hash_password(data.pop("password"))
    for field, value in data.items():
        setattr(user, field, value)
    if not user.is_active or user.role != "ADMIN":
        admins = db.scalar(
            select(func.count()).select_from(User).where(
                User.role == "ADMIN", User.is_active.is_(True), User.id != user.id
            )
        )
        if admins == 0 and (not user.is_active or user.role != "ADMIN"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="At least one active administrator must remain",
            )
    audit(db, actor, "UPDATE", "user", user.id, f"Updated user {user.name}")
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=204, summary="Deactivate a user (admin)")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("ADMIN")),
):
    if user_id == actor.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You cannot deactivate your own account")
    user = get_or_404(db, User, user_id, "User")
    user.is_active = False
    audit(db, actor, "DEACTIVATE", "user", user.id, f"Deactivated user {user.name}")
    db.commit()
    return None
