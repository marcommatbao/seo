const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const code = ts.transpileModule(fs.readFileSync('src/lib/workspaceInspection.ts','utf8'), {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
const api = {exports:{}};
new Function('module','exports','process',code)(api,api.exports,{env:{}});
const {listInactive,readInspection,parseInspection,inspectionCopy:copy} = api.exports;
const snapshot = id => ({workspace:{id,name:'Site',site_url:'javascript:unsafe',is_active:false},operational_state:'inactive',mode:'read_only',gsc_availability:'unknown',ga4_availability:'unknown',disabled_capabilities:['activate','scan','publish','edit']});
test('real helper transport lists inactive only; explicit selection, signal and GET', async () => {
 const calls=[]; const original=global.fetch;
 const controller=new AbortController();
 global.fetch=async (url,init)=>{calls.push({url,init}); return {ok:true,json:async()=>url.includes('include_inactive')?{workspaces:[{id:1,name:'Active',site_url:'https://a.test',is_active:true},snapshot(2).workspace]}:snapshot(2)};};
 try {
  assert.deepEqual((await listInactive(controller.signal)).map(w=>w.id),[2]);
  assert.equal(calls.length,1); // listing must not auto-inspect first site
  assert.equal((await readInspection(2,controller.signal)).workspace.id,2);
  assert.equal(calls[0].url,'/api/v1/workspaces/?include_inactive=true');
  assert.equal(calls[1].url,'/api/v1/workspace-inspection/2');
  for(const {init} of calls){assert.equal(init.method,'GET');assert.equal(init.signal,controller.signal);assert.equal(init.cache,'no-store');}
  controller.abort();assert.equal(calls[1].init.signal.aborted,true);
 } finally { global.fetch=original; }
});
test('runtime contract rejects mismatched/stale identity, fabricated metrics and malformed data',()=>{
 assert.throws(()=>parseInspection(snapshot(2),1));
 for(const change of [{mode:'write'},{gsc_availability:0},{ga4_availability:'available'},{disabled_capabilities:[]},{operational_state:'active'},{workspace:{id:2,name:'bad'}}]) assert.throws(()=>parseInspection({...snapshot(2),...change},2));
});
test('fixed errors never display raw server error', async()=>{
 const original=global.fetch;
 try { for(const status of [401,403,404,502]) {
  global.fetch=async()=>({ok:false,status,json:async()=>({detail:'SECRET'})});
  await assert.rejects(readInspection(2,new AbortController().signal),{message:copy.errors[status]});
 }} finally {global.fetch=original;}
});
test('abort propagates and does not convert into a successful result',async()=>{
 const original=global.fetch, controller=new AbortController();
 global.fetch=async(_url,{signal})=>new Promise((_resolve,reject)=>signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))));
 try {const pending=readInspection(2,controller.signal);controller.abort();await assert.rejects(pending,{name:'AbortError'});}finally{global.fetch=original;}
});
test('panel scoped lifecycle and dashboard hook isolation',()=>{
 const panel=fs.readFileSync('src/components/dashboard/InactiveWorkspaceInspection.tsx','utf8');
 const page=fs.readFileSync('src/app/dashboard/page.tsx','utf8');
 assert.match(panel,/key=\{`\$\{user.id\}:\$\{user.role\}`\}/);
 assert.match(panel,/return \(\) => controller.abort\(\)/);
 assert.match(panel,/result\?\.id === selected/);
 assert.ok(!panel.includes('href='));assert.ok(!panel.includes('useWorkspaceStore'));
 const parent=page.slice(page.indexOf('function DashboardInner'),page.indexOf('function ActiveDashboard'));
 assert.ok(!parent.includes('useOverview()'));
 assert.match(parent,/availableWorkspaces.some/);
});
