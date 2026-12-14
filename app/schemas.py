"""Pydantic v2 schemas for request validation and API responses."""

from __future__ import annotations

from datetime import date, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from .db import utcnow

T = TypeVar("T")

Role = Literal["ADMIN", "MANAGER", "OFFICER", "VIEWER"]
CollegeType = Literal["GOVERNMENT", "PRIVATE", "AUTONOMOUS", "DEEMED"]
Tier = Literal["STRATEGIC", "PREFERRED", "ACTIVE", "PROSPECT"]
CompanyStatus = Literal["ACTIVE", "PAUSED", "BLACKLISTED"]
MouStatus = Literal["DRAFT", "ACTIVE", "EXPIRED", "TERMINATED"]
EventType = Literal["WORKSHOP", "WEBINAR", "SEMINAR", "HACKATHON", "CAMPUS_DRIVE", "MEETUP"]
EventMode = Literal["ONLINE", "OFFLINE", "HYBRID"]
EventStatus = Literal["PLANNED", "ONGOING", "COMPLETED", "CANCELLED"]
EngagementType = Literal["INTERNSHIP", "PLACEMENT", "PROJECT", "GUEST_LECTURE", "RESEARCH", "TRAINING"]
EngagementStatus = Literal["PROPOSED", "ACTIVE", "COMPLETED", "DROPPED"]
EnquirySource = Literal["EMAIL", "PHONE", "WEBSITE", "EVENT", "REFERRAL", "LINKEDIN"]
Priority = Literal["LOW", "MEDIUM", "HIGH", "URGENT"]
EnquiryStatus = Literal["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
FollowUpType = Literal["CALL", "MEETING", "EMAIL", "VISIT", "DEMO"]
FollowUpStatus = Literal["PENDING", "DONE", "CANCELLED"]

ShortText = str


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------------------
# Auth / users
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=190)
    password: str = Field(min_length=6, max_length=128)


class UserRef(ORMModel):
    id: int
    name: str
    email: str
    role: str


class UserOut(ORMModel):
    id: int
    name: str
    email: str
    role: str
    title: str | None = None
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=190)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "OFFICER"
    title: str | None = Field(default=None, max_length=120)
    is_active: bool = True


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    title: str | None = Field(default=None, max_length=120)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    expires_at: str
    user: UserOut


# ---------------------------------------------------------------------------
# Colleges
# ---------------------------------------------------------------------------
class CollegeRef(ORMModel):
    id: int
    name: str
    code: str
    city: str


class CollegeOut(ORMModel):
    id: int
    name: str
    code: str
    city: str
    state: str
    type: str
    accreditation: str | None = None
    website: str | None = None
    placement_officer: str | None = None
    po_email: str | None = None
    po_phone: str | None = None
    student_count: int = 0
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    mou_count: int = 0
    active_mou_count: int = 0
    engagement_count: int = 0
    event_count: int = 0
    open_enquiry_count: int = 0


class CollegeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=190)
    code: str = Field(min_length=2, max_length=20)
    city: str = Field(min_length=1, max_length=80)
    state: str = Field(min_length=1, max_length=80)
    type: CollegeType = "PRIVATE"
    accreditation: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=190)
    placement_officer: str | None = Field(default=None, max_length=120)
    po_email: str | None = Field(default=None, max_length=190)
    po_phone: str | None = Field(default=None, max_length=40)
    student_count: int = Field(default=0, ge=0)
    notes: str | None = None


class CollegeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=190)
    code: str | None = Field(default=None, min_length=2, max_length=20)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    state: str | None = Field(default=None, min_length=1, max_length=80)
    type: CollegeType | None = None
    accreditation: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=190)
    placement_officer: str | None = Field(default=None, max_length=120)
    po_email: str | None = Field(default=None, max_length=190)
    po_phone: str | None = Field(default=None, max_length=40)
    student_count: int | None = Field(default=None, ge=0)
    notes: str | None = None


# ---------------------------------------------------------------------------
# Companies / contacts
# ---------------------------------------------------------------------------
class CompanyRef(ORMModel):
    id: int
    name: str
    tier: str


class ContactRef(ORMModel):
    id: int
    name: str
    designation: str | None = None
    email: str | None = None


class ContactOut(ORMModel):
    id: int
    company_id: int
    name: str
    designation: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin: str | None = None
    is_primary: bool = False
    created_at: datetime
    company: CompanyRef | None = None


class ContactCreate(BaseModel):
    company_id: int
    name: str = Field(min_length=2, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=190)
    phone: str | None = Field(default=None, max_length=40)
    linkedin: str | None = Field(default=None, max_length=190)
    is_primary: bool = False


class ContactUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=190)
    phone: str | None = Field(default=None, max_length=40)
    linkedin: str | None = Field(default=None, max_length=190)
    is_primary: bool | None = None


class CompanyOut(ORMModel):
    id: int
    name: str
    industry: str
    website: str | None = None
    hq_city: str | None = None
    size_band: str | None = None
    tier: str
    status: str
    owner_id: int | None = None
    owner: UserRef | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    contact_count: int = 0
    active_mou_count: int = 0
    open_enquiry_count: int = 0
    engagement_count: int = 0
    health_score: int | None = None
    health_grade: str | None = None
    last_touch: datetime | None = None
    next_action: str | None = None


class CompanyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=190)
    industry: str = Field(min_length=2, max_length=80)
    website: str | None = Field(default=None, max_length=190)
    hq_city: str | None = Field(default=None, max_length=80)
    size_band: str | None = Field(default=None, max_length=40)
    tier: Tier = "PROSPECT"
    status: CompanyStatus = "ACTIVE"
    owner_id: int | None = None
    notes: str | None = None


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=190)
    industry: str | None = Field(default=None, min_length=2, max_length=80)
    website: str | None = Field(default=None, max_length=190)
    hq_city: str | None = Field(default=None, max_length=80)
    size_band: str | None = Field(default=None, max_length=40)
    tier: Tier | None = None
    status: CompanyStatus | None = None
    owner_id: int | None = None
    notes: str | None = None


# ---------------------------------------------------------------------------
# MoUs
# ---------------------------------------------------------------------------
class MoUOut(ORMModel):
    id: int
    college_id: int
    company_id: int
    title: str
    signed_on: date | None = None
    valid_from: date
    valid_until: date
    status: str
    scope: str | None = None
    document_url: str | None = None
    created_by_id: int | None = None
    created_at: datetime
    updated_at: datetime
    college: CollegeRef | None = None
    company: CompanyRef | None = None

    @computed_field
    @property
    def days_to_expiry(self) -> int | None:
        if self.status == "EXPIRED" or not self.valid_until:
            return None
        return (self.valid_until - date.today()).days


class MoUCreate(BaseModel):
    college_id: int
    company_id: int
    title: str = Field(min_length=2, max_length=190)
    signed_on: date | None = None
    valid_from: date
    valid_until: date
    status: MouStatus = "ACTIVE"
    scope: str | None = None
    document_url: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")
        if self.signed_on and self.signed_on > self.valid_until:
            raise ValueError("signed_on must be on or before valid_until")
        return self


class MoUUpdate(BaseModel):
    college_id: int | None = None
    company_id: int | None = None
    title: str | None = Field(default=None, min_length=2, max_length=190)
    signed_on: date | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    status: MouStatus | None = None
    scope: str | None = None
    document_url: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")
        return self


# ---------------------------------------------------------------------------
# Events / registrations
# ---------------------------------------------------------------------------
class RegistrationOut(ORMModel):
    id: int
    event_id: int
    student_name: str
    student_email: str
    college_id: int | None = None
    status: str
    created_at: datetime


class RegistrationCreate(BaseModel):
    student_name: str = Field(min_length=2, max_length=120)
    student_email: str = Field(min_length=5, max_length=190)
    college_id: int | None = None
    status: Literal["REGISTERED", "ATTENDED", "CANCELLED", "WAITLISTED"] = "REGISTERED"


class RegistrationUpdate(BaseModel):
    student_name: str | None = Field(default=None, min_length=2, max_length=120)
    student_email: str | None = Field(default=None, min_length=5, max_length=190)
    college_id: int | None = None
    status: Literal["REGISTERED", "ATTENDED", "CANCELLED", "WAITLISTED"] | None = None


class EventOut(ORMModel):
    id: int
    title: str
    type: str
    college_id: int | None = None
    company_id: int | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    mode: str
    venue: str | None = None
    capacity: int = 0
    status: str
    description: str | None = None
    created_by_id: int | None = None
    created_at: datetime
    college: CollegeRef | None = None
    company: CompanyRef | None = None
    registered_count: int = 0


class EventDetail(BaseModel):
    event: EventOut
    registrations: list[RegistrationOut] = []


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=190)
    type: EventType = "WORKSHOP"
    college_id: int | None = None
    company_id: int | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    mode: EventMode = "OFFLINE"
    venue: str | None = Field(default=None, max_length=190)
    capacity: int = Field(default=0, ge=0)
    status: EventStatus = "PLANNED"
    description: str | None = None

    @model_validator(mode="after")
    def _check_times(self):
        if self.ends_at and self.ends_at < self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=190)
    type: EventType | None = None
    college_id: int | None = None
    company_id: int | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    mode: EventMode | None = None
    venue: str | None = Field(default=None, max_length=190)
    capacity: int | None = Field(default=None, ge=0)
    status: EventStatus | None = None
    description: str | None = None


# ---------------------------------------------------------------------------
# Engagements
# ---------------------------------------------------------------------------
class EngagementOut(ORMModel):
    id: int
    college_id: int
    company_id: int
    type: str
    title: str
    students_count: int = 0
    status: str
    start_date: date | None = None
    end_date: date | None = None
    stipend_lpa: float | None = None
    owner_id: int | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    college: CollegeRef | None = None
    company: CompanyRef | None = None
    owner: UserRef | None = None


class EngagementCreate(BaseModel):
    college_id: int
    company_id: int
    type: EngagementType = "INTERNSHIP"
    title: str = Field(min_length=3, max_length=190)
    students_count: int = Field(default=0, ge=0)
    status: EngagementStatus = "ACTIVE"
    start_date: date | None = None
    end_date: date | None = None
    stipend_lpa: float | None = Field(default=None, ge=0)
    owner_id: int | None = None
    notes: str | None = None


class EngagementUpdate(BaseModel):
    college_id: int | None = None
    company_id: int | None = None
    type: EngagementType | None = None
    title: str | None = Field(default=None, min_length=3, max_length=190)
    students_count: int | None = Field(default=None, ge=0)
    status: EngagementStatus | None = None
    start_date: date | None = None
    end_date: date | None = None
    stipend_lpa: float | None = Field(default=None, ge=0)
    owner_id: int | None = None
    notes: str | None = None


# ---------------------------------------------------------------------------
# Enquiries / follow-ups
# ---------------------------------------------------------------------------
class EnquiryOut(ORMModel):
    id: int
    subject: str
    description: str | None = None
    source: str
    college_id: int | None = None
    company_id: int | None = None
    contact_id: int | None = None
    priority: str
    status: str
    owner_id: int | None = None
    due_date: date | None = None
    created_at: datetime
    updated_at: datetime
    college: CollegeRef | None = None
    company: CompanyRef | None = None
    contact: ContactRef | None = None
    owner: UserRef | None = None
    followup_count: int = 0

    @computed_field
    @property
    def is_overdue(self) -> bool:
        return bool(
            self.due_date
            and self.status in {"OPEN", "IN_PROGRESS"}
            and self.due_date < date.today()
        )


class EnquiryCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=190)
    description: str | None = None
    source: EnquirySource = "EMAIL"
    college_id: int | None = None
    company_id: int | None = None
    contact_id: int | None = None
    priority: Priority = "MEDIUM"
    status: EnquiryStatus = "OPEN"
    owner_id: int | None = None
    due_date: date | None = None


class EnquiryUpdate(BaseModel):
    subject: str | None = Field(default=None, min_length=3, max_length=190)
    description: str | None = None
    source: EnquirySource | None = None
    college_id: int | None = None
    company_id: int | None = None
    contact_id: int | None = None
    priority: Priority | None = None
    status: EnquiryStatus | None = None
    owner_id: int | None = None
    due_date: date | None = None


class FollowUpOut(ORMModel):
    id: int
    enquiry_id: int | None = None
    company_id: int | None = None
    college_id: int | None = None
    type: str
    notes: str | None = None
    due_at: datetime
    completed_at: datetime | None = None
    status: str
    owner_id: int | None = None
    created_at: datetime
    company: CompanyRef | None = None
    college: CollegeRef | None = None
    owner: UserRef | None = None

    @computed_field
    @property
    def is_overdue(self) -> bool:
        return self.status == "PENDING" and self.due_at < utcnow()


class FollowUpCreate(BaseModel):
    enquiry_id: int | None = None
    company_id: int | None = None
    college_id: int | None = None
    type: FollowUpType = "CALL"
    notes: str | None = None
    due_at: datetime
    status: FollowUpStatus = "PENDING"
    owner_id: int | None = None


class FollowUpUpdate(BaseModel):
    enquiry_id: int | None = None
    company_id: int | None = None
    college_id: int | None = None
    type: FollowUpType | None = None
    notes: str | None = None
    due_at: datetime | None = None
    status: FollowUpStatus | None = None
    owner_id: int | None = None


# ---------------------------------------------------------------------------
# Audit / dashboard / search
# ---------------------------------------------------------------------------
class AuditOut(ORMModel):
    id: int
    actor_id: int | None = None
    actor_email: str | None = None
    action: str
    entity: str
    entity_id: int | None = None
    summary: str
    meta: str | None = None
    created_at: datetime


class HealthOut(BaseModel):
    company_id: int
    company_name: str
    tier: str
    score: int
    grade: str
    last_touch: datetime | None = None
    active_mous: int = 0
    engagements_180d: int = 0
    open_enquiries: int = 0
    next_action: str
    factors: list[str] = []


class Insight(BaseModel):
    id: str
    severity: Literal["critical", "warning", "info", "success"]
    category: str
    title: str
    detail: str
    action: str
    entity: str | None = None
    entity_id: int | None = None
    metric: int | None = None


class TimelineItem(BaseModel):
    at: datetime
    kind: str
    title: str
    detail: str | None = None


class CompanyDetail(BaseModel):
    company: CompanyOut
    health: HealthOut
    contacts: list[ContactOut]
    mous: list[MoUOut]
    engagements: list[EngagementOut]
    events: list[EventOut]
    enquiries: list[EnquiryOut]
    followups: list[FollowUpOut]
    timeline: list[TimelineItem]


class CollegeDetail(BaseModel):
    college: CollegeOut
    mous: list[MoUOut]
    engagements: list[EngagementOut]
    events: list[EventOut]
    enquiries: list[EnquiryOut]
    timeline: list[TimelineItem]


class SearchHit(BaseModel):
    kind: str
    id: int
    title: str
    subtitle: str | None = None


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHit]
    took_ms: int


class MonthPoint(BaseModel):
    month: str
    engagements: int
    events: int


class DashboardSummary(BaseModel):
    companies_total: int
    companies_active: int
    colleges_total: int
    mous_active: int
    mous_expiring_30d: int
    events_upcoming: int
    enquiries_open: int
    followups_pending: int
    followups_overdue: int
    students_engaged: int
    health_avg: int
    health_distribution: dict[str, int]
    tier_distribution: dict[str, int]
    mou_status_distribution: dict[str, int]
    priority_distribution: dict[str, int]
    trend: list[MonthPoint]
    expiring_mous: list[MoUOut]
    upcoming_events: list[EventOut]
    overdue_followups: list[FollowUpOut]
    top_companies: list[HealthOut]
    recent_activity: list[AuditOut]
    momentum_pct: int


# ---------------------------------------------------------------------------
# Strategy Studio: what-if simulation + renewal brief
# ---------------------------------------------------------------------------
class SimulationLevers(BaseModel):
    add_mou: bool = False
    add_engagements: int = Field(default=0, ge=0, le=4)
    host_event: bool = False
    reconnect: bool = False
    resolve_enquiries: bool = False


class SimulationStep(BaseModel):
    key: str
    label: str
    points: int
    effort: Literal["low", "medium", "high"]
    rationale: str


class SimulationResult(BaseModel):
    company_id: int
    company_name: str
    levers: SimulationLevers
    baseline: HealthOut
    projected: HealthOut
    delta: int
    steps: list[SimulationStep]
    recommended_plan: list[SimulationStep]
    factors_added: list[str]
    factors_removed: list[str]
    risks: list[str]
    data_coverage: Literal["high", "medium", "low"]
    assumptions: list[str]


class Playbook(BaseModel):
    key: str
    title: str
    description: str
    icon: str
    levers: SimulationLevers


class BriefNextStep(BaseModel):
    action: str
    owner: str
    due: date


class RenewalBrief(BaseModel):
    mou: MoUOut
    health: HealthOut
    days_to_expiry: int | None
    relationship_age_days: int
    engagement_count: int
    students_impacted: int
    event_count: int
    open_enquiries: int
    momentum: Literal["rising", "steady", "cooling"]
    risk_level: Literal["low", "medium", "high"]
    summary: str
    highlights: list[str]
    talking_points: list[str]
    recommended_scope: list[str]
    next_steps: list[BriefNextStep]


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
class MetricGrowth(BaseModel):
    current: int
    previous: int
    change_pct: float


class AnalyticsPoint(BaseModel):
    key: str
    label: str
    companies: int = 0
    colleges: int = 0
    mous: int = 0
    events: int = 0
    engagements: int = 0
    enquiries: int = 0
    followups: int = 0
    students: int = 0


class RankedDatum(BaseModel):
    id: int | None = None
    name: str
    value: int
    secondary: str | None = None


class FunnelStage(BaseModel):
    status: str
    label: str
    count: int


class MatrixCompany(BaseModel):
    id: int
    name: str
    tier: str


class MatrixCollege(BaseModel):
    id: int
    name: str
    code: str


class CoverageCell(BaseModel):
    company_id: int
    college_id: int
    students: int = 0
    engagements: int = 0
    events: int = 0


class CoverageMatrix(BaseModel):
    companies: list[MatrixCompany]
    colleges: list[MatrixCollege]
    cells: list[CoverageCell]


class ForecastPoint(BaseModel):
    key: str
    label: str
    value: int
    projected: bool = True


class AnalyticsOverview(BaseModel):
    months: int
    start: date
    end: date
    previous_start: date
    previous_end: date
    series: list[AnalyticsPoint]
    growth: dict[str, MetricGrowth]
    totals: dict[str, int]
    top_companies: list[RankedDatum]
    top_colleges: list[RankedDatum]
    engagement_mix: list[RankedDatum]
    funnel: list[FunnelStage]
    funnel_conversion: float
    coverage: CoverageMatrix
    forecast: list[ForecastPoint]
    forecast_summary: str
    renewal_runway: list[RankedDatum]
    owners: list[RankedDatum]
    generated_at: datetime
