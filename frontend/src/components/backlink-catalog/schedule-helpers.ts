import { createSchedule } from './schedule-api';
import { parseScheduleRequest, type ScheduleRequest } from './schedule-contracts';
import { evidenceWriter } from './evidence-workspaces';
import { FetchJobError } from './fetchjob-api';
export class ScheduleIntent {
 readonly request:ScheduleRequest;private sent=false;
 constructor(readonly workspace:number,data:ScheduleRequest){this.request=parseScheduleRequest(data);}
 get submitted(){return this.sent;}
 async submit(role:string,signal:AbortSignal){
  if(!evidenceWriter(role))throw new FetchJobError('http',403);if(signal.aborted)throw new FetchJobError('boundary');if(this.sent)throw new FetchJobError('sent');
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(this.request.target_url));
  if(signal.aborted)throw new FetchJobError('boundary');if(this.sent)throw new FetchJobError('sent');this.sent=true;
  const row=await createSchedule(this.workspace,role,signal,this.request);
  const digest=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
  if(row.target_digest!==digest||row.enabled!==false||row.terms_reviewed!==true||row.interval_seconds!==this.request.interval_seconds||row.version!==1)throw new FetchJobError('malformed');return row;
 }
}
