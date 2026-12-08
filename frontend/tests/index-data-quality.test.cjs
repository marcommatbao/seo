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
