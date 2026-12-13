"""Tests for Adzuna Jobs API client, error handling, and deduplication."""

from __future__ import annotations

import httpx
import pytest

from app.config import Settings
from app.services.adzuna_service import (
    AdzunaAuthError,
    AdzunaRateLimitError,
    AdzunaService,
    AdzunaServiceError,
)
from app.utils.dedup import deduplicate_job_postings
from tests.conftest import make_posting


def test_adzuna_client_handles_successful_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "api.adzuna.com/v1/api/jobs/in/search/1" in str(request.url)
        return httpx.Response(
            200,
            json={
                "count": 2,
                "results": [
                    {
                        "id": "101",
                        "title": "Data Analyst",
                        "company": {"display_name": "Flipkart"},
                        "location": {"display_name": "Bangalore, India"},
                        "description": "SQL, Python, and Power BI required.",
                        "salary_min": 900000,
                        "salary_max": 1400000,
                        "salary_is_predicted": "0",
                        "created": "2026-12-11T08:30:00Z",
                        "redirect_url": "https://adzuna.in/land/ad/101",
                        "contract_type": "permanent",
                        "category": {"label": "IT Jobs"},
                    },
                    {
                        "id": "102",
                        "title": "Junior Data Analyst",
                        "company": {},  # Missing company
                        "location": {"display_name": "Bangalore"},
                        "description": None,
                        "created": "2026-12-10T08:30:00Z",
                    },
                ],
            },
        )

    cfg = Settings(adzuna_app_id="valid_id", adzuna_app_key="valid_key")
    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = AdzunaService(settings=cfg, client=client)

    res = service.search_jobs(what="Data Analyst", where="Bangalore")
    assert res.total_available == 2
    assert len(res.postings) == 2
    assert res.postings[0].company == "Flipkart"
    assert res.postings[0].salary_currency == "INR"
    assert res.postings[1].company is None
    assert res.postings[1].salary_min is None


def test_adzuna_client_handles_auth_rate_limit_and_invalid_json() -> None:
    cfg = Settings(adzuna_app_id="id", adzuna_app_key="key")

    # 401 Auth failure
    auth_client = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"error": "bad"}))
    )
    with pytest.raises(AdzunaAuthError):
        AdzunaService(settings=cfg, client=auth_client).search_jobs(what="Data Analyst")

    # 429 Rate limit
    rate_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(429, headers={"Retry-After": "0"})
        )
    )
    with pytest.raises(AdzunaRateLimitError):
        AdzunaService(settings=cfg, client=rate_client).search_jobs(
            what="Data Analyst", max_rate_limit_retries=1
        )

    # Invalid JSON
    bad_json_client = httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, text="not-json"))
    )
    with pytest.raises(AdzunaServiceError):
        AdzunaService(settings=cfg, client=bad_json_client).search_jobs(what="Data Analyst")

    # Timeout
    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    timeout_client = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    with pytest.raises(AdzunaServiceError):
        AdzunaService(settings=cfg, client=timeout_client).search_jobs(what="Data Analyst")


def test_deduplication_priority_id_url_and_signature() -> None:
    # 1. Same job_id
    p1 = make_posting(1, company="Acme Pvt. Ltd.", title="Data Analyst", url="https://jobs.example.com/1?utm_source=a")
    p1_dup_id = make_posting(1, company="Acme Pvt. Ltd.", title="Data Analyst", url="https://jobs.example.com/other")

    # 2. Different job_id, same normalized URL (tracking params differ)
    p2_dup_url = make_posting(2, company="Other", title="Different", url="https://jobs.example.com/1?utm_medium=email")

    # 3. Different job_id and URL, same normalized company + title + location
    p3_dup_sig = make_posting(
        3,
        company="Acme Private Limited",
        title="  Data Analyst!! ",
        location="Bangalore",
        url="https://other-board.example.com/999",
    )

    # 4. Distinct job
    p4_unique = make_posting(4, company="Beta Corp", title="Data Analyst", location="Bangalore", url="https://beta.example.com/4")

    unique, removed = deduplicate_job_postings([p1, p1_dup_id, p2_dup_url, p3_dup_sig, p4_unique])
    assert len(unique) == 2
    assert removed == 3
