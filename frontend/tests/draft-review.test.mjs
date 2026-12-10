import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import ts from 'typescript';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const require = createRequire(import.meta.url);
function compile(file, overrides = {}) {
  const mod = new Module(file); mod.paths = require.resolve.paths('react');
  mod.require = id => id in overrides ? overrides[id] : require(id);
  mod._compile(ts.transpileModule(fs.readFileSync(new URL(file, import.meta.url), 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
  } }).outputText, file); return mod.exports;
}
const { apiFetch } = compile('../src/lib/apiFetch.ts');
const api = compile('../src/components/draft-review/api.ts', { '../../lib/apiFetch': { apiFetch } });
const hash = 'a'.repeat(64);
const input = { decision: 'needs_changes', human_confirmed: true, reason: 'Kiểm tra lại', checklist: Object.fromEntries(Object.keys(api.checks).map(k => [k, false])), public_sources: [{ url: 'https://matbao.net/hosting', last_checked: '2026-12-01' }] };
const review = { ...input, id: 1, article_id: 'd7da678d-53ef-4ae6-a0e5-ec341c3c226a', content_hash: hash, actor_id: 5, source_version: 1, created_at: '2026-12-01' };
const result = (status = 'none') => ({ item_id: 4, workspace_id: 2, article_id: 'd7da678d-53ef-4ae6-a0e5-ec341c3c226a', current_hash: hash, hash_algorithm: 'sha256-json-v1', current_source_version: 1, review_status: status, internal_only: true, grants_publish_permission: false, pilot_ready: false, latest_review: status === 'none' ? null : { ...review, content_hash: status === 'stale' ? 'b'.repeat(64) : hash }, history: status === 'none' ? [] : [{ ...review, content_hash: status === 'stale' ? 'b'.repeat(64) : hash }] });
const respond = data => ({ ok: true, json: async () => data });
test('GET none/valid/stale never auto POSTs', async () => {
  for (const status of ['none', 'valid', 'stale']) {
    const calls = []; globalThis.fetch = async (url, init) => { calls.push([url, init]); return respond(result(status)); };
    assert.equal((await api.draftReviewApi(2, 4, new AbortController().signal).read()).review_status, status);
    assert.equal(calls.length, 1); assert.equal(calls[0][1].method, undefined);
    assert.match(calls[0][0], /items\/4\/review-state\?workspace_id=2$/);
  }
});
test('save sends expected hash and explicit human body then GET readback', async () => {
  const calls = []; globalThis.fetch = async (url, init) => { calls.push([url, init]); return respond(result('valid')); };
  await api.draftReviewApi(2, 4, new AbortController().signal).save(input, hash);
  assert.equal(calls.length, 2); assert.equal(calls[0][1].method, 'POST');
  assert.match(calls[0][0], /items\/4\/review\?workspace_id=2$/);
  assert.deepEqual(JSON.parse(calls[0][1].body), { ...input, expected_hash: hash });
  assert.equal(calls[1][1].method, undefined);
});
test('unlinked GET 409, POST conflict, denied and invalid are distinct', async () => {
  for (const [status, write, expected] of [[409, false, 'draftRequired'], [409, true, 'conflict'], [403, false, 'denied'], [422, true, 'invalid']]) {
    globalThis.fetch = async () => ({ ok: false, status, json: async () => ({}) });
    const client = api.draftReviewApi(2, 4, new AbortController().signal);
    await assert.rejects(write ? client.save(input, hash) : client.read(), new RegExp(expected));
  }
});
test('wrong scope, publish grant, changed revision and divergent readback fail closed', async () => {
  for (const responses of [
    [{ ...result(), workspace_id: 1 }], [{ ...result(), item_id: 9 }], [{ ...result(), grants_publish_permission: true }],
    [{ ...result('valid'), current_hash: 'b'.repeat(64) }, result('valid')],
    [result('valid'), { ...result('valid'), history: [] }],
  ]) {
    let n = 0; globalThis.fetch = async () => respond(responses[n++]);
    await assert.rejects(api.draftReviewApi(2, 4, new AbortController().signal).save(input, hash), /unconfirmed/);
  }
});
test('scope abort prevents requests, late write acceptance and late readback', async () => {
  for (const abortAt of [0, 1, 2]) {
    const c = new AbortController(); let calls = 0; if (abortAt === 0) c.abort();
    globalThis.fetch = async () => { calls++; if (calls === abortAt) c.abort(); return respond(result('valid')); };
    await assert.rejects(api.draftReviewApi(2, 4, c.signal).save(input, hash), /aborted/);
    assert.equal(calls, abortAt);
  }
});
let values = [];
const { default: Panel, messages } = compile('../src/components/draft-review/DraftReviewPanel.tsx', {
  react: { ...React, useState: () => [values.shift(), () => {}], useRef: () => ({ current: null }), useEffect: () => {}, useCallback: fn => fn },
  './api': api, '../../app/content-planner/ContentPlanner.module.css': { default: { evidence: 'evidence' } },
});
function render(state, record = null) {
  values = [record, state, input.checklist, input.public_sources, '', 'needs_changes', false];
  return renderToStaticMarkup(React.createElement(Panel, { workspace: 2, item: 4 }));
}
test('unlinked/conflict/denied states explain next action and block editing', () => {
  for (const state of ['draftRequired', 'conflict', 'denied', 'unconfirmed', 'error']) {
    const html = render(state); assert.ok(html.includes(messages[state])); assert.ok(!html.includes('<textarea'));
  }
});
test('none/valid/stale show history, revision, editor route and unchecked human form', () => {
  for (const status of ['none', 'valid', 'stale']) {
    const html = render('ready', result(status));
    assert.ok(html.includes(hash)); assert.ok(html.includes('/content-engine?id=d7da678d-53ef-4ae6-a0e5-ec341c3c226a'));
    assert.ok(html.includes('không cấp quyền xuất bản')); assert.ok(html.includes('Lịch sử duyệt'));
    assert.ok(html.includes('Ngày kiểm tra gần nhất')); assert.ok(!html.includes('checked=""'));
    assert.match(html, /disabled=""[^>]*>Lưu kết quả/);
    assert.ok(html.includes({none:'Chưa duyệt',valid:'còn hiệu lực',stale:'cần duyệt lại'}[status]));
    if (status === 'stale') assert.ok(html.includes('Bản đã cũ'));
    if (status === 'valid') assert.ok(html.includes('Đúng bản hiện tại'));
  }
});
test('modal preserves CRLF and panel aborts keyed workspace:item scope', () => {
  const modal = fs.readFileSync(new URL('../src/app/content-planner/components/ContentItemModal.tsx', import.meta.url), 'utf8');
  assert.ok(!modal.replaceAll('\r\n', '').includes('\n'));
  assert.ok(modal.includes('<DraftReviewPanel workspace={Number(workspaceId)} item={Number(item!.id)} />'));
  const source = fs.readFileSync(new URL('../src/components/draft-review/DraftReviewPanel.tsx', import.meta.url), 'utf8');
  assert.ok(source.includes('key={`${props.workspace}:${props.item}`}')); assert.ok(source.includes('return () => active.abort()'));
});
test('panel save handler requires human confirmation and passes current hash without impersonation', async () => {
  let calls = [];
  let hookValues = [];
  const signal = new AbortController().signal;
  const InteractivePanel = compile('../src/components/draft-review/DraftReviewPanel.tsx', {
    react: { ...React, useState: () => [hookValues.shift(), () => {}], useRef: () => ({ current: { signal } }), useEffect: () => {} },
    './api': { ...api, draftReviewApi: () => ({ save: async (...args) => { calls.push(args); return result('valid'); } }) },
    '../../app/content-planner/ContentPlanner.module.css': { default: { evidence: 'evidence' } },
  }).default;
  function flatten(element) {
    if (!element || typeof element !== 'object') return [];
    return [element, ...React.Children.toArray(element.props?.children).flatMap(flatten)];
  }
  for (const confirmed of [false, true]) {
    hookValues = [result(), 'ready', input.checklist, input.public_sources, input.reason, 'needs_changes', confirmed];
    const scoped = InteractivePanel({ workspace: 2, item: 4 });
    const tree = scoped.type(scoped.props);
    const button = flatten(tree).find(e => e.type === 'button' && e.props.children === 'Lưu kết quả duyệt nội bộ');
    assert.equal(calls.length, 0); // Rendering never writes.
    button.props.onClick();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(calls.length, confirmed ? 1 : 0);
  }
  assert.deepEqual(calls[0], [input, hash]);
  assert.equal('actor_id' in calls[0][0], false);
});
