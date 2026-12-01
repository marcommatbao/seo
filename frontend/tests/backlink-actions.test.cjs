const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = process.env.BACKLINK_TEST_BUILD;
const c = require(path.join(root, 'components/backlink-catalog/content-contracts.js'));
const h = require(path.join(root, 'components/backlink-catalog/action-helpers.js'));
const { createContentApi } = require(path.join(root, 'components/backlink-catalog/content-api.js'));
const body = { expected_sequence: 2, version: 1, action: 'copied', source: 'Operator report', source_url: null, idempotency_key: 'a'.repeat(16) };
const draft = { id: 'pack', workspace_id: 7, version: 1, current_version: 1, sequence: 3, decision: 'approved', stale: false, entry_id: 'entry', entry_version: 1, brand_version: 1, content: { title: 'Test', short_description: 'Test', body: 'Test', target_url: 'https://example.invalid', language: 'vi', claims: [], sources: [] }, digest: 'a'.repeat(64), actor_id: 4, created_at: 1, observation: 'unknown' };
const event = { sequence: 3, version: 1, actor_id: 4, created_at: 2, kind: 'action', content_digest: draft.digest, entry_digest: 'b'.repeat(64), brand_version: 1, entry_version: 1, entry_id: 'entry', source: body.source, source_url: null, action: 'copied' };
test('all four actions parse exactly; submitted/published require URL', () => {
 for (const action of c.actionNames) {
  const b = { ...body, action, source_url: 'https://example.invalid/result' };
  assert.deepEqual(c.parseAction(b), b);
  if (['manually_submitted','published_claimed'].includes(action)) assert.throws(() => c.parseAction({ ...b, source_url: null }));
  else assert.equal(c.parseAction({ ...b, source_url: null }).source_url, null);
 }
 for (const patch of [{ action: 'verified' }, { expected_sequence: 0 }, { version: '1' }, { source: '' }, { source: '<x>' }, { source: 'x'.repeat(501) }, { source_url: 'http://localhost' }, { source_url: undefined }, { idempotency_key: 'short' }, { actor_id: 4 }, { verified: true }]) assert.throws(() => c.parseAction({ ...body, ...patch }));
 const missing = { ...body }; delete missing.source_url; assert.throws(() => c.parseAction(missing));
});
test('approved current revision, writer, readiness and dependencies guard', () => {
 assert.equal(h.canRecordAction(draft, true, true, false), true);
 for (const d of [null, { ...draft, decision: 'draft' }, { ...draft, decision: 'rejected' }, { ...draft, stale: true }, { ...draft, current_version: 2 }]) assert.equal(h.canRecordAction(d, true, true, false), false);
 for (const flags of [[false,true,false], [true,false,false], [true,true,true]]) assert.equal(h.canRecordAction(draft, ...flags), false);
});
test('immutable intent keeps cryptorandom key stable; separate intent uses new key', () => {
 const a = h.actionIntent(draft, 'opened', 'Manual', null);
 assert.ok(Object.isFrozen(a)); assert.equal(c.parseAction(a).idempotency_key, a.idempotency_key);
 assert.notEqual(a.idempotency_key, h.actionIntent(draft, 'opened', 'Manual', null).idempotency_key);
 assert.equal(a.expected_sequence, draft.sequence);
});
test('controlled action history rejects fake verification and missing required URL', () => {
 assert.equal(c.parseHistory([event])[0].source, body.source);
 for (const patch of [{ verified: true }, { verification: 'verified' }, { action: 'published_claimed' }, { action: 'automated' }]) assert.throws(() => c.parseHistory([{ ...event, ...patch }]));
});
test('POST exact body and signal; safe GET current/history confirms event', async () => {
 const original = global.fetch, calls = [], controller = new AbortController();
 try {
  global.fetch = async (url, init) => { calls.push([url, init]); return { ok: true, json: async () => calls.length === 1 ? event : calls.length === 2 ? draft : [event] }; };
  assert.deepEqual(await createContentApi(7, controller.signal).action('pack', body), draft);
  assert.deepEqual(calls.map(c => c[1].method), ['POST','GET','GET']);
  assert.equal(calls[0][0], '/api/v1/backlink-catalog/7/drafts/pack/actions');
  assert.equal(calls[1][0], '/api/v1/backlink-catalog/7/drafts/pack');
  assert.match(calls[2][0], /history\?limit=100&offset=0$/);
  assert.deepEqual(JSON.parse(calls[0][1].body), body);
  for (const [, init] of calls) { assert.equal(init.signal, controller.signal); assert.equal(init.credentials,'include'); assert.equal(init.cache,'no-store'); }
 } finally { global.fetch = original; }
});
test('network ambiguity, stale 409, malformed response and failed readback never retry POST', async () => {
 const original = global.fetch;
 try {
  for (const scenario of ['network','409','malformed','readback','mismatch']) {
   let posts = 0, calls = 0;
   global.fetch = async (url, init) => {
    calls++; if (init.method === 'POST') posts++;
    if (scenario === 'network' || (scenario === 'readback' && calls > 1)) throw Error('SECRET');
    if (scenario === '409') return { ok: false, status: 409, json: async () => ({ detail: 'SECRET' }) };
    return { ok: true, json: async () => scenario === 'malformed' ? { verified: true } : calls === 1 ? event : calls === 2 ? draft : [{ ...event, source: 'Other' }] };
   };
   await assert.rejects(createContentApi(7, new AbortController().signal).action('pack', body), e => !e.message.includes('SECRET') && (scenario !== '409' || e.status === 409));
   assert.equal(posts, 1);
  }
 } finally { global.fetch = original; }
});
test('aborted calls do not fetch and abort after POST prevents GET', async () => {
 const original = global.fetch; let calls = 0; const controller = new AbortController();
 try {
  global.fetch = async () => { calls++; controller.abort(); return { ok: true, json: async () => event }; };
  await assert.rejects(createContentApi(7, controller.signal).action('pack', body)); assert.equal(calls,1);
  await assert.rejects(createContentApi(7, controller.signal).action('pack', body)); assert.equal(calls,1);
 } finally { global.fetch = original; }
});
test('readback candidates never supply request identity proof', () => {
 const events = c.parseHistory([event]);
 assert.equal(h.actionCandidates(events, body).length, 1);
 assert.equal(h.actionCandidates(events, { ...body, source: 'Other' }).length, 0);
 assert.equal(h.actionCandidates(events, { ...body, expected_sequence: 3 }).length, 0);
 assert.equal(h.actionCandidates(events, { ...body, idempotency_key: 'b'.repeat(16) }).length, 1);
 assert.equal('idempotency_key' in events[0], false);
});
