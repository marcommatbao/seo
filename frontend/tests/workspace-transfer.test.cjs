// Synthetic offline data only. Compile lib/workspaceTransfer.ts first.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const c = require(path.join(process.env.WORKSPACE_TRANSFER_TEST_BUILD, 'workspaceTransfer.js'));
const file = () => ({format:'genseo-workspace-metadata',version:1,source_label:'TEST ONLY',exported_at:'2026-11-30T00:00:00Z',workspaces:[{name:'<script>TEST ONLY</script>',site_url:'https://example.test/Case/?lang=vi'}]});
const preview = () => ({preview_token:'TEST ONLY',expires_at:1800000000,hash:'a'.repeat(64),workspaces:file().workspaces});
test('file parser preserves inert user text and semantic path/query',()=>{
 assert.equal(c.parseTransfer(JSON.stringify(file())).workspaces[0].name,'<script>TEST ONLY</script>');
 assert.equal(c.parseTransfer(JSON.stringify(file())).workspaces[0].site_url,'https://example.test/Case/?lang=vi');
});
for (const key of ['wp_app_password','cms_username','cms_password','revenue_config','account_id','id','google_connection_id','is_active','geo_scan_enabled','schedule','auto_publish','published_count','nextjs_api_key']) {
 test(`reject forbidden field ${key}`,()=>{const f=file();f.workspaces[0][key]='TEST ONLY SECRET';assert.throws(()=>c.parseTransfer(JSON.stringify(f)));});
}
for (const url of ['https://u:p@example.test','https://example.test/?token=x','javascript:alert(1)','https://example.test/#token','https://example.test/?page=bad%26token']) {
 test(`reject unsafe URL ${url}`,()=>{const f=file();f.workspaces[0].site_url=url;assert.throws(()=>c.parseTransfer(JSON.stringify(f)));});
}
test('strict shape, version, count, integer and byte limits',()=>{
 const bad=[{...file(),version:2},{...file(),extra:true},{...file(),workspaces:[]},{...file(),workspaces:Array(26).fill(file().workspaces[0])},{...file(),source_label:''}];
 for(const v of bad) assert.throws(()=>c.parseTransfer(JSON.stringify(v)));
 for(const row of [{monthly_target:true},{monthly_target:10001},{timezone:'INVALID/ZONE'},{ga4_property_id:'SECRET'},{brand_colors:'SECRET'},{wp_api_url:'https://example.test/?lang=vi'}]) {
  const f=file();Object.assign(f.workspaces[0],row);assert.throws(()=>c.parseTransfer(JSON.stringify(f)));
 }
 assert.throws(()=>c.parseTransfer(' '.repeat(c.MAX_TRANSFER_BYTES+1)));
});
test('response parser validates preview and readback',()=>{
 assert.equal(c.parsePreview(preview()).workspaces.length,1);
 assert.throws(()=>c.parsePreview({...preview(),hash:'bad'}));
 assert.throws(()=>c.parsePreview({...preview(),extra:true}));
 assert.throws(()=>c.parsePreview({...preview(),workspaces:[{...file().workspaces[0],schedule:true}]}));
 const result={created:[{id:1,name:'TEST ONLY',site_url:'https://example.test/',is_active:false}]};
 assert.equal(c.parseResult(result).created[0].is_active,false);
 assert.throws(()=>c.parseResult({created:[{...result.created[0],is_active:true}]}));
 assert.throws(()=>c.parseResult({created:[{...result.created[0],id:'1'}]}));
});
test('transport uses real API path, exact body, account query and AbortSignal',async()=>{
 const original=global.fetch;const controller=new AbortController();
 try {
  global.fetch=async(url,options)=>{
   assert.equal(url,'/api/v1/workspace-transfer/apply?account_id=2');
   assert.equal(options.signal,controller.signal);assert.equal(options.method,'POST');
   assert.deepEqual(JSON.parse(options.body),{preview_token:'TEST ONLY'});
   assert.equal(options.headers['Content-Type'],'application/json');
   return new Response(JSON.stringify({created:[]}));
  };
  assert.deepEqual(await c.transferRequest('apply',{preview_token:'TEST ONLY'},'2',controller.signal),{created:[]});
 } finally {global.fetch=original;}
});
test('transport errors never display reflected server payload',async()=>{
 const original=global.fetch;
 try {global.fetch=async()=>new Response('TEST ONLY SECRET',{status:403});await assert.rejects(c.transferRequest('preview',{},'',new AbortController().signal),{message:c.transferText.error});}
 finally {global.fetch=original;}
});
test('transport forwards cancellation',async()=>{
 const original=global.fetch;
 try {global.fetch=async(_url,options)=>{assert.equal(options.signal.aborted,true);throw new DOMException('Aborted','AbortError');};const controller=new AbortController();controller.abort();await assert.rejects(c.transferRequest('export',{},'',controller.signal),{name:'AbortError'});}
 finally {global.fetch=original;}
});
test('unknown mutation locks until GET readback and manual resolution',()=>{
 let s=c.mutationTransition('ready','apply'); s=c.mutationTransition(s,'error');
 assert.equal(s,'unknown');for(const e of ['apply','resolve','confirmed'])assert.throws(()=>c.mutationTransition(s,e));
 s=c.mutationTransition(s,'read');assert.equal(s,'review');assert.throws(()=>c.mutationTransition(s,'apply'));
 assert.equal(c.mutationTransition(s,'resolve'),'ready');assert.equal(c.mutationTransition('applying','confirmed'),'confirmed');
});
test('readback validates account, ID, metadata, inactivity and duplicates',()=>{
 const row=file().workspaces[0];const result={created:[{id:9,name:row.name,site_url:row.site_url,is_active:false}]};
 const read={account_id:2,workspaces:[{id:9,is_active:false,metadata:row}]};
 assert.deepEqual(c.reconcileReadback(c.parseReadback(read,'2'),[row],result),[9]);assert.deepEqual(c.reconcileReadback(read,[row]),[9]);
 assert.throws(()=>c.parseReadback(read,'3'));
 for(const delta of [{id:8},{is_active:true},{metadata:{...row,monthly_target:2}}])assert.throws(()=>c.reconcileReadback({...read,workspaces:[{...read.workspaces[0],...delta}]},[row],result));
 assert.throws(()=>c.reconcileReadback({...read,workspaces:[]},[row],result));
 assert.throws(()=>c.parseReadback({...read,workspaces:[...read.workspaces,...read.workspaces]},'2'));
});
test('readback GET scopes account, disables cache and hides errors',async()=>{
 const original=global.fetch;try{
 global.fetch=async(url,opts)=>{assert.equal(url,'/api/v1/workspace-transfer/workspaces?account_id=2');assert.equal(opts.cache,'no-store');return Response.json({account_id:2,workspaces:[]});};
 assert.equal((await c.readTransferWorkspaces('2',new AbortController().signal)).account_id,2);
 global.fetch=async()=>new Response('SECRET',{status:403});await assert.rejects(c.readTransferWorkspaces('2',new AbortController().signal),{message:c.transferText.error});
 }finally{global.fetch=original;}
});
test('local source projects allowlist and ignores secret fields, flags, counters, IDs and malicious props',()=>{
 const raw={...file().workspaces[0],id:22,password_set:true,ga4_credentials_json:'SECRET',published_count:123,geo_scan_enabled:true,constructor:{prototype:{polluted:true}},unknown:'</script><script>globalThis.executed=true</script>'};
 assert.deepEqual(c.projectSource(JSON.stringify({workspaces:[raw],unknown:'SECRET'})),file().workspaces);
 assert.equal(globalThis.executed,undefined);assert.equal({}.polluted,undefined);
 assert.throws(()=>c.projectSource(JSON.stringify({items:[raw]})));
});
test('source preflight bounds bytes depth and duplicate escaped keys',()=>{
 for(const text of [' '.repeat(1048577),'['.repeat(9)+']'.repeat(9),'{"workspaces":[],"workspaces":[]}','{"workspaces":[],"work\\u0073paces":[]}','{"workspaces":[{"name":"x","name":"y"}]}'])assert.throws(()=>c.projectSource(text));
 assert.throws(()=>c.projectSource(JSON.stringify({workspaces:Array(1001).fill(file().workspaces[0])})));
});
test('downloadable exporter executes shared validator/projection with inert input',()=>{
 const fs=require('node:fs'),vm=require('node:vm');
 const html=fs.readFileSync(path.join(__dirname,'../../docs/workspace-transfer-source/exporter.html'),'utf8');
 const script=html.split('<script>')[1].split('</script>')[0].split('let rows=[];')[0];
 const ctx={TextEncoder,URL,Intl};vm.createContext(ctx);vm.runInContext(script+';globalThis.project=exports.projectSource;globalThis.validate=exports.parseTransfer;',ctx);
 assert.equal(JSON.stringify(ctx.project(JSON.stringify({workspaces:[{...file().workspaces[0],secret:'IGNORED'}]}))),JSON.stringify(file().workspaces));
 assert.throws(()=>ctx.project('{"workspaces":[],"workspaces":[]}'));ctx.validate(JSON.stringify(file()));
 assert.ok(!/\b(fetch|localStorage|sessionStorage|innerHTML)\b/.test(script));
});
