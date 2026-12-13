"""Skills extraction, alias canonicalization, and batch merging."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from app.analysis.confidence import score_confidence
from app.schemas.jobs import JobPosting
from app.schemas.report import SkillFrequency, SkillsAnalysis

# Canonical skill -> list of regex patterns (matched case-insensitively with clean boundaries)
SKILL_PATTERNS: dict[str, list[str]] = {
    "Python": [r"\bpython\b", r"\bpy\b"],
    "SQL": [r"\bsql\b", r"\bt-sql\b", r"\bpl/sql\b"],
    "PostgreSQL": [r"\bpostgresql\b", r"\bpostgres\b"],
    "MySQL": [r"\bmysql\b"],
    "Java": [r"\bjava\b"],
    "JavaScript": [r"\bjavascript\b", r"\bjs\b"],
    "TypeScript": [r"\btypescript\b", r"\bts\b"],
    "React": [r"\breact(?:\.js|js)?\b"],
    "Node.js": [r"\bnode(?:\.js|js)?\b"],
    "Angular": [r"\bangular(?:\.js|js)?\b"],
    "Next.js": [r"\bnext(?:\.js|js)\b"],
    "Go": [r"\bgolang\b", r"\bgo\s+programming\b"],
    "C++": [r"(?<!\w)c\+\+(?!\w)", r"\bcpp\b"],
    "C#": [r"(?<!\w)c#(?!\w)", r"\bcsharp\b"],
    "AWS": [r"\baws\b", r"\bamazon web services\b"],
    "Azure": [r"\bazure\b", r"\bmicrosoft azure\b"],
    "Google Cloud": [r"\bgcp\b", r"\bgoogle cloud\b"],
    "Docker": [r"\bdocker\b"],
    "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "Terraform": [r"\bterraform\b"],
    "CI/CD": [r"\bci/cd\b", r"\bcicd\b", r"\bgithub actions\b", r"\bjenkins\b"],
    "Git": [r"\bgit\b"],
    "Linux": [r"\blinux\b"],
    "Excel": [r"\bexcel\b", r"\bms excel\b", r"\bmicrosoft excel\b"],
    "Tableau": [r"\btableau\b"],
    "Power BI": [r"\bpower\s*bi\b", r"\bpowerbi\b"],
    "Looker": [r"\blooker\b"],
    "Data Analysis": [r"\bdata analysis\b", r"\bdata analytics\b", r"\banalytical skills\b"],
    "Statistics": [r"\bstatistics\b", r"\bstatistical\b", r"\bhypothesis testing\b", r"\ba/b testing\b"],
    "Machine Learning": [r"\bmachine learning\b", r"\bml\b"],
    "Deep Learning": [r"\bdeep learning\b", r"\bpytorch\b", r"\btensorflow\b"],
    "NLP": [r"\bnlp\b", r"\bnatural language processing\b"],
    "Pandas": [r"\bpandas\b"],
    "NumPy": [r"\bnumpy\b"],
    "Scikit-learn": [r"\bscikit-learn\b", r"\bsklearn\b"],
    "Spark": [r"\bapache spark\b", r"\bpyspark\b", r"\bspark\b"],
    "Snowflake": [r"\bsnowflake\b"],
    "BigQuery": [r"\bbigquery\b"],
    "Databricks": [r"\bdatabricks\b"],
    "Airflow": [r"\bairflow\b", r"\bapache airflow\b"],
    "Kafka": [r"\bkafka\b"],
    "ETL": [r"\betl\b", r"\belt\b", r"\bdata pipeline\b"],
    "MongoDB": [r"\bmongodb\b", r"\bmongo\b"],
    "Redis": [r"\bredis\b"],
    "FastAPI": [r"\bfastapi\b"],
    "Django": [r"\bdjango\b"],
    "Flask": [r"\bflask\b"],
    "Spring Boot": [r"\bspring boot\b", r"\bspring\b"],
    "REST APIs": [r"\brest\s*apis?\b", r"\brestful\b"],
    "GraphQL": [r"\bgraphql\b"],
    "Microservices": [r"\bmicroservices?\b"],
    "Communication": [r"\bcommunication\b", r"\bstakeholder management\b"],
    "Agile": [r"\bagile\b", r"\bscrum\b"],
    "R": [r"\br\s+programming\b", r"\brstudio\b", r"(?:^|[\s,/])r(?:[\s,/]|$)"],
}

_COMPILED_SKILL_REGEXES: dict[str, list[re.Pattern[str]]] = {
    canonical: [re.compile(pat, re.IGNORECASE) for pat in patterns]
    for canonical, patterns in SKILL_PATTERNS.items()
}


def extract_skills_from_text(text: str) -> set[str]:
    """Extract canonical skill names from text, returning a set (max 1 per skill)."""
    if not text:
        return set()
    found: set[str] = set()
    for canonical, regexes in _COMPILED_SKILL_REGEXES.items():
        if any(rx.search(text) for rx in regexes):
            found.add(canonical)
    return found


def extract_skills_batch(postings: list[JobPosting]) -> dict[str, object]:
    """Process a batch (<=200 postings) and return per-batch counts and evidence IDs.

    Guarantees each skill is counted at most once per posting.
    """
    counts: Counter[str] = Counter()
    evidence_ids: dict[str, list[str]] = defaultdict(list)
    with_descriptions = 0

    for posting in postings:
        if posting.description and posting.description.strip():
            with_descriptions += 1
        combined_text = f"{posting.title or ''}\n{posting.description or ''}"
        matched_skills = extract_skills_from_text(combined_text)
        for skill in matched_skills:
            counts[skill] += 1
            if len(evidence_ids[skill]) < 5:
                evidence_ids[skill].append(posting.job_id)

    return {
        "batch_size": len(postings),
        "with_descriptions": with_descriptions,
        "counts": dict(counts),
        "evidence_ids": dict(evidence_ids),
    }


def merge_skill_batches(
    batch_results: list[dict[str, object]],
    *,
    total_postings: int,
    top_n: int = 20,
) -> SkillsAnalysis:
    """Merge batch skill summaries into a unified SkillsAnalysis with batch consistency."""
    merged_counts: Counter[str] = Counter()
    merged_evidence: dict[str, list[str]] = defaultdict(list)
    total_with_desc = 0
    per_batch_top_sets: list[set[str]] = []

    for batch in batch_results:
        total_with_desc += int(batch.get("with_descriptions", 0))  # type: ignore[arg-type]
        batch_counts = batch.get("counts") or {}
        if isinstance(batch_counts, dict):
            ranked = sorted(batch_counts.items(), key=lambda x: x[1], reverse=True)
            per_batch_top_sets.append({k for k, _ in ranked[:5]})
            for skill, cnt in batch_counts.items():
                merged_counts[str(skill)] += int(cnt)

        batch_ev = batch.get("evidence_ids") or {}
        if isinstance(batch_ev, dict):
            for skill, ids in batch_ev.items():
                existing = merged_evidence[str(skill)]
                for jid in ids:
                    if len(existing) < 5 and jid not in existing:
                        existing.append(str(jid))

    # Measure consistency across batches via Jaccard overlap of top-5 skills
    consistency = 1.0
    non_empty_sets = [s for s in per_batch_top_sets if s]
    if len(non_empty_sets) >= 2:
        overlaps: list[float] = []
        base = non_empty_sets[0]
        for other in non_empty_sets[1:]:
            union = base | other
            overlaps.append(len(base & other) / len(union) if union else 1.0)
        consistency = sum(overlaps) / len(overlaps)

    top_skills = [
        SkillFrequency(
            skill=skill,
            count=count,
            percentage=round((count / total_postings) * 100.0, 1) if total_postings > 0 else 0.0,
            sample_posting_ids=merged_evidence.get(skill, []),
        )
        for skill, count in merged_counts.most_common(top_n)
    ]

    confidence, conf_reason = score_confidence(
        sample_size=total_postings,
        evidence_count=total_with_desc,
        batch_consistency=consistency,
    )

    return SkillsAnalysis(
        postings_with_descriptions=total_with_desc,
        total_postings=total_postings,
        top_skills=top_skills,
        confidence=confidence,
        confidence_reason=conf_reason,
    )


def analyze_skills(postings: list[JobPosting], *, batch_size: int = 200) -> SkillsAnalysis:
    """Convenience helper to analyze skills across postings in bounded batches."""
    if not postings:
        return merge_skill_batches([], total_postings=0)
    batches = [
        extract_skills_batch(postings[i : i + batch_size])
        for i in range(0, len(postings), batch_size)
    ]
    return merge_skill_batches(batches, total_postings=len(postings))
