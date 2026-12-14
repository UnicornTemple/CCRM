"""Strategy Studio: what-if health simulation and MoU renewal brief generator.

Everything here is deterministic and explainable: the simulator reuses the exact
weights used by live relationship health, and the renewal brief is assembled
directly from the relationship graph.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .db import utcnow
from .models import Company, Contact, Engagement, Enquiry, Event, MoU
from .schemas import (
    BriefNextStep,
    HealthOut,
    MoUOut,
    Playbook,
    RenewalBrief,
    SimulationLevers,
    SimulationResult,
    SimulationStep,
)
from .services import HealthMetrics, health_for_company, metrics_for_companies, score_health

EFFORT_RANK = {"low": 0, "medium": 1, "high": 2}
ASSUMPTIONS = [
    "Uses the same weighted scoring rules as live relationship health.",
    "Assumes every simulated action is completed now and recorded against this partner.",
    "Engagement density and the event bonus count once inside the 180-day scoring window.",
    "Marginal impact is measured in the applied order: enquiry hygiene → reconnect → engagements → event → MoU.",
    "Simulation is non-destructive — no records are created or changed.",
]


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    return f"{count} {singular if count == 1 else (plural or f'{singular}s')}"


def _age_label(days: int) -> str:
    years = days // 365
    if years:
        return _plural(years, "year")
    months = days // 30
    if months:
        return _plural(months, "month")
    return "less than a month"

PLAYBOOKS = [
    Playbook(
        key="renewal_defence",
        title="Renewal defence",
        description="Formalise the agreement and re-open the relationship before the renewal window closes.",
        icon="shield",
        levers=SimulationLevers(add_mou=True, reconnect=True),
    ),
    Playbook(
        key="pipeline_push",
        title="Talent pipeline push",
        description="Create fresh student touchpoints with two engagements and a joint campus event.",
        icon="trend",
        levers=SimulationLevers(add_engagements=2, host_event=True),
    ),
    Playbook(
        key="win_back",
        title="Win-back",
        description="Clear the enquiry backlog and reconnect with the primary contact.",
        icon="refresh",
        levers=SimulationLevers(reconnect=True, resolve_enquiries=True),
    ),
    Playbook(
        key="full_court",
        title="Full-court press",
        description="MoU, engagements, event and enquiry hygiene combined into one recovery plan.",
        icon="sparkles",
        levers=SimulationLevers(
            add_mou=True, add_engagements=2, host_event=True, reconnect=True, resolve_enquiries=True
        ),
    ),
]


def simulate_company_health(db: Session, company_id: int, levers: SimulationLevers) -> SimulationResult:
    company = db.get(Company, company_id)
    if company is None:
        raise ValueError("Company not found")

    baseline_metrics = metrics_for_companies(db, [company_id])[company_id]
    baseline = score_health(company, baseline_metrics)
    current: HealthMetrics = replace(baseline_metrics)
    now = utcnow()
    today = date.today()
    steps: list[SimulationStep] = []

    def record(
        key: str,
        label: str,
        effort: str,
        before: HealthOut,
        after: HealthOut,
        rationale: str,
    ) -> None:
        steps.append(
            SimulationStep(
                key=key,
                label=label,
                points=after.score - before.score,
                effort=effort,  # type: ignore[arg-type]
                rationale=rationale,
            )
        )

    if levers.resolve_enquiries:
        before = score_health(company, current)
        cleared = current.open_enquiries
        urgent = current.urgent_enquiries
        current.open_enquiries = 0
        current.urgent_enquiries = 0
        after = score_health(company, current)
        rationale = (
            f"Clears {cleared} open enquir{'y' if cleared == 1 else 'ies'}"
            + (f" including {urgent} high-priority item{'s' if urgent != 1 else ''}" if urgent else "")
            + " and removes the score penalty."
            if cleared
            else "No open enquiries — nothing to clear."
        )
        record("resolve_enquiries", "Resolve open enquiries", "low", before, after, rationale)

    if levers.reconnect:
        before = score_health(company, current)
        current.last_touch = now
        after = score_health(company, current)
        rationale = (
            "A completed conversation today resets the recency component."
            if before.score != after.score
            else "Recency is already at its maximum for this relationship."
        )
        record("reconnect", "Reconnect with the primary contact", "low", before, after, rationale)

    if levers.add_engagements:
        before = score_health(company, current)
        current.engagements_180d += levers.add_engagements
        current.last_touch = now
        after = score_health(company, current)
        rationale = (
            f"Adds {levers.add_engagements} active or completed engagement"
            f"{'s' if levers.add_engagements != 1 else ''} inside the 180-day window"
            " and refreshes the last-touch date."
        )
        record(
            "add_engagements",
            f"Add {levers.add_engagements} student engagement"
            f"{'s' if levers.add_engagements != 1 else ''}",
            "medium",
            before,
            after,
            rationale,
        )

    if levers.host_event:
        before = score_health(company, current)
        current.events_180d += 1
        current.last_touch = now
        after = score_health(company, current)
        event_bonus_active = "Recent joint event" in before.factors
        rationale = (
            "The joint-event bonus is already active; the fresh touchpoint may still add recency."
            if event_bonus_active
            else "Adds a joint event inside the window and refreshes the last-touch date."
        )
        record("host_event", "Host a joint campus event", "medium", before, after, rationale)

    if levers.add_mou:
        before = score_health(company, current)
        current.active_mous += 1
        current.mou_until = today + timedelta(days=365)
        after = score_health(company, current)
        rationale = (
            f"Adds a formal agreement valid to {(today + timedelta(days=365)):%d %b %Y}."
            if current.active_mous == 1
            else "An active MoU is already on record; renewal protects continuity but does not add score again."
        )
        record("add_mou", "Formalise a new MoU", "high", before, after, rationale)

    projected = score_health(company, current)
    delta = projected.score - baseline.score
    recommended = sorted(
        [step for step in steps if step.points > 0],
        key=lambda step: (-step.points, EFFORT_RANK[step.effort]),
    )
    factors_added = [factor for factor in projected.factors if factor not in baseline.factors]
    factors_removed = [factor for factor in baseline.factors if factor not in projected.factors]

    risks: list[str] = []
    if company.status in {"PAUSED", "BLACKLISTED"}:
        risks.append(f"Relationship is {company.status.lower()}")
    if baseline_metrics.active_mous == 0:
        risks.append("No active MoU")
    elif baseline_metrics.mou_until and 0 <= (baseline_metrics.mou_until - today).days <= 45:
        risks.append(f"MoU expires in {(baseline_metrics.mou_until - today).days} days")
    if baseline_metrics.last_touch is None:
        risks.append("No touchpoint on record")
    elif (now - baseline_metrics.last_touch).days > 90:
        risks.append(f"No touchpoint in {(now - baseline_metrics.last_touch).days} days")
    if baseline_metrics.urgent_enquiries:
        risks.append(f"{baseline_metrics.urgent_enquiries} high-priority open enquiries")
    elif baseline_metrics.open_enquiries:
        risks.append(f"{baseline_metrics.open_enquiries} open enquiries")
    if not risks:
        risks.append("No structural risks detected in the current data")

    data_coverage = (
        "high"
        if baseline_metrics.active_mous and baseline_metrics.last_touch
        else "medium"
        if baseline_metrics.last_touch or baseline_metrics.engagements_180d
        else "low"
    )

    return SimulationResult(        company_id=company.id,
        company_name=company.name,
        levers=levers,
        baseline=baseline,
        projected=projected,
        delta=delta,
        steps=steps,
        recommended_plan=recommended,
        factors_added=factors_added,
        factors_removed=factors_removed,
        risks=risks,
        data_coverage=data_coverage,  # type: ignore[arg-type]
        assumptions=ASSUMPTIONS,
    )


def build_renewal_brief(db: Session, mou_id: int) -> RenewalBrief:
    mou = db.scalar(
        select(MoU)
        .options(selectinload(MoU.college), selectinload(MoU.company))
        .where(MoU.id == mou_id)
    )
    if mou is None:
        raise ValueError("MoU not found")
    company = mou.company
    college = mou.college
    today = date.today()
    now = utcnow()
    cutoff = today - timedelta(days=365)
    cutoff_dt = now - timedelta(days=365)

    health = health_for_company(db, company.id)
    engagements = db.scalars(
        select(Engagement)
        .where(
            Engagement.college_id == college.id,
            Engagement.company_id == company.id,
            Engagement.start_date >= cutoff,
            Engagement.status.in_(["ACTIVE", "COMPLETED"]),
        )
        .order_by(Engagement.start_date.desc())
    ).all()
    students = sum(engagement.students_count for engagement in engagements)
    event_count = db.scalar(
        select(func.count()).select_from(Event).where(
            Event.college_id == college.id,
            Event.company_id == company.id,
            Event.status == "COMPLETED",
            Event.starts_at >= cutoff_dt,
        )
    ) or 0
    open_enquiries = db.scalar(
        select(func.count()).select_from(Enquiry).where(
            Enquiry.college_id == college.id,
            Enquiry.company_id == company.id,
            Enquiry.status.in_(["OPEN", "IN_PROGRESS"]),
        )
    ) or 0
    primary_contact = db.scalar(
        select(Contact)
        .where(Contact.company_id == company.id)
        .order_by(Contact.is_primary.desc(), Contact.name)
    )
    recent = sum(1 for engagement in engagements if engagement.start_date and engagement.start_date >= today - timedelta(days=180))
    prior = len(engagements) - recent
    momentum = "rising" if recent > prior else "cooling" if recent < prior else "steady"

    days_to_expiry = (mou.valid_until - today).days
    anchor = mou.signed_on or mou.valid_from
    relationship_age_days = max(0, (today - anchor).days)
    if health.grade == "AT_RISK" or days_to_expiry <= 30 or mou.status not in {"ACTIVE", "DRAFT"}:
        risk_level = "high"
    elif health.grade == "WARM" or days_to_expiry <= 60 or open_enquiries > 0:
        risk_level = "medium"
    else:
        risk_level = "low"

    if days_to_expiry > 0:
        expiry_phrase = f"expires in {days_to_expiry} days"
    elif days_to_expiry == 0:
        expiry_phrase = "expires today"
    else:
        expiry_phrase = f"expired {abs(days_to_expiry)} days ago"
    summary = (
        f"{company.name} and {college.name} have engaged {students} students across "
        f"{_plural(len(engagements), 'initiative')} in the last 12 months. Relationship health is "
        f"{health.score}/100 ({health.grade.replace('_', ' ').title()}), and the MoU {expiry_phrase}."
    )

    highlights: list[str] = []
    if engagements:
        highlights.append(
            f"{students} students engaged across {_plural(len(engagements), 'initiative')} in the last 12 months"
        )
    else:
        highlights.append("No student engagements recorded in the last 12 months")
    if event_count:
        highlights.append(f"{_plural(int(event_count), 'joint event')} delivered in the last 12 months")
    highlights.append(f"Health score {health.score}/100 ({health.grade.replace('_', ' ').title()})")
    highlights.append(f"Relationship running for {_age_label(relationship_age_days)}")
    if primary_contact:
        highlights.append(
            f"Primary contact: {primary_contact.name}"
            + (f" · {primary_contact.designation}" if primary_contact.designation else "")
        )

    talking_points: list[str] = []
    if engagements:
        top = engagements[0]
        talking_points.append(
            f"Build on “{top.title}” ({top.students_count} students) and discuss expanding it next cycle."
        )
    else:
        talking_points.append("Agree a first joint engagement for the upcoming academic year.")
    if event_count:
        talking_points.append(f"Turn {event_count} past event{'s' if event_count != 1 else ''} into an annual flagship programme.")
    if days_to_expiry <= 60:
        talking_points.append("Confirm renewal intent and start legal review before the expiry window.")
    if open_enquiries:
        talking_points.append(f"Close {open_enquiries} open enquir{'y' if open_enquiries == 1 else 'ies'} before signing.")
    if health.score < 45:
        talking_points.append("Propose a 90-day recovery plan with monthly relationship check-ins.")
    if company.tier == "STRATEGIC":
        talking_points.append("Explore a Centre of Excellence, joint lab or applied research track.")
    talking_points.append("Confirm placement and internship targets for the next graduating batch.")

    scope: list[str] = []
    if mou.scope:
        scope.append(mou.scope.strip())
    scope.append(f"Annual internship pipeline — target {max(10, students or 10)} students")
    scope.append("Campus placement drive for the next graduating batch")
    scope.append("Joint hackathon or guest-lecture series")
    if company.tier == "STRATEGIC" or health.grade == "STRONG":
        scope.append("Faculty development and applied research collaboration")
    scope.append("Quarterly relationship review with the primary contact")
    recommended_scope = list(dict.fromkeys(scope))[:5]

    owner = company.owner.name if company.owner else "Relationship team"
    contact_name = primary_contact.name if primary_contact else "the primary contact"
    next_steps = [
        BriefNextStep(action=f"Share this brief with {contact_name}", owner=owner, due=today + timedelta(days=3)),
        BriefNextStep(action="Confirm scope and student targets", owner=owner, due=today + timedelta(days=5)),
        BriefNextStep(action="Schedule the renewal meeting", owner=owner, due=today + timedelta(days=10)),
    ]
    if open_enquiries:
        next_steps.insert(
            2,
            BriefNextStep(
                action=f"Resolve {open_enquiries} open enquir{'y' if open_enquiries == 1 else 'ies'}",
                owner=owner,
                due=today + timedelta(days=7),
            ),
        )
    review_due = min(today + timedelta(days=21), mou.valid_until - timedelta(days=7))
    if review_due < today:
        review_due = today + timedelta(days=7)
    next_steps.append(
        BriefNextStep(action="Legal review and signature", owner="Legal / relationship team", due=review_due)
    )

    return RenewalBrief(
        mou=MoUOut.model_validate(mou),
        health=health,
        days_to_expiry=days_to_expiry,
        relationship_age_days=relationship_age_days,
        engagement_count=len(engagements),
        students_impacted=students,
        event_count=int(event_count),
        open_enquiries=int(open_enquiries),
        momentum=momentum,  # type: ignore[arg-type]
        risk_level=risk_level,  # type: ignore[arg-type]
        summary=summary,
        highlights=highlights,
        talking_points=talking_points,
        recommended_scope=recommended_scope,
        next_steps=next_steps,
    )


def brief_to_markdown(brief: RenewalBrief) -> str:
    mou = brief.mou
    lines = [
        f"# MoU Renewal Brief — {mou.title}",
        "",
        f"**{mou.company.name if mou.company else 'Company'} × {mou.college.name if mou.college else 'College'}**",
        "",
        f"> {brief.summary}",
        "",
        f"- **Status:** {mou.status.title()}",
        f"- **Valid until:** {mou.valid_until:%d %b %Y} ({brief.days_to_expiry} days)",
        f"- **Relationship health:** {brief.health.score}/100 ({brief.health.grade.replace('_', ' ').title()})",
        f"- **Risk level:** {brief.risk_level.title()}",
        f"- **Momentum:** {brief.momentum.title()}",
        "",
        "## Relationship snapshot",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Students impacted (12m) | {brief.students_impacted} |",
        f"| Engagements (12m) | {brief.engagement_count} |",
        f"| Joint events (12m) | {brief.event_count} |",
        f"| Open enquiries | {brief.open_enquiries} |",
        f"| Relationship age | {_age_label(brief.relationship_age_days)} |",
        "",
        "## Highlights",
        "",
        *[f"- {item}" for item in brief.highlights],
        "",
        "## Talking points",
        "",
        *[f"- {item}" for item in brief.talking_points],
        "",
        "## Recommended scope",
        "",
        *[f"- {item}" for item in brief.recommended_scope],
        "",
        "## Next steps",
        "",
        "| Action | Owner | Due |",
        "| --- | --- | --- |",
        *[f"| {step.action} | {step.owner} | {step.due:%d %b %Y} |" for step in brief.next_steps],
        "",
        "---",
        f"_Generated by Nexus CCRM Strategy Studio on {date.today():%d %b %Y}._",
        "",
    ]
    return "\n".join(lines)
