import { useState, type FormEvent } from "react";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import type { InterruptPayload, SearchPlan } from "../types/scout";

interface PlanApprovalPanelProps {
  interrupt: InterruptPayload;
  resuming: boolean;
  onApprove: (plan: SearchPlan) => void;
}

export function PlanApprovalPanel({
  interrupt,
  resuming,
  onApprove,
}: PlanApprovalPanelProps) {
  const initialPlan = interrupt.search_plan;
  const [primaryTitle, setPrimaryTitle] = useState(
    initialPlan?.primary_title || ""
  );
  const [location, setLocation] = useState(initialPlan?.location || "");
  const [altTitlesText, setAltTitlesText] = useState(
    (initialPlan?.alternative_titles || []).join(", ")
  );
  const [keywordsText, setKeywordsText] = useState(
    (initialPlan?.keywords || []).join(", ")
  );

  if (!initialPlan) return null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const altTitles = altTitlesText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const keywords = keywordsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const updatedQueries = initialPlan.planned_queries.map((q, idx) =>
      idx === 0
        ? { ...q, what: primaryTitle.trim() || q.what, where: location.trim() || q.where }
        : { ...q, where: location.trim() || q.where }
    );

    onApprove({
      ...initialPlan,
      primary_title: primaryTitle.trim() || initialPlan.primary_title,
      location: location.trim() || initialPlan.location,
      alternative_titles: altTitles,
      keywords,
      planned_queries: updatedQueries,
    });
  };

  return (
    <div className="editorial-card rounded-lg border-2 border-[var(--accent-forest)] shadow-sm p-6 sm:p-8">
      <div className="flex items-start gap-3.5 pb-5 border-b border-[var(--border-hairline)]">
        <div className="h-10 w-10 rounded-md bg-[var(--accent-forest-soft)] border border-[var(--accent-forest)]/30 flex items-center justify-center shrink-0">
          <ShieldCheck className="h-5 w-5 text-[var(--accent-forest)]" />
        </div>
        <div>
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-forest)]">
            PRE-FETCH CHECKPOINT
          </span>
          <h3 className="font-display text-2xl text-[var(--ink-primary)]">
            Review &amp; Approve Search Plan
          </h3>
          <p className="text-sm text-[var(--ink-secondary)] mt-0.5">
            Inspect or adjust title variants, geography, and keywords before querying the jobs API.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
              Primary Job Title
            </label>
            <input
              type="text"
              value={primaryTitle}
              onChange={(e) => setPrimaryTitle(e.target.value)}
              className="editorial-input w-full rounded-md px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
              Location ({initialPlan.country_code.toUpperCase()})
            </label>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="editorial-input w-full rounded-md px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
            Alternative Title Variants (comma-separated)
          </label>
          <input
            type="text"
            value={altTitlesText}
            onChange={(e) => setAltTitlesText(e.target.value)}
            className="editorial-input w-full rounded-md px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
            Keywords (comma-separated)
          </label>
          <input
            type="text"
            value={keywordsText}
            onChange={(e) => setKeywordsText(e.target.value)}
            className="editorial-input w-full rounded-md px-3 py-2 text-sm"
          />
        </div>

        <div className="flex justify-end pt-3 border-t border-[var(--border-hairline)]">
          <button
            type="submit"
            disabled={resuming}
            className="inline-flex items-center gap-2 rounded-md bg-[#174637] hover:bg-[#11362A] disabled:opacity-50 px-5 py-2.5 text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition"
          >
            <CheckCircle2 className="h-4 w-4" />
            {resuming ? "Continuing..." : "Approve & Fetch Live Postings"}
          </button>
        </div>
      </form>
    </div>
  );
}
