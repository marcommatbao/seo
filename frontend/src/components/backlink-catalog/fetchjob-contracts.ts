import { lexicalUrl, parseEvidence, text, type EvidenceResult } from './evidence-contracts';
export const JOB_STATES = ['queued','running','succeeded','unverifiable','failed','cancelled'] as const;
export type JobState = typeof JOB_STATES[number];
export type JobRequest = Readonly<{source_url:string;target_url:string;terms_reviewed:true;idempotency_key:string}>;
export type FetchJob = {id:string;workspace_id:number;actor_id:number;source_url:string;target_url:string;target_digest:string;state:JobState;created_at:number;updated_at:number;attempts:number;lease_until:number|null;reason:string|null;terms_reviewed:boolean;capture_id:string|null};
export type FetchCapture = {id:string;job_id:string;workspace_id:number;actor_id:number;stored_at:number;transport_method:'dns_pinned_http/v1';result:EvidenceResult};
function check(ok:unknown):asserts ok {if(!ok)throw Error('invalid_fetchjob_contract');}
export function record(v:unknown,keys:string[]):Record<string,unknown>{check(v&&typeof v==='object'&&!Array.isArray(v));const o=v as Record<string,unknown>;check(Object.keys(o).length===keys.length&&keys.every(k=>Object.hasOwn(o,k)));return o;}
export function positive(v:unknown):v is number{return Number.isSafeInteger(v)&&Number(v)>0;}
function epoch(v:unknown){return Number.isSafeInteger(v)&&Number(v)>=0&&Number(v)<=253402300799;}
export function jobID(v:unknown):v is string{return typeof v==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(v);}
export function fetchURL(v:unknown,source:boolean):v is string {
 if(!lexicalUrl(v)||v.includes('#'))return false;
 const u=new URL(v);
 if(source){if(v.includes('?')||u.search||!u.hostname.includes('.')||/\.(?:local|internal|localhost)$/.test(u.hostname)||/^[0-9.]+$/.test(u.hostname)||u.hostname.split('.').some(x=>x.startsWith('0x'))||u.port)return false;}
 else {for(const key of u.searchParams.keys()){let decoded;try{decoded=decodeURIComponent(key);}catch{return false;}if(/token|secret|password|passwd|auth|credential|signature|api.?key|session|cookie|code|jwt/i.test(decoded))return false;}}
 return true;
}
export function parseJobRequest(v:unknown):JobRequest {const o=record(v,['source_url','target_url','terms_reviewed','idempotency_key']);check(fetchURL(o.source_url,true)&&fetchURL(o.target_url,false)&&o.terms_reviewed===true&&text(o.idempotency_key,100,1)&&/^[A-Za-z0-9_.:-]+$/.test(o.idempotency_key));return Object.freeze({...o}) as JobRequest;}
const jobKeys=['id','workspace_id','actor_id','source_url','target_url','target_digest','state','created_at','updated_at','attempts','lease_until','reason','terms_reviewed','capture_id'];
export function parseJob(v:unknown,workspace:number,id?:string):FetchJob {
 const o=record(v,jobKeys);check(jobID(o.id)&&(!id||o.id===id)&&positive(o.workspace_id)&&o.workspace_id===workspace&&positive(o.actor_id));
 for(const k of ['source_url','target_url'])check(lexicalUrl(o[k])&&!/[?#]/.test(o[k] as string));
 check(typeof o.target_digest==='string'&&/^[a-f0-9]{64}$/.test(o.target_digest)&&JOB_STATES.includes(o.state as JobState));
 check(epoch(o.created_at)&&epoch(o.updated_at)&&Number(o.updated_at)>=Number(o.created_at)&&Number.isSafeInteger(o.attempts)&&Number(o.attempts)>=0&&Number(o.attempts)<=3);
 check(o.lease_until===null||epoch(o.lease_until));check(o.reason===null||text(o.reason,100,1)&&/^[a-z_]+$/.test(o.reason));check(typeof o.terms_reviewed==='boolean'&&(o.capture_id===null||jobID(o.capture_id)));
 return o as unknown as FetchJob;
}
export function parseJobs(v:unknown,workspace:number):FetchJob[]{check(Array.isArray(v)&&v.length<=20);const rows=v.map(x=>parseJob(x,workspace));check(new Set(rows.map(x=>x.id)).size===rows.length);return rows;}
export function parseCapture(v:unknown,workspace:number,id?:string,job?:string):FetchCapture {
 const o=record(v,['id','job_id','workspace_id','actor_id','stored_at','transport_method','result']);check(jobID(o.id)&&(!id||o.id===id)&&jobID(o.job_id)&&(!job||o.job_id===job)&&o.workspace_id===workspace&&positive(o.workspace_id)&&positive(o.actor_id)&&epoch(o.stored_at)&&o.transport_method==='dns_pinned_http/v1');
 const result=parseEvidence(o.result);check(new TextEncoder().encode(JSON.stringify(result)).length<=65536);return {...o,result} as FetchCapture;
}
export function parseDispatch(v:unknown){const o=record(v,['examined','dispatched']);check(Number.isInteger(o.examined)&&Number(o.examined)>=0&&Number(o.examined)<=20&&Number.isInteger(o.dispatched)&&Number(o.dispatched)>=0&&Number(o.dispatched)<=Number(o.examined));return o as {examined:number;dispatched:number};}
