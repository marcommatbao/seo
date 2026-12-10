'use client';
import { useEffect, useRef, useState } from 'react';
import { Loader2, Save, Shield } from 'lucide-react';
import { evidenceApi, type Evidence, type Review, type Source } from './api';
import { wording as w, decisions, confidences, statuses, kinds, units, coverage } from './wording';
import styles from '../../app/content-planner/ContentPlanner.module.css';
const blank: Evidence = { decision: 'defer', confidence: 'needs_review', rationale: '', priority_reason: '', content_owner: null, effort_reason: null, sources: [], public_urls: [] };
const newSource = (): Source => ({ kind: 'corpus_audit', reference: '', status: 'unknown', requested_start: null, requested_end: null, actual_start: null, actual_end: null, watermark: null, maximum_bytes_billed: null, row_limit: null, count: null, count_unit: 'unknown', completeness: 'unknown', reason: null });
export default function EvidencePanel(props: { workspace: number; item: number }) {
  // Remount on either scope change; cleanup aborts reads AND writes/readback.
  return <ScopedEvidence key={`${props.workspace}:${props.item}`} {...props} />;
}
function ScopedEvidence({ workspace, item }: { workspace: number; item: number }) {
  const controller = useRef<AbortController | null>(null);
  const [record, setRecord] = useState<Review | null>(null);
  const [draft, setDraft] = useState<Evidence>(blank);
  const [state, setState] = useState('loading');
  const [confirmed, setConfirmed] = useState(false);
  async function load(signal = controller.current!.signal) {
    try { const r = await evidenceApi(workspace, item, signal).read();
      if (!signal.aborted) { setRecord(r); setDraft(r.evidence ?? blank); setState('ready'); }
    } catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  useEffect(() => {
    const active = new AbortController();
    controller.current = active;
    void load(active.signal);
    return () => active.abort();
    // Scope is fixed for this keyed component.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  function change<K extends keyof Evidence>(key: K, value: Evidence[K]) { setDraft(d => ({ ...d, [key]: value })); setConfirmed(false); }
  function sourceChange(index: number, key: keyof Source, value: string | number | null) {
    change('sources', draft.sources.map((s, i) => i === index ? { ...s, [key]: value } : s));
  }
  async function save() {
    if (!record || !confirmed) return;
    const signal = controller.current!.signal;
    setState('saving');
    try { const r = await evidenceApi(workspace, item, signal).save(draft, record.version);
      if (!signal.aborted) { setRecord(r); setDraft(r.evidence!); setConfirmed(false); setState('saved'); }
    } catch (e) { if (!signal.aborted) setState((e as Error).message); }
  }
  const busy = state === 'loading' || state === 'saving';
  const blocked = ['denied', 'conflict', 'unconfirmed', 'error'].includes(state);
  const message = state === 'ready' ? null : w[state as keyof typeof w];
  return <section className={`ds ${styles.evidence}`} aria-label={w.title} aria-busy={busy}>
    <h3><Shield size={18} aria-hidden /> {w.title}</h3><p>{w.pending}</p><p>{w.privacy}</p>
    <div role="status" aria-live="polite">{busy && <Loader2 size={16} aria-hidden />}{message}</div>
    {state !== 'saving' && <button type="button" onClick={() => { setState('loading'); setConfirmed(false); void load(); }} disabled={busy}>{w.reload}</button>}
    {record && !blocked && <>
      {!record.evidence && <p>{w.empty}</p>}
      <p>{w.version}: {record.version} · {w.updated}: {record.updated_at ?? w.unknown}</p>
      {draft.sources.some(s => s.status !== 'ready' || s.completeness !== 'bounded_return') && <p>{w.partial}</p>}
      {draft.sources.some(s => s.status === 'stale') && <p>{w.stale}</p>}
      <fieldset disabled={busy}>
        <label>{w.decision}<select value={draft.decision} onChange={e => change('decision', e.target.value as Evidence['decision'])}>{Object.entries(decisions).map(([k,v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>{w.confidence}<select value={draft.confidence} onChange={e => change('confidence', e.target.value as Evidence['confidence'])}>{Object.entries(confidences).map(([k,v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        {(['rationale', 'priority_reason', 'content_owner', 'effort_reason'] as const).map(key => <label key={key}>{w[key]}<textarea maxLength={key === 'rationale' ? 800 : key === 'priority_reason' ? 400 : key === 'content_owner' ? 100 : 240} value={draft[key] ?? ''} onChange={e => change(key, e.target.value)} /></label>)}
        <h4>{w.sources}</h4>
        {draft.sources.map((s, i) => <fieldset key={i}><legend>{w.sources} {i + 1}</legend>
          {([['kind', kinds], ['status', statuses], ['count_unit', units], ['completeness', coverage]] as const).map(([key, options]) => <label key={key}>{w[key === 'count_unit' ? 'unit' : key]}<select value={s[key]} onChange={e => sourceChange(i, key, e.target.value)}>{Object.entries(options).map(([k,v]) => <option key={k} value={k}>{v}</option>)}</select></label>)}
          <label>{w.reference}<input maxLength={120} value={s.reference} onChange={e => sourceChange(i, 'reference', e.target.value)} /></label>
          {(['requested_start', 'requested_end', 'actual_start', 'actual_end'] as const).map((key, n) => <label key={key}>{n < 2 ? w.period : w.actual} — {n % 2 === 0 ? w.from : w.to}<input type="date" value={s[key] ?? ''} onChange={e => sourceChange(i, key, e.target.value || null)} /></label>)}
          <label>{w.watermark} ({w.utc})<input type="datetime-local" value={s.watermark ? new Date(s.watermark).toISOString().slice(0,16) : ''} onChange={e => sourceChange(i, 'watermark', e.target.value ? `${e.target.value}:00Z` : null)} /></label>
          <p>{w.cap}: {s.maximum_bytes_billed ?? w.unknown} · {w.rowLimit}: {s.row_limit ?? w.unknown}</p>
          <label>{w.count}<input type="number" min={0} max={1000000} value={s.count ?? ''} onChange={e => sourceChange(i, 'count', e.target.value === '' ? null : Number(e.target.value))} /></label>
          <label>{w.reason}<input maxLength={240} value={s.reason ?? ''} onChange={e => sourceChange(i, 'reason', e.target.value || null)} /></label>
          <button type="button" onClick={() => change('sources', draft.sources.filter((_, n) => i !== n))}>{w.remove}</button>
        </fieldset>)}
        <button type="button" disabled={draft.sources.length >= 12} onClick={() => change('sources', [...draft.sources, newSource()])}>{w.add}</button>
        <label>{w.links}<textarea value={draft.public_urls.join('\n')} onChange={e => change('public_urls', e.target.value.split('\n').filter(Boolean))} /></label>
        {record.evidence?.public_urls.map(url => <a key={url} href={url} target="_blank" rel="noopener noreferrer">{url}</a>)}
        <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />{w.confirm}</label>
        <button type="button" onClick={() => void save()} disabled={!confirmed || !draft.rationale.trim() || !draft.priority_reason.trim()}><Save size={16} aria-hidden />{w.save}</button>
      </fieldset>
    </>}
  </section>;
}
