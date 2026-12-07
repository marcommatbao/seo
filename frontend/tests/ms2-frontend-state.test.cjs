const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { RequestChannel, requestJson, decayMutation, ControlledRequestError } = require(path.join(process.env.BACKLINK_TEST_BUILD, 'lib/moduleRequests.js'));
async function transport(run) { const original = global.fetch; try { await run(); } finally { global.fetch = original; } }
const response = value => new Response(JSON.stringify(value));
for (const status of [403, 500]) test(`HTTP ${status} remains controlled without body reflection`, () => transport(async () => {
 global.fetch = async () => new Response('secret provider payload', { status });
 await assert.rejects(requestJson('/mock', {}, () => true), e => e instanceof ControlledRequestError && e.kind === 'http' && e.status === status && !e.message.includes('secret'));
}));
test('malformed JSON is decode; malformed success payload is business; network is controlled', () => transport(async () => {
 for (const [fetcher, kind] of [[async () => new Response('secret'), 'decode'], [async () => response(null), 'business'], [async () => { throw Error('secret'); }, 'network']]) {
 global.fetch = fetcher;
 await assert.rejects(requestJson('/mock', {}, () => true), e => e.kind === kind && !e.message.includes('secret'));
 }
}));
for (const body of [{ success: false }, { error: 'private' }, null, { id: 7, status: 'resolved', action: 'ignore', success: false }, { id: 8, status: 'resolved', action: 'ignore' }]) test(`resolve rejection retains row: ${JSON.stringify(body)}`, () => transport(async () => {
 let rows = [{ id: 7 }]; let readbacks = 0;
 global.fetch = async () => response(body);
 try { await decayMutation('/resolve', { decay_id: 7, action: 'ignore' }, new AbortController().signal); readbacks++; rows = []; } catch {}
 assert.equal(rows.length, 1); assert.equal(readbacks, 0);
}));
test('exact resolve contract accepted, detect requires explicit success, no automatic retry', () => transport(async () => {
 let calls = 0;
 global.fetch = async () => { calls++; return response({ id: 7, status: 'resolved', action: 'ignore' }); };
 await decayMutation('/resolve', { decay_id: 7, action: 'ignore' }, new AbortController().signal);
 for (const body of [{ success: false }, {}, null]) {
 global.fetch = async () => { calls++; return response(body); };
 await assert.rejects(decayMutation('/detect', { workspace_id: 2 }, new AbortController().signal));
 }
 assert.equal(calls, 4);
 global.fetch = async () => response({ success: true });
 await decayMutation('/detect', { workspace_id: 2 }, new AbortController().signal);
}));
for (const change of ['workspace', 'filter', 'page', 'tab', 'unmount']) test(`${change}: delayed A cannot publish success/error/finally over B even ignoring abort`, () => transport(async () => {
 const channel = new RequestChannel(); let release; let aSignal; let state;
 global.fetch = (url, init) => url === 'A' ? (aSignal = init.signal, new Promise(resolve => { release = resolve; })) : Promise.resolve(new Response('private', { status: 403 }));
 async function load(url) {
 const request = channel.begin(); state = { data: null, loading: true, error: false };
 try { const data = await requestJson(url, { signal: request.signal }, v => Array.isArray(v.items)); if (request.current()) state.data = data; }
 catch { if (request.current()) state.error = true; }
 finally { if (request.current()) state.loading = false; }
 }
 const a = load('A');
 if (change === 'unmount') channel.cancel(); else await load('B');
 const before = structuredClone(state);
 release(response({ items: ['old A'] })); await a;
 assert.equal(aSignal.aborted, true); assert.deepEqual(state, before);
}));
test('independent channels never cancel each other; only current pagination applies', () => transport(async () => {
 const urls = new RequestChannel(), dashboard = new RequestChannel(), poll = new RequestChannel();
 const p1 = urls.begin(), d = dashboard.begin(), p = poll.begin(); const p2 = urls.begin();
 assert.equal(p1.current(), false); assert.equal(p2.current(), true); assert.equal(d.current(), true); assert.equal(p.current(), true);
 global.fetch = async () => response({ urls: [], pagination: { page: 1 } });
 await assert.rejects(requestJson('/page2', { signal: p2.signal }, v => v.pagination.page === 2), e => e.kind === 'business');
}));
// Supplemental wiring assertions; executable transport tests above exercise production helpers.
test('actual surfaces wire independent channels, readback, workspace remounts and cleanup', () => {
 const fs = require('node:fs'); const read = file => fs.readFileSync(path.join(__dirname, '../src', file), 'utf8');
 const gsc = read('app/gsc-command/page.tsx'), index = read('app/index-manager/page.tsx'), articles = read('app/article-manager/useArticleManager.ts');
 assert.ok(gsc.includes('await decayMutation(')); assert.ok(gsc.includes('if (request.current()) await fetchDecay()'));
 assert.equal(gsc.slice(gsc.indexOf('function DecayTab'), gsc.indexOf('const severityColor', gsc.indexOf('function DecayTab'))).includes('prev.filter'), false);
 for (const value of ['dashboardRequest', 'urlsRequest', 'pollRequest', 'scanRequest', '<IndexWorkspace key={selectedWs}', 'currentUrlKey.current === key']) assert.ok(index.includes(value));
 for (const value of ['currentKey.current === key', 'signal: request.signal', 'return () => channel.cancel()', 'const channel = countsRequest.current']) assert.ok(articles.includes(value));
 assert.equal(read('app/article-manager/page.tsx').includes('|| "1"'), false);
});
// Small hook runner uses the real hook and real request helpers, without another framework.
function articleHarness() {
 const fs = require('node:fs'), ts = require('typescript'), Module = require('node:module');
 const slots = []; let cursor = 0, queued = [], dirty = false, workspaceId = 'A', result;
 const same = (a, b) => a && b && a.length === b.length && a.every((v, i) => Object.is(v, b[i]));
 const react = {
 useState(initial) { const i = cursor++; if (!(i in slots)) slots[i] = typeof initial === 'function' ? initial() : initial; return [slots[i], value => { const next = typeof value === 'function' ? value(slots[i]) : value; if (!Object.is(next, slots[i])) { slots[i] = next; dirty = true; } }]; },
 useRef(initial) { const i = cursor++; return slots[i] ||= { current: initial }; },
 useCallback(fn, deps) { const i = cursor++; if (!slots[i] || !same(slots[i].deps, deps)) slots[i] = { fn, deps }; return slots[i].fn; },
 useEffect(fn, deps) { const i = cursor++; if (!slots[i] || !same(slots[i].deps, deps)) { const old = slots[i]; slots[i] = { deps, cleanup: old?.cleanup }; queued.push(() => { slots[i].cleanup?.(); slots[i].cleanup = fn(); }); } },
 };
 const filename = path.join(__dirname, '../src/app/article-manager/useArticleManager.ts');
 const mod = new Module(filename, module);
 react.useLayoutEffect = react.useEffect;
 mod.require = name => name === 'react' ? react : name === '@/lib/moduleRequests' ? { RequestChannel, requestJson, REQUEST_ERROR: 'controlled' } : name === './components/ArticleToolbar' ? { DEFAULT_FILTERS: { search: '', status: 'all' } } : require(name);
 mod._compile(ts.transpileModule(fs.readFileSync(filename, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText, filename);
 function render() {
 let turns = 0;
 do { assert.ok(++turns < 15, 'no effect/dependency loop'); dirty = false; cursor = 0; result = mod.exports.useArticleManager({ workspaceId }); const effects = queued; queued = []; effects.forEach(fn => fn()); } while (dirty);
 return result;
 }
 return { render, switch(id) { workspaceId = id; return render(); }, unmount() { for (const slot of slots) if (slot?.cleanup) slot.cleanup(); }, get value() { return result; } };
}
const tick = () => new Promise(resolve => setImmediate(resolve));
for (const status of [403, 500, 'malformed']) test(`real Article hook rejects delayed A after B ${status}, clears old data and counts`, () => transport(async () => {
 const requests = [];
 global.fetch = (url, init) => new Promise(resolve => requests.push({ url, signal: init.signal, resolve }));
 const hook = articleHarness(); hook.render();
 const a = requests.splice(0); hook.switch('B'); const b = requests.splice(0);
 assert.equal(hook.value.articles.length, 0); assert.equal(hook.value.loading, true);
 for (const r of b) r.resolve(status === 'malformed' ? new Response('private') : new Response('private', { status }));
 await tick(); hook.render(); assert.ok(hook.value.error); assert.deepEqual(hook.value.counts, {});
 for (const r of a) { assert.equal(r.signal.aborted, true); r.resolve(response(r.url.includes('status-counts') ? { counts: { all: 99 } } : { items: [{ id: 'A' }], total: 99 })); }
 await tick(); hook.render(); assert.deepEqual(hook.value.articles, []); assert.equal(hook.value.loading, false); assert.ok(hook.value.error);
 hook.unmount();
}));
test('real Article hook search/filter change and unmount invalidate outstanding requests; no workspace fallback', () => transport(async () => {
 const requests = [];
 global.fetch = (url, init) => new Promise(resolve => requests.push({ url, signal: init.signal, resolve }));
 const hook = articleHarness(); hook.render(); const a = requests.splice(0);
 hook.value.handleFilterChange({ search: 'B', status: 'draft' }); hook.render(); const b = requests.splice(0);
 assert.ok(b.some(r => r.url.includes('keyword=B') && r.url.includes('status=draft')));
 for (const r of b) r.resolve(response(r.url.includes('status-counts') ? { counts: { draft: 1 } } : { items: [{ id: 'B' }], total: 1 }));
 await tick(); hook.render(); assert.equal(hook.value.articles[0].id, 'B');
 for (const r of a) r.resolve(response(r.url.includes('status-counts') ? { counts: { all: 9 } } : { items: [{ id: 'A' }], total: 9 }));
 await tick(); hook.render(); assert.equal(hook.value.articles[0].id, 'B');
 hook.value.refresh(); hook.render(); const pending = requests.splice(0); hook.unmount();
 for (const r of pending) { assert.equal(r.signal.aborted, true); r.resolve(response({ items: [{ id: 'unmounted' }], total: 1 })); }
 await tick();
 const empty = articleHarness(); empty.switch(''); assert.equal(requests.length, 0); empty.unmount();
}));
