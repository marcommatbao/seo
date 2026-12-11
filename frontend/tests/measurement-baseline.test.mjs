import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import ts from 'typescript';
const require = createRequire(import.meta.url);
function compile(file, overrides = {}) {
  const mod = new Module(file); mod.paths = require.resolve.paths('react');
  mod.require = id => id in overrides ? overrides[id] : require(id);
  mod._compile(ts.transpileModule(fs.readFileSync(new URL(file, import.meta.url), 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
  } }).outputText, file); return mod.exports;
}
const { apiFetch } = compile('../src/lib/apiFetch.ts');
const { baselineApi } = compile('../src/components/measurement-baseline/api.ts', {'../../lib/apiFetch': { apiFetch }});
const hash = 'a'.repeat(64);
const result = (baseline = null) => ({ workspace_id: 2, item_id: 1, internal_only: true,
  current_article_hash: hash, current_revision_hash: hash, drift: 'unchanged', baseline });
const baseline = { article_body_sha256: hash, canonical_status: 'unverified', fingerprint: hash, status: 'prepared', report_id: 'report', canonical_candidate: null, batches: [], by_platform: [] };
const respond = data => ({ok:true,json:async()=>data});
test('GET never auto creates; explicit save POST then GET', async () => {
  let calls=[]; globalThis.fetch=async(url,init)=>{calls.push([url,init]); return respond(result());};
  const api=baselineApi(2,1,new AbortController().signal);
  assert.equal((await api.read()).baseline,null); assert.equal(calls.length,1); assert.equal(calls[0][1].method,undefined);
  calls=[]; globalThis.fetch=async(url,init)=>{calls.push([url,init]);return respond(result(baseline));};
  await api.save('report'); assert.equal(calls.length,2); assert.equal(calls[0][1].method,'POST'); assert.equal(calls[1][1].method,undefined);
  assert.deepEqual(JSON.parse(calls[0][1].body),{report_id:'report'});
});
test('scope, divergent GET, wrong report and errors fail closed', async () => {
  for (const responses of [[{...result(),workspace_id:1}],[{...result(),item_id:2}],
    [result({...baseline,report_id:'other'}),result(baseline)], [result(baseline),result()],
    [result({...baseline,fingerprint:'invalid'})]]) {
    let i=0; globalThis.fetch=async()=>respond(responses[i++]);
    await assert.rejects(baselineApi(2,1,new AbortController().signal).save('report'),/unconfirmed/);
  }
  for (const [status,message] of [[403,'denied'],[409,'conflict'],[422,'invalid'],[500,'error']]) {
    globalThis.fetch=async()=>({ok:false,status,json:async()=>({})});
    await assert.rejects(baselineApi(2,1,new AbortController().signal).read(),new RegExp(message));
  }
});
test('abort blocks request and late POST/GET results',async()=>{
  for(const at of [0,1,2]) { const c=new AbortController(); let n=0; if(at===0)c.abort();
    globalThis.fetch=async()=>{if(++n===at)c.abort();return respond(result(baseline));};
    await assert.rejects(baselineApi(2,1,c.signal).save('report'),/aborted/);assert.equal(n,at);
  }
});
test('small modal tab uses explicit confirmation, prepared and revision_changed labels',()=>{
  const panel=fs.readFileSync(new URL('../src/components/measurement-baseline/MeasurementPanel.tsx',import.meta.url),'utf8');
  assert.match(panel,/revision_changed/);assert.match(panel,/>prepared</);assert.match(panel,/type="checkbox"/);
  assert.match(panel,/record\.baseline/);assert.match(panel,/state !== 'ready'/);assert.match(panel,/return \(\) => c.abort/);
  const modal=fs.readFileSync(new URL('../src/app/content-planner/components/ContentItemModal.tsx',import.meta.url),'utf8');
  assert.match(modal,/\["measurement","Measurement"\]/);assert.match(modal,/<MeasurementPanel/);
});
