'use client';
import { useEffect, useMemo, useState } from 'react';
import { FileText } from 'lucide-react';
import { evaluationApi } from './api';
import { comparable, filterRows, filteredSummary, metricLabel, observationLabel, parseImport, safeURL, type History, type Report, type Summary } from './contracts';
import { wording as w } from './wording';

function SummaryTable({ rows }: { rows: Summary[] }) {
  return <div className="overflow-x-auto"><table className="w-full text-left text-sm"><caption className="text-left py-2">{w.summaryCaption}</caption><thead><tr>{w.columns.map(x => <th className="p-2" key={x}>{x}</th>)}</tr></thead><tbody>{rows.map(s => <tr key={s.platform} className="border-t border-gray-800"><th className="p-2">{s.platform}</th><td className="p-2">{s.records}/{s.expected}</td>{['is_mentioned', 'is_cited', 'has_ai_overview'].map(k => <td className="p-2" key={k}>{k === 'has_ai_overview' && s.platform !== 'ai_overview' ? w.notApplicable : metricLabel(s.dimensions[k])}</td>)}</tr>)}</tbody></table></div>;
}

export function EvaluationReports({ workspaceId }: { workspaceId: number }) {
  const [controller, setController] = useState<AbortController | null>(null);
  useEffect(() => {
    const current = new AbortController();
    // Defer the session until the effect survives Strict Mode cleanup.
    queueMicrotask(() => { if (!current.signal.aborted) setController(current); });
    return () => current.abort();
  }, [workspaceId]);
  return controller && !controller.signal.aborted ? <ReportSession key={workspaceId} workspaceId={workspaceId} controller={controller} /> : <p>{w.loading}</p>;
}

function ReportSession({ workspaceId, controller }: { workspaceId: number; controller: AbortController }) {
  const api = useMemo(() => evaluationApi(workspaceId, controller.signal), [workspaceId, controller]);
  const [history, setHistory] = useState<History[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [prior, setPrior] = useState<Report | null>(null);
  const [sources, setSources] = useState<Awaited<ReturnType<typeof api.sources>>>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [name, setName] = useState('');
  const [payload, setPayload] = useState<unknown>(null);
  const [preview, setPreview] = useState<Awaited<ReturnType<typeof api.preview>> | null>(null);
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState('');
  const [query, setQuery] = useState('');
  const [workspace, setWorkspace] = useState('');
  const [platform, setPlatform] = useState('');
  useEffect(() => {
    Promise.all([api.list(), api.sources()]).then(([h, s]) => { if (!controller.signal.aborted) { setHistory(h); setSources(s); } })
      .catch(() => { if (!controller.signal.aborted) setMessage(w.error); }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
  }, [api, controller]);
  async function run(action: () => Promise<void>) {
    setBusy(true); setMessage('');
    try { await action(); } catch { if (!controller.signal.aborted) setMessage(w.error); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  const rows = report ? filterRows(report, workspace, platform, query) : [];
  const inputClass = 'bg-[#111316] border border-gray-700 rounded-lg p-2 text-sm max-w-full';
  const buttonClass = 'border border-purple-500/40 rounded-lg px-3 py-2 text-sm disabled:opacity-40';
  return <section className="bg-[#1A1D21] border border-gray-800 rounded-xl p-4 space-y-4 text-gray-200" aria-label={w.title}>
    <h2 className="flex items-center gap-2"><FileText size={18} />{w.title}</h2><p className="text-sm text-gray-400">{w.note}</p>
    <p role="status" aria-live="polite">{busy ? w.loading : message}</p>
    <label className="block">{w.history} <select className={inputClass + ' ml-2'} disabled={busy} value={report?.id || ''} onChange={e => { const id = e.target.value; setPrior(null); setWorkspace(''); setPlatform(''); if (!id) { setReport(null); return; } void run(async () => setReport(await api.read(id))); }}><option value="">{w.choose}</option>{history.map(h => <option key={h.id} value={h.id}>{h.name} — {h.created_at}</option>)}</select></label>
    {!busy && !history.length && <p>{w.empty}</p>}
    <fieldset disabled={busy} className="space-y-3 border border-gray-800 p-3 rounded-lg"><legend>{w.create}</legend>
      <label className="block">{w.name} <input className={inputClass} maxLength={100} value={name} onChange={e => { setName(e.target.value); setPreview(null); }} /></label>
      <label className="block">{w.import} <input type="file" accept="application/json,.json" onChange={e => { const file = e.target.files?.[0]; setPayload(null); setPreview(null); setMessage(''); if (!file) return; void run(async () => { if (file.size > 2_000_000) throw new Error('size'); const text = await file.text(); if (!controller.signal.aborted) { setPayload(parseImport(text)); setSelected([]); } }); }} /></label>
      <button className={buttonClass} disabled={!payload || !name.trim()} onClick={() => void run(async () => { const p = { ...(payload as object), name: name.trim() }; const data = await api.preview(p); if (!data.workspace_ids.includes(workspaceId)) throw new Error('workspace'); setPreview(data); })}>{w.preview}</button>
      {preview && <div><p>{preview.name} — workspace {preview.workspace_ids.join(', ')} — {preview.batches.length} batch</p><SummaryTable rows={preview.summary} /><p>{w.partial}</p><button className={buttonClass} onClick={() => void run(async () => { const saved = await api.save({ name: preview.name, batches: preview.batches }); setReport(saved); setHistory(await api.list()); setPrior(null); setPreview(null); setPayload(null); setMessage(w.saved); })}>{w.save}</button></div>}
      <details><summary>{w.native}</summary>{!sources.length && <p>{w.nativeEmpty}</p>}{sources.map(s => <label className="block py-1" key={s.id}><input type="checkbox" disabled={!s.eligible} checked={selected.includes(s.id)} onChange={e => setSelected(v => e.target.checked ? [...v, s.id] : v.filter(id => id !== s.id))} /> #{s.id} — {s.scan_date || w.missingDate} — {s.eligible ? w.eligible : w.incomplete}</label>)}<button className={buttonClass} disabled={!selected.length || !name.trim()} onClick={() => void run(async () => { const saved = await api.save({ name: name.trim(), snapshot_ids: selected }, true); setReport(saved); setHistory(await api.list()); setPrior(null); setSelected([]); setMessage(w.saved); })}>{w.saveNative}</button></details>
    </fieldset>
    {report && <><h3>{report.name}</h3><p className="text-sm">{w.savedAt} {report.created_at} · Workspace {report.workspace_ids.join(', ')}</p><SummaryTable rows={filteredSummary(report, workspace, platform)} />
      <details><summary>{w.sources}</summary>{report.batches.map(b => <p key={`${b.workspace_id}:${b.source_id}`}>{b.source_id} · {b.source} · workspace {b.workspace_id} · {b.brand_name} · {b.domain || w.missingDomain} · {b.scan_date || w.missingBatchDate}</p>)}<p>{w.partial}</p></details>
      <label className="block">{w.compare} <select className={inputClass} disabled={busy} value={prior?.id || ''} onChange={e => { const id = e.target.value; setPrior(null); if (id) void run(async () => setPrior(await api.read(id))); }}><option value="">{w.chooseOther}</option>{history.filter(h => h.id !== report.id).map(h => <option value={h.id} key={h.id}>{h.name}</option>)}</select></label>
      {prior && (comparable(report, prior) ? <div><p>{w.sameCohort} {prior.name}:</p><SummaryTable rows={prior.summary} /></div> : <p>{w.incomparable}</p>)}
      <div className="flex flex-wrap gap-3"><label>{w.search} <input className={inputClass} value={query} onChange={e => setQuery(e.target.value)} /></label><label>{w.workspace} <select className={inputClass} value={workspace} onChange={e => setWorkspace(e.target.value)}><option value="">{w.all}</option>{report.workspace_ids.map(id => <option key={id}>{id}</option>)}</select></label><label>{w.platform} <select className={inputClass} value={platform} onChange={e => setPlatform(e.target.value)}><option value="">{w.all}</option>{report.summary.map(s => <option key={s.platform}>{s.platform}</option>)}</select></label></div>
      <p>{rows.length} {w.matches}</p><div className="max-h-[600px] overflow-auto space-y-3">{rows.map((r, i) => <article key={i} className="border border-gray-800 p-3 rounded-lg break-words"><h4>{r.prompt}</h4><p className="text-xs text-gray-400">Workspace {r.workspace_id} · {r.platform} · {r.model || w.missingModel} · {r.checked_at || r.observed_at || w.missingMeasurementDate}</p><p className="text-sm">{w.mention}: {observationLabel(r.is_mentioned)} · {w.citation}: {observationLabel(r.is_cited)}{r.platform === 'ai_overview' && ` · AI Overview: ${observationLabel(r.has_ai_overview)}`}</p><p className="text-sm whitespace-pre-wrap">{r.snippet || w.missingSnippet}</p>{r.source_references && r.source_references.length > 0 && <details><summary>{w.returnedSources}</summary>{r.source_references.map((ref, index) => safeURL(ref.url) ? <a className="block underline text-purple-300" key={index} target="_blank" rel="noopener noreferrer" href={safeURL(ref.url)}>{ref.domain || ref.url}</a> : null)}</details>}{safeURL(r.citation_url) && <a className="underline text-purple-300" target="_blank" rel="noopener noreferrer" href={safeURL(r.citation_url)}>{w.openCitation}</a>}</article>)}</div>
    </>}
  </section>;
}
