"use client";

import { useEffect, useState } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { inspectionCopy as copy, listInactive, readInspection, type Inspection, type InspectionWorkspace } from '@/lib/workspaceInspection';

export function InactiveWorkspaceInspection() {
  const { user, loading } = useAuth();
  if (loading || !user || !['admin', 'superadmin'].includes(user.role)) return null;
  return <InspectionPanel key={`${user.id}:${user.role}`} />;
}

function InspectionPanel() {
  const [rows, setRows] = useState<InspectionWorkspace[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [result, setResult] = useState<{ id: number; data: Inspection } | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    listInactive(controller.signal).then(value => {
      if (!controller.signal.aborted) setRows(value);
    }).catch(e => {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : copy.failed);
    }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [retry]);

  useEffect(() => {
    if (selected === null) return;
    const controller = new AbortController();
    readInspection(selected, controller.signal).then(data => {
      if (!controller.signal.aborted) setResult({ id: selected, data });
    }).catch(e => {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : copy.failed);
    }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [selected]);

  const data = result?.id === selected ? result.data : null;
  return <section className="mt-6 rounded-xl border border-slate-700 p-5 space-y-3" aria-labelledby="inspection-title" aria-busy={busy}>
    <h2 id="inspection-title" className="text-lg font-semibold">{copy.title}</h2>
    <p>{copy.description}</p>
    <label className="block" htmlFor="inspection-site">{copy.select}</label>
    <select id="inspection-site" className="w-full rounded border border-slate-600 bg-slate-900 p-2" value={selected ?? ''} onChange={e => {
      setResult(null); setError(''); setSelected(e.target.value ? Number(e.target.value) : null); setBusy(!!e.target.value);
    }}>
      <option value="">{copy.placeholder}</option>
      {rows.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
    </select>
    {busy && <p role="status">{copy.loading}</p>}
    {error && <div role="alert"><p>{error}</p><button className="underline" onClick={() => {
      setSelected(null); setResult(null); setRows([]); setError(''); setBusy(true); setRetry(n => n + 1);
    }}>{copy.retry}</button></div>}
    {!busy && !error && rows.length === 0 && <p>{copy.empty}</p>}
    {data && <div className="space-y-2 break-words">
      <h3 className="font-semibold">{data.workspace.name}</h3>
      <p>{data.workspace.site_url}</p>
      <p>{data.workspace.is_active ? copy.active : copy.inactive}</p>
      <p>{copy.readonly}</p><p>{copy.analytics}</p>
    </div>}
    <p className="text-sm text-slate-400">{copy.scope}</p>
  </section>;
}
