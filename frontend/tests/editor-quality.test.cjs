const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const ts = require('typescript');
const build = fs.mkdtempSync(path.join(os.tmpdir(), 'editor-quality-'));
fs.mkdirSync(path.join(build, 'components'));
fs.symlinkSync(path.resolve(__dirname, '../node_modules'), path.join(build, 'node_modules'));
fs.writeFileSync(path.join(build, 'ContentEngine.module.css'), 'module.exports = {};');
const base = path.resolve(__dirname, '../src/app/content-engine');
const source = name => fs.readFileSync(path.join(base, name), 'utf8');
for (const name of ['editorQuality.ts', 'QualityScoreWidget.tsx', 'SEOSidebar.tsx', 'SupplementalEditorTools.tsx']) {
 fs.writeFileSync(path.join(build, 'components', name.replace(/\.tsx?$/, '.js')), ts.transpileModule(source(`components/${name}`), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true } }).outputText);
}
const { verifiedBenchmark, scorePayload } = require(path.join(build, 'components/editorQuality.js'));
const { SerpScorePanel, default: Sidebar } = require(path.join(build, 'components/SEOSidebar.js'));
const Quality = require(path.join(build, 'components/QualityScoreWidget.js')).default;
const React = require('react');
const { renderToStaticMarkup: render } = require('react-dom/server');
process.on('exit', () => fs.rmSync(build, { recursive: true, force: true }));
const observed = { avg_word_count: 1700, provenance: { status: 'observed', source: 'provider+page_scrape', successpages: 2, fetched_at: '2026-12-10T12:00:00Z' } };
test('legacy average and unavailable evidence never become measured benchmark', () => {
 for (const data of [null, {}, { avg_word_count: 1500 }, { ...observed, provenance: { ...observed.provenance, successpages: 0 } }, { ...observed, provenance: { ...observed.provenance, status: 'unavailable' } }, { ...observed, avg_word_count: null }]) assert.equal(verifiedBenchmark(data), null);
 assert.equal(verifiedBenchmark(observed).average, 1700);
 assert.equal(verifiedBenchmark({ ...observed, avg_word_count: 0 }).average, 0);
 assert.equal(verifiedBenchmark({ ...observed, provenance: { ...observed.provenance, status: 'partial' } }).pages, 2);
});
test('real article metadata forwarded independently of body H1 and brief title', () => {
 const payload = scorePayload('<h2>Body fragment</h2>', 'keyword', 'uuid', { title: 'Actual', meta_title: 'Actual SEO title', meta_description: 'Actual description' });
 assert.equal(payload.meta_title, 'Actual SEO title'); assert.equal(payload.title, 'Actual'); assert.equal(payload.html, '<h2>Body fragment</h2>');
 assert.equal(scorePayload('body', 'kw', 'new-draft').article_id, null);
 assert.equal(scorePayload('body', 'kw').language, 'vi');
 assert.equal(scorePayload('body', 'kw', undefined, undefined, 'en').language, 'en');
 const page = source('page.tsx'); const editor = source('components/ContentEditor.tsx');
 assert.match(page, /meta_title: article.meta_title/); assert.match(page, /articleMetadata=\{articleMetadata\}/); assert.match(editor, /articleMetadata=\{articleMetadata\}/);
});
test('mock sidebar and SERP panel render unavailable without fabricated numbers or origin claims', () => {
 const editor = { getText: () => 'Bài viết thủ công.', getHTML: () => '<h2>Bài viết</h2><p>Bài viết thủ công.</p>', state: { doc: {} } };
 const markup = render(React.createElement(Sidebar, { editor, primaryKeyword: 'bài viết', targetWordCount: 1200, wordCount: 4, initialNLPScore: { serp_benchmark: { avg_word_count: 1500 } } }));
 assert.match(markup, /Kiểm tra cấu trúc bài/); assert.match(markup, /Điền tiêu đề bài viết/); assert.doesNotMatch(markup, /Dễ đọc|đọc dễ|Flesch/); assert.doesNotMatch(markup, /1500|1,500|1.500|AI prob|Humanize|khách hàng của chúng tôi/);
 const panel = render(React.createElement(SerpScorePanel, { serpScore: { serp_benchmark: { avg_word_count: 1500 } }, serpLoading: false, onRefresh() {} }));
 assert.match(panel, /Chưa có benchmark đã xác minh/); assert.doesNotMatch(panel, /1500|1,500|64/);
 assert.match(render(React.createElement(Quality, { text: '' })), /Chưa có nội dung/);
});
test('partial, error and measured zero states remain explicit', () => {
 const panel = render(React.createElement(SerpScorePanel, { serpScore: { serp_benchmark: { ...observed, provenance: { ...observed.provenance, status: 'partial' }, competitor_benchmark: [{ title: 'Measured empty', url: 'https://example.com', word_count: 0, measurement_status: 'observed' }, { title: 'Unknown', url: 'https://example.org', word_count: null, measurement_status: 'unavailable' }] } }, serpLoading: false, error: 'HTTP 503', onRefresh() {} }));
 assert.match(panel, /Dữ liệu một phần/); assert.match(panel, /HTTP 503/); assert.match(panel, /Đang giữ kết quả cũ/); assert.match(panel, /<td>0<\/td>/); assert.match(panel, /<td>Chưa đo<\/td>/);
});
test('explicit refresh only; accessible native dialog and workspace panels', () => {
 const sidebar = source('components/SEOSidebar.tsx'); const css = source('ContentEngine.module.css');
 assert.doesNotMatch(sidebar, /autoCheckRef|serpTimerRef|setTimeout\(.*onRefresh/s);
 assert.match(sidebar, /signal: controller.signal/); assert.match(sidebar, /requestRef.current\?\.abort/); assert.match(sidebar, /if \(!controller.signal.aborted\) setSerpScore/);
 assert.match(sidebar, /showModal\(\)/); assert.match(sidebar, /onCancel=\{close\}/); assert.match(sidebar, /triggerRef.current\?\.focus\(\)/);
 assert.match(css, /@container content-engine \(max-width: 900px\)/); assert.match(css, /width: min\(900px, calc\(100vw - 32px\)\)/);
 assert.doesNotMatch(source('components/QualityScoreWidget.tsx'), /fetch\(|ai_prob|plagiarism_score|humanize/i);
});

test('scoring drops base64 image bytes but retains image count and alt without mutating body', () => {
 const body = '<h2>DNS</h2><img src="data:image/png;base64,' + 'A'.repeat(600000) + '" alt="DNS hướng dẫn"><p>Content</p>';
 const result = scorePayload(body, 'DNS');
 assert.ok(result.html.length < 200);
 assert.match(result.html, /<img src="embedded-image" alt="DNS hướng dẫn">/);
 assert.ok(body.includes('data:image/png;base64,'));
});

test('dashboard uses actual text counts, actionable warnings, no fake density for absent keyword', () => {
 const editor = { getText: () => 'one two three', getHTML: () => '<p>' + 'word '.repeat(101) + '</p><img src="a">' };
 const markup = render(React.createElement(Sidebar, {editor, primaryKeyword:'', targetWordCount:1000, wordCount:999}));
 assert.match(markup, /<strong>3<\/strong>/); assert.doesNotMatch(markup, /999/);
 assert.match(markup, /<strong>—<\/strong>/); assert.match(markup, /Rà 1 ảnh/); assert.match(markup, /Rà 1 đoạn/);
 assert.equal((markup.match(/aria-pressed=/g)||[]).length, 7);
 const quality = render(React.createElement(Quality, {text:'word '.repeat(31)+'. Short.'}));
 assert.match(quality, /1 câu trên 30/); assert.doesNotMatch(quality, /AI.*%|Flesch/);
});
