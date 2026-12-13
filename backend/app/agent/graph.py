"""LangGraph StateGraph compilation and checkpointer management."""

from __future__ import annotations

import logging
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent.nodes import AgentDependencies, build_nodes
from app.agent.routing import (
    route_after_clarity_check,
    route_after_plan,
    route_after_sufficiency,
)
from app.agent.state import ScoutGraphState
from app.config import Settings, get_settings
from app.services.adzuna_service import AdzunaService
from app.services.llm_service import LLMService

try:
    from langgraph.checkpoint.sqlite import SqliteSaver
except ImportError:  # pragma: no cover
    SqliteSaver = None  # type: ignore[assignment]


logger = logging.getLogger(__name__)


def create_checkpointer(
    checkpoint_db_path: str | None = None,
    *,
    use_memory: bool = False,
) -> Any:
    """Create a SQLite-backed LangGraph checkpointer (or MemorySaver fallback)."""
    if use_memory or SqliteSaver is None or not checkpoint_db_path:
        return MemorySaver()

    resolved_path = checkpoint_db_path
    if resolved_path != ":memory:":
        try:
            Path(resolved_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(resolved_path, check_same_thread=False)
            return SqliteSaver(conn)
        except (PermissionError, OSError, sqlite3.Error) as exc:
            fallback = (
                Path(tempfile.gettempdir())
                / "talent_market_scout"
                / Path(resolved_path).name
            )
            try:
                fallback.parent.mkdir(parents=True, exist_ok=True)
                logger.warning(
                    "Checkpoint DB path '%s' is not writable (%s); falling back to '%s'.",
                    resolved_path,
                    exc,
                    fallback,
                )
                conn = sqlite3.connect(str(fallback), check_same_thread=False)
                return SqliteSaver(conn)
            except (PermissionError, OSError, sqlite3.Error) as inner_exc:
                logger.warning(
                    "SQLite checkpointer unavailable (%s); using MemorySaver.",
                    inner_exc,
                )
                return MemorySaver()

    conn = sqlite3.connect(resolved_path, check_same_thread=False)
    return SqliteSaver(conn)


def build_scout_graph(
    *,
    settings: Settings | None = None,
    llm_service: LLMService | None = None,
    adzuna_service: AdzunaService | None = None,
    checkpointer: Any | None = None,
    progress_callback: Any | None = None,
) -> Any:
    """Build and compile the complete Talent Market Scout LangGraph StateGraph."""
    cfg = settings or get_settings()
    llm = llm_service or LLMService(cfg)
    adzuna = adzuna_service or AdzunaService(cfg)
    deps = AgentDependencies(
        settings=cfg,
        llm_service=llm,
        adzuna_service=adzuna,
        progress_callback=progress_callback,
    )

    nodes = build_nodes(deps)
    builder = StateGraph(ScoutGraphState)

    for node_name, node_fn in nodes.items():
        builder.add_node(node_name, node_fn)

    builder.add_edge(START, "intake_request")
    builder.add_edge("intake_request", "check_request_clarity")

    builder.add_conditional_edges(
        "check_request_clarity",
        route_after_clarity_check,
        {
            "clarify_request": "clarify_request",
            "plan_search": "plan_search",
        },
    )
    builder.add_edge("clarify_request", "plan_search")

    builder.add_conditional_edges(
        "plan_search",
        route_after_plan,
        {
            "approve_search_plan": "approve_search_plan",
            "fetch_job_postings": "fetch_job_postings",
        },
    )
    builder.add_edge("approve_search_plan", "fetch_job_postings")

    builder.add_edge("fetch_job_postings", "deduplicate_postings")
    builder.add_edge("deduplicate_postings", "check_posting_sufficiency")

    builder.add_conditional_edges(
        "check_posting_sufficiency",
        route_after_sufficiency,
        ["broaden_search", "analyze_batch", "analyze_market"],
    )
    builder.add_edge("broaden_search", "fetch_job_postings")
    builder.add_edge("analyze_batch", "analyze_market")

    builder.add_edge("analyze_market", "generate_market_brief")
    builder.add_edge("generate_market_brief", "validate_output")
    builder.add_edge("validate_output", "finalize_report")
    builder.add_edge("finalize_report", END)

    active_checkpointer = checkpointer or create_checkpointer(cfg.checkpoint_db_path)
    return builder.compile(checkpointer=active_checkpointer)
