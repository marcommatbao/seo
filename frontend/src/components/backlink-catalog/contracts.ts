// The server remains authoritative for semantic metadata admission.
type Parser<T> = (value: unknown) => T;
const bad = (): never => { throw new Error('invalid_catalog_response'); };
const text: Parser<string> = v => typeof v === 'string' && v.length <= 4096 ? v : bad();
const integer: Parser<number> = v => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0 ? v : bad();
const positive: Parser<number> = v => { const n = integer(v); return n > 0 ? n : bad(); };
const boolean: Parser<boolean> = v => typeof v === 'boolean' ? v : bad();
const nullable = <T>(p: Parser<T>): Parser<T | null> => v => v === null ? null : p(v);
const array = <T>(p: Parser<T>, max = 500): Parser<T[]> => v => Array.isArray(v) && v.length <= max ? v.map(p) : bad();
const choice = <const T extends readonly string[]>(...values: T): Parser<T[number]> => v => typeof v === 'string' && values.includes(v) ? v : bad();
const object = <T extends Record<string, Parser<unknown>>>(shape: T): Parser<{ [K in keyof T]: ReturnType<T[K]> }> => v => {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return bad();
  const source = v as Record<string, unknown>;
  if (Object.keys(source).some(k => !Object.prototype.hasOwnProperty.call(shape, k))) return bad();
  const result: Record<string, unknown> = {};
  for (const key of Object.keys(shape)) result[key] = shape[key](source[key]);
  return result as { [K in keyof T]: ReturnType<T[K]> };
};
const digest: Parser<string> = v => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v) ? v : bad();
const day: Parser<string> = v => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)) ? v : bad();
const instant: Parser<string> = v => typeof v === 'string' && /^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(v) && !Number.isNaN(Date.parse(v)) ? v : bad();
export const safeUrl: Parser<string> = v => {
  const s = text(v);
  if (s.length > 2048 || /[\s\\\u0000-\u001f\u007f-\u009f]/.test(s)) return bad();
  let url: URL;
  try { url = new URL(s); } catch { return bad(); }
  return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? s : bad();
};
const reviewStatus = choice('unknown', 'approved', 'rejected');
const method = choice('manual_review', 'licensed_dataset', 'owner_supplied');
const review = object({ status: reviewStatus, evidence_url: nullable(safeUrl), reviewed_on: nullable(day), reviewer: nullable(text), basis: nullable(text) });
const policy = object({ policy: choice('unknown', 'nofollow', 'sponsored', 'ugc', 'follow', 'mixed', 'no_link'), source_url: nullable(safeUrl), checked_on: nullable(day), evidence: nullable(text) });
export const parseEntry = object({
  schema_version: choice('backlink-catalog/v1'), platform_id: text, name: text, submit_url: safeUrl,
  provenance: object({ source_url: safeUrl, source_name: text, method, sourced_on: day, evidence: text, software_license: nullable(text), dataset_rights: review }),
  imported_at: instant, last_reviewed_at: nullable(day), category: text, platform: text,
  niches: nullable(array(text, 20)), languages: nullable(array(text, 20)), regions: nullable(array(text, 20)),
  eligibility: object({ status: choice('unknown', 'eligible', 'ineligible'), criteria: nullable(text), source_url: nullable(safeUrl), checked_on: nullable(day) }),
  requires_account: nullable(boolean),
  cost: object({ status: choice('unknown', 'verified'), amount_minor: nullable(integer), currency: nullable(text), source_url: nullable(safeUrl), checked_on: nullable(day) }),
  terms_review: review, claimed_link_policy: policy, observed_link_policy: policy,
  status: choice('active', 'deprecated'), deprecation_reason: nullable(text),
});
export type CatalogEntry = ReturnType<typeof parseEntry>;
export const parseRecord = object({ id: text, version: positive, batch_id: text, entry: parseEntry });
export type CatalogRecord = ReturnType<typeof parseRecord>;
export const parseEntries = object({ revision: integer, entries: array(parseRecord) });
export type Entries = ReturnType<typeof parseEntries>;
const issue = object({ field: text, code: text });
const row = object({ row: positive, status: choice('invalid', 'duplicate', 'ready', 'unreviewed', 'excluded'), errors: array(issue, 32), warnings: array(issue, 32), content_hash: nullable(digest), provenance: nullable(object({ source_url_hash: digest, method, sourced_on: day, imported_at: instant, last_reviewed_at: nullable(day), dataset_rights: reviewStatus, terms_review: reviewStatus })) });
const parseReport = object({ schema_version: choice('backlink-catalog/v1'), mode: choice('preview'), persistence_applied: v => v === false ? false as const : bad(), network_performed: v => v === false ? false as const : bad(), input_count: nullable(integer), valid_count: integer, invalid_count: integer, duplicate_count: integer, ready_count: integer, unreviewed_count: integer, excluded_count: integer, unvalidated_count: nullable(integer), rows: array(row), errors: array(issue, 32), content_hash: digest });
const batch = object({ id: text, workspace_id: positive, revision: integer, fingerprint: digest, expires_at: integer, status: choice('preview', 'applied', 'rolled_back'), report: parseReport, selected_rows: nullable(array(positive)), applied_revision: nullable(integer), rolled_back_revision: nullable(integer) });
export function parseBatch(v: unknown) {
  const b = batch(v), r = b.report;
  if (r.valid_count !== r.duplicate_count + r.ready_count + r.unreviewed_count + r.excluded_count) return bad();
  if (r.input_count === null ? r.unvalidated_count !== null || r.rows.length !== 0 || r.valid_count !== 0 || r.invalid_count !== 0 : r.unvalidated_count === null || r.input_count !== r.valid_count + r.invalid_count + r.unvalidated_count) return bad();
  const counts = { invalid: r.invalid_count, duplicate: r.duplicate_count, ready: r.ready_count, unreviewed: r.unreviewed_count, excluded: r.excluded_count };
  if (Object.entries(counts).some(([s, count]) => r.rows.filter(row => row.status === s).length !== count) || r.rows.some((row, i) => row.row !== i + 1)) return bad();
  if (b.status !== 'preview' && (b.applied_revision === null || !b.selected_rows?.length)) return bad();
  if (b.status === 'rolled_back' && b.rolled_back_revision === null) return bad();
  if (b.selected_rows && (new Set(b.selected_rows).size !== b.selected_rows.length || b.selected_rows.some(n => n > 500 || !r.rows.some(row => row.row === n && row.status === 'ready')))) return bad();
  if (b.status === 'preview' && (b.applied_revision !== null || b.rolled_back_revision !== null || b.selected_rows?.length)) return bad();
  return b;
}
export type Batch = ReturnType<typeof parseBatch>;
export interface ApplyRequest { expected_revision: number; fingerprint: string; idempotency_token: string; selected_rows: number[] }
