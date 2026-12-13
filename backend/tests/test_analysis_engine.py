"""Tests for compensation normalization, skills counting, batching, and report validation."""

from __future__ import annotations

from app.analysis.compensation import analyze_compensation
from app.analysis.demand import analyze_demand
from app.analysis.skills import analyze_skills
from app.schemas.report import (
    HiringOutlook,
    InsightItem,
    MarketReport,
    Recommendations,
    RunNotes,
)
from app.utils.markdown_renderer import render_report_markdown
from tests.conftest import make_posting


def test_missing_and_predicted_salaries_handled() -> None:
    postings = [
        make_posting(1, salary_min=None, salary_max=None),
        make_posting(2, salary_min=900000, salary_max=1100000, salary_is_predicted=True),
        make_posting(3, salary_min=-50, salary_max=100),  # unusable
        make_posting(4, salary_min=1000000, salary_max=1200000, salary_is_predicted=False),
    ]
    comp = analyze_compensation(postings, target_currency="INR")
    assert comp.salary_records_used == 1
    assert comp.predicted_salaries_excluded == 1
    assert comp.unusable_salaries_excluded == 1
    assert comp.insufficient_data is True  # < 3 disclosed records
    assert comp.confidence == "Low"


def test_salary_period_and_currency_normalization() -> None:
    postings = [
        # 50,000 INR / month -> 600,000 / year
        make_posting(1, salary_min=50000, salary_max=50000, salary_currency="INR", salary_period="monthly"),
        # 100 / hour in INR -> 208,000 / year
        make_posting(2, salary_min=100, salary_max=100, salary_currency="INR", salary_period="hourly"),
        # 1,000,000 INR / year
        make_posting(3, salary_min=1000000, salary_max=1000000, salary_currency="INR", salary_period="annual"),
    ]
    comp = analyze_compensation(postings, target_currency="INR")
    assert comp.salary_records_used == 3
    assert comp.insufficient_data is False
    assert comp.min_salary == 208000.0
    assert comp.median_salary == 600000.0
    assert comp.max_salary == 1000000.0
    assert len(comp.conversion_notes) >= 1


def test_skills_counted_once_per_posting_and_aliases_merged() -> None:
    p1 = make_posting(
        1,
        title="Node Developer",
        description="Postgres, PostgreSQL, postgres! Also JS, JavaScript, Node.js, k8s, Kubernetes.",
    )
    p2 = make_posting(
        2,
        title="Backend Dev",
        description="PostgreSQL and Python and AWS and Amazon Web Services.",
    )
    skills = analyze_skills([p1, p2])
    counts = {s.skill: s.count for s in skills.top_skills}

    assert counts["PostgreSQL"] == 2
    assert counts["JavaScript"] == 1
    assert counts["Node.js"] == 1
    assert counts["Kubernetes"] == 1
    assert counts["AWS"] == 1


def test_more_than_200_postings_are_batched() -> None:
    postings = [make_posting(i, company=f"Company {i % 20}") for i in range(250)]
    skills = analyze_skills(postings, batch_size=200)
    assert skills.total_postings == 250
    sql_entry = next(s for s in skills.top_skills if s.skill == "SQL")
    assert sql_entry.count == 250
    assert sql_entry.percentage == 100.0


def test_structured_report_passes_pydantic_validation_and_markdown() -> None:
    postings = [make_posting(i) for i in range(5)]
    demand = analyze_demand(postings, total_raw_postings=6, duplicates_removed=1)
    comp = analyze_compensation(postings, target_currency="INR")
    skills = analyze_skills(postings)

    report = MarketReport(
        report_id="rep_test",
        thread_id="thr_test",
        generated_at="2026-12-13T10:00:00Z",
        role="Data Analyst",
        location="Bangalore",
        currency="INR",
        executive_summary="5 active postings found in Bangalore.",
        hiring_outlook=HiringOutlook(
            category="Competitive",
            one_line_reason="Multiple employers seeking similar analyst profiles.",
            confidence="Low",
        ),
        demand_analysis=demand,
        compensation_analysis=comp,
        skills_analysis=skills,
        insights=[
            InsightItem(
                category="demand",
                title="Demand",
                finding="5 postings",
                confidence="Low",
                evidence_count=5,
                sample_size=5,
                explanation="Small sample",
            )
        ],
        recommendations=Recommendations(
            suggested_job_title="Data Analyst",
            suggested_salary_band="INR 800,000 - 1,200,000",
            top_skills_to_emphasize=["SQL", "Python"],
        ),
        run_notes=RunNotes(
            request_id="req_1",
            thread_id="thr_test",
            original_request={"role": "Data Analyst", "location": "Bangalore"},
            raw_postings_fetched=6,
            unique_postings_analyzed=5,
            fetch_attempts=1,
            broadening_retries_used=0,
        ),
    )

    validated = MarketReport.model_validate(report.model_dump())
    md = render_report_markdown(validated)
    assert "# Talent Market Brief: Data Analyst" in md
    assert "Competitive" in md
