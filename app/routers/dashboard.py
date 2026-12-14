"""Dashboard and relationship intelligence routes."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db, utcnow
from ..deps import get_current_user
from ..models import AuditLog, College, Company, Engagement, Enquiry, Event, FollowUp, MoU, User
from ..schemas import (
    AuditOut,
    DashboardSummary,
    HealthOut,
    Insight,
    MonthPoint,
)
from ..serializers import event_outs, followup_outs, mou_outs
from ..services import build_insights, health_for_companies

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
intel_router = APIRouter(prefix="/api/relationships", tags=["relationship intelligence"])
insights_router = APIRouter(prefix="/api/insights", tags=["relationship intelligence"])


def _month_label(year: int, month: int) -> str:
    return datetime(year, month, 1).strftime("%b")


@router.get("/summary", response_model=DashboardSummary, summary="Executive dashboard aggregate")
def summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    now = utcnow()
    today = date.today()

    companies_total = db.scalar(select(func.count()).select_from(Company)) or 0
    companies_active = db.scalar(
        select(func.count()).select_from(Company).where(Company.status == "ACTIVE")
    ) or 0
    colleges_total = db.scalar(select(func.count()).select_from(College)) or 0
    mous_active = db.scalar(
        select(func.count()).select_from(MoU).where(MoU.status == "ACTIVE")
    ) or 0
    mous_expiring = db.scalar(
        select(func.count()).select_from(MoU).where(
            MoU.status == "ACTIVE",
            MoU.valid_until >= today,
            MoU.valid_until <= today + timedelta(days=30),
        )
    ) or 0
    events_upcoming = db.scalar(
        select(func.count()).select_from(Event).where(
            Event.starts_at >= now, Event.status.in_(["PLANNED", "ONGOING"])
        )
    ) or 0
    enquiries_open = db.scalar(
        select(func.count()).select_from(Enquiry).where(Enquiry.status.in_(["OPEN", "IN_PROGRESS"]))
    ) or 0
    followups_pending = db.scalar(
        select(func.count()).select_from(FollowUp).where(FollowUp.status == "PENDING")
    ) or 0
    followups_overdue = db.scalar(
        select(func.count()).select_from(FollowUp).where(
            FollowUp.status == "PENDING", FollowUp.due_at < now
        )
    ) or 0
    students_engaged = db.scalar(
        select(func.coalesce(func.sum(Engagement.students_count), 0)).where(
            Engagement.status.in_(["ACTIVE", "COMPLETED"])
        )
    ) or 0

    health = health_for_companies(db)
    scores = [h.score for h in health.values()]
    health_avg = round(sum(scores) / len(scores)) if scores else 0
    health_distribution = Counter(h.grade for h in health.values())

    tier_distribution = dict(
        db.execute(select(Company.tier, func.count(Company.id)).group_by(Company.tier)).all()
    )
    mou_status_distribution = dict(
        db.execute(select(MoU.status, func.count(MoU.id)).group_by(MoU.status)).all()
    )
    priority_distribution = dict(
        db.execute(
            select(Enquiry.priority, func.count(Enquiry.id))
            .where(Enquiry.status.in_(["OPEN", "IN_PROGRESS"]))
            .group_by(Enquiry.priority)
        ).all()
    )

    # Six-month momentum series
    first_this_month = date(today.year, today.month, 1)
    months: list[tuple[int, int]] = []
    cursor = first_this_month
    for _ in range(6):
        months.append((cursor.year, cursor.month))
        cursor = (cursor.replace(day=1) - timedelta(days=1)).replace(day=1)
    months.reverse()

    eng_rows = db.execute(
        select(Engagement.start_date).where(
            Engagement.start_date >= date(months[0][0], months[0][1], 1),
            Engagement.start_date.is_not(None),
        )
    ).all()
    evt_rows = db.execute(
        select(Event.starts_at).where(
            Event.starts_at >= datetime.combine(date(months[0][0], months[0][1], 1), time.min)
        )
    ).all()
    eng_counter = Counter((row[0].year, row[0].month) for row in eng_rows if row[0])
    evt_counter = Counter((row[0].year, row[0].month) for row in evt_rows if row[0])
    trend = [
        MonthPoint(month=_month_label(y, m), engagements=eng_counter.get((y, m), 0), events=evt_counter.get((y, m), 0))
        for y, m in months
    ]

    this_month = eng_counter.get(months[-1], 0)
    prev_month = eng_counter.get(months[-2], 0)
    if prev_month:
        momentum_pct = round((this_month - prev_month) / prev_month * 100)
    else:
        momentum_pct = 100 if this_month else 0

    expiring_mous = db.scalars(
        select(MoU)
        .options(selectinload(MoU.college), selectinload(MoU.company))
        .where(
            MoU.status == "ACTIVE",
            MoU.valid_until >= today,
            MoU.valid_until <= today + timedelta(days=30),
        )
        .order_by(MoU.valid_until)
        .limit(5)
    ).all()
    upcoming_events = db.scalars(
        select(Event)
        .options(selectinload(Event.college), selectinload(Event.company))
        .where(Event.starts_at >= now, Event.status.in_(["PLANNED", "ONGOING"]))
        .order_by(Event.starts_at)
        .limit(5)
    ).all()
    overdue_followups = db.scalars(
        select(FollowUp)
        .options(selectinload(FollowUp.company), selectinload(FollowUp.college), selectinload(FollowUp.owner))
        .where(FollowUp.status == "PENDING", FollowUp.due_at < now)
        .order_by(FollowUp.due_at)
        .limit(5)
    ).all()
    top_companies = sorted(health.values(), key=lambda h: (-h.score, h.company_name))[:5]
    recent = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(8)).all()

    return DashboardSummary(
        companies_total=companies_total,
        companies_active=companies_active,
        colleges_total=colleges_total,
        mous_active=mous_active,
        mous_expiring_30d=mous_expiring,
        events_upcoming=events_upcoming,
        enquiries_open=enquiries_open,
        followups_pending=followups_pending,
        followups_overdue=followups_overdue,
        students_engaged=int(students_engaged),
        health_avg=health_avg,
        health_distribution=dict(health_distribution),
        tier_distribution=tier_distribution,
        mou_status_distribution=mou_status_distribution,
        priority_distribution=priority_distribution,
        trend=trend,
        expiring_mous=mou_outs(list(expiring_mous)),
        upcoming_events=event_outs(db, list(upcoming_events)),
        overdue_followups=followup_outs(list(overdue_followups)),
        top_companies=top_companies,
        recent_activity=[AuditOut.model_validate(a) for a in recent],
        momentum_pct=momentum_pct,
    )


@intel_router.get("/health", response_model=list[HealthOut], summary="Relationship health radar")
def relationship_health(
    grade: str | None = Query(None, description="STRONG, WARM or AT_RISK"),
    tier: str | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    cards = list(health_for_companies(db).values())
    if grade:
        cards = [c for c in cards if c.grade == grade.upper()]
    if tier:
        cards = [c for c in cards if c.tier == tier.upper()]
    if q:
        needle = q.lower()
        cards = [c for c in cards if needle in c.company_name.lower()]
    cards.sort(key=lambda c: (c.score if order == "asc" else -c.score, c.company_name))
    return cards[:limit]


@insights_router.get("", response_model=list[Insight], summary="Rule-based relationship insights")
def insights(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return build_insights(db)
