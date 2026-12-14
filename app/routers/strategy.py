"""Strategy Studio API: health simulation and renewal briefs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import Playbook, RenewalBrief, SimulationLevers, SimulationResult
from ..strategy import PLAYBOOKS, brief_to_markdown, build_renewal_brief, simulate_company_health

router = APIRouter(prefix="/api/strategy", tags=["strategy"])


@router.get("/playbooks", response_model=list[Playbook], summary="Scenario playbook catalog")
def list_playbooks(_: User = Depends(get_current_user)):
    return PLAYBOOKS


@router.post(
    "/companies/{company_id}/simulate",
    response_model=SimulationResult,
    summary="Simulate relationship-health moves (non-destructive)",
)
def simulate(
    company_id: int,
    levers: SimulationLevers,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return simulate_company_health(db, company_id, levers)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/mous/{mou_id}/renewal-brief",
    response_model=RenewalBrief,
    summary="Generate a data-driven MoU renewal brief",
)
def renewal_brief(
    mou_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return build_renewal_brief(db, mou_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/mous/{mou_id}/renewal-brief.md",
    summary="Download the renewal brief as Markdown",
)
def renewal_brief_markdown(
    mou_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        brief = build_renewal_brief(db, mou_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(
        content=brief_to_markdown(brief),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="renewal-brief-{mou_id}.md"'},
    )
