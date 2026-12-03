const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
const path = require('node:path');
const filename = path.resolve('src/lib/googleSettingsWorkspaces.ts');
const mod = new Module(filename, module);
mod._compile(ts.transpileModule(fs.readFileSync(filename, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText, filename);
const { googleWorkspacePath, parseGoogleWorkspaces, loadGoogleWorkspaces } = mod.exports;
const row = { id: 4, name: 'Offline fixture', site_url: 'https://example.test', is_active: false };
test('only admin and superadmin opt into inactive workspaces', () => {
  for (const role of ['admin', 'superadmin']) assert.equal(googleWorkspacePath(role), '/api/v1/workspaces/?include_inactive=true');
  for (const role of ['editor', 'viewer', 'user', '', 'ADMIN']) assert.equal(googleWorkspacePath(role), '/api/v1/workspaces/');
});
test('minimal response retains strict inactive flag and binding fields, discards unrelated data', () => {
  const parsed = parseGoogleWorkspaces({ workspaces: [{ ...row, gsc_property: null, ga4_property_id: '123', google_connection_id: 2, unrelated: 'discard' }] });
  assert.equal(parsed[0].is_active, false); assert.equal(parsed[0].ga4_property_id, '123'); assert.equal(parsed[0].google_connection_id, 2);
  assert.equal('unrelated' in parsed[0], false);
  assert.equal(parseGoogleWorkspaces({ workspaces: [{ id: 1, name: 'Legacy', site_url: '' }] })[0].is_active, undefined);
  assert.deepEqual(parseGoogleWorkspaces({ workspaces: [] }), []);
});
test('malformed payloads fail rather than masquerading as empty list', () => {
  for (const body of [null, {}, [], {workspaces: null}, {workspaces: {}}, {workspaces: [null]}, {workspaces: [row, row]}]) assert.throws(() => parseGoogleWorkspaces(body));
  for (const delta of [{id:'4'}, {id:0}, {name:null}, {site_url:5}, {is_active:'false'}, {is_active:null}, {gsc_property:4}, {ga4_property_id:{}}, {google_connection_id:'2'}]) assert.throws(() => parseGoogleWorkspaces({workspaces:[{...row,...delta}]}));
});
test('actual GET preserves auth, query, no-store and abort signal; HTTP failure rejects', async () => {
  const original = global.fetch; const controller = new AbortController(); const headers = {Authorization:'Bearer fixture'};
  try {
    global.fetch = async (url, init) => {
      assert.equal(url, '/api/v1/workspaces/?include_inactive=true'); assert.equal(init.headers, headers); assert.equal(init.signal, controller.signal); assert.equal(init.cache, 'no-store'); assert.equal(init.method, undefined);
      return new Response(JSON.stringify({workspaces:[row]}));
    };
    assert.equal((await loadGoogleWorkspaces('', 'admin', headers, controller.signal))[0].is_active, false);
    global.fetch = async () => new Response('{}', {status:403});
    await assert.rejects(loadGoogleWorkspaces('', 'viewer', headers, controller.signal));
  } finally {global.fetch = original;}
});
test('abort before fetch and late JSON response both reject private data', async () => {
  const original = global.fetch;
  try {
    const before = new AbortController(); before.abort();
    global.fetch = () => { throw Error('must not fetch'); };
    await assert.rejects(loadGoogleWorkspaces('', 'admin', {}, before.signal), {name:'AbortError'});
    const late = new AbortController();
    global.fetch = async () => ({ok:true, json:async () => {late.abort(); return {workspaces:[row]};}});
    await assert.rejects(loadGoogleWorkspaces('', 'admin', {}, late.signal), {name:'AbortError'});
  } finally {global.fetch = original;}
});
