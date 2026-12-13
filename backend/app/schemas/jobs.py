"""Pydantic schemas for normalized job postings and fetch responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class JobPosting(BaseModel):
    """Normalized job posting returned from a jobs API source."""

    job_id: str = Field(..., description="Unique identifier from the source API.")
    source: str = Field(default="adzuna", description="Originating jobs API provider.")
    title: str = Field(..., description="Job title as advertised.")
    company: str | None = Field(
        default=None, description="Hiring employer display name, or None if undisclosed."
    )
    location: str | None = Field(
        default=None, description="Display location string, or None if missing."
    )
    country: str | None = Field(
        default=None, description="ISO 3166-1 alpha-2 country code used for the search."
    )
    description: str | None = Field(
        default=None, description="Job description snippet or full text."
    )
    salary_min: float | None = Field(
        default=None, description="Disclosed minimum salary amount."
    )
    salary_max: float | None = Field(
        default=None, description="Disclosed maximum salary amount."
    )
    salary_currency: str | None = Field(
        default=None, description="ISO 4217 currency code if known."
    )
    salary_period: Literal["annual", "monthly", "weekly", "daily", "hourly", "unknown"] = (
        Field(default="annual", description="Detected pay period of salary_min/max.")
    )
    salary_is_predicted: bool = Field(
        default=False,
        description="True when the source API explicitly marks the salary as predicted rather than employer-disclosed.",
    )
    posted_at: str | None = Field(
        default=None, description="ISO-8601 timestamp or date when posted."
    )
    url: str | None = Field(default=None, description="Canonical or redirect job URL.")
    contract_type: str | None = Field(
        default=None, description="Employment/contract type (e.g., permanent, contract)."
    )
    contract_time: str | None = Field(
        default=None, description="Schedule type (e.g., full_time, part_time)."
    )
    category: str | None = Field(default=None, description="Job category label.")
    query_used: str | None = Field(
        default=None, description="Search query string that retrieved this posting."
    )


class JobsFetchResult(BaseModel):
    """Structured outcome from a single jobs API query call."""

    query: str
    location: str | None = None
    country: str
    page: int = 1
    total_available: int = 0
    postings: list[JobPosting] = Field(default_factory=list)
    error: str | None = None
    rate_limited: bool = False
