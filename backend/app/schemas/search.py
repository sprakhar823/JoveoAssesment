"""Pydantic schemas for hiring requests, clarity checks, and search planning."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HiringRequestInput(BaseModel):
    """User-submitted hiring market scouting request."""

    role: str = Field(..., min_length=1, max_length=200, description="Target job title or role.")
    location: str = Field(..., min_length=1, max_length=200, description="Target city, region, or country.")
    seniority: str | None = Field(default=None, max_length=100, description="Optional seniority level.")
    experience: str | None = Field(default=None, max_length=100, description="Optional years of experience (e.g., '2-4 years').")
    employment_type: str | None = Field(default=None, max_length=80, description="Full-time, Contract, Part-time, etc.")
    work_mode: Literal["any", "remote", "hybrid", "onsite"] = Field(
        default="any", description="Preferred work arrangement."
    )
    currency: str = Field(default="INR", min_length=3, max_length=3, description="Target reporting currency (ISO 4217).")
    additional_requirements: str | None = Field(
        default=None, max_length=1000, description="Extra skills, domain, or constraints."
    )
    require_plan_approval: bool = Field(
        default=False,
        description="When True, pause after search planning so the user can review or edit the plan.",
    )

    @field_validator("role", "location")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        return value.strip().upper()


class ClarificationQuestion(BaseModel):
    """Targeted question asked when the hiring request is ambiguous."""

    id: str = Field(..., description="Stable question key (e.g., 'role_specialization').")
    question: str = Field(..., description="Human-readable clarification prompt.")
    placeholder: str = Field(default="", description="Example answer hint for the UI.")
    suggestions: list[str] = Field(
        default_factory=list, description="Optional quick-select options."
    )


class ClarityAssessment(BaseModel):
    """Result of evaluating whether a hiring request is specific enough to scout."""

    is_clear: bool = Field(
        ..., description="True if role, location, and scope are sufficiently specific."
    )
    reasons: list[str] = Field(
        default_factory=list, description="Why the request was marked clear or ambiguous."
    )
    questions: list[ClarificationQuestion] = Field(
        default_factory=list,
        max_length=3,
        description="1 to 3 targeted clarification questions if ambiguous.",
    )


class SearchQuerySpec(BaseModel):
    """Concrete query specification to send to the jobs API."""

    what: str = Field(..., description="Job search query string.")
    where: str | None = Field(default=None, description="Location query string.")
    country: str = Field(default="in", description="Two-letter Adzuna country code.")
    max_days_old: int | None = Field(default=30, ge=1, le=365)
    full_time: bool | None = None
    permanent: bool | None = None
    rationale: str = Field(default="", description="Why this query variant was planned.")


class SearchPlan(BaseModel):
    """Structured search plan produced by the planning node."""

    primary_title: str = Field(..., description="Primary canonical job title.")
    alternative_titles: list[str] = Field(
        default_factory=list,
        description="Closely related job title variants without drifting to unrelated roles.",
    )
    keywords: list[str] = Field(
        default_factory=list, description="Relevant technical or domain keywords."
    )
    location: str = Field(..., description="Resolved location string for job search.")
    location_scope: str = Field(
        default="city", description="Geographic scope: city, metro, state, or country."
    )
    country_code: str = Field(
        default="in", description="ISO 3166-1 alpha-2 country code for Adzuna."
    )
    experience_band: str | None = Field(
        default=None, description="Target seniority or years of experience."
    )
    date_range_days: int = Field(
        default=30, ge=7, le=180, description="Lookback window in days."
    )
    target_postings: int = Field(
        default=50, ge=10, le=500, description="Target minimum postings to gather."
    )
    broadening_strategy: list[str] = Field(
        default_factory=list,
        description="Ordered fallback steps if initial fetch has too few postings.",
    )
    planned_queries: list[SearchQuerySpec] = Field(
        default_factory=list,
        description="Primary queries executed in the initial fetch.",
    )


class ResumeRequest(BaseModel):
    """Payload to resume a paused LangGraph execution on the same thread."""

    resume_type: Literal["clarification", "plan_approval"] = Field(
        default="clarification"
    )
    answers: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of question ID -> user answer for clarification.",
    )
    approved: bool = Field(
        default=True, description="Whether the search plan is approved."
    )
    edited_plan: SearchPlan | None = Field(
        default=None, description="Optional user-edited search plan."
    )
