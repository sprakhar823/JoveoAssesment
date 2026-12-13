import { GitBranch, Layers, ShieldCheck } from "lucide-react";

const NODES = [
  { id: "01", name: "intake_request", desc: "Normalizes request & sets max_retries = 2." },
  { id: "02", name: "check_request_clarity", desc: "Detects generic roles or broad regions." },
  { id: "03", name: "clarify_request", desc: "Pauses via LangGraph interrupt(); resumes on same thread_id." },
  { id: "04", name: "plan_search", desc: "Structured SearchPlan with close title variants." },
  { id: "05", name: "approve_search_plan", desc: "Optional HITL plan review checkpoint." },
  { id: "06", name: "fetch_job_postings", desc: "Binds search_adzuna_jobs @tool and queries Adzuna API." },
  { id: "07", name: "deduplicate_postings", desc: "Deduplicates by ID -> URL -> Company+Title+Location." },
  { id: "08", name: "check_posting_sufficiency", desc: "Routes sparse results to broadening (<=2 retries)." },
  { id: "09", name: "broaden_search", desc: "Expands titles/keywords then relaxes filters." },
  { id: "10", name: "analyze_batch", desc: "Parallel <=200 posting batches via LangGraph Send()." },
  { id: "11", name: "analyze_market", desc: "Computes demand, normalized pay, skills, outlook." },
  { id: "12", name: "generate_market_brief", desc: "Synthesizes narrative strictly from verified metrics." },
  { id: "13", name: "validate_output", desc: "Validates MarketReport schema & renders Markdown." },
  { id: "14", name: "finalize_report", desc: "Commits final brief & audit trail to SQLite." },
];

export function ArchitectureView() {
  return (
    <div className="space-y-6">
      <div className="editorial-card rounded-lg p-6 sm:p-8">
        <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
          SYSTEM TOPOLOGY
        </span>
        <h2 className="font-display text-3xl text-[var(--ink-primary)] mt-1">
          LangGraph StateGraph &amp; Scoring Methodology
        </h2>
        <p className="text-sm text-[var(--ink-secondary)] mt-1">
          14-node typed workflow with SQLite checkpointing, human-in-the-loop pause/resume, and deterministic quantitative analysis.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 mt-6">
          {NODES.map((node) => (
            <div
              key={node.id}
              className="editorial-subsurface rounded-md p-4 space-y-1.5"
            >
              <div className="flex items-center justify-between font-mono text-[10px] text-[var(--accent-copper)]">
                <span>NODE {node.id}</span>
                <GitBranch className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
              </div>
              <div className="font-mono text-xs font-semibold text-[var(--ink-primary)]">
                {node.name}
              </div>
              <p className="text-xs text-[var(--ink-secondary)] leading-relaxed">
                {node.desc}
              </p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="editorial-card rounded-lg p-6">
          <div className="flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)]">
            <ShieldCheck className="h-4 w-4 text-[var(--accent-forest)]" />
            Confidence Scoring Thresholds
          </div>
          <ul className="mt-4 space-y-2.5 text-xs text-[var(--ink-secondary)]">
            <li>
              <strong className="text-[var(--ink-primary)]">High:</strong> Sample &ge; 30 postings, &ge; 60% evidence coverage, and &ge; 0.75 batch consistency.
            </li>
            <li>
              <strong className="text-[var(--ink-primary)]">Medium:</strong> Sample &ge; 10 postings and &ge; 25% evidence coverage.
            </li>
            <li>
              <strong className="text-[var(--ink-primary)]">Low:</strong> Below 10 records or &lt; 25% coverage (or &lt; 3 disclosed salaries).
            </li>
          </ul>
        </div>

        <div className="obsidian-card rounded-lg p-6">
          <div className="flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-wider text-[#FCF9F2]">
            <Layers className="h-4 w-4 text-[#E07A55]" />
            Zero-Fabrication Guardrails
          </div>
          <ul className="mt-4 space-y-2.5 text-xs text-[#C8CFCB]">
            <li>API-predicted salaries (`salary_is_predicted=1`) are excluded from employer-disclosed medians.</li>
            <li>Each canonical skill is counted at most once per posting with alias merging (`postgres` &rarr; `PostgreSQL`).</li>
            <li>Hiring outlook explicitly discloses that job feeds do not measure candidate supply.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
