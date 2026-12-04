// Offline synthetic fixtures. Run with node --test tests/workspace-publishing.test.cjs.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const ts = require('typescript');
const fs = require('node:fs');
const Module = require('node:module');
const path = require('node:path');
// Compile actual helpers in memory, with their real apiFetch dependency.
function load(file) {
 const filename = path.resolve(file);
 const mod = new Module(filename, module);
 mod.filename = filename;
 mod.require = name => name === './apiFetch' ? load('src/lib/apiFetch.ts') : require(name);
 mod._compile(ts.transpileModule(fs.readFileSync(filename,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText,filename);
 return mod.exports;
}
const c = load('src/lib/workspacePublishing.ts');
const ws = {id:23,name:'TEST ONLY',site_url:'https://example.test/Case/?lang=vi',is_active:false,publishing_enabled:false};
const activation = {workspace:ws,kind:'activation',enabled:true};
const publication = {workspace:{...ws,is_active:true},kind:'publication',enabled:true};
test('exact minimal activation and permission contracts',()=>{
 assert.deepEqual(c.actionRequest('admin',activation,ws.site_url,''),{url:'/api/v1/workspaces/23',method:'PATCH',body:{is_active:true}});
 assert.deepEqual(c.actionRequest('superadmin',publication,ws.site_url,'ALLOW PUBLISH'),{url:'/api/v1/workspaces/23/publishing-permission',method:'POST',body:{enabled:true,expected_enabled:false,confirmed_site_url:ws.site_url,confirmation:'ALLOW PUBLISH'}});
 const hold={...publication,workspace:{...publication.workspace,publishing_enabled:true},enabled:false};
 assert.equal(c.confirmationPhrase(hold),'HOLD PUBLISH');
 assert.equal(c.actionRequest('admin',hold,ws.site_url,'HOLD PUBLISH').body.enabled,false);
 assert.deepEqual(c.actionRequest('admin',{...activation,workspace:{...ws,is_active:true},enabled:false},ws.site_url,'').body,{is_active:false});
});
test('roles, known field, active state and stale current state fail closed',()=>{
 for(const role of [undefined,'user','editor','viewer'])assert.equal(c.canChangeWorkspace(role,activation),false);
 for(const value of [undefined,null,'false',0]) {
  const unknown={...ws,publishing_enabled:value};
  assert.equal(c.supportsPublicationGuard(unknown),false);
  assert.equal(c.publicationLabel(unknown),c.publishingText.unknown);
  assert.equal(c.canChangeWorkspace('admin',{...activation,workspace:unknown}),false);
 }
 assert.equal(c.publicationLabel(ws),'Xuất bản đang khóa');
 assert.equal(c.canChangeWorkspace('admin',{...publication,workspace:ws}),false);
 assert.equal(c.canChangeWorkspace('admin',{...activation,enabled:false}),false);
 assert.equal(c.canChangeWorkspace('admin',{...publication,enabled:false}),false);
 for(const site of ['https://example.test/', ws.site_url+'/',ws.site_url.toLowerCase()])assert.throws(()=>c.actionRequest('admin',publication,site,'ALLOW PUBLISH'));
 for(const phrase of ['allow publish','ALLOW PUBLISH ','HOLD PUBLISH',''])assert.throws(()=>c.actionRequest('admin',publication,ws.site_url,phrase));
});
test('response ID/URL mismatch, missing field and activation not locked rejected',()=>{
 for(const delta of [{id:24},{site_url:'https://other.test'},{publishing_enabled:undefined},{is_active:1}])assert.throws(()=>c.parseWorkspace({...ws,...delta},ws));
 assert.equal(c.matchesAction({...ws,is_active:true,publishing_enabled:true},activation),false);
 assert.equal(c.matchesAction({...ws,is_active:true},activation),true);
});
test('one mutation followed by exact no-cache GET then refresh; auth patched fetch preserved',async()=>{
 const original=global.fetch; const events=[];
 try {
  global.fetch=async(url,init)=>{
   events.push(init.method || 'GET');assert.equal(url,'/api/v1/workspaces/23');
   if(init.method)assert.deepEqual(JSON.parse(init.body),{is_active:true});
   else assert.equal(init.cache,'no-store');
   return new Response(JSON.stringify({...ws,is_active:true}));
  };
  const observed=await c.performWorkspaceAction('admin',activation,ws.site_url,'',new AbortController().signal,async()=>events.push('store + page refresh'));
  assert.equal(observed.is_active,true);assert.deepEqual(events,['PATCH','GET','store + page refresh']);
 } finally {global.fetch=original;}
});
test('indeterminate mutation never retries, refreshes or automatically reads; manual GET only observes',async()=>{
 const original=global.fetch;
 try {
  for(const response of ['network','403','bad-id','bad-readback']){
   const calls=[];let refreshed=false;
   global.fetch=async(url,init)=>{
    calls.push(init.method || 'GET');
    if(response==='network')throw Error('offline');
    if(response==='403')return new Response('{}',{status:403});
    const row={...ws,is_active:true};
    if(response==='bad-id')row.id=24;
    if(response==='bad-readback' && !init.method)row.publishing_enabled=true;
    return new Response(JSON.stringify(row));
   };
   await assert.rejects(c.performWorkspaceAction('admin',activation,ws.site_url,'',new AbortController().signal,async()=>{refreshed=true;}));
   assert.equal(calls.filter(v=>v==='PATCH').length,1);assert.equal(refreshed,false);
   assert.deepEqual(calls,response==='bad-readback'?['PATCH','GET']:['PATCH']);
  }
  global.fetch=async(_url,init)=>{assert.equal(init.method,undefined);return new Response(JSON.stringify({...ws,is_active:false,publishing_enabled:true}));};
  const observed=await c.readWorkspace(activation,new AbortController().signal);
  assert.equal(observed.is_active,false); // Observed state is allowed to differ from attempted action.
 } finally {global.fetch=original;}
});
test('cancellation prevents refresh after GET',async()=>{
 const original=global.fetch;const controller=new AbortController();let refreshed=false;
 try {
  global.fetch=async(_url,init)=>{if(!init.method)controller.abort();return new Response(JSON.stringify({...ws,is_active:true}));};
  await assert.rejects(c.performWorkspaceAction('admin',activation,ws.site_url,'',controller.signal,async()=>{refreshed=true;}));
  assert.equal(refreshed,false);
 } finally {global.fetch=original;}
});
test('page wiring: remount clears private state, lock protects submits, global selector loaded only after readback',()=>{
 const source=fs.readFileSync('src/app/workspaces/page.tsx','utf8');
 assert.match(source, /WorkspaceManagement key=\{`\$\{user\?\.id/);
 assert.match(source,/actionController.current\?\.abort\(\)/);
 assert.match(source,/if \(!action \|\| !canSubmitAction\(actionPhase, actionBusy.current, reconcile\)\) return/);
 assert.match(source,/setActionPhase\("unknown"\)/);
 assert.match(source,/await useWorkspaceStore.getState\(\).loadWorkspaces\(\);\s*await fetchDashboard\(\)/);
 assert.ok(!source.includes('localStorage'));assert.ok(!source.includes('sessionStorage'));
 const tree=ts.createSourceFile('page.tsx',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
 function visit(n){
  if(ts.isVariableDeclaration(n) && ['[form, setForm]','openEdit','handleSave','resetForm'].includes(n.name.getText(tree))){
   assert.doesNotMatch(n.initializer.getText(tree),/is_active|publishing_enabled|publishing-permission/);
  }
  ts.forEachChild(n,visit);
 }
 visit(tree);
});

test('pending/unknown mutations stay locked; only manual GET can reconcile unknown',()=>{
 for(const phase of ['pending','unknown','observed'])assert.equal(c.canSubmitAction(phase,false,false),false);
 assert.equal(c.canSubmitAction('ready',false,false),true);
 assert.equal(c.canSubmitAction('ready',true,false),false);
 assert.equal(c.canSubmitAction('unknown',false,true),true);
 assert.equal(c.canSubmitAction('unknown',true,true),false);
 for(const phase of ['ready','pending','observed'])assert.equal(c.canSubmitAction(phase,false,true),false);
});
