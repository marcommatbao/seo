/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node harness. */
const {test}=require('node:test'),assert=require('node:assert/strict'),path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;if(!root)throw Error('Compile helpers first');
const c=require(path.join(root,'components/backlink-catalog/schedule-contracts.js'));
const a=require(path.join(root,'components/backlink-catalog/schedule-api.js'));
const {ScheduleIntent}=require(path.join(root,'components/backlink-catalog/schedule-helpers.js'));
const {webcrypto,createHash}=require('node:crypto');if(!globalThis.crypto)globalThis.crypto=webcrypto;
const id='00000000-0000-4000-8000-000000000001',source='https://source.invalid/page',target='https://target.invalid/item?edition=A&edition=B';
const digest=createHash('sha256').update(target).digest('hex');
const body=()=>({source_url:source,target_url:target,terms_reviewed:true,enabled:false,interval_seconds:86400});
const row=(p={})=>({id,workspace_id:7,actor_id:9,source_url:source,target_url:'https://target.invalid/item',target_digest:digest,terms_reviewed:true,enabled:false,version:1,interval_seconds:86400,next_due:1796428800,retry_after:0,created_at:1796342400,updated_at:1796342400,...p});
const signal=()=>new AbortController().signal;
const reply=v=>new Response(JSON.stringify(v));
async function transport(fn){const old=global.fetch;try{await fn();}finally{global.fetch=old;}}
test('request is exact, disabled and preserves full target identity',()=>{
 assert.deepEqual(c.parseScheduleRequest(body()),body());
 for(const p of [{enabled:true},{enabled:0},{terms_reviewed:false},{terms_reviewed:'true'},{interval_seconds:'86400'},{interval_seconds:86400.5},{interval_seconds:86399},{interval_seconds:31536001},{idempotency_key:null},{actor_id:1}])assert.throws(()=>c.parseScheduleRequest({...body(),...p}));
 for(const k of Object.keys(body())){const b=body();delete b[k];assert.throws(()=>c.parseScheduleRequest(b));}
});
test('exact existing job URL guards used without URL normalization',()=>{
 for(const url of ['http://127.0.0.1/','https://site.invalid/?','https://site.invalid/#','https://u:p@site.invalid/','https://site.internal/'])assert.throws(()=>c.parseScheduleRequest({...body(),source_url:url}));
 for(const key of ['token','co%64e','%2574oken','Session','api_key'])assert.throws(()=>c.parseScheduleRequest({...body(),target_url:`https://target.invalid/?${key}=x`}));
 assert.equal(c.parseScheduleRequest(body()).target_url,target);
});
test('editable days convert strictly to bounded integer seconds',()=>{
 for(const [s,n] of [['1',86400],['1.5',129600],['1.1',95040],['365',31536000]])assert.equal(c.intervalDays(s),n);
 for(const s of ['', ' 1','1e2','Infinity','NaN','0.99','366','1.00000001','-1','0x10'])assert.throws(()=>c.intervalDays(s));
});
test('view exact fields, epoch seconds, no nullable or unknown substitutions',()=>{
 assert.deepEqual(c.parseSchedule(row(),7),row());
 for(const p of [{workspace_id:8},{actor_id:0},{id:'bad'},{version:0},{version:'1'},{enabled:'false'},{terms_reviewed:null},{next_due:null},{next_due:1796428800000},{retry_after:-1},{created_at:'2026-01-01'},{updated_at:0},{interval_seconds:1},{target_digest:'x'},{source_url:source+'?a=b'},{target_url:target},{extra:1}])assert.throws(()=>c.parseSchedule(row(p),7));
 for(const k of Object.keys(row())){const r=row();delete r[k];assert.throws(()=>c.parseSchedule(r,7));}
});
test('bounded unique lists reject oversized responses',()=>{
 assert.deepEqual(c.parseSchedules([],7),[]);assert.throws(()=>c.parseSchedules([row(),row()],7));assert.throws(()=>c.parseSchedules(Array(21).fill(row()),7));
});
test('patch exact current version and literal fresh consent',()=>{
 assert.deepEqual(c.parseSchedulePatch({expected_version:2,enabled:false,terms_reviewed:false}),{expected_version:2,enabled:false,terms_reviewed:false});
 for(const p of [{expected_version:0,enabled:false,terms_reviewed:false},{expected_version:1,enabled:true,terms_reviewed:false},{expected_version:1,enabled:true,terms_reviewed:'true'},{expected_version:1,enabled:false,terms_reviewed:false,interval_seconds:86400}])assert.throws(()=>c.parseSchedulePatch(p));
});
test('roles denied without transport; bounded GET exact path and options',()=>transport(async()=>{
 let calls=0;global.fetch=async(url,opts)=>{calls++;assert.equal(url,'/api/v1/backlink-catalog/7/evidence/schedules?limit=20&offset=20');assert.equal(opts.method,'GET');assert.equal(opts.credentials,'include');assert.equal(opts.cache,'no-store');assert.ok(opts.signal);return reply([]);};
 for(const role of ['viewer','editor','owner','Admin']){await assert.rejects(a.listSchedules(7,role,signal()),e=>e.status===403);await assert.rejects(a.createSchedule(7,role,signal(),body()),e=>e.status===403);await assert.rejects(a.patchSchedule(7,role,signal(),id,{expected_version:1,enabled:true,terms_reviewed:true}),e=>e.status===403);}
 assert.equal(calls,0);await a.listSchedules(7,'admin',signal(),20);assert.equal(calls,1);
 for(const offset of [-1,10001,0.5])assert.throws(()=>a.listSchedules(7,'admin',signal(),offset));
}));
test('POST one attempt, exact payload and digest, never list to claim ownership',()=>transport(async()=>{
 let calls=0;global.fetch=async(url,opts)=>{calls++;assert.equal(url,'/api/v1/backlink-catalog/7/evidence/schedules');assert.equal(opts.method,'POST');assert.deepEqual(JSON.parse(opts.body),body());return reply(row());};
 const intent=new ScheduleIntent(7,body());assert.equal((await intent.submit('superadmin',signal())).id,id);assert.equal(intent.submitted,true);await assert.rejects(intent.submit('admin',signal()));assert.equal(calls,1);
}));
test('lost/malformed/HTTP POST outcome stays locked with no automatic retry',()=>transport(async()=>{
 for(const response of ['network','html','conflict','digest']){let calls=0;global.fetch=async()=>{calls++;if(response==='network')throw Error('private');if(response==='html')return new Response('<html>private</html>');if(response==='conflict')return new Response('{}',{status:409});return reply(row({target_digest:'a'.repeat(64)}));};const intent=new ScheduleIntent(7,body());await assert.rejects(intent.submit('admin',signal()));assert.equal(intent.submitted,true);await assert.rejects(intent.submit('admin',signal()));assert.equal(calls,1);}
}));
test('aborted or unauthorized intent never sent; concurrent submit cannot duplicate',()=>transport(async()=>{
 let calls=0;global.fetch=async()=>{calls++;return reply(row());};const intent=new ScheduleIntent(7,body());const ctl=new AbortController();ctl.abort();await assert.rejects(intent.submit('admin',ctl.signal));await assert.rejects(intent.submit('viewer',signal()));assert.equal(intent.submitted,false);assert.equal(calls,0);const r=await Promise.allSettled([intent.submit('admin',signal()),intent.submit('admin',signal())]);assert.equal(r.filter(x=>x.status==='fulfilled').length,1);assert.equal(calls,1);
}));
test('PATCH current version, one request, verified version/status readback',()=>transport(async()=>{
 let calls=0;const data={expected_version:1,enabled:true,terms_reviewed:true};global.fetch=async(url,opts)=>{calls++;assert.equal(url,`/api/v1/backlink-catalog/7/evidence/schedules/${id}`);assert.equal(opts.method,'PATCH');assert.deepEqual(JSON.parse(opts.body),data);return reply(row({version:2,enabled:true}));};assert.equal((await a.patchSchedule(7,'admin',signal(),id,data)).version,2);assert.equal(calls,1);
 global.fetch=async()=>reply(row());await assert.rejects(a.patchSchedule(7,'admin',signal(),id,data));
}));
test('conflicts and missing routes use controlled wording without raw error bodies',()=>transport(async()=>{
 for(const status of [404,405,409,500]){let calls=0;global.fetch=async()=>{calls++;return new Response(JSON.stringify({detail:'<html>private-secret</html>'}),{status});};try{await a.patchSchedule(7,'admin',signal(),id,{expected_version:1,enabled:false,terms_reviewed:false});assert.fail();}catch(e){assert.doesNotMatch(a.scheduleError(e),/private-secret|<html>/);if(status===404||status===405)assert.match(a.scheduleError(e),/route/);}assert.equal(calls,1);}
}));
test('identity boundary abort suppresses response and transport never polls',()=>transport(async()=>{
 const ctl=new AbortController();global.fetch=async()=>{ctl.abort();return reply([row()]);};await assert.rejects(a.listSchedules(7,'admin',ctl.signal),e=>e.kind==='boundary');
}));

test('panel inherits identity remount, clears and aborts, requires fresh confirmations and has no runtime control',()=>{
 const fs=require('node:fs'),base=path.join(__dirname,'../src/components/backlink-catalog');
 const panel=fs.readFileSync(path.join(base,'SchedulePanel.tsx'),'utf8'),parent=fs.readFileSync(path.join(base,'FetchJobsPanel.tsx'),'utf8'),mount=fs.readFileSync(path.join(base,'EvidenceWorkspacePanel.tsx'),'utf8');
 assert.ok(mount.includes('key={`fetch:${selected.id}:${userId}:${role}`}'));assert.ok(parent.includes('<SchedulePanel workspaceId={workspaceId} role={role}/>'));
 for(const value of ['operation.current?.dispose()','intent.current=null','b.accepts()','setConsent(false)','expected_version:row.version','enabled:false','intervalDays(days)','busy||sent||chosen!==null','w.confirmDisable','w.confirmEnable','w.terms','w.runtime','aria-live="polite"'])assert.ok(panel.includes(value),value);
 for(const value of ['setInterval','setTimeout','dangerouslySetInnerHTML','localStorage','sessionStorage','href=','useWorkspaceStore'])assert.equal(panel.includes(value),false,value);
 const effect=panel.slice(panel.indexOf('useEffect('),panel.indexOf('async function run'));assert.ok(effect.includes('listSchedules'));for(const value of ['createSchedule(','patchSchedule(','submit('])assert.equal(effect.includes(value),false);
});
