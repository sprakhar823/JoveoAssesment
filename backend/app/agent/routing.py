"""Conditional edge routing functions for the Talent Market Scout StateGraph."""

from __future__ import annotations

from typing import Union

from langgraph.types import Send

from app.agent.state import ScoutGraphState
from app.config import get_settings


def route_after_clarity_check(state: ScoutGraphState) -> str:
    """Route ambiguous requests to human clarification; clear requests directly to planning."""
    if state.get("is_request_clear", False):
        return "plan_search"
    return "clarify_request"


def route_after_plan(state: ScoutGraphState) -> str:
    """Optionally pause for human approval of the search plan before fetching."""
    if state.get("require_plan_approval", False):
        return "approve_search_plan"
    return "fetch_job_postings"


def route_after_sufficiency(
    state: ScoutGraphState,
) -> Union[str, list[Send]]:
    """Route insufficient results to broaden_search (up to max_retries),
    or fan out unique postings into <=200-item batches via LangGraph Send."""
    search_status = state.get("search_status", "sufficient")
    if search_status == "insufficient":
        return "broaden_search"

    unique_postings = state.get("unique_postings") or []
    if not unique_postings:
        return "analyze_market"

    batch_size = min(200, get_settings().analysis_batch_size)
    sends: list[Send] = []
    for idx, start in enumerate(range(0, len(unique_postings), batch_size)):
        chunk = unique_postings[start : start + batch_size]
        sends.append(
            Send(
                "analyze_batch",
                {
                    "batch_index": idx,
                    "batch_postings": chunk,
                },
            )
        )
    return sends
