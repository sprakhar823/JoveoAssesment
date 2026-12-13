import { CheckCircle2, Circle, Loader2, PauseCircle, RefreshCw } from "lucide-react";
import type { AnalysisStatus } from "../types/scout";

interface ProgressTrackerProps {
  status: AnalysisStatus;
}

const WORKFLOW_STAGES: {
  key: string;
  label: string;
  nodes: string[];
}[] = [
  {
    key: "understanding",
    label: "Understanding the request",
    nodes: ["intake_request", "check_request_clarity", "clarify_request"],
  },
  {
    key: "planning",
    label: "Planning the search",
    nodes: ["plan_search", "approve_search_plan"],
  },
  {
    key: "fetching",
    label: "Fetching jobs",
    nodes: ["fetch_job_postings", "broaden_search"],
  },
  {
    key: "dedup",
    label: "Removing duplicates",
    nodes: ["deduplicate_postings", "check_posting_sufficiency"],
  },
  {
    key: "analyzing",
    label: "Analyzing the market",
    nodes: ["analyze_batch", "analyze_market"],
  },
  {
    key: "generating",
    label: "Generating the report",
    nodes: ["generate_market_brief", "validate_output", "finalize_report"],
  },
];

export function ProgressTracker({ status }: ProgressTrackerProps) {
  const completedSet = new Set(status.completed_steps || []);
  const isPaused =
    status.status === "awaiting_clarification" ||
    status.status === "awaiting_plan_approval";

  return (
    <div className="editorial-card rounded-lg p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border-hairline)]">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--ink-secondary)]">
              LANGGRAPH EXECUTION TELEMETRY
            </span>
            <span className="font-mono text-[11px] px-2 py-0.5 rounded-sm bg-[var(--bg-surface-alt)] border border-[var(--border-strong)] text-[var(--ink-primary)]">
              thread: {status.thread_id}
            </span>
          </div>
          <p className="text-xs text-[var(--ink-secondary)] mt-1">
            Current node:{" "}
            <span className="font-mono font-medium text-[var(--ink-primary)]">
              {status.current_step}
            </span>
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono">
          {status.broadening_retries > 0 && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-[var(--accent-copper-soft)] border border-[var(--accent-copper)]/40 text-[var(--accent-copper)]">
              <RefreshCw className="h-3 w-3" />
              RETRY {status.broadening_retries}/2
            </span>
          )}
          {status.total_postings > 0 && (
            <span className="px-2.5 py-1 rounded-sm bg-[#111614] dark:bg-[#232D29] text-[#FCF9F2] tabular-nums">
              {status.total_postings} UNIQUE POSTINGS
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 mt-4">
        {WORKFLOW_STAGES.map((stage, idx) => {
          const isCompleted =
            status.status === "completed" ||
            stage.nodes.some((n) => completedSet.has(n));
          const isCurrentNode = stage.nodes.includes(status.current_step);
          const stagePaused = isPaused && isCurrentNode;
          const stageActive =
            status.status === "running" && isCurrentNode && !isCompleted;

          return (
            <div
              key={stage.key}
              className={`rounded-md border p-3 transition ${
                stagePaused
                  ? "border-amber-500/70 bg-amber-500/10"
                  : isCompleted
                    ? "border-[var(--accent-forest)]/40 bg-[var(--accent-forest-soft)]"
                    : stageActive
                      ? "border-[var(--accent-copper)] bg-[var(--accent-copper-soft)]"
                      : "border-[var(--border-hairline)] bg-[var(--bg-surface-alt)]/60"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] font-semibold text-[var(--ink-muted)]">
                  0{idx + 1}
                </span>
                {stagePaused ? (
                  <PauseCircle className="h-4 w-4 text-amber-500" />
                ) : isCompleted ? (
                  <CheckCircle2 className="h-4 w-4 text-[var(--accent-forest)]" />
                ) : stageActive ? (
                  <Loader2 className="h-4 w-4 text-[var(--accent-copper)] animate-spin" />
                ) : (
                  <Circle className="h-4 w-4 text-[var(--border-strong)]" />
                )}
              </div>
              <p className="mt-2 text-xs font-semibold text-[var(--ink-primary)] leading-snug">
                {stage.label}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
