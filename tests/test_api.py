"""End-to-end API tests covering auth, CRUD, business rules and intelligence."""

from __future__ import annotations

import uuid
from datetime import date, timedelta


from app.db import SessionLocal
from app.models import MoU


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# Ops + auth
# ---------------------------------------------------------------------------
def test_health_and_readiness(client):
    assert client.get("/healthz").json()["status"] == "ok"
    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["database"] == "up"
    assert client.get("/").status_code == 200
    assert client.get("/api").json()["docs"] == "/api/docs"
    deployment = client.get("/api/deployment")
    assert deployment.status_code == 200
    info = deployment.json()
    for field in ("version", "provider", "deployed", "database", "commit", "server_time"):
        assert field in info
    assert info["database"] == "sqlite"
    assert info["deployed"] is False


def test_login_and_me(client, admin_headers):
    response = client.get("/api/auth/me", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "ADMIN"
    assert body["email"] == "admin@nexusccrm.in"


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/auth/login", json={"email": "admin@nexusccrm.in", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert "Invalid" in response.json()["detail"]


def test_demo_accounts_available(client):
    response = client.get("/api/auth/demo-accounts")
    assert response.status_code == 200
    assert len(response.json()["accounts"]) == 4


def test_authentication_is_required(client):
    response = client.get("/api/companies")
    assert response.status_code == 401
    body = response.json()
    assert body["request_id"]
    assert response.headers["x-request-id"] == body["request_id"]
    assert client.get("/api/dashboard/summary").status_code == 401


def test_tampered_token_is_rejected(client, admin_headers):
    token = admin_headers["Authorization"].split(" ")[1]
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token[:-3]}abc"})
    assert response.status_code == 401


def test_viewer_is_read_only(client, viewer_headers):
    assert client.get("/api/companies", headers=viewer_headers).status_code == 200
    response = client.post(
        "/api/companies",
        headers=viewer_headers,
        json={"name": unique("Viewer Co"), "industry": "Testing"},
    )
    assert response.status_code == 403


def test_officer_cannot_manage_audit(client, officer_headers):
    assert client.get("/api/audit", headers=officer_headers).status_code == 403


# ---------------------------------------------------------------------------
# Colleges + companies
# ---------------------------------------------------------------------------
def test_college_crud_and_duplicate_code(client, officer_headers, manager_headers):
    code = f"T{uuid.uuid4().hex[:5].upper()}"
    payload = {
        "name": unique("Test Institute"),
        "code": code,
        "city": "Pune",
        "state": "Maharashtra",
        "type": "PRIVATE",
        "student_count": 1200,
    }
    created = client.post("/api/colleges", headers=officer_headers, json=payload)
    assert created.status_code == 201, created.text
    college = created.json()
    assert college["code"] == code
    assert college["mou_count"] == 0

    duplicate = client.post("/api/colleges", headers=officer_headers, json=payload)
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/colleges/{college['id']}", headers=officer_headers, json={"student_count": 1500}
    )
    assert updated.status_code == 200
    assert updated.json()["student_count"] == 1500

    detail = client.get(f"/api/colleges/{college['id']}", headers=officer_headers)
    assert detail.status_code == 200
    assert detail.json()["college"]["code"] == code

    deleted = client.delete(f"/api/colleges/{college['id']}", headers=manager_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/colleges/{college['id']}", headers=officer_headers).status_code == 404


def test_company_crud_search_and_pagination(client, officer_headers, manager_headers):
    name = unique("Acme Analytics")
    payload = {
        "name": name,
        "industry": "Analytics",
        "tier": "PREFERRED",
        "status": "ACTIVE",
        "hq_city": "Pune",
    }
    created = client.post("/api/companies", headers=officer_headers, json=payload)
    assert created.status_code == 201, created.text
    company = created.json()
    assert company["health_score"] is not None

    duplicate = client.post("/api/companies", headers=officer_headers, json=payload)
    assert duplicate.status_code == 409

    search = client.get(f"/api/companies?q={name}", headers=officer_headers)
    assert search.status_code == 200
    assert search.json()["total"] == 1

    paged = client.get("/api/companies?page=1&page_size=5", headers=officer_headers)
    body = paged.json()
    assert len(body["items"]) == 5
    assert body["pages"] >= 2

    detail = client.get(f"/api/companies/{company['id']}", headers=officer_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["health"]["company_id"] == company["id"]
    assert "next_action" in body["health"]
    assert isinstance(body["timeline"], list)

    deleted = client.delete(f"/api/companies/{company['id']}", headers=manager_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/companies/{company['id']}", headers=officer_headers).status_code == 404


def test_contact_lifecycle_and_primary_flag(client, admin_headers, officer_headers, manager_headers):
    companies = client.get("/api/companies?page_size=1", headers=admin_headers).json()["items"]
    company_id = companies[0]["id"]
    email = f"test.{uuid.uuid4().hex[:6]}@example.com"
    created = client.post(
        "/api/contacts",
        headers=officer_headers,
        json={
            "company_id": company_id,
            "name": "Test Contact",
            "designation": "Campus Lead",
            "email": email,
            "is_primary": True,
        },
    )
    assert created.status_code == 201, created.text
    contact = created.json()
    assert contact["is_primary"] is True

    fetched = client.get(f"/api/contacts/{contact['id']}", headers=officer_headers)
    assert fetched.status_code == 200
    assert fetched.json()["company_id"] == company_id

    patched = client.patch(
        f"/api/contacts/{contact['id']}", headers=officer_headers, json={"designation": "Senior Lead"}
    )
    assert patched.status_code == 200
    assert patched.json()["designation"] == "Senior Lead"

    removed = client.delete(f"/api/contacts/{contact['id']}", headers=manager_headers)
    assert removed.status_code == 204


# ---------------------------------------------------------------------------
# MoUs
# ---------------------------------------------------------------------------
def test_mou_validation_duplicate_and_renewal(client, admin_headers, officer_headers):
    colleges = client.get("/api/colleges?page_size=1", headers=admin_headers).json()["items"]
    company = client.post(
        "/api/companies",
        headers=officer_headers,
        json={"name": unique("MoU Partner"), "industry": "Testing"},
    ).json()
    payload = {
        "college_id": colleges[0]["id"],
        "company_id": company["id"],
        "title": unique("Test MoU"),
        "valid_from": date.today().isoformat(),
        "valid_until": (date.today() + timedelta(days=365)).isoformat(),
        "status": "ACTIVE",
    }
    created = client.post("/api/mous", headers=officer_headers, json=payload)
    assert created.status_code == 201, created.text
    mou = created.json()
    assert mou["days_to_expiry"] in (364, 365)

    bad_dates = client.post(
        "/api/mous",
        headers=officer_headers,
        json={**payload, "title": unique("Bad Dates"), "valid_from": "2027-01-01", "valid_until": "2026-01-01"},
    )
    assert bad_dates.status_code == 422

    duplicate = client.post(
        "/api/mous", headers=officer_headers, json={**payload, "title": unique("Duplicate Active")}
    )
    assert duplicate.status_code == 409

    # Guard must also hold when an existing active MoU is repointed through PATCH.
    other_company = client.post(
        "/api/companies",
        headers=officer_headers,
        json={"name": unique("MoU Partner Two"), "industry": "Testing"},
    ).json()
    second = client.post(
        "/api/mous",
        headers=officer_headers,
        json={**payload, "company_id": other_company["id"], "title": unique("Second Active")},
    )
    assert second.status_code == 201, second.text
    repointed = client.patch(
        f"/api/mous/{second.json()['id']}",
        headers=officer_headers,
        json={"company_id": company["id"]},
    )
    assert repointed.status_code == 409

    renewed = client.post(f"/api/mous/{mou['id']}/renew?months=12", headers=officer_headers)
    assert renewed.status_code == 201, renewed.text
    successor = renewed.json()
    assert successor["id"] != mou["id"]
    assert successor["status"] == "ACTIVE"
    assert successor["valid_until"] > successor["valid_from"]


def test_maintenance_expires_lapsed_mou(client, admin_headers):
    colleges = client.get("/api/colleges?page_size=1", headers=admin_headers).json()["items"]
    companies = client.get("/api/companies?page_size=1", headers=admin_headers).json()["items"]
    with SessionLocal() as db:
        lapsed = MoU(
            college_id=colleges[0]["id"],
            company_id=companies[0]["id"],
            title=unique("Lapsed MoU"),
            valid_from=date.today() - timedelta(days=400),
            valid_until=date.today() - timedelta(days=10),
            status="ACTIVE",
        )
        db.add(lapsed)
        db.commit()
        mou_id = lapsed.id
    response = client.post("/api/admin/maintenance/run", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["mous_expired"] >= 1
    with SessionLocal() as db:
        assert db.get(MoU, mou_id).status == "EXPIRED"


# ---------------------------------------------------------------------------
# Events + registrations
# ---------------------------------------------------------------------------
def test_event_capacity_and_duplicate_registration(client, admin_headers, officer_headers):
    colleges = client.get("/api/colleges?page_size=1", headers=admin_headers).json()["items"]
    created = client.post(
        "/api/events",
        headers=officer_headers,
        json={
            "title": unique("Capacity Test Event"),
            "type": "WORKSHOP",
            "college_id": colleges[0]["id"],
            "starts_at": (date.today() + timedelta(days=5)).isoformat() + "T10:00:00",
            "capacity": 1,
            "mode": "ONLINE",
            "status": "PLANNED",
        },
    )
    assert created.status_code == 201, created.text
    event = created.json()

    student_email = f"student.{uuid.uuid4().hex[:6]}@campus.edu"
    registration = client.post(
        f"/api/events/{event['id']}/registrations",
        headers=officer_headers,
        json={"student_name": "Test Student", "student_email": student_email},
    )
    assert registration.status_code == 201, registration.text

    duplicate = client.post(
        f"/api/events/{event['id']}/registrations",
        headers=officer_headers,
        json={"student_name": "Test Student", "student_email": student_email},
    )
    assert duplicate.status_code == 409

    overflow = client.post(
        f"/api/events/{event['id']}/registrations",
        headers=officer_headers,
        json={"student_name": "Second Student", "student_email": f"s.{uuid.uuid4().hex[:5]}@campus.edu"},
    )
    assert overflow.status_code == 409

    detail = client.get(f"/api/events/{event['id']}", headers=officer_headers)
    assert detail.status_code == 200
    assert detail.json()["event"]["registered_count"] == 1

    status_update = client.patch(
        f"/api/events/{event['id']}/registrations/{registration.json()['id']}",
        headers=officer_headers,
        json={"status": "ATTENDED"},
    )
    assert status_update.status_code == 200
    assert status_update.json()["status"] == "ATTENDED"


# ---------------------------------------------------------------------------
# Enquiries + follow-ups
# ---------------------------------------------------------------------------
def test_enquiry_pipeline_and_followup_completion(client, officer_headers):
    companies = client.get("/api/companies?page_size=1", headers=officer_headers).json()["items"]
    company_id = companies[0]["id"]
    created = client.post(
        "/api/enquiries",
        headers=officer_headers,
        json={
            "subject": unique("Quarterly hiring review"),
            "company_id": company_id,
            "priority": "HIGH",
            "status": "OPEN",
            "source": "EMAIL",
            "due_date": (date.today() - timedelta(days=2)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    enquiry = created.json()
    assert enquiry["is_overdue"] is True
    assert enquiry["owner"] is not None

    overdue_list = client.get("/api/enquiries?overdue=true&page_size=100", headers=officer_headers)
    assert any(item["id"] == enquiry["id"] for item in overdue_list.json()["items"])

    followup = client.post(
        "/api/followups",
        headers=officer_headers,
        json={"enquiry_id": enquiry["id"], "type": "CALL", "due_at": (date.today() - timedelta(days=1)).isoformat() + "T10:00:00"},
    )
    assert followup.status_code == 201, followup.text
    followup_body = followup.json()
    assert followup_body["company_id"] == company_id
    assert followup_body["is_overdue"] is True

    completed = client.post(f"/api/followups/{followup_body['id']}/complete", headers=officer_headers)
    assert completed.status_code == 200
    assert completed.json()["status"] == "DONE"
    assert completed.json()["completed_at"] is not None
    assert completed.json()["is_overdue"] is False

    patched = client.patch(
        f"/api/enquiries/{enquiry['id']}", headers=officer_headers, json={"status": "IN_PROGRESS"}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "IN_PROGRESS"


def test_followup_requires_context(client, officer_headers):
    response = client.post(
        "/api/followups",
        headers=officer_headers,
        json={"type": "CALL", "due_at": "2026-12-20T10:00:00"},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Intelligence, search, dashboard, audit
# ---------------------------------------------------------------------------
def test_dashboard_summary_shape(client, admin_headers):
    response = client.get("/api/dashboard/summary", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    for field in [
        "companies_total", "colleges_total", "mous_active", "enquiries_open",
        "health_avg", "trend", "top_companies", "upcoming_events", "expiring_mous",
        "recent_activity", "momentum_pct",
    ]:
        assert field in body
    assert len(body["trend"]) == 6
    assert 0 <= body["health_avg"] <= 100


def test_health_scores_are_bounded_and_actionable(client, admin_headers):
    response = client.get("/api/relationships/health?limit=100", headers=admin_headers)
    assert response.status_code == 200
    cards = response.json()
    assert len(cards) >= 10
    for card in cards:
        assert 0 <= card["score"] <= 100
        assert card["grade"] in {"STRONG", "WARM", "AT_RISK"}
        assert card["next_action"]
        assert card["last_touch"] is None or card["last_touch"] <= "2999-01-01"


def test_insights_are_ranked_and_typed(client, admin_headers):
    response = client.get("/api/insights", headers=admin_headers)
    assert response.status_code == 200
    insights = response.json()
    assert insights
    severities = {item["severity"] for item in insights}
    assert severities <= {"critical", "warning", "info", "success"}
    for item in insights:
        assert item["title"] and item["action"]


def test_global_search(client, admin_headers):
    response = client.get("/api/search?q=infosys", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "infosys"
    assert any(hit["kind"] == "company" for hit in body["hits"])
    assert body["took_ms"] >= 0

    engagement_hits = client.get("/api/search?q=internship", headers=admin_headers)
    assert engagement_hits.status_code == 200
    assert any(hit["kind"] == "engagement" for hit in engagement_hits.json()["hits"])


def test_audit_trail_and_role_guard(client, admin_headers):
    response = client.get("/api/audit?page_size=5", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["total"] > 0
    assert all(item["summary"] for item in response.json()["items"])


def test_meta_options(client, admin_headers):
    response = client.get("/api/meta/options", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert "STRATEGIC" in body["tiers"]
    assert body["owners"]
    assert "Infosys" in body["industries"] or "IT Services" in body["industries"]


def test_not_found_and_validation_error_shapes(client, admin_headers):
    missing = client.get("/api/companies/999999", headers=admin_headers)
    assert missing.status_code == 404
    assert "not found" in missing.json()["detail"]

    invalid = client.post("/api/companies", headers=admin_headers, json={"name": "x"})
    assert invalid.status_code == 422
    body = invalid.json()
    assert body["detail"] == "Validation failed"
    assert body["errors"]


def test_user_administration_is_admin_only(client, admin_headers, manager_headers):
    assert client.get("/api/users", headers=manager_headers).status_code == 200
    payload = {
        "name": "Test Officer",
        "email": f"test.{uuid.uuid4().hex[:6]}@nexusccrm.in",
        "password": "Password@123",
        "role": "OFFICER",
    }
    forbidden = client.post("/api/users", headers=manager_headers, json=payload)
    assert forbidden.status_code == 403
    created = client.post("/api/users", headers=admin_headers, json=payload)
    assert created.status_code == 201, created.text
    user = created.json()
    assert user["role"] == "OFFICER"
    disabled = client.delete(f"/api/users/{user['id']}", headers=admin_headers)
    assert disabled.status_code == 204


def test_cannot_deactivate_self(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers).json()
    response = client.delete(f"/api/users/{me['id']}", headers=admin_headers)
    assert response.status_code == 409


def test_csv_exports_and_audit(client, admin_headers, viewer_headers):
    response = client.get("/api/export/companies.csv", headers=viewer_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert response.text.splitlines()[0].startswith("id,name,industry")

    events = client.get("/api/export/events.csv", headers=admin_headers)
    assert events.status_code == 200
    assert "title,type,mode" in events.text.splitlines()[0]
    assert client.get("/api/export/companies.csv").status_code == 401


# ---------------------------------------------------------------------------
# Strategy Studio + analytics
# ---------------------------------------------------------------------------
def test_strategy_playbooks_and_simulation(client, viewer_headers):
    playbooks = client.get("/api/strategy/playbooks", headers=viewer_headers)
    assert playbooks.status_code == 200
    catalog = playbooks.json()
    assert len(catalog) >= 3
    assert all(item["levers"] for item in catalog)

    cards = client.get("/api/relationships/health?limit=200&order=asc", headers=viewer_headers).json()
    target = cards[0]
    baseline = client.post(
        f"/api/strategy/companies/{target['company_id']}/simulate",
        headers=viewer_headers,
        json={},
    )
    assert baseline.status_code == 200
    body = baseline.json()
    assert body["delta"] == 0
    assert body["baseline"]["score"] == body["projected"]["score"] == target["score"]
    assert body["steps"] == []
    assert body["assumptions"]

    scenario = client.post(
        f"/api/strategy/companies/{target['company_id']}/simulate",
        headers=viewer_headers,
        json={
            "add_mou": True,
            "add_engagements": 2,
            "host_event": True,
            "reconnect": True,
            "resolve_enquiries": True,
        },
    )
    assert scenario.status_code == 200, scenario.text
    result = scenario.json()
    assert 0 <= result["projected"]["score"] <= 100
    assert result["delta"] >= 0
    assert len(result["steps"]) == 5
    assert all(step["points"] >= 0 for step in result["steps"])
    assert result["projected"]["score"] >= result["baseline"]["score"]
    assert result["recommended_plan"] == sorted(
        [step for step in result["steps"] if step["points"] > 0],
        key=lambda step: (-step["points"], {"low": 0, "medium": 1, "high": 2}[step["effort"]]),
    )

    repeat = client.post(
        f"/api/strategy/companies/{target['company_id']}/simulate",
        headers=viewer_headers,
        json={"reconnect": True, "resolve_enquiries": True},
    )
    assert repeat.status_code == 200
    assert repeat.json()["delta"] == repeat.json()["projected"]["score"] - target["score"]

    missing = client.post("/api/strategy/companies/999999/simulate", headers=viewer_headers, json={})
    assert missing.status_code == 404


def test_renewal_brief_and_markdown(client, viewer_headers):
    mous = client.get("/api/mous?status=ACTIVE&page_size=1", headers=viewer_headers).json()["items"]
    assert mous
    mou_id = mous[0]["id"]
    response = client.get(f"/api/strategy/mous/{mou_id}/renewal-brief", headers=viewer_headers)
    assert response.status_code == 200, response.text
    brief = response.json()
    assert brief["summary"]
    assert brief["highlights"]
    assert brief["talking_points"]
    assert brief["recommended_scope"]
    assert len(brief["next_steps"]) >= 3
    assert brief["risk_level"] in {"low", "medium", "high"}
    assert brief["momentum"] in {"rising", "steady", "cooling"}
    assert brief["mou"]["id"] == mou_id

    markdown = client.get(f"/api/strategy/mous/{mou_id}/renewal-brief.md", headers=viewer_headers)
    assert markdown.status_code == 200
    assert markdown.headers["content-type"].startswith("text/markdown")
    assert "MoU Renewal Brief" in markdown.text
    assert "Recommended scope" in markdown.text
    assert "attachment" in markdown.headers["content-disposition"]

    assert client.get("/api/strategy/mous/999999/renewal-brief", headers=viewer_headers).status_code == 404
    assert client.get(f"/api/strategy/mous/{mou_id}/renewal-brief").status_code == 401


def test_analytics_overview_shape(client, viewer_headers):
    response = client.get("/api/analytics/overview?months=6", headers=viewer_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["months"] == 6
    assert len(body["series"]) == 6
    assert body["previous_end"] < body["start"]
    assert body["previous_start"] <= body["previous_end"]
    assert set(body["totals"]) == {
        "companies", "colleges", "mous", "events", "engagements",
        "enquiries", "followups", "students",
    }
    for metric in body["totals"]:
        assert body["totals"][metric] == sum(point[metric] for point in body["series"])
        assert body["growth"][metric]["current"] == body["totals"][metric]
    assert len(body["forecast"]) == 3
    assert all(point["projected"] for point in body["forecast"])
    assert len(body["renewal_runway"]) == 6
    assert body["funnel_conversion"] >= 0
    assert sum(stage["count"] for stage in body["funnel"]) >= body["funnel"][2]["count"]
    assert body["coverage"]["companies"]
    assert body["coverage"]["colleges"]
    for company in body["coverage"]["companies"]:
        assert company["id"] and company["name"] and company["tier"]
    company_ids = {company["id"] for company in body["coverage"]["companies"]}
    college_ids = {college["id"] for college in body["coverage"]["colleges"]}
    for cell in body["coverage"]["cells"]:
        assert cell["company_id"] in company_ids
        assert cell["college_id"] in college_ids
        assert cell["students"] >= 0 and cell["engagements"] >= 0 and cell["events"] >= 0
    top_values = [item["value"] for item in body["top_companies"]]
    assert top_values == sorted(top_values, reverse=True)


def test_analytics_period_bounds(client, viewer_headers):
    assert client.get("/api/analytics/overview?months=2", headers=viewer_headers).status_code == 422
    assert client.get("/api/analytics/overview?months=37", headers=viewer_headers).status_code == 422
    assert client.get("/api/analytics/overview").status_code == 401
    long = client.get("/api/analytics/overview?months=24", headers=viewer_headers)
    assert long.status_code == 200
    assert len(long.json()["series"]) == 24

