import { apiFetch } from '../../lib/apiFetch';
export const checks = {
  factual_claims_checked: 'Đã kiểm tra tính chính xác',
  public_sources_checked: 'Đã kiểm tra các nguồn công khai',
  readability_checked: 'Đã kiểm tra cách diễn đạt',
  duplication_cannibalization_checked: 'Đã kiểm tra trùng lặp và cạnh tranh từ khóa',
  injection_leak_checked: 'Đã kiểm tra chỉ dẫn độc hại và rò rỉ dữ liệu',
  unsupported_claims_removed: 'Đã bỏ các khẳng định thiếu căn cứ',
  technical_legal_checked: 'Đã kiểm tra kỹ thuật và pháp lý',
};
export type Checklist = Record<keyof typeof checks, boolean>;
export type ReviewInput = { decision: 'needs_changes' | 'approved'; human_confirmed: true; reason: string;
  checklist: Checklist; public_sources: { url: string; last_checked: string }[] };
export type ReviewRecord = ReviewInput & { id: number; article_id: string; content_hash: string;
  source_version: number; actor_id: number; created_at: string };
export type ReviewState = { item_id: number; workspace_id: number; article_id: string; current_hash: string;
  hash_algorithm: 'sha256-json-v1'; current_source_version: number; review_status: 'none' | 'valid' | 'stale';
  internal_only: true; grants_publish_permission: false; pilot_ready: boolean;
  latest_review: ReviewRecord | null; history: ReviewRecord[] };
export function draftReviewApi(workspace: number, item: number, signal: AbortSignal) {
  const base = `/api/v1/content-planner/items/${item}`;
  async function request(body?: ReviewInput & { expected_hash: string }): Promise<ReviewState> {
    if (signal.aborted) throw new Error('aborted');
    const r = await apiFetch<ReviewState>(`${base}/${body ? 'review' : 'review-state'}?workspace_id=${workspace}`, {
      signal, cache: 'no-store', credentials: 'include',
      ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}),
    });
    if (signal.aborted) throw new Error('aborted');
    if (!r.ok) throw new Error(r.status === 401 || r.status === 403 ? 'denied' : r.status === 409 ? (body ? 'conflict' : 'draftRequired') : r.status === 422 ? 'invalid' : 'error');
    const s = r.data;
    if (!s || s.workspace_id !== workspace || s.item_id !== item || s.internal_only !== true ||
      s.grants_publish_permission !== false || s.hash_algorithm !== 'sha256-json-v1' ||
      !/^[a-f0-9]{64}$/.test(s.current_hash) || typeof s.article_id !== 'string' || !s.article_id ||
      !['none', 'valid', 'stale'].includes(s.review_status) || !Array.isArray(s.history)) throw new Error('unconfirmed');
    return s;
  }
  return { read: () => request(), save: async (input: ReviewInput, expectedHash: string) => {
    const saved = await request({ ...input, expected_hash: expectedHash });
    const confirmed = await request();
    if (saved.current_hash !== expectedHash || saved.review_status !== 'valid' ||
      saved.latest_review?.content_hash !== expectedHash || saved.latest_review?.decision !== input.decision || saved.latest_review?.article_id !== saved.article_id ||
      saved.latest_review?.human_confirmed !== true || saved.latest_review?.reason !== input.reason ||
      JSON.stringify(saved.latest_review?.checklist) !== JSON.stringify(input.checklist) ||
      JSON.stringify(saved.latest_review?.public_sources) !== JSON.stringify(input.public_sources) ||
      JSON.stringify(saved) !== JSON.stringify(confirmed)) throw new Error('unconfirmed');
    return confirmed;
  } };
}
