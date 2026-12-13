"""Generate the two required sample runs under samples/ using the real LangGraph StateGraph.

Uses live Adzuna/LLM credentials when configured in .env; otherwise runs against
clearly labeled synthetic test fixtures so fixture data is never presented as live research.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agent.graph import build_scout_graph
from app.config import Settings, get_settings
from app.schemas.jobs import JobPosting, JobsFetchResult
from app.services.adzuna_service import AdzunaService
from app.services.llm_service import LLMService


class LabeledFixtureAdzunaService(AdzunaService):
    """Clearly labeled deterministic fixture client used ONLY when live credentials are absent."""

    def __init__(self, settings: Settings, fixture_postings: list[JobPosting]) -> None:
        super().__init__(settings=settings)
        self._postings = fixture_postings

    def search_jobs(self, **kwargs: Any) -> JobsFetchResult:
        return JobsFetchResult(
            query=str(kwargs.get("what", "")),
            location=kwargs.get("where"),
            country=str(kwargs.get("country") or "in"),
            page=1,
            total_available=len(self._postings),
            postings=self._postings,
        )

    def search_paginated(self, **kwargs: Any) -> JobsFetchResult:
        return self.search_jobs(**kwargs)


def _bangalore_data_analyst_fixtures() -> list[JobPosting]:
    employers = [
        "Fixture Analytics Corp",
        "Fixture FinTech Labs",
        "Fixture Commerce India",
        "Fixture Cloud Systems",
        "Fixture Retail Insights",
        "Fixture HealthTech",
        "Fixture Mobility AI",
        "Fixture Payments Group",
        "Fixture Enterprise SaaS",
        "Fixture Logistics Hub",
        "Fixture Media Tech",
        "Fixture Telecom Data",
    ]
    descriptions = [
        "Hiring Data Analyst (2-4 yrs). Strong SQL, Python, Tableau, Excel, and data analysis communication.",
        "Data Analyst role: SQL, Power BI, Python, ETL pipelines, and stakeholder communication.",
        "Seeking Data Analyst with PostgreSQL, SQL, Looker, Statistics, and Excel modeling.",
        "Analytics team hiring for SQL, Python, Pandas, BigQuery, and A/B testing statistics.",
    ]
    postings: list[JobPosting] = []
    for i in range(18):
        has_salary = i < 12
        postings.append(
            JobPosting(
                job_id=f"fixture_in_{i+1}",
                source="test_fixture_labeled",
                title="Data Analyst" if i % 3 else "Junior-Mid Data Analyst",
                company=employers[i % len(employers)],
                location="Bangalore, Karnataka",
                country="in",
                description=descriptions[i % len(descriptions)],
                salary_min=float(800000 + (i % 5) * 150000) if has_salary else None,
                salary_max=float(1200000 + (i % 5) * 200000) if has_salary else None,
                salary_currency="INR" if has_salary else None,
                salary_period="annual",
                salary_is_predicted=False,
                posted_at=f"2026-12-{(12 - (i % 10)):02d}T09:00:00Z",
                url=f"https://example.invalid/fixtures/in/{i+1}",
                contract_type="permanent",
                contract_time="full_time",
                category="IT Jobs",
            )
        )
    return postings


def _austin_backend_fixtures() -> list[JobPosting]:
    employers = [
        "Fixture Austin Cloud",
        "Fixture LoneStar SaaS",
        "Fixture FinOps US",
        "Fixture Platform Labs",
        "Fixture ScaleAI Systems",
        "Fixture Mobility Corp",
        "Fixture Security Mesh",
        "Fixture DataFlow Inc",
    ]
    descriptions = [
        "Backend Software Engineer: Python, Go, PostgreSQL, Docker, Kubernetes, AWS, REST APIs.",
        "Senior/Mid Backend Engineer with Java, Spring Boot, Kafka, PostgreSQL, AWS, CI/CD.",
        "Software Engineer - Backend: Python, FastAPI, Redis, Docker, Microservices, Git.",
    ]
    postings: list[JobPosting] = []
    for i in range(14):
        has_salary = i < 9
        postings.append(
            JobPosting(
                job_id=f"fixture_us_{i+1}",
                source="test_fixture_labeled",
                title="Backend Software Engineer" if i % 2 == 0 else "Software Engineer - Backend",
                company=employers[i % len(employers)],
                location="Austin, TX",
                country="us",
                description=descriptions[i % len(descriptions)],
                salary_min=float(115000 + (i % 4) * 10000) if has_salary else None,
                salary_max=float(150000 + (i % 4) * 12000) if has_salary else None,
                salary_currency="USD" if has_salary else None,
                salary_period="annual",
                salary_is_predicted=False,
                posted_at=f"2026-12-{(12 - (i % 8)):02d}T14:00:00Z",
                url=f"https://example.invalid/fixtures/us/{i+1}",
                contract_type="permanent",
                contract_time="full_time",
                category="Engineering Jobs",
            )
        )
    return postings


def _write_sample_artifacts(
    out_dir: Path,
    *,
    result: dict[str, Any],
    is_fixture: bool,
    extra_notes: list[str],
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = dict(result["market_brief"])
    markdown = str(result["report_markdown"])

    if is_fixture:
        fixture_warning = (
            "TEST FIXTURE DATA ONLY: Generated without live Adzuna credentials; "
            "records are labeled fixtures and do NOT represent live market research."
        )
        warnings = list(report["run_notes"].get("warnings") or [])
        if fixture_warning not in warnings:
            warnings.insert(0, fixture_warning)
        report["run_notes"]["warnings"] = warnings
        report["run_notes"]["jobs_source_used"] = "labeled_test_fixture (live ADZUNA keys absent)"
        markdown = (
            "> **NOTE — TEST FIXTURE RUN:** Live Adzuna credentials were not configured when "
            "this sample was generated. The figures below come from clearly labeled test fixtures "
            "exercising the real LangGraph StateGraph.\n\n" + markdown
        )

    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out_dir / "report.md").write_text(markdown, encoding="utf-8")

    notes = report["run_notes"]
    run_notes_lines = [
        f"# Run Notes — {report['role']} ({report['location']})",
        "",
        f"- **Data Mode:** {'Labeled Test Fixture (No live Adzuna API keys configured)' if is_fixture else 'Live Adzuna API'}",
        f"- **Request ID:** `{notes['request_id']}`",
        f"- **Thread ID:** `{notes['thread_id']}`",
        f"- **Original Request:** `{json.dumps(notes['original_request'])}`",
        f"- **Fetch Attempts:** {notes['fetch_attempts']} (Broadening Retries: {notes['broadening_retries_used']})",
        f"- **Raw Postings Fetched:** {notes['raw_postings_fetched']}",
        f"- **Unique Postings Analyzed:** {notes['unique_postings_analyzed']}",
        f"- **Queries Executed:** `{notes['search_queries_executed']}`",
        "",
        "## Execution Trace",
        "",
        *[f"- {line}" for line in extra_notes],
        "",
        "## Clarification Q&A",
        "",
    ]
    if notes.get("clarification_questions"):
        for q in notes["clarification_questions"]:
            qid = q.get("id", "")
            run_notes_lines.append(
                f"- **Q ({qid}):** {q.get('question')} -> **A:** {notes['clarification_answers'].get(qid, '')}"
            )
    else:
        run_notes_lines.append("- None (request was clear; clarification interrupt skipped).")

    run_notes_lines.extend(["", "## Warnings & Limitations", ""])
    for w in notes.get("warnings", []):
        run_notes_lines.append(f"- Warning: {w}")
    for lim in notes.get("limitations", []):
        run_notes_lines.append(f"- Limitation: {lim}")
    run_notes_lines.append("")

    (out_dir / "run_notes.md").write_text("\n".join(run_notes_lines), encoding="utf-8")


def main() -> None:
    settings = get_settings()
    llm_service = LLMService(settings)
    use_live = settings.adzuna_configured

    # ------------------------------------------------------------------
    # Sample 1: Clear request (no clarification pause)
    # ------------------------------------------------------------------
    adzuna_1 = (
        AdzunaService(settings)
        if use_live
        else LabeledFixtureAdzunaService(settings, _bangalore_data_analyst_fixtures())
    )
    graph_1 = build_scout_graph(
        settings=settings,
        llm_service=llm_service,
        adzuna_service=adzuna_1,
        checkpointer=MemorySaver(),
    )
    res_1 = graph_1.invoke(
        {
            "request_id": "sample_clear_01",
            "thread_id": "thr_sample_clear_01",
            "role": "Data Analyst",
            "location": "Bangalore",
            "experience": "2-4 years",
            "employment_type": "Full-time",
            "work_mode": "any",
            "currency": "INR",
            "require_plan_approval": False,
        },
        config={"configurable": {"thread_id": "thr_sample_clear_01"}},
    )
    _write_sample_artifacts(
        PROJECT_ROOT / "samples" / "clear_request",
        result=res_1,
        is_fixture=not use_live,
        extra_notes=[
            "check_request_clarity marked is_request_clear=True.",
            "Clarification interrupt was skipped.",
            f"Completed steps: {', '.join(res_1.get('completed_steps', []))}.",
        ],
    )

    # ------------------------------------------------------------------
    # Sample 2: Ambiguous request (interrupt + same-thread resume)
    # ------------------------------------------------------------------
    adzuna_2 = (
        AdzunaService(settings)
        if use_live
        else LabeledFixtureAdzunaService(settings, _austin_backend_fixtures())
    )
    graph_2 = build_scout_graph(
        settings=settings,
        llm_service=llm_service,
        adzuna_service=adzuna_2,
        checkpointer=MemorySaver(),
    )
    cfg_2 = {"configurable": {"thread_id": "thr_sample_ambiguous_02"}}
    paused = graph_2.invoke(
        {
            "request_id": "sample_ambig_02",
            "thread_id": "thr_sample_ambiguous_02",
            "role": "Engineer",
            "location": "Texas",
            "work_mode": "any",
            "currency": "USD",
            "require_plan_approval": False,
        },
        config=cfg_2,
    )
    assert "__interrupt__" in paused, "Expected ambiguous request to trigger LangGraph interrupt()"
    intr_questions = paused["__interrupt__"][0].value.get("questions", [])

    resumed = graph_2.invoke(
        Command(
            resume={
                "answers": {
                    "role_specialization": "Backend Software Engineer",
                    "location_scope": "Austin, TX",
                    "experience_level": "3-5 years",
                }
            }
        ),
        config=cfg_2,
    )
    _write_sample_artifacts(
        PROJECT_ROOT / "samples" / "ambiguous_request",
        result=resumed,
        is_fixture=not use_live,
        extra_notes=[
            f"check_request_clarity marked is_request_clear=False and paused via interrupt() with {len(intr_questions)} questions.",
            "Thread state was checkpointed on thread_id='thr_sample_ambiguous_02'.",
            "Resumed the SAME thread using Command(resume=...) with user answers.",
            f"Completed steps: {', '.join(resumed.get('completed_steps', []))}.",
        ],
    )
    print("Generated samples/clear_request and samples/ambiguous_request successfully.")


if __name__ == "__main__":
    main()
