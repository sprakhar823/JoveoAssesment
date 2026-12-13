"""Shared fixtures and mock services for Talent Market Scout tests."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

# Ensure backend/ is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.schemas.jobs import JobPosting, JobsFetchResult
from app.services.adzuna_service import AdzunaService
from app.services.llm_service import LLMService


def make_posting(
    idx: int,
    *,
    title: str = "Data Analyst",
    company: str | None = None,
    location: str = "Bangalore",
    description: str = "Requires SQL, Python, Tableau, Excel, and data analysis communication skills.",
    salary_min: float | None = 800000.0,
    salary_max: float | None = 1200000.0,
    salary_currency: str = "INR",
    salary_period: str = "annual",
    salary_is_predicted: bool = False,
    posted_at: str = "2026-12-10T10:00:00Z",
    url: str | None = None,
) -> JobPosting:
    return JobPosting(
        job_id=f"job_{idx}",
        source="adzuna",
        title=title,
        company=company if company is not None else f"Employer {(idx % 6) + 1}",
        location=location,
        country="in",
        description=description,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency,
        salary_period=salary_period,  # type: ignore[arg-type]
        salary_is_predicted=salary_is_predicted,
        posted_at=posted_at,
        url=url or f"https://www.adzuna.in/jobs/details/{idx}?utm_source=test",
        contract_type="permanent",
        contract_time="full_time",
        category="IT Jobs",
    )


class FakeAdzunaService(AdzunaService):
    """Deterministic mock AdzunaService returning scripted JobsFetchResult objects."""

    def __init__(self, settings: Settings, results_by_call: list[list[JobPosting]]) -> None:
        super().__init__(settings=settings)
        self.results_by_call = list(results_by_call)
        self.calls: list[dict[str, Any]] = []

    def search_jobs(self, **kwargs: Any) -> JobsFetchResult:
        self.calls.append(kwargs)
        idx = min(len(self.calls) - 1, len(self.results_by_call) - 1)
        postings = self.results_by_call[idx] if self.results_by_call else []
        return JobsFetchResult(
            query=str(kwargs.get("what", "")),
            location=kwargs.get("where"),
            country=str(kwargs.get("country") or "in"),
            page=int(kwargs.get("page", 1)),
            total_available=len(postings),
            postings=postings,
        )

    def search_paginated(self, **kwargs: Any) -> JobsFetchResult:
        return self.search_jobs(**kwargs)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        adzuna_app_id="test_app_id",
        adzuna_app_key="test_app_key",
        adzuna_default_country="in",
        min_sufficient_postings=5,
        max_broadening_retries=2,
        analysis_batch_size=200,
        database_path=str(tmp_path / "test_history.db"),
        checkpoint_db_path=":memory:",
    )


@pytest.fixture
def no_llm_service(test_settings: Settings) -> LLMService:
    return LLMService(settings=test_settings, chat_model=None, provider_label=None)
