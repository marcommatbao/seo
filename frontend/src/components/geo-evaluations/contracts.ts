import { wording as w } from './wording';
export type Observation = { prompt: string; platform: string; model: string | null; location_code?: number | null; language_code?: string | null; observation_provenance?: string | null; checked_at: string | null; observed_at: string | null; is_mentioned: boolean | null; is_cited: boolean | null; has_ai_overview: boolean | null; snippet: string; citation_url: string | null; source_references?: {url: string; domain: string | null}[] | null };
export type Batch = { source_id: string; source: string; workspace_id: number; brand_name: string; domain: string | null; scan_date: string | null; expected_platforms: string[]; observations: Observation[] };
export type Metric = { positive: number; measured: number; unknown: number; rate: number | null };
export type Summary = { platform: string; expected: number; records: number; dimensions: Record<string, Metric> };
export type Report = { id: string; name: string; created_at: string; workspace_ids: number[]; batches: Batch[]; summary: Summary[] };
export type History = Omit<Report, 'batches'>;
export function parseImport(text: string): unknown {
  if (new TextEncoder().encode(text).length > 2_000_000) throw new Error('size');
  const value = JSON.parse(text);
  if (!value || typeof value.name !== 'string' || !Array.isArray(value.batches) || !value.batches.length) throw new Error('format');
  return value;
}
export function safeURL(value: string | null): string | undefined {
  if (!value) return undefined;
  try { const u = new URL(value); return ['http:', 'https:'].includes(u.protocol) && !u.username && !u.password ? u.href : undefined; } catch { return undefined; }
}
export function observationLabel(value: boolean | null | undefined): string { return value === true ? w.yes : value === false ? w.no : w.unknown; }
export function metricLabel(m: Metric): string { return `${m.positive}/${m.measured} (${m.rate === null ? w.unmeasured : `${m.rate}%`}); ${w.unknown.toLocaleLowerCase('vi')}: ${m.unknown}`; }
export function filterRows(report: Report, workspace: string, platform: string, query: string) {
  return report.batches.flatMap(b => b.observations.map(r => ({ ...r, workspace_id: b.workspace_id, source: b.source, source_id: b.source_id })))
    .filter(r => (!workspace || String(r.workspace_id) === workspace) && (!platform || r.platform === platform) && r.prompt.toLocaleLowerCase('vi').includes(query.trim().toLocaleLowerCase('vi')));
}
export function comparable(a: Report, b: Report): boolean {
  const cohort = (r: Report) => JSON.stringify(r.batches.flatMap(batch => batch.observations.map(o =>
    [batch.workspace_id, batch.brand_name, batch.domain, o.prompt, o.platform, o.model, o.location_code ?? null, o.language_code ?? null, o.observation_provenance ?? null, ...['is_mentioned', 'is_cited', 'has_ai_overview'].map(k => typeof o[k as keyof Observation] === 'boolean')])).map(v => JSON.stringify(v)).sort());
  const expected = (r: Report) => JSON.stringify(r.summary.map(s => [s.platform, s.expected]).sort());
  return cohort(a) === cohort(b) && expected(a) === expected(b);
}

export function filteredSummary(report: Report, workspace: string, platform: string): Summary[] {
  const batches = report.batches.filter(b => !workspace || String(b.workspace_id) === workspace);
  return report.summary.filter(s => !platform || s.platform === platform).map(s => {
    const observations = batches.flatMap(b => b.observations.filter(r => r.platform === s.platform));
    const expected = batches.filter(b => b.expected_platforms.includes(s.platform)).reduce((n, b) => n + new Set(b.observations.map(r => r.prompt)).size, 0);
    const dimensions: Record<string, Metric> = {};
    for (const key of ['is_mentioned', 'is_cited', 'has_ai_overview'] as const) {
      const values = observations.map(o => o[key]).filter((v): v is boolean => typeof v === 'boolean');
      const positive = values.filter(Boolean).length;
      dimensions[key] = {positive, measured: values.length, unknown: expected - values.length, rate: values.length ? Math.round(positive / values.length * 10000) / 100 : null};
    }
    return {platform: s.platform, expected, records: observations.length, dimensions};
  });
}
