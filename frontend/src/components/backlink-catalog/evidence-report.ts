import { parseEvidence, timestamp, type EvidenceResult } from './evidence-contracts';

export const REPORT_SCHEMA = 'genseo-supplied-html-evidence/v1' as const;
export const REPORT_LIMIT = 2 * 1024 * 1024;
const failure = () => new Error('invalid_evidence_report');
export type EvidenceReport = Readonly<{
 schema: typeof REPORT_SCHEMA;
 scope: Readonly<{ workspace_id: number; metadata_privacy: 'user_private_business_metadata' }>;
 result: EvidenceResult;
 exported_at: string;
}>;
export function reportable(result: EvidenceResult): boolean {
 return result.state === 'present_in_supplied_document' || result.state === 'absent_in_complete_static_document';
}
// Restricted to JSON values already validated below. Object keys sort by UTF-16 order;
// array order and Unicode strings remain unchanged. This is not an authenticity proof.
function canonical(value: unknown): string {
 if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
 if (value !== null && typeof value === 'object') {
  const o = value as Record<string, unknown>;
  return `{${Object.keys(o).sort().map(k => `${JSON.stringify(k)}:${canonical(o[k])}`).join(',')}}`;
 }
 return JSON.stringify(value);
}
function freeze<T>(value: T): T {
 if (value !== null && typeof value === 'object') {
  Object.values(value).forEach(freeze); Object.freeze(value);
 }
 return value;
}
function validate(value: unknown): EvidenceReport {
 if (!value || typeof value !== 'object' || Array.isArray(value)) throw failure();
 const o = value as Record<string, unknown>;
 const keys = Object.keys(o).sort().join(',');
 if (keys !== 'exported_at,result,schema,scope' || o.schema !== REPORT_SCHEMA || !timestamp(o.exported_at)) throw failure();
 const scope = o.scope as Record<string, unknown> | null;
 if (!scope || typeof scope !== 'object' || Array.isArray(scope) || Object.keys(scope).sort().join(',') !== 'metadata_privacy,workspace_id' || !Number.isSafeInteger(scope.workspace_id) || Number(scope.workspace_id) <= 0 || scope.metadata_privacy !== 'user_private_business_metadata') throw failure();
 const result = parseEvidence(o.result);
 if (!reportable(result)) throw failure();
 return o as unknown as EvidenceReport;
}
export function parseReport(serialized: string): EvidenceReport {
 try {
  if (typeof serialized !== 'string' || new TextEncoder().encode(serialized).length > REPORT_LIMIT) throw failure();
  return freeze(validate(JSON.parse(serialized)));
 } catch { throw failure(); }
}
export function createReport(workspaceId: number, result: unknown, exportedAt: string): EvidenceReport {
 try {
  // Validate before copying: never silently discard extra request/raw HTML fields.
  const parsed = parseEvidence(result);
  const report = { schema: REPORT_SCHEMA, scope: { workspace_id: workspaceId, metadata_privacy: 'user_private_business_metadata' }, result: parsed, exported_at: exportedAt };
  return parseReport(canonical(validate(report)));
 } catch { throw failure(); }
}
export function serializeReport(report: EvidenceReport): string {
 try { return canonical(parseReport(canonical(validate(report)))); } catch { throw failure(); }
}
// Stable comparison of bytes only; neither identity nor cross-report comparability.
export function canonicalReportSnapshot(report: EvidenceReport): string {
 const parsed = parseReport(serializeReport(report));
 return canonical({ schema: parsed.schema, scope: parsed.scope, result: parsed.result });
}
export function downloadReport(report: EvidenceReport): void {
 const blob = new Blob([serializeReport(report)], { type: 'application/json;charset=utf-8' });
 const url = URL.createObjectURL(blob);
 const link = document.createElement('a');
 try {
  link.href = url; link.download = 'evidence-report.json';
  document.body.appendChild(link); link.click();
 } finally {
  link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
 }
}
