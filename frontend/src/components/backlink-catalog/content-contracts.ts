import { object, plain, siteUrl, brandInteger } from './brand-contracts';
const bad = (): never => { throw Error('invalid_content_contract'); };
const choice = <T extends string>(...values: T[]) => (v: unknown): T => typeof v === 'string' && values.includes(v as T) ? v as T : bad();
const list = <T>(parse: (v: unknown) => T, max: number) => (v: unknown): T[] => Array.isArray(v) && v.length <= max ? v.map(parse) : bad();
const version = brandInteger(1, 2147483647);
const id = plain(36);
const digest = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v) ? v : bad();
export const parseContent = object({ title: plain(255), short_description: plain(500), body: plain(8000), target_url: siteUrl,
  language: v => { const s = plain(32)(v); return /^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8}){0,2}$/.test(s) ? s : bad(); }, claims: list(plain(500), 20), sources: list(siteUrl, 20) });
export type Content = ReturnType<typeof parseContent>;
export const parseDraftWrite = object({ expected_version: brandInteger(0, 2147483646), entry_id: id, entry_version: version, brand_version: version, content: parseContent });
export const parseDraft = object({ id, workspace_id: brandInteger(1), version, current_version: version, sequence: version,
  decision: choice('draft', 'approved', 'rejected', 'historical'), stale: v => typeof v === 'boolean' ? v : bad(), entry_id: id, entry_version: version, brand_version: version, content: parseContent, digest, actor_id: brandInteger(1), created_at: brandInteger(0), observation: choice('unknown') });
export type Draft = ReturnType<typeof parseDraft>;
export const parseDrafts = list(parseDraft, 100);
const token = (v: unknown) => typeof v === 'string' && /^[a-zA-Z0-9_-]{16,64}$/.test(v) ? v : bad();
export const parseDecision = object({ expected_sequence: version, version, decision: choice('approved', 'rejected'), source: plain(500), idempotency_key: token });
export type Decision = ReturnType<typeof parseDecision>;
export const actionNames = ['copied', 'opened', 'manually_submitted', 'published_claimed'] as const;
const actionShape = object({ expected_sequence: version, version, action: choice(...actionNames), source: plain(500), source_url: v => v === null ? null : siteUrl(v), idempotency_key: token });
export function parseAction(v: unknown) {
  const a = actionShape(v);
  if (['manually_submitted', 'published_claimed'].includes(a.action) && a.source_url === null) return bad();
  return a;
}
export type Action = ReturnType<typeof parseAction>;
export function parseHistory(v: unknown) {
  if (!Array.isArray(v) || v.length > 100) return bad();
  return v.map(item => {
    if (!item || typeof item !== 'object') return bad();
    const e = item as Record<string, unknown>;
    const kind = choice('revision', 'decision', 'action', 'observation')(e.kind);
    const keys = ['sequence', 'version', 'actor_id', 'created_at', 'kind', ...(kind === 'revision' ? ['decision'] : ['content_digest', 'entry_digest', 'brand_version', 'entry_id', 'entry_version', 'source', ...(kind === 'decision' ? ['decision'] : kind === 'action' ? ['action', 'source_url'] : ['state', 'source_url', 'method', 'verification'])])];
    if (Object.keys(e).length !== keys.length || Object.keys(e).some(k => !keys.includes(k))) return bad();
    const base = { sequence: version(e.sequence), version: version(e.version), actor_id: brandInteger(1)(e.actor_id), created_at: brandInteger(0)(e.created_at), kind };
    if (kind === 'revision') return { ...base, source: undefined, source_url: undefined, content_digest: undefined, detail: choice('draft')(e.decision) };
    digest(e.content_digest); digest(e.entry_digest); version(e.brand_version); version(e.entry_version); id(e.entry_id); plain(500)(e.source);
    if (kind === 'observation') { choice('operator_claimed')(e.method); choice('unverified')(e.verification); siteUrl(e.source_url); }
    if (kind === 'action') parseAction({ expected_sequence: 1, version: e.version, action: e.action, source: e.source, source_url: e.source_url, idempotency_key: 'history_validation' });
    const detail = kind === 'decision' ? choice('approved', 'rejected')(e.decision) : kind === 'action' ? choice('copied', 'opened', 'manually_submitted', 'published_claimed')(e.action) : choice('unknown', 'present', 'absent', 'unverifiable', 'error', 'stale')(e.state);
    return { ...base, source: e.source as string, source_url: e.source_url as string | null | undefined, content_digest: e.content_digest as string, detail: kind === 'observation' ? `${detail} · operator_claimed / unverified` : detail };
  });
}
