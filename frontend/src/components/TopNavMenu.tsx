import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Compass,
  GitBranch,
  History,
  LogIn,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sun,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import type { NavPage, ThemeMode, UserProfile } from "../types/scout";

interface TopNavMenuProps {
  activePage: NavPage;
  onSelectPage: (page: NavPage) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  user: UserProfile | null;
  onOpenAuth: (mode: "login" | "signup") => void;
  onLogout: () => void;
}

const NAV_ITEMS: { id: NavPage; label: string; icon: typeof Compass }[] = [
  { id: "dossier", label: "Market Dossier", icon: Compass },
  { id: "history", label: "Saved History", icon: History },
  { id: "architecture", label: "Graph Architecture", icon: GitBranch },
  { id: "account", label: "Account & Settings", icon: Settings },
];

export function TopNavMenu({
  activePage,
  onSelectPage,
  theme,
  onToggleTheme,
  sidebarOpen,
  onToggleSidebar,
  user,
  onOpenAuth,
  onLogout,
}: TopNavMenuProps) {
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setAccountMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const initials = user
    ? user.name
        .split(/\s+/)
        .slice(0, 2)
        .map((p) => p[0]?.toUpperCase() || "")
        .join("")
    : "";

  return (
    <header className="sticky top-0 z-30 border-b border-[var(--border-hairline)] bg-[var(--bg-surface)]/95 backdrop-blur-sm">
      <div className="px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-3">
        {/* Left: Sidebar toggle + Navigation Menu */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onToggleSidebar}
            title={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            className="inline-flex items-center justify-center h-9 w-9 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] text-[var(--ink-primary)] hover:border-[var(--accent-copper)] transition shrink-0"
          >
            <Menu className="h-4 w-4" />
          </button>

          <nav
            aria-label="Primary menu"
            className="hidden md:flex items-center gap-1"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activePage === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectPage(item.id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md font-mono text-[11px] font-medium uppercase tracking-wider transition ${
                    isActive
                      ? "bg-[#C85A32] text-[#FCF9F2] shadow-sm"
                      : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] hover:bg-[var(--bg-surface-alt)]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="md:hidden inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-[var(--border-strong)] font-mono text-[11px] uppercase tracking-wider text-[var(--ink-primary)]"
          >
            {mobileMenuOpen ? <X className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            Menu
          </button>
        </div>

        {/* Right: Dark/Light Theme Toggle + Auth Actions */}
        <div className="flex items-center gap-2 shrink-0" ref={menuRef}>
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] text-[var(--ink-primary)] hover:border-[var(--accent-copper)] font-mono text-[11px] uppercase tracking-wider transition"
          >
            {theme === "light" ? (
              <>
                <Moon className="h-3.5 w-3.5 text-[var(--accent-copper)]" />
                <span className="hidden sm:inline">Dark</span>
              </>
            ) : (
              <>
                <Sun className="h-3.5 w-3.5 text-amber-400" />
                <span className="hidden sm:inline">Light</span>
              </>
            )}
          </button>

          {user ? (
            <div className="relative">
              <button
                type="button"
                onClick={() => setAccountMenuOpen((o) => !o)}
                className="inline-flex items-center gap-2 pl-2 pr-2.5 py-1 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] hover:border-[var(--accent-copper)] transition"
              >
                <span className="h-6 w-6 rounded-sm bg-[#C85A32] text-[#FCF9F2] font-mono text-[10px] font-bold flex items-center justify-center">
                  {initials || "U"}
                </span>
                <span className="hidden sm:inline text-xs font-semibold text-[var(--ink-primary)] max-w-[120px] truncate">
                  {user.name}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
              </button>

              {accountMenuOpen && (
                <div className="absolute right-0 mt-2 w-60 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface)] shadow-lg py-2 z-50">
                  <div className="px-3.5 py-2 border-b border-[var(--border-hairline)]">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--ink-primary)]">
                      <UserCheck className="h-3.5 w-3.5 text-[var(--accent-forest)]" />
                      <span className="truncate">{user.name}</span>
                    </div>
                    <p className="font-mono text-[10px] text-[var(--ink-muted)] truncate mt-0.5">
                      {user.email}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setAccountMenuOpen(false);
                      onSelectPage("account");
                    }}
                    className="w-full text-left px-3.5 py-2 text-xs text-[var(--ink-secondary)] hover:bg-[var(--bg-surface-alt)] flex items-center gap-2"
                  >
                    <Settings className="h-3.5 w-3.5" />
                    Account &amp; Theme Settings
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setAccountMenuOpen(false);
                      onLogout();
                    }}
                    className="w-full text-left px-3.5 py-2 text-xs font-semibold text-[#C85A32] hover:bg-[var(--accent-copper-soft)] flex items-center gap-2"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out / Log Out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => onOpenAuth("login")}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] hover:border-[var(--ink-primary)] font-mono text-[11px] font-medium uppercase tracking-wider text-[var(--ink-primary)] transition"
              >
                <LogIn className="h-3.5 w-3.5" />
                <span>Sign In</span>
              </button>
              <button
                type="button"
                onClick={() => onOpenAuth("signup")}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-[#C85A32] hover:bg-[#B44D27] font-mono text-[11px] font-semibold uppercase tracking-wider text-[#FCF9F2] transition"
              >
                <UserPlus className="h-3.5 w-3.5" />
                <span>Sign Up</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Responsive Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectPage(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-2 px-3 py-2 rounded-md font-mono text-xs uppercase tracking-wider ${
                  isActive
                    ? "bg-[#C85A32] text-[#FCF9F2]"
                    : "text-[var(--ink-secondary)] hover:bg-[var(--bg-surface-alt)]"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      )}
    </header>
  );
}
