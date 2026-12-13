import { LogIn, LogOut, Moon, Sun, UserCheck, UserPlus } from "lucide-react";
import type { SafeConfig, ThemeMode, UserProfile } from "../types/scout";

interface AccountViewProps {
  user: UserProfile | null;
  theme: ThemeMode;
  config: SafeConfig | null;
  onSetTheme: (theme: ThemeMode) => void;
  onOpenAuth: (mode: "login" | "signup") => void;
  onLogout: () => void;
}

export function AccountView({
  user,
  theme,
  config,
  onSetTheme,
  onOpenAuth,
  onLogout,
}: AccountViewProps) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {/* Account Profile Card */}
      <div className="lg:col-span-7 editorial-card rounded-lg p-6 sm:p-8 space-y-5">
        <div className="pb-4 border-b border-[var(--border-hairline)]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
            ACCOUNT &amp; SESSION
          </span>
          <h2 className="font-display text-3xl text-[var(--ink-primary)] mt-1">
            Recruiter Workspace Profile
          </h2>
        </div>

        {user ? (
          <div className="space-y-4">
            <div className="editorial-subsurface rounded-md p-4 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="h-11 w-11 rounded-md bg-[#C85A32] text-[#FCF9F2] font-mono text-sm font-bold flex items-center justify-center">
                  {user.name
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((p) => p[0]?.toUpperCase() || "")
                    .join("")}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-base font-semibold text-[var(--ink-primary)]">
                      {user.name}
                    </span>
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-sm bg-[var(--accent-forest-soft)] text-[var(--accent-forest)] font-mono text-[10px] uppercase">
                      <UserCheck className="h-3 w-3" /> Active Session
                    </span>
                  </div>
                  <p className="font-mono text-xs text-[var(--ink-muted)]">
                    {user.email} · {user.role_title || "Talent Scout"}
                  </p>
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-2 rounded-md border border-[#C85A32] bg-[var(--accent-copper-soft)] px-4 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-[var(--accent-copper)] hover:opacity-90 transition"
            >
              <LogOut className="h-4 w-4" />
              Sign Out / Log Out
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-[var(--ink-secondary)]">
              You are currently browsing in guest mode. Sign in or create an account to keep your scouting dossiers scoped to your workspace.
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => onOpenAuth("login")}
                className="inline-flex items-center gap-2 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] px-4 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)] hover:border-[var(--ink-primary)] transition"
              >
                <LogIn className="h-4 w-4" />
                Sign In (Login)
              </button>
              <button
                type="button"
                onClick={() => onOpenAuth("signup")}
                className="inline-flex items-center gap-2 rounded-md bg-[#C85A32] hover:bg-[#B44D27] px-4 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition"
              >
                <UserPlus className="h-4 w-4" />
                Create Account (Sign Up)
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Theme & Safe Environment Config */}
      <div className="lg:col-span-5 space-y-6">
        <div className="editorial-card rounded-lg p-6 space-y-4">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
            APPEARANCE
          </span>
          <h3 className="font-display text-2xl text-[var(--ink-primary)]">
            Color Theme
          </h3>
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => onSetTheme("light")}
              className={`rounded-md border p-3.5 text-left transition ${
                theme === "light"
                  ? "border-[var(--accent-copper)] bg-[var(--accent-copper-soft)]"
                  : "border-[var(--border-hairline)] bg-[var(--bg-surface-alt)]"
              }`}
            >
              <Sun className="h-4 w-4 text-[#C85A32]" />
              <div className="font-mono text-xs font-semibold mt-2 text-[var(--ink-primary)]">
                Light Editorial
              </div>
              <div className="text-[11px] text-[var(--ink-muted)]">
                Warm alabaster paper
              </div>
            </button>

            <button
              type="button"
              onClick={() => onSetTheme("dark")}
              className={`rounded-md border p-3.5 text-left transition ${
                theme === "dark"
                  ? "border-[var(--accent-copper)] bg-[var(--accent-copper-soft)]"
                  : "border-[var(--border-hairline)] bg-[var(--bg-surface-alt)]"
              }`}
            >
              <Moon className="h-4 w-4 text-amber-400" />
              <div className="font-mono text-xs font-semibold mt-2 text-[var(--ink-primary)]">
                Dark Obsidian
              </div>
              <div className="text-[11px] text-[var(--ink-muted)]">
                Low-glare night mode
              </div>
            </button>
          </div>
        </div>

        <div className="editorial-card rounded-lg p-6 space-y-3 font-mono text-xs">
          <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--ink-muted)] block">
            ACTIVE BACKEND CONFIG
          </span>
          <div className="flex justify-between text-[var(--ink-secondary)]">
            <span>Jobs Provider</span>
            <span className="text-[var(--ink-primary)] font-semibold">
              {config?.jobs_provider || "adzuna"}
            </span>
          </div>
          <div className="flex justify-between text-[var(--ink-secondary)]">
            <span>Adzuna Credentials</span>
            <span className="text-[var(--ink-primary)] font-semibold">
              {config?.adzuna_configured ? "Configured" : "Unset"}
            </span>
          </div>
          <div className="flex justify-between text-[var(--ink-secondary)]">
            <span>LLM Engine</span>
            <span className="text-[var(--ink-primary)] font-semibold">
              {config?.llm_provider || "deterministic_fallback"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
