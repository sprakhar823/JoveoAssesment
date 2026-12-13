"""End-to-end LangGraph workflow tests: HITL interrupt/resume, broadening, batching, and tool calling."""

from __future__ import annotations

from typing import Any

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agent.graph import build_scout_graph
from app.config import Settings
from app.schemas.report import MarketReport
from app.services.adzuna_service import get_jobs_tools, set_tool_adzuna_service
from app.services.llm_service import LLMService
from tests.conftest import FakeAdzunaService, make_posting


def _base_state(role: str, location: str, thread_id: str, **extra: Any) -> dict[str, Any]:
    return {
        "request_id": f"req_{thread_id}",
        "thread_id": thread_id,
        "role": role,
        "location": location,
        "work_mode": "any",
        "currency": "INR",
        "require_plan_approval": False,
        **extra,
    }


def test_clear_request_skips_clarification(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    postings = [make_posting(i) for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=MemorySaver(),
    )

    config = {"configurable": {"thread_id": "thr_clear_1"}}
    result = graph.invoke(
        _base_state("Data Analyst", "Bangalore", "thr_clear_1", experience="2-4 years"),
        config=config,
    )

    assert "__interrupt__" not in result
    assert result["is_request_clear"] is True
    assert "clarify_request" not in result["completed_steps"]
    assert result["current_status"] == "completed"
    report = MarketReport.model_validate(result["market_brief"])
    assert report.demand_analysis.total_unique_postings == 6


def test_ambiguous_request_interrupts_and_resumes_same_thread(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    postings = [make_posting(i, title="Backend Software Engineer", location="Austin, TX") for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    checkpointer = MemorySaver()
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=checkpointer,
    )

    config = {"configurable": {"thread_id": "thr_ambig_1"}}
    first_result = graph.invoke(
        _base_state("Engineer", "Texas", "thr_ambig_1"),
        config=config,
    )

    assert "__interrupt__" in first_result
    intr_val = first_result["__interrupt__"][0].value
    assert intr_val["type"] == "clarification"
    assert 1 <= len(intr_val["questions"]) <= 3

    # Verify checkpointer recorded the paused state on the same thread
    snapshot = graph.get_state(config)
    assert snapshot.values["thread_id"] == "thr_ambig_1"
    assert "clarify_request" in snapshot.next

    # Resume same thread with Command(resume=...)
    resumed = graph.invoke(
        Command(
            resume={
                "answers": {
                    "role_specialization": "Backend Software Engineer",
                    "location_scope": "Austin, TX",
                    "experience_level": "3-5 years",
                }
            }
        ),
        config=config,
    )

    assert "__interrupt__" not in resumed
    assert resumed["current_status"] == "completed"
    assert resumed["role"] == "Backend Software Engineer"
    assert resumed["location"] == "Austin, TX"
    assert resumed["clarification_answers"]["role_specialization"] == "Backend Software Engineer"
    report = MarketReport.model_validate(resumed["market_brief"])
    assert report.run_notes.thread_id == "thr_ambig_1"
    assert len(report.run_notes.clarification_questions) >= 1


def test_insufficient_results_trigger_broadening_and_respect_max_two_retries(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    # min_sufficient_postings = 5; return only 1 posting per fetch call so it retries twice then stops
    fake_adzuna = FakeAdzunaService(
        test_settings,
        [
            [make_posting(1)],
            [make_posting(2)],
            [make_posting(3)],
            [make_posting(4)],  # Should NEVER reach a 4th fetch attempt
        ],
    )
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=MemorySaver(),
    )

    config = {"configurable": {"thread_id": "thr_retry_1"}}
    result = graph.invoke(
        _base_state("Data Analyst", "Bangalore", "thr_retry_1", experience="2-4 years"),
        config=config,
    )

    # 1 initial fetch + max 2 broadening retries = 3 fetch attempts
    assert result["fetch_attempts"] == 3
    assert result["search_status"] == "exhausted"
    assert result["current_status"] == "completed"
    assert any("broadening retries" in w.lower() for w in result["warnings"])
    assert result["market_brief"]["run_notes"]["broadening_retries_used"] == 2


def test_zero_result_search_does_not_crash(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    fake_adzuna = FakeAdzunaService(test_settings, [[], [], []])
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=MemorySaver(),
    )

    config = {"configurable": {"thread_id": "thr_zero_1"}}
    result = graph.invoke(
        _base_state("Quantum Underwater Basket Weaver", "Bangalore", "thr_zero_1", experience="2 years"),
        config=config,
    )

    assert result["current_status"] == "completed"
    report = MarketReport.model_validate(result["market_brief"])
    assert report.demand_analysis.total_unique_postings == 0
    assert report.compensation_analysis.insufficient_data is True


def test_more_than_200_postings_batched_via_send(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    postings = [make_posting(i, company=f"Corp {i}") for i in range(235)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=MemorySaver(),
    )

    config = {"configurable": {"thread_id": "thr_batch_1"}}
    result = graph.invoke(
        _base_state("Data Analyst", "Bangalore", "thr_batch_1", experience="2-4 years"),
        config=config,
    )

    assert result["current_status"] == "completed"
    assert len(result["batch_analyses"]) == 2  # 200 + 35
    assert result["market_brief"]["run_notes"]["batches_processed"] == 2
    assert result["market_brief"]["demand_analysis"]["total_unique_postings"] == 235


def test_langchain_tool_binding_and_tool_calling_verified(
    test_settings: Settings,
) -> None:
    postings = [make_posting(i) for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    set_tool_adzuna_service(fake_adzuna)

    class ToolCallingFakeChat(FakeListChatModel):
        def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
            assert any(getattr(t, "name", "") == "search_adzuna_jobs" for t in tools)
            return self

        def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> AIMessage:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_adzuna_jobs",
                        "args": {"what": "Data Analyst", "where": "Bangalore", "country": "in"},
                        "id": "call_1",
                        "type": "tool_call",
                    }
                ],
            )

    llm_svc = LLMService(
        settings=test_settings,
        chat_model=ToolCallingFakeChat(responses=["ok"]),
        provider_label="fake_tool_model",
    )
    msg = llm_svc.invoke_with_tools(get_jobs_tools(), "sys", "search")
    assert len(msg.tool_calls) == 1
    assert msg.tool_calls[0]["name"] == "search_adzuna_jobs"

    tool_result = get_jobs_tools()[0].invoke(msg.tool_calls[0]["args"])
    assert len(tool_result["postings"]) == 6
    set_tool_adzuna_service(None)


def test_optional_search_plan_approval_checkpoint(
    test_settings: Settings, no_llm_service: LLMService
) -> None:
    postings = [make_posting(i, title="Analytics Engineer") for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])
    graph = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=MemorySaver(),
    )

    config = {"configurable": {"thread_id": "thr_plan_approve_1"}}
    paused = graph.invoke(
        _base_state(
            "Data Analyst",
            "Bangalore",
            "thr_plan_approve_1",
            experience="2-4 years",
            require_plan_approval=True,
        ),
        config=config,
    )

    assert "__interrupt__" in paused
    intr = paused["__interrupt__"][0].value
    assert intr["type"] == "plan_approval"
    edited_plan = dict(intr["search_plan"])
    edited_plan["primary_title"] = "Analytics Engineer"

    resumed = graph.invoke(
        Command(resume={"approved": True, "edited_plan": edited_plan}),
        config=config,
    )
    assert "__interrupt__" not in resumed
    assert resumed["current_status"] == "completed"
    assert resumed["search_plan"]["primary_title"] == "Analytics Engineer"


def test_sqlite_checkpointer_persists_paused_thread(
    tmp_path: Any, test_settings: Settings, no_llm_service: LLMService
) -> None:
    from app.agent.graph import create_checkpointer

    ckpt_path = str(tmp_path / "langgraph_ckpt.db")
    postings = [make_posting(i, title="Cloud Engineer", location="Dallas, TX") for i in range(6)]
    fake_adzuna = FakeAdzunaService(test_settings, [postings])

    graph1 = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=create_checkpointer(ckpt_path),
    )
    config = {"configurable": {"thread_id": "thr_sqlite_1"}}
    paused = graph1.invoke(_base_state("Engineer", "Texas", "thr_sqlite_1"), config=config)
    assert "__interrupt__" in paused

    # Rebuild graph against same SQLite checkpoint DB and resume same thread
    graph2 = build_scout_graph(
        settings=test_settings,
        llm_service=no_llm_service,
        adzuna_service=fake_adzuna,
        checkpointer=create_checkpointer(ckpt_path),
    )
    resumed = graph2.invoke(
        Command(
            resume={
                "answers": {
                    "role_specialization": "Cloud Engineer",
                    "location_scope": "Dallas, TX",
                    "experience_level": "3-5 years",
                }
            }
        ),
        config=config,
    )
    assert resumed["current_status"] == "completed"
    assert resumed["role"] == "Cloud Engineer"


