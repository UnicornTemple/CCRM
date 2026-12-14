"""Enquiry routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Company, Contact, Enquiry, User
from ..schemas import EnquiryCreate, EnquiryOut, EnquiryUpdate, Page
from ..serializers import enquiry_outs
from ..services import audit

router = APIRouter(prefix="/api/enquiries", tags=["enquiries"])


@router.get("", response_model=Page[EnquiryOut], summary="List enquiries")
def list_enquiries(
    params: PageParams = Depends(),
    q: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    source: str | None = None,
    college_id: int | None = None,
    company_id: int | None = None,
    owner_id: int | None = None,
    overdue: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Enquiry).options(
        selectinload(Enquiry.college),
        selectinload(Enquiry.company),
        selectinload(Enquiry.contact),
        selectinload(Enquiry.owner),
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Enquiry.subject.ilike(like), Enquiry.description.ilike(like)))
    if status_filter:
        stmt = stmt.where(Enquiry.status == status_filter.upper())
    if priority:
        stmt = stmt.where(Enquiry.priority == priority.upper())
    if source:
        stmt = stmt.where(Enquiry.source == source.upper())
    if college_id:
        stmt = stmt.where(Enquiry.college_id == college_id)
    if company_id:
        stmt = stmt.where(Enquiry.company_id == company_id)
    if owner_id:
        stmt = stmt.where(Enquiry.owner_id == owner_id)
    if overdue:
        stmt = stmt.where(
            Enquiry.due_date < date.today(), Enquiry.status.in_(["OPEN", "IN_PROGRESS"])
        )
    stmt = apply_sort(stmt, Enquiry, params, {"created_at", "due_date", "priority", "subject", "updated_at"}, "created_at")
    enquiries, total, pages = paginate(db, stmt, params)
    return Page(items=enquiry_outs(db, enquiries), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


def _validate_refs(
    db: Session,
    college_id: int | None,
    company_id: int | None,
    contact_id: int | None,
) -> None:
    if college_id is not None:
        get_or_404(db, College, college_id, "College")
    if company_id is not None:
        get_or_404(db, Company, company_id, "Company")
    if contact_id is not None:
        contact = get_or_404(db, Contact, contact_id, "Contact")
        if company_id is not None and contact.company_id != company_id:
            raise HTTPException(status_code=422, detail="Contact does not belong to the selected company")


@router.post("", response_model=EnquiryOut, status_code=201, summary="Raise an enquiry")
def create_enquiry(
    payload: EnquiryCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    _validate_refs(db, payload.college_id, payload.company_id, payload.contact_id)
    data = payload.model_dump()
    if data.get("owner_id") is None:
        data["owner_id"] = actor.id
    enquiry = Enquiry(**data)
    db.add(enquiry)
    db.flush()
    audit(db, actor, "CREATE", "enquiry", enquiry.id, f"Raised enquiry “{enquiry.subject}” ({enquiry.priority})")
    db.commit()
    enquiry = db.scalar(
        select(Enquiry)
        .options(
            selectinload(Enquiry.college),
            selectinload(Enquiry.company),
            selectinload(Enquiry.contact),
            selectinload(Enquiry.owner),
        )
        .where(Enquiry.id == enquiry.id)
    )
    return enquiry_outs(db, [enquiry])[0]


@router.get("/{enquiry_id}", response_model=EnquiryOut, summary="Get an enquiry")
def get_enquiry(enquiry_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    enquiry = db.scalar(
        select(Enquiry)
        .options(
            selectinload(Enquiry.college),
            selectinload(Enquiry.company),
            selectinload(Enquiry.contact),
            selectinload(Enquiry.owner),
        )
        .where(Enquiry.id == enquiry_id)
    )
    if enquiry is None:
        get_or_404(db, Enquiry, enquiry_id, "Enquiry")
    return enquiry_outs(db, [enquiry])[0]


@router.patch("/{enquiry_id}", response_model=EnquiryOut, summary="Update an enquiry")
def update_enquiry(
    enquiry_id: int,
    payload: EnquiryUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    enquiry = get_or_404(db, Enquiry, enquiry_id, "Enquiry")
    data = payload.model_dump(exclude_unset=True)
    _validate_refs(
        db,
        data.get("college_id", enquiry.college_id),
        data.get("company_id", enquiry.company_id),
        data.get("contact_id", enquiry.contact_id),
    )
    previous_status = enquiry.status
    for field, value in data.items():
        setattr(enquiry, field, value)
    summary = f"Updated enquiry “{enquiry.subject}”"
    if enquiry.status != previous_status:
        summary += f" ({previous_status} → {enquiry.status})"
    audit(db, actor, "UPDATE", "enquiry", enquiry.id, summary)
    db.commit()
    db.refresh(enquiry)
    return enquiry_outs(db, [enquiry])[0]


@router.delete("/{enquiry_id}", status_code=204, summary="Delete an enquiry")
def delete_enquiry(
    enquiry_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    enquiry = get_or_404(db, Enquiry, enquiry_id, "Enquiry")
    audit(db, actor, "DELETE", "enquiry", enquiry.id, f"Deleted enquiry “{enquiry.subject}”")
    db.delete(enquiry)
    db.commit()
    return None
