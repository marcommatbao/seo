/**
 * GenSeo AI — Centralized API Client
 * ====================================
 * Type-safe fetch wrapper for all backend API calls.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

// ── Generic fetch wrapper ────────────────────────────────────────────

async function apiFetch<T>(
  endpoint: string,
  options?: RequestInit
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const res = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`API Error ${res.status}: ${errorBody}`);
  }

  return res.json();
}

// ── Module 1: Technical SEO Audit ────────────────────────────────────

export interface URLAuditRequest {
  url: string;
  target_keyword?: string;
  check_cwv?: boolean;
  check_schema?: boolean;
}

export interface AuditIssue {
  priority: "critical" | "warning" | "opportunity" | "passed";
  layer: string;
  title: string;
  description: string;
  current_value?: string;
  expected_value?: string;
  action_item: string;
}

export interface CrawlabilityResult {
  robots_txt_status: string;
  robots_txt_content?: string;
  meta_robots?: string;
  canonical_url?: string;
  canonical_is_self: boolean;
  canonical_conflict: boolean;
  redirect_chain: string[];
  redirect_count: number;
  is_soft_404: boolean;
  final_status_code: number;
}

export interface OnPageResult {
  title?: string;
  title_length: number;
  title_has_keyword: boolean;
  title_is_unique: boolean;
  meta_description?: string;
  meta_desc_length: number;
  meta_desc_has_keyword: boolean;
  meta_desc_has_cta: boolean;
  h1_tags: string[];
  h1_count: number;
  heading_hierarchy: { level: string; text: string }[];
  heading_has_keyword: boolean;
  images_total: number;
  images_without_alt: number;
  images_with_keyword_alt: number;
}

export interface CoreWebVitalsResult {
  lcp_seconds?: number;
  lcp_status: string;
  cls_score?: number;
  cls_status: string;
  inp_ms?: number;
  inp_status: string;
  is_mobile_friendly?: boolean;
  performance_score?: number;
}

export interface SchemaAuditResult {
  existing_schemas: string[];
  schema_details: Record<string, unknown>[];
  recommended_schemas: string[];
  schema_errors: string[];
}

export interface URLAuditResponse {
  success: boolean;
  url: string;
  overall_score: number;
  grade: string;
  crawlability: CrawlabilityResult;
  on_page: OnPageResult;
  core_web_vitals: CoreWebVitalsResult;
  schema_audit: SchemaAuditResult;
  issues: AuditIssue[];
  summary: string[];
  scan_duration_ms: number;
}

export interface GSCOpportunity {
  type: "quick_win" | "content_gap" | "cannibalization" | "featured_snippet";
  url: string;
  query: string;
  impressions: number;
  current_ctr: number;
  current_position: number;
  traffic_potential_score: number;
  action: string;
}

export interface GSCAnalysisResponse {
  success: boolean;
  total_rows_analyzed: number;
  opportunities: GSCOpportunity[];
  summary: string[];
  quick_wins_count: number;
  content_gaps_count: number;
  cannibalization_count: number;
  snippet_opportunities_count: number;
}

/** POST /api/v1/audit/url — Single URL Deep Audit */
export async function auditURL(
  request: URLAuditRequest
): Promise<URLAuditResponse> {
  return apiFetch<URLAuditResponse>("/api/v1/audit/url", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

/** POST /api/v1/audit/gsc-upload — Upload GSC CSV */
export async function uploadGSCFile(
  file: File
): Promise<GSCAnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const url = `${API_BASE}/api/v1/audit/gsc-upload`;
  const res = await fetch(url, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const errorBody = await res.text();
    throw new Error(`API Error ${res.status}: ${errorBody}`);
  }

  return res.json();
}

// ── Dashboard ────────────────────────────────────────────────────────

export interface DashboardAPIData {
  status: string;
  data: {
    overview: {
      total_pages: number;
      average_score: number;
      total_issues: number;
    };
    issues_breakdown: {
      critical: number;
      warning: number;
      info: number;
    };
    top_issues: { type: string; count: number }[];
  };
}

/** GET /api/v1/projects/{id}/dashboard */
export async function getDashboard(
  projectId: string
): Promise<DashboardAPIData> {
  return apiFetch<DashboardAPIData>(
    `/api/v1/projects/${projectId}/dashboard`
  );
}
