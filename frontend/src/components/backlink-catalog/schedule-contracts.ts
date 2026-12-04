import { fetchURL, record, positive, jobID } from './fetchjob-contracts';
import { lexicalUrl } from './evidence-contracts';
export type ScheduleRequest={source_url:string;target_url:string;terms_reviewed:true;enabled:false;interval_seconds:number};
export type SchedulePatch={expected_version:number;enabled:boolean;terms_reviewed:boolean};
export type ScheduleView={id:string;workspace_id:number;actor_id:number;source_url:string;target_url:string;target_digest:string;terms_reviewed:boolean;enabled:boolean;version:number;interval_seconds:number;next_due:number;retry_after:number;created_at:number;updated_at:number};
function check(v:unknown):asserts v {if(!v)throw Error('invalid_schedule_contract');}
const interval=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>=86400&&Number(v)<=31536000;
const epoch=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>=0&&Number(v)<=253402300799;
export function intervalDays(value:string){
 check(value.length<=32&&/^(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value));
 const [whole,fraction='']=value.split('.'),scale=BigInt(10)**BigInt(fraction.length);
 const numerator=(BigInt(whole)*scale+BigInt(fraction||'0'))*BigInt(86400);
 check(numerator%scale===BigInt(0));const seconds=Number(numerator/scale);check(interval(seconds));return seconds;
}
export function parseScheduleRequest(v:unknown):ScheduleRequest {const o=record(v,['source_url','target_url','terms_reviewed','enabled','interval_seconds']);check(fetchURL(o.source_url,true)&&fetchURL(o.target_url,false)&&o.terms_reviewed===true&&o.enabled===false&&interval(o.interval_seconds));return Object.freeze({...o}) as ScheduleRequest;}
export function parseSchedulePatch(v:unknown):SchedulePatch {const o=record(v,['expected_version','enabled','terms_reviewed']);check(positive(o.expected_version)&&typeof o.enabled==='boolean'&&typeof o.terms_reviewed==='boolean'&&(!o.enabled||o.terms_reviewed===true));return o as SchedulePatch;}
export function parseSchedule(v:unknown,ws:number,id?:string):ScheduleView {
 const o=record(v,['id','workspace_id','actor_id','source_url','target_url','target_digest','terms_reviewed','enabled','version','interval_seconds','next_due','retry_after','created_at','updated_at']);
 check(jobID(o.id)&&(!id||o.id===id)&&positive(o.workspace_id)&&o.workspace_id===ws&&positive(o.actor_id)&&positive(o.version));
 for(const k of ['source_url','target_url'])check(lexicalUrl(o[k])&&!/[?#]/.test(o[k] as string));
 check(typeof o.target_digest==='string'&&/^[a-f0-9]{64}$/.test(o.target_digest)&&typeof o.enabled==='boolean'&&typeof o.terms_reviewed==='boolean'&&interval(o.interval_seconds));
 for(const k of ['next_due','retry_after','created_at','updated_at'])check(epoch(o[k]));check(Number(o.updated_at)>=Number(o.created_at));return o as ScheduleView;
}
export function parseSchedules(v:unknown,ws:number){check(Array.isArray(v)&&v.length<=20);const rows=v.map(x=>parseSchedule(x,ws));check(new Set(rows.map(x=>x.id)).size===rows.length);return rows;}
