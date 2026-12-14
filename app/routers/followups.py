"""Follow-up routes."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db, utcnow
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Company, Enquiry, FollowUp, User
from ..schemas import FollowUpCreate, FollowUpOut, FollowUpUpdate, Page
from ..serializers import followup_outs
from ..services import audit

router = APIRouter(prefix="/api/followups", tags=["followups"])


@router.get("/summary", summary="Follow-up workload counters")
def followup_summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    now = utcnow()
    today_start = datetime.combine(date.today(), time.min)
    pending = db.scalar(
        select(func.count()).select_from(FollowUp).where(FollowUp.status == "PENDING")
    ) or 0
    overdue = db.scalar(
        select(func.count()).select_from(FollowUp).where(
            FollowUp.status == "PENDING", FollowUp.due_at < now
        )
    ) or 0
    due_today = db.scalar(
        select(func.count()).select_from(FollowUp).where(
            FollowUp.status == "PENDING",
            FollowUp.due_at >= today_start,
            FollowUp.due_at < today_start.replace(hour=23, minute=59, second=59),
        )
    ) or 0
    completed_7d = db.scalar(
        select(func.count()).select_from(FollowUp).where(
            FollowUp.completed_at.is_not(None),
            FollowUp.completed_at >= now - timedelta(days=7),
        )
    ) or 0
    return {"pending": pending, "overdue": overdue, "due_today": due_today, "completed_7d": completed_7d}


@router.get("", response_model=Page[FollowUpOut], summary="List follow-ups")
def list_followups(
    params: PageParams = Depends(),
    status_filter: str | None = Query(None, alias="status"),
    overdue: bool | None = None,
    company_id: int | None = None,
    college_id: int | None = None,
    enquiry_id: int | None = None,
    owner_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(FollowUp).options(
        selectinload(FollowUp.company), selectinload(FollowUp.college), selectinload(FollowUp.owner)
    )
    if status_filter:
        stmt = stmt.where(FollowUp.status == status_filter.upper())
    if overdue:
        stmt = stmt.where(FollowUp.status == "PENDING", FollowUp.due_at < utcnow())
    if company_id:
        stmt = stmt.where(FollowUp.company_id == company_id)
    if college_id:
        stmt = stmt.where(FollowUp.college_id == college_id)
    if enquiry_id:
        stmt = stmt.where(FollowUp.enquiry_id == enquiry_id)
    if owner_id:
        stmt = stmt.where(FollowUp.owner_id == owner_id)
    if params.sort:
        stmt = apply_sort(stmt, FollowUp, params, {"due_at", "created_at", "status"}, "due_at")
    else:
        stmt = stmt.order_by(FollowUp.due_at.asc(), FollowUp.id.asc())
    followups, total, pages = paginate(db, stmt, params)
    return Page(items=followup_outs(followups), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


def _validate_refs(
    db: Session,
    enquiry_id: int | None,
    company_id: int | None,
    college_id: int | None,
    owner_id: int | None,
) -> None:
    if enquiry_id is not None:
        get_or_404(db, Enquiry, enquiry_id, "Enquiry")
    if company_id is not None:
        get_or_404(db, Company, company_id, "Company")
    if college_id is not None:
        get_or_404(db, College, college_id, "College")
    if owner_id is not None:
        get_or_404(db, User, owner_id, "User")


@router.post("", response_model=FollowUpOut, status_code=201, summary="Schedule a follow-up")
def create_followup(
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    _validate_refs(db, payload.enquiry_id, payload.company_id, payload.college_id, payload.owner_id)
    data = payload.model_dump()
    if payload.enquiry_id and (payload.company_id is None or payload.college_id is None):
        enquiry = db.get(Enquiry, payload.enquiry_id)
        data["company_id"] = payload.company_id or enquiry.company_id
        data["college_id"] = payload.college_id or enquiry.college_id
    if not (data["enquiry_id"] or data["company_id"] or data["college_id"]):
        raise HTTPException(status_code=422, detail="A follow-up must be linked to an enquiry, company or college")
    if data.get("owner_id") is None:
        data["owner_id"] = actor.id
    followup = FollowUp(**data)
    if followup.status == "DONE":
        followup.completed_at = utcnow()
    db.add(followup)
    db.flush()
    audit(db, actor, "CREATE", "followup", followup.id, f"Scheduled {followup.type.lower()} follow-up for {followup.due_at:%d %b %Y}")
    db.commit()
    followup = db.scalar(
        select(FollowUp)
        .options(selectinload(FollowUp.company), selectinload(FollowUp.college), selectinload(FollowUp.owner))
        .where(FollowUp.id == followup.id)
    )
    return followup_outs([followup])[0]


@router.get("/{followup_id}", response_model=FollowUpOut, summary="Get a follow-up")
def get_followup(followup_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    followup = db.scalar(
        select(FollowUp)
        .options(selectinload(FollowUp.company), selectinload(FollowUp.college), selectinload(FollowUp.owner))
        .where(FollowUp.id == followup_id)
    )
    if followup is None:
        get_or_404(db, FollowUp, followup_id, "Follow-up")
    return followup_outs([followup])[0]


@router.patch("/{followup_id}", response_model=FollowUpOut, summary="Update a follow-up")
def update_followup(
    followup_id: int,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    followup = get_or_404(db, FollowUp, followup_id, "Follow-up")
    data = payload.model_dump(exclude_unset=True)
    _validate_refs(
        db,
        data.get("enquiry_id", followup.enquiry_id),
        data.get("company_id", followup.company_id),
        data.get("college_id", followup.college_id),
        data.get("owner_id", followup.owner_id),
    )
    if "status" in data:
        if data["status"] == "DONE" and followup.completed_at is None:
            followup.completed_at = utcnow()
        elif data["status"] != "DONE":
            followup.completed_at = None
    for field, value in data.items():
        setattr(followup, field, value)
    audit(db, actor, "UPDATE", "followup", followup.id, f"Updated follow-up to {followup.status}")
    db.commit()
    db.refresh(followup)
    return followup_outs([followup])[0]


@router.post("/{followup_id}/complete", response_model=FollowUpOut, summary="Mark a follow-up complete")
def complete_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    followup = get_or_404(db, FollowUp, followup_id, "Follow-up")
    followup.status = "DONE"
    followup.completed_at = utcnow()
    audit(db, actor, "COMPLETE", "followup", followup.id, f"Completed follow-up #{followup.id}")
    db.commit()
    db.refresh(followup)
    return followup_outs([followup])[0]


@router.delete("/{followup_id}", status_code=204, summary="Delete a follow-up")
def delete_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    followup = get_or_404(db, FollowUp, followup_id, "Follow-up")
    audit(db, actor, "DELETE", "followup", followup.id, f"Deleted follow-up #{followup.id}")
    db.delete(followup)
    db.commit()
    return None
