import { createJob, getJob, changeJob, FetchJobError } from './fetchjob-api';
import { parseJobRequest, type JobRequest, type FetchJob } from './fetchjob-contracts';
import { evidenceWriter } from './evidence-workspaces';
// One immutable request, one POST attempt. A lost response never triggers a replay.
export class FetchIntent {
 readonly request:JobRequest;
 private sent=false;
 private acceptedID:string|null=null;
 private digest:string|null=null;
 constructor(readonly workspace:number,source:string,target:string,terms:boolean){
  this.request=parseJobRequest({source_url:source,target_url:target,terms_reviewed:terms,idempotency_key:globalThis.crypto.randomUUID()});
 }
 get submitted(){return this.sent;}
 get knownJobID(){return this.acceptedID;}
 private verify(job:FetchJob){if(job.workspace_id!==this.workspace||job.target_digest!==this.digest||(this.acceptedID!==null&&job.id!==this.acceptedID))throw new FetchJobError('malformed');return job;}
 async submit(role:string,signal:AbortSignal):Promise<FetchJob>{
  if(!evidenceWriter(role))throw new FetchJobError('http',403);
  if(signal.aborted)throw new FetchJobError('boundary');
  if(this.sent)throw new FetchJobError('sent');
  this.sent=true;
  const bytes=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(this.request.target_url));
  this.digest=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
  if(signal.aborted)throw new FetchJobError('boundary');
  const accepted=this.verify(await createJob(this.workspace,role,this.request,signal));
  this.acceptedID=accepted.id;
  return this.readback(role,signal);
 }
 async readback(role:string,signal:AbortSignal):Promise<FetchJob>{
  if(!this.acceptedID)throw new FetchJobError('sent');
  return this.verify(await getJob(this.workspace,role,this.acceptedID,signal));
 }
}
export async function changeAndReadback(workspace:number,role:string,id:string,action:'cancel'|'revoke-terms',signal:AbortSignal){
 await changeJob(workspace,role,id,action,signal);
 return getJob(workspace,role,id,signal);
}
export function epochLabel(seconds:number){return new Date(seconds*1000).toLocaleString('vi-VN',{timeZone:'UTC'})+' UTC';}
