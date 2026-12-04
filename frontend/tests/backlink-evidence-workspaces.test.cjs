/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node test harness. */
const {test}=require('node:test');const assert=require('node:assert/strict');const path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;
const h=require(path.join(root,'components/backlink-catalog/evidence-workspaces.js'));
const {Generation}=require(path.join(root,'components/backlink-catalog/state.js'));
const fixture={workspaces:[{id:17,name:'Imported',site_url:'https://unit.invalid',is_active:false},{id:22,name:'Active',site_url:'https://active.invalid',is_active:true}]};
async function transport(fn){const old=global.fetch;try{await fn();}finally{global.fetch=old;}}
test('reader roles cannot list inactive sites, admins use exact scoped authenticated transport',()=>transport(async()=>{
 let calls=0;const controller=new AbortController();global.fetch=async(url,init)=>{calls++;assert.equal(url,'/api/v1/workspaces/?include_inactive=true');assert.equal(init.credentials,'include');assert.equal(init.cache,'no-store');assert.equal(init.signal,controller.signal);return new Response(JSON.stringify(fixture));};
 for(const role of ['viewer','editor','','owner'])await assert.rejects(h.loadEvidenceWorkspaces(role,controller.signal),e=>e.status===403);
 assert.equal(calls,0);
 for(const role of ['admin','superadmin'])assert.deepEqual(await h.loadEvidenceWorkspaces(role,controller.signal),fixture.workspaces);
 assert.equal(calls,2);
}));
test('strict server rows require real unique positive IDs and explicit boolean status',()=>{
 assert.deepEqual(h.parseEvidenceWorkspaces({workspaces:[]}),[]);
 for(const data of [null,{},[],{workspaces:[{}]}, {workspaces:[fixture.workspaces[0],fixture.workspaces[0]]}])assert.throws(()=>h.parseEvidenceWorkspaces(data));
 for(const patch of [{id:0},{id:'17'},{id:1.5},{is_active:undefined},{is_active:null},{is_active:'false'},{name:5},{site_url:null}])assert.throws(()=>h.parseEvidenceWorkspaces({workspaces:[{...fixture.workspaces[0],...patch}]}));
});
test('selection maps exact actual server IDs, no fallback or ambiguous automatic selection',()=>{
 const rows=h.parseEvidenceWorkspaces(fixture);
 assert.equal(h.selectedEvidenceWorkspace(rows,'17').is_active,false);
 for(const value of ['','1','017','22x','99'])assert.equal(h.selectedEvidenceWorkspace(rows,value),undefined);
});
test('late and already aborted list completions cannot become current, generation rejects old responses',()=>transport(async()=>{
 let release,calls=0;global.fetch=()=>{calls++;return new Promise(resolve=>{release=resolve;});};
 const controller=new AbortController();const pending=h.loadEvidenceWorkspaces('admin',controller.signal);controller.abort();release(new Response(JSON.stringify(fixture)));await assert.rejects(pending,e=>e.kind==='boundary');
 await assert.rejects(h.loadEvidenceWorkspaces('admin',controller.signal));assert.equal(calls,1);
 const generation=new Generation();const old=generation.next();const {EvidenceBoundary}=require(path.join(root,'components/backlink-catalog/evidence-api.js'));const boundary=new EvidenceBoundary(()=>generation.is(old));assert.equal(boundary.accepts(),true);const current=generation.next();assert.equal(boundary.signal.aborted,false);assert.equal(boundary.accepts(),false);assert.equal(generation.is(old),false);assert.equal(generation.is(current),true);
}));
test('list failures are distinct from empty and expose controlled errors',()=>transport(async()=>{
 for(const status of [401,403,500]){global.fetch=async()=>new Response('private detail',{status});await assert.rejects(h.loadEvidenceWorkspaces('admin',new AbortController().signal),e=>e.status===status&&!e.message.includes('private'));}
 global.fetch=async()=>new Response('{}');await assert.rejects(h.loadEvidenceWorkspaces('admin',new AbortController().signal),e=>e.kind==='malformed');
}));
test('component wiring isolates evidence identity from catalog and shared workspace store',()=>{
 const fs=require('node:fs');const read=name=>fs.readFileSync(path.join(__dirname,'../src/components/backlink-catalog',name),'utf8');
 const panel=read('EvidenceWorkspacePanel.tsx'),catalog=read('CatalogTab.tsx');
 assert.ok(panel.includes('key={`${selected.id}:${userId}:${role}`}'));assert.ok(catalog.includes('key={`${user.id}:${user.role}`}'));
 assert.ok(panel.includes('guard.is(version) && !controller.signal.aborted'));assert.ok(panel.includes('controller.abort()'));
 assert.equal(panel.includes('useWorkspaceStore'),false);assert.equal(catalog.includes('<EvidencePanel'),false);
 assert.equal((panel.match(/<EvidencePanel /g)||[]).length,1);
});
