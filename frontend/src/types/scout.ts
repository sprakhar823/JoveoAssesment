export type ConfidenceLevel = "High" | "Medium" | "Low";
export type HiringOutlookCategory = "Favourable" | "Competitive" | "Hard to fill";
export type WorkMode = "any" | "remote" | "hybrid" | "onsite";
export type ThemeMode = "light" | "dark";
export type NavPage = "dossier" | "history" | "architecture" | "account";

export interface UserProfile {
  user_id: string;
  name: string;
  email: string;
  role_title?: string | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface HiringRequestPayload {
  role: string;
  location: string;
  seniority?: string;
  experience?: string;
  employment_type?: string;
  work_mode: WorkMode;
  currency: string;
  additional_requirements?: string;
  require_plan_approval: boolean;
}

export interface ClarificationQuestion {
  id: string;
  question: string;
  placeholder?: string;
  suggestions?: string[];
}

export interface SearchQuerySpec {
  what: string;
  where?: string | null;
  country: string;
  max_days_old?: number | null;
  full_time?: boolean | null;
  permanent?: boolean | null;
  rationale?: string;
}

export interface SearchPlan {
  primary_title: string;
  alternative_titles: string[];
  keywords: string[];
  location: string;
  location_scope: string;
  country_code: string;
  experience_band?: string | null;
  date_range_days: number;
  target_postings: number;
  broadening_strategy: string[];
  planned_queries: SearchQuerySpec[];
}

export interface InterruptPayload {
  type: "clarification" | "plan_approval";
  thread_id: string;
  role?: string;
  location?: string;
  reasons?: string[];
  questions?: ClarificationQuestion[];
  search_plan?: SearchPlan;
}

export interface AnalysisStatus {
  analysis_id: string;
  thread_id: string;
  status:
    | "running"
    | "awaiting_clarification"
    | "awaiting_plan_approval"
    | "completed"
    | "failed";
  current_step: string;
  completed_steps: string[];
  fetch_attempts: number;
  broadening_retries: number;
  total_postings: number;
  interrupt_payload: InterruptPayload | null;
  report_ready: boolean;
  warnings: string[];
  errors: string[];
  created_at: string;
  updated_at: string;
}

export interface StartAnalysisResponse {
  analysis_id: string;
  thread_id: string;
  status: string;
  current_step: string;
  interrupt_payload: InterruptPayload | null;
  report_ready: boolean;
  warnings: string[];
  errors: string[];
}

export interface AnalysisHistoryItem {
  analysis_id: string;
  thread_id: string;
  role: string;
  location: string;
  status: string;
  total_postings: number;
  hiring_outlook?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SafeConfig {
  app_name: string;
  default_currency: string;
  supported_currencies: string[];
  min_sufficient_postings: number;
  max_broadening_retries: number;
  jobs_provider: string;
  adzuna_configured: boolean;
  llm_configured: boolean;
  llm_provider: string;
}

export interface EmployerCount {
  employer: string;
  count: number;
  share_pct: number;
}

export interface DateBucketCount {
  date: string;
  count: number;
}

export interface DemandAnalysis {
  total_unique_postings: number;
  total_raw_postings: number;
  duplicates_removed: number;
  unique_employers_count: number;
  undisclosed_employer_count: number;
  top_employers: EmployerCount[];
  recency_last_24h: number;
  recency_last_7d: number;
  recency_last_14d: number;
  recency_last_30d: number;
  recency_older_or_unknown: number;
  posting_trend: DateBucketCount[];
  confidence: ConfidenceLevel;
  confidence_reason: string;
}

export interface SalaryBucket {
  range_label: string;
  min_value: number;
  max_value: number;
  count: number;
}

export interface CompensationAnalysis {
  currency: string;
  period: "annual";
  salary_records_used: number;
  predicted_salaries_excluded: number;
  unusable_salaries_excluded: number;
  total_postings: number;
  disclosure_rate_pct: number;
  min_salary: number | null;
  max_salary: number | null;
  percentile_25: number | null;
  median_salary: number | null;
  percentile_75: number | null;
  middle_50_range: [number, number] | null;
  salary_buckets: SalaryBucket[];
  conversion_notes: string[];
  insufficient_data: boolean;
  confidence: ConfidenceLevel;
  confidence_reason: string;
}

export interface SkillFrequency {
  skill: string;
  count: number;
  percentage: number;
  sample_posting_ids: string[];
}

export interface SkillsAnalysis {
  postings_with_descriptions: number;
  total_postings: number;
  top_skills: SkillFrequency[];
  confidence: ConfidenceLevel;
  confidence_reason: string;
}

export interface InsightItem {
  category: string;
  title: string;
  finding: string;
  confidence: ConfidenceLevel;
  evidence_count: number;
  sample_size: number;
  explanation: string;
}

export interface HiringOutlook {
  category: HiringOutlookCategory;
  one_line_reason: string;
  confidence: ConfidenceLevel;
  supply_data_caveat: string;
}

export interface Recommendations {
  suggested_job_title: string;
  alternative_titles: string[];
  suggested_salary_band: string;
  top_skills_to_emphasize: string[];
  sourcing_notes: string[];
}

export interface RunNotes {
  request_id: string;
  thread_id: string;
  original_request: Record<string, unknown>;
  clarification_questions: Record<string, unknown>[];
  clarification_answers: Record<string, string>;
  search_plan: Record<string, unknown>;
  search_queries_executed: string[];
  raw_postings_fetched: number;
  unique_postings_analyzed: number;
  fetch_attempts: number;
  broadening_retries_used: number;
  batches_processed: number;
  llm_provider_used?: string | null;
  jobs_source_used: string;
  assumptions: string[];
  warnings: string[];
  errors: string[];
  limitations: string[];
}

export interface MarketReport {
  report_id: string;
  thread_id: string;
  generated_at: string;
  role: string;
  location: string;
  currency: string;
  executive_summary: string;
  hiring_outlook: HiringOutlook;
  demand_analysis: DemandAnalysis;
  compensation_analysis: CompensationAnalysis;
  skills_analysis: SkillsAnalysis;
  insights: InsightItem[];
  recommendations: Recommendations;
  run_notes: RunNotes;
}

export interface ReportEnvelope {
  analysis_id: string;
  thread_id: string;
  report: MarketReport;
  markdown: string;
}

export interface JobPosting {
  job_id: string;
  source: string;
  title: string;
  company?: string | null;
  location?: string | null;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_is_predicted: boolean;
  posted_at?: string | null;
  url?: string | null;
  contract_type?: string | null;
  category?: string | null;
}
