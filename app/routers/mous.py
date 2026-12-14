"""MoU (Memorandum of Understanding) routes."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Company, MoU, User
from ..schemas import MoUCreate, MoUOut, MoUUpdate, Page
from ..serializers import mou_outs
from ..services import audit

router = APIRouter(prefix="/api/mous", tags=["mous"])


@router.get("", response_model=Page[MoUOut], summary="List MoUs")
def list_mous(
    params: PageParams = Depends(),
    q: str | None = None,
    status_filter: str | None = None,
    college_id: int | None = None,
    company_id: int | None = None,
    expiring_within: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(MoU).options(selectinload(MoU.college), selectinload(MoU.company))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(MoU.title.ilike(like), MoU.scope.ilike(like)))
    if status_filter:
        stmt = stmt.where(MoU.status == status_filter.upper())
    if college_id:
        stmt = stmt.where(MoU.college_id == college_id)
    if company_id:
        stmt = stmt.where(MoU.company_id == company_id)
    if expiring_within is not None:
        today = date.today()
        stmt = stmt.where(
            MoU.status == "ACTIVE",
            MoU.valid_until >= today,
            MoU.valid_until <= today + timedelta(days=max(1, expiring_within)),
        )
    stmt = apply_sort(stmt, MoU, params, {"valid_until", "valid_from", "created_at", "title"}, "valid_until")
    mous, total, pages = paginate(db, stmt, params)
    return Page(items=mou_outs(mous), total=total, page=params.page, page_size=params.page_size, pages=pages)


def _validate_parties(db: Session, college_id: int, company_id: int) -> None:
    get_or_404(db, College, college_id, "College")
    get_or_404(db, Company, company_id, "Company")


@router.post("", response_model=MoUOut, status_code=201, summary="Create an MoU")
def create_mou(
    payload: MoUCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    _validate_parties(db, payload.college_id, payload.company_id)
    duplicate = db.scalar(
        select(MoU).where(
            MoU.college_id == payload.college_id,
            MoU.company_id == payload.company_id,
            MoU.status == "ACTIVE",
        )
    )
    if duplicate and payload.status == "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An active MoU already exists between these parties (#{duplicate.id}). Renew or close it first.",
        )
    data = payload.model_dump()
    if data["status"] == "ACTIVE" and data["valid_until"] < date.today():
        data["status"] = "EXPIRED"
    mou = MoU(**data, created_by_id=actor.id)
    db.add(mou)
    db.flush()
    audit(db, actor, "CREATE", "mou", mou.id, f"Created MoU “{mou.title}” (#{mou.id})")
    db.commit()
    mou = db.scalar(select(MoU).options(selectinload(MoU.college), selectinload(MoU.company)).where(MoU.id == mou.id))
    return mou_outs([mou])[0]


@router.get("/{mou_id}", response_model=MoUOut, summary="Get an MoU")
def get_mou(mou_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    mou = db.scalar(
        select(MoU).options(selectinload(MoU.college), selectinload(MoU.company)).where(MoU.id == mou_id)
    )
    if mou is None:
        get_or_404(db, MoU, mou_id, "MoU")
    return mou_outs([mou])[0]


@router.patch("/{mou_id}", response_model=MoUOut, summary="Update an MoU")
def update_mou(
    mou_id: int,
    payload: MoUUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    mou = get_or_404(db, MoU, mou_id, "MoU")
    data = payload.model_dump(exclude_unset=True)
    if "college_id" in data or "company_id" in data:
        college_id = data.get("college_id", mou.college_id)
        company_id = data.get("company_id", mou.company_id)
        if college_id is None or company_id is None:
            raise HTTPException(status_code=422, detail="An MoU must reference both a college and a company")
        _validate_parties(db, college_id, company_id)
    else:
        college_id, company_id = mou.college_id, mou.company_id
    valid_from = data.get("valid_from", mou.valid_from)
    valid_until = data.get("valid_until", mou.valid_until)
    if valid_until < valid_from:
        raise HTTPException(status_code=422, detail="valid_until must be on or after valid_from")
    if data.get("signed_on") and data["signed_on"] > valid_until:
        raise HTTPException(status_code=422, detail="signed_on must be on or before valid_until")

    resulting_status = data.get("status", mou.status)
    if resulting_status == "ACTIVE":
        duplicate = db.scalar(
            select(MoU).where(
                MoU.college_id == college_id,
                MoU.company_id == company_id,
                MoU.status == "ACTIVE",
                MoU.id != mou.id,
            )
        )
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An active MoU already exists between these parties (#{duplicate.id}). Close it first.",
            )
    for field, value in data.items():
        setattr(mou, field, value)
    audit(db, actor, "UPDATE", "mou", mou.id, f"Updated MoU “{mou.title}” to {mou.status}")
    db.commit()
    mou = db.scalar(
        select(MoU).options(selectinload(MoU.college), selectinload(MoU.company)).where(MoU.id == mou_id)
    )
    return mou_outs([mou])[0]


@router.post("/{mou_id}/renew", response_model=MoUOut, status_code=201, summary="Renew an MoU")
def renew_mou(
    mou_id: int,
    months: int = 12,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    """Close the current MoU and create a successor with a fresh validity window."""
    if months < 1 or months > 60:
        raise HTTPException(status_code=422, detail="months must be between 1 and 60")
    old = get_or_404(db, MoU, mou_id, "MoU")
    duplicate = db.scalar(
        select(MoU).where(
            MoU.college_id == old.college_id,
            MoU.company_id == old.company_id,
            MoU.status == "ACTIVE",
            MoU.id != old.id,
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another active MoU (#{duplicate.id}) already covers this pair. Close it before renewing.",
        )
    if old.status == "ACTIVE":
        old.status = "TERMINATED"
    today = date.today()
    start = max(today, old.valid_until + timedelta(days=1))
    successor = MoU(
        college_id=old.college_id,
        company_id=old.company_id,
        title=old.title,
        signed_on=today,
        valid_from=start,
        valid_until=start + timedelta(days=30 * months),
        status="ACTIVE",
        scope=old.scope,
        created_by_id=actor.id,
    )
    db.add(successor)
    db.flush()
    audit(
        db, actor, "RENEW", "mou", successor.id,
        f"Renewed MoU #{old.id} as #{successor.id} for {months} months",
    )
    db.commit()
    successor = db.scalar(
        select(MoU).options(selectinload(MoU.college), selectinload(MoU.company)).where(MoU.id == successor.id)
    )
    return mou_outs([successor])[0]


@router.delete("/{mou_id}", status_code=204, summary="Delete an MoU")
def delete_mou(
    mou_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    mou = get_or_404(db, MoU, mou_id, "MoU")
    audit(db, actor, "DELETE", "mou", mou.id, f"Deleted MoU “{mou.title}”")
    db.delete(mou)
    db.commit()
    return None
