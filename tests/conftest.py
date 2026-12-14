"""Pytest fixtures: isolated SQLite database seeded with the demo dataset."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
TEST_DB = BASE / "test_ccrm.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["CCRM_AUTO_SEED"] = "0"
os.environ["CCRM_ENABLE_SCHEDULER"] = "0"
os.environ["CCRM_RATE_LIMIT"] = "100000"
os.environ["CCRM_DEMO_MODE"] = "true"
os.environ["CCRM_SECRET_KEY"] = "test-secret-key-that-is-long-enough"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed_data import seed  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(TEST_DB) + suffix)
        if path.exists():
            try:
                path.unlink()
            except PermissionError:
                pass


@pytest.fixture(scope="session")
def admin_headers(client):
    response = client.post(
        "/api/auth/login", json={"email": "admin@nexusccrm.in", "password": "Admin@123"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def manager_headers(client):
    response = client.post(
        "/api/auth/login", json={"email": "priya@nexusccrm.in", "password": "Manager@123"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def officer_headers(client):
    response = client.post(
        "/api/auth/login", json={"email": "arjun@nexusccrm.in", "password": "Officer@123"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def viewer_headers(client):
    response = client.post(
        "/api/auth/login", json={"email": "viewer@nexusccrm.in", "password": "Viewer@123"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
