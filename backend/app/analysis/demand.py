"""Demand, employer volume, and posting recency analysis."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from app.analysis.confidence import score_confidence
from app.schemas.jobs import JobPosting
from app.schemas.report import DateBucketCount, DemandAnalysis, EmployerCount


def _parse_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if not text:
        return None
    # Handle epoch seconds if an integer string was provided
    if text.isdigit():
        try:
            return datetime.fromtimestamp(int(text), tz=timezone.utc)
        except (ValueError, OSError):
            return None
    normalized = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def analyze_demand(
    postings: list[JobPosting],
    *,
    total_raw_postings: int,
    duplicates_removed: int,
    now: datetime | None = None,
) -> DemandAnalysis:
    """Compute employer volume, recency buckets, and chronological posting distribution."""
    reference_now = now or datetime.now(timezone.utc)
    total = len(postings)

    employer_counter: Counter[str] = Counter()
    undisclosed_employers = 0
    date_counter: Counter[str] = Counter()

    last_24h = 0
    last_7d = 0
    last_14d = 0
    last_30d = 0
    older_or_unknown = 0

    for posting in postings:
        if posting.company and posting.company.strip():
            employer_counter[posting.company.strip()] += 1
        else:
            undisclosed_employers += 1

        dt = _parse_datetime(posting.posted_at)
        if dt is None:
            older_or_unknown += 1
            continue

        date_counter[dt.date().isoformat()] += 1
        age_days = max(0.0, (reference_now - dt).total_seconds() / 86400.0)
        if age_days <= 1.0:
            last_24h += 1
        if age_days <= 7.0:
            last_7d += 1
        if age_days <= 14.0:
            last_14d += 1
        if age_days <= 30.0:
            last_30d += 1
        else:
            older_or_unknown += 1

    top_employers = [
        EmployerCount(
            employer=name,
            count=count,
            share_pct=round((count / total) * 100.0, 1) if total > 0 else 0.0,
        )
        for name, count in employer_counter.most_common(12)
    ]

    posting_trend = [
        DateBucketCount(date=day, count=count)
        for day, count in sorted(date_counter.items(), key=lambda item: item[0])
    ]

    named_postings = total - undisclosed_employers
    confidence, reason = score_confidence(
        sample_size=total,
        evidence_count=named_postings,
    )

    return DemandAnalysis(
        total_unique_postings=total,
        total_raw_postings=total_raw_postings,
        duplicates_removed=duplicates_removed,
        unique_employers_count=len(employer_counter),
        undisclosed_employer_count=undisclosed_employers,
        top_employers=top_employers,
        recency_last_24h=last_24h,
        recency_last_7d=last_7d,
        recency_last_14d=last_14d,
        recency_last_30d=last_30d,
        recency_older_or_unknown=older_or_unknown,
        posting_trend=posting_trend,
        confidence=confidence,
        confidence_reason=reason,
    )
