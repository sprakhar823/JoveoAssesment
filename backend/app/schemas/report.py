"""Pydantic schemas for market analysis, confidence scoring, and final reports."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ConfidenceLevel = Literal["High", "Medium", "Low"]
HiringOutlookCategory = Literal["Favourable", "Competitive", "Hard to fill"]


class InsightItem(BaseModel):
    """Single evidence-backed market insight with explicit confidence."""

    category: Literal["demand", "compensation", "skills", "outlook", "general"]
    title: str
    finding: str
    confidence: ConfidenceLevel
    evidence_count: int = Field(ge=0)
    sample_size: int = Field(ge=0)
    explanation: str


class EmployerCount(BaseModel):
    """Employer posting count."""

    employer: str
    count: int = Field(ge=1)
    share_pct: float = Field(ge=0.0, le=100.0)


class DateBucketCount(BaseModel):
    """Posting volume grouped by date."""

    date: str
    count: int = Field(ge=0)


class DemandAnalysis(BaseModel):
    """Observed job posting volume, recency, and employer demand metrics."""

    total_unique_postings: int = Field(ge=0)
    total_raw_postings: int = Field(ge=0)
    duplicates_removed: int = Field(ge=0)
    unique_employers_count: int = Field(ge=0)
    undisclosed_employer_count: int = Field(ge=0)
    top_employers: list[EmployerCount] = Field(default_factory=list)
    recency_last_24h: int = Field(ge=0)
    recency_last_7d: int = Field(ge=0)
    recency_last_14d: int = Field(ge=0)
    recency_last_30d: int = Field(ge=0)
    recency_older_or_unknown: int = Field(ge=0)
    posting_trend: list[DateBucketCount] = Field(default_factory=list)
    confidence: ConfidenceLevel
    confidence_reason: str


class SalaryBucket(BaseModel):
    """Histogram bucket for salary distribution visualization."""

    range_label: str
    min_value: float
    max_value: float
    count: int = Field(ge=0)


class CompensationAnalysis(BaseModel):
    """Normalized compensation statistics from disclosed salary records only."""

    currency: str
    period: Literal["annual"] = "annual"
    salary_records_used: int = Field(ge=0)
    predicted_salaries_excluded: int = Field(ge=0)
    unusable_salaries_excluded: int = Field(ge=0)
    total_postings: int = Field(ge=0)
    disclosure_rate_pct: float = Field(ge=0.0, le=100.0)
    min_salary: float | None = None
    max_salary: float | None = None
    percentile_25: float | None = None
    median_salary: float | None = None
    percentile_75: float | None = None
    middle_50_range: tuple[float, float] | None = None
    salary_buckets: list[SalaryBucket] = Field(default_factory=list)
    conversion_notes: list[str] = Field(default_factory=list)
    insufficient_data: bool = True
    confidence: ConfidenceLevel
    confidence_reason: str


class SkillFrequency(BaseModel):
    """Frequency of a canonical skill across unique postings."""

    skill: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)
    sample_posting_ids: list[str] = Field(default_factory=list)


class SkillsAnalysis(BaseModel):
    """Ranked skills extracted from posting titles and descriptions."""

    postings_with_descriptions: int = Field(ge=0)
    total_postings: int = Field(ge=0)
    top_skills: list[SkillFrequency] = Field(default_factory=list)
    confidence: ConfidenceLevel
    confidence_reason: str


class HiringOutlook(BaseModel):
    """Market competitiveness classification with explicit supply caveat."""

    category: HiringOutlookCategory
    one_line_reason: str
    confidence: ConfidenceLevel
    supply_data_caveat: str = (
        "Candidate supply data (active applicant pool size and response rates) is not "
        "available from job-posting feeds alone; this outlook reflects observed demand, "
        "employer competition, skill density, and compensation signals."
    )


class Recommendations(BaseModel):
    """Actionable recruiting recommendations grounded in observed postings."""

    suggested_job_title: str
    alternative_titles: list[str] = Field(default_factory=list)
    suggested_salary_band: str
    top_skills_to_emphasize: list[str] = Field(default_factory=list)
    sourcing_notes: list[str] = Field(default_factory=list)


class RunNotes(BaseModel):
    """Audit trail of the request, graph execution, retries, and limitations."""

    request_id: str
    thread_id: str
    original_request: dict[str, Any]
    clarification_questions: list[dict[str, Any]] = Field(default_factory=list)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    search_plan: dict[str, Any] = Field(default_factory=dict)
    search_queries_executed: list[str] = Field(default_factory=list)
    raw_postings_fetched: int = 0
    unique_postings_analyzed: int = 0
    fetch_attempts: int = 0
    broadening_retries_used: int = 0
    batches_processed: int = 1
    llm_provider_used: str | None = None
    jobs_source_used: str = "adzuna"
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class MarketReport(BaseModel):
    """Validated final Talent Market Scout brief."""

    report_id: str
    thread_id: str
    generated_at: str
    role: str
    location: str
    currency: str
    executive_summary: str
    hiring_outlook: HiringOutlook
    demand_analysis: DemandAnalysis
    compensation_analysis: CompensationAnalysis
    skills_analysis: SkillsAnalysis
    insights: list[InsightItem] = Field(default_factory=list)
    recommendations: Recommendations
    run_notes: RunNotes


class StartAnalysisResponse(BaseModel):
    """API response after starting an analysis run."""

    analysis_id: str
    thread_id: str
    status: str
    current_step: str
    interrupt_payload: dict[str, Any] | None = None
    report_ready: bool = False
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class AnalysisStatusResponse(BaseModel):
    """API response for polling live execution status."""

    analysis_id: str
    thread_id: str
    status: str
    current_step: str
    completed_steps: list[str] = Field(default_factory=list)
    fetch_attempts: int = 0
    broadening_retries: int = 0
    total_postings: int = 0
    interrupt_payload: dict[str, Any] | None = None
    report_ready: bool = False
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class AnalysisHistoryItem(BaseModel):
    """Summary entry for dashboard recent analyses list."""

    analysis_id: str
    thread_id: str
    role: str
    location: str
    status: str
    total_postings: int = 0
    hiring_outlook: str | None = None
    created_at: str
    updated_at: str
