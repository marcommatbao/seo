import { apiFetch } from '../../lib/apiFetch';
export type Baseline = { fingerprint: string; status: 'prepared'; report_id: string; article_body_sha256: string;
  created_at: string; canonical_candidate: string | null; canonical_status: 'unverified';
  batches: { source_id: string; provenance: string; scan_date: string | null; timezone_status: string }[];
  by_platform: { platform: string; expected: number; dimensions: Record<string, { positive: number; measured: number; unknown: number }> }[] };
export type State = { workspace_id: number; item_id: number; internal_only: true; current_article_hash: string;
  current_revision_hash: string; drift: 'unchanged' | 'revision_changed'; baseline: Baseline | null };
export function baselineApi(workspace: number, item: number, signal: AbortSignal) {
  async function request(body?: { report_id: string; canonical_candidate?: string }): Promise<State> {
    if (signal.aborted) throw new Error('aborted');
    const r = await apiFetch<State>(`/api/v1/content-planner/items/${item}/measurement-baseline?workspace_id=${workspace}`, {
      signal, cache: 'no-store', credentials: 'include',
      ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}),
    });
    if (signal.aborted) throw new Error('aborted');
    if (!r.ok) throw new Error(r.status === 401 || r.status === 403 ? 'denied' : r.status === 409 ? 'conflict' : r.status === 422 ? 'invalid' : 'error');
    const s = r.data;
    if (!s || s.workspace_id !== workspace || s.item_id !== item || s.internal_only !== true ||
      !/^[a-f0-9]{64}$/.test(s.current_article_hash) || !/^[a-f0-9]{64}$/.test(s.current_revision_hash) ||
      !['unchanged', 'revision_changed'].includes(s.drift) || (s.baseline && (s.baseline.status !== 'prepared' || s.baseline.canonical_status !== 'unverified' ||
        !s.baseline.report_id || !/^[a-f0-9]{64}$/.test(s.baseline.article_body_sha256) ||
        !/^[a-f0-9]{64}$/.test(s.baseline.fingerprint) || !Array.isArray(s.baseline.by_platform) || !Array.isArray(s.baseline.batches)))) throw new Error('unconfirmed');
    return s;
  }
  return { read: () => request(), save: async (report: string, canonical?: string) => {
    const saved = await request({ report_id: report, ...(canonical ? { canonical_candidate: canonical } : {}) });
    const readback = await request();
    if (!saved.baseline || saved.baseline.report_id !== report ||
      saved.baseline.canonical_candidate !== (canonical || null) || JSON.stringify(saved) !== JSON.stringify(readback)) throw new Error('unconfirmed');
    return readback;
  } };
}
