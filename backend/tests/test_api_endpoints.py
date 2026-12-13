"""FastAPI integration tests covering start, pause/resume, status, report, jobs, and config."""

from __future__ import annotations

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from app.api.routes import ScoutRunner
from app.config import Settings
from app.database.db import AnalysisRepository
from app.main import create_app
from app.services.llm_service import LLMService
from tests.conftest import FakeAdzunaService, make_posting


def test_api_endpoints_and_same_thread_resume(test_settings: Settings) -> None:
    postings = [make_posting(i, title="Backend Engineer", location="Austin, TX") for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    no_llm = LLMService(settings=test_settings, chat_model=None, provider_label=None)
    runner = ScoutRunner(
        settings=test_settings,
        repo=AnalysisRepository(test_settings.database_path),
        checkpointer=MemorySaver(),
        llm_service=no_llm,
        adzuna_service=fake_adzuna,
    )
    app = create_app(settings=test_settings, runner=runner)
    client = TestClient(app)

    # Health & config never leak secrets
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert "adzuna_app_key" not in cfg
    assert "google_api_key" not in cfg

    # Start ambiguous request -> pauses
    start_resp = client.post(
        "/api/analysis/start",
        json={"role": "Engineer", "location": "Texas", "currency": "USD"},
    )
    assert start_resp.status_code == 200
    start_data = start_resp.json()
    assert start_data["status"] == "awaiting_clarification"
    thread_id = start_data["thread_id"]
    assert start_data["interrupt_payload"]["type"] == "clarification"

    # Status shows paused
    status_resp = client.get(f"/api/analysis/{thread_id}/status").json()
    assert status_resp["status"] == "awaiting_clarification"
    assert status_resp["report_ready"] is False

    # Resume same thread
    resume_resp = client.post(
        f"/api/analysis/{thread_id}/resume",
        json={
            "resume_type": "clarification",
            "answers": {
                "role_specialization": "Backend Engineer",
                "location_scope": "Austin, TX",
                "experience_level": "3-5 years",
            },
        },
    )
    assert resume_resp.status_code == 200
    assert resume_resp.json()["status"] == "completed"
    assert resume_resp.json()["report_ready"] is True

    # Report & jobs endpoints
    rep_resp = client.get(f"/api/analysis/{thread_id}/report")
    assert rep_resp.status_code == 200
    rep_json = rep_resp.json()
    assert rep_json["report"]["role"] == "Backend Engineer"
    assert "# Talent Market Brief:" in rep_json["markdown"]

    jobs_resp = client.get(f"/api/analysis/{thread_id}/jobs")
    assert jobs_resp.status_code == 200
    assert jobs_resp.json()["total"] == 6

    history_resp = client.get("/api/analyses")
    assert history_resp.status_code == 200
    assert len(history_resp.json()) == 1


def test_auth_signup_login_me_and_logout(test_settings: Settings) -> None:
    fake_adzuna = FakeAdzunaService(test_settings, [[]])
    no_llm = LLMService(settings=test_settings, chat_model=None, provider_label=None)
    runner = ScoutRunner(
        settings=test_settings,
        repo=AnalysisRepository(test_settings.database_path),
        checkpointer=MemorySaver(),
        llm_service=no_llm,
        adzuna_service=fake_adzuna,
    )
    app = create_app(settings=test_settings, runner=runner)
    client = TestClient(app)

    # Unauthenticated /me returns 401
    assert client.get("/api/auth/me").status_code == 401

    # Sign up
    signup_resp = client.post(
        "/api/auth/signup",
        json={
            "name": "Priya Nair",
            "email": "priya@joveo-demo.com",
            "password": "securepassword123",
            "role_title": "Principal Recruiter",
        },
    )
    assert signup_resp.status_code == 200
    signup_data = signup_resp.json()
    token = signup_data["access_token"]
    assert signup_data["user"]["email"] == "priya@joveo-demo.com"

    # Duplicate email fails with 409
    dup_resp = client.post(
        "/api/auth/signup",
        json={
            "name": "Priya Nair",
            "email": "priya@joveo-demo.com",
            "password": "securepassword123",
        },
    )
    assert dup_resp.status_code == 409

    # /me succeeds with Bearer token
    me_resp = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Priya Nair"

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "priya@joveo-demo.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login issues fresh token
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "priya@joveo-demo.com", "password": "securepassword123"},
    )
    assert login_resp.status_code == 200
    login_token = login_resp.json()["access_token"]

    # Logout invalidates session
    logout_resp = client.post(
        "/api/auth/logout", headers={"Authorization": f"Bearer {login_token}"}
    )
    assert logout_resp.status_code == 200
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {login_token}"}
        ).status_code
        == 401
    )

