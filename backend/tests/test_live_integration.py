"""Live Adzuna API integration test (skipped automatically unless credentials are configured)."""

from __future__ import annotations

import pytest

from app.config import get_settings
from app.services.adzuna_service import AdzunaService

_settings = get_settings()


@pytest.mark.skipif(
    not _settings.adzuna_configured,
    reason="Live Adzuna credentials (ADZUNA_APP_ID, ADZUNA_APP_KEY) are not configured.",
)
def test_live_adzuna_search() -> None:
    service = AdzunaService(_settings)
    result = service.search_jobs(
        what="Data Analyst",
        where="Bangalore",
        country="in",
        results_per_page=5,
    )
    assert result.country == "in"
    assert isinstance(result.postings, list)
