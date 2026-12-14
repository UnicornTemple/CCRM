"""Event and registration routes."""

from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db, utcnow
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Company, Event, Registration, User
from ..schemas import (
    EventCreate,
    EventDetail,
    EventOut,
    EventUpdate,
    Page,
    RegistrationCreate,
    RegistrationOut,
    RegistrationUpdate,
)
from ..serializers import event_outs
from ..services import audit

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("", response_model=Page[EventOut], summary="List events")
def list_events(
    params: PageParams = Depends(),
    q: str | None = None,
    status_filter: str | None = None,
    type: str | None = None,
    mode: str | None = None,
    upcoming: bool | None = None,
    college_id: int | None = None,
    company_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Event).options(
        selectinload(Event.college), selectinload(Event.company)
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Event.title.ilike(like), Event.venue.ilike(like)))
    if status_filter:
        stmt = stmt.where(Event.status == status_filter.upper())
    if type:
        stmt = stmt.where(Event.type == type.upper())
    if mode:
        stmt = stmt.where(Event.mode == mode.upper())
    if upcoming:
        stmt = stmt.where(Event.starts_at >= utcnow(), Event.status.in_(["PLANNED", "ONGOING"]))
    if college_id:
        stmt = stmt.where(Event.college_id == college_id)
    if company_id:
        stmt = stmt.where(Event.company_id == company_id)
    stmt = apply_sort(stmt, Event, params, {"starts_at", "title", "created_at", "status"}, "starts_at")
    events, total, pages = paginate(db, stmt, params)
    return Page(items=event_outs(db, events), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


def _validate_parties(db: Session, college_id: int | None, company_id: int | None) -> None:
    if college_id is not None:
        get_or_404(db, College, college_id, "College")
    if company_id is not None:
        get_or_404(db, Company, company_id, "Company")


@router.post("", response_model=EventOut, status_code=201, summary="Create an event")
def create_event(
    payload: EventCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    _validate_parties(db, payload.college_id, payload.company_id)
    event = Event(**payload.model_dump(), created_by_id=actor.id)
    db.add(event)
    db.flush()
    audit(db, actor, "CREATE", "event", event.id, f"Scheduled {event.type.replace('_', ' ').lower()} “{event.title}”")
    db.commit()
    event = db.scalar(
        select(Event).options(selectinload(Event.college), selectinload(Event.company)).where(Event.id == event.id)
    )
    return event_outs(db, [event])[0]


@router.get("/{event_id}", response_model=EventDetail, summary="Event with registrations")
def get_event(event_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    event = db.scalar(
        select(Event)
        .options(selectinload(Event.college), selectinload(Event.company), selectinload(Event.registrations))
        .where(Event.id == event_id)
    )
    if event is None:
        get_or_404(db, Event, event_id, "Event")
    registrations = sorted(event.registrations, key=lambda r: r.created_at, reverse=True)
    return EventDetail(
        event=event_outs(db, [event])[0],
        registrations=[RegistrationOut.model_validate(r) for r in registrations],
    )


@router.patch("/{event_id}", response_model=EventOut, summary="Update an event")
def update_event(
    event_id: int,
    payload: EventUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    event = get_or_404(db, Event, event_id, "Event")
    data = payload.model_dump(exclude_unset=True)
    if "college_id" in data or "company_id" in data:
        _validate_parties(db, data.get("college_id", event.college_id), data.get("company_id", event.company_id))
    if data.get("starts_at") and data.get("ends_at") and data["ends_at"] < data["starts_at"]:
        raise HTTPException(status_code=422, detail="ends_at must be after starts_at")
    if data.get("capacity"):
        confirmed = db.scalar(
            select(func.count()).select_from(Registration).where(
                Registration.event_id == event_id,
                Registration.status.in_(["REGISTERED", "ATTENDED"]),
            )
        ) or 0
        if data["capacity"] < confirmed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Capacity cannot be lower than the {confirmed} confirmed registrations",
            )
    for field, value in data.items():
        setattr(event, field, value)
    audit(db, actor, "UPDATE", "event", event.id, f"Updated event “{event.title}”")
    db.commit()
    db.refresh(event)
    return event_outs(db, [event])[0]


@router.delete("/{event_id}", status_code=204, summary="Delete an event")
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    event = get_or_404(db, Event, event_id, "Event")
    audit(db, actor, "DELETE", "event", event.id, f"Deleted event “{event.title}”")
    db.delete(event)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Registrations
# ---------------------------------------------------------------------------
@router.get("/{event_id}/registrations", response_model=Page[RegistrationOut], summary="Event registrations")
def list_registrations(
    event_id: int,
    params: PageParams = Depends(),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    get_or_404(db, Event, event_id, "Event")
    stmt = select(Registration).where(Registration.event_id == event_id).order_by(Registration.created_at.desc())
    registrations, total, pages = paginate(db, stmt, params)
    return Page(items=[RegistrationOut.model_validate(r) for r in registrations], total=total,
                page=params.page, page_size=params.page_size, pages=pages)


@router.post("/{event_id}/registrations", response_model=RegistrationOut, status_code=201, summary="Register a student")
def create_registration(
    event_id: int,
    payload: RegistrationCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    event = get_or_404(db, Event, event_id, "Event")
    if payload.college_id is not None:
        get_or_404(db, College, payload.college_id, "College")
    existing = db.scalar(
        select(Registration).where(
            Registration.event_id == event_id,
            Registration.student_email == payload.student_email.strip().lower(),
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This student is already registered")
    if event.capacity and payload.status != "WAITLISTED":
        count = db.scalar(
            select(func.count()).select_from(Registration).where(
                Registration.event_id == event_id, Registration.status.in_(["REGISTERED", "ATTENDED"])
            )
        ) or 0
        if count >= event.capacity:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Event is at capacity; use waitlist")
    registration = Registration(
        event_id=event_id,
        student_name=payload.student_name.strip(),
        student_email=payload.student_email.strip().lower(),
        college_id=payload.college_id,
        status=payload.status,
    )
    db.add(registration)
    db.flush()
    audit(db, actor, "CREATE", "registration", registration.id, f"Registered {registration.student_name} for {event.title}")
    db.commit()
    db.refresh(registration)
    return registration


@router.patch("/{event_id}/registrations/{registration_id}", response_model=RegistrationOut, summary="Update registration status")
def update_registration(
    event_id: int,
    registration_id: int,
    payload: RegistrationUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    registration = get_or_404(db, Registration, registration_id, "Registration")
    if registration.event_id != event_id:
        raise HTTPException(status_code=404, detail="Registration does not belong to this event")
    data = payload.model_dump(exclude_unset=True)
    new_status = data.get("status", registration.status)
    if new_status in {"REGISTERED", "ATTENDED"} and registration.event.capacity:
        confirmed = db.scalar(
            select(func.count()).select_from(Registration).where(
                Registration.event_id == event_id,
                Registration.status.in_(["REGISTERED", "ATTENDED"]),
                Registration.id != registration.id,
            )
        ) or 0
        if confirmed >= registration.event.capacity:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Event is at capacity")
    for field, value in data.items():
        if field == "student_email" and value:
            value = value.strip().lower()
        setattr(registration, field, value)
    audit(db, actor, "UPDATE", "registration", registration.id, f"Updated registration {registration.student_name}")
    db.commit()
    db.refresh(registration)
    return registration


@router.delete("/{event_id}/registrations/{registration_id}", status_code=204, summary="Cancel a registration")
def delete_registration(
    event_id: int,
    registration_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    registration = get_or_404(db, Registration, registration_id, "Registration")
    if registration.event_id != event_id:
        raise HTTPException(status_code=404, detail="Registration does not belong to this event")
    audit(db, actor, "DELETE", "registration", registration.id, f"Cancelled registration {registration.student_name}")
    db.delete(registration)
    db.commit()
    return None
