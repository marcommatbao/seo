// Compile production helpers to /tmp, then run entirely against mocked fetch.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const build = fs.mkdtempSync('/tmp/ms3-article-source-');
execFileSync(path.join(__dirname, '../node_modules/.bin/tsc'), ['--target', 'es2020', '--module', 'commonjs', '--lib', 'es2020,dom', '--skipLibCheck', '--outDir', build, 'src/lib/remotePosts.ts', 'src/lib/moduleRequests.ts'], { cwd: path.join(__dirname, '..') });
const r = require(path.join(build, 'remotePosts.js'));
const { RequestChannel } = require(path.join(build, 'moduleRequests.js'));
const platforms = [['wordpress', 'wp'], ['cms_headless', 'cms'], ['matbao_news', 'news']];
const body = platform => ({ success: true, workspace_id: 32, total: 1, total_pages: 1, posts: [{ id: platform === 'cms_headless' ? 'abc123' : 27, title: 'Real title', link: 'https://example.test/news', date: '2026-12-01', modified: '2026-12-02', categories: ['Actual category'], category_ids: [platform === 'cms_headless' ? 'mongo-cat' : 2], word_count: 245, seo_score: platform === 'wordpress' ? 78 : null }] });
for (const [platform, prefix] of platforms) test(`${platform}: exact GET contract + real backend response`, async () => {
  const calls = [], original = global.fetch;
  global.fetch = async (url, init) => { calls.push([url, init]); return new Response(JSON.stringify(body(platform))); };
  try {
    const raw = await r.readRemote('', '32', platform, 'posts', new AbortController().signal, 3, 'a & b', 'mongo-cat');
    const parsed = r.parseRemotePosts(raw, platform);
    const [url, init] = calls[0], u = new URL(url, 'https://app.test');
    assert.equal(u.pathname, `/api/v1/workspaces/32/${prefix}-posts`);
    assert.deepEqual(Object.fromEntries(u.searchParams), { page: '3', per_page: '20', search: 'a & b', category_id: 'mongo-cat' });
    assert.equal(init.method, 'GET'); assert.equal(init.body, undefined); assert.equal(init.credentials, 'include');
    assert.equal(parsed.posts[0].id, body(platform).posts[0].id);
    assert.equal(parsed.posts[0].title, 'Real title'); assert.equal(parsed.posts[0].date, '2026-12-01');
    assert.deepEqual(parsed.posts[0].categories, ['Actual category']);
    assert.equal(parsed.posts[0].word_count, platform === 'matbao_news' ? null : 245);
    assert.equal(parsed.posts[0].seo_score, platform === 'wordpress' ? 78 : null);
    const cats = r.remoteReadRequest('', '32', platform, 'categories');
    assert.equal(cats.url, `/api/v1/workspaces/32/${prefix}-categories`);
    assert.equal(cats.init.method, 'GET'); assert.equal(cats.init.body, undefined);
    assert.deepEqual(r.parseRemoteCategories({ success: true, categories: [{ id: 'mongo-cat', name: 'Actual category', count: 9 }] }), [{ id: 'mongo-cat', name: 'Actual category', count: 9 }]);
  } finally { global.fetch = original; }
});
test('unsupported/unknown/nextjs and invalid selection issue no request; no mutation route exposed', async () => {
  const original = global.fetch; let calls = 0;
  global.fetch = async () => { calls++; throw Error('must not fetch'); };
  try {
    for (const platform of [undefined, '', 'nextjs', 'unknown']) {
      assert.equal(r.articleSource(platform), null);
      await assert.rejects(r.readRemote('', '32', platform, 'posts', new AbortController().signal));
    }
    for (const ws of ['', '0', '../1']) assert.throws(() => r.remoteReadRequest('', ws, 'wordpress', 'posts'));
    for (const action of ['pull-articles', 'import', 'scan', 'test', 'publish', 'cms-write'])
      assert.throws(() => r.remoteReadRequest('', '32', 'cms_headless', action));
    assert.equal(calls, 0);
  } finally { global.fetch = original; }
});
test('unknown metrics, invalid payloads and unsafe metadata remain controlled', () => {
  for (const platform of ['cms_headless', 'matbao_news']) {
    const data = body(platform); data.posts[0].word_count = 0; data.posts[0].seo_score = 99;
    assert.equal(r.parseRemotePosts(data, platform).posts[0].word_count, null);
    assert.equal(r.parseRemotePosts(data, platform).posts[0].seo_score, null);
  }
  const wp = body('wordpress'); delete wp.posts[0].word_count; delete wp.posts[0].seo_score;
  assert.equal(r.parseRemotePosts(wp, 'wordpress').posts[0].word_count, null);
  assert.equal(r.parseRemotePosts(wp, 'wordpress').posts[0].seo_score, null);
  for (const value of [null, {}, { success: false }, { success: true, posts: [{}], total: 1, total_pages: 1 }])
    assert.throws(() => r.parseRemotePosts(value, 'wordpress'));
  for (const value of ['javascript:alert(1)', 'https://user:password@example.test/x', '//example.test', '<html>']) assert.equal(r.safeArticleUrl(value), '');
  assert.equal(r.safeArticleUrl('https://example.test/path'), 'https://example.test/path');
});
for (const status of [400, 403, 500]) test(`HTTP ${status}: correct platform static error, no raw body or WP fallback`, async () => {
  const original = global.fetch;
  global.fetch = async () => new Response('<html>private provider credentials</html>', { status });
  try {
    for (const platform of ['cms_headless', 'matbao_news', 'wordpress']) {
      try { await r.readRemote('', '32', platform, 'posts', new AbortController().signal); assert.fail(); }
      catch (error) {
        const message = r.remoteReadError(error, platform);
        assert.ok(message.includes(r.articleSource(platform).label));
        assert.ok(!message.includes('private')); assert.ok(!message.includes('<html>'));
        if (platform !== 'wordpress') assert.ok(!message.includes('WordPress'));
        if (status === 403) assert.ok(message.includes('quyền'));
        if (status === 400) assert.ok(message.includes('cấu hình'));
      }
    }
  } finally { global.fetch = original; }
});
for (const kind of ['posts', 'categories']) for (const late of ['success', 'error'])
  test(`${kind}: late workspace A ${late} cannot replace B via RequestChannel`, async () => {
    const original = global.fetch, channel = new RequestChannel(); let release, state;
    global.fetch = url => url.includes('/31/') ? new Promise(resolve => { release = resolve; }) : Promise.resolve(new Response(JSON.stringify(kind === 'posts' ? body('cms_headless') : { success: true, categories: [] })));
    async function load(ws) {
      const request = channel.begin(); state = { data: null, error: null, loading: true };
      try {
        const data = await r.readRemote('', ws, 'cms_headless', kind, request.signal);
        const parsed = kind === 'posts' ? r.parseRemotePosts(data, 'cms_headless') : r.parseRemoteCategories(data);
        if (request.current()) state.data = parsed;
      } catch (e) { if (request.current()) state.error = r.remoteReadError(e, 'cms_headless'); }
      finally { if (request.current()) state.loading = false; }
    }
    try {
      const a = load('31'); await load('32'); const before = structuredClone(state);
      release(late === 'error' ? new Response('private', { status: 500 }) : new Response(JSON.stringify(body('cms_headless'))));
      await a; assert.deepEqual(state, before);
    } finally { global.fetch = original; }
  });
for (const change of ['query', 'page', 'unmount']) test(`${change}: late read/error is discarded`, async () => {
  const original = global.fetch, channel = new RequestChannel(); let rejectA, state;
  global.fetch = (url, init) => url.includes('search=old') ? new Promise((_, reject) => { rejectA = reject; }) : Promise.resolve(new Response(JSON.stringify(body('cms_headless'))));
  async function load(page, query) {
    const request = channel.begin(); state = { posts: [], loading: true, error: null };
    try {
      const result = r.parseRemotePosts(await r.readRemote('', '32', 'cms_headless', 'posts', request.signal, page, query), 'cms_headless');
      if (request.current()) state.posts = result.posts;
    } catch (error) { if (request.current()) state.error = r.remoteReadError(error, 'cms_headless'); }
    finally { if (request.current()) state.loading = false; }
  }
  try {
    const old = load(1, 'old');
    if (change === 'unmount') channel.cancel(); else await load(change === 'page' ? 2 : 1, 'new');
    const before = structuredClone(state); rejectA(Error('late private failure')); await old;
    assert.deepEqual(state, before);
  } finally { global.fetch = original; }
});
test('invalid JSON and business failure use controlled platform error', async () => {
  const original = global.fetch;
  try {
    for (const payload of ['<html>private</html>', JSON.stringify({ success: false })]) {
      global.fetch = async () => new Response(payload);
      await assert.rejects(r.readRemote('', '32', 'cms_headless', 'posts', new AbortController().signal), error => {
        assert.ok(!r.remoteReadError(error, 'cms_headless').includes('private')); return true;
      });
    }
  } finally { global.fetch = original; }
});
test('page uses global member list/platform; view only uses guarded read adapter and resets on selection', () => {
  const page = fs.readFileSync(path.join(__dirname, '../src/app/article-manager/page.tsx'), 'utf8');
  const view = fs.readFileSync(path.join(__dirname, '../src/app/article-manager/components/WPPostsTab.tsx'), 'utf8');
  assert.ok(page.includes('s.activeWorkspaceId')); assert.ok(page.includes('activeWorkspace?.platform_type'));
  assert.ok(page.includes('workspaces.find(w => w.id === activeId)'));
  assert.ok(page.includes('key={`${wsId}:${activePlatform ?? "unknown"}`}'));
  assert.ok(!page.includes('|| "wordpress"')); assert.ok(!page.includes('|| "1"'));
  assert.ok(view.includes('request.current()')); assert.ok(view.includes('categoriesChannel.cancel()'));
  assert.ok(!view.includes('fetch('));
});
process.on('exit', () => fs.rmSync(build, { recursive: true, force: true }));
