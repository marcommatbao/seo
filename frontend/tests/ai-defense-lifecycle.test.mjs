import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import ts from 'typescript';

const source = fs.readFileSync(new URL('../src/app/ai-defense/page.tsx', import.meta.url), 'utf8');
const compile = source => ts.transpileModule(source, { compilerOptions: {
  target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.CommonJS,
} }).outputText;
const tick = async () => { await new Promise(resolve => setImmediate(resolve)); };
const deferred = () => { let resolve; const promise = new Promise(r => { resolve = r; }); return { promise, resolve }; };

// Exercise the actual hook with a tiny deterministic hook scheduler; no app/auth/provider runtime.
function harness(load) {
  const state = []; let index = 0; let previous; let cleanup; let pending;
  const useState = initial => {
    const slot = index++;
    if (!(slot in state)) state[slot] = initial;
    return [state[slot], value => { state[slot] = typeof value === 'function' ? value(state[slot]) : value; }];
  };
  const useEffect = (effect, deps) => {
    if (!previous || deps.some((value, i) => value !== previous[i])) {
      pending = effect; previous = deps;
    }
  };
  const hookText = source.slice(source.indexOf('function useDefenseLoad('), source.indexOf('type Tab ='));
  const hook = new Function('useState', 'useEffect', 'useCallback', `${compile(hookText)}; return useDefenseLoad;`)(
    useState, useEffect, callback => callback);
  return {
    render() { index = 0; return hook(load); },
    commit() { if (pending) { cleanup?.(); cleanup = pending(); pending = null; } },
    unmount() { cleanup?.(); }, state,
  };
}
test('initial and refreshed loads stay loading until their own completion; cleanup aborts stale work', async () => {
  const requests = [];
  const h = harness(signal => { const request = deferred(); requests.push({ ...request, signal }); return request.promise; });
  let view = h.render(); assert.equal(view.loading, true); h.commit();
  requests[0].resolve(); await tick();
  view = h.render(); assert.equal(view.loading, false);
  view.refresh(); view = h.render(); assert.equal(view.loading, true); h.commit();
  assert.equal(requests[0].signal.aborted, true);
  view.refresh(); h.render(); h.commit();
  requests[1].resolve(); await tick();
  assert.equal(h.render().loading, true);
  requests[2].resolve(); await tick(); assert.equal(h.render().loading, false);
  view.refresh(); h.render(); h.commit(); h.unmount();
  const before = [...h.state]; requests[3].resolve(); await tick();
  assert.equal(requests[3].signal.aborted, true); assert.deepEqual(h.state, before);
});

for (const name of ['ImpactTab', 'CitationTab', 'ZeroClickTab', 'EntityTab', 'GeoAttackTab', 'GeoScoreTab']) {
  test(`${name}: live payload commits, aborted late success/failure cannot write state`, async () => {
    const part = source.slice(source.indexOf(`function ${name}(`));
    const loader = part.slice(part.indexOf('const load ='), part.indexOf('}, [workspaceId]);', part.indexOf('const load =')) + '}, [workspaceId]);'.length);
    const setters = [...new Set(loader.match(/set[A-Z]\w+/g))];
    for (const outcome of ['live', 'late-success', 'late-failure']) {
      const writes = []; const request = deferred(); const controller = new AbortController();
      const load = new Function('useCallback', 'fetch', 'API', 'workspaceId', ...setters,
        `${compile(loader)}; return load;`)(callback => callback, () => request.promise, '', 1,
        ...setters.map(name => value => writes.push([name, value])));
      const work = load(controller.signal);
      if (outcome !== 'live') controller.abort();
      if (outcome === 'late-failure') request.resolve({ json: async () => { throw new Error('offline'); } });
      else request.resolve({ json: async () => [{ id: 1 }] });
      await work;
      assert.equal(writes.length > 0, outcome === 'live');
    }
  });
}

test('detail requests keep the latest selection and reset its tab only on identity change', async () => {
  const start = source.indexOf(' const fetchDetail = async');
  const handler = source.slice(start, source.indexOf(' const handleAnalyze', start));
  const calls = []; const writes = []; const detailRequest = { current: null };
  const fetchDetail = new Function('fetch', 'API', 'detailRequest', 'selected', 'setDetailTab', 'setSelected',
    `${compile(handler)}; return fetchDetail;`)(() => { const d = deferred(); calls.push(d); return d.promise; },
    '', detailRequest, { id: 1 }, tab => writes.push(tab), data => writes.push(data.id));
  const old = fetchDetail(2); const latest = fetchDetail(3);
  calls[1].resolve({ json: async () => ({ id: 3 }) }); await latest;
  calls[0].resolve({ json: async () => ({ id: 2 }) }); await old;
  assert.deepEqual(writes, ['analysis', 3]);
  const same = fetchDetail(1); calls[2].resolve({ json: async () => ({ id: 1 }) }); await same;
  assert.deepEqual(writes, ['analysis', 3, 1]);
  const unmounted = fetchDetail(4); detailRequest.current.abort();
  calls[3].resolve({ json: async () => ({ id: 4 }) }); await unmounted;
  assert.deepEqual(writes, ['analysis', 3, 1]);
});
