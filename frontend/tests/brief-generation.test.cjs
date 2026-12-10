const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
const path = require('node:path');
const file = path.join(__dirname, '../src/lib/briefGeneration.ts');
const compiled = new Module(file, module);
compiled._compile(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText, file);
const { requestBriefGeneration } = compiled.exports;
const guard = (detail = {}) => Response.json({detail: {code: 'BRIEF_EXISTS', existing_brief_id: 12, existing_brief_revision: 'rev-123', ...detail}}, {status:409});
async function run(responses, agrees, check, data = {keyword:'SEO'}) {
 const originalFetch = global.fetch, originalWindow = global.window;
 const calls = []; let prompts = 0;
 global.window = {confirm(message) { prompts++; assert.match(message, /thay thế/); return agrees; }};
 const controller = new AbortController();
 global.fetch = async (url, init) => { calls.push({url, ...init, body:JSON.parse(init.body)}); assert.equal(init.signal, controller.signal); const next = responses.shift(); if (next instanceof Error) throw next; return next; };
 try { await check(() => requestBriefGeneration('/item/brief', data, controller.signal), calls, () => prompts); }
 finally { global.fetch = originalFetch; global.window = originalWindow; }
}
test('409 yes prompts once and submits exact revision only on second POST', async () => {
 await run([guard(), new Response('stream')], true, async (generate, calls, prompts) => {
  assert.equal(await (await generate()).text(), 'stream');
  assert.equal(prompts(), 1); assert.equal(calls.length, 2);
  assert.deepEqual(calls[0].body, {keyword:'SEO'});
  assert.deepEqual(calls[1].body, {keyword:'SEO', overwrite_existing:true, expected_brief_revision:'rev-123'});
  assert.equal(calls[1].url, calls[0].url);
 }, {keyword:'SEO', overwrite_existing:true, expected_brief_revision:'untrusted'});
});
test('409 no does not overwrite', async () => {
 await run([guard()], false, async (generate, calls, prompts) => { assert.equal(await generate(), null); assert.equal(calls.length, 1); assert.equal(prompts(), 1); });
});
for (const [name, second] of [['second guard', guard()], ['stale revision', guard({code:'BRIEF_REVISION_CHANGED'})], ['network', new Error('offline')]]) {
 test(`${name} after approval never replays or prompts again`, async () => {
  await run([guard(), second], true, async (generate, calls, prompts) => { await assert.rejects(generate); assert.equal(calls.length, 2); assert.equal(prompts(), 1); });
 });
}
for (const [name, response] of [['wrong code', guard({code:'OTHER'})], ['missing revision', guard({existing_brief_revision:null})], ['HTML', new Response('<html>secret</html>', {status:409})], ['404', new Response('secret', {status:404})], ['500', Response.json({detail:'secret'}, {status:500})], ['network', new Error('offline')]]) {
 test(`${name} fails without confirmation, overwrite or fallback`, async () => {
  await run([response], true, async (generate, calls, prompts) => { await assert.rejects(generate, err => !/secret|html/.test(err.message)); assert.equal(calls.length, 1); assert.equal(prompts(), 0); });
 });
}
test('success does not prompt; aborted request never POSTs', async () => {
 await run([new Response('stream')], true, async (generate, calls, prompts) => { await generate(); assert.equal(calls.length, 1); assert.equal(prompts(), 0); });
 const controller = new AbortController(); controller.abort();
 await assert.rejects(requestBriefGeneration('/item/brief', {}, controller.signal), {name:'AbortError'});
});
