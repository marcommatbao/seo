const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const ts = require('typescript');
const build = fs.mkdtempSync(path.join(os.tmpdir(), 'authoring-test-'));
const source = fs.readFileSync(path.join(__dirname, '../src/lib/authoringWorkflow.ts'), 'utf8');
fs.writeFileSync(path.join(build, 'authoringWorkflow.js'), ts.transpileModule(source, {compilerOptions:{module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2020}}).outputText);
const { loadAuthoring, readAuthoringStream } = require(path.join(build, 'authoringWorkflow.js'));
process.on('exit', () => fs.rmSync(build, {recursive:true,force:true}));
const uuid = 'd7da0000-1234-4321-9876-123456789abc';
test('planner route reads item first and loads linked UUID without POST', async () => {
 const original = global.fetch; const calls = [];
 global.fetch = async (url, init) => { calls.push(url); assert.equal(init.method, undefined); return Response.json(calls.length === 1 ? { workspace_id: 2, article_id: uuid } : { article_id: uuid, html_content: '<p>Saved draft</p>' }); };
 try { const data = await loadAuthoring('', '2', '1', null, new AbortController().signal); assert.equal(data.article.article_id, uuid); assert.match(calls[1], new RegExp(uuid)); } finally { global.fetch = original; }
});
test('manual saved brief hydrates via GET without generation', async () => {
 const original = global.fetch; let count = 0;
 global.fetch = async (_, init) => { assert.equal(init.method, undefined); return Response.json(++count === 1 ? {workspace_id: 2, title: 'Manual'} : {title:'Keep', outline:['Manual section', {heading:'Second', note:'Keep note'}]}); };
 try { const data = await loadAuthoring('', '2', '1', null, new AbortController().signal); assert.equal(data.brief.title_suggestions[0], 'Keep'); assert.equal(data.brief.outline[0], 'Manual section'); assert.equal(count, 2); } finally { global.fetch = original; }
});
test('workspace mismatch fails before linked article read', async () => {
 const original = global.fetch; let count = 0;
 global.fetch = async () => { count++; return Response.json({workspace_id: 3, article_id: uuid}); };
 try { await assert.rejects(loadAuthoring('', '2', '1', null, new AbortController().signal), /workspace/); assert.equal(count, 1); } finally { global.fetch = original; }
});
const response = chunks => new Response(new ReadableStream({start(c) { chunks.forEach(x => c.enqueue(new TextEncoder().encode(x))); c.close(); }}));
test('SSE split chunks, CRLF and final frame without newline', async () => {
 const events = []; await readAuthoringStream(response(['data: {"event":"chu', 'nk","text":"hi"}\r\n\r\n', 'data:{"event":"complete","brief":{"title":"Keep"}}']), new AbortController(), e => events.push(e)); assert.equal(events.length, 2); assert.equal(events[1].brief.title, 'Keep');
});
test('SSE EOF without terminal and explicit errors fail', async () => {
 await assert.rejects(readAuthoringStream(response(['data: {"event":"chunk","text":"partial"}\n\n']), new AbortController(), () => {}), /kết thúc/);
 await assert.rejects(readAuthoringStream(response(['data:{"event":"error","message":"failed"}']), new AbortController(), () => {}), /failed/);
});
for (const [label, deadline, idle] of [['deadline', 10, 1000], ['idle',1000,10]]) test(`SSE ${label} bounds stalled read`, async () => {
 const stream = new Response(new ReadableStream({start() {}}));
 await assert.rejects(readAuthoringStream(stream, new AbortController(), () => {}, deadline, idle), /dừng chờ/);
});
