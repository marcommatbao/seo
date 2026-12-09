'use client';
import { useEffect, useRef, useState } from 'react';
import { Save, Search, Trash2 } from 'lucide-react';
import { createPromptSetApi } from './api';
import { parsePrompts, promptInput, searchSets, validSet, type PromptSet } from './contracts';
import { wording as w } from './wording';

// Parent keys this component by workspace: no prior workspace state can render or load.
export function PromptSetLibrary({ workspaceId, prompts, onLoad }: {
  workspaceId: number; prompts: string; onLoad: (value: string) => void;
}) {
  const [sets, setSets] = useState<PromptSet[]>([]);
  const [name, setName] = useState('');
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState(0);
  const lifetime = useRef<AbortController | null>(null);
  const mutationLock = useRef(false);
  useEffect(() => {
    const controller = new AbortController(); lifetime.current = controller;
    async function read() {
      try {
        const data = await createPromptSetApi(workspaceId, controller.signal).list();
        if (controller.signal.aborted) return;
        setSets(data); setError('');
      } catch { if (!controller.signal.aborted) setError(w.error); }
      if (controller.signal.aborted) return;
      setLoading(false);
    }
    void read();
    return () => controller.abort();
  }, [workspaceId, retry]);

  async function mutate(deleting?: PromptSet) {
    if (mutationLock.current || busy || loading || !lifetime.current) return;
    const values = parsePrompts(prompts);
    if (!deleting && !validSet(name, values)) { setError(w.invalid); return; }
    if (!window.confirm(deleting ? `${w.confirmDelete}\n${deleting.name}` : w.confirmSave)) return;
    const signal = lifetime.current.signal;
    mutationLock.current = true;
    setBusy(true); setError(''); setNotice('');
    try {
      const api = createPromptSetApi(workspaceId, signal);
      const data = deleting ? await api.remove(deleting.id) : await api.save(name, values);
      if (signal.aborted) return;
      setSets(data); setNotice(deleting ? w.deleted : w.saved);
      if (!deleting) setName('');
    } catch { if (!signal.aborted) setError(w.error); }
    finally { mutationLock.current = false; if (!signal.aborted) setBusy(false); }
  }
  const visible = searchSets(sets, query);
  const inputClass = 'w-full min-w-0 bg-[#111315] border border-gray-700 rounded-lg px-3 py-2 text-sm text-white';
  return <section aria-label={w.title} className="min-w-0 rounded-lg border border-gray-700 p-3 space-y-3 text-sm text-gray-300">
    <h4 className="font-semibold text-white">{w.title} ({sets.length})</h4>
    <p className="text-xs text-gray-400">{w.note}</p>
    <label className="block">{w.name}<input className={inputClass} value={name} disabled={busy} onChange={e => setName(e.target.value)} /></label>
    <button type="button" disabled={busy || loading} onClick={() => void mutate()} className="flex items-center gap-2 text-purple-300 disabled:opacity-50 py-2"><Save size={16} />{busy ? w.saving : w.save}</button>
    <label className="block"><span className="flex gap-2 items-center"><Search size={14} />{w.search}</span><input type="search" className={inputClass} value={query} onChange={e => setQuery(e.target.value)} /></label>
    {loading && <p role="status">{w.loading}</p>}
    {error && <div role="alert"><p className="text-red-400">{error}</p><button type="button" disabled={busy} className="underline py-2" onClick={() => { setLoading(true); setRetry(v => v + 1); }}>{w.retry}</button></div>}
    <p role="status" className="text-xs text-purple-300">{notice}</p>
    {!loading && !error && !visible.length && <p>{sets.length ? w.noMatches : w.empty}</p>}
    <ul className="max-h-64 overflow-y-auto space-y-2">{visible.map(s => <li key={s.id} className="border-t border-gray-800 pt-2">
      <p className="break-words font-medium">{s.name}</p><p className="text-xs text-gray-400">{s.prompts.length} {w.count}</p>
      <div className="flex flex-wrap gap-4"><button type="button" disabled={busy || loading || !!error} className="text-purple-300 py-2 disabled:opacity-50" onClick={() => { onLoad(promptInput(s)); setNotice(w.loaded); }}>{w.load}</button>
      <button type="button" aria-label={`${w.remove} ${s.name}`} disabled={busy || loading} className="text-red-400 flex gap-1 items-center py-2 disabled:opacity-50" onClick={() => void mutate(s)}><Trash2 size={14} />{w.remove}</button></div>
    </li>)}</ul>
  </section>;
}
