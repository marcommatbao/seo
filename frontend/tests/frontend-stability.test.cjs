/* eslint-disable @typescript-eslint/no-require-imports -- Offline Node test harness. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = process.env.BACKLINK_TEST_BUILD;
const { DashboardRequest, operationalWorkspaceId } = require(path.join(root, 'lib/linkBuildingStability.js'));
const { apiFetch } = require(path.join(root, 'lib/apiFetch.js'));
const evidence = require(path.join(root, 'components/backlink-catalog/evidence-workspaces.js'));
const { analyzeHTML } = require(path.join(root, 'components/backlink-catalog/evidence-api.js'));
async function transport(fn) { const old = global.fetch; try { await fn(); } finally { global.fetch = old; } }
test('confirmed empty active list clears persisted ID/name/domain in actual store', () => transport(async () => {
  const { useWorkspaceStore: store } = require(path.join(root, 'store/workspaceStore.js'));
  store.setState({ activeWorkspaceId: 17, activeWorkspaceName: 'A', activeWorkspaceDomain: 'a.invalid' });
  global.fetch = async () => new Response('{"workspaces":[]}');
  await store.getState().loadWorkspaces();
  for (const key of ['activeWorkspaceId', 'activeWorkspaceName', 'activeWorkspaceDomain']) assert.equal(store.getState()[key], null);
  assert.equal(store.getState().loaded, true);
  assert.equal(store.getState().loadError, false);
}));
test('operational identity requires confirmed list membership, no inactive fallback', () => {
  assert.equal(operationalWorkspaceId([{ id: 22 }], 17, true), null);
  assert.equal(operationalWorkspaceId([], 17, true), null);
  assert.equal(operationalWorkspaceId([{ id: 17 }], 17, false), null);
  assert.equal(operationalWorkspaceId([{ id: 22 }], 22, true), 22);
});
test('B failure clears A metrics and rejects late A even if fetch ignores abort', () => transport(async () => {
  const gate = new DashboardRequest(); let releaseA, signalA;
  global.fetch = (url, init) => url === 'A' ? (signalA = init.signal, new Promise(resolve => { releaseA = resolve; })) : Promise.resolve(new Response('', { status: 503 }));
  let state = { data: { site: 'previous A' }, failed: false };
  const publish = (data, failed) => { state = { data, failed }; };
  const a = gate.load('A', publish);
  assert.equal(state.data, null);
  await gate.load('B', publish);
  assert.equal(signalA.aborted, true);
  assert.deepEqual(state, { data: null, failed: true });
  releaseA(new Response('{"site":"A"}')); await a;
  assert.deepEqual(state, { data: null, failed: true });
}));
test('disposed dashboard request cannot publish on unmount', () => transport(async () => {
  const gate = new DashboardRequest(); let release; let calls = 0;
  global.fetch = () => new Promise(resolve => { release = resolve; });
  const pending = gate.load('A', () => calls++); gate.cancel();
  release(new Response('{}')); await pending; assert.equal(calls, 1);
}));
test('bad metadata URL is controlled malformed before display', () => {
  for (const site_url of ['example.com', '', 'javascript:alert(1)', 'https://user:secret@example.com']) {
    assert.throws(() => evidence.parseEvidenceWorkspaces({ workspaces: [{ id: 1, name: 'A', site_url, is_active: false }] }), e => e.kind === 'malformed');
  }
});
test('HTTP 200 invalid JSON is decode, not network; evidence list maps malformed', () => transport(async () => {
  global.fetch = async () => new Response('<private broken JSON>');
  assert.deepEqual(await apiFetch('/mock'), { ok: false, error: 'Invalid JSON response', status: 200, kind: 'decode' });
  await assert.rejects(evidence.loadEvidenceWorkspaces('admin', new AbortController().signal), e => e.kind === 'malformed' && !e.message.includes('private'));
}));
test('analyze consumer maps decode to malformed', () => transport(async () => {
  const { FLAGS } = require(path.join(root, 'components/backlink-catalog/evidence-contracts.js'));
  const envelope = { source_url: 'https://unit.invalid/', final_url: 'https://unit.invalid/', target_url: 'https://target.invalid/', captured_at: null, method: 'unknown', http_status: null, content_type: null, ...Object.fromEntries(FLAGS.map(k => [k, null])) };
  global.fetch = async () => new Response('private invalid JSON');
  await assert.rejects(analyzeHTML(1, { envelope, html: '<p>x</p>' }, new AbortController().signal), e => e.kind === 'malformed');
}));
test('HTTP statuses and structured messages remain compatible; network exception sanitized', () => transport(async () => {
  for (const status of [401, 403, 422, 500]) {
    global.fetch = async () => new Response('{"detail":"Denied"}', { status });
    assert.deepEqual(await apiFetch('/mock'), { ok: false, error: 'Denied', status, kind: 'http' });
    global.fetch = async () => new Response('private non-json', { status });
    assert.deepEqual(await apiFetch('/mock'), { ok: false, error: `HTTP ${status}`, status, kind: 'http' });
  }
  global.fetch = async () => { throw Error('private exception'); };
  assert.deepEqual(await apiFetch('/mock'), { ok: false, error: 'Network error', kind: 'network' });
}));
test('page wiring tags dashboard identity and gates operations while leaving catalog evidence available', () => {
  const fs = require('node:fs');
  const source = fs.readFileSync(path.join(__dirname, '../src/app/link-building/page.tsx'), 'utf8');
  for (const value of ['operationalWorkspaceId(workspaces, activeId, loaded)', 'dashboardState?.id === workspaceId', 'return () => pending.cancel()', '<div key={workspaceId}', 'role="alert"', 'activeTab === "catalog" && <CatalogTab']) assert.ok(source.includes(value), value);
  assert.equal(source.includes('setWorkspaces'), false);
});
