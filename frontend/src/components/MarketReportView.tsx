import { useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  Check,
  Copy,
  Download,
  ExternalLink,
  FileJson,
  FileText,
  Info,
  Plus,
  Search,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  ConfidenceLevel,
  HiringOutlookCategory,
  JobPosting,
  MarketReport,
  ThemeMode,
} from "../types/scout";

interface MarketReportViewProps {
  report: MarketReport;
  markdown: string;
  jobs: JobPosting[];
  theme: ThemeMode;
  onNewAnalysis: () => void;
}

const CHART_TOOLTIP_STYLE = {
  backgroundColor: "#111614",
  border: "1px solid #2A3530",
  borderRadius: "6px",
  color: "#F6F3EC",
  fontSize: "12px",
  fontFamily: '"JetBrains Mono", monospace',
};

function ConfidenceBadge({
  level,
  dark = false,
}: {
  level: ConfidenceLevel;
  dark?: boolean;
}) {
  const lightStyles: Record<ConfidenceLevel, string> = {
    High: "bg-[var(--accent-forest-soft)] text-[var(--accent-forest)] border-[var(--accent-forest)]/30",
    Medium: "bg-amber-500/10 text-amber-600 dark:text-amber-300 border-amber-500/40",
    Low: "bg-[var(--accent-copper-soft)] text-[var(--accent-copper)] border-[var(--accent-copper)]/40",
  };
  const darkStyles: Record<ConfidenceLevel, string> = {
    High: "bg-emerald-950/80 text-emerald-300 border-emerald-700/50",
    Medium: "bg-amber-950/70 text-amber-300 border-amber-700/50",
    Low: "bg-[#2C1812] text-[#F19A7B] border-[#C85A32]/50",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-sm font-mono text-[10px] font-semibold uppercase tracking-wider border ${
        dark ? darkStyles[level] : lightStyles[level]
      }`}
    >
      {level} Confidence
    </span>
  );
}

function OutlookBadge({ category }: { category: HiringOutlookCategory }) {
  const styles: Record<HiringOutlookCategory, string> = {
    Favourable: "bg-emerald-950 text-emerald-200 border-emerald-700/60",
    Competitive: "bg-[#2A2213] text-[#F4CA7B] border-[#C98A2C]/60",
    "Hard to fill": "bg-[#311710] text-[#F7A78B] border-[#C85A32]/60",
  };
  return (
    <span
      className={`inline-flex items-center px-3.5 py-1.5 rounded-sm font-mono text-xs font-bold uppercase tracking-wider border ${styles[category]}`}
    >
      {category}
    </span>
  );
}

function formatMoney(amount: number | null, currency: string): string {
  if (amount === null || amount === undefined) return "Insufficient Data";
  return `${currency} ${Math.round(amount).toLocaleString()}`;
}

function downloadBlob(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function MarketReportView({
  report,
  markdown,
  jobs,
  theme,
  onNewAnalysis,
}: MarketReportViewProps) {
  const [copied, setCopied] = useState(false);
  const [jobSearch, setJobSearch] = useState("");

  const gridStroke = theme === "dark" ? "#26312C" : "#E2DDD2";
  const axisTickColor = theme === "dark" ? "#9BA59F" : "#4A524D";
  const primaryTickColor = theme === "dark" ? "#F2EFE7" : "#141816";

  const {
    demand_analysis: demand,
    compensation_analysis: comp,
    skills_analysis: skills,
    hiring_outlook: outlook,
    recommendations: rec,
    run_notes: notes,
  } = report;

  const filteredJobs = useMemo(() => {
    const q = jobSearch.trim().toLowerCase();
    if (!q) return jobs.slice(0, 50);
    return jobs
      .filter(
        (j) =>
          j.title.toLowerCase().includes(q) ||
          (j.company || "").toLowerCase().includes(q) ||
          (j.location || "").toLowerCase().includes(q)
      )
      .slice(0, 50);
  }, [jobs, jobSearch]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard blocked fallback ignored
    }
  };

  const slug = `${report.role}-${report.location}`
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

  return (
    <div className="space-y-6">
      {/* Editorial Dossier Masthead */}
      <div className="editorial-card rounded-lg p-6 sm:p-8 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-5 pb-6 border-b border-[var(--border-hairline)]">
          <div>
            <div className="flex flex-wrap items-center gap-2.5 font-mono text-[10px] uppercase tracking-[0.2em]">
              <span className="text-[var(--accent-copper)] font-semibold">
                TALENT MARKET BRIEF
              </span>
              <span className="text-[var(--border-strong)]">/</span>
              <span className="text-[var(--ink-secondary)]">
                {new Date(report.generated_at).toLocaleString()}
              </span>
              <span className="text-[var(--border-strong)]">/</span>
              <span className="text-[var(--ink-secondary)]">{report.currency} ANNUAL</span>
            </div>
            <h2 className="font-display text-3xl sm:text-5xl text-[var(--ink-primary)] mt-2 tracking-tight leading-none">
              {report.role} — <span className="italic">{report.location}</span>
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() =>
                downloadBlob(
                  JSON.stringify(report, null, 2),
                  `${slug}-report.json`,
                  "application/json"
                )
              }
              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] hover:border-[var(--ink-primary)] px-3 py-2 font-mono text-[11px] font-medium text-[var(--ink-primary)] transition"
            >
              <FileJson className="h-3.5 w-3.5 text-[var(--accent-copper)]" />
              Download JSON
            </button>
            <button
              type="button"
              onClick={() =>
                downloadBlob(markdown, `${slug}-report.md`, "text/markdown")
              }
              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] hover:border-[var(--ink-primary)] px-3 py-2 font-mono text-[11px] font-medium text-[var(--ink-primary)] transition"
            >
              <FileText className="h-3.5 w-3.5 text-[var(--accent-forest)]" />
              Download Markdown
            </button>
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--bg-surface-alt)] hover:border-[var(--ink-primary)] px-3 py-2 font-mono text-[11px] font-medium text-[var(--ink-primary)] transition"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-[var(--accent-forest)]" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5 text-[var(--ink-secondary)]" />
                  Copy Report
                </>
              )}
            </button>
            <button
              type="button"
              onClick={onNewAnalysis}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#111614] hover:bg-[#1E2824] dark:bg-[#E07A55] dark:hover:bg-[#CE6A46] dark:text-[#0B0F0D] px-3.5 py-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-[#FCF9F2] transition"
            >
              <Plus className="h-3.5 w-3.5" />
              New Analysis
            </button>
          </div>
        </div>

        {/* Hairline-divided 4-Column Ticker Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[var(--border-hairline)] pt-6">
          <div className="py-3 sm:py-0 sm:pr-6">
            <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-secondary)]">
              <span>Total Unique Postings</span>
              <TrendingUp className="h-3.5 w-3.5 text-[var(--accent-copper)]" />
            </div>
            <div className="mt-2 font-mono text-3xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {demand.total_unique_postings}
            </div>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {demand.duplicates_removed} duplicates removed ({demand.recency_last_7d} in last 7d)
            </p>
          </div>

          <div className="py-3 sm:py-0 sm:px-6">
            <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-secondary)]">
              <span>Employers Hiring</span>
              <Building2 className="h-3.5 w-3.5 text-[var(--accent-forest)]" />
            </div>
            <div className="mt-2 font-mono text-3xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {demand.unique_employers_count}
            </div>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {demand.undisclosed_employer_count} postings with undisclosed employer
            </p>
          </div>

          <div className="py-3 sm:py-0 sm:px-6">
            <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-secondary)]">
              <span>Salary Disclosure Rate</span>
              <Download className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
            </div>
            <div className="mt-2 font-mono text-3xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {comp.disclosure_rate_pct.toFixed(1)}%
            </div>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {comp.salary_records_used} of {comp.total_postings} postings disclosed
            </p>
          </div>

          <div className="py-3 sm:py-0 sm:pl-6">
            <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.16em] text-[var(--ink-secondary)]">
              <span>Median Annual Salary</span>
              <Wallet className="h-3.5 w-3.5 text-[var(--accent-forest)]" />
            </div>
            <div
              className={`mt-2 font-mono font-semibold text-[var(--ink-primary)] tabular-nums ${
                !comp.insufficient_data ? "text-2xl" : "text-xl"
              }`}
            >
              {!comp.insufficient_data
                ? formatMoney(comp.median_salary, comp.currency)
                : "Insufficient Data"}
            </div>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              {!comp.insufficient_data && comp.middle_50_range
                ? `IQR: ${Math.round(comp.middle_50_range[0]).toLocaleString()} - ${Math.round(comp.middle_50_range[1]).toLocaleString()}`
                : `${comp.salary_records_used} usable disclosed records`}
            </p>
          </div>
        </div>

        {/* Warnings Banner */}
        {notes.warnings.length > 0 && (
          <div className="mt-6 rounded-md border border-[var(--accent-copper)]/40 bg-[var(--accent-copper-soft)] px-4 py-3 text-xs text-[var(--ink-primary)] space-y-1">
            <div className="flex items-center gap-1.5 font-mono uppercase tracking-wider font-semibold text-[var(--accent-copper)]">
              <AlertTriangle className="h-3.5 w-3.5" />
              Data Quality &amp; Sample Notices
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {notes.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Executive Summary + Obsidian Hiring Outlook */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 editorial-card rounded-lg p-6 sm:p-7 flex flex-col justify-between">
          <div>
            <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-copper)]">
              01 / EXECUTIVE SUMMARY
            </span>
            <p className="mt-4 font-display text-2xl sm:text-[26px] leading-snug text-[var(--ink-primary)]">
              {report.executive_summary}
            </p>
          </div>
          <div className="mt-6 pt-4 border-t border-[var(--border-hairline)] flex items-center justify-between font-mono text-[11px] text-[var(--ink-muted)]">
            <span>SOURCE: {notes.jobs_source_used.toUpperCase()}</span>
            <span>THREAD: {report.thread_id}</span>
          </div>
        </div>

        <div className="lg:col-span-5 obsidian-card rounded-lg p-6 sm:p-7 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-[#9AA49E]">
                02 / HIRING OUTLOOK
              </span>
              <ConfidenceBadge level={outlook.confidence} dark />
            </div>
            <div className="mt-4">
              <OutlookBadge category={outlook.category} />
            </div>
            <p className="mt-4 text-sm leading-relaxed text-[#E3DFD5]">
              {outlook.one_line_reason}
            </p>
          </div>
          <div className="mt-5 pt-4 border-t border-[#26302C] flex items-start gap-2 text-[11px] text-[#8D9791]">
            <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-[#E07A55]" />
            <span>{outlook.supply_data_caveat}</span>
          </div>
        </div>
      </div>

      {/* 4 Recharts Analytics Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="editorial-card rounded-lg p-6">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--border-hairline)]">
            <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)]">
              Job Postings by Top Employers
            </h3>
            <ConfidenceBadge level={demand.confidence} />
          </div>
          {demand.top_employers.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={demand.top_employers.slice(0, 8)}
                  layout="vertical"
                  margin={{ top: 5, right: 20, left: 10, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: axisTickColor }} />
                  <YAxis
                    type="category"
                    dataKey="employer"
                    width={130}
                    tick={{ fontSize: 11, fill: primaryTickColor }}
                  />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Bar dataKey="count" name="Postings" fill="#2A7B62" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center font-mono text-xs text-[var(--ink-muted)]">
              No named employer postings available to chart.
            </div>
          )}
        </div>

        <div className="editorial-card rounded-lg p-6">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--border-hairline)]">
            <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)]">
              Top Requested Skills (% of Postings)
            </h3>
            <ConfidenceBadge level={skills.confidence} />
          </div>
          {skills.top_skills.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={skills.top_skills.slice(0, 10)}
                  margin={{ top: 5, right: 20, left: 0, bottom: 30 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis
                    dataKey="skill"
                    angle={-25}
                    textAnchor="end"
                    interval={0}
                    tick={{ fontSize: 11, fill: primaryTickColor }}
                  />
                  <YAxis unit="%" tick={{ fontSize: 11, fill: axisTickColor }} />
                  <Tooltip
                    contentStyle={CHART_TOOLTIP_STYLE}
                    formatter={(value: number, _name: string, props: { payload?: { count?: number } }) => [
                      `${value}% (${props?.payload?.count ?? 0} postings)`,
                      "Frequency",
                    ]}
                  />
                  <Bar dataKey="percentage" fill="#E07A55" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center font-mono text-xs text-[var(--ink-muted)]">
              No tracked skills detected in posting descriptions.
            </div>
          )}
        </div>

        <div className="editorial-card rounded-lg p-6">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--border-hairline)]">
            <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)]">
              Disclosed Salary Distribution ({comp.currency} Annual)
            </h3>
            <ConfidenceBadge level={comp.confidence} />
          </div>
          {comp.salary_buckets.length > 0 && !comp.insufficient_data ? (
            <>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comp.salary_buckets}>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                    <XAxis dataKey="range_label" tick={{ fontSize: 10, fill: axisTickColor }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: axisTickColor }} />
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Postings" fill="#D49B38" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 grid grid-cols-3 divide-x divide-[var(--border-hairline)] editorial-subsurface rounded-md p-2.5 text-center text-xs">
                <div>
                  <span className="font-mono text-[10px] uppercase text-[var(--ink-muted)] block">
                    25th Pct (Q1)
                  </span>
                  <span className="font-mono font-semibold text-[var(--ink-primary)]">
                    {formatMoney(comp.percentile_25, comp.currency)}
                  </span>
                </div>
                <div>
                  <span className="font-mono text-[10px] uppercase text-[var(--ink-muted)] block">
                    Median
                  </span>
                  <span className="font-mono font-semibold text-[var(--ink-primary)]">
                    {formatMoney(comp.median_salary, comp.currency)}
                  </span>
                </div>
                <div>
                  <span className="font-mono text-[10px] uppercase text-[var(--ink-muted)] block">
                    75th Pct (Q3)
                  </span>
                  <span className="font-mono font-semibold text-[var(--ink-primary)]">
                    {formatMoney(comp.percentile_75, comp.currency)}
                  </span>
                </div>
              </div>
            </>
          ) : (
            <div className="h-64 flex flex-col items-center justify-center text-center px-6 text-xs text-[var(--ink-secondary)]">
              <p className="font-mono font-semibold text-[var(--ink-primary)]">
                Insufficient employer-disclosed salary records
              </p>
              <p className="mt-1.5 text-[var(--ink-muted)]">{comp.confidence_reason}</p>
            </div>
          )}
        </div>

        <div className="editorial-card rounded-lg p-6">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--border-hairline)]">
            <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[var(--ink-primary)]">
              Posting Trends &amp; Recency
            </h3>
            <span className="font-mono text-[11px] text-[var(--ink-secondary)]">
              7d: {demand.recency_last_7d} | 30d: {demand.recency_last_30d}
            </span>
          </div>
          {demand.posting_trend.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={demand.posting_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: axisTickColor }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: axisTickColor }} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Area
                    type="monotone"
                    dataKey="count"
                    name="Postings"
                    stroke="#2A7B62"
                    fill={theme === "dark" ? "#163D30" : "#D4E4DC"}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center font-mono text-xs text-[var(--ink-muted)]">
              Posting timestamps were not disclosed in source records.
            </div>
          )}
        </div>
      </div>

      {/* Insights & Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 editorial-card rounded-lg p-6">
          <h3 className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-[var(--ink-primary)] pb-3 border-b border-[var(--border-hairline)] mb-4">
            Evidence-Backed Insights
          </h3>
          <div className="space-y-3">
            {report.insights.map((ins, idx) => (
              <div
                key={idx}
                className="editorial-subsurface rounded-md p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-[var(--ink-primary)]">
                    {ins.title}
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] text-[var(--ink-secondary)]">
                      {ins.evidence_count}/{ins.sample_size} records
                    </span>
                    <ConfidenceBadge level={ins.confidence} />
                  </div>
                </div>
                <p className="text-sm text-[var(--ink-primary)] mt-1.5">{ins.finding}</p>
                <p className="text-xs text-[var(--ink-muted)] mt-1">{ins.explanation}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-4 editorial-card rounded-lg p-6 space-y-4">
          <h3 className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-[var(--ink-primary)] pb-3 border-b border-[var(--border-hairline)]">
            Hiring Recommendations
          </h3>
          <div>
            <span className="font-mono text-[10px] uppercase tracking-wider text-[var(--ink-muted)]">
              Suggested Title
            </span>
            <p className="text-sm font-semibold text-[var(--ink-primary)] mt-0.5">
              {rec.suggested_job_title}
            </p>
            {rec.alternative_titles.length > 0 && (
              <p className="text-xs text-[var(--ink-secondary)] mt-1">
                Alternatives: {rec.alternative_titles.join(", ")}
              </p>
            )}
          </div>
          <div>
            <span className="font-mono text-[10px] uppercase tracking-wider text-[var(--ink-muted)]">
              Recommended Salary Band
            </span>
            <p className="text-sm font-medium text-[var(--ink-primary)] mt-0.5">
              {rec.suggested_salary_band}
            </p>
          </div>
          <div>
            <span className="font-mono text-[10px] uppercase tracking-wider text-[var(--ink-muted)]">
              Skills to Emphasize in JD
            </span>
            <div className="flex flex-wrap gap-1.5 mt-2">
              {rec.top_skills_to_emphasize.length > 0 ? (
                rec.top_skills_to_emphasize.map((sk) => (
                  <span
                    key={sk}
                    className="px-2.5 py-0.5 rounded-sm bg-[#111614] dark:bg-[#24302B] text-[#FCF9F2] font-mono text-[11px]"
                  >
                    {sk}
                  </span>
                ))
              ) : (
                <span className="text-xs text-[var(--ink-muted)]">Insufficient data</span>
              )}
            </div>
          </div>
          <div>
            <span className="font-mono text-[10px] uppercase tracking-wider text-[var(--ink-muted)]">
              Sourcing Notes
            </span>
            <ul className="mt-1.5 space-y-1.5 text-xs text-[var(--ink-secondary)] list-disc pl-4">
              {rec.sourcing_notes.map((n, idx) => (
                <li key={idx}>{n}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {/* Run Audit Trail & Limitations */}
      <div className="editorial-card rounded-lg p-6">
        <h3 className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-[var(--ink-primary)] pb-3 border-b border-[var(--border-hairline)] mb-4">
          Run Audit Trail &amp; Data Limitations
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs editorial-subsurface rounded-md p-4 mb-4 font-mono">
          <div>
            <span className="text-[10px] text-[var(--ink-muted)] block uppercase">Fetch Attempts</span>
            <span className="font-semibold text-[var(--ink-primary)]">
              {notes.fetch_attempts} (Retries: {notes.broadening_retries_used}/2)
            </span>
          </div>
          <div>
            <span className="text-[10px] text-[var(--ink-muted)] block uppercase">Batches Processed</span>
            <span className="font-semibold text-[var(--ink-primary)]">{notes.batches_processed}</span>
          </div>
          <div>
            <span className="text-[10px] text-[var(--ink-muted)] block uppercase">Jobs API Source</span>
            <span className="font-semibold text-[var(--ink-primary)]">{notes.jobs_source_used}</span>
          </div>
          <div>
            <span className="text-[10px] text-[var(--ink-muted)] block uppercase">LLM Provider</span>
            <span className="font-semibold text-[var(--ink-primary)]">
              {notes.llm_provider_used || "Deterministic fallback"}
            </span>
          </div>
        </div>

        <ul className="list-disc pl-5 text-xs text-[var(--ink-secondary)] space-y-1">
          {notes.limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
          {notes.assumptions.map((a, i) => (
            <li key={`a-${i}`}>{a}</li>
          ))}
        </ul>
      </div>

      {/* Collected Job Postings Table */}
      <div className="editorial-card rounded-lg p-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4 pb-3 border-b border-[var(--border-hairline)]">
          <div>
            <h3 className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-[var(--ink-primary)]">
              Collected Job Postings ({jobs.length})
            </h3>
            <p className="text-xs text-[var(--ink-muted)] mt-0.5">
              Showing up to 50 deduplicated records supporting this brief.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="h-3.5 w-3.5 text-[var(--ink-muted)] absolute left-3 top-2.5" />
            <input
              type="text"
              value={jobSearch}
              onChange={(e) => setJobSearch(e.target.value)}
              placeholder="Filter title, company, location..."
              className="editorial-input w-full rounded-md pl-8 pr-3 py-1.5 text-xs focus:outline-none focus:border-[var(--ink-primary)]"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-hairline)] text-[var(--ink-muted)] font-mono uppercase text-[10px]">
              <tr>
                <th className="py-2.5 pr-4">Job Title</th>
                <th className="py-2.5 pr-4">Company</th>
                <th className="py-2.5 pr-4">Location</th>
                <th className="py-2.5 pr-4">Disclosed Salary</th>
                <th className="py-2.5 pr-4">Posted</th>
                <th className="py-2.5 text-right">Link</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              {filteredJobs.map((job) => (
                <tr key={job.job_id} className="hover:bg-[var(--bg-surface-alt)]/60">
                  <td className="py-2.5 pr-4 font-semibold text-[var(--ink-primary)]">{job.title}</td>
                  <td className="py-2.5 pr-4 text-[var(--ink-secondary)]">
                    {job.company || <span className="text-[var(--ink-muted)] italic">Undisclosed</span>}
                  </td>
                  <td className="py-2.5 pr-4 text-[var(--ink-secondary)]">{job.location || "—"}</td>
                  <td className="py-2.5 pr-4 font-mono text-[var(--ink-primary)] tabular-nums">
                    {job.salary_min || job.salary_max
                      ? `${job.salary_currency || ""} ${Math.round(job.salary_min || 0).toLocaleString()} - ${Math.round(job.salary_max || job.salary_min || 0).toLocaleString()}${job.salary_is_predicted ? " (predicted)" : ""}`
                      : "Undisclosed"}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-[var(--ink-muted)]">
                    {job.posted_at ? new Date(job.posted_at).toLocaleDateString() : "—"}
                  </td>
                  <td className="py-2.5 text-right">
                    {job.url ? (
                      <a
                        href={job.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-mono text-[var(--accent-copper)] hover:underline"
                      >
                        View <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
              {filteredJobs.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-6 text-center font-mono text-xs text-[var(--ink-muted)]">
                    No job postings match the filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
