// Offline unit fixtures only; never imported by runtime or seeded into a catalog.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = process.env.BACKLINK_TEST_BUILD;
if (!root) throw new Error('Compile the scoped modules into BACKLINK_TEST_BUILD first');
const c = require(path.join(root, 'components/backlink-catalog/contracts.js'));
const s = require(path.join(root, 'components/backlink-catalog/state.js'));
const { createCatalogApi, CatalogError } = require(path.join(root, 'components/backlink-catalog/api.js'));
const hash = 'a'.repeat(64);
const review = { status: 'unknown', evidence_url: null, reviewed_on: null, reviewer: null, basis: null };
const policy = { policy: 'unknown', source_url: null, checked_on: null, evidence: null };
const entry = {
 schema_version: 'backlink-catalog/v1', platform_id: 'unit-fixture', name: '<script>unit fixture</script>', submit_url: 'https://unit.invalid/submit',
 provenance: { source_url: 'https://unit.invalid/source', source_name: 'UNIT FIXTURE', method: 'owner_supplied', sourced_on: '2026-01-01', evidence: 'Unit fixture, no inventory', software_license: null, dataset_rights: review },
 imported_at: '2026-01-01T12:00:00Z', last_reviewed_at: null, category: 'unit', platform: 'unit', niches: null, languages: null, regions: null,
 eligibility: { status: 'unknown', criteria: null, source_url: null, checked_on: null }, requires_account: null,
 cost: { status: 'unknown', amount_minor: null, currency: null, source_url: null, checked_on: null }, terms_review: review, claimed_link_policy: policy, observed_link_policy: policy, status: 'active', deprecation_reason: null,
};
const record = { id: 'entry-unit', version: 1, batch_id: 'batch-unit', entry };
function batch() { return {
 id: 'batch-unit', workspace_id: 7, revision: 0, fingerprint: hash, expires_at: Math.floor(Date.now()/1000) + 1800, status: 'preview', selected_rows: [], applied_revision: null, rolled_back_revision: null,
 report: { schema_version: 'backlink-catalog/v1', mode: 'preview', persistence_applied: false, network_performed: false, input_count: 1, valid_count: 1, invalid_count: 0, duplicate_count: 0, ready_count: 1, unreviewed_count: 0, excluded_count: 0, unvalidated_count: 0, rows: [{ row: 1, status: 'ready', errors: [], warnings: [], content_hash: hash, provenance: null }], errors: [], content_hash: hash },
}; }
test('strict entry/list/detail response contracts preserve null and inert text', () => {
 assert.equal(c.parseRecord(record).entry.requires_account, null);
 assert.equal(c.parseEntries({ revision: 0, entries: [record] }).entries[0].entry.name, entry.name);
 for (const invalid of [{...record, version: '1'}, {...record, extra: true}, {...record, entry: {...entry, submit_url:'javascript:alert(1)'}}, {...record, entry: {...entry, cost: null}}, {...record, entry: {...entry, provenance: {...entry.provenance, method:'invented'}}}]) assert.throws(() => c.parseRecord(invalid));
});
test('batch validates status, counts, ordering and persisted revision', () => {
 assert.equal(c.parseBatch(batch()).status, 'preview');
 const applied = {...batch(), status:'applied', selected_rows:[1], applied_revision:1};
 assert.equal(c.parseBatch(applied).report.persistence_applied, false);
 for (const invalid of [{...batch(), status:'pending'}, {...batch(), expires_at:null}, {...batch(), report:{...batch().report, ready_count:2}}, {...applied, applied_revision:null}, {...batch(), report:{...batch().report, rows:[{...batch().report.rows[0], row:2}]}}]) assert.throws(() => c.parseBatch(invalid));
});
test('admission blocks invalid, duplicate, unvalidated, expired and batch errors', () => {
 const b = batch(); assert.equal(s.canSelect(b), true);
 for (const changed of [{invalid_count:1}, {duplicate_count:1}, {unvalidated_count:1}, {unvalidated_count:null}, {input_count:null}, {errors:[{field:'batch',code:'invalid'}]}]) assert.equal(s.canSelect({...b, report:{...b.report,...changed}}), false);
 assert.equal(s.canSelect({...b, expires_at:1}),false);
 assert.throws(() => s.newApplyRequest(b, [])); assert.throws(() => s.newApplyRequest(b,[1,1])); assert.throws(() => s.newApplyRequest(b,[2]));
 assert.throws(() => s.newApplyRequest({...b,report:{...b.report,rows:[{...b.report.rows[0],status:'excluded'}]}},[1]));
});
test('same apply request has stable crypto token across retries; selection creates new intent', () => {
 const first = s.newApplyRequest(batch(), [1]); const serialized = JSON.stringify(first);
 assert.match(first.idempotency_token, /^[a-zA-Z0-9_-]{16,64}$/);
 assert.equal(JSON.stringify(first),serialized);
 assert.notEqual(s.newApplyRequest(batch(),[1]).idempotency_token, first.idempotency_token);
 assert.deepEqual(Object.keys(first).sort(), ['expected_revision','fingerprint','idempotency_token','selected_rows']);
});
test('generation guard invalidates delayed files and cross-workspace responses', () => {
 const g = new s.Generation(); const pendingFile = g.next(); const pendingHttp = g.next();
 assert.equal(g.is(pendingFile),false); g.next(); assert.equal(g.is(pendingHttp),false);
});
const bytes = text => new TextEncoder().encode(text);
test('exact preview JSON accepted; no coercion, generated rows or client role', () => {
 const data = { rows:[entry] }; assert.deepEqual(s.parseImport(bytes(JSON.stringify(data))),data.rows);
 for (const text of ['[]','{"rows":[]}','{"rows":[null]}','{"rows":[1]}','{"rows":[{}],"role":"admin"}','{"rows":[{"a":1,"a":2}]}','{"rows":[{"a":NaN}]}','{"rows":[{"a":Infinity}]}','{"rows":[{"a":1e999}]}','{"rows":'+ '['.repeat(18)+'0'+']'.repeat(18)+'}', '{"rows":'+JSON.stringify(Array.from({length:501},()=>({})))+'}']) assert.throws(() => s.parseImport(bytes(text)));
 assert.throws(() => s.parseImport(new Uint8Array(s.MAX_BYTES+1)));
 assert.throws(() => s.parseImport(new Uint8Array([255])));
});
test('transport uses authenticated helper same-origin exact methods/headers/readback and validates tenant', async () => {
 const original = global.fetch; const calls = []; let response = { revision:0, entries:[record] };
 global.fetch = async (url, init) => { calls.push({url,init}); return new Response(JSON.stringify(response),{status:200}); };
 try {
  const controller = new AbortController(); const api = createCatalogApi(7, controller.signal);
  await api.entries(); response=record; await api.detail('entry/unit'); response=batch();
  await api.preview([entry]); await api.batch('batch/unit'); const req=s.newApplyRequest(batch(),[1]); await api.apply('batch/unit',req); await api.rollback('batch/unit',3);
  assert.deepEqual(calls.map(c=>[c.url,c.init.method]), [
   ['/api/v1/backlink-catalog/7/entries?limit=500&offset=0','GET'], ['/api/v1/backlink-catalog/7/entries/entry%2Funit','GET'], ['/api/v1/backlink-catalog/7/previews','POST'], ['/api/v1/backlink-catalog/7/previews/batch%2Funit','GET'], ['/api/v1/backlink-catalog/7/previews/batch%2Funit/apply','POST'], ['/api/v1/backlink-catalog/7/previews/batch%2Funit/rollback','POST']]);
  for (const call of calls) { assert.equal(call.init.credentials,'include'); assert.equal(call.init.signal,controller.signal); assert.equal(call.init.cache,'no-store'); }
  assert.equal(calls[2].init.headers['Content-Type'],'application/json'); assert.deepEqual(JSON.parse(calls[2].init.body),{rows:[entry]}); assert.deepEqual(JSON.parse(calls[4].init.body),req); assert.deepEqual(JSON.parse(calls[5].init.body),{expected_revision:3});
  response={...batch(),workspace_id:8}; await assert.rejects(api.batch('batch-unit'),CatalogError);
 } finally { global.fetch=original; }
});
test('transport errors do not expose malicious API detail; network is unknown', async () => {
 const original=global.fetch;
 try {
  global.fetch=async()=>new Response('{"detail":"<script>secret</script>"}',{status:409});
  await assert.rejects(createCatalogApi(7,new AbortController().signal).entries(),e=>e instanceof CatalogError && e.status===409 && !e.message.includes('secret'));
  global.fetch=async()=>{throw new Error('sensitive network diagnostic');};
  await assert.rejects(createCatalogApi(7,new AbortController().signal).entries(),e=>e instanceof CatalogError && e.status===undefined && !e.message.includes('sensitive'));
 } finally { global.fetch=original; }
});
test('unknown input remains null; Unix-second expiry and rollback state are explicit', () => {
 const b = batch();
 const unknown = {...b, report:{...b.report,input_count:null,unvalidated_count:null,valid_count:0,ready_count:0,rows:[]}};
 assert.equal(c.parseBatch(unknown).report.input_count,null); assert.equal(s.canSelect(unknown),false);
 assert.equal(s.canSelect(b,b.expires_at*1000-1),true); assert.equal(s.canSelect(b,b.expires_at*1000),false);
 const rolled = {...b,status:'rolled_back',selected_rows:[1],applied_revision:1,rolled_back_revision:2};
 assert.equal(c.parseBatch(rolled).status,'rolled_back'); assert.equal(s.canSelect(rolled),false);
});
test('aborted transport rejects without granting an outcome', async () => {
 const original=global.fetch; const controller=new AbortController(); controller.abort();
 global.fetch=async(_,init)=> { assert.equal(init.signal.aborted,true); throw new DOMException('Aborted','AbortError'); };
 try { await assert.rejects(createCatalogApi(7,controller.signal).entries(),e=>e instanceof CatalogError && e.status===undefined); }
 finally { global.fetch=original; }
});
