/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node test harness. */
const {test}=require('node:test'),assert=require('node:assert/strict'),path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;if(!root)throw Error('Compile scoped helpers first');
const c=require(path.join(root,'components/backlink-catalog/fetchjob-contracts.js'));
const a=require(path.join(root,'components/backlink-catalog/fetchjob-api.js'));
const h=require(path.join(root,'components/backlink-catalog/fetchjob-helpers.js'));
const w=require(path.join(root,'components/backlink-catalog/fetchjob-wording.js')).fetchJobWording;
const {EvidenceBoundary}=require(path.join(root,'components/backlink-catalog/evidence-api.js'));
const {webcrypto}=require('node:crypto');if(!globalThis.crypto)globalThis.crypto=webcrypto;
const ID='00000000-0000-4000-8000-000000000001',CID='00000000-0000-4000-8000-000000000002';
const source='https://source.invalid/page',target='https://target.invalid/item?edition=A&edition=B';
const digest=require('node:crypto').createHash('sha256').update(target).digest('hex');
const request=()=>({source_url:source,target_url:target,terms_reviewed:true,idempotency_key:'synthetic-test'});
const job=(patch={})=>({id:ID,workspace_id:7,actor_id:9,source_url:source,target_url:'https://target.invalid/item',target_digest:digest,state:'queued',created_at:1796342400,updated_at:1796342400,attempts:0,lease_until:null,reason:null,terms_reviewed:true,capture_id:null,...patch});
const result=()=>({source_url:source,final_url:null,target_url:'https://target.invalid/item',captured_at:null,method:'unknown',http_status:null,content_type:null,body_complete:null,truncated:null,browser_rendered:null,js_required:null,login_required:null,challenge:null,state:'unverifiable',reason:'capture_unavailable',content_sha256:null,matches:[],matches_truncated:false,verification_scope:'supplied_html_unverified_origin',parser_policy:'offline-static-exact/v1',source:'caller_supplied_html',match_policy:'exact_http_resource_fragment_ignored_no_www_alias',freshness:'unknown',live_verified:false,index_status:'unknown',claimed_link_policy:null,limitations:['caller_capture_assertions_not_authenticated','static_tokenizer_no_rendering']});
const capture=()=>({id:CID,job_id:ID,workspace_id:7,actor_id:9,stored_at:1796342400,transport_method:'dns_pinned_http/v1',result:result()});
const signal=()=>new AbortController().signal;
async function transport(fn){const old=global.fetch;try{await fn();}finally{global.fetch=old;}}
const reply=v=>new Response(JSON.stringify(v));
test('strict four-field request with exact target query and literal affirmation',()=>{
 assert.deepEqual(c.parseJobRequest(request()),request());
 for(const patch of [{terms_reviewed:false},{terms_reviewed:'true'},{role:'admin'},{actor_id:9},{idempotency_key:''},{idempotency_key:'x'.repeat(101)},{idempotency_key:'invalid key'}])assert.throws(()=>c.parseJobRequest({...request(),...patch}));
 for(const k of Object.keys(request())){const r=request();delete r[k];assert.throws(()=>c.parseJobRequest(r));}
});
test('source URL guard mirrors no-query public host and default-port policy',()=>{
 for(const url of ['https://source.invalid/?','https://source.invalid/?a=b','https://source.invalid/#','https://user@source.invalid','http://127.0.0.1/','http://local/','https://site.internal/','https://0xabc.invalid/','https://site.invalid:8443/'])assert.equal(c.fetchURL(url,true),false,url);
 assert.equal(c.fetchURL('https://source.invalid:443/page',true),true);
});
test('target query preserves order, duplicate keys and case, excludes decoded sensitive keys',()=>{
 assert.equal(c.parseJobRequest(request()).target_url,target);
 for(const key of ['token','api_key','co%64e','%2574oken','Session','password','auth','jwt'])assert.throws(()=>c.parseJobRequest({...request(),target_url:`https://target.invalid/?${key}=x`}));
 for(const url of ['https://target.invalid/#x','https://user:pass@target.invalid/','https://target.invalid/%0a','javascript:alert(1)'])assert.equal(c.fetchURL(url,false),false);
 assert.equal(c.fetchURL('https://target.invalid:8443/?edition=',false),true);
});
test('exact 2048 Unicode-character URL and 100-character key caps',()=>{
 const prefix='https://source.invalid/';const boundary=prefix+'a'.repeat(2048-prefix.length);
 assert.equal(c.parseJobRequest({...request(),source_url:boundary,idempotency_key:'a'.repeat(100)}).source_url,boundary);
 assert.throws(()=>c.parseJobRequest({...request(),source_url:boundary+'a'}));
});
test('all actual job states accepted, strict keys workspace and identity required',()=>{
 for(const state of c.JOB_STATES)assert.equal(c.parseJob(job({state}),7).state,state);
 for(const patch of [{state:'complete'},{workspace_id:8},{actor_id:'9'},{attempts:4},{updated_at:0},{lease_until:'today'},{terms_reviewed:1},{capture_id:'bad'},{target_digest:'x'},{reason:'<script>secret</script>'},{source_url:source+'?secret=x'},{unexpected:true}])assert.throws(()=>c.parseJob(job(patch),7));
 assert.throws(()=>c.parseJob(job(),7,CID));const missing=job();delete missing.state;assert.throws(()=>c.parseJob(missing,7));
});
test('bounded job list and dispatch response are strict',()=>{
 assert.deepEqual(c.parseJobs([],7),[]);assert.throws(()=>c.parseJobs([job(),job()],7));assert.throws(()=>c.parseJobs(Array(21).fill(job()),7));
 assert.deepEqual(c.parseDispatch({examined:2,dispatched:1}),{examined:2,dispatched:1});
 for(const v of [{examined:21,dispatched:0},{examined:0,dispatched:1},{examined:'1',dispatched:0},{examined:1,dispatched:0,extra:true}])assert.throws(()=>c.parseDispatch(v));
});
test('capture provenance is separate from unverified parser origin and time remains null',()=>{
 assert.equal(c.parseCapture(capture(),7,CID,ID).result.captured_at,null);
 for(const patch of [{transport_method:'browser'},{workspace_id:8},{job_id:CID},{stored_at:'now'},{extra:1}])assert.throws(()=>c.parseCapture({...capture(),...patch},7,CID,ID));
 for(const patch of [{live_verified:true},{source:'live'},{verification_scope:'authenticated'},{index_status:'indexed'},{freshness:'fresh'},{captured_at:'2026-02-30T01:00:00Z'},{source_url:source+'?secret=x'},{matches:Array(21).fill({})}])assert.throws(()=>c.parseCapture({...capture(),result:{...result(),...patch}},7));
});
test('real-role admission prevents all requests for viewer/editor and invented roles',()=>transport(async()=>{
 let calls=0;global.fetch=async()=>{calls++;return reply(job());};
 for(const role of ['viewer','editor','owner','','Admin']){
  await assert.rejects(a.listJobs(7,role,signal()),e=>e.status===403);
  await assert.rejects(a.createJob(7,role,request(),signal()),e=>e.status===403);
  await assert.rejects(a.changeJob(7,role,ID,'cancel',signal()),e=>e.status===403);
  await assert.rejects(a.dispatchPending(7,role,signal()),e=>e.status===403);
 }
 assert.equal(calls,0);
}));
test('list uses exact bounded GET with credentials cache signal and no request role',()=>transport(async()=>{
 const controller=new AbortController();global.fetch=async(url,init)=>{assert.equal(url,'/api/v1/backlink-catalog/7/evidence/jobs?limit=20&offset=20');assert.equal(init.method,'GET');assert.equal(init.credentials,'include');assert.equal(init.cache,'no-store');assert.equal(init.signal,controller.signal);assert.equal(init.body,undefined);return reply([job()]);};
 assert.equal((await a.listJobs(7,'superadmin',controller.signal,20))[0].id,ID);
 for(const offset of [-1,1.5,10001])assert.throws(()=>a.listJobs(7,'admin',signal(),offset));
}));
test('create POST has exact body and accepted ID is read back once via GET',()=>transport(async()=>{
 const calls=[];global.fetch=async(url,init)=>{calls.push({url,init});return reply(job());};
 const intent=new h.FetchIntent(7,source,target,true),controller=new AbortController();
 assert.equal((await intent.submit('admin',controller.signal)).state,'queued');assert.equal(calls.length,2);
 assert.equal(calls[0].url,'/api/v1/backlink-catalog/7/evidence/jobs');assert.equal(calls[0].init.method,'POST');assert.equal(calls[0].init.headers['Content-Type'],'application/json');assert.deepEqual(JSON.parse(calls[0].init.body),intent.request);
 assert.equal(calls[1].url,`/api/v1/backlink-catalog/7/evidence/jobs/${ID}`);assert.equal(calls[1].init.method,'GET');
 for(const {init} of calls){assert.equal(init.credentials,'include');assert.equal(init.cache,'no-store');assert.equal(init.signal,controller.signal);}
 assert.equal(intent.knownJobID,ID);
}));
test('intent is immutable cryptographic stable key, changed input gets a new key',()=>{
 const intent=new h.FetchIntent(7,source,target,true);assert.equal(Object.isFrozen(intent.request),true);assert.match(intent.request.idempotency_key,/^[a-f0-9-]{36}$/);const key=intent.request.idempotency_key;
 assert.equal(intent.request.idempotency_key,key);
 for(const other of [new h.FetchIntent(7,source+'/new',target,true),new h.FetchIntent(7,source,target+'&edition=C',true),new h.FetchIntent(8,source,target,true)])assert.notEqual(other.request.idempotency_key,key);
});
test('ambiguous POST never retries or associates URL-matching list candidates',()=>transport(async()=>{
 const intent=new h.FetchIntent(7,source,target,true);let posts=0;global.fetch=async(url,init)=>{if(init.method==='POST'){posts++;throw Error('private transport');}return reply([job()]);};
 await assert.rejects(intent.submit('admin',signal()));assert.equal(intent.submitted,true);assert.equal(intent.knownJobID,null);
 assert.equal((await a.listJobs(7,'admin',signal())).length,1);assert.equal(intent.knownJobID,null);
 await assert.rejects(intent.submit('admin',signal()),e=>e.kind==='sent');await assert.rejects(intent.readback('admin',signal()));assert.equal(posts,1);
}));
test('concurrent submit calls cannot race into duplicate POSTs',()=>transport(async()=>{
 let posts=0;global.fetch=async()=>{posts++;return reply(job());};const intent=new h.FetchIntent(7,source,target,true);
 const results=await Promise.allSettled([intent.submit('admin',signal()),intent.submit('admin',signal())]);assert.equal(results.filter(x=>x.status==='fulfilled').length,1);assert.equal(posts,2); // one POST, one GET
}));
test('accepted response with wrong target digest cannot become a known job',()=>transport(async()=>{
 global.fetch=async()=>reply(job({target_digest:'b'.repeat(64)}));const intent=new h.FetchIntent(7,source,target,true);
 await assert.rejects(intent.submit('admin',signal()),e=>e.kind==='malformed');assert.equal(intent.knownJobID,null);
}));
test('failed readback retains accepted ID for explicit GET reconciliation only',()=>transport(async()=>{
 const calls=[];let fail=true;global.fetch=async(url,init)=>{calls.push(init.method);if(init.method==='GET'&&fail)return new Response('private detail',{status:500});return reply(job());};const intent=new h.FetchIntent(7,source,target,true);
 await assert.rejects(intent.submit('admin',signal()));assert.equal(intent.knownJobID,ID);fail=false;assert.equal((await intent.readback('admin',signal())).id,ID);assert.deepEqual(calls,['POST','GET','GET']);
}));
test('wrong workspace, job ID or digest in readback never passes validation',()=>transport(async()=>{
 for(const patch of [{workspace_id:8},{id:CID},{target_digest:'c'.repeat(64)}]){global.fetch=async(url,init)=>reply(job(init.method==='GET'?patch:{}));const intent=new h.FetchIntent(7,source,target,true);await assert.rejects(intent.submit('admin',signal()),e=>e.kind==='malformed');}
}));
test('cancel and revoke are distinct empty-body POSTs followed by GET readback',()=>transport(async()=>{
 for(const action of ['cancel','revoke-terms']){const calls=[];global.fetch=async(url,init)=>{calls.push({url,init});return reply(job({state:'cancelled',terms_reviewed:action!=='revoke-terms'}));};const row=await h.changeAndReadback(7,'admin',ID,action,signal());assert.equal(row.state,'cancelled');assert.equal(calls.length,2);assert.equal(calls[0].url,`/api/v1/backlink-catalog/7/evidence/jobs/${ID}/${action}`);assert.equal(calls[0].init.method,'POST');assert.equal(calls[0].init.body,undefined);assert.equal(calls[1].init.method,'GET');}
}));
test('repair dispatch is explicit POST, captures are bounded authenticated reads',()=>transport(async()=>{
 const calls=[];global.fetch=async(url,init)=>{calls.push({url,init});return reply(url.endsWith('dispatch-pending')?{examined:2,dispatched:0}:url.includes('?')?[capture()]:capture());};
 await a.dispatchPending(7,'admin',signal());await a.listCaptures(7,'admin',signal());await a.getCapture(7,'admin',CID,ID,signal());
 assert.equal(calls[0].init.method,'POST');assert.equal(calls[1].url,'/api/v1/backlink-catalog/7/evidence/captures?limit=20&offset=0');assert.equal(calls[2].init.method,'GET');
}));
test('HTTP failures including actual 409 limits remain static without echoing details',()=>transport(async()=>{
 for(const status of [401,403,404,409,413,422,423,429,500,503]){global.fetch=async()=>new Response(JSON.stringify({detail:'<script>private secret</script>'}),{status});await assert.rejects(a.listJobs(7,'admin',signal()),e=>{const message=a.fetchJobErrorMessage(e);assert.equal(message,status===500?w.schema:w.statuses[status]);assert.equal(message.includes('private'),false);return true;});}
 assert.ok(w.schema.includes('chưa xác định nguyên nhân'));
}));
test('malformed successful replies and network failures expose no raw diagnostic',()=>transport(async()=>{
 for(const value of [null,{},[job({state:'lost'})]]){global.fetch=async()=>reply(value);await assert.rejects(a.listJobs(7,'admin',signal()),e=>a.fetchJobErrorMessage(e)===w.malformed);}
 global.fetch=async()=>{throw Error('private secret');};await assert.rejects(a.listJobs(7,'admin',signal()),e=>a.fetchJobErrorMessage(e)===w.network);
}));
test('aborted old workspace requests cannot accept delayed replies or send new requests',()=>transport(async()=>{
 const boundary=new EvidenceBoundary();let release,calls=0;global.fetch=()=>{calls++;return new Promise(resolve=>{release=resolve;});};
 const pending=a.getJob(7,'admin',ID,boundary.signal);boundary.dispose();release(reply(job()));await assert.rejects(pending,e=>e.kind==='boundary');await assert.rejects(a.listJobs(8,'admin',boundary.signal));assert.equal(calls,1);
}));
test('aborted intent before submission sends nothing and remains unsubmitted',()=>transport(async()=>{
 let calls=0;global.fetch=async()=>{calls++;return reply(job());};const controller=new AbortController();controller.abort();const intent=new h.FetchIntent(7,source,target,true);
 await assert.rejects(intent.submit('admin',controller.signal));assert.equal(calls,0);assert.equal(intent.submitted,false);
}));
test('panel wiring clears identity by workspace/user/role and has no automatic writes or unsafe rendering',()=>{
 const fs=require('node:fs');const base=path.join(__dirname,'../src/components/backlink-catalog');const panel=fs.readFileSync(path.join(base,'FetchJobsPanel.tsx'),'utf8'),mount=fs.readFileSync(path.join(base,'EvidenceWorkspacePanel.tsx'),'utf8');
 assert.ok(mount.includes('key={`fetch:${selected.id}:${userId}:${role}`}'));
 for(const forbidden of ['dangerouslySetInnerHTML','<iframe','href=','localStorage','sessionStorage','setInterval','setTimeout','useWorkspaceStore','type="file"'])assert.equal(panel.includes(forbidden),false,forbidden);
 for(const required of ['boundary.dispose()','b.accepts()','setConfirmation','setTerms(false)','intent.current=null','lock.current','w.unverified'])assert.ok(panel.includes(required),required);
 const mountEffect=panel.slice(panel.indexOf('useEffect(()=>{'),panel.indexOf('useEffect(()=>()=>'));
 assert.ok(mountEffect.includes('listJobs('));for(const forbidden of ['submit(','dispatchPending(','changeAndReadback(','createJob('])assert.equal(mountEffect.includes(forbidden),false);
});
test('abort after accepted POST prevents automatic GET, no repeat POST is possible',()=>transport(async()=>{
 const controller=new AbortController(),methods=[];global.fetch=async(url,init)=>{methods.push(init.method);controller.abort();return reply(job());};
 const intent=new h.FetchIntent(7,source,target,true);await assert.rejects(intent.submit('admin',controller.signal),e=>e.kind==='boundary');
 await assert.rejects(intent.submit('admin',signal()),e=>e.kind==='sent');assert.deepEqual(methods,['POST']);assert.equal(intent.knownJobID,null);
}));
test('actual server 409 admission codes do not create client timers or automatic retries',()=>transport(async()=>{
 for(const detail of ['evidence_active_limit','evidence_rate_limit','idempotency_payload_conflict','evidence_transaction_conflict']){let calls=0;global.fetch=async()=>{calls++;return new Response(JSON.stringify({detail}),{status:409});};const intent=new h.FetchIntent(7,source,target,true);await assert.rejects(intent.submit('admin',signal()),e=>e.status===409&&a.fetchJobErrorMessage(e)===w.statuses[409]);await assert.rejects(intent.submit('admin',signal()),e=>e.kind==='sent');assert.equal(calls,1);}
}));
