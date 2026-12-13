import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Compass,
  PauseCircle,
  Plus,
  XCircle,
} from "lucide-react";
import type { AnalysisHistoryItem, SafeConfig } from "../types/scout";

interface SidebarProps {
  history: AnalysisHistoryItem[];
  activeThreadId: string | null;
  config: SafeConfig | null;
  onNewAnalysis: () => void;
  onSelectRun: (threadId: string) => void;
}

function StatusIcon({ status }: { status: string }) {
  switch (status) {
    case "completed":
      return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />;
    case "awaiting_clarification":
    case "awaiting_plan_approval":
      return <PauseCircle className="h-3.5 w-3.5 text-amber-400 shrink-0" />;
    case "failed":
      return <XCircle className="h-3.5 w-3.5 text-rose-400 shrink-0" />;
    default:
      return <Activity className="h-3.5 w-3.5 text-[#E07A55] animate-pulse shrink-0" />;
  }
}

export function Sidebar({
  history,
  activeThreadId,
  config,
  onNewAnalysis,
  onSelectRun,
}: SidebarProps) {
  return (
    <aside className="w-full lg:w-80 shrink-0 bg-[#111614] text-[#F6F3EC] flex flex-col border-b lg:border-b-0 lg:border-r border-[#242D29]">
      <div className="p-6 border-b border-[#242D29]">
        <div className="flex items-center justify-between">
          <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-[#9AA49E]">
            JOVEO INTELLIGENCE DESK
          </span>
          <span className="h-2 w-2 rounded-full bg-[#C85A32]" />
        </div>

        <div className="mt-3 flex items-start gap-3">
          <div className="h-10 w-10 rounded-md bg-[#19211E] border border-[#2D3833] flex items-center justify-center shrink-0">
            <Compass className="h-5 w-5 text-[#E07A55]" />
          </div>
          <div>
            <h1 className="font-display text-2xl leading-none tracking-tight text-[#FCF9F2]">
              Talent Market Scout
            </h1>
            <p className="text-xs text-[#8D9791] mt-1">
              Evidence-backed hiring briefs
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onNewAnalysis}
          className="mt-5 w-full inline-flex items-center justify-between rounded-md bg-[#C85A32] hover:bg-[#B44D27] px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition shadow-sm"
        >
          <span className="inline-flex items-center gap-2">
            <Plus className="h-4 w-4" />
            New Market Analysis
          </span>
          <ArrowUpRight className="h-3.5 w-3.5 opacity-80" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        <div className="flex items-center justify-between px-2 py-1.5 border-b border-[#242D29]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-[#8D9791]">
            Recent Analyses
          </span>
          <span className="font-mono text-[10px] text-[#66706A]">
            {history.length.toString().padStart(2, "0")}
          </span>
        </div>

        {history.length === 0 ? (
          <div className="px-2 py-5 text-xs text-[#6E7872] leading-relaxed">
            No dossiers archived yet. Configure a role brief to launch your first LangGraph run.
          </div>
        ) : (
          <ul className="space-y-1.5 mt-3">
            {history.map((item, idx) => {
              const isSelected = item.thread_id === activeThreadId;
              return (
                <li key={item.thread_id}>
                  <button
                    type="button"
                    onClick={() => onSelectRun(item.thread_id)}
                    className={`w-full text-left rounded-md px-3 py-2.5 transition border ${
                      isSelected
                        ? "bg-[#19211E] border-[#C85A32]/70 text-[#FCF9F2]"
                        : "border-transparent hover:bg-[#161D1A] text-[#C8CFCB]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-mono text-[10px] text-[#6D7771]">
                          {String(idx + 1).padStart(2, "0")}
                        </span>
                        <span className="text-xs font-semibold truncate">
                          {item.role}
                        </span>
                      </div>
                      <StatusIcon status={item.status} />
                    </div>
                    <div className="flex items-center justify-between gap-2 mt-1 pl-5 text-[11px] text-[#8A948E]">
                      <span className="truncate">{item.location}</span>
                      {item.total_postings > 0 && (
                        <span className="font-mono shrink-0 tabular-nums text-[#C8CFCB]">
                          {item.total_postings}p
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5 mt-1.5 pl-5 text-[10px] text-[#68726C]">
                      <Clock className="h-2.5 w-2.5" />
                      <span className="font-mono">
                        {new Date(item.created_at).toLocaleDateString()}
                      </span>
                      {item.hiring_outlook && (
                        <span className="ml-auto px-1.5 py-0.5 rounded-sm bg-[#232D29] text-[#D7DDD9] font-mono text-[9px] uppercase tracking-wider">
                          {item.hiring_outlook}
                        </span>
                      )}
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="p-4 border-t border-[#242D29] bg-[#0D110F] text-[11px] space-y-2 font-mono">
        <div className="flex items-center justify-between text-[#8D9791]">
          <span>JOBS SOURCE</span>
          <span
            className={`px-2 py-0.5 rounded-sm text-[10px] uppercase tracking-wider ${
              config?.adzuna_configured
                ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800/60"
                : "bg-amber-950/70 text-amber-300 border border-amber-800/60"
            }`}
          >
            {config?.jobs_provider || "adzuna"}
            {config ? (config.adzuna_configured ? " · live" : " · key unset") : ""}
          </span>
        </div>
        <div className="flex items-center justify-between text-[#8D9791]">
          <span>LLM ENGINE</span>
          <span className="px-2 py-0.5 rounded-sm bg-[#19211E] border border-[#2C3732] text-[#D6DCD8] text-[10px] uppercase tracking-wider">
            {config?.llm_provider || "checking..."}
          </span>
        </div>
      </div>
    </aside>
  );
}
