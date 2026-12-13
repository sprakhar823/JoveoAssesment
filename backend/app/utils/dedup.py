"""Job posting normalization and deduplication utilities."""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.schemas.jobs import JobPosting

_LEGAL_SUFFIX_RE = re.compile(
    r"\b(private|pvt|limited|ltd|incorporated|inc|llc|llp|corp|corporation|plc|gmbh|co)\b\.?",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_WHITESPACE_RE = re.compile(r"\s+")

_TRACKING_PARAM_PREFIXES = ("utm_", "fbclid", "gclid", "mc_", "ref", "source", "trk")


def normalize_text(value: str | None) -> str:
    """Lowercase, strip punctuation, and collapse whitespace."""
    if not value:
        return ""
    cleaned = _NON_ALNUM_RE.sub(" ", value.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def normalize_company(company: str | None) -> str:
    """Normalize practical company-name variants (e.g., 'Acme Pvt. Ltd.' -> 'acme')."""
    if not company:
        return ""
    lowered = company.lower().replace("&", " and ")
    without_suffix = _LEGAL_SUFFIX_RE.sub(" ", lowered)
    return normalize_text(without_suffix)


def normalize_url(url: str | None) -> str:
    """Normalize a job URL by stripping tracking params, fragment, and trailing slash."""
    if not url:
        return ""
    raw = url.strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
    except ValueError:
        return raw.lower()

    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = re.sub(r"/+$", "", parsed.path or "")

    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not any(k.lower().startswith(prefix) for prefix in _TRACKING_PARAM_PREFIXES)
    ]
    filtered_query.sort()
    query_str = urlencode(filtered_query)
    return urlunparse((scheme, netloc, path, "", query_str, ""))


def _completeness_score(posting: JobPosting) -> int:
    """Prefer keeping the richer record when duplicates exist."""
    score = 0
    if posting.company:
        score += 2
    if posting.description:
        score += min(len(posting.description) // 100, 5)
    if posting.salary_min is not None or posting.salary_max is not None:
        score += 3
    if not posting.salary_is_predicted:
        score += 1
    if posting.posted_at:
        score += 1
    if posting.url:
        score += 1
    return score


def deduplicate_job_postings(
    postings: list[JobPosting],
) -> tuple[list[JobPosting], int]:
    """Deduplicate postings using strict priority:
    1. Job ID (source + job_id)
    2. Normalized job URL
    3. Normalized company + normalized title + normalized location

    Returns (unique_postings, duplicates_removed_count).
    """
    seen_ids: dict[str, int] = {}
    seen_urls: dict[str, int] = {}
    seen_signatures: dict[str, int] = {}
    unique: list[JobPosting] = []
    duplicates_removed = 0

    for posting in postings:
        id_key = f"{posting.source.lower()}::{posting.job_id.strip()}" if posting.job_id else ""
        url_key = normalize_url(posting.url)
        norm_company = normalize_company(posting.company)
        norm_title = normalize_text(posting.title)
        norm_location = normalize_text(posting.location)

        sig_key = ""
        if norm_company and norm_title:
            sig_key = f"{norm_company}||{norm_title}||{norm_location}"

        existing_idx: int | None = None
        if id_key and id_key in seen_ids:
            existing_idx = seen_ids[id_key]
        elif url_key and url_key in seen_urls:
            existing_idx = seen_urls[url_key]
        elif sig_key and sig_key in seen_signatures:
            existing_idx = seen_signatures[sig_key]

        if existing_idx is not None:
            duplicates_removed += 1
            if _completeness_score(posting) > _completeness_score(unique[existing_idx]):
                unique[existing_idx] = posting
                if id_key:
                    seen_ids[id_key] = existing_idx
                if url_key:
                    seen_urls[url_key] = existing_idx
                if sig_key:
                    seen_signatures[sig_key] = existing_idx
            continue

        new_idx = len(unique)
        unique.append(posting)
        if id_key:
            seen_ids[id_key] = new_idx
        if url_key:
            seen_urls[url_key] = new_idx
        if sig_key:
            seen_signatures[sig_key] = new_idx

    return unique, duplicates_removed
