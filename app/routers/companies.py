"""Company and contact routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import Company, Contact, Engagement, Enquiry, Event, FollowUp, MoU, User
from ..schemas import (
    CompanyCreate,
    CompanyDetail,
    CompanyOut,
    CompanyUpdate,
    ContactCreate,
    ContactOut,
    ContactUpdate,
    Page,
)
from ..serializers import (
    company_outs,
    contact_outs,
    engagement_outs,
    enquiry_outs,
    event_outs,
    followup_outs,
    mou_outs,
)
from ..services import audit, company_timeline, health_for_company

router = APIRouter(prefix="/api/companies", tags=["companies"])
contacts_router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("", response_model=Page[CompanyOut], summary="List companies with relationship health")
def list_companies(
    params: PageParams = Depends(),
    q: str | None = None,
    tier: str | None = None,
    status_filter: str | None = None,
    industry: str | None = None,
    owner_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Company).options(selectinload(Company.owner))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Company.name.ilike(like),
                Company.industry.ilike(like),
                Company.hq_city.ilike(like),
            )
        )
    if tier:
        stmt = stmt.where(Company.tier == tier.upper())
    if status_filter:
        stmt = stmt.where(Company.status == status_filter.upper())
    if industry:
        stmt = stmt.where(Company.industry == industry)
    if owner_id:
        stmt = stmt.where(Company.owner_id == owner_id)
    stmt = apply_sort(stmt, Company, params, {"name", "tier", "industry", "created_at", "updated_at"}, "name")
    companies, total, pages = paginate(db, stmt, params)
    return Page(items=company_outs(db, companies), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


@router.post("", response_model=CompanyOut, status_code=201, summary="Create a company")
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    name = payload.name.strip()
    if db.scalar(select(Company).where(Company.name == name)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Company {name} already exists")
    if payload.owner_id is not None and db.get(User, payload.owner_id) is None:
        raise HTTPException(status_code=422, detail="Unknown owner")
    company = Company(**payload.model_dump(exclude={"name"}), name=name)
    db.add(company)
    db.flush()
    audit(db, actor, "CREATE", "company", company.id, f"Added company {company.name} ({company.tier})")
    db.commit()
    db.refresh(company)
    return company_outs(db, [company])[0]


@router.get("/{company_id}", response_model=CompanyDetail, summary="Company 360° profile")
def get_company(
    company_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    company = db.scalar(
        select(Company)
        .options(
            selectinload(Company.owner),
            selectinload(Company.contacts),
            selectinload(Company.mous).selectinload(MoU.college),
            selectinload(Company.engagements).selectinload(Engagement.college),
            selectinload(Company.events).selectinload(Event.college),
            selectinload(Company.followups).selectinload(FollowUp.owner),
        )
        .where(Company.id == company_id)
    )
    if company is None:
        get_or_404(db, Company, company_id, "Company")
    enquiries = db.scalars(
        select(Enquiry)
        .options(selectinload(Enquiry.college), selectinload(Enquiry.owner), selectinload(Enquiry.contact))
        .where(Enquiry.company_id == company_id)
        .order_by(Enquiry.created_at.desc())
        .limit(25)
    ).all()
    health = health_for_company(db, company_id)
    return CompanyDetail(
        company=company_outs(db, [company])[0],
        health=health,
        contacts=contact_outs(sorted(company.contacts, key=lambda c: (not c.is_primary, c.name))),
        mous=mou_outs(company.mous),
        engagements=engagement_outs(list(company.engagements)),
        events=event_outs(db, list(company.events)),
        enquiries=enquiry_outs(db, list(enquiries)),
        followups=followup_outs(sorted(company.followups, key=lambda f: f.due_at, reverse=True)[:15]),
        timeline=company_timeline(company, list(enquiries)),
    )


@router.patch("/{company_id}", response_model=CompanyOut, summary="Update a company")
def update_company(
    company_id: int,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    company = get_or_404(db, Company, company_id, "Company")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        data["name"] = data["name"].strip()
        clash = db.scalar(select(Company).where(Company.name == data["name"], Company.id != company_id))
        if clash:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Company {data['name']} already exists")
    if data.get("owner_id") is not None and db.get(User, data["owner_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown owner")
    for field, value in data.items():
        setattr(company, field, value)
    audit(db, actor, "UPDATE", "company", company.id, f"Updated company {company.name}")
    db.commit()
    db.refresh(company)
    return company_outs(db, [company])[0]


@router.delete("/{company_id}", status_code=204, summary="Delete a company")
def delete_company(
    company_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    company = get_or_404(db, Company, company_id, "Company")
    audit(db, actor, "DELETE", "company", company.id, f"Deleted company {company.name}")
    db.delete(company)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------
@contacts_router.get("", response_model=Page[ContactOut], summary="List contacts")
def list_contacts(
    params: PageParams = Depends(),
    q: str | None = None,
    company_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(Contact).options(selectinload(Contact.company))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Contact.name.ilike(like), Contact.email.ilike(like), Contact.designation.ilike(like))
        )
    if company_id:
        stmt = stmt.where(Contact.company_id == company_id)
    stmt = apply_sort(stmt, Contact, params, {"name", "created_at"}, "name")
    contacts, total, pages = paginate(db, stmt, params)
    return Page(items=contact_outs(contacts), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


@contacts_router.get("/{contact_id}", response_model=ContactOut, summary="Get a contact")
def get_contact(contact_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    contact = db.scalar(
        select(Contact).options(selectinload(Contact.company)).where(Contact.id == contact_id)
    )
    if contact is None:
        get_or_404(db, Contact, contact_id, "Contact")
    return contact_outs([contact])[0]


@contacts_router.post("", response_model=ContactOut, status_code=201, summary="Add a contact")
def create_contact(
    payload: ContactCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    company = get_or_404(db, Company, payload.company_id, "Company")
    if payload.is_primary:
        for existing in company.contacts:
            existing.is_primary = False
    contact = Contact(**payload.model_dump())
    db.add(contact)
    db.flush()
    audit(db, actor, "CREATE", "contact", contact.id, f"Added contact {contact.name} at {company.name}")
    db.commit()
    db.refresh(contact)
    return contact_outs([contact])[0]


@contacts_router.patch("/{contact_id}", response_model=ContactOut, summary="Update a contact")
def update_contact(
    contact_id: int,
    payload: ContactUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    contact = get_or_404(db, Contact, contact_id, "Contact")
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_primary"):
        for existing in contact.company.contacts:
            existing.is_primary = False
    for field, value in data.items():
        setattr(contact, field, value)
    audit(db, actor, "UPDATE", "contact", contact.id, f"Updated contact {contact.name}")
    db.commit()
    db.refresh(contact)
    return contact_outs([contact])[0]


@contacts_router.delete("/{contact_id}", status_code=204, summary="Delete a contact")
def delete_contact(
    contact_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    contact = get_or_404(db, Contact, contact_id, "Contact")
    audit(db, actor, "DELETE", "contact", contact.id, f"Deleted contact {contact.name}")
    db.delete(contact)
    db.commit()
    return None
