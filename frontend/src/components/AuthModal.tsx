import { useState, type FormEvent } from "react";
import { AlertCircle, Lock, Mail, User, X } from "lucide-react";
import { scoutApi } from "../services/api";
import type { UserProfile } from "../types/scout";

interface AuthModalProps {
  initialMode: "login" | "signup";
  onClose: () => void;
  onSuccess: (user: UserProfile) => void;
}

export function AuthModal({ initialMode, onClose, onSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "signup">(initialMode);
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
      setError(
        err instanceof Error ? err.message : "Authentication failed."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-modal-title"
    >
      <div className="editorial-card w-full max-w-md rounded-lg shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--border-hairline)] bg-[var(--bg-surface-alt)]">
          <div>
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-[var(--accent-copper)] font-semibold">
              TALENT MARKET SCOUT ACCESS
            </span>
            <h2
              id="auth-modal-title"
              className="font-display text-2xl text-[var(--ink-primary)]"
            >
              {mode === "login" ? "Sign In to Your Desk" : "Create Scout Account"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="h-8 w-8 rounded-md border border-[var(--border-strong)] flex items-center justify-center text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-6 pt-4">
          <div className="grid grid-cols-2 gap-1 p-1 rounded-md bg-[var(--bg-surface-alt)] border border-[var(--border-hairline)]">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`py-1.5 rounded-sm font-mono text-xs uppercase tracking-wider transition ${
                mode === "login"
                  ? "bg-[#C85A32] text-[#FCF9F2] font-semibold"
                  : "text-[var(--ink-secondary)]"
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
              className={`py-1.5 rounded-sm font-mono text-xs uppercase tracking-wider transition ${
                mode === "signup"
                  ? "bg-[#C85A32] text-[#FCF9F2] font-semibold"
                  : "text-[var(--ink-secondary)]"
              }`}
            >
              Sign Up
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="rounded-md border border-[#C85A32]/50 bg-[var(--accent-copper-soft)] px-3.5 py-2.5 text-xs text-[var(--accent-copper)] flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {mode === "signup" && (
            <>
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
                    placeholder="e.g., Priya Nair"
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
            </>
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
                className="editorial-input w-full rounded-md pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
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
                className="editorial-input w-full rounded-md pl-9 pr-3 py-2 text-sm focus:outline-none focus:border-[var(--ink-primary)]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md bg-[#C85A32] hover:bg-[#B44D27] disabled:opacity-50 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-[#FCF9F2] transition"
          >
            {submitting
              ? "Authenticating..."
              : mode === "login"
                ? "Sign In"
                : "Create Account & Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
}
