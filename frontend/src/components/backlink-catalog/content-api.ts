import { apiFetch } from '../../lib/apiFetch';
import { brandInteger } from './brand-contracts';
import { parseDraft, parseDrafts, parseDraftWrite, parseDecision, parseHistory, type Decision, parseAction, type Action } from './content-contracts';
export class ContentError extends Error { constructor(public status?: number) { super('content_request_unconfirmed'); } }
export function createContentApi(workspace: number, signal: AbortSignal) {
  brandInteger(1)(workspace);
  const base = `/api/v1/backlink-catalog/${workspace}/drafts`;
  async function request<T>(path: string, parse: (v: unknown) => T, method = 'GET', body?: unknown): Promise<T> {
    if (signal.aborted) throw new ContentError();
    const r = await apiFetch<unknown>(base + path, { method, signal, credentials: 'include', cache: 'no-store', ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}) });
    if (signal.aborted) throw new ContentError();
    if (!r.ok) throw new ContentError(r.status);
    try { return parse(r.data); } catch { throw new ContentError(); }
  }
  const checked = (v: unknown) => { const d = parseDraft(v); if (d.workspace_id !== workspace) throw new ContentError(); return d; };
  const path = (id: string) => { if (!id || id.length > 36) throw new ContentError(); return `/${encodeURIComponent(id)}`; };
  const current = (id: string) => request(path(id), v => { const d = checked(v); if (d.id !== id || d.version !== d.current_version) throw new ContentError(); return d; });
  return { current,
    async action(id: string, input: Action) {
      const body = parseAction(input);
      const [event] = await request(`${path(id)}/actions`, v => parseHistory([v]), 'POST', body);
      if (event.kind !== 'action' || event.version !== body.version || event.sequence !== body.expected_sequence + 1 || event.detail !== body.action || event.source !== body.source || event.source_url !== body.source_url) throw new ContentError();
      // Successful POST response alone is insufficient: read current and actual history.
      const latest = await current(id);
      const events = await request(`${path(id)}/history?limit=100&offset=${Math.floor((event.sequence - 1) / 100) * 100}`, parseHistory);
      if (latest.version !== body.version || latest.sequence < event.sequence || !events.some(e => JSON.stringify(e) === JSON.stringify(event)) || event.content_digest !== latest.digest) throw new ContentError();
      return latest;
    },
    list: (offset = 0) => request(`?limit=100&offset=${brandInteger(0, 10000)(offset)}`, v => parseDrafts(v).map(checked)),
    revision: (id: string, version: number) => request(`${path(id)}/versions/${brandInteger(1, 2147483647)(version)}`, v => { const d = checked(v); if (d.id !== id || d.version !== version) throw new ContentError(); return d; }),
    history: (id: string, offset = 0) => request(`${path(id)}/history?limit=100&offset=${brandInteger(0, 10000)(offset)}`, parseHistory),
    async write(input: ReturnType<typeof parseDraftWrite>, id?: string) {
      const body = parseDraftWrite(input);
      const d = await request(id ? path(id) : '', checked, id ? 'PUT' : 'POST', body);
      if ((id && d.id !== id) || d.version !== body.expected_version + 1 || d.entry_id !== body.entry_id || d.entry_version !== body.entry_version || d.brand_version !== body.brand_version || JSON.stringify(d.content) !== JSON.stringify(body.content)) throw new ContentError();
      const latest = await current(d.id); if (JSON.stringify(latest) !== JSON.stringify(d)) throw new ContentError(); return latest;
    },
    async decide(id: string, input: Decision) {
      const body = parseDecision(input);
      const events = await request(`${path(id)}/decisions`, v => parseHistory([v]), 'POST', body);
      if (events[0].version !== body.version || events[0].sequence !== body.expected_sequence + 1 || events[0].detail !== body.decision) throw new ContentError();
      return current(id);
    },
  };
}
