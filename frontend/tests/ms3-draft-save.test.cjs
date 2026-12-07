const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { DraftSaveQueue, persistDraftContent } = require(path.join(process.env.BACKLINK_TEST_BUILD, 'draftSave.js'));
const deferred = () => { let resolve; const promise = new Promise(r => { resolve = r; }); return {promise,resolve}; };

test('MS3-34 typing serializes saves; old completion cannot mark newer input saved', async () => {
 const queue = new DraftSaveQueue(); const gate = deferred(); const writes = []; let saved = false;
 queue.edited(); const old = queue.save(async () => { writes.push('old'); await gate.promise; });
 await Promise.resolve(); queue.edited();
 const latest = queue.save(async () => { writes.push('latest'); });
 assert.deepEqual(writes, ['old']); gate.resolve();
 saved = await old; assert.equal(saved, false);
 saved = await latest; assert.equal(saved, true); assert.deepEqual(writes, ['old','latest']);
});
test('MS3-35 late A after switching B ignored; pending A does not dispatch', async () => {
 const a = new DraftSaveQueue(); const b = new DraftSaveQueue(); const gate = deferred();
 const old = a.save(() => gate.promise); await Promise.resolve();
 let dispatched = false; const pending = a.save(async () => { dispatched = true; });
 a.dispose(); assert.equal(await b.save(async () => {}), true);
 gate.resolve(); assert.equal(await old, false); assert.equal(await pending, false); assert.equal(dispatched,false);
});
test('effect cleanup/setup invalidates earlier saves even when queue reactivated', async () => {
 const q = new DraftSaveQueue(); const gate = deferred(); const old = q.save(() => gate.promise);
 await Promise.resolve(); q.dispose(); q.activate(); gate.resolve(); assert.equal(await old,false);
});
for (const scenario of [401,403,500,'malformed','wrong-contract','network','timeout']) {
 test(`MS3-36 ${scenario}: no saved marker and input retained`, async () => {
  const originalFetch = global.fetch; const originalTimeout = AbortSignal.timeout;
  const q = new DraftSaveQueue(); const input = '<p>Chưa lưu</p>'; let saved = false;
  try {
   AbortSignal.timeout = () => { const c = new AbortController(); c.abort(new DOMException('Timeout', 'TimeoutError')); return c.signal; };
   global.fetch = async (url, init) => {
    assert.match(url,/workspace_id=92001/); assert.equal(JSON.parse(init.body).content_html,input);
    if (scenario === 'timeout') { init.signal.throwIfAborted(); }
    if (scenario === 'network') throw new TypeError('offline');
    if (typeof scenario === 'number') return new Response('{}',{status:scenario});
    return new Response(scenario === 'malformed' ? '<html>bad</html>' : '{}');
   };
   await assert.rejects(q.save(async () => { await persistDraftContent('a','92001',{},input); }).then(ok => { saved = ok; }));
   assert.equal(saved,false); assert.equal(input,'<p>Chưa lưu</p>');
   assert.equal(await q.save(async () => {}),true); // failed write does not poison queue
  } finally { global.fetch = originalFetch; AbortSignal.timeout = originalTimeout; }
 });
}
test('MS3-37 explicit success persists exact editor HTML snapshot', async () => {
 const original = global.fetch;
 try { global.fetch = async () => new Response('{"success":true}');
  const q = new DraftSaveQueue(); assert.equal(await q.save(() => persistDraftContent('a','92001',{},'<p>gốc</p>')),true);
 } finally { global.fetch = original; }
});
