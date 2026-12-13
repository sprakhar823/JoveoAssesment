"""Compensation normalization, currency conversion, and quartile analysis."""

from __future__ import annotations

import math
from typing import Iterable

from app.analysis.confidence import score_confidence
from app.schemas.jobs import JobPosting
from app.schemas.report import CompensationAnalysis, SalaryBucket

# Reference FX rates relative to USD (documented assumption when cross-currency conversion is requested)
FX_RATES_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "INR": 0.0119,  # ~84.0 INR = 1 USD
    "GBP": 1.27,
    "EUR": 1.08,
    "CAD": 0.72,
    "AUD": 0.65,
    "SGD": 0.75,
    "AED": 0.272,
    "NZD": 0.60,
    "ZAR": 0.055,
    "BRL": 0.175,
}
FX_ASSUMPTION_DATE = "2026-reference"

PERIOD_TO_ANNUAL_MULTIPLIER: dict[str, float] = {
    "annual": 1.0,
    "monthly": 12.0,
    "weekly": 52.0,
    "daily": 260.0,
    "hourly": 2080.0,
}


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile on an already sorted non-empty list."""
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (len(sorted_values) - 1) * (pct / 100.0)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return sorted_values[low]
    weight = rank - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def convert_currency(amount: float, from_currency: str, to_currency: str) -> float | None:
    """Convert amount between currencies using documented reference FX rates."""
    src = from_currency.upper()
    dst = to_currency.upper()
    if src == dst:
        return amount
    if src not in FX_RATES_TO_USD or dst not in FX_RATES_TO_USD:
        return None
    usd_amount = amount * FX_RATES_TO_USD[src]
    return usd_amount / FX_RATES_TO_USD[dst]


def normalize_to_annual_amount(
    amount: float,
    period: str,
) -> float | None:
    """Normalize a salary figure from its declared period to annualized compensation."""
    mult = PERIOD_TO_ANNUAL_MULTIPLIER.get(period.lower())
    if mult is None:
        return None
    return amount * mult


def _build_salary_buckets(values: list[float], currency: str, num_buckets: int = 5) -> list[SalaryBucket]:
    if not values:
        return []
    min_v = min(values)
    max_v = max(values)
    if math.isclose(min_v, max_v):
        label = f"{currency} {min_v:,.0f}"
        return [
            SalaryBucket(
                range_label=label,
                min_value=round(min_v, 2),
                max_value=round(max_v, 2),
                count=len(values),
            )
        ]

    step = (max_v - min_v) / num_buckets
    buckets: list[SalaryBucket] = []
    for i in range(num_buckets):
        lo = min_v + i * step
        hi = min_v + (i + 1) * step if i < num_buckets - 1 else max_v
        if i < num_buckets - 1:
            cnt = sum(1 for v in values if lo <= v < hi)
        else:
            cnt = sum(1 for v in values if lo <= v <= hi)
        buckets.append(
            SalaryBucket(
                range_label=f"{lo:,.0f} - {hi:,.0f}",
                min_value=round(lo, 2),
                max_value=round(hi, 2),
                count=cnt,
            )
        )
    return buckets


def analyze_compensation(
    postings: Iterable[JobPosting],
    *,
    target_currency: str = "INR",
) -> CompensationAnalysis:
    """Analyze disclosed salary data after period and currency normalization.

    Never fabricates or infers undisclosed salaries. Excludes Adzuna predicted
    salaries (`salary_is_predicted=True`) and unusable values (<=0 or min > max).
    """
    posting_list = list(postings)
    total_postings = len(posting_list)
    dst_currency = target_currency.upper()

    normalized_midpoints: list[float] = []
    normalized_mins: list[float] = []
    normalized_maxs: list[float] = []
    predicted_excluded = 0
    unusable_excluded = 0
    conversion_notes: list[str] = []
    conversions_applied: set[tuple[str, str]] = set()
    periods_converted: set[str] = set()

    for p in posting_list:
        has_any_salary = p.salary_min is not None or p.salary_max is not None
        if not has_any_salary:
            continue

        if p.salary_is_predicted:
            predicted_excluded += 1
            continue

        s_min = p.salary_min if p.salary_min is not None else p.salary_max
        s_max = p.salary_max if p.salary_max is not None else p.salary_min
        assert s_min is not None and s_max is not None

        if s_min <= 0 or s_max <= 0 or s_min > s_max:
            unusable_excluded += 1
            continue

        if p.salary_period == "unknown":
            unusable_excluded += 1
            continue

        ann_min = normalize_to_annual_amount(s_min, p.salary_period)
        ann_max = normalize_to_annual_amount(s_max, p.salary_period)
        if ann_min is None or ann_max is None:
            unusable_excluded += 1
            continue

        if p.salary_period != "annual":
            periods_converted.add(p.salary_period)

        src_currency = (p.salary_currency or dst_currency).upper()
        conv_min = convert_currency(ann_min, src_currency, dst_currency)
        conv_max = convert_currency(ann_max, src_currency, dst_currency)
        if conv_min is None or conv_max is None:
            unusable_excluded += 1
            continue

        if src_currency != dst_currency:
            conversions_applied.add((src_currency, dst_currency))

        midpoint = (conv_min + conv_max) / 2.0
        normalized_mins.append(conv_min)
        normalized_maxs.append(conv_max)
        normalized_midpoints.append(midpoint)

    if periods_converted:
        conversion_notes.append(
            f"Normalized {', '.join(sorted(periods_converted))} salary values to annual equivalents "
            "(monthly x12, weekly x52, daily x260, hourly x2080)."
        )
    if conversions_applied:
        pairs = ", ".join(f"{s}->{d}" for s, d in sorted(conversions_applied))
        conversion_notes.append(
            f"Converted foreign currencies ({pairs}) using static reference FX rates ({FX_ASSUMPTION_DATE})."
        )
    if predicted_excluded > 0:
        conversion_notes.append(
            f"Excluded {predicted_excluded} API-predicted salary records so statistics reflect employer-disclosed pay only."
        )

    records_used = len(normalized_midpoints)
    disclosure_pct = (
        round((records_used / total_postings) * 100.0, 1) if total_postings > 0 else 0.0
    )

    confidence, conf_reason = score_confidence(
        sample_size=total_postings,
        evidence_count=records_used,
    )

    if records_used == 0:
        return CompensationAnalysis(
            currency=dst_currency,
            salary_records_used=0,
            predicted_salaries_excluded=predicted_excluded,
            unusable_salaries_excluded=unusable_excluded,
            total_postings=total_postings,
            disclosure_rate_pct=0.0,
            conversion_notes=conversion_notes,
            insufficient_data=True,
            confidence="Low",
            confidence_reason=(
                "Low confidence: 0 employer-disclosed salary records available after "
                f"excluding {predicted_excluded} predicted and {unusable_excluded} unusable records."
            ),
        )

    sorted_midpoints = sorted(normalized_midpoints)
    q25 = round(_percentile(sorted_midpoints, 25.0), 2)
    median = round(_percentile(sorted_midpoints, 50.0), 2)
    q75 = round(_percentile(sorted_midpoints, 75.0), 2)
    min_sal = round(min(normalized_mins), 2)
    max_sal = round(max(normalized_maxs), 2)

    insufficient = records_used < 3
    if insufficient and confidence != "Low":
        confidence = "Low"
        conf_reason = (
            f"Low confidence: only {records_used} disclosed salary records (<3 minimum for reliable percentiles)."
        )

    return CompensationAnalysis(
        currency=dst_currency,
        salary_records_used=records_used,
        predicted_salaries_excluded=predicted_excluded,
        unusable_salaries_excluded=unusable_excluded,
        total_postings=total_postings,
        disclosure_rate_pct=disclosure_pct,
        min_salary=min_sal,
        max_salary=max_sal,
        percentile_25=q25,
        median_salary=median,
        percentile_75=q75,
        middle_50_range=(q25, q75),
        salary_buckets=_build_salary_buckets(sorted_midpoints, dst_currency),
        conversion_notes=conversion_notes,
        insufficient_data=insufficient,
        confidence=confidence,
        confidence_reason=conf_reason,
    )
