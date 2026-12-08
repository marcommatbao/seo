/** Bounded CMS inspection contract. No provider retry or implicit pagination. */
export const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const integer = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const text = (v: unknown): v is string => typeof v === 'string' && v.length > 0 && v.length <= 4096 && !/[<>\u0000-\u001f]/.test(v);
const time = (v: unknown): v is string => text(v) && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v)) && new Date(`${v.slice(0,10)}T00:00:00Z`).toISOString().slice(0,10) === v.slice(0,10);
export const batchId = (v: unknown): v is string => typeof v === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const invalid = (): never => { throw new Error('Dữ liệu chưa đủ để xác nhận.'); };
export interface Preview { urls: { url: string; source: string; publication_status: string }[]; fetched: number; accepted: number; rejected: number; duplicates: number; page: number; limit: number; has_next: boolean | null; total: number | null }
export function parsePreview(v: unknown, page: number, workspace?: number): Preview {
 if (!object(v) || (workspace !== undefined && v.workspace_id !== workspace) || v.source !== 'cms_list' || v.page !== page || v.limit !== 20 || v.requests_used !== 1 || !(v.has_next === null || typeof v.has_next === 'boolean') || !(v.total === null || integer(v.total)) || !Array.isArray(v.urls) || v.urls.length > 20 || !['fetched','accepted','rejected','duplicates'].every(k => integer(v[k]))) return invalid();
 if (v.accepted !== v.urls.length || (v.fetched as number) !== (v.accepted as number) + (v.rejected as number) + (v.duplicates as number)) return invalid();
 if (!v.urls.every(r => object(r) && text(r.url) && /^https?:\/\//.test(r.url) && ['cms_list','public_url_pattern'].includes(String(r.source)) && ['published','unknown'].includes(String(r.publication_status))) || new Set(v.urls.map(r => r.url)).size !== v.urls.length) return invalid();
 return v as unknown as Preview;
}
export interface Observation { url: string; source: 'cms_inspection'; status: string; verdict: string; check_method: 'gsc_api'; site_url_used: string | null; observed_at: string }
export interface Summary { schema_version: 1; source: 'cms_inspection'; accepted: number; errors: number; unattempted: number; google_checked_urls: number; google_indexed_urls: number; measured_google_index_rate: number | null; requested_urls: string[]; observations: Observation[]; attempt_errors: { url: string; observed_at: string; reason_code: string }[] }
export interface Batch { id: string; workspace_id: number; status: string; total_urls: number; checked_urls: number; results_summary: Summary }
export function parseBatch(v: unknown, workspace: number, id: string, requested?: string[]): Batch {
 if (!object(v) || v.id !== id || !batchId(id) || v.workspace_id !== workspace || !integer(v.total_urls) || !integer(v.checked_urls) || !time(v.started_at) || !(v.completed_at === null || time(v.completed_at)) || !object(v.results_summary)) return invalid();
 const s = v.results_summary;
 if (!text(s.configured_property) || s.schema_version !== 1 || s.source !== 'cms_inspection' || !['accepted','errors','unattempted','google_checked_urls','google_indexed_urls'].every(k => integer(s[k])) || !Array.isArray(s.requested_urls) || !s.requested_urls.every(text) || !Array.isArray(s.observations) || !Array.isArray(s.attempt_errors)) return invalid();
 const urls = s.requested_urls as string[];
 if (!urls.length || urls.length > 10 || new Set(urls).size !== urls.length || v.total_urls !== urls.length || (requested && (requested.length !== urls.length || requested.some(u => !urls.includes(u))))) return invalid();
 if (!s.observations.every(o => object(o) && urls.includes(String(o.url)) && o.source === 'cms_inspection' && o.check_method === 'gsc_api' && text(o.verdict) && ({PASS:'indexed',FAIL:'not_indexed',NEUTRAL:'excluded'} as Record<string,string>)[o.verdict] === o.status && (o.site_url_used === null || text(o.site_url_used)) && time(o.observed_at)) || !s.attempt_errors.every(e => object(e) && urls.includes(String(e.url)) && time(e.observed_at) && text(e.reason_code))) return invalid();
 const a = s.observations.length, e = s.attempt_errors.length, indexed = s.observations.filter(o => o.verdict === 'PASS').length;
 const rate = a ? Math.round(indexed / a * 1000) / 10 : null;
 if (new Set([...s.observations, ...s.attempt_errors].map(o => o.url)).size !== a + e || s.accepted !== a || s.errors !== e || s.unattempted !== urls.length-a-e || s.google_checked_urls !== a || s.google_indexed_urls !== indexed || s.measured_google_index_rate !== rate || v.checked_urls !== a+e) return invalid();
 const status = !e && !s.unattempted ? 'completed' : a ? 'partial' : 'failed';
 if (v.status === 'running' && v.completed_at !== null) return invalid();
 if (v.status !== 'running' && (v.status !== status || !time(v.completed_at))) return invalid();
 return v as unknown as Batch;
}
export function parseHistory(v: unknown, workspace: number, id: string, urls?: string[]): Batch {
 if (!object(v) || !Array.isArray(v.sessions) || v.sessions.length !== 1 || v.total_sessions !== 1) return invalid();
 return parseBatch(v.sessions[0], workspace, id, urls);
}
export function previewRequest(workspace: number, page: number, signal: AbortSignal): RequestInit {
 if (!Number.isSafeInteger(workspace) || workspace <= 0 || !Number.isInteger(page) || page < 1 || page > 100) return invalid();
 return {method:'POST', credentials:'same-origin', signal, headers:{'Content-Type':'application/json'}, body:JSON.stringify({workspace_id:workspace,page,limit:20})};
}
export async function readBatch(workspace: number, id: string, signal: AbortSignal, urls?: string[]) {
 if (!batchId(id)) return invalid();
 const response = await fetch(`/api/v1/index/scan-history/${workspace}?batch_id=${encodeURIComponent(id)}&limit=20`, {method:'GET',credentials:'same-origin',cache:'no-store',signal});
 if (!response.ok) throw new Error(response.status === 403 ? 'Chỉ quản trị nền tảng có quyền truy cập.' : 'Chưa đọc được batch.');
 return parseHistory(await response.json(),workspace,id,urls);
}
/** Single explicit mutation. A thrown/invalid response never proves no Google call occurred. */
export async function inspect(workspace: number, urls: string[], signal: AbortSignal): Promise<{id: string | null; batch: Batch | null}> {
 if (!urls.length || urls.length > 10 || new Set(urls).size !== urls.length) return invalid();
 const response = await fetch('/api/v1/index/inspect-bulk', {method:'POST',credentials:'same-origin',signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({workspace_id:workspace,urls,require_gsc:true})});
 const v: unknown = await response.json();
 const id = object(v) && batchId(v.batch_id) ? v.batch_id : object(v) && object(v.detail) && batchId(v.detail.batch_id) ? v.detail.batch_id : null;
 if (!id) return {id:null,batch:null};
 try {
  if (!response.ok || !object(v) || v.require_gsc !== true || v.crawler_fallback !== 0 || !Array.isArray(v.results)) return {id,batch:null};
  const batch = parseBatch(v.batch,workspace,id,urls);
  if (v.requested !== urls.length || v.total !== batch.checked_urls || v.results.length !== v.total || v.unattempted !== batch.results_summary.unattempted) return {id,batch:null};
  const summary = batch.results_summary;
  const resultUrls = new Set<string>();
  for (const row of v.results) {
   if (!object(row) || !text(row.url) || resultUrls.has(row.url)) return {id,batch:null};
   resultUrls.add(row.url);
   const observation = summary.observations.find(o => o.url === row.url);
   if (observation) {
    if (row.source !== 'cms_inspection' || row.check_method !== 'gsc_api' || row.status !== observation.status || row.verdict !== observation.verdict || row.observed_at !== observation.observed_at) return {id,batch:null};
   } else if (!summary.attempt_errors.some(e => e.url === row.url) || row.status !== 'error' || row.measurement_status !== 'unavailable') return {id,batch:null};
  }
  return {id,batch};
 } catch { return {id,batch:null}; }
}
export function legacySummary(v: unknown): Record<string, unknown> {
 if (typeof v === 'string') { try { v = JSON.parse(v); } catch { return {}; } }
 return object(v) ? v : {};
}
export function historicalCount(v: unknown): number | string { return integer(v) ? v : 'Chưa rõ'; }
