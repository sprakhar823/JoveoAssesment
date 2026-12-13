"""Typed LangGraph state definitions for Talent Market Scout."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class ScoutGraphState(TypedDict, total=False):
    """Documented LangGraph StateGraph schema for Talent Market Scout.

    Fields:
        request_id: Unique identifier for this analysis request.
        thread_id: Stable LangGraph checkpointer thread ID used for pause/resume.
        original_request: Snapshot of the raw user request payload before clarification.
        role: Target job title or role (updated if clarified).
        location: Target city, region, or country (updated if clarified).
        seniority: Optional seniority label (e.g., Junior, Mid, Senior, Lead).
        experience: Optional experience band (e.g., "2-4 years").
        employment_type: Optional employment type (e.g., Full-time, Contract).
        work_mode: Preferred work arrangement ("any", "remote", "hybrid", "onsite").
        currency: Target 3-letter ISO currency code for compensation reporting.
        additional_requirements: Optional domain, skill, or hiring constraints.
        require_plan_approval: Whether to pause for human review of the SearchPlan.

        is_request_clear: Result of check_request_clarity; False triggers interrupt().
        clarity_reasons: Explanations for why the request was judged clear or ambiguous.
        clarification_questions: 1-3 targeted ClarificationQuestion dicts if ambiguous.
        clarification_answers: Mapping of question ID -> user-provided answer.

        search_plan: Structured SearchPlan serialized dict produced by plan_search.
        search_queries: Current batch of SearchQuerySpec dicts queued for fetching.
        executed_queries: Deduplication list of query signatures already sent to API.
        job_postings: Raw normalized JobPosting dicts accumulated across fetches.
        unique_postings: Deduplicated JobPosting dicts ready for analysis.
        duplicates_removed: Count of duplicate records removed across fetches.
        total_postings: Count of unique postings currently collected.
        fetch_attempts: Total fetch cycles executed (1 initial + up to 2 retries = max 3).
        max_retries: Maximum allowed broadening retries (capped at 2).
        search_status: "pending" | "insufficient" | "sufficient" | "exhausted".

        batch_analyses: Accumulated per-batch skill/summary dicts from parallel Send nodes.
        analysis_results: Combined intermediate analysis summary dict.
        demand_analysis: Serialized DemandAnalysis dict.
        compensation_analysis: Serialized CompensationAnalysis dict.
        skills_analysis: Serialized SkillsAnalysis dict.
        hiring_outlook: Serialized HiringOutlook dict.
        insights: List of serialized InsightItem dicts.
        recommendations: Serialized Recommendations dict.

        market_brief: Validated MarketReport serialized dict.
        report_markdown: Deterministic Markdown rendering of market_brief.

        llm_provider_used: Identifier of the LLM provider actually invoked, if any.
        jobs_source_used: Jobs API source used ("adzuna" or "arbeitnow").
        errors: List of non-fatal error messages observed during execution.
        warnings: List of data quality or small-sample warnings.
        run_notes: Audit metadata collected throughout the graph run.
        current_status: Live execution status ("running", "awaiting_clarification",
            "awaiting_plan_approval", "completed", "failed").
        current_step: Most recently entered/active graph node name.
        completed_steps: Ordered list of completed high-level workflow phases.
    """

    request_id: str
    thread_id: str
    original_request: dict[str, Any]
    role: str
    location: str
    seniority: str | None
    experience: str | None
    employment_type: str | None
    work_mode: str
    currency: str
    additional_requirements: str | None
    require_plan_approval: bool

    is_request_clear: bool
    clarity_reasons: list[str]
    clarification_questions: list[dict[str, Any]]
    clarification_answers: dict[str, str]

    search_plan: dict[str, Any]
    search_queries: list[dict[str, Any]]
    executed_queries: list[str]
    job_postings: list[dict[str, Any]]
    unique_postings: list[dict[str, Any]]
    duplicates_removed: int
    total_postings: int
    fetch_attempts: int
    max_retries: int
    search_status: str

    batch_analyses: Annotated[list[dict[str, Any]], operator.add]
    analysis_results: dict[str, Any]
    demand_analysis: dict[str, Any]
    compensation_analysis: dict[str, Any]
    skills_analysis: dict[str, Any]
    hiring_outlook: dict[str, Any]
    insights: list[dict[str, Any]]
    recommendations: dict[str, Any]

    market_brief: dict[str, Any]
    report_markdown: str

    llm_provider_used: str | None
    jobs_source_used: str
    errors: list[str]
    warnings: list[str]
    run_notes: dict[str, Any]
    current_status: str
    current_step: str
    completed_steps: list[str]


class BatchAnalysisInput(TypedDict):
    """Payload sent via LangGraph Send() to each parallel analyze_batch worker."""

    batch_index: int
    batch_postings: list[dict[str, Any]]
