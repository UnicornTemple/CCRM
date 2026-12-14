# Nexus CCRM — Architecture

This document explains how the system is put together, why the domain model looks the way it does, and where to extend it.

---

## 1. System context

```
                  ┌───────────────────────────────────────────────┐
                  │                 Browser (SPA)                 │
                  │  hash router · fetch · SVG charts · JWT in LS │
                  └───────────────────────┬───────────────────────┘
                                          │ HTTPS + Bearer token
                  ┌───────────────────────▼───────────────────────┐
                  │                FastAPI application            │
                  │                                               │
                  │  middleware: request-id · timing · rate limit │
                  │              security headers · CORS          │
                  │                                               │
                  │  routers ──> deps (auth/RBAC/paging)          │
                  │      │                                        │
                  │      ├──> services (health, insights, audit)  │
                  │      ├──> serializers (bulk enrichment)       │
                  │      └──> SQLAlchemy 2.0 ORM                  │
                  └───────────────────────┬───────────────────────┘
                                          │
                  ┌───────────────────────▼───────────────────────┐
                  │        SQLite (demo) / PostgreSQL (prod)       │
                  │        foreign keys · indexes · WAL            │
                  └───────────────────────────────────────────────┘
```

**Design principles**

1. **One relationship graph** — every record links back to a college, a company, or both. Health, insights and dashboards are derived views of that graph, not separate stores.
2. **Stateless request handling** — the API holds no session state; JWT + database are the only dependencies.
3. **Small dependency surface** — crypto, CSV and charts are implemented with the standard library / CSS / SVG.
4. **Auditability by default** — writes go through route handlers that append an audit entry in the same transaction.
5. **Progressive scale** — the same code runs on SQLite for a laptop demo and PostgreSQL for a cluster.

---

## 2. Data model

```
User 1───* Company        (relationship owner)
Company 1───* Contact
Company 1───* MoU *───1 College
Company 1───* Engagement *───1 College
Company 1───* Event *───1 College
Company 1───* Enquiry *───1 College
Company 1───* FollowUp
Enquiry 1───* FollowUp
Event 1───* Registration *───1 College
User 1───* AuditLog
```

### Entities

| Entity | Purpose | Key rules |
|---|---|---|
| `User` | CRM operator | Role hierarchy, unique email, soft deactivation |
| `College` | Campus partner | Unique short code, placement officer contact, accreditation |
| `Company` | Corporate partner | Unique name, tier (Strategic → Prospect), status, owner |
| `Contact` | Person at a company | One primary contact per company enforced in service logic |
| `MoU` | Formal agreement | Validity window, status lifecycle, no duplicate active pair |
| `Event` | Workshop / drive / hackathon | Capacity, mode, status, optional college + company |
| `Registration` | Student ↔ event | Unique `(event, student_email)`; capacity guard |
| `Engagement` | Internship / placement / project / research | Student count, date window, owner, stipend/package |
| `Enquiry` | Inbound request | Priority, source, owner, due date, pipeline status |
| `FollowUp` | Scheduled touchpoint | Due timestamp, completion timestamp, links enquiry/company/college |
| `AuditLog` | Governance trail | Actor, action, entity, summary, timestamp |

### Index strategy

- Names / codes / emails: searchable columns are indexed (`College.code` unique, `Company.name` unique).
- Status columns on every workflow entity (`tier`, `status`, `priority`, `type`).
- Date columns used by dashboards and reminders (`valid_until`, `starts_at`, `due_date`, `due_at`, `created_at`).
- Composite `(status, due_at)` on `followups` for the overdue queue.
- Foreign keys indexed for joins and cascade behaviour.

### Referential behaviour

- Deleting a company cascades contacts, MoUs and engagements; events/enquiries/follow-ups keep history with `company_id = NULL`.
- Deleting a college cascades MoUs, engagements and registrations; events/enquiries/follow-ups retain history.
- Deleting an enquiry cascades its follow-ups.
- Users are never hard-deleted from the UI; deactivation preserves the audit actor reference.

---

## 3. Request lifecycle

1. **Middleware** assigns `X-Request-ID`, enforces the per-client rate limit, starts the timer.
2. **Dependency layer** decodes the JWT, loads the active user, checks the minimum role and parses pagination.
3. **Route handler** validates the Pydantic payload, loads referenced entities, applies business rules, mutates the session and appends an audit row.
4. **Commit** happens once per request; integrity failures are converted to `409` by the global handler.
5. **Serialization** uses ORM response models; list endpoints enrich records in bulk through `serializers.py`.
6. **Middleware** adds timing/security headers. Errors are JSON with `detail` and `request_id`.

### Pagination contract

```
GET /api/companies?page=2&page_size=12&q=infosys&tier=STRATEGIC&sort=name&order=asc

{
  "items": [...],
  "total": 42,
  "page": 2,
  "page_size": 12,
  "pages": 4
}
```

Sorting is whitelisted per router before it touches SQL.

---

## 4. Relationship health engine

`services.health_for_companies()` runs six grouped aggregate queries (MoUs, signed dates, engagements, events, completed follow-ups, open enquiries) for the requested page/all companies, then scores each row in Python.

**Inputs**

- Most recent touchpoint (follow-up completion, engagement start, event start, MoU signing)
- Active MoU count and latest expiry
- Engagements in the last 180 days
- Events in the last 180 days
- Open enquiries split by priority
- Tier and company status

**Scoring**

```
recency      <=30d +35 | <=60d +27 | <=90d +20 | <=150d +12 | <=365d +5
active MoU   +20
engagement   +min(25, 8 * count_180d)
event        +8
tier         STRATEGIC +5 | PREFERRED +3 | ACTIVE +1
penalties    -min(10, 5 * high_or_urgent_open) -min(6, 2 * open)
inactive     score = min(score, 15) for PAUSED / BLACKLISTED
clamp        0..100
```

**Output**

- `score`, `grade` (STRONG / WARM / AT_RISK)
- `last_touch`, factor strings
- `next_action` derived by priority: inactive → expiring MoU → urgent enquiry → missing MoU → stale → strategic review → open enquiries → maintain cadence.

The same card powers the company list badges, dashboard leaderboard, health radar and insights, so the number is consistent everywhere.

---

## 5. Insights engine

`services.build_insights()` queries the graph and returns at most 12 ranked cards:

1. Active MoUs expiring within 45 days (critical ≤ 15 days)
2. Overdue follow-ups with oldest age and total count
3. High/urgent enquiries older than the 3-day SLA
4. Strategic accounts with score < 55
5. Colleges with no active MoU (coverage gap)
6. Planned events below 20% of capacity
7. Positive signal: number of strong relationships

Ordering: critical → warning → info → success, then by metric. Each card carries an `entity` + `entity_id` so the frontend can deep-link into the right drawer or editor.

---

## 6. Frontend architecture

- **Hash router** (`#/companies`, `#/enquiries`, …) with per-route metadata and a `state.pendingHook` mechanism for deep links (e.g. open a MoU editor after navigating).
- **Config-driven list pages** — columns, filters, create/edit forms and row actions are declared once in `LIST_PAGES` / `FORM_CONFIG`.
- **Drawers** for company, college and event 360° views; **modals** for create/edit forms; **toasts** for feedback.
- **No framework** — small helpers (`esc`, `api`, `debounce`, `openForm`) keep the bundle fast and explainable.
- **Charts** — the momentum chart is generated SVG (grid, area, two series, tooltips); the MoU portfolio is a CSS `conic-gradient` donut.
- **Accessibility** — dialog roles, labels, focusable controls, Escape handling, keyboard navigation in the command palette, visible focus rings and reduced-motion support.
- **Personalization** — persisted dark/light theme, collapsible desktop sidebar and a notification center fed by the insights engine.
- **XSS defence** — all server data is escaped before interpolation; URLs are escaped in attributes.

---

## 7. Reliability engineering

| Concern | Implementation |
|---|---|
| Process liveness | `/healthz` returns version without touching the DB |
| Dependency readiness | `/readyz` runs `SELECT 1`, returns 503 on failure |
| Observability | `X-Request-ID`, `X-Process-Time`, structured logs, audit trail |
| Abuse | per-client API rate limit; failed-login throttle with `Retry-After` |
| Auth | HS256 verification with constant-time compare, expiry check, active-user check |
| Validation | Pydantic constraints + explicit business checks (dates, capacity, duplicates) |
| Consistency | single commit per request, FK enforcement, transaction rollback on error |
| Background work | startup sweep + 6-hourly asyncio loop, exception-guarded |
| Test coverage | 25 API tests; isolated SQLite database per test session |

---

## 8. Scaling path

**Today (single process, demo)**

- SQLite + WAL, one uvicorn worker, in-memory limiter/throttle.

**Next (multi-replica, production)**

1. Set `DATABASE_URL=postgresql+psycopg://…`; connection pool (10 + 20 overflow) and `pool_pre_ping` are already configured.
2. Run `uvicorn --workers N` (or gunicorn) behind a load balancer; JWT is stateless.
3. Move the login throttle and API rate limiter to Redis (`INCR` + `EXPIRE`) — their interfaces are intentionally small.
4. Replace the asyncio maintenance loop with a scheduled job (Celery beat / Arq / cloud scheduler) calling `run_maintenance`.
5. Add read replicas for dashboards; cache `/api/dashboard/summary` and `/api/insights` for 30–60 seconds with explicit invalidation on writes.
6. Serve `/static` through a CDN; set immutable cache headers per asset version.
7. Ship audit logs to append-only storage (S3 / CloudWatch / Loki) and alert on role changes or bulk exports.

**Why it scales cleanly**

- Every list is paginated and server-filtered; no endpoint returns unbounded collections.
- Health computation is O(companies) with a fixed number of aggregate queries, not O(companies × relations).
- No in-process session state, no sticky routing, no file-based uploads.
- The domain is normalized; reporting is derived, not duplicated.

---

## 9. Extension points

> **Schema management:** the demo calls `Base.metadata.create_all` at startup. Before a real production rollout, introduce Alembic migrations and run them in the release pipeline instead of relying on create-all.

| Want to add | Where |
|---|---|
| New entity (e.g. `PlacementOffer`) | `models.py` → `schemas.py` → router → serializer → `LIST_PAGES`/`FORM_CONFIG` |
| New insight | `services.build_insights()` |
| Different scoring weights | `services.score_health()` |
| New simulation lever | `app/strategy.py` (`simulate_company_health`) + lever UI |
| New analytics visual | `app/analytics.py` + `paintAnalytics()` |
| Notifications | after commit in the relevant router, publish to a queue; scheduler for due reminders |
| SSO | swap `get_current_user` to validate OIDC tokens; keep `ROLE_RANK` mapping |
| Multi-tenancy | add `organization_id` to tenant-owned tables + a dependency that scopes every query |
| Attachments | add object-storage URLs to MoU/event models, signed upload endpoints |

---

## 10. Strategy Studio and analytics

### Deterministic what-if simulation

`app/strategy.py` imports the same `metrics_for_companies()` and `score_health()` used by live health, so a simulation can never use a different formula. The baseline metrics are copied with `dataclasses.replace`, levers are applied in a fixed order, and the score is recalculated after each step:

1. Resolve open enquiries (removes volume/priority penalties)
2. Reconnect with the primary contact (resets recency)
3. Add N student engagements (density + recency)
4. Host a joint event (event bonus + recency)
5. Formalise an MoU (coverage)

The difference between consecutive scores is the **marginal impact** of that lever. This exposes diminishing returns honestly: if recency is already maxed, reconnect shows `+0`; if an active MoU already exists, another one does not add score again. `recommended_plan` keeps only positive-impact steps, sorted by points then effort. `risks`, `factors_added`/`factors_removed`, data coverage and assumptions are all derived from the baseline data. The endpoint creates no records.

Playbooks are a static catalog of lever combinations (`renewal_defence`, `pipeline_push`, `win_back`, `full_court`).

### Renewal brief

`build_renewal_brief()` joins the MoU to its college and company, then queries the last 12 months of engagements, students, completed events and open enquiries. Health comes from the shared scoring engine. Risk is:

- **high** — AT_RISK health, expiry ≤ 30 days, or non-active/non-draft status
- **medium** — WARM health, expiry ≤ 60 days, or any open enquiry
- **low** — otherwise

The brief contains a human-readable summary, highlights, talking points, a recommended scope (original scope plus data-driven suggestions) and dated next steps owned by the relationship owner. `GET .../renewal-brief.md` renders the same object as a downloadable Markdown brief; output is deterministic and testable.

### Growth analytics

`GET /api/analytics/overview?months=N` compares the trailing N months with the **immediately preceding N-month window**. For example, `months=6` in December compares Jul–Dec 2026 with Jan–Jun 2026. It returns:

- Monthly new-record ledger (companies, colleges, MoUs, events, engagements, enquiries, follow-ups, students)
- Period totals and percentage growth per metric
- Top companies/colleges and owners by students engaged
- Engagement mix and enquiry funnel conversion
- Corporate × campus coverage cells (students, engagements, events)
- Linear least-squares forecast for the next three months
- Six-month MoU renewal runway

Aggregation is done in Python over period-bounded queries to remain portable across SQLite and PostgreSQL. For very large datasets, the same response shape can be backed by a monthly rollup table refreshed on write or by a scheduled job.

---

## 11. Test map

`tests/test_api.py` exercises:

- Ops probes, SPA shell, API index
- Login success/failure, tampered JWT, auth requirement, demo accounts
- RBAC: viewer read-only, officer cannot read audit, manager cannot manage users
- College CRUD + duplicate code
- Company CRUD + search + pagination + detail graph
- Contact lifecycle + primary flag
- MoU date validation, duplicate-active guard, renewal successor, maintenance expiry
- Event creation, capacity guard, duplicate registration, registration status update
- Enquiry pipeline, overdue filter, follow-up auto-linking, completion
- Follow-up context validation
- Dashboard shape, health bounds, insights typing, global search
- Strategy playbooks, baseline-equals-live health, full scenario deltas, 404s, viewer access
- Renewal brief structure, Markdown export and missing-MoU handling
- Analytics totals/series consistency, growth windows, coverage matrix, forecast, funnel and period bounds
- Audit trail, metadata options, error shapes, user administration, self-deactivation guard
