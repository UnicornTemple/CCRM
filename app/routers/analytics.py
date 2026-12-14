"""Interactive analytics API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..analytics import build_analytics
from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import AnalyticsOverview

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview, summary="Detailed growth analytics")
def overview(
    months: int = Query(12, ge=3, le=36, description="Trailing months including the current month"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return build_analytics(db, months)
