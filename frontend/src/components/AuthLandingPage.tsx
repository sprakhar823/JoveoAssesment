import { useState, type FormEvent } from "react";
import {
  AlertCircle,
  ArrowRight,
  Compass,
  GitBranch,
  Lock,
  Mail,
  Moon,
  ShieldCheck,
  Sun,
  User,
} from "lucide-react";
import { scoutApi } from "../services/api";
import type { ThemeMode, UserProfile } from "../types/scout";

interface AuthLandingPageProps {
  theme: ThemeMode;
  onToggleTheme: () => void;
  onSuccess: (user: UserProfile) => void;
}

export function AuthLandingPage({
  theme,
  onToggleTheme,
  onSuccess,
}: AuthLandingPageProps) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [roleTitle, setRoleTitle] = useState("Talent Acquisition Lead");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res =
        mode === "signup"
          ? await scoutApi.signup({
              name: name.trim(),
              email: email.trim(),
              password,
              role_title: roleTitle.trim() || undefined,
            })
          : await scoutApi.login({
              email: email.trim(),
              password,
            });
      onSuccess(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Minimal Top Masthead with Theme Switch */}
      <header className="border-b border-[var(--border-hairline)] bg-[var(--bg-surface)]/90 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-md bg-[#111614] border border-[#2D3833] flex items-center justify-center">
              <Compass className="h-5 w-5 text-[#E07A55]" />
            </div>
            <div>
              <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-[var(--accent-copper)] block leading-none">
                JOVEO INTELLIGENCE DESK
              </span>
              <span className="font-display text-2xl text-[var(--ink-primary)] leading-none">
                Talent Market Scout
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] text-[var(--ink-primary)] hover:border-[var(--accent-copper)] font-mono text-[11px] uppercase tracking-wider transition"
          >
            {theme === "light" ? (
              <>
                <Moon className="h-3.5 w-3.5 text-[var(--accent-copper)]" />
                <span>Dark</span>
              </>
            ) : (
              <>
                <Sun className="h-3.5 w-3.5 text-amber-400" />
                <span>Light</span>
              </>
            )}
          </button>
        </div>
      </header>

      {/* Main Split Editorial Gate */}
      <main className="flex-1 flex items-center justify-center p-5 sm:p-8 lg:p-12">
        <div className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch">
          {/* Left 6 cols: Editorial Briefing */}
          <div className="lg:col-span-6 obsidian-card rounded-lg p-7 sm:p-9 flex flex-col justify-between">
            <div>
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-[#E07A55]">
                EVIDENCE-BACKED HIRING INTELLIGENCE
              </span>
              <h1 className="font-display text-4xl sm:text-5xl text-[#FCF9F2] mt-3 leading-[1.05]">
                Real job-market briefs, <span className="italic">never fabricated.</span>
              </h1>
              <p className="text-sm text-[#B9C2BD] mt-4 leading-relaxed">
                Sign in or create your recruiter account to launch LangGraph-powered market scouting runs, manage human-in-the-loop clarifications, and export verified compensation and skill dossiers.
              </p>

              <div className="mt-7 space-y-4 border-t border-[#25302B] pt-6 text-xs text-[#C8CFCB]">
                <div className="flex items-start gap-3">
                  <GitBranch className="h-4 w-4 text-[#E07A55] shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-[#FCF9F2] block">
                      LangGraph StateGraph + Same-Thread HITL
                    </strong>
                    Pauses ambiguous mandates via <code className="font-mono text-[#E07A55]">interrupt()</code> and resumes cleanly with <code className="font-mono text-[#E07A55]">Command(resume=...)</code>.
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-[#FCF9F2] block">
                      Audited Demand, Pay &amp; Skills Telemetry
                    </strong>
                    Deduplicates live postings, normalizes salary periods, and scores confidence transparently.
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-8 pt-4 border-t border-[#25302B] flex items-center justify-between font-mono text-[11px] text-[#8D9791]">
              <span>AUTH STORAGE</span>
              <span className="text-[#FCF9F2]">SQLite · Scrypt + Bearer Session</span>
            </div>
          </div>

          {/* Right 6 cols: Sign In / Sign Up Card */}
          <div className="lg:col-span-6 editorial-card rounded-lg p-7 sm:p-9 shadow-sm flex flex-col justify-center">
            <div className="pb-5 border-b border-[var(--border-hairline)]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
                STEP 01 / WORKSPACE ACCESS
              </span>
              <h2 className="font-display text-3xl text-[var(--ink-primary)] mt-1">
                {mode === "login" ? "Sign In to Continue" : "Create Your Account"}
              </h2>
              <p className="text-xs text-[var(--ink-secondary)] mt-1">
                {mode === "login"
                  ? "Enter your registered email and password to open the Talent Market Scout dashboard."
                  : "Register a new recruiter profile to access market scouting and saved history."}
              </p>
            </div>

            {/* Mode Switch Tabs */}
            <div className="mt-5 grid grid-cols-2 gap-1 p-1 rounded-md bg-[var(--bg-surface-alt)] border border-[var(--border-hairline)]">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`py-2 rounded-sm font-mono text-xs uppercase tracking-wider transition ${
                  mode === "login"
                    ? "bg-[#C85A32] text-[#FCF9F2] font-semibold shadow-sm"
                    : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                Sign In (Login)
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("signup");
                  setError(null);
                }}
                className={`py-2 rounded-sm font-mono text-xs uppercase tracking-wider transition ${
                  mode === "signup"
                    ? "bg-[#C85A32] text-[#FCF9F2] font-semibold shadow-sm"
                    : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                }`}
              >
                Sign Up (Register)
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              {error && (
                <div className="rounded-md border border-[var(--accent-copper)]/50 bg-[var(--accent-copper-soft)] px-3.5 py-2.5 text-xs text-[var(--accent-copper)] flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {mode === "signup" && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
                      Full Name *
                    </label>
                    <div className="relative">
                      <User className="h-4 w-4 text-[var(--ink-muted)] absolute left-3 top-2.5" />
                      <input
                        type="text"
                        required
                        minLength={2}
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Priya Nair"
                        className="editorial-input w-full rounded-md pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
                      Role / Title
                    </label>
                    <input
                      type="text"
                      value={roleTitle}
                      onChange={(e) => setRoleTitle(e.target.value)}
                      placeholder="Talent Acquisition Lead"
                      className="editorial-input w-full rounded-md px-3 py-2 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
                  Work Email *
                </label>
                <div className="relative">
                  <Mail className="h-4 w-4 text-[var(--ink-muted)] absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="recruiter@company.com"
                    className="editorial-input w-full rounded-md pl-9 pr-3 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                  />
                </div>
              </div>

              <div>
                <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-secondary)] mb-1.5">
                  Password *
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-[var(--ink-muted)] absolute left-3 top-2.5" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimum 6 characters"
                    className="editorial-input w-full rounded-md pl-9 pr-3 py-2.5 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#C85A32] hover:bg-[#B44D27] disabled:opacity-50 py-3 font-mono text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition shadow-sm"
              >
                <span>
                  {submitting
                    ? "Authenticating..."
                    : mode === "login"
                      ? "Sign In & Enter Workspace"
                      : "Create Account & Enter Workspace"}
                </span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>

            <div className="mt-5 pt-4 border-t border-[var(--border-hairline)] text-center text-xs text-[var(--ink-secondary)]">
              {mode === "login" ? (
                <>
                  New to Talent Market Scout?{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setMode("signup");
                      setError(null);
                    }}
                    className="font-semibold text-[var(--accent-copper)] hover:underline"
                  >
                    Sign Up first
                  </button>
                </>
              ) : (
                <>
                  Already have an account?{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setMode("login");
                      setError(null);
                    }}
                    className="font-semibold text-[var(--accent-copper)] hover:underline"
                  >
                    Sign In here
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
