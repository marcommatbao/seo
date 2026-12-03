export const FLAGS = ['body_complete', 'truncated', 'browser_rendered', 'js_required', 'login_required', 'challenge'] as const;
export type Flag = typeof FLAGS[number];
export type Envelope = Record<Flag, boolean | null> & { source_url: string; final_url: string; target_url: string; captured_at: string | null; method: 'GET' | 'browser' | 'unknown'; http_status: number | null; content_type: string | null };
export type EvidenceRequest = { envelope: Envelope; html: string | null };
export type Match = { ordinal: number; href: string; text: string; empty_anchor: boolean; rel: string[]; nofollow: boolean; sponsored: boolean; ugc: boolean; follow_interpretation: string };
export type EvidenceResult = Omit<Envelope, 'source_url' | 'final_url' | 'target_url'> & { source_url: string | null; final_url: string | null; target_url: string | null; state: 'error' | 'unverifiable' | 'unknown' | 'present_in_supplied_document' | 'absent_in_complete_static_document'; reason: string | null; content_sha256: string | null; matches: Match[]; matches_truncated: boolean; verification_scope: 'supplied_html_unverified_origin'; parser_policy: 'offline-static-exact/v1'; source: 'caller_supplied_html'; match_policy: 'exact_http_resource_fragment_ignored_no_www_alias'; freshness: 'unknown'; live_verified: false; index_status: 'unknown'; claimed_link_policy: null; limitations: string[] };
function check(ok: unknown): asserts ok { if (!ok) throw Error('invalid_evidence_contract'); }
function object(v: unknown): Record<string, unknown> { check(v && typeof v === 'object' && !Array.isArray(v)); return v as Record<string, unknown>; }
function exact(o: Record<string, unknown>, keys: string[]) { check(Object.keys(o).length === keys.length && keys.every(k => Object.hasOwn(o, k))); }
export function text(v: unknown, max: number, min = 0): v is string { return typeof v === 'string' && Array.from(v).length >= min && Array.from(v).length <= max && !/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(v); }
export function timestamp(v: unknown) {
 if (typeof v !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d)$/.test(v) || !Number.isFinite(Date.parse(v))) return false;
 const year=Number(v.slice(0,4)), month=Number(v.slice(5,7)), day=Number(v.slice(8,10));
 const leap=year%4===0 && (year%100!==0 || year%400===0);
 const days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];
 return year>=1 && month>=1 && month<=12 && day>=1 && day<=days[month-1] && Number(v.slice(11,13))<24 && Number(v.slice(14,16))<60 && (!/^\d\d$/.test(v.slice(17,19)) || Number(v.slice(17,19))<60);
}
// Lexical only, never fetches. Avoid WHATWG URL silently normalizing unsafe input.
export function lexicalUrl(v: unknown): v is string {
 if (!text(v, 2048, 1) || /[\\\s\u0000-\u0020\u007f-\u009f]/u.test(v) || /%(?:0[\da-f]|1[\da-f]|7f|5c)|%(?![\da-f]{2})/i.test(v)) return false;
 const m = /^(https?):\/\/([^/?#]+)(?:[/?#]|$)/i.exec(v); if (!m || /[@%]/.test(m[2]) || m[2].endsWith(':')) return false;
 try { const u = new URL(v); return u.hostname.length <= 253 && u.hostname.split('.').every(x => /^[a-z\d](?:[a-z\d-]{0,61}[a-z\d])?$/i.test(x)); } catch { return false; }
}
export function displayUrl(v: string) { check(lexicalUrl(v)); const u = new URL(v); return `${u.protocol}//${u.host}${u.pathname}`; }
const envelopeKeys = ['source_url','final_url','target_url','captured_at','method','http_status','content_type', ...FLAGS];
function envelope(o: Record<string, unknown>, response = false) {
 for (const k of ['source_url','final_url','target_url']) check(response && o[k] === null || lexicalUrl(o[k]));
 check(o.captured_at === null || timestamp(o.captured_at)); check(['GET','browser','unknown'].includes(o.method as string));
 check(o.http_status === null || Number.isInteger(o.http_status) && Number(o.http_status) >= 100 && Number(o.http_status) <= 599);
 check(o.content_type === null || text(o.content_type,256)); for (const k of FLAGS) check(o[k] === null || typeof o[k] === 'boolean');
}
export function parseRequest(v: unknown): EvidenceRequest {
 const o = object(v); exact(o,['envelope','html']); const e = object(o.envelope); exact(e,envelopeKeys); envelope(e);
 check(o.html === null || text(o.html,512000) && new TextEncoder().encode(o.html).length <= 1000000);
 check(new TextEncoder().encode(JSON.stringify(o)).length <= 2 * 1024 * 1024); return o as unknown as EvidenceRequest;
}
export function parseEvidence(v: unknown): EvidenceResult {
 const o = object(v); exact(o,[...envelopeKeys,'state','reason','content_sha256','matches','matches_truncated','verification_scope','parser_policy','source','match_policy','freshness','live_verified','index_status','claimed_link_policy','limitations']); envelope(o,true);
 const constants = {verification_scope:'supplied_html_unverified_origin',parser_policy:'offline-static-exact/v1',source:'caller_supplied_html',match_policy:'exact_http_resource_fragment_ignored_no_www_alias',freshness:'unknown',live_verified:false,index_status:'unknown',claimed_link_policy:null};
 for (const [k,val] of Object.entries(constants)) check(o[k] === val);
 check(['error','unverifiable','unknown','present_in_supplied_document','absent_in_complete_static_document'].includes(o.state as string));
 check(o.reason === null || ['invalid_url','invalid_capture_timestamp','invalid_method','http_unavailable','not_html','capture_unavailable','missing_body','invalid_body','body_limit','invalid_body_encoding','parser_limit','parse_error','login_document','document_structure_uncertain','capture_not_complete_static'].includes(o.reason as string));
 check(o.content_sha256 === null || typeof o.content_sha256 === 'string' && /^[a-f0-9]{64}$/.test(o.content_sha256));
 check(typeof o.matches_truncated === 'boolean' && Array.isArray(o.matches) && o.matches.length <= 20);
 let ordinal = 0;
 for (const value of o.matches) { const m = object(value); exact(m,['ordinal','href','text','empty_anchor','rel','nofollow','sponsored','ugc','follow_interpretation']);
 check(Number.isInteger(m.ordinal) && Number(m.ordinal) > ordinal && Number(m.ordinal) <= 2000); ordinal = Number(m.ordinal);
 check(lexicalUrl(m.href) && !/[?#]/.test(m.href)); check(text(m.text,256)); check(m.empty_anchor === (m.text === ''));
 check(Array.isArray(m.rel) && m.rel.length <= 16 && new Set(m.rel).size === m.rel.length && m.rel.every(t => text(t,32,1) && t === t.toLowerCase()));
 for (const k of ['nofollow','sponsored','ugc']) check(m[k] === m.rel.includes(k));
 check(m.follow_interpretation === (m.nofollow ? 'nofollow_token_present' : 'no_nofollow_token_not_seo_guarantee'));
 }
 for (const k of ['source_url','final_url','target_url']) check(o[k] === null || !/[?#]/.test(o[k] as string));
 check(o.content_type === null || o.content_type === 'text/html');
 check(Array.isArray(o.limitations) && o.limitations.length === 2 && o.limitations[0] === 'caller_capture_assertions_not_authenticated' && o.limitations[1] === 'static_tokenizer_no_rendering');
 check((o.state === 'present_in_supplied_document') === (o.matches.length > 0)); check(!o.matches_truncated || o.matches.length === 20);
 if (o.state === 'present_in_supplied_document' || o.state === 'absent_in_complete_static_document') check(o.http_status === 200 && o.content_type === 'text/html' && o.content_sha256 !== null && o.reason === null && o.truncated !== true && o.js_required !== true && o.login_required !== true && o.challenge !== true);
 if (o.state === 'unknown') check(o.reason === 'capture_not_complete_static' && o.matches.length === 0);
 if (o.state === 'absent_in_complete_static_document') check(o.body_complete === true && o.truncated === false && o.browser_rendered === false && o.js_required === false && o.login_required === false && o.challenge === false && o.method === 'GET' && o.captured_at !== null && o.http_status === 200 && o.content_type === 'text/html' && o.reason === null);
 return o as unknown as EvidenceResult;
}
