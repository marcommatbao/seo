import { apiFetch } from '../../lib/apiFetch';
import { type Report, type History } from './contracts';
export function evaluationApi(workspace: number, signal: AbortSignal) {
  const base = '/api/v1/geo/visibility/evaluations';
  async function request<T>(path: string, body?: unknown): Promise<T> {
    if (signal.aborted) throw new Error('workspace_changed');
    const response = await apiFetch<T>(`${base}${path}`, { signal, cache: 'no-store', credentials: 'include',
      ...(body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }) });
    if (signal.aborted) throw new Error('workspace_changed');
    if (!response.ok || response.data === undefined) throw new Error('request_failed');
    return response.data;
  }
  function parseReport(r: Report): Report {
    if (!r || !r.workspace_ids?.includes(workspace) || !Array.isArray(r.batches) || !r.id) throw new Error('access_mismatch');
    return r;
  }
  const read = async (id: string) => parseReport(await request<Report>(`/${encodeURIComponent(id)}?workspace_id=${workspace}`));
  async function save(body: unknown, native = false) {
    const created = parseReport(await request<Report>(native ? '/from-snapshots' : '', body));
    const confirmed = await read(created.id);
    if (JSON.stringify(confirmed) !== JSON.stringify(created)) throw new Error('save_unconfirmed');
    return confirmed;
  }
  return { read, save, list: () => request<History[]>(`?workspace_id=${workspace}`),
    preview: (body: unknown) => request<Omit<Report, 'id' | 'created_at'>>('/preview', body),
    sources: () => request<{ id: number; eligible: boolean; scan_date: string | null; reason: string | null }[]>(`/sources?workspace_id=${workspace}`) };
}
