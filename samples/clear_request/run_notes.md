# Run Notes — Data Analyst (Bangalore)

- **Data Mode:** Labeled Test Fixture (No live Adzuna API keys configured)
- **Request ID:** `sample_clear_01`
- **Thread ID:** `thr_sample_clear_01`
- **Original Request:** `{"role": "Data Analyst", "location": "Bangalore", "seniority": null, "experience": "2-4 years", "employment_type": "Full-time", "work_mode": "any", "currency": "INR", "additional_requirements": null}`
- **Fetch Attempts:** 1 (Broadening Retries: 0)
- **Raw Postings Fetched:** 36
- **Unique Postings Analyzed:** 12
- **Queries Executed:** `['in||data analyst||bangalore', 'in||business intelligence analyst||bangalore']`

## Execution Trace

- check_request_clarity marked is_request_clear=True.
- Clarification interrupt was skipped.
- Completed steps: intake_request, check_request_clarity, plan_search, fetch_job_postings, deduplicate_postings, check_posting_sufficiency, analyze_market, generate_market_brief, validate_output, finalize_report.

## Clarification Q&A

- None (request was clear; clarification interrupt skipped).

## Warnings & Limitations

- Warning: TEST FIXTURE DATA ONLY: Generated without live Adzuna credentials; records are labeled fixtures and do NOT represent live market research.
- Limitation: Job postings reflect active open demand only and do not measure candidate supply or applicant pool depth.
- Limitation: Skill frequencies rely on terms explicitly written in job titles and API description snippets.
