# Talent Market Scout — Engineering Write-Up

## 1. Architecture & Graph/State Design

Talent Market Scout is implemented as a deterministic-core, LLM-assisted **LangGraph `StateGraph`** backed by FastAPI, SQLite persistence, and a React + TypeScript analytics dashboard.

The workflow is governed by a documented `TypedDict` schema (`ScoutGraphState` in `backend/app/agent/state.py`) paired with strict Pydantic contracts for search planning (`SearchPlan`), normalized jobs (`JobPosting`), and validated output (`MarketReport`). Key design choices:

- **Separation of Retrieval, Math, and Synthesis:** The LLM handles ambiguity reasoning, search-variant planning, tool-bound query dispatch (`search_adzuna_jobs` via `bind_tools`), and concise executive narrative synthesis. All quantitative metrics—deduplication, demand recency, period/currency-normalized salary quartiles, single-count-per-posting skill frequencies, and confidence thresholds—are computed deterministically in Python (`backend/app/analysis/`) so the LLM never fabricates counts or salaries.
- **Bounded Retry & Batching Topology:** `check_posting_sufficiency` enforces an initial fetch plus at most two broadening retries (`max_retries = 2`), tracking `executed_queries` signatures to avoid duplicate API calls. Once fetching finishes, `route_after_sufficiency` uses LangGraph's `Send()` API to fan out `unique_postings` in chunks of at most 200 records to `analyze_batch` nodes, accumulating results via `operator.add` before merging in `analyze_market`.

## 2. Human-in-the-Loop Pause & Same-Thread Resumption

Human-in-the-loop clarification is implemented with LangGraph's native checkpointing primitives rather than frontend-only state:

1. **Detection (`check_request_clarity`):** Evaluates whether the role, location, and scope are specific enough to avoid noisy searches (e.g., `"Engineer, Texas"` flags a generic single-word role, state-wide geography, and missing experience).
2. **Pause (`clarify_request`):** Invokes `langgraph.types.interrupt(...)` with 1–3 targeted `ClarificationQuestion` objects. LangGraph persists the full graph snapshot to `SqliteSaver` (`backend/data/langgraph_checkpoints.db`) keyed by a stable `thread_id`, and the API returns `status="awaiting_clarification"`.
3. **Same-Thread Resume (`POST /api/analysis/{thread_id}/resume`):** The frontend renders the questions and submits the user's answers, which triggers `graph.invoke(Command(resume={"answers": ...}), config={"configurable": {"thread_id": thread_id}})`. Execution resumes directly inside `clarify_request`, merges the clarifications into state, and proceeds to `plan_search` without restarting from `START`. An optional second `interrupt()` in `approve_search_plan` supports pre-fetch search plan review.

## 3. Failure Modes & Honest Limitations

- **Candidate Supply Blind Spot:** Job-posting APIs measure open employer demand only. The `HiringOutlook` classifier (`Favourable` / `Competitive` / `Hard to fill`) relies on posting volume, employer breadth, 7-day recency, skill density, and salary spread, and explicitly discloses that applicant supply is unmeasured.
- **Salary Sparsity & Predicted Values:** Adzuna often omits employer-stated pay or returns `salary_is_predicted="1"`. Predicted and invalid records are excluded and counted transparently; fewer than 3 disclosed records marks compensation as `Insufficient Data` with `Low` confidence.
- **Description Truncation & Rate Limits:** Adzuna snippets can omit skills listed on the full ATS page, and HTTP 429/401/timeout failures degrade gracefully into explicit warnings/errors without fabricating data.

## 4. What Could Be Built Next

- **Full-JD Enrichment & Live FX:** Follow canonical `redirect_url` links (with polite rate limiting) or integrate an ATS feed to recover complete job descriptions, and query a live daily FX endpoint for multi-currency normalization.
- **Seniority-Aware Compensation Filtering:** Use LLM classification per posting to separate junior vs. staff salary clusters when search results span wide seniority bands.
- **Streaming SSE Progress:** Replace 650ms status polling with FastAPI Server-Sent Events streaming LangGraph node transitions in real time.
