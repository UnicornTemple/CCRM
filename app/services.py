"""Domain services: relationship health scoring, insight generation, timelines."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .db import utcnow
from .models import (
    AuditLog,
    College,
    Company,
    Engagement,
    Enquiry,
    Event,
    FollowUp,
    MoU,
    Registration,
    User,
)
from .schemas import HealthOut, Insight, TimelineItem

NOW = utcnow


def _as_dt(value: date | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.combine(value, time.min)


def _grade(score: int) -> str:
    if score >= 75:
        return "STRONG"
    if score >= 45:
        return "WARM"
    return "AT_RISK"


@dataclass
class HealthMetrics:
    """Pre-aggregated relationship signals used by the deterministic scoring rules."""

    active_mous: int = 0
    mou_until: date | None = None
    engagements_180d: int = 0
    events_180d: int = 0
    open_enquiries: int = 0
    urgent_enquiries: int = 0
    last_touch: datetime | None = None


def metrics_for_companies(db: Session, company_ids: list[int]) -> dict[int, HealthMetrics]:
    """Fetch all health inputs in a fixed number of grouped queries."""
    now = NOW()
    cutoff_180 = now - timedelta(days=180)
    ids = list(dict.fromkeys(company_ids))
    metrics = {company_id: HealthMetrics() for company_id in ids}
    if not ids:
        return metrics

    mous = db.execute(
        select(MoU.company_id, func.count(MoU.id), func.max(MoU.valid_until))
        .where(MoU.company_id.in_(ids), MoU.status == "ACTIVE")
        .group_by(MoU.company_id)
    ).all()
    for company_id, count, valid_until in mous:
        metrics[company_id].active_mous = int(count)
        metrics[company_id].mou_until = valid_until

    signed = db.execute(
        select(MoU.company_id, func.max(MoU.signed_on))
        .where(MoU.company_id.in_(ids), MoU.signed_on.is_not(None))
        .group_by(MoU.company_id)
    ).all()
    signed_map = {row[0]: row[1] for row in signed}

    engagements = db.execute(
        select(
            Engagement.company_id,
            func.count(Engagement.id),
            func.max(Engagement.start_date),
        )
        .where(
            Engagement.company_id.in_(ids),
            Engagement.start_date >= cutoff_180.date(),
            Engagement.start_date <= now.date(),
        )
        .group_by(Engagement.company_id)
    ).all()
    eng_map = {row[0]: (int(row[1]), row[2]) for row in engagements}

    events = db.execute(
        select(Event.company_id, func.count(Event.id), func.max(Event.starts_at))
        .where(
            Event.company_id.in_(ids),
            Event.starts_at >= cutoff_180,
            Event.starts_at <= now,
            Event.status != "CANCELLED",
        )
        .group_by(Event.company_id)
    ).all()
    event_map = {row[0]: (int(row[1]), row[2]) for row in events}

    completed_followups = db.execute(
        select(FollowUp.company_id, func.max(FollowUp.completed_at))
        .where(FollowUp.company_id.in_(ids), FollowUp.completed_at.is_not(None))
        .group_by(FollowUp.company_id)
    ).all()
    followup_map = {row[0]: row[1] for row in completed_followups}

    open_enq = db.execute(
        select(Enquiry.company_id, Enquiry.priority, func.count(Enquiry.id))
        .where(Enquiry.company_id.in_(ids), Enquiry.status.in_(["OPEN", "IN_PROGRESS"]))
        .group_by(Enquiry.company_id, Enquiry.priority)
    ).all()
    enquiry_map: dict[int, dict[str, int]] = defaultdict(dict)
    for company_id, priority, count in open_enq:
        enquiry_map[company_id][priority] = int(count)

    for company_id in ids:
        item = metrics[company_id]
        eng_count, eng_last = eng_map.get(company_id, (0, None))
        event_count, event_last = event_map.get(company_id, (0, None))
        priorities = enquiry_map.get(company_id, {})
        item.engagements_180d = eng_count
        item.events_180d = event_count
        item.open_enquiries = sum(priorities.values())
        item.urgent_enquiries = priorities.get("URGENT", 0) + priorities.get("HIGH", 0)
        touch_candidates = [
            followup_map.get(company_id),
            _as_dt(eng_last),
            event_last,
            _as_dt(signed_map.get(company_id)),
        ]
        item.last_touch = max([t for t in touch_candidates if t is not None], default=None)
    return metrics


def score_health(company: Company, metrics: HealthMetrics) -> HealthOut:
    """Apply the fixed relationship-health weights to one company's metrics."""
    now = NOW()
    days_since = (now - metrics.last_touch).days if metrics.last_touch else 9999
    active_mous = metrics.active_mous
    open_count = metrics.open_enquiries
    urgent_count = metrics.urgent_enquiries

    factors: list[str] = []
    score = 0

    if days_since <= 30:
        score += 35
        factors.append("Touched in the last 30 days")
    elif days_since <= 60:
        score += 27
        factors.append("Touched in the last 60 days")
    elif days_since <= 90:
        score += 20
        factors.append("Touched in the last 90 days")
    elif days_since <= 150:
        score += 12
        factors.append("Touched in the last 150 days")
    elif days_since <= 365:
        score += 5
        factors.append("Quiet for over 5 months")
    else:
        factors.append("No touchpoint on record")

    if active_mous:
        score += 20
        factors.append(f"{active_mous} active MoU{'s' if active_mous != 1 else ''}")

    if metrics.engagements_180d:
        score += min(25, metrics.engagements_180d * 8)
        factors.append(f"{metrics.engagements_180d} engagement{'s' if metrics.engagements_180d != 1 else ''} in 180 days")

    if metrics.events_180d:
        score += 8
        factors.append("Recent joint event")

    if urgent_count:
        score -= min(10, urgent_count * 5)
    if open_count:
        score -= min(6, open_count * 2)
        factors.append(f"{open_count} open enquir{'ies' if open_count != 1 else 'y'}")
    elif urgent_count == 0:
        factors.append("No open enquiries")

    if company.tier == "STRATEGIC":
        score += 5
    elif company.tier == "PREFERRED":
        score += 3
    elif company.tier == "ACTIVE":
        score += 1

    if company.status in {"PAUSED", "BLACKLISTED"}:
        score = min(score, 15)
        factors.append(f"Relationship {company.status.lower()}")

    score = max(0, min(100, score))

    expiring_days = (metrics.mou_until - date.today()).days if metrics.mou_until else None
    if company.status in {"PAUSED", "BLACKLISTED"}:
        next_action = "Review whether this relationship should be re-activated"
    elif expiring_days is not None and 0 <= expiring_days <= 45:
        next_action = f"Renew MoU expiring in {expiring_days} days"
    elif urgent_count:
        next_action = "Resolve the high-priority enquiry"
    elif active_mous == 0:
        next_action = "Propose a new MoU to formalise the partnership"
    elif days_since > 90:
        next_action = "Schedule a reconnect call with the primary contact"
    elif company.tier == "STRATEGIC" and score < 75:
        next_action = "Plan a strategic account review"
    elif open_count:
        next_action = "Close the loop on open enquiries"
    else:
        next_action = "Maintain cadence — check in next month"

    return HealthOut(
        company_id=company.id,
        company_name=company.name,
        tier=company.tier,
        score=score,
        grade=_grade(score),
        last_touch=metrics.last_touch,
        active_mous=active_mous,
        engagements_180d=metrics.engagements_180d,
        open_enquiries=open_count,
        next_action=next_action,
        factors=factors,
    )


def health_for_companies(db: Session, company_ids: list[int] | None = None) -> dict[int, HealthOut]:
    """Compute health scores for companies with a fixed number of aggregate queries."""
    stmt = select(Company)
    if company_ids:
        stmt = stmt.where(Company.id.in_(company_ids))
    companies = db.scalars(stmt).all()
    if not companies:
        return {}
    metrics = metrics_for_companies(db, [company.id for company in companies])
    return {company.id: score_health(company, metrics[company.id]) for company in companies}


def health_for_company(db: Session, company_id: int) -> HealthOut:
    scores = health_for_companies(db, [company_id])
    if company_id not in scores:
        raise ValueError("Company not found")
    return scores[company_id]


# ---------------------------------------------------------------------------
# Insights
# ---------------------------------------------------------------------------
def build_insights(db: Session) -> list[Insight]:
    today = date.today()
    now = NOW()
    insights: list[Insight] = []

    # 1. MoUs expiring soon
    expiring = db.scalars(
        select(MoU)
        .options(selectinload(MoU.company), selectinload(MoU.college))
        .where(
            MoU.status == "ACTIVE",
            MoU.valid_until >= today,
            MoU.valid_until <= today + timedelta(days=45),
        )
        .order_by(MoU.valid_until)
        .limit(4)
    ).all()
    for mou in expiring:
        days = (mou.valid_until - today).days
        insights.append(
            Insight(
                id=f"mou-{mou.id}",
                severity="critical" if days <= 15 else "warning",
                category="MoU Renewal",
                title=f"{mou.company.name} × {mou.college.code} MoU expires in {days} days",
                detail=(
                    f"{mou.title} is valid until {mou.valid_until:%d %b %Y}. "
                    "Start the renewal conversation before the window closes."
                ),
                action="Open MoU",
                entity="mou",
                entity_id=mou.id,
                metric=days,
            )
        )

    # 2. Overdue follow-ups
    overdue_total = db.scalar(
        select(func.count()).select_from(FollowUp).where(
            FollowUp.status == "PENDING", FollowUp.due_at < now
        )
    ) or 0
    overdue = db.execute(
        select(FollowUp, Company.name)
        .outerjoin(Company, FollowUp.company_id == Company.id)
        .where(FollowUp.status == "PENDING", FollowUp.due_at < now)
        .order_by(FollowUp.due_at)
        .limit(5)
    ).all()
    if overdue:
        oldest = (now - overdue[0][0].due_at).days
        insights.append(
            Insight(
                id="overdue-followups",
                severity="critical" if oldest >= 7 else "warning",
                category="Follow-ups",
                title=f"{overdue_total} follow-up{'s' if overdue_total != 1 else ''} are overdue",
                detail=(
                    f"The oldest is {oldest} day{'s' if oldest != 1 else ''} late"
                    + (f" ({overdue[0][1]})" if overdue[0][1] else "")
                    + ". Clear the queue to keep relationship promises credible."
                ),
                action="View follow-ups",
                entity="followup",
                entity_id=overdue[0][0].id,
                metric=overdue_total,
            )
        )

    # 3. High-priority enquiries ageing beyond 3 days
    stale_priority = db.scalars(
        select(Enquiry)
        .where(
            Enquiry.status.in_(["OPEN", "IN_PROGRESS"]),
            Enquiry.priority.in_(["HIGH", "URGENT"]),
            Enquiry.created_at < now - timedelta(days=3),
        )
        .order_by(Enquiry.created_at)
        .limit(3)
    ).all()
    for enquiry in stale_priority:
        age = (now - enquiry.created_at).days
        insights.append(
            Insight(
                id=f"enquiry-{enquiry.id}",
                severity="critical" if enquiry.priority == "URGENT" else "warning",
                category="Enquiry SLA",
                title=f"{enquiry.priority.title()} enquiry ageing {age} days",
                detail=f"“{enquiry.subject}” has crossed the 3-day first-response target.",
                action="Open enquiry",
                entity="enquiry",
                entity_id=enquiry.id,
                metric=age,
            )
        )

    # 4. Strategic accounts needing attention
    health = health_for_companies(db)
    at_risk = sorted(
        [h for h in health.values() if h.tier == "STRATEGIC" and h.score < 55],
        key=lambda h: h.score,
    )
    for item in at_risk[:3]:
        insights.append(
            Insight(
                id=f"health-{item.company_id}",
                severity="warning",
                category="Account Health",
                title=f"{item.company_name} needs attention ({item.score}/100)",
                detail=f"Recommended next step: {item.next_action}.",
                action="Open company",
                entity="company",
                entity_id=item.company_id,
                metric=item.score,
            )
        )

    # 5. Colleges without any active MoU
    with_mou = select(MoU.college_id).where(MoU.status == "ACTIVE")
    uncovered = db.scalars(
        select(College).where(~College.id.in_(with_mou)).order_by(College.name).limit(3)
    ).all()
    for college in uncovered:
        insights.append(
            Insight(
                id=f"college-{college.id}",
                severity="info",
                category="Coverage Gap",
                title=f"{college.code} has no active MoU",
                detail=f"{college.name} is in the network but not covered by a formal partnership.",
                action="Open college",
                entity="college",
                entity_id=college.id,
            )
        )

    # 6. Event registration health
    upcoming = db.scalars(
        select(Event)
        .where(Event.status == "PLANNED", Event.starts_at >= now)
        .order_by(Event.starts_at)
        .limit(4)
    ).all()
    for event in upcoming:
        count = db.scalar(
            select(func.count()).select_from(Registration).where(Registration.event_id == event.id)
        ) or 0
        if event.capacity and count < max(3, int(event.capacity * 0.2)):
            insights.append(
                Insight(
                    id=f"event-{event.id}",
                    severity="info",
                    category="Event Pipeline",
                    title=f"{event.title} is under-subscribed",
                    detail=f"{count} of {event.capacity} seats filled. Promote it to the campus network.",
                    action="Open event",
                    entity="event",
                    entity_id=event.id,
                    metric=count,
                )
            )

    # 7. Positive signal
    strong = [h for h in health.values() if h.grade == "STRONG"]
    if strong:
        insights.append(
            Insight(
                id="healthy-accounts",
                severity="success",
                category="Momentum",
                title=f"{len(strong)} relationships are in strong health",
                detail="These accounts have recent touchpoints, active MoUs and live engagements. "
                       "Ask them for referrals or case-study participation.",
                action="View health radar",
                entity="health",
                metric=len(strong),
            )
        )

    order = {"critical": 0, "warning": 1, "info": 2, "success": 3}
    insights.sort(key=lambda i: (order[i.severity], -(i.metric or 0)))
    return insights[:12]


# ---------------------------------------------------------------------------
# Timelines and serialization helpers
# ---------------------------------------------------------------------------
def company_timeline(company: Company, enquiries: list[Enquiry] | None = None) -> list[TimelineItem]:
    items: list[TimelineItem] = []
    for followup in company.followups:
        when = followup.completed_at or followup.due_at
        items.append(
            TimelineItem(
                at=when,
                kind="followup",
                title=("Follow-up completed" if followup.completed_at else "Follow-up scheduled"),
                detail=f"{followup.type.title()} · {followup.notes or 'No notes'}",
            )
        )
    for mou in company.mous:
        items.append(
            TimelineItem(
                at=datetime.combine(mou.valid_from, time.min),
                kind="mou",
                title=f"MoU with {mou.college.code}",
                detail=f"{mou.status.title()} · valid to {mou.valid_until:%d %b %Y}",
            )
        )
    for engagement in company.engagements:
        when = _as_dt(engagement.start_date) or engagement.created_at
        items.append(
            TimelineItem(
                at=when,
                kind="engagement",
                title=engagement.title,
                detail=f"{engagement.type.title()} · {engagement.students_count} students · {engagement.status.title()}",
            )
        )
    for event in company.events:
        items.append(
            TimelineItem(
                at=event.starts_at,
                kind="event",
                title=event.title,
                detail=f"{event.type.replace('_', ' ').title()} · {event.status.title()}",
            )
        )
    for enquiry in (enquiries if enquiries is not None else company.enquiries):
        items.append(
            TimelineItem(
                at=enquiry.created_at,
                kind="enquiry",
                title=enquiry.subject,
                detail=f"{enquiry.priority.title()} priority · {enquiry.status.replace('_', ' ').title()}",
            )
        )
    items.sort(key=lambda i: i.at, reverse=True)
    return items[:30]


def college_timeline(college: College) -> list[TimelineItem]:
    items: list[TimelineItem] = []
    for mou in college.mous:
        items.append(
            TimelineItem(
                at=datetime.combine(mou.valid_from, time.min),
                kind="mou",
                title=f"MoU with {mou.company.name}",
                detail=f"{mou.status.title()} · valid to {mou.valid_until:%d %b %Y}",
            )
        )
    for engagement in college.engagements:
        when = _as_dt(engagement.start_date) or engagement.created_at
        items.append(
            TimelineItem(
                at=when,
                kind="engagement",
                title=engagement.title,
                detail=f"{engagement.company.name} · {engagement.students_count} students",
            )
        )
    for event in college.events:
        items.append(
            TimelineItem(
                at=event.starts_at,
                kind="event",
                title=event.title,
                detail=f"{event.type.replace('_', ' ').title()} · {event.status.title()}",
            )
        )
    items.sort(key=lambda i: i.at, reverse=True)
    return items[:30]


def audit(
    db: Session,
    user: User | None,
    action: str,
    entity: str,
    entity_id: int | None,
    summary: str,
    meta: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=user.id if user else None,
            actor_email=user.email if user else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            summary=summary,
            meta=meta,
        )
    )


def run_maintenance(db: Session) -> dict:
    """Idempotent housekeeping sweep: expire lapsed MoUs and close empty drafts."""
    today = date.today()
    expired = db.scalars(
        select(MoU).where(MoU.status == "ACTIVE", MoU.valid_until < today)
    ).all()
    for mou in expired:
        mou.status = "EXPIRED"
    if expired:
        audit(
            db,
            None,
            "MAINTENANCE",
            "mou",
            None,
            f"Auto-expired {len(expired)} MoU{'s' if len(expired) != 1 else ''} past validity",
        )
    db.commit()
    return {"mous_expired": len(expired), "ran_at": utcnow()}
