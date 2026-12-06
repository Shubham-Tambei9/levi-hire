// Typed client for the Levi Hire FastAPI backend.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Verdict = "met" | "partial" | "not_evidenced";
export type RunStatus = "queued" | "running" | "done" | "failed";
export type OutreachStatus = "pending_approval" | "approved" | "sent" | "rejected" | "send_failed";

export interface RoleSpec {
  title: string;
  company_name?: string | null;
  title_variants: string[];
  must_have_skills: string[];
  nice_to_have_skills: string[];
  country?: string | null;
  cities: string[];
  min_years_experience?: number | null;
  max_years_experience?: number | null;
  remote_ok: boolean;
  salary_band?: string | null;
  exclude_companies: string[];
  summary: string;
  open_questions: string[];
}

export interface Role {
  title?: string | null;
  company?: string | null;
  start_date?: string | null;
  end_date?: string | null;
}

export interface Candidate {
  source: "crustdata" | "demo";
  source_id: string;
  name: string;
  headline?: string | null;
  location?: string | null;
  linkedin_url?: string | null;
  current_roles: Role[];
  past_roles: Role[];
  education: { school?: string | null; degree?: string | null; field_of_study?: string | null }[];
  skills: string[];
  years_of_experience?: number | null;
  github_login?: string | null;
  website_url?: string | null;
}

export interface Evidence {
  id: string;
  source: "crustdata_profile" | "github" | "website";
  url?: string | null;
  title: string;
  text: string;
}

export interface Criterion {
  id: string;
  kind: "must_have" | "nice_to_have" | "experience" | "location";
  description: string;
  weight: number;
}

export interface Assessment {
  criterion_id: string;
  verdict: Verdict;
  evidence_ids: string[];
  reasoning: string;
}

export interface Claim {
  text: string;
  evidence_ids: string[];
}

export interface ScreenedCandidate {
  candidate: Candidate;
  evidence: Evidence[];
  assessments: Assessment[];
  strengths: Claim[];
  concerns: string[];
  summary: string;
  score: number;
  claims_total: number;
  claims_supported: number;
  removed_claims: string[];
  error?: string | null;
}

export interface OutreachRecord {
  id: string;
  run_id: string;
  candidate_id: string;
  candidate_name: string;
  subject: string;
  body: string;
  status: OutreachStatus;
  note?: string | null;
}

export interface RunSummary {
  id: string;
  created_at: number;
  status: RunStatus;
  brief: string | null;
}

export interface RunDetail extends RunSummary {
  spec: RoleSpec | null;
  error: string | null;
  criteria: Criterion[];
  results: ScreenedCandidate[];
  outreach: OutreachRecord[];
}

/** What a hiring manager sees through a share link: no outreach drafts. */
export interface SharedReport {
  id: string;
  created_at: number;
  status: RunStatus;
  spec: RoleSpec | null;
  criteria: Criterion[];
  results: ScreenedCandidate[];
}

export interface Health {
  status: string;
  configured: Record<"anthropic" | "crustdata" | "olostep" | "n8n", boolean>;
  demo: { sourcing: boolean; agents: boolean };
  models: { screening: string; factcheck: string };
  llm: { provider: "anthropic" | "openai_compat" | "rule-based"; name: string };
  allowed_recipients: string[];
}

export interface EvalCaseRow {
  case: string;
  correct: number;
  of: number;
  score: number;
  tags: string[];
}

export interface EvalResult {
  available: boolean;
  file?: string;
  timestamp?: string;
  models?: { screening: string; factcheck: string };
  accuracy?: {
    verdict_accuracy: number;
    false_met_rate: number;
    claims_supported_after_check: string;
    invalid_citations_before_guardrail: number;
    injection_case_passed: boolean;
    cases: EvalCaseRow[];
  };
  bias?: { scores: Record<string, number>; max_spread: number; stdev: number };
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function detailMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => (typeof d === "object" && d && "msg" in d ? String((d as { msg: unknown }).msg) : String(d)))
      .join("; ");
  }
  return JSON.stringify(detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, `Can't reach the backend at ${API_URL}. Is it running?`);
  }
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      message = detailMessage(body.detail ?? body);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<Health>("/health"),
  startRun: (body: { brief?: string; spec?: RoleSpec; limit?: number; outreach_top_n?: number }) =>
    request<{ run_id: string }>("/api/runs", { method: "POST", body: JSON.stringify(body) }),
  listRuns: () => request<RunSummary[]>("/api/runs"),
  getRun: (id: string) => request<RunDetail>(`/api/runs/${id}`),
  deleteRun: (id: string) => request<{ deleted: string }>(`/api/runs/${id}`, { method: "DELETE" }),
  editOutreach: (id: string, subject: string, body: string) =>
    request<OutreachRecord>(`/api/outreach/${id}`, { method: "PATCH", body: JSON.stringify({ subject, body }) }),
  approveOutreach: (id: string, to_email: string, approved_by: string) =>
    request<OutreachRecord>(`/api/outreach/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ to_email, approved_by }),
    }),
  rejectOutreach: (id: string) => request<OutreachRecord>(`/api/outreach/${id}/reject`, { method: "POST" }),
  latestEval: () => request<EvalResult>("/api/evals/latest"),
  shareRun: (id: string) => request<{ token: string }>(`/api/runs/${id}/share`, { method: "POST" }),
  getShare: (token: string) => request<SharedReport>(`/api/share/${token}`),
  exportCsvUrl: (id: string) => `${API_URL}/api/runs/${id}/export.csv`,
  eventsUrl: (id: string) => `${API_URL}/api/runs/${id}/events`,
};

export function timeAgo(epochSeconds: number): string {
  const s = Math.max(0, Math.round(Date.now() / 1000 - epochSeconds));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}
