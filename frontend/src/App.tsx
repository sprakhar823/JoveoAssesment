import { useCallback, useEffect, useState } from "react";
import { AlertCircle, BarChart3, CheckCircle2, Layers } from "lucide-react";
import { AccountView } from "./components/AccountView";
import { ArchitectureView } from "./components/ArchitectureView";
import { AuthLandingPage } from "./components/AuthLandingPage";
import { ClarificationPanel } from "./components/ClarificationPanel";
import { HistoryView } from "./components/HistoryView";
import { MarketReportView } from "./components/MarketReportView";
import { NewAnalysisForm } from "./components/NewAnalysisForm";
import { PlanApprovalPanel } from "./components/PlanApprovalPanel";
import { ProgressTracker } from "./components/ProgressTracker";
import { Sidebar } from "./components/Sidebar";
import { TopNavMenu } from "./components/TopNavMenu";
import { getStoredToken, scoutApi, setStoredToken } from "./services/api";
import type {
  AnalysisHistoryItem,
  AnalysisStatus,
  HiringRequestPayload,
  JobPosting,
  NavPage,
  ReportEnvelope,
  SafeConfig,
  SearchPlan,
  ThemeMode,
  UserProfile,
} from "./types/scout";

const THEME_STORAGE_KEY = "tms_theme";

function readInitialTheme(): ThemeMode {
  try {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    // ignore
  }
  return "light";
}

export function App() {
  const [config, setConfig] = useState<SafeConfig | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);
  const [activePage, setActivePage] = useState<NavPage>("dossier");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [theme, setTheme] = useState<ThemeMode>(readInitialTheme);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authChecking, setAuthChecking] = useState(true);

  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [status, setStatus] = useState<AnalysisStatus | null>(null);
  const [reportEnvelope, setReportEnvelope] = useState<ReportEnvelope | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [resuming, setResuming] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  // Apply Dark/Light theme class to <html> and persist
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    try {
      localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // ignore
    }
  }, [theme]);

  const loadHistoryAndConfig = useCallback(async () => {
    try {
      const [cfg, runs] = await Promise.all([
        scoutApi.getConfig(),
        scoutApi.listAnalyses(25),
      ]);
      setConfig(cfg);
      setHistory(runs);
    } catch (err) {
      setErrorBanner(
        err instanceof Error
          ? `Backend connection error: ${err.message}`
          : "Unable to connect to Talent Market Scout backend."
      );
    }
  }, []);

  // Restore session if token exists in localStorage
  useEffect(() => {
    const bootstrap = async () => {
      if (getStoredToken()) {
        try {
          const me = await scoutApi.getMe();
          setUser(me);
          await loadHistoryAndConfig();
        } catch {
          setStoredToken(null);
          setUser(null);
        }
      }
      setAuthChecking(false);
    };
    void bootstrap();
  }, [loadHistoryAndConfig]);

  const loadCompletedArtifacts = useCallback(async (threadId: string) => {
    const [rep, jobsResp] = await Promise.all([
      scoutApi.getReport(threadId),
      scoutApi.getJobs(threadId, 200, 0),
    ]);
    setReportEnvelope(rep);
    setJobs(jobsResp.jobs);
  }, []);

  // Poll backend status while active run is executing
  useEffect(() => {
    if (!activeThreadId) return;
    if (
      status &&
      status.thread_id === activeThreadId &&
      (status.status === "completed" ||
        status.status === "failed" ||
        status.status === "awaiting_clarification" ||
        status.status === "awaiting_plan_approval")
    ) {
      return;
    }

    const timer = window.setInterval(async () => {
      try {
        const nextStatus = await scoutApi.getStatus(activeThreadId);
        setStatus(nextStatus);
        if (nextStatus.status === "completed" && nextStatus.report_ready) {
          await loadCompletedArtifacts(activeThreadId);
          const runs = await scoutApi.listAnalyses(25);
          setHistory(runs);
        } else if (
          nextStatus.status === "awaiting_clarification" ||
          nextStatus.status === "awaiting_plan_approval" ||
          nextStatus.status === "failed"
        ) {
          const runs = await scoutApi.listAnalyses(25);
          setHistory(runs);
        }
      } catch (err) {
        setErrorBanner(
          err instanceof Error ? err.message : "Failed to poll analysis status."
        );
      }
    }, 650);

    return () => window.clearInterval(timer);
  }, [activeThreadId, status, loadCompletedArtifacts]);

  const handleStartAnalysis = async (payload: HiringRequestPayload) => {
    setErrorBanner(null);
    setSubmitting(true);
    setReportEnvelope(null);
    setJobs([]);
    setActivePage("dossier");
    try {
      const started = await scoutApi.startAnalysis(payload);
      setActiveThreadId(started.thread_id);
      const initialStatus = await scoutApi.getStatus(started.thread_id);
      setStatus(initialStatus);
      if (initialStatus.status === "completed" && initialStatus.report_ready) {
        await loadCompletedArtifacts(started.thread_id);
      }
      const runs = await scoutApi.listAnalyses(25);
      setHistory(runs);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Failed to start analysis."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleResumeClarification = async (answers: Record<string, string>) => {
    if (!activeThreadId) return;
    setErrorBanner(null);
    setResuming(true);
    try {
      await scoutApi.resumeClarification(activeThreadId, answers);
      const nextStatus = await scoutApi.getStatus(activeThreadId);
      setStatus(nextStatus);
      if (nextStatus.status === "completed" && nextStatus.report_ready) {
        await loadCompletedArtifacts(activeThreadId);
      }
      const runs = await scoutApi.listAnalyses(25);
      setHistory(runs);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Failed to resume analysis."
      );
    } finally {
      setResuming(false);
    }
  };

  const handleResumePlanApproval = async (editedPlan: SearchPlan) => {
    if (!activeThreadId) return;
    setErrorBanner(null);
    setResuming(true);
    try {
      await scoutApi.resumePlanApproval(activeThreadId, true, editedPlan);
      const nextStatus = await scoutApi.getStatus(activeThreadId);
      setStatus(nextStatus);
      if (nextStatus.status === "completed" && nextStatus.report_ready) {
        await loadCompletedArtifacts(activeThreadId);
      }
      const runs = await scoutApi.listAnalyses(25);
      setHistory(runs);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Failed to approve search plan."
      );
    } finally {
      setResuming(false);
    }
  };

  const handleSelectHistoryRun = async (threadId: string) => {
    setErrorBanner(null);
    setActivePage("dossier");
    setActiveThreadId(threadId);
    setReportEnvelope(null);
    setJobs([]);
    try {
      const [st, runs] = await Promise.all([
        scoutApi.getStatus(threadId),
        scoutApi.listAnalyses(25),
      ]);
      setStatus(st);
      setHistory(runs);
      if (st.status === "completed" && st.report_ready) {
        await loadCompletedArtifacts(threadId);
      }
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Failed to load selected run."
      );
    }
  };

  const handleNewAnalysis = () => {
    setActivePage("dossier");
    setActiveThreadId(null);
    setStatus(null);
    setReportEnvelope(null);
    setJobs([]);
    setErrorBanner(null);
  };

  const handleAuthSuccess = async (authenticatedUser: UserProfile) => {
    setUser(authenticatedUser);
    setActivePage("dossier");
    await loadHistoryAndConfig();
  };

  const handleLogout = async () => {
    await scoutApi.logout();
    setUser(null);
    setHistory([]);
    handleNewAnalysis();
  };

  if (authChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="font-mono text-xs uppercase tracking-[0.2em] text-[var(--ink-muted)]">
          Verifying workspace session...
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <AuthLandingPage
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
        onSuccess={handleAuthSuccess}
      />
    );
  }

  const completedRuns = history.filter((h) => h.status === "completed");
  const totalPostingsAcrossRuns = completedRuns.reduce(
    (acc, r) => acc + (r.total_postings || 0),
    0
  );

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {sidebarOpen && (
        <Sidebar
          history={history}
          activeThreadId={activeThreadId}
          config={config}
          onNewAnalysis={handleNewAnalysis}
          onSelectRun={handleSelectHistoryRun}
        />
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <TopNavMenu
          activePage={activePage}
          onSelectPage={setActivePage}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen((s) => !s)}
          user={user}
          onOpenAuth={() => {}}
          onLogout={handleLogout}
        />

        <main className="flex-1 p-5 sm:p-8 lg:p-10 max-w-7xl w-full mx-auto space-y-6">
          {errorBanner && (
            <div className="rounded-md border border-[var(--accent-copper)]/50 bg-[var(--accent-copper-soft)] px-4 py-3 text-sm text-[var(--accent-copper)] flex items-center gap-2.5">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{errorBanner}</span>
            </div>
          )}

          {activePage === "history" && (
            <HistoryView
              history={history}
              onOpenRun={handleSelectHistoryRun}
              onNewAnalysis={handleNewAnalysis}
            />
          )}

          {activePage === "architecture" && <ArchitectureView />}

          {activePage === "account" && (
            <AccountView
              user={user}
              theme={theme}
              config={config}
              onSetTheme={setTheme}
              onOpenAuth={() => {}}
              onLogout={handleLogout}
            />
          )}

          {activePage === "dossier" && (
            <>
              {/* Overview Telemetry Strip + Editorial Intake */}
              {!activeThreadId && (
                <>
                  {completedRuns.length > 0 && (
                    <div className="editorial-card rounded-lg grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-[var(--border-hairline)]">
                      <div className="p-4 sm:px-6 flex items-center gap-3.5">
                        <div className="h-9 w-9 rounded-md bg-[var(--accent-forest-soft)] border border-[var(--accent-forest)]/25 flex items-center justify-center shrink-0">
                          <CheckCircle2 className="h-4 w-4 text-[var(--accent-forest)]" />
                        </div>
                        <div>
                          <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-muted)] block">
                            Archived Briefs
                          </span>
                          <span className="font-mono text-2xl font-semibold text-[var(--ink-primary)] tabular-nums">
                            {completedRuns.length}
                          </span>
                        </div>
                      </div>
                      <div className="p-4 sm:px-6 flex items-center gap-3.5">
                        <div className="h-9 w-9 rounded-md bg-[var(--accent-copper-soft)] border border-[var(--accent-copper)]/25 flex items-center justify-center shrink-0">
                          <BarChart3 className="h-4 w-4 text-[var(--accent-copper)]" />
                        </div>
                        <div>
                          <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-muted)] block">
                            Postings Indexed
                          </span>
                          <span className="font-mono text-2xl font-semibold text-[var(--ink-primary)] tabular-nums">
                            {totalPostingsAcrossRuns}
                          </span>
                        </div>
                      </div>
                      <div className="p-4 sm:px-6 flex items-center gap-3.5">
                        <div className="h-9 w-9 rounded-md editorial-subsurface flex items-center justify-center shrink-0">
                          <Layers className="h-4 w-4 text-[var(--ink-primary)]" />
                        </div>
                        <div>
                          <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-muted)] block">
                            Latest Market Outlook
                          </span>
                          <span className="font-mono text-sm font-semibold text-[var(--ink-primary)] uppercase tracking-wider">
                            {completedRuns[0]?.hiring_outlook || "—"}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  <NewAnalysisForm
                    supportedCurrencies={
                      config?.supported_currencies || ["INR", "USD", "GBP", "EUR"]
                    }
                    defaultCurrency={config?.default_currency || "INR"}
                    submitting={submitting}
                    onSubmit={handleStartAnalysis}
                  />
                </>
              )}

              {/* Active Graph Execution Telemetry */}
              {status && <ProgressTracker status={status} />}

              {/* HITL Clarification Panel */}
              {status?.status === "awaiting_clarification" &&
                status.interrupt_payload && (
                  <ClarificationPanel
                    interrupt={status.interrupt_payload}
                    resuming={resuming}
                    onResume={handleResumeClarification}
                  />
                )}

              {/* Optional HITL Search Plan Approval */}
              {status?.status === "awaiting_plan_approval" &&
                status.interrupt_payload && (
                  <PlanApprovalPanel
                    interrupt={status.interrupt_payload}
                    resuming={resuming}
                    onApprove={handleResumePlanApproval}
                  />
                )}

              {/* Failed Run Diagnostics */}
              {status?.status === "failed" && (
                <div className="editorial-card rounded-lg border-2 border-[var(--accent-copper)] p-6">
                  <h3 className="font-display text-2xl text-[var(--accent-copper)]">
                    Analysis Execution Halted
                  </h3>
                  <p className="text-sm text-[var(--ink-secondary)] mt-1">
                    {status.errors.join(" | ") || "An unexpected error occurred."}
                  </p>
                  <button
                    type="button"
                    onClick={handleNewAnalysis}
                    className="mt-4 rounded-md bg-[#111614] text-[#FCF9F2] px-4 py-2 font-mono text-xs uppercase tracking-wider"
                  >
                    Start New Analysis
                  </button>
                </div>
              )}

              {/* Completed Market Dossier */}
              {reportEnvelope && (
                <MarketReportView
                  report={reportEnvelope.report}
                  markdown={reportEnvelope.markdown}
                  jobs={jobs}
                  theme={theme}
                  onNewAnalysis={handleNewAnalysis}
                />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
