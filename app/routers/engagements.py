"""Student engagement routes (internships, placements, projects...)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Company, Engagement, User
from ..schemas import EngagementCreate, EngagementOut, EngagementUpdate, Page
from ..serializers import engagement_outs
from ..services import audit

router = APIRouter(prefix="/api/engagements", tags=["engagements"])


@router.get("", response_model=Page[EngagementOut], summary="List engagements")
def list_engagements(
    params: PageParams = Depends(),
    q: str | None = None,
    status_filter: str | None = None,
    type: str | None = None,
    college_id: int | None = None,
    company_id: int | None = None,
    owner_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Engagement).options(
        selectinload(Engagement.college), selectinload(Engagement.company), selectinload(Engagement.owner)
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Engagement.title.ilike(like), Engagement.notes.ilike(like)))
    if status_filter:
        stmt = stmt.where(Engagement.status == status_filter.upper())
    if type:
        stmt = stmt.where(Engagement.type == type.upper())
    if college_id:
        stmt = stmt.where(Engagement.college_id == college_id)
    if company_id:
        stmt = stmt.where(Engagement.company_id == company_id)
    if owner_id:
        stmt = stmt.where(Engagement.owner_id == owner_id)
    stmt = apply_sort(stmt, Engagement, params, {"start_date", "students_count", "created_at", "title"}, "start_date")
    engagements, total, pages = paginate(db, stmt, params)
    return Page(items=engagement_outs(engagements), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


def _validate(db: Session, payload) -> None:
    get_or_404(db, College, payload.college_id, "College")
    get_or_404(db, Company, payload.company_id, "Company")
    if payload.owner_id is not None and db.get(User, payload.owner_id) is None:
        raise HTTPException(status_code=422, detail="Unknown owner")


@router.post("", response_model=EngagementOut, status_code=201, summary="Record an engagement")
def create_engagement(
    payload: EngagementCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    _validate(db, payload)
    engagement = Engagement(**payload.model_dump())
    db.add(engagement)
    db.flush()
    audit(db, actor, "CREATE", "engagement", engagement.id, f"Recorded engagement “{engagement.title}”")
    db.commit()
    engagement = db.scalar(
        select(Engagement)
        .options(selectinload(Engagement.college), selectinload(Engagement.company), selectinload(Engagement.owner))
        .where(Engagement.id == engagement.id)
    )
    return engagement_outs([engagement])[0]


@router.get("/{engagement_id}", response_model=EngagementOut, summary="Get an engagement")
def get_engagement(engagement_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    engagement = db.scalar(
        select(Engagement)
        .options(selectinload(Engagement.college), selectinload(Engagement.company), selectinload(Engagement.owner))
        .where(Engagement.id == engagement_id)
    )
    if engagement is None:
        get_or_404(db, Engagement, engagement_id, "Engagement")
    return engagement_outs([engagement])[0]


@router.patch("/{engagement_id}", response_model=EngagementOut, summary="Update an engagement")
def update_engagement(
    engagement_id: int,
    payload: EngagementUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    engagement = get_or_404(db, Engagement, engagement_id, "Engagement")
    data = payload.model_dump(exclude_unset=True)
    if data.get("college_id") is not None:
        get_or_404(db, College, data["college_id"], "College")
    if data.get("company_id") is not None:
        get_or_404(db, Company, data["company_id"], "Company")
    if data.get("owner_id") is not None and db.get(User, data["owner_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown owner")
    start = data.get("start_date", engagement.start_date)
    end = data.get("end_date", engagement.end_date)
    if start and end and end < start:
        raise HTTPException(status_code=422, detail="end_date must be on or after start_date")
    for field, value in data.items():
        setattr(engagement, field, value)
    audit(db, actor, "UPDATE", "engagement", engagement.id, f"Updated engagement “{engagement.title}”")
    db.commit()
    db.refresh(engagement)
    return engagement_outs([engagement])[0]


@router.delete("/{engagement_id}", status_code=204, summary="Delete an engagement")
def delete_engagement(
    engagement_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    engagement = get_or_404(db, Engagement, engagement_id, "Engagement")
    audit(db, actor, "DELETE", "engagement", engagement.id, f"Deleted engagement “{engagement.title}”")
    db.delete(engagement)
    db.commit()
    return None
