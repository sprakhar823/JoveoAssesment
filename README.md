# Talent Market Scout Agent

An AI-powered Talent Market Intelligence system built with **LangGraph**, **FastAPI**, **React + TypeScript + Tailwind CSS + Recharts**, and the **official Adzuna Jobs API**. Given a hiring request (such as *"Find Data Analysts in Bangalore with 2–4 years of experience"*), the agent clarifies ambiguous inputs via LangGraph human-in-the-loop checkpoints, plans structured searches, fetches and deduplicates live job postings, computes evidence-backed demand, compensation, and skills analytics, and produces Pydantic-validated JSON and Markdown briefs.

---

## 1. Architecture & LangGraph Workflow

See [`docs/architecture.md`](docs/architecture.md) for the full diagram and confidence thresholds.

### Graph Nodes
1. `intake_request` — Normalizes request fields, sets `max_retries = 2`, initializes audit state.
2. `check_request_clarity` — Evaluates role/location/scope specificity using deterministic guardrails + optional LLM structured output (`ClarityAssessment`).
3. `clarify_request` — Calls LangGraph `interrupt()` with 1–3 targeted questions when ambiguous; resumes on the same `thread_id` via `Command(resume=...)`.
4. `plan_search` — Produces a structured `SearchPlan` (primary title, closely related variants, keywords, country/scope, and initial queries).
5. `approve_search_plan` — Optional second HITL `interrupt()` allowing the user to inspect or edit the `SearchPlan` before querying live APIs.
6. `fetch_job_postings` — Binds `search_adzuna_jobs` (`@tool`) to the active LLM via `bind_tools()` when configured and executes paginated Adzuna searches without repeating executed queries.
7. `deduplicate_postings` — Removes duplicates by priority: (1) `source::job_id`, (2) normalized URL, (3) normalized `company + title + location`.
8. `check_posting_sufficiency` — Routes insufficient counts (`< MIN_SUFFICIENT_POSTINGS`) to broadening up to a strict limit of 2 retries.
9. `broaden_search` — Retry 1 expands to alternative titles/keywords; Retry 2 relaxes optional filters and broadens city to metro/state/country.
10. `analyze_batch` — Executed via LangGraph `Send()` in batches of at most 200 postings for scalable skill extraction.
11. `analyze_market` — Merges batches and computes demand/recency (`demand.py`), normalized annual compensation (`compensation.py`), single-count-per-posting skills (`skills.py`), confidence levels, and hiring outlook (`confidence.py`).
12. `generate_market_brief` — Synthesizes the executive summary and sourcing notes strictly from verified metrics and builds the `MarketReport` model.
13. `validate_output` — Enforces `MarketReport.model_validate(...)` and renders deterministic Markdown.
14. `finalize_report` — Marks execution `completed` and persists final artifacts.

---

## 2. Typed Graph State Schema

Defined in [`backend/app/agent/state.py`](backend/app/agent/state.py) (`ScoutGraphState`):
- **Request & Control:** `request_id`, `thread_id`, `original_request`, `role`, `location`, `seniority`, `experience`, `employment_type`, `work_mode`, `currency`, `additional_requirements`, `require_plan_approval`.
- **HITL Clarification:** `is_request_clear`, `clarity_reasons`, `clarification_questions`, `clarification_answers`.
- **Search & Fetch Tracking:** `search_plan`, `search_queries`, `executed_queries`, `job_postings`, `unique_postings`, `duplicates_removed`, `total_postings`, `fetch_attempts`, `max_retries`, `search_status`.
- **Analysis & Report:** `batch_analyses` (annotated with `operator.add` for `Send()`), `analysis_results`, `demand_analysis`, `compensation_analysis`, `skills_analysis`, `hiring_outlook`, `insights`, `recommendations`, `market_brief`, `report_markdown`.
- **Observability:** `llm_provider_used`, `jobs_source_used`, `errors`, `warnings`, `run_notes`, `current_status`, `current_step`, `completed_steps`.

---

## 3. Human-in-the-Loop Implementation

- **Checkpointer:** `SqliteSaver` (`backend/data/langgraph_checkpoints.db`) via `langgraph-checkpoint-sqlite` with `MemorySaver` fallback (`create_checkpointer`). Using `SqliteSaver` ensures paused threads survive backend restarts.
- **Pause:** `clarify_request` calls `interrupt({"type": "clarification", "questions": ...})`.
- **Resume:** `POST /api/analysis/{thread_id}/resume` invokes `graph.invoke(Command(resume=...), config={"configurable": {"thread_id": thread_id}})`, continuing from the exact checkpointed node on the **same thread** without restarting from `START`.

---

## 4. Environment Setup & Configuration

Copy `.env.example` to `.env` at the repository root and configure your keys:

```powershell
Copy-Item .env.example .env
```

Required / supported variables:
- `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`: Official Adzuna Jobs API credentials.
- `GOOGLE_API_KEY` (preferred) or `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`: LLM provider credentials (`LLM_PROVIDER=auto` prefers Gemini when configured).
- `JOBS_PROVIDER=adzuna` (default; `arbeitnow` supported as an explicitly configured alternative).

---

## 5. Installation & Startup Commands

### Backend (FastAPI + LangGraph)
```powershell
# Using the existing uv-managed Python 3.12 virtualenv:
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
*(Or create a fresh venv with Python 3.11+: `python -m venv backend\.venv`, `backend\.venv\Scripts\pip install -r backend\requirements.txt`)*

### Frontend (React + Vite + TypeScript)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## 6. Running Tests

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Frontend production build check:
```powershell
cd frontend
npm run build
```

---

## 7. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/analysis/start` | Start a new LangGraph scouting run (`?background=true` for async UI polling) |
| `POST` | `/api/analysis/{thread_id}/resume` | Resume a paused thread with `Command(resume=...)` |
| `GET` | `/api/analysis/{thread_id}/status` | Read live node progress, warnings, errors, and interrupt payload |
| `GET` | `/api/analysis/{thread_id}/report` | Retrieve validated JSON `MarketReport` and Markdown brief |
| `GET` | `/api/analysis/{thread_id}/jobs` | Retrieve paginated deduplicated postings |
| `GET` | `/api/analyses` | List recent analysis runs from SQLite |
| `GET` | `/api/health` | Service health and integration status (non-secret) |
| `GET` | `/api/config` | Safe frontend configuration (no API keys exposed) |

### Example Request (`POST /api/analysis/start`)
```json
{
  "role": "Data Analyst",
  "location": "Bangalore",
  "experience": "2-4 years",
  "employment_type": "Full-time",
  "work_mode": "hybrid",
  "currency": "INR",
  "additional_requirements": "SQL, Python, BI dashboards",
  "require_plan_approval": false
}
```

---

## 8. Known Limitations

- **Demand-side only:** Public job feeds measure open demand, not active candidate supply or applicant response rates; all hiring outlook labels explicitly include this caveat.
- **Salary disclosure sparsity:** Many postings omit salaries or provide Adzuna-predicted values (`salary_is_predicted=1`). Predicted values are excluded from employer-disclosed statistics, and `< 3` disclosed records yields `Insufficient Data`.
- **Static FX assumption:** Cross-currency comparisons use a documented reference rate table rather than a live FX feed.
- **API snippet truncation:** Adzuna search descriptions may be truncated snippets, which can undercount skills mentioned only in the full external posting.
