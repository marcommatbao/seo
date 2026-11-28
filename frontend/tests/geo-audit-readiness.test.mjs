import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';
import { renderToStaticMarkup } from 'react-dom/server';

// Render the existing caller without importing app/auth/network dependencies.
const filename = fileURLToPath(new URL('../src/app/geo-monitor/page.tsx', import.meta.url));
const page = fs.readFileSync(filename, 'utf8');
const caller = page.slice(page.indexOf('interface GEOAuditResponse'), page.indexOf('//  TAB 4:'));
const source = `import React from 'react';
import { Search, Loader2, Brain, AlertCircle, CheckCircle2, X, Target, Wand2 } from 'lucide-react';
let values: unknown[];
function useState() { return [values.shift(), () => {}]; }
function useRouter() { return {}; }
const API_BASE = '';
const errorMessage = () => '';
${caller}
export function renderResult(result: unknown) {
  values = ['', false, null, result, false];
  return React.createElement(AnalysisTab);
}`;
const mod = new Module(filename);
mod.paths = createRequire(import.meta.url).resolve.paths('react');
mod._compile(ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
  jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
} }).outputText, filename);
const base = { status: 'available', source_status: 'observed', advice_status: 'available',
  readiness_score: 70, checklist: [], action_plan: [],
  url_details: { url: 'https://example.com', title: 'Example', h1_count: 1, schema_count: 0 } };
const render = result => renderToStaticMarkup(mod.exports.renderResult(result));
test('HTTP-200 partial advice failure displays notice instead of zero or actions', () => {
  const html = render({ ...base, status: 'partial', advice_status: 'unavailable',
    readiness_score: null, error: 'advice_unavailable', checklist: undefined });
  assert.match(html, /tư vấn AI chưa khả dụng/);
  assert.doesNotMatch(html, /Score \/ 100|Technical Checklist|Auto-Fix/);
});
test('HTTP-200 source failure is visible without raw error text', () => {
  const html = render({ ...base, status: 'unavailable', source_status: 'unavailable',
    advice_status: 'unavailable', readiness_score: null, error: 'source_unavailable' });
  assert.match(html, /Không thể thu thập trang/);
  assert.doesNotMatch(html, /Score \/ 100|source_unavailable/);
});
test('valid advisory zero and additive evidence preserve success rendering', () => {
  const html = render({ ...base, readiness_score: 0, landing_checks: [{ rule: 'title' }], findings: [] });
  assert.match(html, /Score \/ 100/);
  assert.match(html, />0<\/span>/);
  assert.doesNotMatch(html, /chưa khả dụng/);
});
