import { useState, type FormEvent } from "react";
import { ArrowRight, Briefcase, GitBranch, MapPin, ShieldCheck, Sparkles } from "lucide-react";
import type { HiringRequestPayload, WorkMode } from "../types/scout";

interface NewAnalysisFormProps {
  supportedCurrencies: string[];
  defaultCurrency: string;
  submitting: boolean;
  onSubmit: (payload: HiringRequestPayload) => void;
}

export function NewAnalysisForm({
  supportedCurrencies,
  defaultCurrency,
  submitting,
  onSubmit,
}: NewAnalysisFormProps) {
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [experience, setExperience] = useState("");
  const [employmentType, setEmploymentType] = useState("Full-time");
  const [workMode, setWorkMode] = useState<WorkMode>("any");
  const [currency, setCurrency] = useState(defaultCurrency || "INR");
  const [additionalRequirements, setAdditionalRequirements] = useState("");
  const [requirePlanApproval, setRequirePlanApproval] = useState(false);

  const applyPreset = (preset: "clear" | "ambiguous") => {
    if (preset === "clear") {
      setRole("Data Analyst");
      setLocation("Bangalore");
      setExperience("2-4 years");
      setEmploymentType("Full-time");
      setWorkMode("hybrid");
      setCurrency("INR");
      setAdditionalRequirements("SQL, Python, BI dashboards");
    } else {
      setRole("Engineer");
      setLocation("Texas");
      setExperience("");
      setEmploymentType("Full-time");
      setWorkMode("any");
      setCurrency("USD");
      setAdditionalRequirements("");
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!role.trim() || !location.trim()) return;
    onSubmit({
      role: role.trim(),
      location: location.trim(),
      experience: experience.trim() || undefined,
      employment_type: employmentType || undefined,
      work_mode: workMode,
      currency,
      additional_requirements: additionalRequirements.trim() || undefined,
      require_plan_approval: requirePlanApproval,
    });
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-stretch">
      {/* Left 8 cols: Editorial Intake Form */}
      <div className="xl:col-span-8 editorial-card rounded-lg p-6 sm:p-8 shadow-sm">
        <div className="flex flex-col gap-4 pb-6 border-b border-[var(--border-hairline)]">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
              01 / SCOUTING BRIEF INTAKE
            </span>
            <h2 className="font-display text-3xl sm:text-4xl text-[var(--ink-primary)] mt-1 tracking-tight">
              Commission a Market Dossier
            </h2>
            <p className="text-sm text-[var(--ink-secondary)] mt-1">
              Specify target role parameters. Ambiguous mandates automatically pause for human clarification.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => applyPreset("clear")}
              className="font-mono text-[11px] px-3 py-1.5 rounded-sm border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] text-[var(--ink-primary)] hover:border-[var(--ink-primary)] transition"
            >
              Preset: Data Analyst, Bangalore
            </button>
            <button
              type="button"
              onClick={() => applyPreset("ambiguous")}
              className="font-mono text-[11px] px-3 py-1.5 rounded-sm border border-[var(--accent-copper)]/50 bg-[var(--accent-copper-soft)] text-[var(--accent-copper)] hover:opacity-90 transition"
            >
              Preset: Engineer, Texas (HITL)
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Job Title / Role *
              </label>
              <div className="relative">
                <Briefcase className="h-4 w-4 text-[var(--ink-muted)] absolute left-3.5 top-3" />
                <input
                  type="text"
                  required
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  placeholder="e.g., Data Analyst"
                  className="editorial-input w-full rounded-md pl-10 pr-3.5 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                />
              </div>
            </div>

            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Target Geography *
              </label>
              <div className="relative">
                <MapPin className="h-4 w-4 text-[var(--ink-muted)] absolute left-3.5 top-3" />
                <input
                  type="text"
                  required
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g., Bangalore or Austin, TX"
                  className="editorial-input w-full rounded-md pl-10 pr-3.5 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Experience Band
              </label>
              <input
                type="text"
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
                placeholder="e.g., 2-4 years"
                className="editorial-input w-full rounded-md px-3 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
              />
            </div>

            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Contract Type
              </label>
              <select
                value={employmentType}
                onChange={(e) => setEmploymentType(e.target.value)}
                className="editorial-input w-full rounded-md px-3 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
              >
                <option value="Full-time">Full-time</option>
                <option value="Contract">Contract</option>
                <option value="Part-time">Part-time</option>
                <option value="">Any</option>
              </select>
            </div>

            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Work Mode
              </label>
              <select
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value as WorkMode)}
                className="editorial-input w-full rounded-md px-3 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
              >
                <option value="any">Any</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-site</option>
              </select>
            </div>

            <div>
              <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
                Report Currency
              </label>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="editorial-input w-full rounded-md px-3 py-2.5 text-sm font-mono focus:outline-none focus:border-[var(--ink-primary)]"
              >
                {supportedCurrencies.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--ink-secondary)] mb-2">
              Additional Requirements &amp; Domain Notes
            </label>
            <textarea
              rows={2}
              value={additionalRequirements}
              onChange={(e) => setAdditionalRequirements(e.target.value)}
              placeholder="Core stack, industry vertical, or must-have qualifications..."
              className="editorial-input w-full rounded-md px-3.5 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
            />
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pt-4 border-t border-[var(--border-hairline)]">
            <label className="inline-flex items-center gap-2.5 text-xs text-[var(--ink-secondary)] cursor-pointer select-none">
              <input
                type="checkbox"
                checked={requirePlanApproval}
                onChange={(e) => setRequirePlanApproval(e.target.checked)}
                className="rounded-sm border-[var(--border-strong)] text-[#C85A32] focus:ring-[#C85A32]"
              />
              <ShieldCheck className="h-4 w-4 text-[var(--accent-forest)]" />
              <span>Pause to review &amp; approve search plan before fetching</span>
            </label>

            <button
              type="submit"
              disabled={submitting || !role.trim() || !location.trim()}
              className="inline-flex items-center justify-center gap-2.5 whitespace-nowrap shrink-0 rounded-md bg-[#C85A32] hover:bg-[#B44D27] disabled:opacity-45 px-6 py-3 text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition shadow-sm"
            >
              {submitting ? (
                <>
                  <Sparkles className="h-4 w-4 animate-spin" />
                  Initializing StateGraph...
                </>
              ) : (
                <>
                  <span>Scout Talent Market</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Right 4 cols: Architectural LangGraph Field Guide */}
      <div className="xl:col-span-4 obsidian-card rounded-lg p-6 flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between pb-4 border-b border-[#25302B]">
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#E07A55]">
              GRAPH EXECUTION PROTOCOL
            </span>
            <GitBranch className="h-4 w-4 text-[#8D9791]" />
          </div>

          <h3 className="font-display text-2xl text-[#FCF9F2] mt-4 leading-snug">
            Zero-fabrication market telemetry via LangGraph.
          </h3>

          <ol className="mt-5 space-y-3.5 text-xs text-[#B9C2BD]">
            <li className="flex gap-3">
              <span className="font-mono text-[#E07A55] shrink-0">01</span>
              <span>
                <strong className="text-[#FCF9F2]">Clarity Gate:</strong> Ambiguous mandates pause via{" "}
                <code className="font-mono text-[11px] text-[#E07A55]">interrupt()</code> and resume on the same checkpointed thread.
              </span>
            </li>
            <li className="flex gap-3">
              <span className="font-mono text-[#E07A55] shrink-0">02</span>
              <span>
                <strong className="text-[#FCF9F2]">Bounded Broadening:</strong> Retrieves live Adzuna postings, deduplicates by ID/URL/signature, and retries up to 2&times; when sparse.
              </span>
            </li>
            <li className="flex gap-3">
              <span className="font-mono text-[#E07A55] shrink-0">03</span>
              <span>
                <strong className="text-[#FCF9F2]">Parallel Analysis:</strong> Fans out &gt;200 postings via{" "}
                <code className="font-mono text-[11px] text-[#E07A55]">Send()</code>, normalizes salaries, and scores confidence transparently.
              </span>
            </li>
          </ol>
        </div>

        <div className="mt-6 pt-4 border-t border-[#25302B] font-mono text-[11px] text-[#8D9791] flex items-center justify-between">
          <span>CHECKPOINTER</span>
          <span className="text-[#FCF9F2]">SQLite &middot; Thread-Safe</span>
        </div>
      </div>
    </div>
  );
}
