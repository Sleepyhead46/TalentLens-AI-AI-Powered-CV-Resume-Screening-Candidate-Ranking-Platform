export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_super_admin: boolean;
  organization_id: string;
  organization_name: string;
  role: string;
  permissions: string[];
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface JobRequirement {
  id?: string;
  category: string;
  priority: 'mandatory' | 'preferred' | 'optional';
  label: string;
  description?: string;
  weight: number;
  is_ai_generated: boolean;
}

export interface Job {
  id: string;
  organization_id: string;
  title: string;
  department?: string;
  employment_type: string;
  seniority_level: string;
  status: 'draft' | 'open' | 'paused' | 'closed';
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  technical_requirements: string[];
  soft_skills: string[];
  education_requirements: string[];
  certifications: string[];
  custom_criteria: string[];
  min_experience_years: number;
  max_experience_years?: number;
  salary_min?: number;
  salary_max?: number;
  salary_currency: string;
  scoring_weights: Record<string, number>;
  score_thresholds: Record<string, number>;
  requirements: JobRequirement[];
  created_at: string;
  updated_at: string;
}

export interface ScreeningEvidence {
  id: string;
  criterion: string;
  claim: string;
  quote_from_resume: string;
  is_verified: boolean;
}

export interface ScreeningResult {
  id: string;
  job_id: string;
  candidate_id: string;
  candidate_name?: string;
  candidate_email?: string;
  resume_id?: string;
  overall_score: number;
  category_scores: Record<string, number>;
  match_tier: string;
  recommendation: string;
  human_override_recommendation?: string;
  matched_skills: string[];
  missing_required_skills: string[];
  matched_preferred_skills: string[];
  experience_analysis: {
    required_years?: number;
    estimated_years?: number;
    assessment?: string;
  };
  education_analysis: string;
  strengths: string[];
  skill_gaps: string[];
  concerns: string[];
  missing_information: string[];
  explanation: string;
  confidence: number;
  ai_provider: string;
  ai_model: string;
  latency_ms?: number;
  estimated_cost_usd: number;
  evidences: ScreeningEvidence[];
  created_at: string;
}

export interface CandidateSummary {
  id: string;
  full_name: string;
  email?: string;
  phone?: string;
  location?: string;
  current_title?: string;
  total_experience_years: number;
  skills: string[];
  applications: {
    id: string;
    job_id: string;
    resume_id?: string;
    stage: string;
    rejection_reason?: string;
  }[];
  created_at: string;
}

export interface DashboardAnalytics {
  total_jobs: number;
  total_applicants: number;
  resumes_processed: number;
  candidates_shortlisted: number;
  average_match_score: number;
  recent_activities: {
    id: string;
    action: string;
    resource_type: string;
    created_at: string;
  }[];
}
