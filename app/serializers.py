"""Bulk serialization helpers to keep list endpoints free of N+1 queries."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import College, Company, Contact, Engagement, Enquiry, Event, FollowUp, MoU, Registration
from .schemas import (
    CollegeOut,
    CompanyOut,
    ContactOut,
    EngagementOut,
    EnquiryOut,
    EventOut,
    FollowUpOut,
    MoUOut,
)
from .services import health_for_companies


def college_outs(db: Session, colleges: list[College]) -> list[CollegeOut]:
    if not colleges:
        return []
    ids = [c.id for c in colleges]
    mou_rows = db.execute(
        select(MoU.college_id, MoU.status, func.count(MoU.id)).where(MoU.college_id.in_(ids)).group_by(MoU.college_id, MoU.status)
    ).all()
    mou_totals: dict[int, int] = defaultdict(int)
    mou_active: dict[int, int] = defaultdict(int)
    for college_id, mou_status, count in mou_rows:
        mou_totals[college_id] += int(count)
        if mou_status == "ACTIVE":
            mou_active[college_id] += int(count)
    eng = dict(
        db.execute(
            select(Engagement.college_id, func.count(Engagement.id)).where(Engagement.college_id.in_(ids)).group_by(Engagement.college_id)
        ).all()
    )
    evt = dict(
        db.execute(select(Event.college_id, func.count(Event.id)).where(Event.college_id.in_(ids)).group_by(Event.college_id)).all()
    )
    enq = dict(
        db.execute(
            select(Enquiry.college_id, func.count(Enquiry.id))
            .where(Enquiry.college_id.in_(ids), Enquiry.status.in_(["OPEN", "IN_PROGRESS"]))
            .group_by(Enquiry.college_id)
        ).all()
    )
    out = []
    for college in colleges:
        out.append(
            CollegeOut.model_validate(college).model_copy(
                update={
                    "mou_count": mou_totals.get(college.id, 0),
                    "active_mou_count": mou_active.get(college.id, 0),
                    "engagement_count": int(eng.get(college.id, 0)),
                    "event_count": int(evt.get(college.id, 0)),
                    "open_enquiry_count": int(enq.get(college.id, 0)),
                }
            )
        )
    return out


def company_outs(db: Session, companies: list[Company], with_health: bool = True) -> list[CompanyOut]:
    if not companies:
        return []
    ids = [c.id for c in companies]
    contacts = dict(
        db.execute(select(Contact.company_id, func.count(Contact.id)).where(Contact.company_id.in_(ids)).group_by(Contact.company_id)).all()
    )
    mous = dict(
        db.execute(
            select(MoU.company_id, func.count(MoU.id))
            .where(MoU.company_id.in_(ids), MoU.status == "ACTIVE")
            .group_by(MoU.company_id)
        ).all()
    )
    enquiries = dict(
        db.execute(
            select(Enquiry.company_id, func.count(Enquiry.id))
            .where(Enquiry.company_id.in_(ids), Enquiry.status.in_(["OPEN", "IN_PROGRESS"]))
            .group_by(Enquiry.company_id)
        ).all()
    )
    engagements = dict(
        db.execute(
            select(Engagement.company_id, func.count(Engagement.id)).where(Engagement.company_id.in_(ids)).group_by(Engagement.company_id)
        ).all()
    )
    health = health_for_companies(db, ids) if with_health else {}
    out = []
    for company in companies:
        card = health.get(company.id)
        out.append(
            CompanyOut.model_validate(company).model_copy(
                update={
                    "contact_count": int(contacts.get(company.id, 0)),
                    "active_mou_count": int(mous.get(company.id, 0)),
                    "open_enquiry_count": int(enquiries.get(company.id, 0)),
                    "engagement_count": int(engagements.get(company.id, 0)),
                    "health_score": card.score if card else None,
                    "health_grade": card.grade if card else None,
                    "last_touch": card.last_touch if card else None,
                    "next_action": card.next_action if card else None,
                }
            )
        )
    return out


def event_outs(db: Session, events: list[Event]) -> list[EventOut]:
    if not events:
        return []
    ids = [e.id for e in events]
    counts = dict(
        db.execute(select(Registration.event_id, func.count(Registration.id)).where(Registration.event_id.in_(ids)).group_by(Registration.event_id)).all()
    )
    return [
        EventOut.model_validate(event).model_copy(update={"registered_count": int(counts.get(event.id, 0))})
        for event in events
    ]


def enquiry_outs(db: Session, enquiries: list[Enquiry]) -> list[EnquiryOut]:
    if not enquiries:
        return []
    ids = [e.id for e in enquiries]
    counts = dict(
        db.execute(select(FollowUp.enquiry_id, func.count(FollowUp.id)).where(FollowUp.enquiry_id.in_(ids)).group_by(FollowUp.enquiry_id)).all()
    )
    return [
        EnquiryOut.model_validate(enquiry).model_copy(update={"followup_count": int(counts.get(enquiry.id, 0))})
        for enquiry in enquiries
    ]


def engagement_outs(engagements: list[Engagement]) -> list[EngagementOut]:
    return [EngagementOut.model_validate(engagement) for engagement in engagements]


def mou_outs(mous: list[MoU]) -> list[MoUOut]:
    return [MoUOut.model_validate(mou) for mou in mous]


def contact_outs(contacts: list[Contact]) -> list[ContactOut]:
    return [ContactOut.model_validate(contact) for contact in contacts]


def followup_outs(followups: list[FollowUp]) -> list[FollowUpOut]:
    return [FollowUpOut.model_validate(f) for f in followups]
