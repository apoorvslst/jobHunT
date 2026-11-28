export interface ContactItem {
  type: 'email' | 'phone';
  value: string;
  source: string;
  confidence: 'high' | 'medium' | 'low';
}

export interface JobSummary {
  id: number;
  dedup_key: string;
  external_id: string;
  source: string;
  company: string;
  company_domain?: string | null;
  title: string;
  location: string;
  region: 'india' | 'remote_global';
  is_remote: boolean;
  level: 'intern' | 'fresher';
  tracks: string[];
  eligibility_tags: string[];
  relevance_score: number;
  stipend_or_salary?: string | null;
  apply_url: string;
  contacts: ContactItem[];
  has_contact: boolean;
  is_saved: boolean;
  is_applied: boolean;
  posted_at?: string | null;
  discovered_at: string;
  isNew?: boolean;
}

export interface JobDetail extends JobSummary {
  description_text: string;
}

export interface JobStats {
  total_active: number;
  india_count: number;
  remote_global_count: number;
  intern_count: number;
  fresher_count: number;
  with_contact_count: number;
  last_24h_count: number;
}

export interface JobListResponse {
  items: JobSummary[];
  total: number;
  stats: JobStats;
}

export interface SourceOut {
  id: number;
  adapter: string;
  identifier: string;
  display_name: string;
  poll_interval_sec: number;
  enabled: boolean;
  last_etag?: string | null;
  last_polled_at?: string | null;
  last_status: string;
  last_error?: string | null;
  jobs_found_count: number;
}

export interface HealthResponse {
  status: string;
  db: string;
  sse_clients: number;
  sources_enabled: number;
  uptime_sec: number;
}

export interface CandidateEmail {
  email: string;
  pattern: string;
  confidence: number;
  is_mx_valid: boolean;
  source: string;
  is_pattern_verified?: boolean;
}

export interface CompanyRecruiterItem {
  name: string;
  company: string;
  role_title: string;
  email: string;
  work_email?: string;
  phone?: string;
  source: string;
  confidence: 'verified' | 'high' | 'medium';
  linkedin_url?: string;
  notes?: string;
}

export interface CompanyRecruitersResult {
  company: string;
  domain: string;
  is_mx_valid: boolean;
  recruiters: CompanyRecruiterItem[];
  api_source: string;
  open_roles_count: number;
}

export interface RecruiterContactResult {
  name: string;
  company: string;
  domain: string;
  is_mx_valid: boolean;
  predicted_emails: CandidateEmail[];
  verified_contacts: Array<{ value: string; type: string; source: string; confidence: string }>;
  phone_numbers: string[];
  company_open_roles: Array<{ id: number; title: string; company: string; apply_url: string; location: string }>;
  company_recruiters?: CompanyRecruiterItem[];
}

export interface EmailSettings {
  sender_name: string;
  sender_email: string;
  smtp_host: string;
  smtp_port: number;
  smtp_user: string;
  smtp_password: string;
  use_tls: boolean;
  has_password?: boolean;
  hunter_api_key?: string;
  google_cse_api_key?: string;
  google_cse_cx?: string;
  serpapi_key?: string;
  gemini_api_key?: string;
}

export interface OutreachTemplate {
  id: string;
  title: string;
  subject: string;
  body: string;
}

export interface OutreachLogItem {
  id: number;
  recipient_email: string;
  recipient_name: string | null;
  company: string | null;
  subject: string;
  body_text: string;
  has_attachment: boolean;
  attachment_name: string | null;
  status: string;
  error_message: string | null;
  sent_at: string;
}

export interface SendEmailResponse {
  success: boolean;
  recipient_email: string;
  message_id?: string | null;
  error?: string | null;
}

export interface CompanyStudentPosition {
  id: number;
  title: string;
  company: string;
  level: string;
  batch_eligibility: string;
  location: string;
  stipend_or_salary?: string | null;
  tracks: string[];
  eligibility_tags: string[];
  apply_url: string;
  posted_at?: string | null;
}

export interface CandidateProfile {
  name: string;
  email: string;
  phone: string;
  college: string;
  branch: string;
  batch_year: string;
  key_skills: string[];
  github_url: string;
  linkedin_url: string;
  portfolio_url: string;
  top_projects: string[];
  raw_text: string;
}

export interface TailoredPitchResponse {
  profile: CandidateProfile;
  target_position: string;
  company: string;
  suggested_subject: string;
  suggested_body: string;
  matched_skills?: string[];
  source?: string;
}
