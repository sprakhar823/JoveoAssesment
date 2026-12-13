import { useState, type FormEvent } from "react";
import { HelpCircle, PauseCircle, Play } from "lucide-react";
import type { InterruptPayload } from "../types/scout";

interface ClarificationPanelProps {
  interrupt: InterruptPayload;
  resuming: boolean;
  onResume: (answers: Record<string, string>) => void;
}

export function ClarificationPanel({
  interrupt,
  resuming,
  onResume,
}: ClarificationPanelProps) {
  const questions = interrupt.questions || [];
  const [answers, setAnswers] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const q of questions) {
      init[q.id] = "";
    }
    return init;
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onResume(answers);
  };

  return (
    <div className="editorial-card rounded-lg border-2 border-[var(--accent-copper)] shadow-sm p-6 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3 pb-5 border-b border-[var(--border-hairline)]">
        <div className="flex items-start gap-3.5">
          <div className="relative h-10 w-10 rounded-md bg-[var(--accent-copper-soft)] border border-[var(--accent-copper)]/40 flex items-center justify-center shrink-0">
            <span className="absolute inset-0 rounded-md border border-[var(--accent-copper)] animate-pulse-ring" />
            <PauseCircle className="h-5 w-5 text-[var(--accent-copper)]" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h3 className="font-display text-2xl text-[var(--ink-primary)]">
                Human Clarification Required (Graph Paused)
              </h3>
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-sm bg-[#111614] text-[#E07A55]">
                interrupt() active
              </span>
            </div>
            <p className="text-sm text-[var(--ink-secondary)] mt-1">
              Execution suspended at checkpoint{" "}
              <code className="font-mono text-xs bg-[var(--bg-surface-alt)] px-1.5 py-0.5 rounded-sm text-[var(--ink-primary)]">
                {interrupt.thread_id}
              </code>
              . Provide missing scope to resume the same LangGraph thread.
            </p>
          </div>
        </div>
      </div>

      {interrupt.reasons && interrupt.reasons.length > 0 && (
        <div className="mt-5 rounded-md bg-[var(--accent-copper-soft)] border border-[var(--accent-copper)]/35 px-4 py-3 text-xs text-[var(--ink-primary)]">
          <span className="font-mono uppercase tracking-wider font-semibold mr-2 text-[var(--accent-copper)]">
            Checkpoint Diagnosis:
          </span>
          {interrupt.reasons.join(" ")}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        {questions.map((q, idx) => (
          <div key={q.id} className="space-y-2.5">
            <label className="flex items-start gap-2 text-sm font-semibold text-[var(--ink-primary)]">
              <HelpCircle className="h-4 w-4 text-[var(--accent-copper)] mt-0.5 shrink-0" />
              <span>
                <span className="font-mono text-xs text-[var(--ink-muted)] mr-1.5">
                  0{idx + 1}.
                </span>
                {q.question}
              </span>
            </label>

            {q.suggestions && q.suggestions.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pl-6">
                {q.suggestions.map((sug) => (
                  <button
                    key={sug}
                    type="button"
                    onClick={() =>
                      setAnswers((prev) => ({ ...prev, [q.id]: sug }))
                    }
                    className={`font-mono text-[11px] px-2.5 py-1 rounded-sm border transition ${
                      answers[q.id] === sug
                        ? "bg-[#111614] text-[#FCF9F2] dark:bg-[#E07A55] dark:text-[#0B0F0D] border-transparent"
                        : "bg-[var(--bg-surface-alt)] text-[var(--ink-secondary)] border-[var(--border-strong)] hover:border-[var(--ink-primary)]"
                    }`}
                  >
                    {sug}
                  </button>
                ))}
              </div>
            )}

            <div className="pl-6">
              <input
                type="text"
                value={answers[q.id] || ""}
                onChange={(e) =>
                  setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                }
                placeholder={q.placeholder || "Enter clarification..."}
                className="editorial-input w-full rounded-md px-3.5 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
              />
            </div>
          </div>
        ))}

        <div className="flex items-center justify-end gap-3 pt-3 border-t border-[var(--border-hairline)]">
          <button
            type="submit"
            disabled={resuming}
            className="inline-flex items-center gap-2 rounded-md bg-[#C85A32] hover:bg-[#B44D27] disabled:opacity-50 px-5 py-2.5 text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] shadow-sm transition"
          >
            <Play className="h-3.5 w-3.5" />
            {resuming ? "Resuming Thread..." : "Resume Analysis on Same Thread"}
          </button>
        </div>
      </form>
    </div>
  );
}
