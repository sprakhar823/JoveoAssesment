import { useMemo, useState } from "react";
import { ArrowUpRight, Clock, Search } from "lucide-react";
import type { AnalysisHistoryItem } from "../types/scout";

interface HistoryViewProps {
  history: AnalysisHistoryItem[];
  onOpenRun: (threadId: string) => void;
  onNewAnalysis: () => void;
}

export function HistoryView({
  history,
  onOpenRun,
  onNewAnalysis,
}: HistoryViewProps) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return history.filter((item) => {
      const matchesText =
        !q ||
        item.role.toLowerCase().includes(q) ||
        item.location.toLowerCase().includes(q) ||
        item.thread_id.toLowerCase().includes(q);
      const matchesStatus =
        statusFilter === "all" || item.status === statusFilter;
      return matchesText && matchesStatus;
    });
  }, [history, query, statusFilter]);

  return (
    <div className="editorial-card rounded-lg p-6 sm:p-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 pb-5 border-b border-[var(--border-hairline)]">
        <div>
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
            ARCHIVE LEDGER
          </span>
          <h2 className="font-display text-3xl text-[var(--ink-primary)] mt-1">
            Saved Market Analyses
          </h2>
          <p className="text-sm text-[var(--ink-secondary)] mt-0.5">
            Inspect persisted LangGraph runs, paused HITL threads, and completed briefs.
          </p>
        </div>

        <button
          type="button"
          onClick={onNewAnalysis}
          className="rounded-md bg-[#C85A32] hover:bg-[#B44D27] px-4 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition self-start sm:self-auto"
        >
          + New Market Analysis
        </button>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-[var(--ink-muted)] absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by role, location, or thread ID..."
            className="editorial-input w-full rounded-md pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="editorial-input rounded-md px-3 py-2 font-mono text-xs uppercase tracking-wider"
        >
          <option value="all">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="awaiting_clarification">Awaiting Clarification</option>
          <option value="running">Running</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[var(--border-hairline)] font-mono text-[10px] uppercase text-[var(--ink-muted)]">
            <tr>
              <th className="py-2.5 pr-4">Role</th>
              <th className="py-2.5 pr-4">Location</th>
              <th className="py-2.5 pr-4">Status</th>
              <th className="py-2.5 pr-4">Postings</th>
              <th className="py-2.5 pr-4">Outlook</th>
              <th className="py-2.5 pr-4">Created</th>
              <th className="py-2.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-hairline)]">
            {filtered.map((item) => (
              <tr key={item.thread_id} className="hover:bg-[var(--bg-surface-alt)]/60">
                <td className="py-3 pr-4 font-semibold text-[var(--ink-primary)]">
                  {item.role}
                  <div className="font-mono text-[10px] text-[var(--ink-muted)] font-normal">
                    {item.thread_id}
                  </div>
                </td>
                <td className="py-3 pr-4 text-[var(--ink-secondary)]">{item.location}</td>
                <td className="py-3 pr-4 font-mono text-[11px] uppercase text-[var(--ink-secondary)]">
                  {item.status}
                </td>
                <td className="py-3 pr-4 font-mono tabular-nums text-[var(--ink-primary)]">
                  {item.total_postings}
                </td>
                <td className="py-3 pr-4 font-mono text-[11px]">
                  {item.hiring_outlook || "—"}
                </td>
                <td className="py-3 pr-4 font-mono text-[var(--ink-muted)]">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {new Date(item.created_at).toLocaleDateString()}
                  </span>
                </td>
                <td className="py-3 text-right">
                  <button
                    type="button"
                    onClick={() => onOpenRun(item.thread_id)}
                    className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-copper)] hover:underline"
                  >
                    Open <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td
                  colSpan={7}
                  className="py-8 text-center font-mono text-xs text-[var(--ink-muted)]"
                >
                  No matching scouting runs found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
