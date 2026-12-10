import { apiFetch } from '../../lib/apiFetch';
export type Source = {
  kind: 'cdp_needs' | 'cdp_issues' | 'search_pages' | 'search_queries' | 'content_performance' | 'geo_report' | 'corpus_audit';
  reference: string; status: 'ready' | 'partial' | 'unknown' | 'blocked' | 'stale';
  requested_start: string | null; requested_end: string | null; actual_start: string | null; actual_end: string | null;
  maximum_bytes_billed: number | null; row_limit: number | null;
  watermark: string | null; count: number | null; count_unit: 'source_rows' | 'events' | 'groups' | 'observations' | 'pages' | 'unknown';
  completeness: 'partial' | 'unknown' | 'bounded_return'; reason: string | null;
};
export type Evidence = {
  decision: 'update' | 'create_candidate' | 'consolidate_candidate' | 'defer' | 'technical_referral';
  confidence: 'observed' | 'hypothesis' | 'needs_review'; rationale: string; priority_reason: string;
  content_owner: string | null; effort_reason: string | null; sources: Source[]; public_urls: string[];
};
export type Review = { item_id: number; workspace_id: number; version: number; internal_only: true;
  review_status: 'pending'; actor_id: number | null; updated_at: string | null; evidence: Evidence | null };
export function evidenceApi(workspace: number, item: number, signal: AbortSignal) {
  const path = `/api/v1/content-planner/items/${item}/evidence-review?workspace_id=${workspace}`;
  async function request(body?: Evidence & { version: number }): Promise<Review> {
    if (signal.aborted) throw new Error('aborted');
    const response = await apiFetch<Review>(path, { signal, cache: 'no-store', credentials: 'include',
      ...(body ? { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}) });
    if (signal.aborted) throw new Error('aborted');
    if (!response.ok) throw new Error(response.status === 403 || response.status === 401 ? 'denied' : response.status === 409 ? 'conflict' : response.status === 422 ? 'invalid' : 'error');
    const r = response.data;
    if (r.workspace_id !== workspace || r.item_id !== item || r.internal_only !== true || r.review_status !== 'pending' || !Number.isInteger(r.version)) throw new Error('unconfirmed');
    return r;
  }
  return { read: () => request(), save: async (evidence: Evidence, version: number) => {
    const saved = await request({ ...evidence, version });
    const confirmed = await request();
    if (saved.version !== version + 1 || JSON.stringify(saved) !== JSON.stringify(confirmed)) throw new Error('unconfirmed');
    return confirmed;
  } };
}
