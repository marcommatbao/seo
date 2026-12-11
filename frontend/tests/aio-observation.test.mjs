import { test } from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import Module from 'node:module';
// Load only the pure helper using the installed compiler; no app/runtime imports.
const filename = fileURLToPath(new URL('../src/lib/aio-observation.ts', import.meta.url));
const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const mod = new Module(filename);
mod._compile(compiled, filename);
const { aioCounts, aioText, featureEligible, signal, observationNote } = mod.exports;
const observed = { platform: 'ai_overview', measurement_status: 'observed', has_ai_overview: true };

test('counts only measured feature booleans, preserving unknown and errors', () => {
  assert.deepEqual(aioCounts([observed, { ...observed, has_ai_overview: false },
    { has_ai_overview: null }, { ...observed, feature_denominator_eligible: false },
    { measurement_status: 'unavailable', error_reason: 'provider_request_failed' }]),
  { present: 1, measured: 2, unknown: 2, error: 1 });
  assert.equal(aioCounts(Array(15).fill({ has_ai_overview: null })).measured, 0);
});
test('legacy booleans do not become observed feature evidence', () => {
  assert.equal(featureEligible({ has_ai_overview: false }), false);
  assert.equal(signal({ platform: 'ai_overview', is_cited: false }, false), aioText.unknown);
});
test('nullable signals distinguish absence, unknown, unavailable and provider errors', () => {
  assert.equal(signal(observed, false), aioText.no);
  assert.equal(signal(observed, null), aioText.unknown);
  assert.equal(signal({ ...observed, measurement_status: 'unavailable' }, null), aioText.unavailable);
  assert.equal(signal({ platform: 'ai_overview', error_reason: 'quota_exhausted' }, null), aioText.error);
});
test('citation and mention remain independent of feature presence', () => {
  assert.equal(signal(observed, true), aioText.yes);
  assert.equal(signal(observed, null), aioText.unknown);
});
test('verification flag does not invent historical API or consumer provenance', () => {
  assert.match(observationNote({ platform: 'openai', real_call_verified: true }), /Chưa xác định nguồn ghi nhận/);
  assert.match(observationNote({ observation_provenance: 'dataforseo_serp_cache/v1' }), /DataForSEO \(cache\)/);
});
test('notes suppress raw errors and invalid timestamps', () => {
  const note = observationNote({ observed_at: 'bad-time', error_reason: 'private-provider-payload' });
  assert.ok(!note.includes('private-provider-payload'));
  assert.ok(note.includes(aioText.noTime));
});

test('fresh Gemini and SerpAPI notes retain timestamps without inventing age or status', () => {
  for (const row of [
    { platform: 'gemini', measurement_status: 'observed', is_mentioned: true },
    { ...observed, observation_provenance: 'serpapi_serp_cache/v1' },
  ]) {
    const input = { ...row, observed_at: '2026-12-11T02:03:04Z' };
    const before = structuredClone(input);
    const note = observationNote(input);
    assert.ok(note.includes('2026-12-11T02:03:04.000Z'));
    assert.ok(!note.includes(aioText.legacy));
    assert.ok(note.includes(row.platform === 'gemini' ? aioText.provenanceUnknown : aioText.serpapi));
    assert.equal(signal(input, true), aioText.yes);
    assert.deepEqual(input, before);
  }
});
test('genuine legacy rows remain unverified without inferring age from absent provenance', () => {
  const legacy = { platform: 'ai_overview', has_ai_overview: true, is_cited: false };
  assert.equal(signal(legacy, false), aioText.unknown);
  assert.equal(featureEligible(legacy), false);
  assert.ok(observationNote(legacy).includes(aioText.provenanceUnknown));
  assert.ok(observationNote(legacy).includes(aioText.noTime));
  assert.ok(!observationNote(legacy).includes(aioText.legacy));
  assert.ok(observationNote({ observation_provenance: 'future-provider/private' }).includes(aioText.provenanceUnknown));
});
