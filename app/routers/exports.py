"""CSV exports for operational reporting and spreadsheet hand-offs."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import get_current_user
from ..models import College, Company, Engagement, Enquiry, Event, FollowUp, MoU, User
from ..services import audit

router = APIRouter(prefix="/api/export", tags=["exports"])


def _dt(value) -> str:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value)


def _csv_response(filename: str, header: list[str], rows: list[list]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/companies.csv", summary="Export companies")
def export_companies(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    companies = db.scalars(select(Company).options(selectinload(Company.owner)).order_by(Company.name)).all()
    rows = [
        [c.id, c.name, c.industry, c.hq_city, c.tier, c.status, c.owner.name if c.owner else "",
         c.website, c.size_band, _dt(c.created_at)]
        for c in companies
    ]
    audit(db, actor, "EXPORT", "company", None, f"Exported {len(rows)} companies to CSV")
    db.commit()
    return _csv_response(
        f"companies-{date.today()}.csv",
        ["id", "name", "industry", "hq_city", "tier", "status", "owner", "website", "size_band", "created_at"],
        rows,
    )


@router.get("/colleges.csv", summary="Export colleges")
def export_colleges(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    colleges = db.scalars(select(College).order_by(College.name)).all()
    rows = [
        [c.id, c.name, c.code, c.city, c.state, c.type, c.accreditation, c.student_count,
         c.placement_officer, c.po_email, c.po_phone, _dt(c.created_at)]
        for c in colleges
    ]
    audit(db, actor, "EXPORT", "college", None, f"Exported {len(rows)} colleges to CSV")
    db.commit()
    return _csv_response(
        f"colleges-{date.today()}.csv",
        ["id", "name", "code", "city", "state", "type", "accreditation", "student_count",
         "placement_officer", "po_email", "po_phone", "created_at"],
        rows,
    )


@router.get("/mous.csv", summary="Export MoUs")
def export_mous(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    mous = db.scalars(
        select(MoU).options(selectinload(MoU.college), selectinload(MoU.company)).order_by(MoU.valid_until)
    ).all()
    rows = [
        [m.id, m.title, m.college.name, m.college.code, m.company.name, m.signed_on, m.valid_from,
         m.valid_until, m.status, m.scope, m.document_url]
        for m in mous
    ]
    audit(db, actor, "EXPORT", "mou", None, f"Exported {len(rows)} MoUs to CSV")
    db.commit()
    return _csv_response(
        f"mous-{date.today()}.csv",
        ["id", "title", "college", "college_code", "company", "signed_on", "valid_from", "valid_until", "status", "scope", "document_url"],
        rows,
    )


@router.get("/events.csv", summary="Export events")
def export_events(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    events = db.scalars(
        select(Event).options(selectinload(Event.college), selectinload(Event.company)).order_by(Event.starts_at)
    ).all()
    rows = [
        [e.id, e.title, e.type, e.mode, e.status,
         e.college.code if e.college else "", e.company.name if e.company else "",
         _dt(e.starts_at), _dt(e.ends_at), e.venue, e.capacity]
        for e in events
    ]
    audit(db, actor, "EXPORT", "event", None, f"Exported {len(rows)} events to CSV")
    db.commit()
    return _csv_response(
        f"events-{date.today()}.csv",
        ["id", "title", "type", "mode", "status", "college_code", "company", "starts_at", "ends_at", "venue", "capacity"],
        rows,
    )


@router.get("/engagements.csv", summary="Export engagements")
def export_engagements(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    engagement_rows = db.scalars(
        select(Engagement)
        .options(selectinload(Engagement.college), selectinload(Engagement.company))
        .order_by(Engagement.start_date)
    ).all()
    rows = [
        [e.id, e.title, e.type, e.status, e.company.name, e.college.code,
         e.students_count, e.start_date, e.end_date, e.stipend_lpa]
        for e in engagement_rows
    ]
    audit(db, actor, "EXPORT", "engagement", None, f"Exported {len(rows)} engagements to CSV")
    db.commit()
    return _csv_response(
        f"engagements-{date.today()}.csv",
        ["id", "title", "type", "status", "company", "college_code", "students_count", "start_date", "end_date", "stipend_lpa"],
        rows,
    )


@router.get("/enquiries.csv", summary="Export enquiries")
def export_enquiries(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    enquiries = db.scalars(
        select(Enquiry)
        .options(selectinload(Enquiry.company), selectinload(Enquiry.college), selectinload(Enquiry.owner))
        .order_by(Enquiry.created_at)
    ).all()
    rows = [
        [e.id, e.subject, e.priority, e.status, e.source,
         e.company.name if e.company else "", e.college.code if e.college else "",
         e.owner.name if e.owner else "", e.due_date, _dt(e.created_at)]
        for e in enquiries
    ]
    audit(db, actor, "EXPORT", "enquiry", None, f"Exported {len(rows)} enquiries to CSV")
    db.commit()
    return _csv_response(
        f"enquiries-{date.today()}.csv",
        ["id", "subject", "priority", "status", "source", "company", "college_code", "owner", "due_date", "created_at"],
        rows,
    )


@router.get("/followups.csv", summary="Export follow-ups")
def export_followups(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    followups = db.scalars(
        select(FollowUp)
        .options(selectinload(FollowUp.company), selectinload(FollowUp.college), selectinload(FollowUp.owner))
        .order_by(FollowUp.due_at)
    ).all()
    rows = [
        [f.id, f.type, f.status, f.company.name if f.company else "", f.college.code if f.college else "",
         f.owner.name if f.owner else "", f.due_at, f.completed_at, f.notes]
        for f in followups
    ]
    audit(db, actor, "EXPORT", "followup", None, f"Exported {len(rows)} follow-ups to CSV")
    db.commit()
    return _csv_response(
        f"followups-{date.today()}.csv",
        ["id", "type", "status", "company", "college_code", "owner", "due_at", "completed_at", "notes"],
        rows,
    )
