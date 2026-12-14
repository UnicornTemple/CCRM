"""Deep analytics aggregation for the interactive Analytics workspace."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from .db import utcnow
from .models import College, Company, Engagement, Enquiry, Event, FollowUp, MoU, User
from .schemas import (
    AnalyticsOverview,
    AnalyticsPoint,
    CoverageCell,
    CoverageMatrix,
    FunnelStage,
    ForecastPoint,
    MatrixCollege,
    MatrixCompany,
    MetricGrowth,
    RankedDatum,
)

METRICS = ("companies", "colleges", "mous", "events", "engagements", "enquiries", "followups", "students")
FUNNEL_ORDER = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]


def _prev_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def _month_keys_back(count: int, end_year: int, end_month: int) -> list[tuple[int, int]]:
    keys: list[tuple[int, int]] = []
    year, month = end_year, end_month
    for _ in range(count):
        keys.append((year, month))
        year, month = _prev_month(year, month)
    keys.reverse()
    return keys


def _label(year: int, month: int) -> str:
    return datetime(year, month, 1).strftime("%b %Y")


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    return f"{count} {singular if count == 1 else (plural or f'{singular}s')}"


def _linear_forecast(values: list[int], horizon: int = 3) -> tuple[list[int], float, str]:
    n = len(values)
    if n >= 2:
        x_mean = (n - 1) / 2
        y_mean = sum(values) / n
        denominator = sum((index - x_mean) ** 2 for index in range(n))
        slope = (
            sum((index - x_mean) * (value - y_mean) for index, value in enumerate(values)) / denominator
            if denominator
            else 0.0
        )
        intercept = y_mean - slope * x_mean
    else:
        slope = 0.0
        intercept = float(values[-1] if values else 0)
    predictions = [max(0, round(intercept + slope * (n - 1 + step))) for step in range(1, horizon + 1)]
    if slope > 0.25:
        direction = "rising"
    elif slope < -0.25:
        direction = "cooling"
    else:
        direction = "steady"
    return predictions, slope, direction


def build_analytics(db: Session, months: int = 12) -> AnalyticsOverview:
    today = date.today()
    current_keys = _month_keys_back(months, today.year, today.month)
    previous_end_year, previous_end_month = _prev_month(current_keys[0][0], current_keys[0][1])
    previous_keys = _month_keys_back(months, previous_end_year, previous_end_month)
    current_set = set(current_keys)
    previous_set = set(previous_keys)
    start_date = date(current_keys[0][0], current_keys[0][1], 1)
    previous_start_date = date(previous_keys[0][0], previous_keys[0][1], 1)
    previous_end_date = date(start_date.year, start_date.month, 1) - timedelta(days=1)
    previous_start_dt = datetime.combine(previous_start_date, time.min)
    period_start_dt = datetime.combine(start_date, time.min)

    current = {key: {metric: 0 for metric in METRICS} for key in current_keys}
    previous = {metric: 0 for metric in METRICS}

    def bump(when: date | datetime | None, values: dict[str, int]) -> None:
        if when is None:
            return
        if isinstance(when, datetime):
            when = when.date()
        key = (when.year, when.month)
        if key in current_set:
            for metric, amount in values.items():
                current[key][metric] += amount
        elif key in previous_set:
            for metric, amount in values.items():
                previous[metric] += amount

    # New records by month -------------------------------------------------
    for created_at in db.scalars(select(Company.created_at).where(Company.created_at >= previous_start_dt)):
        bump(created_at, {"companies": 1})
    for created_at in db.scalars(select(College.created_at).where(College.created_at >= previous_start_dt)):
        bump(created_at, {"colleges": 1})
    for signed_on, created_at in db.execute(
        select(MoU.signed_on, MoU.created_at).where(
            or_(
                MoU.signed_on >= previous_start_date,
                and_(MoU.signed_on.is_(None), MoU.created_at >= previous_start_dt),
            )
        )
    ).all():
        bump(signed_on or (created_at.date() if created_at else None), {"mous": 1})
    for starts_at in db.scalars(select(Event.starts_at).where(Event.starts_at >= previous_start_dt)):
        bump(starts_at, {"events": 1})
    for start_date_value, created_at, students, status in db.execute(
        select(
            Engagement.start_date,
            Engagement.created_at,
            Engagement.students_count,
            Engagement.status,
        ).where(
            or_(
                Engagement.start_date >= previous_start_date,
                and_(Engagement.start_date.is_(None), Engagement.created_at >= previous_start_dt),
            )
        )
    ).all():
        if status == "DROPPED":
            continue
        when = start_date_value or (created_at.date() if created_at else None)
        bump(when, {"engagements": 1})
        if status in {"ACTIVE", "COMPLETED"}:
            bump(when, {"students": int(students or 0)})
    for created_at in db.scalars(select(Enquiry.created_at).where(Enquiry.created_at >= previous_start_dt)):
        bump(created_at, {"enquiries": 1})
    for created_at in db.scalars(select(FollowUp.created_at).where(FollowUp.created_at >= previous_start_dt)):
        bump(created_at, {"followups": 1})

    series = [
        AnalyticsPoint(key=f"{year:04d}-{month:02d}", label=_label(year, month), **current[(year, month)])
        for year, month in current_keys
    ]
    totals = {
        metric: sum(point[metric] for point in current.values())  # type: ignore[literal-required]
        for metric in METRICS
    }
    growth = {}
    for metric in METRICS:
        current_value = int(totals[metric])
        previous_value = int(previous[metric])
        if previous_value:
            change = round((current_value - previous_value) / previous_value * 100, 1)
        else:
            change = 100.0 if current_value else 0.0
        growth[metric] = MetricGrowth(current=current_value, previous=previous_value, change_pct=change)

    # Top partners by students engaged -------------------------------------
    top_company_rows = db.execute(
        select(
            Company.id,
            Company.name,
            Company.tier,
            func.count(Engagement.id),
            func.coalesce(func.sum(Engagement.students_count), 0),
        )
        .join(Engagement, Engagement.company_id == Company.id)
        .where(
            Engagement.start_date >= start_date,
            Engagement.status.in_(["ACTIVE", "COMPLETED"]),
        )
        .group_by(Company.id, Company.name, Company.tier)
        .order_by(func.coalesce(func.sum(Engagement.students_count), 0).desc(), Company.name)
        .limit(8)
    ).all()
    top_companies = [
        RankedDatum(
            id=row[0],
            name=row[1],
            value=int(row[4]),
            secondary=f"{_plural(int(row[3]), 'engagement')} · {row[2].title()}",
        )
        for row in top_company_rows
    ]

    top_college_rows = db.execute(
        select(
            College.id,
            College.name,
            College.code,
            func.count(Engagement.id),
            func.coalesce(func.sum(Engagement.students_count), 0),
        )
        .join(Engagement, Engagement.college_id == College.id)
        .where(
            Engagement.start_date >= start_date,
            Engagement.status.in_(["ACTIVE", "COMPLETED"]),
        )
        .group_by(College.id, College.name, College.code)
        .order_by(func.coalesce(func.sum(Engagement.students_count), 0).desc(), College.name)
        .limit(8)
    ).all()
    top_colleges = [
        RankedDatum(
            id=row[0],
            name=row[1],
            value=int(row[4]),
            secondary=f"{_plural(int(row[3]), 'engagement')} · {row[2]}",
        )
        for row in top_college_rows
    ]

    mix_rows = db.execute(
        select(Engagement.type, func.count(Engagement.id))
        .where(
            Engagement.start_date >= start_date,
            Engagement.status.in_(["ACTIVE", "COMPLETED"]),
        )
        .group_by(Engagement.type)
        .order_by(func.count(Engagement.id).desc())
    ).all()
    engagement_mix = [
        RankedDatum(name=row[0].replace("_", " ").title(), value=int(row[1])) for row in mix_rows
    ]

    # Enquiry funnel --------------------------------------------------------
    funnel_rows = dict(
        db.execute(
            select(Enquiry.status, func.count(Enquiry.id))
            .where(Enquiry.created_at >= period_start_dt)
            .group_by(Enquiry.status)
        ).all()
    )
    funnel = [
        FunnelStage(status=status, label=status.replace("_", " ").title(), count=int(funnel_rows.get(status, 0)))
        for status in FUNNEL_ORDER
    ]
    funnel_total = sum(stage.count for stage in funnel)
    funnel_conversion = (
        round((funnel[2].count + funnel[3].count) / funnel_total * 100, 1) if funnel_total else 0.0
    )

    # Coverage matrix -------------------------------------------------------
    cell_map: dict[tuple[int, int], dict[str, int]] = defaultdict(lambda: {"students": 0, "engagements": 0, "events": 0})
    company_weight: dict[int, int] = defaultdict(int)
    college_weight: dict[int, int] = defaultdict(int)
    engagement_rows = db.execute(
        select(
            Engagement.company_id,
            Engagement.college_id,
            Engagement.students_count,
            Engagement.status,
        ).where(Engagement.start_date >= start_date)
    ).all()
    for company_id, college_id, students, status in engagement_rows:
        if status == "DROPPED":
            continue
        cell = cell_map[(company_id, college_id)]
        cell["engagements"] += 1
        company_weight[company_id] += 1
        college_weight[college_id] += 1
        if status in {"ACTIVE", "COMPLETED"}:
            cell["students"] += int(students or 0)
            company_weight[company_id] += int(students or 0) * 100
            college_weight[college_id] += int(students or 0) * 100
    for company_id, college_id in db.execute(
        select(Event.company_id, Event.college_id).where(
            Event.starts_at >= period_start_dt,
            Event.status == "COMPLETED",
            Event.company_id.is_not(None),
            Event.college_id.is_not(None),
        )
    ).all():
        cell_map[(int(company_id), int(college_id))]["events"] += 1

    top_company_ids = [cid for cid, _ in sorted(company_weight.items(), key=lambda item: -item[1])[:8]]
    top_college_ids = [cid for cid, _ in sorted(college_weight.items(), key=lambda item: -item[1])[:8]]
    company_lookup = {
        company.id: company
        for company in db.scalars(select(Company).where(Company.id.in_(top_company_ids))).all()
    }
    college_lookup = {
        college.id: college
        for college in db.scalars(select(College).where(College.id.in_(top_college_ids))).all()
    }
    matrix_companies = [
        MatrixCompany(id=cid, name=company_lookup[cid].name, tier=company_lookup[cid].tier)
        for cid in top_company_ids
        if cid in company_lookup
    ]
    matrix_colleges = [
        MatrixCollege(id=cid, name=college_lookup[cid].name, code=college_lookup[cid].code)
        for cid in top_college_ids
        if cid in college_lookup
    ]
    top_company_set = {company.id for company in matrix_companies}
    top_college_set = {college.id for college in matrix_colleges}
    cells = [
        CoverageCell(
            company_id=company_id,
            college_id=college_id,
            students=values["students"],
            engagements=values["engagements"],
            events=values["events"],
        )
        for (company_id, college_id), values in cell_map.items()
        if company_id in top_company_set and college_id in top_college_set
    ]
    coverage = CoverageMatrix(companies=matrix_companies, colleges=matrix_colleges, cells=cells)

    # Forecast --------------------------------------------------------------
    predictions, slope, direction = _linear_forecast([point.engagements for point in series], horizon=3)
    forecast: list[ForecastPoint] = []
    year, month = today.year, today.month
    for value in predictions:
        year, month = _next_month(year, month)
        forecast.append(
            ForecastPoint(key=f"{year:04d}-{month:02d}", label=_label(year, month), value=value)
        )
    quarter_total = sum(point.value for point in forecast)
    if direction == "rising":
        forecast_summary = (
            f"Engagement creation is trending up. About {quarter_total} new engagements are projected over the next quarter."
        )
    elif direction == "cooling":
        forecast_summary = (
            f"Engagement creation is cooling. The trend projects about {quarter_total} new engagements next quarter — plan a pipeline push."
        )
    else:
        forecast_summary = (
            f"Engagement creation is holding steady. About {quarter_total} new engagements are projected next quarter."
        )

    # MoU renewal runway (next 6 months) -----------------------------------
    runway_keys: list[tuple[int, int]] = []
    year, month = today.year, today.month
    for _ in range(6):
        runway_keys.append((year, month))
        year, month = _next_month(year, month)
    runway_counts = {key: 0 for key in runway_keys}
    for valid_until in db.scalars(
        select(MoU.valid_until).where(MoU.status == "ACTIVE", MoU.valid_until >= today)
    ):
        key = (valid_until.year, valid_until.month)
        if key in runway_counts:
            runway_counts[key] += 1
    renewal_runway = [
        RankedDatum(name=_label(year, month), value=runway_counts[(year, month)])
        for year, month in runway_keys
    ]

    # Owner leaderboard -----------------------------------------------------
    owner_rows = db.execute(
        select(
            User.id,
            User.name,
            func.count(Engagement.id),
            func.coalesce(func.sum(Engagement.students_count), 0),
        )
        .join(Engagement, Engagement.owner_id == User.id)
        .where(
            Engagement.start_date >= start_date,
            Engagement.status.in_(["ACTIVE", "COMPLETED"]),
        )
        .group_by(User.id, User.name)
        .order_by(func.coalesce(func.sum(Engagement.students_count), 0).desc(), User.name)
        .limit(8)
    ).all()
    owners = [
        RankedDatum(
            id=row[0],
            name=row[1],
            value=int(row[3]),
            secondary=f"{_plural(int(row[2]), 'engagement')}",
        )
        for row in owner_rows
    ]

    return AnalyticsOverview(
        months=months,
        start=start_date,
        end=today,
        previous_start=previous_start_date,
        previous_end=previous_end_date,
        series=series,
        growth=growth,
        totals=totals,
        top_companies=top_companies,
        top_colleges=top_colleges,
        engagement_mix=engagement_mix,
        funnel=funnel,
        funnel_conversion=funnel_conversion,
        coverage=coverage,
        forecast=forecast,
        forecast_summary=forecast_summary,
        renewal_runway=renewal_runway,
        owners=owners,
        generated_at=utcnow(),
    )
