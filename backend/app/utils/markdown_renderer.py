"""Deterministic Markdown renderer for validated MarketReport objects."""

from __future__ import annotations

from app.schemas.report import MarketReport


def _fmt_money(amount: float | None, currency: str) -> str:
    if amount is None:
        return "N/A"
    if currency == "INR":
        return f"INR {amount:,.0f}"
    return f"{currency} {amount:,.0f}"


def render_report_markdown(report: MarketReport) -> str:
    """Render a validated MarketReport into structured Markdown."""
    demand = report.demand_analysis
    comp = report.compensation_analysis
    skills = report.skills_analysis
    outlook = report.hiring_outlook
    rec = report.recommendations
    notes = report.run_notes

    lines: list[str] = [
        f"# Talent Market Brief: {report.role} — {report.location}",
        "",
        f"- **Report ID:** `{report.report_id}`",
        f"- **Thread ID:** `{report.thread_id}`",
        f"- **Generated At:** {report.generated_at}",
        f"- **Reporting Currency:** {report.currency} (annualized)",
        "",
        "## 1. Executive Summary",
        "",
        report.executive_summary,
        "",
        "## 2. Hiring Outlook",
        "",
        f"- **Classification:** **{outlook.category}** (Confidence: `{outlook.confidence}`)",
        f"- **Rationale:** {outlook.one_line_reason}",
        f"- **Supply Caveat:** {outlook.supply_data_caveat}",
        "",
        "## 3. Evidence-Backed Insights",
        "",
    ]

    for insight in report.insights:
        lines.extend(
            [
                f"### {insight.title} (`{insight.confidence}` Confidence)",
                f"- **Finding:** {insight.finding}",
                f"- **Evidence:** {insight.evidence_count} / {insight.sample_size} postings",
                f"- **Explanation:** {insight.explanation}",
                "",
            ]
        )

    lines.extend(
        [
            "## 4. Demand & Employer Volume",
            "",
            f"- **Total Unique Postings:** {demand.total_unique_postings}",
            f"- **Raw Postings Fetched:** {demand.total_raw_postings} ({demand.duplicates_removed} duplicates removed)",
            f"- **Unique Named Employers:** {demand.unique_employers_count} ({demand.undisclosed_employer_count} undisclosed)",
            f"- **Recency:** {demand.recency_last_24h} in last 24h | {demand.recency_last_7d} in last 7d | {demand.recency_last_14d} in last 14d | {demand.recency_last_30d} in last 30d",
            f"- **Demand Confidence:** `{demand.confidence}` — {demand.confidence_reason}",
            "",
        ]
    )

    if demand.top_employers:
        lines.extend(["| Employer | Open Postings | Share (%) |", "|---|---:|---:|"])
        for emp in demand.top_employers[:10]:
            lines.append(f"| {emp.employer} | {emp.count} | {emp.share_pct:.1f}% |")
        lines.append("")

    lines.extend(
        [
            "## 5. Compensation Analysis",
            "",
            f"- **Salary Records Used:** {comp.salary_records_used} / {comp.total_postings} ({comp.disclosure_rate_pct:.1f}% disclosed)",
            f"- **Predicted Salaries Excluded:** {comp.predicted_salaries_excluded}",
            f"- **Unusable Salaries Excluded:** {comp.unusable_salaries_excluded}",
            f"- **Confidence:** `{comp.confidence}` — {comp.confidence_reason}",
        ]
    )
    if not comp.insufficient_data:
        m50 = (
            f"{_fmt_money(comp.middle_50_range[0], comp.currency)} – {_fmt_money(comp.middle_50_range[1], comp.currency)}"
            if comp.middle_50_range
            else "N/A"
        )
        lines.extend(
            [
                f"- **Minimum Disclosed:** {_fmt_money(comp.min_salary, comp.currency)}",
                f"- **25th Percentile (Q1):** {_fmt_money(comp.percentile_25, comp.currency)}",
                f"- **Median (50th Percentile):** {_fmt_money(comp.median_salary, comp.currency)}",
                f"- **75th Percentile (Q3):** {_fmt_money(comp.percentile_75, comp.currency)}",
                f"- **Middle 50% Range:** {m50}",
                f"- **Maximum Disclosed:** {_fmt_money(comp.max_salary, comp.currency)}",
            ]
        )
    else:
        lines.append("- **Summary:** Insufficient employer-disclosed salary data to compute reliable percentiles.")

    if comp.conversion_notes:
        lines.append("- **Normalization & Conversion Notes:**")
        for note in comp.conversion_notes:
            lines.append(f"  - {note}")
    lines.append("")

    lines.extend(
        [
            "## 6. Top Requested Skills",
            "",
            f"- **Postings with Descriptions:** {skills.postings_with_descriptions} / {skills.total_postings}",
            f"- **Confidence:** `{skills.confidence}` — {skills.confidence_reason}",
            "",
        ]
    )
    if skills.top_skills:
        lines.extend(["| Skill | Postings Mentioning | Share (%) |", "|---|---:|---:|"])
        for sk in skills.top_skills[:15]:
            lines.append(f"| {sk.skill} | {sk.count} | {sk.percentage:.1f}% |")
        lines.append("")
    else:
        lines.append("No skills could be extracted from the available posting descriptions.\n")

    lines.extend(
        [
            "## 7. Recommendations",
            "",
            f"- **Suggested Job Title:** {rec.suggested_job_title}",
            f"- **Alternative Titles:** {', '.join(rec.alternative_titles) if rec.alternative_titles else 'None'}",
            f"- **Suggested Salary Band:** {rec.suggested_salary_band}",
            f"- **Top Skills to Emphasize:** {', '.join(rec.top_skills_to_emphasize) if rec.top_skills_to_emphasize else 'Insufficient description data'}",
        ]
    )
    for note in rec.sourcing_notes:
        lines.append(f"- **Sourcing Note:** {note}")

    lines.extend(
        [
            "",
            "## 8. Run Notes & Data Limitations",
            "",
            f"- **Request ID:** `{notes.request_id}`",
            f"- **Fetch Attempts:** {notes.fetch_attempts} (Broadening Retries: {notes.broadening_retries_used})",
            f"- **Batches Processed:** {notes.batches_processed}",
            f"- **Jobs Source:** {notes.jobs_source_used}",
            f"- **LLM Provider:** {notes.llm_provider_used or 'Deterministic fallback (no LLM key configured)'}",
            f"- **Queries Executed:** {', '.join(notes.search_queries_executed) if notes.search_queries_executed else 'None'}",
        ]
    )

    if notes.clarification_questions:
        lines.append("- **Clarification Q&A:**")
        for q in notes.clarification_questions:
            qid = q.get("id", "")
            qtext = q.get("question", "")
            ans = notes.clarification_answers.get(qid, "(no answer)")
            lines.append(f"  - *{qtext}* -> {ans}")

    if notes.warnings:
        lines.append("- **Warnings:**")
        for w in notes.warnings:
            lines.append(f"  - {w}")

    if notes.errors:
        lines.append("- **Errors:**")
        for e in notes.errors:
            lines.append(f"  - {e}")

    if notes.limitations:
        lines.append("- **Limitations:**")
        for lim in notes.limitations:
            lines.append(f"  - {lim}")

    lines.append("")
    return "\n".join(lines)
