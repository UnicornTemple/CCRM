"""Global search across the relationship graph."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import College, Company, Contact, Engagement, Enquiry, Event, MoU, User
from ..schemas import SearchHit, SearchResponse

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("", response_model=SearchResponse, summary="Unified search (command palette)")
def search(
    q: str = Query(min_length=2, max_length=80),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    started = time.perf_counter()
    like = f"%{q.strip()}%"
    hits: list[SearchHit] = []

    companies = db.scalars(
        select(Company).where(or_(Company.name.ilike(like), Company.industry.ilike(like))).limit(limit)
    ).all()
    for c in companies:
        hits.append(SearchHit(kind="company", id=c.id, title=c.name, subtitle=f"{c.industry} · {c.tier.title()}"))

    colleges = db.scalars(
        select(College).where(
            or_(College.name.ilike(like), College.code.ilike(like), College.city.ilike(like))
        ).limit(limit)
    ).all()
    for c in colleges:
        hits.append(SearchHit(kind="college", id=c.id, title=c.name, subtitle=f"{c.code} · {c.city}"))

    contacts = db.execute(
        select(Contact, Company.name)
        .join(Company, Contact.company_id == Company.id)
        .where(or_(Contact.name.ilike(like), Contact.email.ilike(like), Contact.designation.ilike(like)))
        .limit(limit)
    ).all()
    for contact, company_name in contacts:
        hits.append(
            SearchHit(
                kind="contact",
                id=contact.id,
                title=contact.name,
                subtitle=f"{contact.designation or 'Contact'} · {company_name}",
            )
        )

    mous = db.execute(
        select(MoU, Company.name, College.code)
        .join(Company, MoU.company_id == Company.id)
        .join(College, MoU.college_id == College.id)
        .where(MoU.title.ilike(like))
        .limit(limit)
    ).all()
    for mou, company_name, college_code in mous:
        hits.append(
            SearchHit(kind="mou", id=mou.id, title=mou.title, subtitle=f"{company_name} × {college_code} · {mou.status}")
        )

    events = db.scalars(
        select(Event).where(or_(Event.title.ilike(like), Event.venue.ilike(like))).limit(limit)
    ).all()
    for e in events:
        hits.append(
            SearchHit(
                kind="event",
                id=e.id,
                title=e.title,
                subtitle=f"{e.type.replace('_', ' ').title()} · {e.starts_at:%d %b %Y}",
            )
        )

    enquiries = db.scalars(
        select(Enquiry).where(or_(Enquiry.subject.ilike(like), Enquiry.description.ilike(like))).limit(limit)
    ).all()
    for e in enquiries:
        hits.append(
            SearchHit(kind="enquiry", id=e.id, title=e.subject, subtitle=f"{e.priority.title()} · {e.status.replace('_', ' ').title()}")
        )

    engagements = db.scalars(
        select(Engagement)
        .where(or_(Engagement.title.ilike(like), Engagement.notes.ilike(like)))
        .limit(limit)
    ).all()
    for e in engagements:
        hits.append(
            SearchHit(
                kind="engagement",
                id=e.id,
                title=e.title,
                subtitle=f"{e.type.replace('_', ' ').title()} · {e.students_count} students · {e.status.title()}",
            )
        )

    took_ms = int((time.perf_counter() - started) * 1000)
    return SearchResponse(query=q, hits=hits, took_ms=took_ms)
