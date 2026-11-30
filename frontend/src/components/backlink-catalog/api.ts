import { apiFetch } from '../../lib/apiFetch';
import { parseBatch, parseEntries, parseRecord, type ApplyRequest } from './contracts';

export class CatalogError extends Error {
  constructor(public readonly status?: number) { super('catalog_request_unconfirmed'); }
}
// apiFetch uses the application's patched fetch (Bearer); keep same-origin proxy,
// credentials and AbortSignal. Do not echo its untrusted error strings into UI.
export function createCatalogApi(workspace: number, signal: AbortSignal) {
  if (!Number.isSafeInteger(workspace) || workspace <= 0) throw new CatalogError(422);
  const base = `/api/v1/backlink-catalog/${workspace}`;
  async function request<T>(path: string, parse: (v: unknown) => T, body?: unknown): Promise<T> {
    const result = await apiFetch<unknown>(base + path, {
      method: body === undefined ? 'GET' : 'POST', signal, credentials: 'include', cache: 'no-store',
      ...(body === undefined ? {} : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    });
    if (!result.ok) throw new CatalogError(result.status);
    try { return parse(result.data); } catch { throw new CatalogError(); }
  }
  const batchPath = (id: string) => `/previews/${encodeURIComponent(id)}`;
  const checkedBatch = (v: unknown) => { const b = parseBatch(v); if (b.workspace_id !== workspace) throw new CatalogError(); return b; };
  return {
    entries: () => request('/entries?limit=500&offset=0', parseEntries),
    detail: (id: string) => request(`/entries/${encodeURIComponent(id)}`, parseRecord),
    preview: (rows: Record<string, unknown>[]) => request('/previews', checkedBatch, { rows }),
    batch: (id: string) => request(batchPath(id), checkedBatch),
    apply: (id: string, data: ApplyRequest) => request(`${batchPath(id)}/apply`, checkedBatch, data),
    rollback: (id: string, revision: number) => request(`${batchPath(id)}/rollback`, checkedBatch, { expected_revision: revision }),
  };
}
