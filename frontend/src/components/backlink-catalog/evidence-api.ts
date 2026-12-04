import { apiFetch } from '../../lib/apiFetch';
import { parseEvidence, parseRequest, type EvidenceRequest } from './evidence-contracts';
import { evidenceWording as w } from './evidence-wording';
export class EvidenceError extends Error { constructor(public readonly status?: number, public readonly kind: 'http' | 'malformed' | 'boundary' = 'http') { super('evidence_request_failed'); } }
export function evidenceErrorMessage(e: unknown): string { if (!(e instanceof EvidenceError)) return w.invalid; if (e.kind === 'malformed') return w.malformed; return w.statuses[e.status as keyof typeof w.statuses] ?? w.network; }
export function decodeHTML(bytes: Uint8Array): string { if (bytes.byteLength > 1000000) throw Error('file_limit'); const html = new TextDecoder('utf-8', {fatal:true}).decode(bytes); if (Array.from(html).length > 512000) throw Error('file_limit'); return html; }
export class EvidenceBoundary {
 constructor(private readonly current: () => boolean = () => true) {}
 private controller = new AbortController();
 get signal() { return this.controller.signal; }
 dispose() { this.controller.abort(); }
 accepts() { return this.current() && !this.signal.aborted; }
}
export async function analyzeHTML(workspace: number, data: EvidenceRequest, signal: AbortSignal) {
 if (!Number.isSafeInteger(workspace) || workspace <= 0) throw new EvidenceError(422);
 if (signal.aborted) throw new EvidenceError(undefined,'boundary');
 const body = JSON.stringify(parseRequest(data));
 const result = await apiFetch<unknown>(`/api/v1/backlink-catalog/${workspace}/evidence/analyze`, {method:'POST',headers:{'Content-Type':'application/json'},body,signal,credentials:'include',cache:'no-store'});
 if (signal.aborted) throw new EvidenceError(undefined,'boundary');
 if (!result.ok) throw new EvidenceError(result.status, result.kind === 'decode' ? 'malformed' : 'http');
 try { return parseEvidence(result.data); } catch { throw new EvidenceError(undefined,'malformed'); }
}
