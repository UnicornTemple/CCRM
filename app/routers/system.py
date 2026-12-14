"""Audit trail, metadata and administrative maintenance routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import PageParams, get_current_user, paginate, require_role
from ..models import AuditLog, College, Company, User
from ..schemas import AuditOut, Page
from ..services import audit, run_maintenance

audit_router = APIRouter(prefix="/api/audit", tags=["audit"])
meta_router = APIRouter(prefix="/api/meta", tags=["meta"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


@audit_router.get("", response_model=Page[AuditOut], summary="Audit trail")
def list_audit(
    params: PageParams = Depends(),
    action: str | None = None,
    entity: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("MANAGER")),
):
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action.upper())
    if entity:
        stmt = stmt.where(AuditLog.entity == entity.lower())
    if q:
        stmt = stmt.where(AuditLog.summary.ilike(f"%{q.strip()}%"))
    stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    rows, total, pages = paginate(db, stmt, params)
    return Page(items=[AuditOut.model_validate(r) for r in rows], total=total, page=params.page,
                page_size=params.page_size, pages=pages)


@meta_router.get("/options", summary="Form option catalog")
def options(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    industries = sorted({row for row in db.scalars(select(Company.industry)) if row})
    states = sorted({row for row in db.scalars(select(College.state)) if row})
    users = db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.name)).all()
    return {
        "roles": ["ADMIN", "MANAGER", "OFFICER", "VIEWER"],
        "college_types": ["GOVERNMENT", "PRIVATE", "AUTONOMOUS", "DEEMED"],
        "tiers": ["STRATEGIC", "PREFERRED", "ACTIVE", "PROSPECT"],
        "company_statuses": ["ACTIVE", "PAUSED", "BLACKLISTED"],
        "mou_statuses": ["DRAFT", "ACTIVE", "EXPIRED", "TERMINATED"],
        "event_types": ["WORKSHOP", "WEBINAR", "SEMINAR", "HACKATHON", "CAMPUS_DRIVE", "MEETUP"],
        "event_modes": ["ONLINE", "OFFLINE", "HYBRID"],
        "event_statuses": ["PLANNED", "ONGOING", "COMPLETED", "CANCELLED"],
        "engagement_types": ["INTERNSHIP", "PLACEMENT", "PROJECT", "GUEST_LECTURE", "RESEARCH", "TRAINING"],
        "engagement_statuses": ["PROPOSED", "ACTIVE", "COMPLETED", "DROPPED"],
        "enquiry_sources": ["EMAIL", "PHONE", "WEBSITE", "EVENT", "REFERRAL", "LINKEDIN"],
        "priorities": ["LOW", "MEDIUM", "HIGH", "URGENT"],
        "enquiry_statuses": ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"],
        "followup_types": ["CALL", "MEETING", "EMAIL", "VISIT", "DEMO"],
        "followup_statuses": ["PENDING", "DONE", "CANCELLED"],
        "industries": industries,
        "states": states,
        "owners": [{"id": u.id, "name": u.name, "role": u.role} for u in users],
    }


@admin_router.post("/maintenance/run", summary="Run housekeeping now")
def maintenance(
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    result = run_maintenance(db)
    audit(db, actor, "MAINTENANCE", "system", None, "Manual maintenance sweep executed")
    db.commit()
    return result
