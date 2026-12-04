import { apiFetch } from '../../lib/apiFetch';
import { evidenceWriter } from './evidence-workspaces';
import { positive, jobID } from './fetchjob-contracts';
import { FetchJobError, fetchJobErrorMessage } from './fetchjob-api';
import { scheduleWording as w } from './fetchjob-wording';
import { parseSchedule, parseSchedules, parseScheduleRequest, parseSchedulePatch, type ScheduleRequest, type SchedulePatch } from './schedule-contracts';
export function scheduleError(e:unknown){if(e instanceof FetchJobError&&(e.status===404||e.status===405))return w.unavailable;return fetchJobErrorMessage(e);}
async function request<T>(ws:number,role:string,signal:AbortSignal,path:string,parse:(v:unknown)=>T,method='GET',body?:ScheduleRequest|SchedulePatch):Promise<T>{
 if(!evidenceWriter(role))throw new FetchJobError('http',403);if(!positive(ws))throw new FetchJobError('invalid');if(signal.aborted)throw new FetchJobError('boundary');
 const r=await apiFetch<unknown>(`/api/v1/backlink-catalog/${ws}/evidence/${path}`,{method,signal,credentials:'include',cache:'no-store',...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
 if(signal.aborted)throw new FetchJobError('boundary');if(!r.ok)throw new FetchJobError(r.kind==='decode'?'malformed':'http',r.status);
 try{return parse(r.data);}catch{throw new FetchJobError('malformed');}
}
export function listSchedules(ws:number,role:string,signal:AbortSignal,offset=0){if(!Number.isInteger(offset)||offset<0||offset>10000)throw new FetchJobError('invalid');return request(ws,role,signal,`schedules?limit=20&offset=${offset}`,v=>parseSchedules(v,ws));}
export function createSchedule(ws:number,role:string,signal:AbortSignal,data:ScheduleRequest){return request(ws,role,signal,'schedules',v=>parseSchedule(v,ws),'POST',parseScheduleRequest(data));}
export function patchSchedule(ws:number,role:string,signal:AbortSignal,id:string,data:SchedulePatch){if(!jobID(id))throw new FetchJobError('invalid');return request(ws,role,signal,`schedules/${id}`,v=>{const row=parseSchedule(v,ws,id);if(row.version!==data.expected_version+1||row.enabled!==data.enabled||row.terms_reviewed!==data.terms_reviewed)throw Error();return row;},'PATCH',parseSchedulePatch(data));}
