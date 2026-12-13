# Talent Market Scout — Architecture & Graph Design

## 1. System Architecture

Talent Market Scout separates orchestration, external API integration, statistical market analysis, persistence, and visualization into distinct layers:

1. **Frontend (`frontend/`)**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts SaaS dashboard. Communicates strictly over REST with FastAPI (`/api/*`) and never receives API credentials.
2. **API & Persistence (`backend/app/api/`, `backend/app/database/`)**: FastAPI server with Pydantic request/response contracts, background task execution for live UI progress polling, synchronous mode for API clients, and SQLite persistence (`scout_history.db`) for run history, reports, and collected job postings.
3. **LangGraph Agent (`backend/app/agent/`)**: Compiled `StateGraph` (`ScoutGraphState`) backed by a LangGraph checkpointer (`SqliteSaver` with `MemorySaver` fallback) supporting true `interrupt()` / `Command(resume=...)` pause-and-resume on the same `thread_id` and `Send()` parallel batching for >200 postings.
4. **Services (`backend/app/services/`)**:
   - `adzuna_service.py`: Official Adzuna Jobs API HTTPX client with pagination, timeout handling, 429 backoff, normalization, and a LangChain `@tool` wrapper (`search_adzuna_jobs`) bound to the LLM.
   - `llm_service.py`: Modular LLM provider adapter supporting Gemini (preferred when configured), OpenAI, and Anthropic, using Pydantic structured output (`with_structured_output`) and tool binding (`bind_tools`).
5. **Analysis Engine (`backend/app/analysis/`)**: Deterministic Python computation for demand/recency (`demand.py`), salary period/currency normalization and quartiles (`compensation.py`), alias-canonicalized single-count-per-posting skill frequency (`skills.py`), and thresholded confidence & hiring outlook classification (`confidence.py`).

## 2. LangGraph StateGraph Topology

```text
START
  │
  ▼
intake_request
  │
  ▼
check_request_clarity
  ├── (ambiguous) ──► clarify_request [interrupt()] ──(Command(resume=...))──┐
  │                                                                         │
  └── (clear) ──────────────────────────────────────────────────────────────┤
                                                                            ▼
                                                                       plan_search
                                                                            │
                  ┌── (require_plan_approval=True) ──► approve_search_plan [interrupt()]
                  │                                                         │
                  └── (default) ────────────────────────────────────────────┤
                                                                            ▼
                                                                   fetch_job_postings
                                                                            │
                                                                            ▼
                                                                  deduplicate_postings
                                                                            │
                                                                            ▼
                                                               check_posting_sufficiency
                                                                 │         │
                  ┌── (insufficient & retries < 2) ──────────────┘         │ (sufficient or retries == 2)
                  ▼                                                        ▼
            broaden_search ──► fetch_job_postings             [Send("analyze_batch", chunk<=200)]
                                                                           │
                                                                           ▼
                                                                    analyze_market
                                                                           │
                                                                           ▼
                                                                 generate_market_brief
                                                                           │
                                                                           ▼
                                                                    validate_output
                                                                           │
                                                                           ▼
                                                                    finalize_report
                                                                           │
                                                                          END
```

## 3. Confidence Scoring Thresholds

| Level | Sample Size (`n`) | Evidence Coverage | Batch Consistency |
|---|---|---|---|
| **High** | `n >= 30` | `>= 60%` | `>= 0.75` Jaccard overlap |
| **Medium** | `n >= 10` | `>= 25%` | Any |
| **Low** | `n < 10` or coverage `< 25%` | `< 25%` | Any |

For compensation, fewer than 3 employer-disclosed salary records (`salary_is_predicted=False`) always sets `insufficient_data=True` and caps confidence at `Low`.

## 4. Deduplication Priority

1. `source::job_id`
2. Normalized URL (lowercase host without `www.`, stripped `utm_*` / tracking query parameters and trailing slashes)
3. Normalized `company` (legal suffixes like `Pvt. Ltd.`, `Inc.`, `LLC` removed) + normalized `title` + normalized `location`

When duplicates collide, the record with higher field completeness (company, description length, non-predicted salary) is retained.
