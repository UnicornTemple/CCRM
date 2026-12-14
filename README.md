# Nexus CCRM

**Centralized College Corporate Relationship Management** — a Python full-stack platform for running every campus–corporate partnership from one calm, auditable relationship graph.

> Object Automation Open Challenge submission. Focus areas: **reliability, scalability and creativity** — shipped as a working product, not a slide deck.
>
> **Nexus demo login:** `admin@nexusccrm.in` / `Admin@123` (Admin). All demo roles are listed under [Demo accounts](#demo-accounts).

![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Tests](https://img.shields.io/badge/tests-30%20passing-4ade80)
![License](https://img.shields.io/badge/license-MIT-7182ff)

---

## What it does

| Capability | What ships |
|---|---|
| **Corporate partners** | 360° company profile, tiering, owner, contacts, health score and "next best action" |
| **Campus network** | College directory with placement officers, accreditation, MoU coverage and engagement history |
| **MoUs** | Draft → active → expired lifecycle, validity windows, expiry countdown, duplicate-active guard, one-click renewal |
| **Events** | Workshops, drives, hackathons with capacity-aware registrations and waitlists |
| **Student engagements** | Internships, placements, projects, research, training with student counts and stipend/package tracking |
| **Enquiries pipeline** | Drag-and-drop kanban (Open → In progress → Resolved → Closed), priority, source, owner, due dates and overdue detection |
| **Follow-ups** | Queue with overdue / due-today counters, completion timestamps and automatic enquiry linkage |
| **Relationship intelligence** | Deterministic 0–100 health score, renewal radar, SLA ageing, coverage gaps, account-risk signals |
| **Strategy Lab** | What-if simulator with marginal impact per lever, playbooks, recommended sequence and downloadable action plan |
| **Renewal brief** | Data-driven MoU renewal brief with highlights, talking points, recommended scope, next steps and Markdown export |
| **Growth analytics** | 6/12/24-month growth ledger, interactive multi-series chart, coverage heatmap, funnel, forecast and owner leaderboard |
| **Governance** | Role-based access (Viewer / Officer / Manager / Admin), full audit trail, maintenance sweep and CSV exports |
| **Experience** | Persisted light/dark theme, collapsible sidebar, live notification center, accessible focus states and reduced-motion support |
| **Global search** | `Ctrl + K` command palette across companies, colleges, contacts, MoUs, events, engagements and enquiries |

Everything below is implemented in this repository and runs locally with zero external services.

---

## Quick start (2 minutes)

### Windows PowerShell

```powershell
# 1. Create the environment (Python 3.12 or 3.13)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Seed the showcase dataset
python -m app.seed_data --reset

# 4. Run
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**.

### macOS / Linux

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed_data --reset
uvicorn app.main:app --reload
```

On first boot the app also creates the schema automatically and seeds demo data if the database is empty
(`CCRM_AUTO_SEED=true` by default).

> **Troubleshooting:** if `python -m venv .venv` creates a `bin/` folder instead of `Scripts/`, you are using an MSYS2/Cygwin Python. Use the official CPython launcher instead, e.g. `py -3.13 -m venv .venv` (or the full path to `python.exe` from python.org).

### Demo accounts

| Role | Email | Password | Can do |
|---|---|---|---|
| **Admin** | `admin@nexusccrm.in` | `Admin@123` | Everything + team management |
| **Manager** | `priya@nexusccrm.in` | `Manager@123` | Delete, audit trail, maintenance |
| **Officer** | `arjun@nexusccrm.in` | `Officer@123` | Create/edit all relationship records |
| **Viewer** | `viewer@nexusccrm.in` | `Viewer@123` | Read-only analytics and profiles |

The login screen has one-click demo account chips.

---

## 5-minute judge tour

1. **Dashboard** — KPIs, six-month engagement momentum chart, MoU donut, relationship leaders, live signals and the overdue follow-up queue.
2. **Top bar** — switch light/dark theme, collapse the sidebar, and open the signal bell for live notifications.
3. **`Ctrl + K`** — type `infosys` and open a company without touching the navigation.
3. **Companies → any row** — 360° drawer: health ring, next best action, contacts, MoUs, engagements, enquiries, timeline.
4. **Enquiries** — drag a card from *Open* to *In progress*; the change is persisted and audited.
5. **Insights** — expiring MoUs, SLA-aged enquiries, at-risk strategic accounts, uncovered colleges and under-subscribed events.
6. **MoUs** — sorted by expiry; hit the renew icon on an active MoU to create a successor agreement.
7. **Strategy Lab** — pick a partner, apply a playbook (try *Full-court press*) and watch the projected health score, marginal impact and recommended sequence. Download the action plan.
8. **MoUs → sparkles icon** — open the renewal brief and download the Markdown brief.
9. **Analytics** — switch 6/12/24-month windows, toggle chart series, hover points, change the coverage heatmap lens and inspect the forecast.
10. **Events → any row** — capacity progress, registrations and student registration flow.
11. **Audit trail** — every mutation, login and maintenance sweep, with actor and timestamp.
12. **Export CSV** on any list page for an operational hand-off.
13. **`/api/docs`** — generated OpenAPI documentation for all 79 endpoints.

---

## Architecture

```
┌──────────────────────────┐        HTTPS / JWT        ┌────────────────────────────────────┐
│  Single-page app         │ ────────────────────────> │  FastAPI application               │
│  vanilla JS + CSS        │ <──────────────────────── │  routers → services → SQLAlchemy   │
│  no build step, no CDN   │        JSON + headers     │  JWT auth · RBAC · audit · limits  │
└──────────────────────────┘                           └──────────────┬─────────────────────┘
                                                                      │
                                                   ┌──────────────────▼──────────────────┐
                                                   │  PostgreSQL (production)            │
                                                   │  SQLite (local demo)                │
                                                   │  indexed, FK-enforced, WAL          │
                                                   └─────────────────────────────────────┘
```

**Backend** — FastAPI + Pydantic v2 + SQLAlchemy 2.0. Stateless HS256 JWTs and PBKDF2 password hashing are implemented with the Python standard library, keeping the runtime dependency surface small.

**Frontend** — a hand-built SPA served by FastAPI. No Node build, no CDN, no external font or chart library: SVG charts, CSS conic-gradient donuts, hash routing, accessible drawers/modals and a command palette.

**Score engine** — bulk aggregate SQL (no N+1) computes relationship health, then a pure function applies weighted factors and derives the next best action. Insights reuse the same scores.

Full design notes: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Project structure

```
CCRM/
├─ app/
│  ├─ main.py              # app factory, middleware, probes, SPA serving
│  ├─ config.py            # environment-driven settings
│  ├─ db.py                # engine/session, SQLite pragmas, UTC helpers
│  ├─ models.py            # 11-domain ORM models with indexes/FKs
│  ├─ schemas.py           # Pydantic v2 request/response contracts
│  ├─ security.py          # PBKDF2, HS256 JWT, login throttle
│  ├─ deps.py              # auth/RBAC dependencies, pagination, sorting
│  ├─ serializers.py       # bulk serialization with health enrichment
│  ├─ services.py          # health scoring, insights, timelines, maintenance
│  ├─ strategy.py          # what-if simulator, playbooks, renewal brief generator
│  ├─ analytics.py         # monthly growth, coverage matrix, funnel, forecast
│  ├─ seed_data.py         # deterministic showcase dataset
│  └─ routers/             # auth, users, colleges, companies, contacts, mous,
│                          # events, engagements, enquiries, followups, dashboard,
│                          # analytics, strategy, search, audit/meta/admin, exports
├─ templates/index.html    # SPA shell + inline SVG icon sprite
├─ static/css/app.css      # design system, responsive, print-ready
├─ static/js/app.js        # router, views, forms, charts, kanban, palette, lab, analytics
├─ tests/                  # 30 end-to-end API tests
├─ docs/ARCHITECTURE.md
├─ Dockerfile
├─ docker-compose.yml      # app + PostgreSQL
└─ requirements.txt
```

---

## API surface

Interactive docs: **`/api/docs`** · ReDoc: **`/api/redoc`** · OpenAPI: **`/api/openapi.json`**

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/login` · `GET /api/auth/me` · `POST /api/auth/logout` · `GET /api/auth/demo-accounts` |
| Companies | `GET/POST /api/companies` · `GET/PATCH/DELETE /api/companies/{id}` |
| Contacts | `GET/POST /api/contacts` · `GET/PATCH/DELETE /api/contacts/{id}` |
| Colleges | `GET/POST /api/colleges` · `GET/PATCH/DELETE /api/colleges/{id}` |
| MoUs | `GET/POST /api/mous` · `GET/PATCH/DELETE /api/mous/{id}` · `POST /api/mous/{id}/renew` |
| Events | `GET/POST /api/events` · `GET/PATCH/DELETE /api/events/{id}` · registrations CRUD |
| Engagements | `GET/POST /api/engagements` · `GET/PATCH/DELETE /api/engagements/{id}` |
| Enquiries | `GET/POST /api/enquiries` · `GET/PATCH/DELETE /api/enquiries/{id}` |
| Follow-ups | `GET/POST /api/followups` · `GET/PATCH/DELETE /api/followups/{id}` · `POST /{id}/complete` · `GET /summary` |
| Intelligence | `GET /api/dashboard/summary` · `GET /api/relationships/health` · `GET /api/insights` |
| Analytics | `GET /api/analytics/overview?months=6\|12\|24` |
| Strategy Lab | `GET /api/strategy/playbooks` · `POST /api/strategy/companies/{id}/simulate` · `GET /api/strategy/mous/{id}/renewal-brief` · `GET /api/strategy/mous/{id}/renewal-brief.md` |
| Search | `GET /api/search?q=…` |
| Governance | `GET /api/audit` · `GET /api/meta/options` · `POST /api/admin/maintenance/run` |
| Exports | `GET /api/export/{companies,colleges,mous,events,engagements,enquiries,followups}.csv` |
| Ops | `GET /healthz` · `GET /readyz` |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@nexusccrm.in","password":"Admin@123"}'

curl "http://127.0.0.1:8000/api/relationships/health?grade=AT_RISK" \
  -H "Authorization: Bearer <token>"
```

All list endpoints support `page`, `page_size` (max 100), `q` and resource-specific filters, plus whitelisted sorting.
Errors are consistent JSON: `{"detail": "...", "request_id": "..."}`; validation errors include a field-level `errors` array.

---

## Relationship health (creativity with a rulebook)

Each company gets a **0–100 score**, recomputed from live data with a fixed number of aggregate queries:

| Factor | Weight |
|---|---|
| Recency of last touchpoint (follow-up / engagement / event / MoU) | up to **35** |
| Active MoU | **20** |
| Engagements in the last 180 days | up to **25** (8 per engagement) |
| Recent joint event | **8** |
| Relationship tier | 1–5 |
| Open / high-priority enquiries | penalties up to **−16** |
| Paused / blacklisted | score capped at 15 |

Grades: **STRONG ≥ 75**, **WARM 45–74**, **AT_RISK < 45**. Each grade maps to a recommended next action, e.g. *"Renew MoU expiring in 10 days"*, *"Schedule a reconnect call"* or *"Resolve the high-priority enquiry"*.

The insights engine converts the same graph into ranked, actionable signals (critical → warning → info → success), so the dashboard never shows vanity metrics without a next step.

### Strategy Lab & renewal briefs

The **Strategy Lab** applies the same scoring weights to simulated metrics, so projections cannot drift from live health. Levers (reconnect, resolve enquiries, add engagements, host event, formalise MoU) are applied in a fixed order and each returns its marginal score impact, effort level and rationale. The result includes the projected grade, risks, factor changes, recommended sequence, data coverage and a downloadable action plan. It is read-only — no records are created.

The **renewal brief** builds a brief for any MoU from live data: students impacted and engagements in the last 12 months, events delivered, open enquiries, health, momentum, risk level, talking points, recommended scope and dated next steps. It can be downloaded as Markdown.

### Growth analytics

The **Analytics** workspace compares the trailing 6/12/24 months against the immediately preceding window of the same length. It includes a new-record ledger, multi-series chart with hover tooltips and toggleable legend, enquiry funnel, engagement mix, owner leaderboard, MoU renewal runway, a linear-trend quarterly forecast, and a corporate × campus coverage heatmap that switches between students, engagements and events.

---

## Reliability

- **Probes** — `/healthz` (liveness) and `/readyz` (database round-trip) for orchestrators.
- **Consistent errors** — typed validation errors, 404s, 409 conflicts, global 500 guard; every response carries `X-Request-ID` and `X-Process-Time`.
- **Conflict guards** — duplicate company/college codes, duplicate active MoUs, duplicate event registrations and over-capacity registrations return deterministic `409`s.
- **Role enforcement** — Viewer < Officer < Manager < Admin, enforced server-side; the last active admin cannot be removed.
- **Login protection** — failed-login sliding-window throttle (per email) with `429 + Retry-After`.
- **Rate limiting** — per-client sliding window on all API routes.
- **Data integrity** — foreign keys on, SQLite WAL + busy timeout, PostgreSQL `pool_pre_ping`, transactional handlers, UTC timestamps.
- **Automatic housekeeping** — MoUs expire themselves at startup and every 6 hours; manual sweep available to managers.
- **Audit trail** — creates, updates, deletes, logins, renewals, exports and maintenance are recorded with actor and summary.
- **Tests** — 30 end-to-end API tests cover auth/RBAC, CRUD, pagination, validation, conflicts, renewals, capacity, overdue logic, insights, search, audit, user administration, analytics, simulation and renewal briefs.

Run them:

```bash
pytest -q
# 30 passed
```

---

## Scalability

- **Stateless API** — JWT auth means any replica can serve any request; no sticky sessions.
- **No N+1 list reads** — stats and health are fetched with grouped aggregate queries; page payloads enrich in bulk.
- **Server-side pagination / filtering / sorting** — every list is bounded (`page_size ≤ 100`); indexes cover names, statuses, dates and foreign keys.
- **Database ready** — SQLite for the demo, PostgreSQL (psycopg 3) for production via `DATABASE_URL`; connection pool sizes are configurable in code and swap without app changes.
- **Stateless frontend** — static assets can sit behind any CDN.
- **Background maintenance** — asyncio scheduler can be replaced by Celery/Arq + Redis for multi-replica deployments; the business function is already isolated in `services.run_maintenance`.
- **Horizontal scaling recipe** — run N uvicorn/gunicorn workers behind a load balancer, point them at managed PostgreSQL, move rate-limit/login-throttle counters to Redis, and serve `/static` through a CDN.
- **Docker** — single-service SQLite compose or app + PostgreSQL compose; healthcheck wired for orchestration.

```bash
docker compose up --build
# app on http://localhost:8000, PostgreSQL 16 behind it
```

---

## Deployment

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/UnicornTemple/CCRM)

`render.yaml` provisions a Docker web service and a managed PostgreSQL database. The application binds to Render's `$PORT`, normalizes the PostgreSQL URL to the bundled `psycopg` driver and generates a production JWT secret.

Full guide: [`DEPLOYMENT.md`](DEPLOYMENT.md).

### Pushed vs deployed

`GET /api/deployment` returns the commit SHA and provider currently running. Compare it with `git rev-parse HEAD`:

```bash
git rev-parse HEAD
curl -s https://<service-url>/api/deployment
curl -s https://<service-url>/readyz
```

If the live commit matches the latest commit, that code is deployed. If the repository is ahead, the new code is pushed but not deployed yet. The sidebar shows `v<version> · <commit>` on a hosted deployment and `v<version> · local` locally.

---

## Security notes

- Passwords are PBKDF2-SHA256 with 260,000 iterations and per-password salts (stdlib only).
- Tokens are HS256 JWTs with issuer, `iat`, `exp`, `jti`; tampered or expired tokens are rejected.
- `CCRM_SECRET_KEY` **must** be set to a strong random value in production; the default is development-only.
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) are applied on every response.
- The API is CORS-restricted by configuration; no wildcard by default.
- Audit entries and role checks make privilege changes traceable.

Production hardening checklist: set `CCRM_ENV=production`, rotate `CCRM_SECRET_KEY`, disable `CCRM_DEMO_MODE`, terminate TLS at the proxy, back up PostgreSQL, ship audit logs to durable storage.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./ccrm.db` | SQLAlchemy URL (`postgresql+psycopg://…`) |
| `CCRM_SECRET_KEY` | dev placeholder | JWT signing key |
| `CCRM_ENV` | `development` | `production` enables stricter defaults |
| `CCRM_TOKEN_MINUTES` | `720` | Access-token lifetime |
| `CCRM_AUTO_SEED` | `true` | Seed demo data when the DB is empty |
| `CCRM_ENABLE_SCHEDULER` | `true` | 6-hourly maintenance loop |
| `CCRM_DEMO_MODE` | `true` | Exposes demo credential chips |
| `CCRM_RATE_LIMIT` | `600` | API requests/minute/client |
| `CCRM_LOGIN_ATTEMPTS` | `10` | Failed logins per 5 minutes |
| `CCRM_CORS_ORIGINS` | localhost origins | Comma-separated allowlist |

Copy `.env.example` for a documented starting point.

---

## Seed dataset

`python -m app.seed_data --reset` creates a deterministic, realistic network:

- 4 users across all roles
- 12 Indian colleges (COEP, VIT, NIT Trichy, DTU, BITS, IIIT-H, CET, PES, Jadavpur, Anna University, MIT Manipal, SPIT)
- 14 corporate partners (Infosys, TCS, Zoho, Freshworks, Persistent, Thoughtworks, Bosch, Qualcomm, Razorpay, Zerodha, Siemens, Deloitte, LTTS, Google)
- 15 MoUs (active, expiring soon, draft, expired, terminated)
- 15 events with registrations
- 24 student engagements and 772 students engaged
- 20 enquiries and 30+ follow-ups with realistic overdue/upcoming mix
- An audit trail seeded for the dashboard feed

---

## Roadmap

- Email/Teams reminders for follow-ups and MoU expiries
- Document uploads with object storage and signed URLs
- Saved views and CSV imports
- Multi-tenant organization scoping
- Redis-backed cache and rate limits for multi-replica deployments
- SSO (OIDC) and fine-grained per-region permissions

---

## License

MIT — see [`LICENSE`](LICENSE).
