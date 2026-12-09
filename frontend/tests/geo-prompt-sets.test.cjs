/* eslint-disable @typescript-eslint/no-require-imports */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const c = require(path.join(process.env.GEO_TEST_BUILD, 'components/geo-prompt-sets/contracts.js'));
test('comma parsing matches scan; newline is not a separator', () => {
  assert.deepEqual(c.parsePrompts(' one, , two ,'), ['one', 'two']);
  assert.deepEqual(c.parsePrompts('one\ntwo'), ['one\ntwo']);
  assert.equal(c.validSet('set', c.parsePrompts('one\ntwo')), false);
});
test('search name/content case-insensitively and roundtrip load without mutations', () => {
  const sets = [{ id: 'a', workspace_id: 1, name: 'Hosting', prompts: ['Tên miền', 'máy chủ'] },
    { id: 'b', workspace_id: 1, name: 'Other', prompts: ['something'] }];
  assert.deepEqual(c.searchSets(sets, ' HOSTING '), [sets[0]]);
  assert.deepEqual(c.searchSets(sets, 'MIỀN'), [sets[0]]);
  assert.deepEqual(c.searchSets(sets, 'missing'), []);
  assert.deepEqual(c.parsePrompts(c.promptInput(sets[0])), sets[0].prompts);
  assert.deepEqual(sets[0].prompts, ['Tên miền', 'máy chủ']);
});
test('validate bounds without truncation, count Unicode codepoints like server', () => {
  assert.equal(c.validSet('set', Array(15).fill('x')), true);
  for (const [name, prompts] of [['', ['x']], ['x'.repeat(101), ['x']], ['ok', []], ['ok', Array(51).fill('x')], ['ok', ['x'.repeat(2001)]]]) {
    assert.equal(c.validSet(name, prompts), false);
  }
  assert.equal(c.validSet('😀'.repeat(100), ['😀'.repeat(2000)]), true);
});

const { createPromptSetApi } = require(path.join(process.env.GEO_TEST_BUILD, 'components/geo-prompt-sets/api.js'));
const set = { id: 'one', workspace_id: 1, name: 'Saved', prompts: ['one', 'two'] };
const reply = (data, status = 200) => new Response(JSON.stringify(data), { status });
async function withFetch(fn) { const original = global.fetch; try { await fn(); } finally { global.fetch = original; } }
test('save requires committed readback and authenticated fetch; wrong/missing data fails', () => withFetch(async () => {
  const calls = [];
  global.fetch = async (url, init) => { calls.push({url, init}); return reply(init.method === 'POST' ? set : [set]); };
  const api = createPromptSetApi(1, new AbortController().signal);
  assert.deepEqual(await api.save('Saved', ['one', 'two']), [set]);
  assert.deepEqual(calls.map(c => c.init.method || 'GET'), ['POST', 'GET']);
  assert.equal(calls[0].init.credentials, 'include');
  assert.deepEqual(JSON.parse(calls[0].init.body), { name: 'Saved', prompts: ['one', 'two'] });
  global.fetch = async (url, init) => reply(init.method === 'POST' ? set : []);
  await assert.rejects(api.save('Saved', ['one', 'two']));
  global.fetch = async (url, init) => reply(init.method === 'POST' ? set : {detail:'failed'}, init.method === 'POST' ? 201 : 500);
  await assert.rejects(api.save('Saved', ['one', 'two']));
  global.fetch = async () => reply([{...set, workspace_id: 2}]);
  await assert.rejects(api.list());
}));
test('delete reads back absence; network failures and stale requests never return sets', () => withFetch(async () => {
  const api = createPromptSetApi(1, new AbortController().signal);
  global.fetch = async (url, init) => reply(init.method === 'DELETE' ? {deleted:'one'} : [set]);
  await assert.rejects(api.remove('one'));
  global.fetch = async (url, init) => reply(init.method === 'DELETE' ? {deleted:'one'} : []);
  assert.deepEqual(await api.remove('one'), []);
  global.fetch = async () => { throw new Error('offline'); };
  await assert.rejects(api.list());
  const controller = new AbortController();
  let finish;
  global.fetch = () => new Promise(resolve => { finish = resolve; });
  const stale = createPromptSetApi(1, controller.signal).list();
  controller.abort(); finish(reply([set]));
  await assert.rejects(stale);
}));

test('saved sets retain 20 and 50 prompts while scan rejects 16', () => {
  for (const count of [20, 50]) {
    const prompts = Array.from({length: count}, (_, i) => 'Prompt ' + i);
    assert.equal(c.validSet('Full set', prompts), true);
    assert.deepEqual(c.parsePrompts(c.promptInput({prompts})), prompts);
  }
  assert.equal(c.validSet('Too many', Array(51).fill('x')), false);
  assert.equal(c.validScanPrompts(Array(15).fill('x')), true);
  assert.equal(c.validScanPrompts(Array(16).fill('x')), false);
});
