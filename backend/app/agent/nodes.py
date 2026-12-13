"""LangGraph node implementations for Talent Market Scout."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, Field

from app.agent.prompts import (
    BRIEF_SYSTEM_PROMPT,
    CLARITY_SYSTEM_PROMPT,
    PLAN_SYSTEM_PROMPT,
    TOOL_FETCH_SYSTEM_PROMPT,
)
from app.agent.state import BatchAnalysisInput, ScoutGraphState
from app.analysis.compensation import analyze_compensation
from app.analysis.confidence import classify_hiring_outlook
from app.analysis.demand import analyze_demand
from app.analysis.skills import analyze_skills, extract_skills_batch, merge_skill_batches
from app.config import Settings, get_settings
from app.schemas.jobs import JobPosting
from app.schemas.report import (
    CompensationAnalysis,
    DemandAnalysis,
    HiringOutlook,
    InsightItem,
    MarketReport,
    Recommendations,
    RunNotes,
    SkillsAnalysis,
)
from app.schemas.search import (
    ClarificationQuestion,
    ClarityAssessment,
    SearchPlan,
    SearchQuerySpec,
)
from app.services.adzuna_service import (
    AdzunaAuthError,
    AdzunaRateLimitError,
    AdzunaService,
    AdzunaServiceError,
    ArbeitnowService,
    get_jobs_tools,
    infer_country_code,
    search_adzuna_jobs,
    set_tool_adzuna_service,
)
from app.services.llm_service import LLMService, LLMServiceError
from app.utils.dedup import deduplicate_job_postings
from app.utils.markdown_renderer import render_report_markdown

from langgraph.types import interrupt

logger = logging.getLogger(__name__)

GENERIC_SINGLE_WORD_ROLES = {
    "engineer",
    "developer",
    "programmer",
    "manager",
    "analyst",
    "consultant",
    "specialist",
    "associate",
    "lead",
    "architect",
    "designer",
    "intern",
    "director",
    "scientist",
    "researcher",
    "executive",
    "coordinator",
}

BROAD_LOCATIONS = {
    "india",
    "usa",
    "us",
    "united states",
    "uk",
    "united kingdom",
    "texas",
    "california",
    "florida",
    "canada",
    "australia",
    "germany",
    "europe",
}

VAGUE_ANSWERS = {"", "any", "anything", "n/a", "na", "none", "not sure", "idk", "whatever"}

CITY_TO_BROADER_REGION: dict[str, str] = {
    "bangalore": "Karnataka",
    "bengaluru": "Karnataka",
    "mumbai": "Maharashtra",
    "pune": "Maharashtra",
    "hyderabad": "Telangana",
    "chennai": "Tamil Nadu",
    "gurgaon": "Delhi NCR",
    "gurugram": "Delhi NCR",
    "noida": "Delhi NCR",
    "austin": "Texas",
    "dallas": "Texas",
    "houston": "Texas",
    "san francisco": "California",
    "los angeles": "California",
    "seattle": "Washington",
    "london": "United Kingdom",
}


class BriefNarrative(BaseModel):
    """Structured LLM synthesis output grounded in computed market statistics."""

    executive_summary: str = Field(
        ...,
        description="2-3 crisp sentences summarizing the role market, grounded only in provided counts/metrics.",
    )
    sourcing_notes: list[str] = Field(
        default_factory=list,
        description="2-4 actionable recruiting notes grounded in the observed data.",
    )


@dataclass
class AgentDependencies:
    """Injected runtime dependencies for graph nodes (easy to mock in tests)."""

    settings: Settings
    llm_service: LLMService
    adzuna_service: AdzunaService
    progress_callback: Callable[[ScoutGraphState], None] | None = None


def _query_signature(what: str, where: str | None, country: str) -> str:
    w_part = re.sub(r"\s+", " ", what.strip().lower())
    l_part = re.sub(r"\s+", " ", (where or "").strip().lower())
    return f"{country.lower()}||{w_part}||{l_part}"


def _mark_step(
    state: ScoutGraphState,
    step: str,
    deps: AgentDependencies,
    *,
    status: str = "running",
    completed_step: str | None = None,
) -> dict[str, Any]:
    completed = list(state.get("completed_steps") or [])
    if completed_step and completed_step not in completed:
        completed.append(completed_step)
    patch: dict[str, Any] = {
        "current_step": step,
        "current_status": status,
        "completed_steps": completed,
    }
    if deps.progress_callback is not None:
        merged = {**state, **patch}
        try:
            deps.progress_callback(merged)  # type: ignore[arg-type]
        except Exception as exc:
            logger.debug("Progress callback error ignored: %s", exc)
    return patch


def _build_deterministic_clarity(state: ScoutGraphState) -> ClarityAssessment:
    role_raw = (state.get("role") or "").strip()
    location_raw = (state.get("location") or "").strip()
    experience_raw = (state.get("experience") or "").strip()
    work_mode = (state.get("work_mode") or "any").strip().lower()

    role_tokens = [t for t in re.split(r"[\s/\-,]+", role_raw) if t]
    role_lower = role_raw.lower()
    loc_lower = location_raw.lower()

    questions: list[ClarificationQuestion] = []
    reasons: list[str] = []

    if len(role_tokens) <= 1 and role_lower in GENERIC_SINGLE_WORD_ROLES:
        reasons.append(f"Role '{role_raw}' is too generic without a specialization.")
        questions.append(
            ClarificationQuestion(
                id="role_specialization",
                question=f"What specific type of {role_raw} are you looking to hire?",
                placeholder="e.g., Backend Software Engineer, Data Engineer, DevOps Engineer",
                suggestions=[
                    f"Backend {role_raw}",
                    f"Data {role_raw}",
                    f"Full-Stack {role_raw}",
                ],
            )
        )

    if loc_lower in BROAD_LOCATIONS and work_mode != "remote":
        reasons.append(
            f"Location '{location_raw}' covers a broad state or country without a target city/metro."
        )
        questions.append(
            ClarificationQuestion(
                id="location_scope",
                question=f"Should the search target a specific city/metro within {location_raw}, or the entire region?",
                placeholder="e.g., Austin, TX or Entire Texas (Hybrid/Remote)",
                suggestions=[
                    f"Major metro in {location_raw}",
                    f"All of {location_raw}",
                    f"Remote within {location_raw}",
                ],
            )
        )

    if questions and not experience_raw and not state.get("seniority"):
        reasons.append("Experience level or seniority was not specified.")
        questions.append(
            ClarificationQuestion(
                id="experience_level",
                question="What experience level or seniority band is required for this role?",
                placeholder="e.g., 2-4 years (Mid-level) or 5+ years (Senior)",
                suggestions=["0-2 years (Junior)", "2-5 years (Mid-level)", "5+ years (Senior)"],
            )
        )

    if questions:
        return ClarityAssessment(is_clear=False, reasons=reasons, questions=questions[:3])

    return ClarityAssessment(
        is_clear=True,
        reasons=["Role and location are specific enough to plan a targeted search."],
        questions=[],
    )


def _build_deterministic_plan(state: ScoutGraphState, settings: Settings) -> SearchPlan:
    role = (state.get("role") or "").strip()
    location = (state.get("location") or "").strip()
    experience = state.get("experience") or state.get("seniority")
    work_mode = (state.get("work_mode") or "any").lower()
    emp_type = (state.get("employment_type") or "").lower()
    country = infer_country_code(location, settings.adzuna_default_country)

    role_lower = role.lower()
    alt_titles: list[str] = []
    if "developer" in role_lower:
        alt_titles.append(re.sub(r"developer", "Engineer", role, flags=re.I))
    elif "engineer" in role_lower:
        alt_titles.append(re.sub(r"engineer", "Developer", role, flags=re.I))
    elif "analyst" in role_lower:
        alt_titles.extend([f"Senior {role}" if "senior" not in role_lower else role, f"{role} - BI"])

    if "data analyst" in role_lower:
        alt_titles = ["Business Intelligence Analyst", "Analytics Analyst", "Product Data Analyst"]
    elif "backend" in role_lower:
        alt_titles = ["Backend Engineer", "Software Engineer - Backend", "Server-Side Engineer"]

    # Deduplicate alternative titles while excluding primary_title
    clean_alts: list[str] = []
    for alt in alt_titles:
        alt_clean = alt.strip()
        if alt_clean and alt_clean.lower() != role_lower and alt_clean not in clean_alts:
            clean_alts.append(alt_clean)

    keywords = [w for w in re.split(r"[\s,]+", role) if len(w) > 2]
    if state.get("additional_requirements"):
        extra = [
            tok.strip()
            for tok in re.split(r"[,;/\n]+", str(state["additional_requirements"]))
            if 2 <= len(tok.strip()) <= 30
        ]
        keywords.extend(extra[:4])
    if work_mode in {"remote", "hybrid"}:
        keywords.append(work_mode)

    full_time_flag = True if "full" in emp_type else None
    permanent_flag = True if "perm" in emp_type or "full" in emp_type else None

    scope = "state" if location.lower() in BROAD_LOCATIONS else "city"
    planned_queries = [
        SearchQuerySpec(
            what=role,
            where=location,
            country=country,
            max_days_old=30,
            full_time=full_time_flag,
            permanent=permanent_flag,
            rationale="Primary exact role title in target location.",
        )
    ]
    if clean_alts:
        planned_queries.append(
            SearchQuerySpec(
                what=clean_alts[0],
                where=location,
                country=country,
                max_days_old=30,
                full_time=full_time_flag,
                permanent=permanent_flag,
                rationale="Primary close title variant to capture market breadth.",
            )
        )

    return SearchPlan(
        primary_title=role,
        alternative_titles=clean_alts[:3],
        keywords=list(dict.fromkeys(keywords))[:6],
        location=location,
        location_scope=scope,
        country_code=country,
        experience_band=experience,
        date_range_days=30,
        target_postings=max(20, settings.min_sufficient_postings * 3),
        broadening_strategy=[
            "Retry 1: Query alternative closely related job titles and core keywords.",
            "Retry 2: Relax employment/date filters (up to 60 days) and broaden city to metro/state scope.",
        ],
        planned_queries=planned_queries,
    )


def build_nodes(deps: AgentDependencies) -> dict[str, Callable[[ScoutGraphState], dict[str, Any]]]:
    """Create all LangGraph node callables bound to injected dependencies."""

    def intake_request(state: ScoutGraphState) -> dict[str, Any]:
        req_snapshot = state.get("original_request") or {
            "role": state.get("role", ""),
            "location": state.get("location", ""),
            "seniority": state.get("seniority"),
            "experience": state.get("experience"),
            "employment_type": state.get("employment_type"),
            "work_mode": state.get("work_mode", "any"),
            "currency": state.get("currency", deps.settings.default_currency),
            "additional_requirements": state.get("additional_requirements"),
        }
        patch = {
            "original_request": req_snapshot,
            "role": (state.get("role") or "").strip(),
            "location": (state.get("location") or "").strip(),
            "currency": (state.get("currency") or deps.settings.default_currency).upper(),
            "max_retries": min(2, deps.settings.max_broadening_retries),
            "fetch_attempts": 0,
            "duplicates_removed": 0,
            "total_postings": 0,
            "job_postings": [],
            "unique_postings": [],
            "executed_queries": [],
            "errors": list(state.get("errors") or []),
            "warnings": list(state.get("warnings") or []),
            "jobs_source_used": deps.settings.jobs_provider,
            "llm_provider_used": deps.llm_service.provider_label,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "intake_request",
            deps,
            completed_step="intake_request",
        )
        return {**patch, **step_patch}

    def check_request_clarity(state: ScoutGraphState) -> dict[str, Any]:
        assessment = _build_deterministic_clarity(state)

        # If deterministic guardrails found clear ambiguity, optionally let LLM refine phrasing,
        # otherwise if deterministic check passed and LLM is available, validate edge cases.
        if assessment.is_clear and deps.llm_service.is_available:
            # Skip extra LLM latency for crisp multi-word role + non-broad city + experience
            has_exp = bool(state.get("experience") or state.get("seniority"))
            role_words = len((state.get("role") or "").split())
            if not (role_words >= 2 and has_exp):
                try:
                    llm_assess = deps.llm_service.invoke_structured(
                        ClarityAssessment,
                        CLARITY_SYSTEM_PROMPT,
                        json.dumps(
                            {
                                "role": state.get("role"),
                                "location": state.get("location"),
                                "experience": state.get("experience"),
                                "seniority": state.get("seniority"),
                                "work_mode": state.get("work_mode"),
                                "additional_requirements": state.get("additional_requirements"),
                            }
                        ),
                    )
                    if not llm_assess.is_clear and llm_assess.questions:
                        assessment = llm_assess
                except LLMServiceError as exc:
                    logger.info("Clarity LLM fallback to deterministic rules: %s", exc)

        patch = {
            "is_request_clear": assessment.is_clear,
            "clarity_reasons": assessment.reasons,
            "clarification_questions": [q.model_dump() for q in assessment.questions],
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "check_request_clarity",
            deps,
            completed_step="check_request_clarity",
        )
        return {**patch, **step_patch}

    def clarify_request(state: ScoutGraphState) -> dict[str, Any]:
        questions = state.get("clarification_questions") or []
        interrupt_payload = {
            "type": "clarification",
            "thread_id": state.get("thread_id", ""),
            "role": state.get("role", ""),
            "location": state.get("location", ""),
            "reasons": state.get("clarity_reasons") or [],
            "questions": questions,
        }
        _mark_step(
            state,
            "clarify_request",
            deps,
            status="awaiting_clarification",
        )

        # Real LangGraph pause/resume primitive
        resume_data = interrupt(interrupt_payload)

        raw_answers: dict[str, str] = {}
        if isinstance(resume_data, dict):
            if "answers" in resume_data and isinstance(resume_data["answers"], dict):
                raw_answers = {str(k): str(v).strip() for k, v in resume_data["answers"].items()}
            else:
                raw_answers = {str(k): str(v).strip() for k, v in resume_data.items()}

        role = state.get("role", "")
        location = state.get("location", "")
        experience = state.get("experience")
        additional = state.get("additional_requirements") or ""
        warnings = list(state.get("warnings") or [])

        vague_count = 0
        for q in questions:
            qid = str(q.get("id", ""))
            ans = raw_answers.get(qid, "").strip()
            if ans.lower() in VAGUE_ANSWERS:
                vague_count += 1
                continue
            if qid == "role_specialization":
                role = ans
            elif qid == "location_scope":
                # Keep clean city/state string if user wrote "All of Texas" -> "Texas"
                cleaned_loc = re.sub(r"^(entire|all of)\s+", "", ans, flags=re.I).strip()
                if "remote" in ans.lower() and state.get("work_mode") == "any":
                    additional = f"{additional}; Remote preference: {ans}".strip("; ")
                location = cleaned_loc or location
            elif qid == "experience_level":
                experience = ans
            else:
                additional = f"{additional}; {q.get('question')}: {ans}".strip("; ")

        if vague_count > 0:
            warnings.append(
                f"{vague_count} clarification answer(s) were broad or unspecified; proceeding with conservative defaults."
            )

        patch = {
            "role": role,
            "location": location,
            "experience": experience,
            "additional_requirements": additional or None,
            "clarification_answers": raw_answers,
            "is_request_clear": True,
            "warnings": warnings,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "clarify_request",
            deps,
            status="running",
            completed_step="clarify_request",
        )
        return {**patch, **step_patch}

    def plan_search(state: ScoutGraphState) -> dict[str, Any]:
        plan = _build_deterministic_plan(state, deps.settings)
        warnings = list(state.get("warnings") or [])

        if deps.llm_service.is_available:
            try:
                llm_plan = deps.llm_service.invoke_structured(
                    SearchPlan,
                    PLAN_SYSTEM_PROMPT,
                    json.dumps(
                        {
                            "role": state.get("role"),
                            "location": state.get("location"),
                            "experience": state.get("experience"),
                            "seniority": state.get("seniority"),
                            "employment_type": state.get("employment_type"),
                            "work_mode": state.get("work_mode"),
                            "additional_requirements": state.get("additional_requirements"),
                            "default_country": deps.settings.adzuna_default_country,
                        }
                    ),
                )
                if llm_plan.primary_title and llm_plan.planned_queries:
                    # Normalize country code safeguard
                    inferred = infer_country_code(
                        llm_plan.location, deps.settings.adzuna_default_country
                    )
                    if not llm_plan.country_code or len(llm_plan.country_code) != 2:
                        llm_plan.country_code = inferred
                    for q in llm_plan.planned_queries:
                        if not q.country or len(q.country) != 2:
                            q.country = llm_plan.country_code
                    plan = llm_plan
            except LLMServiceError as exc:
                warnings.append(f"Search planning LLM unavailable/failed ({exc}); used structured fallback plan.")

        patch = {
            "search_plan": plan.model_dump(),
            "search_queries": [q.model_dump() for q in plan.planned_queries],
            "warnings": warnings,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "plan_search",
            deps,
            completed_step="plan_search",
        )
        return {**patch, **step_patch}

    def approve_search_plan(state: ScoutGraphState) -> dict[str, Any]:
        current_plan = state.get("search_plan") or {}
        interrupt_payload = {
            "type": "plan_approval",
            "thread_id": state.get("thread_id", ""),
            "search_plan": current_plan,
        }
        _mark_step(
            state,
            "approve_search_plan",
            deps,
            status="awaiting_plan_approval",
        )
        resume_data = interrupt(interrupt_payload)

        updated_plan = current_plan
        if isinstance(resume_data, dict):
            edited = resume_data.get("edited_plan")
            if isinstance(edited, dict) and edited.get("primary_title"):
                validated = SearchPlan.model_validate(edited)
                updated_plan = validated.model_dump()

        queries = updated_plan.get("planned_queries") or state.get("search_queries") or []
        patch = {
            "search_plan": updated_plan,
            "search_queries": queries,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "approve_search_plan",
            deps,
            status="running",
            completed_step="approve_search_plan",
        )
        return {**patch, **step_patch}

    def fetch_job_postings(state: ScoutGraphState) -> dict[str, Any]:
        queries = list(state.get("search_queries") or [])
        executed = list(state.get("executed_queries") or [])
        accumulated = list(state.get("job_postings") or [])
        errors = list(state.get("errors") or [])
        warnings = list(state.get("warnings") or [])
        run_notes = dict(state.get("run_notes") or {})
        attempt = int(state.get("fetch_attempts") or 0) + 1

        set_tool_adzuna_service(deps.adzuna_service)

        # Demonstrate real LangChain @tool binding & invocation on initial fetch when LLM is active
        if (
            deps.settings.jobs_provider == "adzuna"
            and deps.llm_service.is_available
            and attempt == 1
            and queries
        ):
            first_q = queries[0]
            try:
                ai_msg = deps.llm_service.invoke_with_tools(
                    get_jobs_tools(),
                    TOOL_FETCH_SYSTEM_PROMPT,
                    json.dumps(
                        {
                            "what": first_q.get("what"),
                            "where": first_q.get("where") or "",
                            "country": first_q.get("country") or deps.settings.adzuna_default_country,
                            "max_days_old": first_q.get("max_days_old") or 30,
                            "results_per_page": deps.settings.adzuna_results_per_page,
                        }
                    ),
                )
                tool_calls = getattr(ai_msg, "tool_calls", None) or []
                if tool_calls:
                    run_notes["tool_calls_invoked"] = len(tool_calls)
                    for tc in tool_calls[:1]:
                        if tc.get("name") == "search_adzuna_jobs":
                            args = dict(tc.get("args") or {})
                            sig = _query_signature(
                                str(args.get("what", "")),
                                args.get("where"),
                                str(args.get("country") or deps.settings.adzuna_default_country),
                            )
                            if sig not in executed:
                                tool_res = search_adzuna_jobs.invoke(args)
                                executed.append(sig)
                                for raw_p in tool_res.get("postings", []):
                                    accumulated.append(raw_p)
            except (LLMServiceError, AdzunaServiceError) as exc:
                warnings.append(f"Model tool-calling step fell back to direct API execution: {exc}")

        for q in queries:
            what = str(q.get("what") or "").strip()
            if not what:
                continue
            where = q.get("where")
            country = str(q.get("country") or deps.settings.adzuna_default_country).lower()
            sig = _query_signature(what, where, country)
            if sig in executed:
                continue

            try:
                if deps.settings.jobs_provider == "arbeitnow":
                    alt_service = ArbeitnowService(deps.settings.adzuna_timeout_seconds)
                    res = alt_service.search_jobs(what=what, where=where, page=1)
                else:
                    res = deps.adzuna_service.search_paginated(
                        what=what,
                        where=where,
                        country=country,
                        max_days_old=q.get("max_days_old"),
                        full_time=q.get("full_time"),
                        permanent=q.get("permanent"),
                    )
                executed.append(sig)
                accumulated.extend([p.model_dump() for p in res.postings])
            except AdzunaAuthError as exc:
                errors.append(str(exc))
                break
            except AdzunaRateLimitError as exc:
                warnings.append(str(exc))
                break
            except AdzunaServiceError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"Unexpected jobs API error for '{what}': {exc}")

        patch = {
            "job_postings": accumulated,
            "executed_queries": executed,
            "fetch_attempts": attempt,
            "errors": errors,
            "warnings": warnings,
            "run_notes": run_notes,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "fetch_job_postings",
            deps,
            completed_step="fetch_job_postings",
        )
        return {**patch, **step_patch}

    def deduplicate_postings(state: ScoutGraphState) -> dict[str, Any]:
        raw_models = [JobPosting.model_validate(p) for p in (state.get("job_postings") or [])]
        unique_models, removed = deduplicate_job_postings(raw_models)

        patch = {
            "unique_postings": [p.model_dump() for p in unique_models],
            "duplicates_removed": removed,
            "total_postings": len(unique_models),
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "deduplicate_postings",
            deps,
            completed_step="deduplicate_postings",
        )
        return {**patch, **step_patch}

    def check_posting_sufficiency(state: ScoutGraphState) -> dict[str, Any]:
        total = int(state.get("total_postings") or 0)
        attempts = int(state.get("fetch_attempts") or 1)
        max_retries = min(2, int(state.get("max_retries") if state.get("max_retries") is not None else 2))
        retries_used = max(0, attempts - 1)
        warnings = list(state.get("warnings") or [])
        errors = list(state.get("errors") or [])

        has_auth_error = any("authentication failed" in e.lower() or "credentials" in e.lower() for e in errors)

        if has_auth_error:
            search_status = "exhausted"
            warnings.append("Stopped retries because jobs API authentication failed or credentials are missing.")
        elif total < deps.settings.min_sufficient_postings and retries_used < max_retries:
            search_status = "insufficient"
        else:
            if retries_used >= max_retries and total < deps.settings.min_sufficient_postings:
                search_status = "exhausted"
                warnings.append(
                    f"Only {total} unique postings found after maximum {max_retries} broadening retries; "
                    "continuing with small sample size and reduced confidence."
                )
            else:
                search_status = "sufficient"

            if total == 0:
                warnings.append("Zero matching job postings were returned; report reflects empty search results.")

        patch = {
            "search_status": search_status,
            "warnings": warnings,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "check_posting_sufficiency",
            deps,
            completed_step="check_posting_sufficiency",
        )
        return {**patch, **step_patch}

    def broaden_search(state: ScoutGraphState) -> dict[str, Any]:
        plan = state.get("search_plan") or {}
        attempts = int(state.get("fetch_attempts") or 1)
        executed = set(state.get("executed_queries") or [])
        country = str(plan.get("country_code") or deps.settings.adzuna_default_country).lower()
        location = str(plan.get("location") or state.get("location") or "").strip()
        primary_title = str(plan.get("primary_title") or state.get("role") or "").strip()
        alt_titles = [str(t).strip() for t in (plan.get("alternative_titles") or []) if str(t).strip()]
        keywords = [str(k).strip() for k in (plan.get("keywords") or []) if str(k).strip()]

        candidate_queries: list[dict[str, Any]] = []

        if attempts == 1:
            # Retry 1: alternative job titles & keyword expansion in same location
            for alt in alt_titles:
                candidate_queries.append(
                    SearchQuerySpec(
                        what=alt,
                        where=location or None,
                        country=country,
                        max_days_old=45,
                        rationale="Retry 1: Alternative title variant.",
                    ).model_dump()
                )
            if keywords and primary_title:
                expanded = f"{primary_title} {keywords[0]}" if keywords[0].lower() not in primary_title.lower() else primary_title
                candidate_queries.append(
                    SearchQuerySpec(
                        what=expanded,
                        where=location or None,
                        country=country,
                        max_days_old=45,
                        rationale="Retry 1: Keyword-expanded title.",
                    ).model_dump()
                )
        else:
            # Retry 2: relax nonessential filters & broaden location scope only when justified
            loc_lower = location.lower()
            broader_loc = CITY_TO_BROADER_REGION.get(loc_lower)
            if not broader_loc and "," in location:
                broader_loc = location.split(",")[-1].strip()
            if not broader_loc:
                broader_loc = None  # Country-wide search in Adzuna country endpoint

            for title in [primary_title] + alt_titles[:1]:
                if not title:
                    continue
                candidate_queries.append(
                    SearchQuerySpec(
                        what=title,
                        where=broader_loc,
                        country=country,
                        max_days_old=60,
                        full_time=None,
                        permanent=None,
                        rationale="Retry 2: Relaxed filters and broadened geographic scope.",
                    ).model_dump()
                )

        # Keep only unexecuted queries
        fresh_queries: list[dict[str, Any]] = []
        for q in candidate_queries:
            sig = _query_signature(q["what"], q.get("where"), q["country"])
            if sig not in executed:
                fresh_queries.append(q)

        patch = {"search_queries": fresh_queries}
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "broaden_search",
            deps,
            completed_step="broaden_search",
        )
        return {**patch, **step_patch}

    def analyze_batch(batch_input: BatchAnalysisInput) -> dict[str, Any]:
        postings = [JobPosting.model_validate(p) for p in batch_input["batch_postings"]]
        summary = extract_skills_batch(postings)
        summary["batch_index"] = batch_input["batch_index"]
        return {"batch_analyses": [summary]}

    def analyze_market(state: ScoutGraphState) -> dict[str, Any]:
        postings = [JobPosting.model_validate(p) for p in (state.get("unique_postings") or [])]
        raw_count = len(state.get("job_postings") or [])
        dup_removed = int(state.get("duplicates_removed") or 0)
        target_currency = (state.get("currency") or deps.settings.default_currency).upper()

        demand: DemandAnalysis = analyze_demand(
            postings,
            total_raw_postings=raw_count,
            duplicates_removed=dup_removed,
        )
        compensation: CompensationAnalysis = analyze_compensation(
            postings,
            target_currency=target_currency,
        )

        batches = list(state.get("batch_analyses") or [])
        if batches:
            skills: SkillsAnalysis = merge_skill_batches(
                batches, total_postings=len(postings)
            )
        else:
            skills = analyze_skills(postings, batch_size=deps.settings.analysis_batch_size)

        outlook: HiringOutlook = classify_hiring_outlook(demand, compensation, skills)

        # Build traceable InsightItems
        n = demand.total_unique_postings
        insights: list[InsightItem] = [
            InsightItem(
                category="demand",
                title="Active Market Volume & Employer Breadth",
                finding=(
                    f"{n} unique postings found across {demand.unique_employers_count} named employers"
                    if n > 0
                    else "No active postings matched the search criteria."
                ),
                confidence=demand.confidence,
                evidence_count=n,
                sample_size=n,
                explanation=demand.confidence_reason,
            ),
            InsightItem(
                category="demand",
                title="Posting Recency Velocity",
                finding=(
                    f"{demand.recency_last_7d} of {n} postings ({(demand.recency_last_7d / n * 100.0):.1f}%) were published within the last 7 days."
                    if n > 0
                    else "No recent postings observed."
                ),
                confidence=demand.confidence,
                evidence_count=demand.recency_last_7d,
                sample_size=n,
                explanation="Measures fresh active hiring demand vs stale listings.",
            ),
            InsightItem(
                category="compensation",
                title="Disclosed Compensation Benchmark",
                finding=(
                    f"Median annualized salary is {compensation.currency} {compensation.median_salary:,.0f} "
                    f"(Middle 50%: {compensation.percentile_25:,.0f} - {compensation.percentile_75:,.0f}) across {compensation.salary_records_used} disclosed records."
                    if not compensation.insufficient_data and compensation.median_salary is not None
                    else f"Insufficient employer-disclosed salary data ({compensation.salary_records_used}/{n} records disclosed)."
                ),
                confidence=compensation.confidence,
                evidence_count=compensation.salary_records_used,
                sample_size=n,
                explanation=compensation.confidence_reason,
            ),
            InsightItem(
                category="skills",
                title="Most Requested Core Capabilities",
                finding=(
                    "Top skills: "
                    + ", ".join(
                        f"{s.skill} ({s.percentage:.0f}%)" for s in skills.top_skills[:5]
                    )
                    if skills.top_skills
                    else "No tracked skills detected in available descriptions."
                ),
                confidence=skills.confidence,
                evidence_count=skills.postings_with_descriptions,
                sample_size=n,
                explanation=skills.confidence_reason,
            ),
            InsightItem(
                category="outlook",
                title="Hiring Difficulty Assessment",
                finding=f"{outlook.category}: {outlook.one_line_reason}",
                confidence=outlook.confidence,
                evidence_count=n,
                sample_size=n,
                explanation=outlook.supply_data_caveat,
            ),
        ]

        plan = state.get("search_plan") or {}
        suggested_title = str(plan.get("primary_title") or state.get("role") or "")
        alt_titles = list(plan.get("alternative_titles") or [])
        if (
            not compensation.insufficient_data
            and compensation.middle_50_range is not None
        ):
            lo, hi = compensation.middle_50_range
            salary_band = f"{compensation.currency} {lo:,.0f} - {hi:,.0f} per year (Middle 50% observed range)"
        else:
            salary_band = "Not reliably established (insufficient employer-disclosed salary records)"

        top_skill_names = [s.skill for s in skills.top_skills[:6]]
        sourcing_notes = [
            f"Observed {demand.unique_employers_count} distinct hiring employers; prioritize clear differentiation in job-ad copy."
            if n > 0
            else "Broaden location or title scope before launching sourcing campaigns.",
            f"Highlight top-requested skills ({', '.join(top_skill_names[:4])}) early in the job description."
            if top_skill_names
            else "Review full job descriptions manually as structured skill matches were sparse.",
        ]

        recommendations = Recommendations(
            suggested_job_title=suggested_title,
            alternative_titles=alt_titles,
            suggested_salary_band=salary_band,
            top_skills_to_emphasize=top_skill_names,
            sourcing_notes=sourcing_notes,
        )

        patch = {
            "demand_analysis": demand.model_dump(),
            "compensation_analysis": compensation.model_dump(),
            "skills_analysis": skills.model_dump(),
            "hiring_outlook": outlook.model_dump(),
            "insights": [i.model_dump() for i in insights],
            "recommendations": recommendations.model_dump(),
            "analysis_results": {
                "total_unique_postings": n,
                "batches_processed": max(1, len(batches)),
                "outlook": outlook.category,
            },
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "analyze_market",
            deps,
            completed_step="analyze_market",
        )
        return {**patch, **step_patch}

    def generate_market_brief(state: ScoutGraphState) -> dict[str, Any]:
        demand = DemandAnalysis.model_validate(state["demand_analysis"])
        comp = CompensationAnalysis.model_validate(state["compensation_analysis"])
        skills = SkillsAnalysis.model_validate(state["skills_analysis"])
        outlook = HiringOutlook.model_validate(state["hiring_outlook"])
        insights = [InsightItem.model_validate(i) for i in state["insights"]]
        recommendations = Recommendations.model_validate(state["recommendations"])
        warnings = list(state.get("warnings") or [])
        errors = list(state.get("errors") or [])

        role = state.get("role") or ""
        location = state.get("location") or ""
        n = demand.total_unique_postings

        # Deterministic grounded executive summary fallback
        top_skills_str = ", ".join(s.skill for s in skills.top_skills[:3]) or "domain-specific skills"
        comp_str = (
            f"Employer-disclosed annualized compensation shows a median of {comp.currency} {comp.median_salary:,.0f} "
            f"across {comp.salary_records_used} records ({comp.disclosure_rate_pct:.1f}% disclosure)."
            if not comp.insufficient_data and comp.median_salary is not None
            else f"Disclosed salary coverage is limited ({comp.salary_records_used}/{n} postings), so compensation bands remain unverified."
        )
        exec_summary = (
            f"Across {n} unique active postings for {role} in {location}, {demand.unique_employers_count} "
            f"named employers are hiring, with {demand.recency_last_7d} roles posted in the last 7 days. "
            f"{comp_str} Core skills most frequently requested include {top_skills_str}, and the hiring outlook is {outlook.category}."
            if n > 0
            else f"No matching live postings were found for {role} in {location} across {state.get('fetch_attempts', 1)} fetch attempt(s). "
            f"Consider broadening the job title or location scope."
        )

        if deps.llm_service.is_available and n > 0:
            try:
                narrative = deps.llm_service.invoke_structured(
                    BriefNarrative,
                    BRIEF_SYSTEM_PROMPT,
                    json.dumps(
                        {
                            "role": role,
                            "location": location,
                            "total_unique_postings": n,
                            "unique_employers": demand.unique_employers_count,
                            "recency_last_7d": demand.recency_last_7d,
                            "salary_records_used": comp.salary_records_used,
                            "median_salary": comp.median_salary,
                            "currency": comp.currency,
                            "top_skills": [
                                {"skill": s.skill, "count": s.count, "pct": s.percentage}
                                for s in skills.top_skills[:8]
                            ],
                            "hiring_outlook": outlook.model_dump(),
                        }
                    ),
                )
                if narrative.executive_summary.strip():
                    exec_summary = narrative.executive_summary.strip()
                if narrative.sourcing_notes:
                    recommendations.sourcing_notes = narrative.sourcing_notes[:4]
            except LLMServiceError as exc:
                warnings.append(f"Brief narrative LLM failed ({exc}); used deterministic grounded summary.")

        limitations = [
            "Job postings reflect active open demand only and do not measure candidate supply or applicant pool depth.",
            "Skill frequencies rely on terms explicitly written in job titles and API description snippets.",
        ]
        if comp.insufficient_data:
            limitations.append(
                f"Only {comp.salary_records_used} of {n} postings disclosed usable employer-stated salaries."
            )
        if n < deps.settings.min_sufficient_postings:
            limitations.append(
                f"Small sample size ({n} postings) limits statistical stability and lowers confidence."
            )

        batches_processed = int((state.get("analysis_results") or {}).get("batches_processed", 1))
        attempts = int(state.get("fetch_attempts") or 1)
        run_notes = RunNotes(
            request_id=str(state.get("request_id") or ""),
            thread_id=str(state.get("thread_id") or ""),
            original_request=dict(state.get("original_request") or {}),
            clarification_questions=list(state.get("clarification_questions") or []),
            clarification_answers=dict(state.get("clarification_answers") or {}),
            search_plan=dict(state.get("search_plan") or {}),
            search_queries_executed=list(state.get("executed_queries") or []),
            raw_postings_fetched=len(state.get("job_postings") or []),
            unique_postings_analyzed=n,
            fetch_attempts=attempts,
            broadening_retries_used=max(0, attempts - 1),
            batches_processed=batches_processed,
            llm_provider_used=state.get("llm_provider_used"),
            jobs_source_used=str(state.get("jobs_source_used") or "adzuna"),
            assumptions=list(comp.conversion_notes),
            warnings=warnings,
            errors=errors,
            limitations=limitations,
        )

        report = MarketReport(
            report_id=f"rep_{state.get('request_id', '')}",
            thread_id=str(state.get("thread_id") or ""),
            generated_at=datetime.now(timezone.utc).isoformat(),
            role=role,
            location=location,
            currency=comp.currency,
            executive_summary=exec_summary,
            hiring_outlook=outlook,
            demand_analysis=demand,
            compensation_analysis=comp,
            skills_analysis=skills,
            insights=insights,
            recommendations=recommendations,
            run_notes=run_notes,
        )

        patch = {
            "market_brief": report.model_dump(),
            "warnings": warnings,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "generate_market_brief",
            deps,
            completed_step="generate_market_brief",
        )
        return {**patch, **step_patch}

    def validate_output(state: ScoutGraphState) -> dict[str, Any]:
        validated_report = MarketReport.model_validate(state["market_brief"])
        markdown = render_report_markdown(validated_report)
        patch = {
            "market_brief": validated_report.model_dump(),
            "report_markdown": markdown,
        }
        step_patch = _mark_step(
            {**state, **patch},  # type: ignore[arg-type]
            "validate_output",
            deps,
            completed_step="validate_output",
        )
        return {**patch, **step_patch}

    def finalize_report(state: ScoutGraphState) -> dict[str, Any]:
        step_patch = _mark_step(
            state,
            "finalize_report",
            deps,
            status="completed",
            completed_step="finalize_report",
        )
        return step_patch

    return {
        "intake_request": intake_request,
        "check_request_clarity": check_request_clarity,
        "clarify_request": clarify_request,
        "plan_search": plan_search,
        "approve_search_plan": approve_search_plan,
        "fetch_job_postings": fetch_job_postings,
        "deduplicate_postings": deduplicate_postings,
        "check_posting_sufficiency": check_posting_sufficiency,
        "broaden_search": broaden_search,
        "analyze_batch": analyze_batch,
        "analyze_market": analyze_market,
        "generate_market_brief": generate_market_brief,
        "validate_output": validate_output,
        "finalize_report": finalize_report,
    }
