const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = process.env.BACKLINK_TEST_BUILD;
const c = require(path.join(root, 'components/backlink-catalog/content-contracts.js'));
const { createContentApi } = require(path.join(root, 'components/backlink-catalog/content-api.js'));
const content = { title: 'Test', short_description: 'Test', body: 'Test', target_url: 'https://example.invalid', language: 'vi', claims: [], sources: [] };
test('manual content rejects inferred/null/oversize/untrusted fields', () => {
 assert.deepEqual(c.parseContent(content), content);
 for (const v of [{ ...content, claims: null }, { ...content, claims: Array(21).fill('x') }, { ...content, body: 'x\ny' }, { ...content, body: 'x'.repeat(8001) }, { ...content, verified: true }, { ...content, target_url: 'javascript:alert(1)' }]) assert.throws(() => c.parseContent(v));
});
test('decision exact version sequence token and no actor/role input', () => {
 const d = { expected_sequence: 1, version: 1, decision: 'approved', source: 'Reviewed', idempotency_key: 'a'.repeat(16) };
 assert.deepEqual(c.parseDecision(d), d);
 for (const v of [{ ...d, version: 0 }, { ...d, expected_sequence: '1' }, { ...d, idempotency_key: 'short' }, { ...d, role: 'admin' }]) assert.throws(() => c.parseDecision(v));
});
test('unverified observation history cannot claim automated verification', () => {
 const e = { sequence: 2, version: 1, actor_id: 1, created_at: 0, kind: 'observation', content_digest: 'a'.repeat(64), entry_digest: 'b'.repeat(64), brand_version: 1, entry_version: 1, entry_id: 'x', source: 'Manual', source_url: 'https://example.invalid', state: 'present', method: 'operator_claimed', verification: 'unverified' };
 assert.match(c.parseHistory([e])[0].detail, /unverified/);
 assert.throws(() => c.parseHistory([{ ...e, verification: 'verified' }]));
});
test('ambiguous POST is not automatically retried; same origin and disposal', async () => {
 const original = global.fetch; let calls = 0; const controller = new AbortController();
 try { global.fetch = async (url, init) => { calls++; assert.equal(url, '/api/v1/backlink-catalog/7/drafts'); assert.equal(init.credentials, 'include'); throw Error('private'); };
 const api = createContentApi(7, controller.signal);
 await assert.rejects(api.write({ expected_version: 0, entry_id: 'x', entry_version: 1, brand_version: 1, content }), e => !e.message.includes('private'));
 assert.equal(calls, 1); controller.abort(); await assert.rejects(api.list()); assert.equal(calls, 1);
 } finally { global.fetch = original; }
});
