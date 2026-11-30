/* eslint-disable @typescript-eslint/no-require-imports -- Node CommonJS harness matches existing offline catalog tests. */
// Offline fixtures only, never runtime inventory.
const {test}=require('node:test'); const assert=require('node:assert/strict'); const path=require('node:path');
const root=process.env.BACKLINK_TEST_BUILD;if(!root)throw Error('Compile scoped modules first');
const c=require(path.join(root,'components/backlink-catalog/brand-contracts.js'));
const s=require(path.join(root,'components/backlink-catalog/brand-state.js'));
const {createBrandApi,BrandError}=require(path.join(root,'components/backlink-catalog/brand-api.js'));
const profile={schema_version:'backlink-brand-profile/v1',brand_name:null,site_url:null,short_description:null,long_description:null,language:null,industry:null,regions:null,public_nap:null,reviewed_claim_text:null};
const view={workspace_id:7,version:1,actor_id:2,created_at:0,profile};
const reply=(data,status=200)=>new Response(JSON.stringify(data),{status});
async function transport(fn){const original=global.fetch;try{await fn();}finally{global.fetch=original;}}
test('strict profile: all keys, null vs explicit empty regions, no unknown/coerced fields',()=>{
 assert.deepEqual(c.parseBrandProfile(profile),profile);assert.deepEqual(c.parseBrandProfile({...profile,regions:[]}).regions,[]);
 for(const invalid of [{...profile,extra:1},{...profile,brand_name:0},{...profile,brand_name:''},{...profile,brand_name:'x\ny'},{...profile,reviewed_claim_text:'<b>x</b>'},{...profile,regions:Array(21).fill('x')},{...profile,language:'vi_VN'}])assert.throws(()=>c.parseBrandProfile(invalid));
 const missing={...profile};delete missing.industry;assert.throws(()=>c.parseBrandProfile(missing));
});
test('text bounds use Unicode codepoints; NAP and URL constraints match brand contract',()=>{
 assert.equal(c.parseBrandProfile({...profile,brand_name:'😀'.repeat(255)}).brand_name.length,510);
 assert.throws(()=>c.parseBrandProfile({...profile,long_description:'a'.repeat(8001)}));
 const nap={business_name:null,street_address:null,locality:null,region:null,postal_code:null,country_code:'VN',phone:'+84 (123)-456'};
 assert.deepEqual(c.parseBrandProfile({...profile,public_nap:nap}).public_nap,nap);
 for(const invalid of [{...nap,country_code:'vn'},{...nap,phone:'abc'},{...nap,postal_code:'a'.repeat(33)}])assert.throws(()=>c.parseBrandProfile({...profile,public_nap:invalid}));
 for(const site_url of ['https://unit.invalid/x?A=1#','http://unit.invalid:80/x'])assert.equal(c.parseBrandProfile({...profile,site_url}).site_url,site_url);
 for(const site_url of ['javascript:alert(1)','https://127.0.0.1','https://unit.local','https://user@unit.invalid','https://unit.invalid:4433','https://unit.invalid/%0a','https://unit.invalid/%','https://unit.invalid:','https://unit.invalid/%3c'])assert.throws(()=>c.parseBrandProfile({...profile,site_url}));
});
test('bounded versions and strict view/write envelopes',()=>{
 for(const expected_version of [null,'0',-1,2147483647])assert.throws(()=>c.parseBrandWrite({expected_version,profile}));
 for(const invalid of [{...view,version:0},{...view,version:'1'},{...view,actor_id:null},{...view,created_at:-1},{...view,extra:true}])assert.throws(()=>c.parseBrandView(invalid));
});
test('real role strings and explicit loaded missing are required for create',()=>{
 assert.equal(s.brandPermissions('editor').write,false);assert.equal(s.brandPermissions('admin').write,true);assert.equal(s.brandPermissions('owner').read,false);
 for(const kind of ['unloaded','loading','error','forbidden'])assert.throws(()=>s.brandWriteIntent({kind},profile,'admin'));
 assert.equal(s.brandWriteIntent({kind:'loaded',current:null},profile,'admin').expected_version,0);
 assert.equal(s.brandWriteIntent({kind:'loaded',current:view},profile,'superadmin').expected_version,1);
 assert.throws(()=>s.brandWriteIntent({kind:'loaded',current:null},profile,'viewer'));
});
test('current 404 is missing, version 404 and transport outages are distinct',()=>transport(async()=>{
 global.fetch=async()=>reply({detail:'secret'},404);const api=createBrandApi(7,new AbortController().signal);
 assert.equal(await api.current(),null);await assert.rejects(api.version(1),e=>e.status===404&&!e.message.includes('secret'));
 global.fetch=async()=>{throw Error('secret');};await assert.rejects(api.current(),e=>e.kind==='unknown'&&!e.message.includes('secret'));
}));
test('exact PUT, retained/current readback and authenticated same-origin options',()=>transport(async()=>{
 const calls=[];global.fetch=async(url,init)=>{calls.push({url,init});return reply(view);};const controller=new AbortController();
 assert.deepEqual(await createBrandApi(7,controller.signal).write({expected_version:0,profile}),view);
 assert.deepEqual(calls.map(x=>[x.url,x.init.method]),[['/api/v1/backlink-catalog/7/brand-profile','PUT'],['/api/v1/backlink-catalog/7/brand-profile/versions/1','GET'],['/api/v1/backlink-catalog/7/brand-profile','GET']]);
 assert.deepEqual(JSON.parse(calls[0].init.body),{expected_version:0,profile});
 calls.forEach(({init})=>{assert.equal(init.credentials,'include');assert.equal(init.cache,'no-store');assert.equal(init.signal,controller.signal);});
}));
test('reject untrusted tenant/version/malformed responses; no raw error details',()=>transport(async()=>{
 const api=createBrandApi(7,new AbortController().signal);
 for(const data of [{...view,workspace_id:8},{...view,version:'1'}]){global.fetch=async()=>reply(data);await assert.rejects(api.current(),BrandError);}
 global.fetch=async()=>reply(view);await assert.rejects(api.version(2),BrandError);
 global.fetch=async()=>reply({detail:'sensitive exception'},409);await assert.rejects(api.write({expected_version:0,profile}),e=>e.status===409&&!e.message.includes('sensitive'));
}));
test('no automatic retry after ambiguous PUT, readback failure or concurrent update',()=>transport(async()=>{
 const api=createBrandApi(7,new AbortController().signal);let calls=0;
 global.fetch=async()=>{calls++;throw Error('lost response');};await assert.rejects(api.write({expected_version:0,profile}));assert.equal(calls,1);
 calls=0;global.fetch=async()=>{calls++;return calls===1?reply(view):reply({},503);};await assert.rejects(api.write({expected_version:0,profile}));assert.equal(calls,2);
 calls=0;global.fetch=async()=>reply(++calls===3?{...view,version:2}:view);await assert.rejects(api.write({expected_version:0,profile}));assert.equal(calls,3);
}));
test('aborted session rejects delayed cross-identity response and sends nothing after disposal',()=>transport(async()=>{
 const boundary=new s.BrandBoundary(),generation=boundary.capture();const api=createBrandApi(7,boundary.signal);let release,calls=0;
 global.fetch=()=>{calls++;return new Promise(resolve=>{release=resolve;});};const pending=api.current();boundary.dispose();release(reply(view));await assert.rejects(pending,e=>e.kind==='boundary');assert.equal(boundary.accepts(generation),false);
 await assert.rejects(api.current(),e=>e.kind==='boundary');assert.equal(calls,1);
}));
test('reconciliation observes matching snapshot without claiming own write or permitting retry',()=>{
 const intent={expected_version:0,profile};assert.deepEqual(s.reconcileBrand(intent,view,view),{kind:'matching_snapshot',superseded:false});
 assert.equal(s.reconcileBrand(intent,{...view,version:2},view).superseded,true);
 assert.equal(s.reconcileBrand(intent,null,null).kind,'currently_missing');
 assert.equal(s.reconcileBrand(intent,view,{...view,profile:{...profile,brand_name:'other'}}).kind,'review_required');
});
