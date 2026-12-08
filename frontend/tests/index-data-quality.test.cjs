const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const build = fs.mkdtempSync('/tmp/index-data-quality-');
execFileSync(path.join(__dirname, '../node_modules/.bin/tsc'), ['--target', 'es2020', '--module', 'commonjs', '--skipLibCheck', '--outDir', build, 'src/lib/indexDataQuality.ts'], { cwd: path.join(__dirname, '..') });
const q = require(path.join(build, 'indexDataQuality.js'));
test('unknown and old aggregate zero/positive never become Google measurements', () => {
 for (const data of [{}, { index_rate: 0 }, { index_rate: 80 }, { measured_google_index_rate: null, google_checked_urls: 0 }, { measured_google_index_rate: 0, google_checked_urls: 0 }, { measured_google_index_rate: '0', google_checked_urls: 10 }, { measured_google_index_rate: NaN, google_checked_urls: 2 }])
 assert.equal(q.rateLabel(data), 'Chưa đủ dữ liệu');
});
test('real Google zero and positive remain actual rates', () => {
 assert.equal(q.rateLabel({ measured_google_index_rate: 0, google_checked_urls: 35 }), '0%');
 assert.equal(q.rateLabel({ measured_google_index_rate: 25, google_checked_urls: 4 }), '25%');
});
const report = { source_origin: 'https://matbao.in', found: 500, accepted: 0, rejected: 500, sitemaps_found: 0, sitemaps_accepted: 0, sitemaps_rejected: 0, reason_counts: { internal_host: 500 }, examples: [{ reason: 'internal_host', url: 'http://localhost:3002/articles/a' }] };
test('safe report parsed and exact root origin included in CMS handoff', () => {
 assert.deepEqual(q.parseSourceQuality(report), report);
 assert.match(q.sourceHandoff(report), /Cần sửa sitemap nguồn tại https:\/\/matbao.in\./);
 assert.equal(q.parseSourceQuality({ ...report, found: 1 }), null);
 for (const url of ['http://u:secret@localhost/a', 'http://localhost/a?token=x', 'http://localhost/a#secret'])
 assert.equal(q.parseSourceQuality({ ...report, examples: [{ reason: 'internal_host', url }] }), null);
 assert.equal(q.parseSourceQuality({ ...report, source_origin: 'https://matbao.in/path' }), null);
});
test('actual Index page uses measured helper and explicit source error report', () => {
 const source = fs.readFileSync(path.join(__dirname, '../src/app/index-manager/page.tsx'), 'utf8');
 assert.match(source, /value: rateLabel\(data\)/);
 assert.match(source, /data.detail\?\.code === "source_invalid"/);
 assert.match(source, /parseSourceQuality\(data.detail\?\.report/);
 assert.match(source, /sourceHandoff\(sourceQuality\)/);
 assert.doesNotMatch(source, /value: `\$\{data.index_rate\}%`/);
});
test('hybrid transport failure and crawler are unknown; NEUTRAL counts as verified', () => {
 assert.equal(q.rateLabel(q.googleRowsMeasurement([{ status: 'error', check_method: 'gsc_api', verdict: 'PASS' }, { status: 'indexed', check_method: 'crawler' }])), 'Chưa đủ dữ liệu');
 assert.equal(q.rateLabel(q.googleRowsMeasurement([{ status: 'indexed', check_method: 'gsc_api', verdict: 'PASS' }, { status: 'excluded', check_method: 'gsc_api', verdict: 'NEUTRAL' }])), '50%');
});

test('legacy crawler errors take precedence over stored method', () => {
 assert.equal(q.rowProvenance({ status: 'error', check_method: 'crawler' }), 'error');
});
test('GSC errors never imply Google verification even with PASS', () => {
 assert.equal(q.rowProvenance({ status: 'error', check_method: 'gsc_api', verdict: 'PASS' }), 'error');
});
test('pending, null and missing provenance remain unknown', () => {
 for (const row of [{ status: 'pending', check_method: 'crawler' }, { status: null, check_method: 'crawler' }, { status: 'indexed', check_method: null }, { status: 'pending', check_method: 'gsc_api', verdict: 'PASS' }, { status: 'indexed', check_method: 'gsc_api', verdict: null }])
 assert.equal(q.rowProvenance(row), 'unknown');
});
test('successful crawler and valid Google measurements retain their source', () => {
 for (const status of ['indexed', 'not_indexed', 'excluded', 'soft_404'])
 assert.equal(q.rowProvenance({ status, check_method: 'crawler' }), 'crawler');
 assert.equal(q.rowProvenance({ status: 'excluded', check_method: 'gsc_api', verdict: 'NEUTRAL' }), 'google_verified');
});
test('actual persisted and hybrid rows use safe classification and stored-results heading', () => {
 const source = fs.readFileSync(path.join(__dirname, '../src/app/index-manager/page.tsx'), 'utf8');
 assert.match(source, /const method = rowMethodBadge\(r\)/);
 assert.match(source, /const mc = rowMethodBadge\(r\)/);
 assert.match(source, /const provenance = rowProvenance\(row\)/);
 assert.match(source, /label: "Lỗi kiểm tra"/);
 assert.match(source, /Kết quả kiểm tra đã lưu/);
 assert.match(source, /data.method_breakdown.errors/);
});

test('Search signal never enters Google denominator and uses a precise display label', () => {
 const row = { status: 'indexed', check_method: 'google_search', confidence: 95 };
 assert.equal(q.googleRowsMeasurement([row]).google_checked_urls, 0);
 assert.equal(q.hybridStatusLabel(row), 'Tìm thấy trong Google Search');
 assert.equal(q.hybridStatusLabel({ status: 'indexed' }), 'Chưa xác minh');
 const source = fs.readFileSync(path.join(__dirname, '../src/app/index-manager/page.tsx'), 'utf8');
 assert.doesNotMatch(source, /\{conf\}%/);
 assert.match(source, /workspace_id: workspaceId/);
 assert.match(source, /googleRowsMeasurement\(hybridResults\).google_indexed_urls/);
 assert.match(source, /gscDiagnosticLabel\(r.diagnostics\?\.gsc_api\)/);
});
test('controlled GSC diagnostic remains actionable without fabricated root cause', () => {
 assert.match(q.gscDiagnosticLabel({ attempt_status: 'error', reason_code: 'quota', http_status: 429 }), /Hết hạn mức GSC.*429/);
 assert.match(q.gscDiagnosticLabel(), /Chưa có chẩn đoán/);
 assert.match(q.gscDiagnosticLabel({ attempt_status: 'unavailable', reason_code: 'unknown' }), /Chưa xác định/);
});
