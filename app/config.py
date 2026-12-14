"""Application configuration, sourced from environment variables.

The defaults are intentionally safe for local demos; production deployments
should always provide ``CCRM_SECRET_KEY`` and a managed ``DATABASE_URL``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [part.strip() for part in raw.split(",") if part.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "Nexus CCRM"
    app_version: str = "1.3.4"
    environment: str = os.getenv("CCRM_ENV", "development")
    secret_key: str = os.getenv("CCRM_SECRET_KEY", "dev-only-change-me-please-32-chars")
    access_token_minutes: int = _env_int("CCRM_TOKEN_MINUTES", 12 * 60)
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'ccrm.db').as_posix()}")
    cors_origins: list[str] = field(
        default_factory=lambda: _env_list("CCRM_CORS_ORIGINS", ["http://localhost:8000", "http://127.0.0.1:8000"])
    )
    auto_seed: bool = _env_bool("CCRM_AUTO_SEED", True)
    enable_scheduler: bool = _env_bool("CCRM_ENABLE_SCHEDULER", True)
    rate_limit_per_minute: int = _env_int("CCRM_RATE_LIMIT", 600)
    login_attempts_per_5min: int = _env_int("CCRM_LOGIN_ATTEMPTS", 10)
    demo_mode: bool = _env_bool("CCRM_DEMO_MODE", True)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"prod", "production"}


settings = Settings()
