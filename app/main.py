"""FastAPI application factory for Nexus CCRM."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import threading
import time
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .config import BASE_DIR, settings
from .db import SessionLocal, engine
from .models import Base
from .routers import analytics, auth, colleges, companies, dashboard, engagements, enquiries, events, exports, followups, mous, search, strategy, system, users
from .services import run_maintenance

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("ccrm")

APP_STARTED_AT = datetime.now(timezone.utc).isoformat()
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _provider() -> str:
    if os.getenv("RENDER"):
        return "render"
    if os.getenv("VERCEL"):
        return "vercel"
    if os.getenv("FLY_APP_NAME"):
        return "fly"
    if os.getenv("K_SERVICE"):
        return "cloud-run"
    return "local"


def _commit_sha() -> str | None:
    for name in (
        "RENDER_GIT_COMMIT",
        "VERCEL_GIT_COMMIT_SHA",
        "GIT_COMMIT",
        "CCRM_COMMIT",
        "SOURCE_VERSION",
    ):
        value = os.getenv(name)
        if value:
            return value.strip()
    return None


def _branch() -> str | None:
    for name in ("RENDER_GIT_BRANCH", "VERCEL_GIT_REF", "CCRM_BRANCH", "GIT_BRANCH"):
        value = os.getenv(name)
        if value:
            return value.strip()
    return None


def deployment_info() -> dict:
    commit = _commit_sha()
    provider = _provider()
    return {
        "service": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "provider": provider,
        "commit": commit,
        "commit_short": commit[:7] if commit else None,
        "branch": _branch(),
        "deployed": bool(commit) and provider != "local",
        "database": "sqlite" if settings.is_sqlite else "postgresql",
        "region": os.getenv("RENDER_REGION") or os.getenv("FLY_REGION") or None,
        "public_url": os.getenv("RENDER_EXTERNAL_URL") or None,
        "started_at": APP_STARTED_AT,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }


class RateLimiter:
    """Per-client sliding window rate limiter suitable for a single process."""

    def __init__(self, limit_per_minute: int) -> None:
        self.limit = limit_per_minute
        self.window = 60.0
        self.hits: dict[str, list[float]] = defaultdict(list)
        self.lock = threading.Lock()
        self._last_sweep = time.time()

    def check(self, key: str) -> tuple[bool, int]:
        now = time.time()
        with self.lock:
            bucket = [t for t in self.hits.get(key, []) if now - t < self.window]
            if len(bucket) >= self.limit:
                return False, int(self.window - (now - bucket[0])) + 1
            bucket.append(now)
            self.hits[key] = bucket
            if now - self._last_sweep > 300:
                self.hits = defaultdict(list, {k: v for k, v in self.hits.items() if v and now - v[-1] < self.window})
                self._last_sweep = now
            return True, 0


limiter = RateLimiter(settings.rate_limit_per_minute)


async def _maintenance_loop() -> None:
    while True:
        await asyncio.sleep(6 * 60 * 60)
        try:
            with SessionLocal() as db:
                result = run_maintenance(db)
                if result["mous_expired"]:
                    logger.info("Scheduled maintenance expired %s MoUs", result["mous_expired"])
        except Exception:  # pragma: no cover - background safety net
            logger.exception("Scheduled maintenance failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    try:
        with SessionLocal() as db:
            run_maintenance(db)
            if settings.auto_seed:
                from .seed_data import ensure_seed

                ensure_seed(db)
    except Exception:
        logger.exception("Startup initialisation failed")

    task = None
    if settings.enable_scheduler:
        task = asyncio.create_task(_maintenance_loop())
    logger.info(
        "%s v%s starting (env=%s, db=%s)",
        settings.app_name,
        __version__,
        settings.environment,
        "sqlite" if settings.is_sqlite else "external",
    )
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    app = FastAPI(
        title="Nexus CCRM API",
        version=__version__,
        description=(
            "Centralized College Corporate Relationship Management. "
            "Manage colleges, corporate partners, MoUs, engagements, events, enquiries and follow-ups "
            "from a single relationship graph."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time"],
    )

    @app.middleware("http")
    async def telemetry_and_guard(request: Request, call_next):
        started = time.perf_counter()
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        path = request.url.path
        if path.startswith("/api") and path not in {"/api/healthz"}:
            client = request.client.host if request.client else "unknown"
            allowed, retry_after = limiter.check(client)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Slow down and retry shortly.", "request_id": request_id},
                    headers={"Retry-After": str(retry_after), "X-Request-ID": request_id},
                )
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled error on %s %s", request.method, path)
            raise
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{elapsed_ms:.1f}ms"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "request_id": getattr(request.state, "request_id", None)},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Validation failed",
                "errors": [
                    {"field": ".".join(str(p) for p in err.get("loc", [])), "message": err.get("msg")}
                    for err in exc.errors()
                ],
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(IntegrityError)
    async def integrity_exception_handler(request: Request, exc: IntegrityError):
        logger.warning("Integrity error: %s", exc.orig)
        return JSONResponse(
            status_code=409,
            content={
                "detail": "That change conflicts with existing data (duplicate or referenced record).",
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception")
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected error occurred. Please retry.", "request_id": getattr(request.state, "request_id", None)},
        )

    api_routers = [
        auth.router,
        users.router,
        colleges.router,
        companies.router,
        companies.contacts_router,
        mous.router,
        events.router,
        engagements.router,
        enquiries.router,
        followups.router,
        dashboard.router,
        dashboard.intel_router,
        dashboard.insights_router,
        analytics.router,
        search.router,
        system.audit_router,
        system.meta_router,
        system.admin_router,
        strategy.router,
        exports.router,
    ]
    for router in api_routers:
        app.include_router(router)

    static_dir = BASE_DIR / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/healthz", tags=["ops"], summary="Liveness probe")
    def healthz():
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": __version__,
            "commit": _commit_sha(),
            "provider": _provider(),
        }

    @app.get("/api/deployment", tags=["ops"], summary="Live build and deployment information")
    def deployment():
        return deployment_info()

    @app.get("/health", include_in_schema=False)
    def health_alias():
        return healthz()

    @app.get("/readyz", tags=["ops"], summary="Readiness probe (database included)")
    def readyz():
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:  # pragma: no cover - infrastructure failure
            logger.error("Readiness check failed: %s", exc)
            return JSONResponse(status_code=503, content={"status": "unavailable", "database": "down"})
        return {"status": "ready", "database": "up", "version": __version__}

    @app.get("/api", tags=["ops"], summary="API index")
    def api_index():
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/api/docs",
            "deployment": "/api/deployment",
            "modules": [
                "auth", "users", "colleges", "companies", "contacts", "mous", "events",
                "engagements", "enquiries", "followups", "dashboard", "analytics", "strategy",
                "insights", "search", "audit", "exports",
            ],
        }

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index(request: Request):
        return templates.TemplateResponse(
            request,
            "index.html",
            {"app_name": settings.app_name, "version": __version__, "demo_mode": settings.demo_mode},
        )

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>'
            '<rect width="64" height="64" rx="16" fill="url(#g)"/>'
            '<path d="M20 44V20l24 24V20" fill="none" stroke="#0b1020" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
            "</svg>"
        )
        return HTMLResponse(svg, media_type="image/svg+xml")

    return app


app = create_app()
