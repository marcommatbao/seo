/* eslint-disable @typescript-eslint/no-require-imports */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const c = require(path.join(process.env.GEO_TEST_BUILD, 'components/geo-evaluations/contracts.js'));
const { evaluationApi } = require(path.join(process.env.GEO_TEST_BUILD, 'components/geo-evaluations/api.js'));
const row = { prompt: 'Tên miền', platform: 'gemini', model: 'test', is_mentioned: null, is_cited: false, has_ai_overview: null };
const report = { id: 'a', name: 'Report', workspace_ids: [1,2], summary: [], batches: [{workspace_id: 1, brand_name: 'Brand', domain: 'example.org', observations: [row]}] };
test('bounded JSON parser and null format', () => {
  assert.deepEqual(c.parseImport('{"name":"ok","batches":[{}]}'), {name:'ok', batches:[{}]});
  for (const text of ['null', '{}', 'invalid', ' '.repeat(2000001)]) assert.throws(() => c.parseImport(text));
  assert.equal(c.observationLabel(null), 'Chưa xác định');
  assert.equal(c.observationLabel(false), 'Không');
  assert.match(c.metricLabel({ positive: 0, measured: 0, unknown: 5, rate: null }), /chưa đo/);
});
test('filter and safe citation links', () => {
  assert.equal(c.filterRows(report, '1', 'gemini', ' MIỀN ').length, 1);
  assert.equal(c.filterRows(report, '2', '', '').length, 0);
  for (const url of ['javascript:alert(1)', 'data:text/html,x', '/relative', 'https://user:pass@example.org']) assert.equal(c.safeURL(url), undefined);
  assert.equal(c.safeURL('https://example.org/x'), 'https://example.org/x');
});
test('comparison requires same cohort and measured coverage, dates can differ', () => {
  assert.equal(c.comparable(report, structuredClone(report)), true);
  const other = structuredClone(report); other.batches[0].observations[0].is_mentioned = false;
  assert.equal(c.comparable(report, other), false);
  other.batches[0].observations[0] = {...row, model:'different'};
  assert.equal(c.comparable(report, other), false);
});
test('access mismatch, save readback, abort before and after fetch', async () => {
  const original = global.fetch;
  try {
    const calls = [];
    global.fetch = async (url, init) => { calls.push([url, init]); return new Response(JSON.stringify(report), {status:200}); };
    const controller = new AbortController();
    const api = evaluationApi(1, controller.signal);
    assert.deepEqual(await api.save({}), report);
    assert.equal(calls.length, 2);
    assert.equal(calls[0][1].credentials, 'include');
    await assert.rejects(evaluationApi(3, controller.signal).read('a'), /access_mismatch/);
    controller.abort();
    await assert.rejects(api.read('a'), /workspace_changed/);
    const next = new AbortController();
    global.fetch = async () => { next.abort(); return new Response(JSON.stringify(report)); };
    await assert.rejects(evaluationApi(1, next.signal).read('a'), /workspace_changed/);
    global.fetch = async () => new Response('{}', {status:403});
    await assert.rejects(evaluationApi(1, new AbortController().signal).read('a'), /request_failed/);
  } finally { global.fetch = original; }
});
test('workspace summary retains per-dimension denominator and missing platforms', () => {
  const report = {summary: [{platform:'gemini'}, {platform:'ai_overview'}], batches:[
    {workspace_id:1, expected_platforms:['gemini','ai_overview'], observations:[row]},
    {workspace_id:2, expected_platforms:['gemini'], observations:[{...row, is_mentioned:true}]}]};
  const summary = c.filteredSummary(report, '1', '');
  assert.deepEqual(summary[0].dimensions.is_mentioned, {positive:0, measured:0, unknown:1, rate:null});
  assert.deepEqual(summary[0].dimensions.is_cited, {positive:0, measured:1, unknown:0, rate:0});
  assert.equal(summary[1].records, 0);
  assert.equal(summary[1].expected, 1);
});
