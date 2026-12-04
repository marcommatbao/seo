import { apiFetch } from '../../lib/apiFetch';
import { evidenceWriter } from './evidence-workspaces';
import { jobID, positive, parseJobRequest, parseJob, parseJobs, parseCapture, parseDispatch, type JobRequest } from './fetchjob-contracts';
import { fetchJobWording as w } from './fetchjob-wording';
export class FetchJobError extends Error {constructor(public readonly kind:'http'|'malformed'|'boundary'|'invalid'|'sent'='http',public readonly status?:number){super('fetchjob_request_failed');}}
export function fetchJobErrorMessage(e:unknown):string {
 if(!(e instanceof FetchJobError))return w.invalid;
 if(e.kind==='sent')return w.blockedIntent;
 if(e.kind==='malformed')return w.malformed;
 if(e.kind==='invalid')return w.invalid;
 if(e.status===500)return w.schema;
 return w.statuses[e.status as keyof typeof w.statuses]??w.network;
}
async function request<T>(workspace:number,role:string,signal:AbortSignal,path:string,parse:(v:unknown)=>T,method:'GET'|'POST'='GET',body?:JobRequest):Promise<T>{
 if(!evidenceWriter(role))throw new FetchJobError('http',403);
 if(!positive(workspace))throw new FetchJobError('invalid');
 if(signal.aborted)throw new FetchJobError('boundary');
 const response=await apiFetch<unknown>(`/api/v1/backlink-catalog/${workspace}/evidence/${path}`,{method,signal,credentials:'include',cache:'no-store',...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(parseJobRequest(body))}:{})});
 if(signal.aborted)throw new FetchJobError('boundary');
 if(!response.ok)throw new FetchJobError(response.kind==='decode'?'malformed':'http',response.status);
 try{return parse(response.data);}catch{throw new FetchJobError('malformed');}
}
function idPath(id:string){if(!jobID(id))throw new FetchJobError('invalid');return id;}
export function listJobs(ws:number,role:string,signal:AbortSignal,offset=0){if(!Number.isInteger(offset)||offset<0||offset>10000)throw new FetchJobError('invalid');return request(ws,role,signal,`jobs?limit=20&offset=${offset}`,v=>parseJobs(v,ws));}
export function getJob(ws:number,role:string,id:string,signal:AbortSignal){return request(ws,role,signal,`jobs/${idPath(id)}`,v=>parseJob(v,ws,id));}
export function createJob(ws:number,role:string,data:JobRequest,signal:AbortSignal){return request(ws,role,signal,'jobs',v=>parseJob(v,ws),'POST',parseJobRequest(data));}
export function changeJob(ws:number,role:string,id:string,action:'cancel'|'revoke-terms',signal:AbortSignal){if(action!=='cancel'&&action!=='revoke-terms')throw new FetchJobError('invalid');return request(ws,role,signal,`jobs/${idPath(id)}/${action}`,v=>parseJob(v,ws,id),'POST');}
export function dispatchPending(ws:number,role:string,signal:AbortSignal){return request(ws,role,signal,'jobs/dispatch-pending',parseDispatch,'POST');}
export function getCapture(ws:number,role:string,id:string,job:string,signal:AbortSignal){idPath(job);return request(ws,role,signal,`captures/${idPath(id)}`,v=>parseCapture(v,ws,id,job));}
export function listCaptures(ws:number,role:string,signal:AbortSignal,offset=0){if(!Number.isInteger(offset)||offset<0||offset>10000)throw new FetchJobError('invalid');return request(ws,role,signal,`captures?limit=20&offset=${offset}`,v=>{if(!Array.isArray(v)||v.length>20)throw Error();const rows=v.map(x=>parseCapture(x,ws));if(new Set(rows.map(x=>x.id)).size!==rows.length)throw Error();return rows;});}
