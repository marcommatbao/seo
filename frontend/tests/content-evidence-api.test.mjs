import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import ts from 'typescript';
const require = createRequire(import.meta.url);
function compile(file, overrides = {}) {
  const mod = new Module(file); mod.paths = require.resolve.paths('typescript');
  mod.require = id => id in overrides ? overrides[id] : require(id);
  mod._compile(ts.transpileModule(fs.readFileSync(new URL(file, import.meta.url),'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText,file);
  return mod.exports;
}
const { apiFetch } = compile('../src/lib/apiFetch.ts');
const { evidenceApi } = compile('../src/components/content-evidence/api.ts', { '../../lib/apiFetch': { apiFetch } });
const result = (version = 1) => ({ item_id: 4, workspace_id: 2, version, internal_only: true, review_status: 'pending', evidence: { rationale: 'Review' } });
const respond = value => ({ ok:true, json:async()=>value });
test('PUT uses expected version then GET confirms persisted scope and version', async () => {
  const calls=[];
  globalThis.fetch=async (url,init)=>{ calls.push([url,init]); return respond(result()); };
  const r=await evidenceApi(2,4,new AbortController().signal).save({ rationale:'Review' },0);
  assert.equal(r.version,1); assert.equal(calls.length,2);
  assert.equal(calls[0][1].method,'PUT'); assert.equal(JSON.parse(calls[0][1].body).version,0);
  assert.equal(calls[1][1].method,undefined); assert.match(calls[1][0],/items\/4\/evidence-review\?workspace_id=2/);
});
test('readback changed, missing version increment or wrong scope is unconfirmed',async()=>{
  for (const values of [[result(),result(2)], [result(2),result(2)], [{...result(),workspace_id:1}], [{...result(),item_id:9}], [{...result(),internal_only:false}]]) {
    let n=0; globalThis.fetch=async()=>respond(values[n++]);
    await assert.rejects(evidenceApi(2,4,new AbortController().signal).save({},0),/unconfirmed/);
  }
});
test('403 denial, 409 conflict and request errors stay distinct',async()=>{
  for (const [status,message] of [[403,'denied'],[401,'denied'],[409,'conflict'],[500,'error']]) {
    globalThis.fetch=async()=>({ok:false,status,json:async()=>({detail:'Do not surface raw provider messages'})});
    await assert.rejects(evidenceApi(2,4,new AbortController().signal).read(),new RegExp(message));
  }
});
test('aborted scope never starts request or accepts late response',async()=>{
  const c=new AbortController(); c.abort();
  globalThis.fetch=async()=>{throw new Error('must not call')};
  await assert.rejects(evidenceApi(2,4,c.signal).read(),/aborted/);
  const d=new AbortController(); globalThis.fetch=async()=>{d.abort();return respond(result())};
  await assert.rejects(evidenceApi(2,4,d.signal).read(),/aborted/);
});
test('abort after PUT prevents readback and confirmation',async()=>{
  const c=new AbortController(); let calls=0;
  globalThis.fetch=async()=>{calls++;c.abort();return respond(result())};
  await assert.rejects(evidenceApi(2,4,c.signal).save({},0),/aborted/);
  assert.equal(calls,1);
});
