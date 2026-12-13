"""Official Adzuna Jobs API client, normalizer, and LangChain @tool wrapper."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from langchain_core.tools import tool

from app.config import Settings, get_settings
from app.schemas.jobs import JobPosting, JobsFetchResult

logger = logging.getLogger(__name__)

ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api/jobs"

COUNTRY_CURRENCY_MAP: dict[str, str] = {
    "in": "INR",
    "us": "USD",
    "gb": "GBP",
    "uk": "GBP",
    "ca": "CAD",
    "au": "AUD",
    "de": "EUR",
    "fr": "EUR",
    "nl": "EUR",
    "sg": "SGD",
    "nz": "NZD",
    "za": "ZAR",
    "br": "BRL",
    "ae": "AED",
}

LOCATION_TO_COUNTRY_HINTS: dict[str, str] = {
    "india": "in",
    "bangalore": "in",
    "bengaluru": "in",
    "mumbai": "in",
    "delhi": "in",
    "ncr": "in",
    "gurgaon": "in",
    "gurugram": "in",
    "noida": "in",
    "hyderabad": "in",
    "pune": "in",
    "chennai": "in",
    "kolkata": "in",
    "ahmedabad": "in",
    "usa": "us",
    "united states": "us",
    "texas": "us",
    "austin": "us",
    "dallas": "us",
    "houston": "us",
    "san francisco": "us",
    "new york": "us",
    "nyc": "us",
    "seattle": "us",
    "boston": "us",
    "chicago": "us",
    "california": "us",
    "uk": "gb",
    "united kingdom": "gb",
    "london": "gb",
    "manchester": "gb",
    "edinburgh": "gb",
    "canada": "ca",
    "toronto": "ca",
    "vancouver": "ca",
    "montreal": "ca",
    "australia": "au",
    "sydney": "au",
    "melbourne": "au",
    "germany": "de",
    "berlin": "de",
    "munich": "de",
    "singapore": "sg",
    "netherlands": "nl",
    "amsterdam": "nl",
    "france": "fr",
    "paris": "fr",
    "dubai": "ae",
    "uae": "ae",
}


class AdzunaServiceError(Exception):
    """Base error for Adzuna API failures."""


class AdzunaAuthError(AdzunaServiceError):
    """Raised when Adzuna credentials are missing or rejected (401/403)."""


class AdzunaRateLimitError(AdzunaServiceError):
    """Raised when Adzuna rate limit persists after bounded retries (429)."""


def infer_country_code(location: str | None, default: str = "in") -> str:
    """Infer Adzuna two-letter country code from a location string."""
    if not location:
        return default.lower()
    lowered = location.lower()
    for hint, code in LOCATION_TO_COUNTRY_HINTS.items():
        if hint in lowered:
            return code
    return default.lower()


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
        return parsed if parsed > 0 else None
    except (TypeError, ValueError):
        return None


def normalize_adzuna_item(
    raw: dict[str, Any],
    *,
    country: str,
    query_used: str | None = None,
) -> JobPosting | None:
    """Normalize a single Adzuna API result object without inventing missing data."""
    job_id = _clean_str(raw.get("id"))
    title = _clean_str(raw.get("title"))
    if not job_id or not title:
        return None

    company_obj = raw.get("company")
    company_name: str | None = None
    if isinstance(company_obj, dict):
        company_name = _clean_str(company_obj.get("display_name"))
    elif isinstance(company_obj, str):
        company_name = _clean_str(company_obj)

    location_obj = raw.get("location")
    location_name: str | None = None
    if isinstance(location_obj, dict):
        location_name = _clean_str(location_obj.get("display_name"))
    elif isinstance(location_obj, str):
        location_name = _clean_str(location_obj)

    category_obj = raw.get("category")
    category_label: str | None = None
    if isinstance(category_obj, dict):
        category_label = _clean_str(category_obj.get("label"))
    elif isinstance(category_obj, str):
        category_label = _clean_str(category_obj)

    salary_min = _to_float(raw.get("salary_min"))
    salary_max = _to_float(raw.get("salary_max"))
    raw_predicted = raw.get("salary_is_predicted")
    is_predicted = str(raw_predicted).strip().lower() in {"1", "true", "yes"}

    currency = _clean_str(raw.get("salary_currency"))
    if not currency and (salary_min is not None or salary_max is not None):
        currency = COUNTRY_CURRENCY_MAP.get(country.lower())

    return JobPosting(
        job_id=job_id,
        source="adzuna",
        title=title,
        company=company_name,
        location=location_name,
        country=country.lower(),
        description=_clean_str(raw.get("description")),
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=currency,
        salary_period="annual",
        salary_is_predicted=is_predicted,
        posted_at=_clean_str(raw.get("created")),
        url=_clean_str(raw.get("redirect_url")),
        contract_type=_clean_str(raw.get("contract_type")),
        contract_time=_clean_str(raw.get("contract_time")),
        category=category_label,
        query_used=query_used,
    )


class AdzunaService:
    """Reusable HTTPX client for the official Adzuna Jobs API."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._external_client = client

    def _build_client(self) -> httpx.Client:
        if self._external_client is not None:
            return self._external_client
        return httpx.Client(timeout=self.settings.adzuna_timeout_seconds)

    def search_jobs(
        self,
        *,
        what: str,
        where: str | None = None,
        country: str | None = None,
        page: int = 1,
        results_per_page: int | None = None,
        max_days_old: int | None = 30,
        full_time: bool | None = None,
        permanent: bool | None = None,
        max_rate_limit_retries: int = 2,
    ) -> JobsFetchResult:
        """Query Adzuna search endpoint and return normalized JobPosting records."""
        if not self.settings.adzuna_configured:
            raise AdzunaAuthError(
                "Adzuna API credentials (ADZUNA_APP_ID and ADZUNA_APP_KEY) are not configured."
            )

        resolved_country = (
            country or infer_country_code(where, self.settings.adzuna_default_country)
        ).lower()
        if resolved_country == "uk":
            resolved_country = "gb"

        per_page = min(
            50, max(1, results_per_page or self.settings.adzuna_results_per_page)
        )
        page_num = max(1, page)
        url = f"{ADZUNA_BASE_URL}/{resolved_country}/search/{page_num}"

        params: dict[str, Any] = {
            "app_id": self.settings.adzuna_app_id,
            "app_key": self.settings.adzuna_app_key,
            "results_per_page": per_page,
            "what": what.strip(),
            "content-type": "application/json",
        }
        if where and where.strip():
            params["where"] = where.strip()
        if max_days_old is not None and max_days_old > 0:
            params["max_days_old"] = int(max_days_old)
        if full_time is True:
            params["full_time"] = 1
        if permanent is True:
            params["permanent"] = 1

        close_after = self._external_client is None
        client = self._build_client()
        try:
            for attempt in range(max_rate_limit_retries + 1):
                try:
                    response = client.get(url, params=params)
                except httpx.TimeoutException as exc:
                    raise AdzunaServiceError(
                        f"Adzuna API request timed out for query '{what}': {exc}"
                    ) from exc
                except httpx.HTTPError as exc:
                    raise AdzunaServiceError(
                        f"Adzuna API network error for query '{what}': {exc}"
                    ) from exc

                if response.status_code in {401, 403}:
                    raise AdzunaAuthError(
                        f"Adzuna authentication failed (HTTP {response.status_code}). Check ADZUNA_APP_ID/ADZUNA_APP_KEY."
                    )

                if response.status_code == 429:
                    if attempt < max_rate_limit_retries:
                        retry_after = response.headers.get("Retry-After")
                        wait_sec = (
                            min(float(retry_after), 5.0)
                            if retry_after and retry_after.isdigit()
                            else 1.0 * (attempt + 1)
                        )
                        logger.warning(
                            "Adzuna rate limited (429); retrying in %.1fs", wait_sec
                        )
                        time.sleep(wait_sec)
                        continue
                    raise AdzunaRateLimitError(
                        "Adzuna API rate limit exceeded (HTTP 429) after retries."
                    )

                if response.status_code >= 400:
                    raise AdzunaServiceError(
                        f"Adzuna API returned HTTP {response.status_code}: {response.text[:300]}"
                    )

                try:
                    payload = response.json()
                except ValueError as exc:
                    raise AdzunaServiceError(
                        f"Adzuna API returned invalid JSON for query '{what}'."
                    ) from exc

                if not isinstance(payload, dict) or not isinstance(
                    payload.get("results"), list
                ):
                    raise AdzunaServiceError(
                        "Adzuna API response missing expected 'results' list."
                    )

                postings: list[JobPosting] = []
                for item in payload["results"]:
                    if not isinstance(item, dict):
                        continue
                    normalized = normalize_adzuna_item(
                        item, country=resolved_country, query_used=what
                    )
                    if normalized is not None:
                        postings.append(normalized)

                total_available = int(payload.get("count") or len(postings))
                return JobsFetchResult(
                    query=what,
                    location=where,
                    country=resolved_country,
                    page=page_num,
                    total_available=total_available,
                    postings=postings,
                )

            raise AdzunaRateLimitError("Adzuna rate limit retries exhausted.")
        finally:
            if close_after:
                client.close()

    def search_paginated(
        self,
        *,
        what: str,
        where: str | None = None,
        country: str | None = None,
        max_pages: int | None = None,
        results_per_page: int | None = None,
        max_days_old: int | None = 30,
        full_time: bool | None = None,
        permanent: bool | None = None,
    ) -> JobsFetchResult:
        """Fetch multiple pages up to max_pages, stopping early when results end."""
        pages_limit = max(1, max_pages or self.settings.adzuna_max_pages_per_query)
        all_postings: list[JobPosting] = []
        total_available = 0
        resolved_country = (
            country or infer_country_code(where, self.settings.adzuna_default_country)
        ).lower()

        for page_num in range(1, pages_limit + 1):
            res = self.search_jobs(
                what=what,
                where=where,
                country=resolved_country,
                page=page_num,
                results_per_page=results_per_page,
                max_days_old=max_days_old,
                full_time=full_time,
                permanent=permanent,
            )
            total_available = max(total_available, res.total_available)
            all_postings.extend(res.postings)
            per_page = results_per_page or self.settings.adzuna_results_per_page
            if len(res.postings) < per_page or len(all_postings) >= total_available:
                break

        return JobsFetchResult(
            query=what,
            location=where,
            country=resolved_country,
            page=pages_limit,
            total_available=total_available,
            postings=all_postings,
        )


class ArbeitnowService:
    """Optional explicitly configured public jobs API alternative (no auth key)."""

    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

    def __init__(self, timeout_seconds: float = 20.0) -> None:
        self.timeout_seconds = timeout_seconds

    def search_jobs(
        self, *, what: str, where: str | None = None, page: int = 1
    ) -> JobsFetchResult:
        keywords = [k for k in what.lower().split() if len(k) > 2]
        loc_lower = (where or "").lower().strip()
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.get(self.BASE_URL, params={"page": page})
            resp.raise_for_status()
            data = resp.json()

        items = data.get("data") or []
        matched: list[JobPosting] = []
        for item in items:
            title = _clean_str(item.get("title"))
            slug = _clean_str(item.get("slug"))
            if not title or not slug:
                continue
            desc = _clean_str(item.get("description")) or ""
            loc = _clean_str(item.get("location")) or ""
            haystack = f"{title} {desc}".lower()
            if keywords and not all(k in haystack for k in keywords[:2]):
                continue
            if loc_lower and loc_lower not in loc.lower():
                continue
            matched.append(
                JobPosting(
                    job_id=slug,
                    source="arbeitnow",
                    title=title,
                    company=_clean_str(item.get("company_name")),
                    location=loc or None,
                    description=desc or None,
                    url=_clean_str(item.get("url")),
                    posted_at=str(item.get("created_at")) if item.get("created_at") else None,
                    query_used=what,
                )
            )
        return JobsFetchResult(
            query=what,
            location=where,
            country="eu",
            page=page,
            total_available=len(matched),
            postings=matched,
        )


# Active service hook used by the LangChain @tool wrapper (can be swapped in tests)
_TOOL_SERVICE_OVERRIDE: AdzunaService | None = None


def set_tool_adzuna_service(service: AdzunaService | None) -> None:
    """Override the AdzunaService instance used by the LangChain @tool (for testing)."""
    global _TOOL_SERVICE_OVERRIDE
    _TOOL_SERVICE_OVERRIDE = service


@tool
def search_adzuna_jobs(
    what: str,
    where: str = "",
    country: str = "",
    max_days_old: int = 30,
    page: int = 1,
    results_per_page: int = 50,
    full_time: bool = False,
    permanent: bool = False,
) -> dict[str, Any]:
    """Search live job postings from the official Adzuna Jobs API.

    Args:
        what: Job title or search keywords (e.g., "Data Analyst").
        where: City, state, or country location filter (e.g., "Bangalore").
        country: Two-letter Adzuna country code (e.g., "in", "us", "gb"). Optional.
        max_days_old: Maximum posting age in days (default 30).
        page: 1-based result page index.
        results_per_page: Number of postings per page (1-50).
        full_time: Filter to full-time roles only when True.
        permanent: Filter to permanent contracts only when True.
    """
    service = _TOOL_SERVICE_OVERRIDE or AdzunaService(get_settings())
    result = service.search_jobs(
        what=what,
        where=where or None,
        country=country or None,
        page=page,
        results_per_page=results_per_page,
        max_days_old=max_days_old,
        full_time=True if full_time else None,
        permanent=True if permanent else None,
    )
    return result.model_dump()


def get_jobs_tools() -> list[Any]:
    """Return the list of LangChain tools exposed to the model."""
    return [search_adzuna_jobs]
