"""College routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import PageParams, apply_sort, get_current_user, get_or_404, paginate, require_role
from ..models import College, Enquiry, Engagement, Event, MoU, User
from ..schemas import (
    CollegeCreate,
    CollegeDetail,
    CollegeOut,
    CollegeUpdate,
    Page,
)
from ..serializers import college_outs, engagement_outs, enquiry_outs, event_outs, mou_outs
from ..services import audit, college_timeline

router = APIRouter(prefix="/api/colleges", tags=["colleges"])


@router.get("", response_model=Page[CollegeOut], summary="List colleges")
def list_colleges(
    params: PageParams = Depends(),
    q: str | None = None,
    state: str | None = None,
    type: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(College)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(College.name.ilike(like), College.code.ilike(like), College.city.ilike(like)))
    if state:
        stmt = stmt.where(College.state == state)
    if type:
        stmt = stmt.where(College.type == type.upper())
    stmt = apply_sort(stmt, College, params, {"name", "city", "student_count", "created_at"}, "name")
    colleges, total, pages = paginate(db, stmt, params)
    return Page(items=college_outs(db, colleges), total=total, page=params.page,
                page_size=params.page_size, pages=pages)


@router.post("", response_model=CollegeOut, status_code=201, summary="Create a college")
def create_college(
    payload: CollegeCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    code = payload.code.strip().upper()
    if db.scalar(select(College).where(College.code == code)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"College code {code} already exists")
    college = College(**payload.model_dump(exclude={"code"}), code=code)
    db.add(college)
    db.flush()
    audit(db, actor, "CREATE", "college", college.id, f"Added college {college.name} ({college.code})")
    db.commit()
    db.refresh(college)
    return college_outs(db, [college])[0]


@router.get("/{college_id}", response_model=CollegeDetail, summary="College profile with related records")
def get_college(
    college_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    college = db.scalar(
        select(College)
        .options(
            selectinload(College.mous).selectinload(MoU.company),
            selectinload(College.engagements).selectinload(Engagement.company),
            selectinload(College.events).selectinload(Event.company),
        )
        .where(College.id == college_id)
    )
    if college is None:
        get_or_404(db, College, college_id, "College")
    enquiries = db.scalars(
        select(Enquiry)
        .options(selectinload(Enquiry.company), selectinload(Enquiry.owner), selectinload(Enquiry.contact))
        .where(Enquiry.college_id == college_id)
        .order_by(Enquiry.created_at.desc())
        .limit(25)
    ).all()
    return CollegeDetail(
        college=college_outs(db, [college])[0],
        mous=mou_outs(college.mous),
        engagements=engagement_outs(list(college.engagements)),
        events=event_outs(db, list(college.events)),
        enquiries=enquiry_outs(db, list(enquiries)),
        timeline=college_timeline(college),
    )


@router.patch("/{college_id}", response_model=CollegeOut, summary="Update a college")
def update_college(
    college_id: int,
    payload: CollegeUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("OFFICER")),
):
    college = get_or_404(db, College, college_id, "College")
    data = payload.model_dump(exclude_unset=True)
    if "code" in data:
        data["code"] = data["code"].strip().upper()
        clash = db.scalar(select(College).where(College.code == data["code"], College.id != college_id))
        if clash:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"College code {data['code']} already exists")
    for field, value in data.items():
        setattr(college, field, value)
    audit(db, actor, "UPDATE", "college", college.id, f"Updated college {college.name}")
    db.commit()
    db.refresh(college)
    return college_outs(db, [college])[0]


@router.delete("/{college_id}", status_code=204, summary="Delete a college")
def delete_college(
    college_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_role("MANAGER")),
):
    college = get_or_404(db, College, college_id, "College")
    audit(db, actor, "DELETE", "college", college.id, f"Deleted college {college.name} ({college.code})")
    db.delete(college)
    db.commit()
    return None
