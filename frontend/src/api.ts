import {
  CandidateProfile,
  CompanyRecruitersResult,
  CompanyStudentPosition,
  EmailSettings,
  HealthResponse,
  JobDetail,
  JobListResponse,
  OutreachLogItem,
  OutreachTemplate,
  RecruiterContactResult,
  SendEmailResponse,
  SourceOut,
  TailoredPitchResponse,
} from './types';

export interface FetchJobsParams {
  q?: string;
  level?: 'intern' | 'fresher' | '';
  region?: 'all' | 'india' | 'remote_global';
  track?: string;
  batch?: string;
  has_stipend?: boolean;
  remote?: boolean;
  has_contact?: boolean;
  saved?: boolean;
  source?: string;
  sort_by?: 'recent' | 'relevance';
  limit?: number;
  offset?: number;
}

export async function fetchJobs(params: FetchJobsParams = {}): Promise<JobListResponse> {
  const query = new URLSearchParams();
  if (params.q) query.set('q', params.q);
  if (params.level) query.set('level', params.level);
  if (params.region && params.region !== 'all') query.set('region', params.region);
  if (params.track && params.track !== 'all') query.set('track', params.track);
  if (params.batch && params.batch !== 'all') query.set('batch', params.batch);
  if (params.has_stipend) query.set('has_stipend', 'true');
  if (params.remote) query.set('remote', 'true');
  if (params.has_contact) query.set('has_contact', 'true');
  if (params.saved) query.set('saved', 'true');
  if (params.source) query.set('source', params.source);
  if (params.sort_by) query.set('sort_by', params.sort_by);
  if (params.limit) query.set('limit', String(params.limit));
  if (params.offset) query.set('offset', String(params.offset));

  const res = await fetch(`/api/jobs?${query.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch jobs: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchJobDetail(id: number): Promise<JobDetail> {
  const res = await fetch(`/api/jobs/${id}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch job detail: ${res.statusText}`);
  }
  return res.json();
}

export async function patchJob(id: number, patch: { is_saved?: boolean; is_applied?: boolean }): Promise<JobDetail> {
  const res = await fetch(`/api/jobs/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) {
    throw new Error(`Failed to patch job: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchSources(): Promise<SourceOut[]> {
  const res = await fetch('/api/sources');
  if (!res.ok) {
    throw new Error(`Failed to fetch sources: ${res.statusText}`);
  }
  return res.json();
}

export async function addSource(source: {
  adapter: string;
  identifier: string;
  display_name: string;
  poll_interval_sec?: number;
}): Promise<SourceOut> {
  const res = await fetch('/api/sources', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(source),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Failed to add source`);
  }
  return res.json();
}

export async function patchSource(id: number, patch: { enabled?: boolean; poll_interval_sec?: number }): Promise<SourceOut> {
  const res = await fetch(`/api/sources/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) {
    throw new Error(`Failed to update source: ${res.statusText}`);
  }
  return res.json();
}

export async function deleteSource(id: number): Promise<void> {
  const res = await fetch(`/api/sources/${id}`, { method: 'DELETE' });
  if (!res.ok) {
    throw new Error(`Failed to delete source: ${res.statusText}`);
  }
}

export async function triggerPollNow(): Promise<void> {
  await fetch('/api/sources/poll-now', { method: 'POST' });
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch('/api/health');
  if (!res.ok) {
    throw new Error('Health check failed');
  }
  return res.json();
}

export async function findRecruiter(name: string, company: string): Promise<RecruiterContactResult> {
  const res = await fetch('/api/outreach/find', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: name || '', company }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to find recruiter contacts');
  }
  return res.json();
}

export async function fetchCompanyRecruiters(company: string): Promise<CompanyRecruitersResult> {
  const res = await fetch(`/api/outreach/company-recruiters?company=${encodeURIComponent(company)}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to fetch company recruiters');
  }
  return res.json();
}

export async function sendOutreachEmail(formData: FormData): Promise<SendEmailResponse> {
  const res = await fetch('/api/outreach/send', {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to dispatch email');
  }
  return res.json();
}

export async function fetchTemplates(): Promise<OutreachTemplate[]> {
  const res = await fetch('/api/outreach/templates');
  if (!res.ok) {
    throw new Error('Failed to fetch outreach templates');
  }
  return res.json();
}

export async function fetchEmailSettings(): Promise<EmailSettings> {
  const res = await fetch('/api/outreach/settings');
  if (!res.ok) {
    throw new Error('Failed to fetch email settings');
  }
  return res.json();
}

export async function saveEmailSettings(settings: EmailSettings): Promise<void> {
  const res = await fetch('/api/outreach/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to save email settings');
  }
}

export async function testSmtp(settings: EmailSettings): Promise<void> {
  const res = await fetch('/api/outreach/test-smtp', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'SMTP test connection failed');
  }
}

export async function fetchOutreachHistory(): Promise<OutreachLogItem[]> {
  const res = await fetch('/api/outreach/history');
  if (!res.ok) {
    throw new Error('Failed to fetch outreach history');
  }
  return res.json();
}

export async function saveVerifiedContact(data: {
  recruiter_name: string;
  company_name: string;
  email: string;
  source?: string;
  notes?: string;
}): Promise<void> {
  const res = await fetch('/api/outreach/save-contact', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to save verified contact');
  }
}

export async function fetchCompanyPositions(company: string): Promise<CompanyStudentPosition[]> {
  const res = await fetch(`/api/outreach/company-positions?company=${encodeURIComponent(company)}`);
  if (!res.ok) {
    throw new Error('Failed to fetch company positions');
  }
  return res.json();
}

export async function parseResumeAndGeneratePitch(formData: FormData): Promise<TailoredPitchResponse> {
  const res = await fetch('/api/outreach/parse-resume', {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to parse resume and tailor pitch');
  }
  return res.json();
}

export async function craftPitchFromJd(data: {
  company: string;
  target_position: string;
  recruiter_name?: string;
  job_id?: number;
  job_description?: string;
  candidate_profile?: CandidateProfile | null;
}): Promise<TailoredPitchResponse> {
  const res = await fetch('/api/outreach/craft-pitch-from-jd', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to craft pitch from JD');
  }
  return res.json();
}
