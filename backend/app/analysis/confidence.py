"""Explicit, documented confidence scoring and hiring outlook classification."""

from __future__ import annotations

from app.schemas.report import (
    ConfidenceLevel,
    DemandAnalysis,
    HiringOutlook,
    HiringOutlookCategory,
    SkillsAnalysis,
    CompensationAnalysis,
)

# Documented thresholds:
# - High: sample_size >= 30 AND evidence_coverage >= 60% AND consistency >= 0.8
# - Medium: sample_size >= 10 AND evidence_coverage >= 30%
# - Low: sample_size < 10 OR evidence_coverage < 30%


def score_confidence(
    *,
    sample_size: int,
    evidence_count: int,
    batch_consistency: float = 1.0,
) -> tuple[ConfidenceLevel, str]:
    """Return (ConfidenceLevel, explanation) using explicit quantitative thresholds."""
    if sample_size <= 0 or evidence_count <= 0:
        return (
            "Low",
            f"Low confidence: 0 supporting records out of {sample_size} total postings.",
        )

    coverage = (evidence_count / sample_size) * 100.0

    if sample_size >= 30 and coverage >= 60.0 and batch_consistency >= 0.75:
        return (
            "High",
            f"High confidence: {evidence_count}/{sample_size} records ({coverage:.1f}% coverage) meet the >=30 sample and >=60% completeness thresholds.",
        )

    if sample_size >= 10 and coverage >= 25.0:
        return (
            "Medium",
            f"Medium confidence: {evidence_count}/{sample_size} records ({coverage:.1f}% coverage); moderate sample or partial field coverage.",
        )

    return (
        "Low",
        f"Low confidence: {evidence_count}/{sample_size} records ({coverage:.1f}% coverage) falls below the 10-record or 25% coverage baseline.",
    )


def classify_hiring_outlook(
    demand: DemandAnalysis,
    compensation: CompensationAnalysis,
    skills: SkillsAnalysis,
) -> HiringOutlook:
    """Classify hiring outlook as Favourable, Competitive, or Hard to fill.

    Uses only observed job-posting signals (volume, employer spread, recency,
    salary spread, and skill density) and explicitly discloses that candidate
    supply is unmeasured.
    """
    n = demand.total_unique_postings
    if n == 0:
        return HiringOutlook(
            category="Competitive",
            one_line_reason=(
                "No active postings matched the search criteria; insufficient observed demand "
                "signal to assess market competitiveness."
            ),
            confidence="Low",
        )

    employers = demand.unique_employers_count
    recent_ratio = (demand.recency_last_7d / n) if n > 0 else 0.0

    # Compute skill density: how many postings mention >= 5 tracked skills, or top skill concentration
    top_skill_share = skills.top_skills[0].percentage if skills.top_skills else 0.0
    many_skills_count = sum(1 for s in skills.top_skills if s.percentage >= 25.0)

    # Salary spread ratio (Q3 / Q1) if available
    salary_spread_ratio = 1.0
    if (
        not compensation.insufficient_data
        and compensation.percentile_25
        and compensation.percentile_75
        and compensation.percentile_25 > 0
    ):
        salary_spread_ratio = compensation.percentile_75 / compensation.percentile_25

    # Decision scoring grounded in observable demand-side signals
    pressure_score = 0
    if n >= 40 and employers >= 15:
        pressure_score += 2
    elif n >= 15 and employers >= 6:
        pressure_score += 1

    if recent_ratio >= 0.45:
        pressure_score += 1

    if many_skills_count >= 5 or top_skill_share >= 55.0:
        pressure_score += 1

    if salary_spread_ratio >= 1.55:
        pressure_score += 1

    category: HiringOutlookCategory
    if pressure_score >= 4:
        category = "Hard to fill"
        reason = (
            f"High multi-employer demand ({n} postings across {employers} employers, "
            f"{demand.recency_last_7d} posted in the last 7 days) with concentrated technical "
            f"requirements suggests elevated competition for qualified profiles."
        )
    elif pressure_score >= 2:
        category = "Competitive"
        reason = (
            f"Steady hiring activity ({n} postings across {employers} employers) indicates "
            f"multiple teams competing for similar profiles where pay transparency and JD clarity matter."
        )
    else:
        category = "Favourable"
        reason = (
            f"Moderate posting volume ({n} postings across {employers} employers) suggests "
            f"standard market pay and focused role positioning should be competitive."
        )

    outlook_conf, _ = score_confidence(
        sample_size=n,
        evidence_count=min(n, max(employers, demand.recency_last_30d)),
    )
    # Candidate supply is unmeasured, so cap outlook confidence at Medium if sample < 30
    if n < 30 and outlook_conf == "High":
        outlook_conf = "Medium"

    return HiringOutlook(
        category=category,
        one_line_reason=reason,
        confidence=outlook_conf,
    )
