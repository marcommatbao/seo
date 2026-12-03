/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node test harness. */
const {test}=require('node:test');const assert=require('node:assert/strict');const path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;if(!root)throw Error('Compile scoped helpers first');
const c=require(path.join(root,'components/backlink-catalog/evidence-contracts.js'));
const a=require(path.join(root,'components/backlink-catalog/evidence-api.js'));
const w=require(path.join(root,'components/backlink-catalog/evidence-wording.js')).evidenceWording;
const envelope={source_url:'https://unit.invalid/source?secret=x',final_url:'https://unit.invalid/final',target_url:'https://unit.invalid/target',captured_at:null,method:'unknown',http_status:null,content_type:null,...Object.fromEntries(c.FLAGS.map(k=>[k,null]))};
const request={envelope,html:'<script>alert(1)</script>'};
const fixture=()=>({...envelope,source_url:'https://unit.invalid/source',state:'unverifiable',reason:'http_unavailable',content_sha256:null,matches:[],matches_truncated:false,verification_scope:'supplied_html_unverified_origin',parser_policy:'offline-static-exact/v1',source:'caller_supplied_html',match_policy:'exact_http_resource_fragment_ignored_no_www_alias',freshness:'unknown',live_verified:false,index_status:'unknown',claimed_link_policy:null,limitations:['caller_capture_assertions_not_authenticated','static_tokenizer_no_rendering']});
async function transport(fn){const original=global.fetch;try{await fn();}finally{global.fetch=original;}}
test('all unknown flags and capture time remain explicit null; strict keys and bounds',()=>{
 assert.deepEqual(c.parseRequest(request),request);for(const k of c.FLAGS)assert.equal(request.envelope[k],null);
 for(const invalid of [{...request,extra:true},{...request,envelope:{...envelope,http_status:'200'}},{...request,envelope:{...envelope,captured_at:'2026-01-01'}},{...request,envelope:{...envelope,content_type:'x'.repeat(257)}}])assert.throws(()=>c.parseRequest(invalid));
 for(const k of Object.keys(envelope)){const e={...envelope};delete e[k];assert.throws(()=>c.parseRequest({...request,envelope:e}));}
});
test('UTF-8 file byte and Unicode character limits, fatal decoding and JSON body cap',()=>{
 assert.equal(a.decodeHTML(new TextEncoder().encode('Tiếng Việt 😀')),'Tiếng Việt 😀');
 assert.throws(()=>a.decodeHTML(new Uint8Array([255])));assert.throws(()=>a.decodeHTML(new Uint8Array(1000001)));assert.throws(()=>a.decodeHTML(new TextEncoder().encode('a'.repeat(512001))));
 assert.throws(()=>c.parseRequest({...request,html:'😀'.repeat(250001)}));assert.throws(()=>c.parseRequest({...request,html:'\u0001'.repeat(400000)}));
 assert.equal(c.parseRequest({...request,html:'a'.repeat(512000)}).html.length,512000);
});
test('lexical URLs reject credentials controls malformed escapes; queries used only for exact identity and sanitized display',()=>{
 for(const url of ['https://user:secret@unit.invalid','javascript:alert(1)','https://unit.invalid/%0a','https://unit.invalid/%','https://unit.invalid:/','https://unit.invalid/\\x',' https://unit.invalid'])assert.equal(c.lexicalUrl(url),false,url);
 assert.equal(c.displayUrl(envelope.source_url),'https://unit.invalid/source');assert.equal(c.lexicalUrl('https://unit.invalid/?A=1'),true);
});
test('strict response rejects forged verification, enums, missing fields, limits and inconsistent negatives',()=>{
 assert.equal(c.parseEvidence(fixture()).captured_at,null);
 for(const patch of [{live_verified:true},{index_status:'indexed'},{freshness:'fresh'},{verification_scope:'live'},{parser_policy:'x'},{state:'lost'},{captured_at:'today'},{captured_at:'2026-02-30T12:00:00Z'},{source_url:'https://unit.invalid/?secret=x'},{content_sha256:'x'},{matches_truncated:true},{state:'absent_in_complete_static_document'},{limitations:[]},{reason:'private diagnostic'}])assert.throws(()=>c.parseEvidence({...fixture(),...patch}));
 const f=fixture();delete f.challenge;assert.throws(()=>c.parseEvidence(f));
});
test('malicious anchor strings stay strings, rel tokens and flags cannot contradict',()=>{
 const match={ordinal:1,href:'https://unit.invalid/target',text:'<img src=x onerror=alert(1)>',empty_anchor:false,rel:['nofollow','ugc'],nofollow:true,sponsored:false,ugc:true,follow_interpretation:'nofollow_token_present'};
 const f={...fixture(),state:'present_in_supplied_document',reason:null,http_status:200,content_type:'text/html',content_sha256:'a'.repeat(64),matches:[match]};assert.equal(c.parseEvidence(f).matches[0].text,match.text);
 for(const patch of [{nofollow:false},{text:'x'.repeat(257)},{rel:['NOFOLLOW']},{ordinal:2001},{href:'javascript:alert(1)'},{empty_anchor:true}])assert.throws(()=>c.parseEvidence({...f,matches:[{...match,...patch}]}));
});
test('authenticated same-origin POST exact body headers signal and no persistence calls',()=>transport(async()=>{
 const calls=[];global.fetch=async(url,init)=>{calls.push({url,init});return new Response(JSON.stringify(fixture()));};const controller=new AbortController();await a.analyzeHTML(7,request,controller.signal);
 assert.equal(calls.length,1);const {url,init}=calls[0];assert.equal(url,'/api/v1/backlink-catalog/7/evidence/analyze');assert.equal(init.method,'POST');assert.equal(init.credentials,'include');assert.equal(init.cache,'no-store');assert.equal(init.signal,controller.signal);assert.equal(init.headers['Content-Type'],'application/json');assert.deepEqual(JSON.parse(init.body),request);
}));
test('controlled status messages never reflect backend HTML or network details; malformed replies rejected',()=>transport(async()=>{
 for(const status of [400,401,403,404,413,422,502]){global.fetch=async()=>new Response(JSON.stringify({detail:'<script>secret</script>'}),{status});await assert.rejects(a.analyzeHTML(7,request,new AbortController().signal),e=>a.evidenceErrorMessage(e)===w.statuses[status]&&!e.message.includes('secret'));}
 for(const value of [{...fixture(),live_verified:true}, {}, null]){global.fetch=async()=>new Response(JSON.stringify(value));await assert.rejects(a.analyzeHTML(7,request,new AbortController().signal),e=>a.evidenceErrorMessage(e)===w.malformed);}
 global.fetch=async()=>{throw Error('secret');};await assert.rejects(a.analyzeHTML(7,request,new AbortController().signal),e=>a.evidenceErrorMessage(e)===w.network);
}));
test('aborted boundaries reject delayed old-workspace result and send nothing after disposal',()=>transport(async()=>{
 const boundary=new a.EvidenceBoundary();let release,calls=0;global.fetch=()=>{calls++;return new Promise(resolve=>{release=resolve;});};const pending=a.analyzeHTML(7,request,boundary.signal);boundary.dispose();release(new Response(JSON.stringify(fixture())));await assert.rejects(pending,e=>e.kind==='boundary');assert.equal(boundary.accepts(),false);
 await assert.rejects(a.analyzeHTML(8,request,boundary.signal),e=>e.kind==='boundary');assert.equal(calls,1);
}));
test('panel renders escaped text only and holds explicit consent/lock/cancel boundaries',()=>{
 const fs=require('node:fs');const source=fs.readFileSync(path.join(__dirname,'../src/components/backlink-catalog/EvidencePanel.tsx'),'utf8');
 for(const forbidden of ['dangerouslySetInnerHTML','<iframe','href=','localStorage','sessionStorage','clipboard'])assert.equal(source.includes(forbidden),false,forbidden);
 for(const required of ['lock.current','boundary.accepts()','invalidate()','file.size > 1000000','!consent','reader.current?.abort()'])assert.ok(source.includes(required),required);
});
