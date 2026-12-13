"""FastAPI REST endpoints for Talent Market Scout."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, status
from langgraph.types import Command

from app.agent.graph import build_scout_graph, create_checkpointer
from app.agent.state import ScoutGraphState
from app.config import Settings, get_settings
from app.database.db import AnalysisRepository
from app.schemas.auth import AuthResponse, LoginRequest, SignUpRequest, UserProfile
from app.schemas.report import (
    AnalysisHistoryItem,
    AnalysisStatusResponse,
    MarketReport,
    StartAnalysisResponse,
)
from app.schemas.search import HiringRequestInput, ResumeRequest
from app.services.adzuna_service import AdzunaService
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Talent Market Scout"])


class ScoutRunner:
    """Coordinates LangGraph execution, checkpointing, and SQLite run history."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        repo: AnalysisRepository | None = None,
        checkpointer: Any | None = None,
        llm_service: LLMService | None = None,
        adzuna_service: AdzunaService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.repo = repo or AnalysisRepository(self.settings.database_path)
        self.checkpointer = checkpointer or create_checkpointer(
            self.settings.checkpoint_db_path
        )
        self.llm_service = llm_service
        self.adzuna_service = adzuna_service

    def _make_graph(self, thread_id: str) -> Any:
        def on_progress(state: ScoutGraphState) -> None:
            completed = list(state.get("completed_steps") or [])
            attempts = int(state.get("fetch_attempts") or 0)
            self.repo.update_run(
                thread_id,
                status=str(state.get("current_status") or "running"),
                current_step=str(state.get("current_step") or "running"),
                completed_steps=completed,
                fetch_attempts=attempts,
                broadening_retries=max(0, attempts - 1),
                total_postings=int(state.get("total_postings") or 0),
                warnings=list(state.get("warnings") or []),
                errors=list(state.get("errors") or []),
            )

        return build_scout_graph(
            settings=self.settings,
            llm_service=self.llm_service,
            adzuna_service=self.adzuna_service,
            checkpointer=self.checkpointer,
            progress_callback=on_progress,
        )

    @staticmethod
    def _extract_interrupt(graph: Any, config: dict[str, Any], result: dict[str, Any]) -> dict[str, Any] | None:
        raw_intr = result.get("__interrupt__")
        if isinstance(raw_intr, (list, tuple)) and raw_intr:
            first = raw_intr[0]
            val = getattr(first, "value", first)
            if isinstance(val, dict):
                return val

        snapshot = graph.get_state(config)
        tasks = getattr(snapshot, "tasks", None) or []
        for task in tasks:
            interrupts = getattr(task, "interrupts", None) or []
            if interrupts:
                val = getattr(interrupts[0], "value", interrupts[0])
                if isinstance(val, dict):
                    return val
        return None

    def _persist_graph_outcome(
        self,
        *,
        graph: Any,
        thread_id: str,
        config: dict[str, Any],
        result: dict[str, Any],
    ) -> StartAnalysisResponse:
        row = self.repo.get_by_thread_id(thread_id)
        analysis_id = row["analysis_id"] if row else f"ana_{thread_id}"

        intr = self._extract_interrupt(graph, config, result)
        if intr is not None:
            intr_type = intr.get("type", "clarification")
            paused_status = (
                "awaiting_plan_approval"
                if intr_type == "plan_approval"
                else "awaiting_clarification"
            )
            step = (
                "approve_search_plan"
                if intr_type == "plan_approval"
                else "clarify_request"
            )
            snapshot = graph.get_state(config)
            snap_vals = getattr(snapshot, "values", {}) or {}
            completed = list(snap_vals.get("completed_steps") or [])
            warnings = list(snap_vals.get("warnings") or [])
            errors = list(snap_vals.get("errors") or [])

            self.repo.update_run(
                thread_id,
                status=paused_status,
                current_step=step,
                completed_steps=completed,
                interrupt_payload=intr,
                warnings=warnings,
                errors=errors,
            )
            return StartAnalysisResponse(
                analysis_id=analysis_id,
                thread_id=thread_id,
                status=paused_status,
                current_step=step,
                interrupt_payload=intr,
                report_ready=False,
                warnings=warnings,
                errors=errors,
            )

        report_dict = result.get("market_brief")
        markdown = result.get("report_markdown")
        jobs = result.get("unique_postings") or []
        attempts = int(result.get("fetch_attempts") or 0)
        warnings = list(result.get("warnings") or [])
        errors = list(result.get("errors") or [])
        completed = list(result.get("completed_steps") or [])
        outlook_cat = (result.get("hiring_outlook") or {}).get("category")

        self.repo.update_run(
            thread_id,
            status="completed",
            current_step="finalize_report",
            role=result.get("role"),
            location=result.get("location"),
            completed_steps=completed,
            fetch_attempts=attempts,
            broadening_retries=max(0, attempts - 1),
            total_postings=len(jobs),
            hiring_outlook=outlook_cat,
            clear_interrupt=True,
            report=report_dict,
            report_markdown=markdown,
            jobs=jobs,
            warnings=warnings,
            errors=errors,
        )
        return StartAnalysisResponse(
            analysis_id=analysis_id,
            thread_id=thread_id,
            status="completed",
            current_step="finalize_report",
            interrupt_payload=None,
            report_ready=bool(report_dict),
            warnings=warnings,
            errors=errors,
        )

    def run_start_sync(
        self, req: HiringRequestInput, user_id: str | None = None
    ) -> tuple[str, str, dict[str, Any]]:
        request_id = uuid.uuid4().hex[:12]
        thread_id = f"thr_{uuid.uuid4().hex[:16]}"
        analysis_id = f"ana_{request_id}"

        self.repo.create_run(
            analysis_id=analysis_id,
            thread_id=thread_id,
            role=req.role,
            location=req.location,
            request_payload=req.model_dump(),
            status="running",
            current_step="intake_request",
            user_id=user_id,
        )
        initial_state: ScoutGraphState = {
            "request_id": request_id,
            "thread_id": thread_id,
            "original_request": req.model_dump(),
            "role": req.role,
            "location": req.location,
            "seniority": req.seniority,
            "experience": req.experience,
            "employment_type": req.employment_type,
            "work_mode": req.work_mode,
            "currency": req.currency,
            "additional_requirements": req.additional_requirements,
            "require_plan_approval": req.require_plan_approval,
        }
        return analysis_id, thread_id, initial_state  # type: ignore[return-value]

    def execute_start(self, thread_id: str, initial_state: dict[str, Any]) -> StartAnalysisResponse:
        graph = self._make_graph(thread_id)
        config = {"configurable": {"thread_id": thread_id}}
        try:
            result = graph.invoke(initial_state, config=config)
            return self._persist_graph_outcome(
                graph=graph, thread_id=thread_id, config=config, result=result
            )
        except Exception as exc:
            logger.exception("Graph execution failed on start for %s", thread_id)
            self.repo.update_run(
                thread_id,
                status="failed",
                current_step="failed",
                errors=[str(exc)],
            )
            row = self.repo.get_by_thread_id(thread_id)
            return StartAnalysisResponse(
                analysis_id=row["analysis_id"] if row else f"ana_{thread_id}",
                thread_id=thread_id,
                status="failed",
                current_step="failed",
                report_ready=False,
                errors=[str(exc)],
            )

    def execute_resume(self, thread_id: str, resume_req: ResumeRequest) -> StartAnalysisResponse:
        graph = self._make_graph(thread_id)
        config = {"configurable": {"thread_id": thread_id}}
        resume_payload: dict[str, Any]
        if resume_req.resume_type == "plan_approval":
            resume_payload = {
                "approved": resume_req.approved,
                "edited_plan": resume_req.edited_plan.model_dump()
                if resume_req.edited_plan
                else None,
            }
        else:
            resume_payload = {"answers": resume_req.answers}

        self.repo.update_run(
            thread_id,
            status="running",
            current_step="resuming",
            clear_interrupt=True,
        )
        try:
            result = graph.invoke(Command(resume=resume_payload), config=config)
            return self._persist_graph_outcome(
                graph=graph, thread_id=thread_id, config=config, result=result
            )
        except Exception as exc:
            logger.exception("Graph execution failed on resume for %s", thread_id)
            self.repo.update_run(
                thread_id,
                status="failed",
                current_step="failed",
                errors=[str(exc)],
            )
            row = self.repo.get_by_thread_id(thread_id)
            return StartAnalysisResponse(
                analysis_id=row["analysis_id"] if row else f"ana_{thread_id}",
                thread_id=thread_id,
                status="failed",
                current_step="failed",
                report_ready=False,
                errors=[str(exc)],
            )


def _get_runner(request: Request) -> ScoutRunner:
    runner = getattr(request.app.state, "runner", None)
    if runner is None:
        runner = ScoutRunner()
        request.app.state.runner = runner
    return runner


def _extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        return token if token else None
    return None


def _get_optional_user(request: Request, runner: ScoutRunner) -> dict[str, Any] | None:
    token = _extract_bearer_token(request)
    if not token:
        return None
    return runner.repo.get_user_by_token(token)


@router.post("/auth/signup", response_model=AuthResponse)
@router.post("/auth/register", response_model=AuthResponse)
def auth_signup(payload: SignUpRequest, request: Request) -> AuthResponse:
    """Create a new user account and issue a Bearer session token."""
    runner = _get_runner(request)
    try:
        user = runner.repo.create_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            role_title=payload.role_title,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    token = runner.repo.create_session(user["user_id"])
    return AuthResponse(access_token=token, user=UserProfile.model_validate(user))


@router.post("/auth/login", response_model=AuthResponse)
@router.post("/auth/signin", response_model=AuthResponse)
def auth_login(payload: LoginRequest, request: Request) -> AuthResponse:
    """Sign in with email and password and issue a Bearer session token."""
    runner = _get_runner(request)
    user = runner.repo.authenticate_user(
        email=payload.email, password=payload.password
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = runner.repo.create_session(user["user_id"])
    return AuthResponse(access_token=token, user=UserProfile.model_validate(user))


@router.post("/auth/logout")
@router.post("/auth/signout")
def auth_logout(request: Request) -> dict[str, str]:
    """Sign out and revoke the active Bearer session token."""
    runner = _get_runner(request)
    token = _extract_bearer_token(request)
    if token:
        runner.repo.delete_session(token)
    return {"status": "signed_out"}


@router.get("/auth/me", response_model=UserProfile)
def auth_me(request: Request) -> UserProfile:
    """Return the currently authenticated user profile."""
    runner = _get_runner(request)
    user = _get_optional_user(request, runner)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )
    return UserProfile.model_validate(user)


@router.get("/health")
def health_check(request: Request) -> dict[str, Any]:
    """Backend health check with non-secret integration status."""
    runner = _get_runner(request)
    cfg = runner.settings
    return {
        "status": "ok",
        "service": cfg.app_name,
        "version": cfg.app_version,
        "llm_configured": cfg.active_llm_provider is not None,
        "llm_provider": cfg.active_llm_provider,
        "adzuna_configured": cfg.adzuna_configured,
        "jobs_provider": cfg.jobs_provider,
    }


@router.get("/config")
def get_frontend_config(request: Request) -> dict[str, Any]:
    """Return safe, non-secret frontend configuration."""
    runner = _get_runner(request)
    cfg = runner.settings
    return {
        "app_name": cfg.app_name,
        "default_currency": cfg.default_currency,
        "supported_currencies": ["INR", "USD", "GBP", "EUR", "CAD", "AUD", "SGD"],
        "min_sufficient_postings": cfg.min_sufficient_postings,
        "max_broadening_retries": cfg.max_broadening_retries,
        "jobs_provider": cfg.jobs_provider,
        "adzuna_configured": cfg.adzuna_configured,
        "llm_configured": cfg.active_llm_provider is not None,
        "llm_provider": cfg.active_llm_provider or "deterministic_fallback",
    }


@router.get("/analyses", response_model=list[AnalysisHistoryItem])
def list_analyses(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[AnalysisHistoryItem]:
    """List recent Talent Market Scout analysis runs."""
    runner = _get_runner(request)
    user = _get_optional_user(request, runner)
    return runner.repo.list_recent(
        limit=limit, user_id=user["user_id"] if user else None
    )


@router.post("/analysis/start", response_model=StartAnalysisResponse)
async def start_analysis(
    payload: HiringRequestInput,
    request: Request,
    background_tasks: BackgroundTasks,
    background: bool = Query(
        default=False,
        description="Run asynchronously and poll /status for live step progress.",
    ),
) -> StartAnalysisResponse:
    """Start a new LangGraph Talent Market Scout execution."""
    runner = _get_runner(request)
    user = _get_optional_user(request, runner)
    analysis_id, thread_id, initial_state = runner.run_start_sync(
        payload, user_id=user["user_id"] if user else None
    )

    if background:
        background_tasks.add_task(runner.execute_start, thread_id, initial_state)
        return StartAnalysisResponse(
            analysis_id=analysis_id,
            thread_id=thread_id,
            status="running",
            current_step="intake_request",
            report_ready=False,
        )

    return await asyncio.to_thread(runner.execute_start, thread_id, initial_state)


@router.post("/analysis/{thread_id}/resume", response_model=StartAnalysisResponse)
async def resume_analysis(
    thread_id: str,
    payload: ResumeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    background: bool = Query(
        default=False,
        description="Resume asynchronously and poll /status for live step progress.",
    ),
) -> StartAnalysisResponse:
    """Resume a paused LangGraph execution on the same thread using Command(resume=...)."""
    runner = _get_runner(request)
    row = runner.repo.get_by_thread_id(thread_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis thread '{thread_id}' not found.",
        )
    if row["status"] not in {"awaiting_clarification", "awaiting_plan_approval"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Thread '{thread_id}' is not paused (current status: {row['status']}).",
        )

    if background:
        runner.repo.update_run(
            thread_id,
            status="running",
            current_step="resuming",
            clear_interrupt=True,
        )
        background_tasks.add_task(runner.execute_resume, thread_id, payload)
        return StartAnalysisResponse(
            analysis_id=row["analysis_id"],
            thread_id=thread_id,
            status="running",
            current_step="resuming",
            report_ready=False,
        )

    return await asyncio.to_thread(runner.execute_resume, thread_id, payload)


@router.get("/analysis/{thread_id}/status", response_model=AnalysisStatusResponse)
def get_analysis_status(thread_id: str, request: Request) -> AnalysisStatusResponse:
    """Read live execution status, completed steps, and any active interrupt payload."""
    runner = _get_runner(request)
    row = runner.repo.get_by_thread_id(thread_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis thread '{thread_id}' not found.",
        )

    return AnalysisStatusResponse(
        analysis_id=row["analysis_id"],
        thread_id=row["thread_id"],
        status=row["status"],
        current_step=row["current_step"],
        completed_steps=row["completed_steps"],
        fetch_attempts=row["fetch_attempts"],
        broadening_retries=row["broadening_retries"],
        total_postings=row["total_postings"],
        interrupt_payload=row["interrupt_payload"],
        report_ready=row["report"] is not None,
        warnings=row["warnings"],
        errors=row["errors"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("/analysis/{thread_id}/report")
def get_analysis_report(thread_id: str, request: Request) -> dict[str, Any]:
    """Retrieve the completed, Pydantic-validated JSON and Markdown market report."""
    runner = _get_runner(request)
    row = runner.repo.get_by_thread_id(thread_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis thread '{thread_id}' not found.",
        )
    if row["report"] is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Report is not ready yet (status: {row['status']}).",
        )

    validated = MarketReport.model_validate(row["report"])
    return {
        "analysis_id": row["analysis_id"],
        "thread_id": row["thread_id"],
        "report": validated.model_dump(),
        "markdown": row["report_markdown"] or "",
    }


@router.get("/analysis/{thread_id}/jobs")
def get_analysis_jobs(
    thread_id: str,
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Retrieve deduplicated collected job postings for a run."""
    runner = _get_runner(request)
    row = runner.repo.get_by_thread_id(thread_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis thread '{thread_id}' not found.",
        )
    all_jobs = row["jobs"] or []
    sliced = all_jobs[offset : offset + limit]
    return {
        "thread_id": thread_id,
        "total": len(all_jobs),
        "limit": limit,
        "offset": offset,
        "jobs": sliced,
    }
