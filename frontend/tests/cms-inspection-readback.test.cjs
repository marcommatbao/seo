// Production TypeScript compiled locally; all requests mocked, no live APIs.
async function main() {
const { test } = await import('node:test');
const { default: assert } = await import('node:assert/strict');
const fs = await import('node:fs');
const path = await import('node:path');
const { execFileSync } = await import('node:child_process');
const build = fs.mkdtempSync('/tmp/cms-inspection-ui-');
execFileSync(path.join(__dirname,'../node_modules/.bin/tsc'), ['--target','es2020','--module','commonjs','--lib','es2020,dom','--skipLibCheck','--strict','--outDir',build,'src/lib/cmsInspection.ts','src/lib/moduleRequests.ts'], {cwd:path.join(__dirname,'..')});
const { default: h } = await import(path.join(build,'cmsInspection.js'));
const { RequestChannel } = (await import(path.join(build,'moduleRequests.js'))).default;
const id = '12345678-1234-1234-1234-123456789abc';
const other = '22345678-1234-1234-1234-123456789abc';
const at = '2026-12-08T01:02:03+00:00';
const urls = Array.from({length:5},(_,i) => `https://example.com/Case${i}?q=A`);
function batch() {return {id,workspace_id:7,status:'completed',started_at:at,completed_at:at,total_urls:5,checked_urls:5,results_summary:{schema_version:1,source:'cms_inspection',configured_property:'sc-domain:example.com',requested_urls:urls,accepted:5,errors:0,unattempted:0,google_checked_urls:5,google_indexed_urls:5,measured_google_index_rate:100,observations:urls.map(url=>({url,source:'cms_inspection',check_method:'gsc_api',status:'indexed',verdict:'PASS',site_url_used:null,observed_at:at})),attempt_errors:[]}};}
const history = () => ({sessions:[batch()],total_sessions:1});
const post = () => ({batch_id:id,batch:batch(),results:batch().results_summary.observations,total:5,requested:5,unattempted:0,require_gsc:true,crawler_fallback:0});
const preview = () => ({workspace_id:7,source:'cms_list',page:1,limit:20,has_next:null,total:null,requests_used:1,fetched:1,accepted:1,rejected:0,duplicates:0,urls:[{url:urls[0],source:'cms_list',publication_status:'published'}]});
const signal = () => new AbortController().signal;
async function mock(fn,run) {const original=global.fetch;global.fetch=fn;try{await run();}finally{global.fetch=original;}}
test('preview request bounded page 1..100, limit20, same origin and strict unknown/false metadata',()=>{
 for(const page of [1,100]) {const init=h.previewRequest(7,page,signal());assert.deepEqual(JSON.parse(init.body),{workspace_id:7,page,limit:20});assert.equal(init.credentials,'same-origin');}
 for(const page of [0,101,1.5]) assert.throws(()=>h.previewRequest(7,page,signal()));
 for(const has_next of [null,false,true]) assert.equal(h.parsePreview({...preview(),has_next},1,7).has_next,has_next);
 for(const value of [{has_next:'true'},{total:true},{total:-1},{accepted:2},{workspace_id:8},{source:'crawler'},{page:2},{limit:21}]) assert.throws(()=>h.parsePreview({...preview(),...value},1,7));
});
test('5 PASS readback yields 100%, actual null property remains unknown, not old 500-row rate',()=>{
 const b=h.parseHistory(history(),7,id,urls); assert.equal(b.results_summary.measured_google_index_rate,100);assert.equal(b.results_summary.observations[0].site_url_used,null);assert.equal(b.total_urls,5);
});
test('strict batch rejects mismatched identity, source, status, count, timestamp, schema and requested URLs',()=>{
 const changes=[b=>b.id=other,b=>b.workspace_id=8,b=>b.status='failed',b=>b.checked_urls=4,b=>b.results_summary.source='crawler',b=>b.results_summary.schema_version=2,b=>b.results_summary.errors=1,b=>b.results_summary.google_indexed_urls=0,b=>b.results_summary.measured_google_index_rate=1,b=>b.results_summary.observations[0].observed_at='2026-02-30T01:02:03Z',b=>delete b.results_summary.observations[0].site_url_used,b=>b.results_summary.observations[0].source='crawler',b=>b.results_summary.observations[0].status='error',b=>b.results_summary.accepted=true,b=>b.results_summary.observations[0].observed_at='yesterday'];
 for(const change of changes){const b=batch();change(b);assert.throws(()=>h.parseHistory({sessions:[b],total_sessions:1},7,id,urls));}
 assert.throws(()=>h.parseHistory(history(),7,id,[urls[0]]));
});
test('single POST then explicit no-store GET with exact batch and workspace; no iteration or retries',async()=>{
 const calls=[];await mock(async(url,init)=>{calls.push([url,init]);return new Response(JSON.stringify(calls.length===1?post():history()));},async()=>{
 const result=await h.inspect(7,urls,signal());assert.equal(result.id,id);assert.equal(calls.length,1);
 const b=await h.readBatch(7,result.id,signal(),urls);assert.equal(b.id,id);assert.equal(calls.length,2);
 assert.deepEqual(JSON.parse(calls[0][1].body),{workspace_id:7,urls,require_gsc:true});
 assert.equal(calls[1][0],`/api/v1/index/scan-history/7?batch_id=${id}&limit=20`);assert.equal(calls[1][1].cache,'no-store');assert.equal(calls[1][1].method,'GET');assert.equal(calls[1][1].body,undefined);
 });
});
test('POST mismatched embedded batch retains known id but cannot confirm payload',async()=>{
 const p=post();p.batch.id=other;await mock(async()=>new Response(JSON.stringify(p)),async()=>{assert.deepEqual(await h.inspect(7,urls,signal()),{id,batch:null});});
});
test('404 and empty history cannot confirm saved; no retry',async()=>{
 for(const [status,value] of [[404,{}],[200,{sessions:[],total_sessions:0}],[200,{sessions:[batch()],total_sessions:0}]]) {let calls=0;await mock(async()=>{calls++;return new Response(JSON.stringify(value),{status});},async()=>{await assert.rejects(h.readBatch(7,id,signal(),urls));assert.equal(calls,1);});}
});
test('503 persistence exposes only validated batch id; failed GET yields no stale batch',async()=>{
 let calls=0;await mock(async()=>{calls++;return new Response(JSON.stringify({detail:{code:'inspection_persistence_failed',batch_id:id,message:'secret raw <html>'}}),{status:503});},async()=>{
 assert.deepEqual(await h.inspect(7,urls,signal()),{id,batch:null});await assert.rejects(h.readBatch(7,id,signal(),urls));assert.equal(calls,2);
 });
});
test('unknown POST and repeated explicit mutations never retry automatically or assert Google not called',async()=>{
 let calls=0;await mock(async()=>{calls++;throw Error('secret provider');},async()=>{
 await assert.rejects(h.inspect(7,urls,signal()));assert.equal(calls,1);await assert.rejects(h.inspect(7,urls,signal()));assert.equal(calls,2);
 });
 await mock(async()=>new Response(JSON.stringify({batch_id:'not-uuid'})),async()=>assert.deepEqual(await h.inspect(7,urls,signal()),{id:null,batch:null}));
 let callsInvalid=0;await mock(async()=>{callsInvalid++;throw Error();},async()=>{await assert.rejects(h.inspect(7,[...urls,...urls,...urls],signal()));assert.equal(callsInvalid,0);});
});
test('abort/workspace generation makes pending old read ineligible; cancellation reaches fetch',async()=>{
 const channel=new RequestChannel();const first=channel.begin();let release;
 await mock((_url,init)=>new Promise(resolve=>{release=()=>resolve(new Response(JSON.stringify(history())));assert.equal(init.signal,first.signal);}),async()=>{
 const pending=h.readBatch(7,id,first.signal,urls);const second=channel.begin();assert.equal(first.signal.aborted,true);assert.equal(first.current(),false);assert.equal(second.current(),true);release();await pending;assert.equal(first.current(),false);channel.cancel();assert.equal(second.current(),false);
 });
});
test('legacy object and JSON summary compatibility does not invent zero values',()=>{
 assert.deepEqual(h.legacySummary('{"indexed":2}'),{indexed:2});assert.deepEqual(h.legacySummary({errors:3}),{errors:3});assert.deepEqual(h.legacySummary('bad'),{});assert.equal(h.historicalCount(undefined),'Chưa rõ');assert.equal(h.historicalCount(0),0);
});
test('component wiring supplements executable requests: lock, reset, strict next, stable refresh, no token access',()=>{
 const component=fs.readFileSync(path.join(__dirname,'../src/app/index-manager/components/CmsUrlSource.tsx'),'utf8');
 const page=fs.readFileSync(path.join(__dirname,'../src/app/index-manager/page.tsx'),'utf8');
 assert.match(component,/preview\?\.has_next !== true/);assert.match(component,/mutationLock.current = true/);assert.match(component,/if \(gate.current \|\|/);assert.match(component,/setSelected\(\[\]\); setBatch\(null\)/);assert.match(component,/return \(\) => requests.cancel\(\)/);assert.match(component,/if \(!request.current\(\)\) return/);assert.match(component,/await reconcile\(batchId/);assert.match(component,/saved.current !== batchId/);
 assert.match(page,/const onCmsSaved = useCallback/);assert.match(page,/<CmsUrlSource key=\{workspaceId\}/);assert.doesNotMatch(component,/localStorage|access_token|setInterval|dangerouslySetInnerHTML/);
});
test('partial and failed batch distinguish reliable, error and unattempted; no false zero rate',()=>{
 const b=batch(),s=b.results_summary;b.status='partial';b.checked_urls=4;s.observations=s.observations.slice(0,3);s.accepted=3;s.errors=1;s.unattempted=1;s.google_checked_urls=3;s.google_indexed_urls=3;s.attempt_errors=[{url:urls[3],observed_at:at,reason_code:'gsc_unavailable'}];
 assert.equal(h.parseBatch(b,7,id,urls).status,'partial');
 b.status='failed';b.checked_urls=1;s.observations=[];s.accepted=0;s.google_checked_urls=0;s.google_indexed_urls=0;s.unattempted=4;s.measured_google_index_rate=null;
 assert.equal(h.parseBatch(b,7,id,urls).results_summary.measured_google_index_rate,null);
 s.measured_google_index_rate=0;assert.throws(()=>h.parseBatch(b,7,id,urls));
});
test('malformed 200 POST results never accepted; readback mismatch cannot confirm',async()=>{
 const p=post();p.results[0].source='crawler';await mock(async()=>new Response(JSON.stringify(p)),async()=>assert.deepEqual(await h.inspect(7,urls,signal()),{id,batch:null}));
 const value=history();value.sessions[0].id=other;await mock(async()=>new Response(JSON.stringify(value)),async()=>assert.rejects(h.readBatch(7,id,signal(),urls)));
});

}
main().catch(error => { console.error(error); process.exitCode = 1; });
