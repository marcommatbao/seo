import type { ApplyRequest, Batch } from './contracts';
export const MAX_BYTES = 2 * 1024 * 1024;
export function canSelect(b: Batch, now = Date.now()) {
  const r = b.report;
  return b.status === 'preview' && now < b.expires_at * 1000 && r.input_count !== null && r.unvalidated_count === 0 && r.invalid_count === 0 && r.duplicate_count === 0 && r.errors.length === 0;
}
export function newApplyRequest(b: Batch, selection: number[], token = crypto.randomUUID()): ApplyRequest {
  const rows = [...selection].sort((a, b) => a - b);
  if (!canSelect(b) || !rows.length || new Set(rows).size !== rows.length || rows.some(n => !b.report.rows.some(r => r.row === n && r.status === 'ready'))) throw new Error('invalid_selection');
  return { expected_revision: b.revision, fingerprint: b.fingerprint, idempotency_token: token, selected_rows: rows };
}
// Generation guard also invalidates FileReader completion, independent of abort.
export class Generation {
  private value = 0;
  next() { return ++this.value; }
  is(value: number) { return value === this.value; }
}
export function parseImport(bytes: Uint8Array): Record<string, unknown>[] {
  if (bytes.byteLength > MAX_BYTES) throw new Error('invalid_import');
  const raw = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  // Reject duplicate object keys, deep nesting and oversized arrays before JSON.parse.
  let i = 0;
  function whitespace() { while (/\s/.test(raw[i] || '') && i < raw.length) i++; }
  function string() { const start = i++; let escape = false; while (i < raw.length) { const c = raw[i++]; if (!escape && c === '"') return JSON.parse(raw.slice(start, i)) as string; if (!escape && c === '\\') escape = true; else escape = false; } throw new Error('invalid_import'); }
  function value(depth: number): void {
    whitespace(); if (depth > 16) throw new Error('invalid_import');
    if (raw[i] === '"') { string(); return; }
    if (raw[i] === '{' || raw[i] === '[') {
      const object = raw[i++] === '{', close = object ? '}' : ']', keys = new Set<string>(); let count = 0;
      whitespace(); if (raw[i] === close) { i++; return; }
      while (i < raw.length) {
        if (++count > (object ? 5000 : 500)) throw new Error('invalid_import');
        if (object) { whitespace(); if (raw[i] !== '"') throw new Error('invalid_import'); const key = string(); if (keys.has(key)) throw new Error('invalid_import'); keys.add(key); whitespace(); if (raw[i++] !== ':') throw new Error('invalid_import'); }
        value(depth + 1); whitespace(); const c = raw[i++]; if (c === close) return; if (c !== ',') throw new Error('invalid_import');
      }
      throw new Error('invalid_import');
    }
    const start = i; while (i < raw.length && !/[\s,\]}]/.test(raw[i])) i++;
    if (start === i) throw new Error('invalid_import'); const scalar: unknown = JSON.parse(raw.slice(start, i)); if (typeof scalar === 'number' && !Number.isFinite(scalar)) throw new Error('invalid_import');
  }
  value(0); whitespace(); if (i !== raw.length) throw new Error('invalid_import');
  const data: unknown = JSON.parse(raw);
  if (!data || typeof data !== 'object' || Array.isArray(data) || Object.keys(data).length !== 1 || !('rows' in data)) throw new Error('invalid_import');
  const rows = (data as { rows: unknown }).rows;
  if (!Array.isArray(rows) || !rows.length || rows.length > 500 || rows.some(r => !r || typeof r !== 'object' || Array.isArray(r))) throw new Error('invalid_import');
  // The exact serialized Preview body must also fit the server's byte cap.
  if (new TextEncoder().encode(JSON.stringify({ rows })).byteLength > MAX_BYTES) throw new Error('invalid_import');
  return rows as Record<string, unknown>[];
}
