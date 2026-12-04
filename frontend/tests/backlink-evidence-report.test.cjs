/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node test harness. */
const {test}=require('node:test');const assert=require('node:assert/strict');const path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;
const r=require(path.join(root,'components/backlink-catalog/evidence-report.js'));
const c=require(path.join(root,'components/backlink-catalog/evidence-contracts.js'));
const time='2026-12-04T01:02:03Z';
const fixture=()=>({source_url:'https://unit.invalid/source',final_url:'https://unit.invalid/final',target_url:'https://unit.invalid/target',captured_at:null,method:'unknown',http_status:200,content_type:'text/html',...Object.fromEntries(c.FLAGS.map(k=>[k,null])),state:'present_in_supplied_document',reason:null,content_sha256:'a'.repeat(64),matches:[{ordinal:1,href:'https://unit.invalid/target',text:'private anchor <script>text</script>',empty_anchor:false,rel:[],nofollow:false,sponsored:false,ugc:false,follow_interpretation:'no_nofollow_token_not_seo_guarantee'}],matches_truncated:false,verification_scope:'supplied_html_unverified_origin',parser_policy:'offline-static-exact/v1',source:'caller_supplied_html',match_policy:'exact_http_resource_fragment_ignored_no_www_alias',freshness:'unknown',live_verified:false,index_status:'unknown',claimed_link_policy:null,limitations:['caller_capture_assertions_not_authenticated','static_tokenizer_no_rendering']});
const safeError=e=>e.message==='invalid_evidence_report';
test('versioned strict report preserves scope, unknown capture and honest verification',()=>{
 const report=r.createReport(17,fixture(),time);
 assert.equal(report.schema,'genseo-supplied-html-evidence/v1');assert.equal(report.scope.workspace_id,17);
 assert.equal(report.scope.metadata_privacy,'user_private_business_metadata');assert.equal(report.result.captured_at,null);
 assert.equal(report.exported_at,time);assert.equal(report.result.live_verified,false);assert.equal(report.result.index_status,'unknown');
 assert.equal(report.result.content_sha256,'a'.repeat(64));assert.deepEqual(r.parseReport(r.serializeReport(report)),report);
 const f=fixture();f.captured_at='2020-01-02T03:04:05+07:00';assert.equal(r.createReport(17,f,time).result.captured_at,f.captured_at);
});
test('snapshot is detached and recursively immutable; canonical order stable, export clock excluded from stable snapshot',()=>{
 const f=fixture();const report=r.createReport(17,f,time);f.matches[0].text='changed';f.limitations.pop();
 assert.equal(report.result.matches[0].text,'private anchor <script>text</script>');
 for(const value of [report,report.scope,report.result,report.result.matches,report.result.matches[0],report.result.limitations])assert.ok(Object.isFrozen(value));
 const reversed=Object.fromEntries(Object.entries(fixture()).reverse());assert.equal(r.serializeReport(report),r.serializeReport(r.createReport(17,reversed,time)));
 const later=r.createReport(17,fixture(),'2026-12-05T01:02:03Z');assert.notEqual(r.serializeReport(report),r.serializeReport(later));assert.equal(r.canonicalReportSnapshot(report),r.canonicalReportSnapshot(later));
});
test('raw HTML and arbitrary secrets never admitted; query-bearing input must pass sanitized response boundary',()=>{
 const sentinel='RAW_HTML_SECRET_SENTINEL';const f=fixture();
 assert.throws(()=>r.createReport(17,{...f,html:sentinel},time),safeError);
 for(const key of ['source_url','final_url','target_url'])assert.throws(()=>r.createReport(17,{...f,[key]:f[key]+'?signedtoken=SECRET#private'},time),safeError);
 assert.throws(()=>r.createReport(17,{...f,matches:[{...f.matches[0],href:f.target_url+'?secret=1'}]},time),safeError);
 const serialized=r.serializeReport(r.createReport(17,f,time));assert.equal(serialized.includes(sentinel),false);assert.equal(serialized.includes('signedtoken'),false);
 assert.ok(serialized.includes('private anchor')); // No blanket DLP claim: anchor content remains user-private.
});
test('malformed schema, oversize, unknown keys, invalid result invariants fail with fixed safe error',()=>{
 const report=r.createReport(17,fixture(),time);
 for(const patch of [{schema:'v2'},{extra:'SECRET'},{scope:{...report.scope,workspace_id:0}},{scope:{...report.scope,name:'SECRET'}},{exported_at:'today'},{result:{...fixture(),live_verified:true}},{result:{...fixture(),matches:[]}},{result:{...fixture(),content_sha256:null}}])assert.throws(()=>r.parseReport(JSON.stringify({...report,...patch})),safeError);
 for(const input of ['SECRET',null,' '.repeat(r.REPORT_LIMIT+1),'null','[]'])assert.throws(()=>r.parseReport(input),safeError);
 for(const id of [0,-1,'17',1.5,NaN])assert.throws(()=>r.createReport(id,fixture(),time),safeError);
});
test('unknown, error and unverifiable analyses cannot produce an export',()=>{
 for(const [state,reason] of [['unknown','capture_not_complete_static'],['error','parse_error'],['unverifiable','http_unavailable']]){
  const f={...fixture(),state,reason,matches:[]};assert.equal(r.reportable(f),false);assert.throws(()=>r.createReport(17,f,time),safeError);
 }
});
test('download uses JSON blob, fixed filename and removes link; object URL revoked after click',()=>{
 const originals={document:global.document,create:URL.createObjectURL,revoke:URL.revokeObjectURL,timer:global.setTimeout};let blob,revoked,removed=false,clicked=false,cleanup;
 const link={click(){clicked=true;assert.equal(this.download,'evidence-report.json');assert.equal(this.href,'blob:local');},remove(){removed=true;}};
 try{
  global.document={createElement(tag){assert.equal(tag,'a');return link;},body:{appendChild(value){assert.equal(value,link);}}};
  URL.createObjectURL=value=>{blob=value;return 'blob:local';};URL.revokeObjectURL=value=>{revoked=value;};global.setTimeout=(fn,delay)=>{cleanup=fn;assert.equal(delay,1000);};
  r.downloadReport(r.createReport(17,fixture(),time));assert.equal(blob.type,'application/json;charset=utf-8');assert.ok(clicked&&removed);assert.equal(revoked,undefined);cleanup();assert.equal(revoked,'blob:local');
 }finally{global.document=originals.document;URL.createObjectURL=originals.create;URL.revokeObjectURL=originals.revoke;global.setTimeout=originals.timer;}
});
