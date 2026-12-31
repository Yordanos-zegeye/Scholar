export type EligibilityOverall = "eligible" | "check_details" | "not_eligible";

export interface RuleCheck {
  rule: string;
  status: "pass" | "fail" | "unknown";
  detail: string;
}

export interface EligibilityResult {
  overall: EligibilityOverall;
  summary: string;
  checks: RuleCheck[];
}

export interface EvidenceItem {
  quote: string;
  verified_in_source: boolean;
}

export interface Scholarship {
  id: string;
  title: string;
  provider: string;
  authority_tier: "official_gov" | "university" | "foundation" | "aggregator" | string;
  summary: string;
  host_countries: string[];
  eligible_nationalities: string[];
  excluded_nationalities: string[];
  all_nationalities_eligible: boolean;
  degree_levels: string[];
  fields_of_study: string[];
  all_fields_eligible: boolean;
  funding_type: "full" | "tuition_only" | "partial" | "stipend_only" | "unknown" | string;
  funding_details: {
    covers_tuition?: boolean | null;
    covers_living_stipend?: boolean | null;
    stipend_amount_text?: string;
    covers_travel?: boolean | null;
    covers_insurance?: boolean | null;
    summary?: string;
  };
  requirements: {
    min_gpa_4scale?: number | null;
    min_gpa_text?: string;
    min_age?: number | null;
    max_age?: number | null;
    min_work_experience_years?: number | null;
    english_min?: {
      ielts?: number | null;
      toefl_ibt?: number | null;
      duolingo?: number | null;
    };
    required_documents?: string[];
    other_notes?: string;
  };
  deadline_date: string | null;
  deadline_type: string;
  deadline_note: string;
  cycle_year: number | null;
  application_url: string;
  official_url: string;
  status: string;
  confidence_score: number;
  field_evidence: Record<string, EvidenceItem>;
  last_verified_at: string | null;
  days_left?: number | null;
  saved_stage?: string | null;
  saved_notes?: string;
  eligibility: EligibilityResult;
}

export interface ScholarshipListResponse {
  items: Scholarship[];
  counts: {
    total: number;
    eligible: number;
    check_details: number;
    not_eligible: number;
    full_funding: number;
  };
  available_countries: string[];
}

export interface UserProfile {
  user_id?: string;
  display_name?: string;
  nationalities: string[];
  residence_country: string;
  current_degree: string;
  target_degrees: string[];
  fields_of_study: string[];
  gpa_4scale: number | null;
  age: number | null;
  work_experience_years: number | null;
  ielts_score: number | null;
  toefl_ibt_score: number | null;
  duolingo_score: number | null;
  preferred_countries: string[];
}

export interface CrawlJob {
  id: string;
  url: string;
  source: string;
  authority_tier: string;
  status: string;
  attempts: number;
  error_message: string;
  result_scholarship_id: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface CrawlerStatus {
  total_scholarships: number;
  total_seeds: number;
  admin_protected?: boolean;
  queue_counts: Record<string, number>;
  recent_jobs: CrawlJob[];
}

export interface ChatSource {
  title: string;
  url: string;
  application_url?: string;
  last_verified_at?: string | null;
}
