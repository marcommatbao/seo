'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useAuth } from '@/hooks/useAuth';
import { useWorkspaceStore } from '@/store/workspaceStore';
import { CatalogError, createCatalogApi } from './api';
import { type ApplyRequest, type Batch, type CatalogRecord, type Entries } from './contracts';
import { canSelect, Generation, MAX_BYTES, newApplyRequest, parseImport } from './state';
import { wording as w } from './wording';
import styles from './catalog.module.css';
import RuntimeWorkflow from './RuntimeWorkflow';
import EvidenceWorkspacePanel from './EvidenceWorkspacePanel';
import { evidenceWording } from './evidence-wording';

function Dialog({ title, children, close }: { title: string; children: ReactNode; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const previous = document.activeElement;
    const dialog = ref.current;
    dialog?.showModal();
    return () => { dialog?.close(); if (previous instanceof HTMLElement && previous.isConnected) previous.focus(); };
  }, []);
  return <dialog ref={ref} className={styles.dialog} aria-labelledby="catalog-dialog-title" onCancel={close} onClick={e => { if (e.target === e.currentTarget) close(); }}>
    <h3 id="catalog-dialog-title">{title}</h3>{children}<button type="button" onClick={close}>{w.close}</button>
  </dialog>;
}
function Evidence({ record }: { record: CatalogRecord }) {
  const e = record.entry;
  return <><h4>{e.name}</h4><p>{e.platform_id} · {e.category} · {e.platform} · {e.status}</p>
    <p><a href={e.submit_url} target="_blank" rel="noopener noreferrer">{e.submit_url}</a></p>
    <dl><dt>{w.source}</dt><dd><a href={e.provenance.source_url} target="_blank" rel="noopener noreferrer">{e.provenance.source_name}</a> · {e.provenance.method} · {e.provenance.sourced_on}</dd>
      <dt>{w.sourceEvidence}</dt><dd>{e.provenance.evidence}</dd>
      <dt>{w.dataset}</dt><dd>{e.provenance.dataset_rights.status} · {e.provenance.dataset_rights.basis ?? w.unknown}</dd>
      <dt>{w.terms}</dt><dd>{e.terms_review.status} · {e.terms_review.basis ?? w.unknown}</dd>
      <dt>{w.lastReviewed}</dt><dd>{e.last_reviewed_at ?? w.unknown}</dd>
      <dt>{w.cost}</dt><dd>{e.cost.status === 'unknown' ? w.unknown : `${e.cost.amount_minor} ${e.cost.currency} ${w.minor}`}</dd>
      <dt>{w.eligibility}</dt><dd>{e.eligibility.status} · {e.eligibility.criteria ?? w.unknown} · {e.requires_account === null ? w.unknown : e.requires_account ? w.needsAccount : w.noAccount}</dd>
      <dt>{w.policy}</dt><dd>{e.claimed_link_policy.policy} / {e.observed_link_policy.policy}</dd>
      <dt>{w.tags}</dt><dd>{e.niches?.join(', ') ?? w.unknown} / {e.languages?.join(', ') ?? w.unknown} / {e.regions?.join(', ') ?? w.unknown}</dd>
      <dt>{w.batchVersion}</dt><dd>{record.batch_id} / {record.version}</dd>
    </dl><details><summary>{w.allMetadata}</summary><pre>{JSON.stringify(e, null, 2)}</pre></details><p>{w.note}</p></>;
}

export default function CatalogTab({ workspaceId }: { workspaceId: number }) {
  const { user, loading } = useAuth();
  const loaded = useWorkspaceStore(s => s.loaded);
  const activeWorkspaceId = useWorkspaceStore(s => s.activeWorkspaceId);
  const workspaces = useWorkspaceStore(s => s.availableWorkspaces);
  const workspace = workspaces.find(s => s.id === workspaceId);
  if (loading) return <p role="status">{w.loading}</p>;
  if (!user || !['viewer', 'editor', 'admin', 'superadmin'].includes(user.role)) return <p role="status">{w.forbidden}</p>;
  // Keyed remount prevents even a single render of the previous tenant's draft.
  return <>
    <EvidenceWorkspacePanel key={`${user.id}:${user.role}`} userId={user.id} role={user.role} />
    {!loaded ? <p role="status">{w.loading}</p> : !workspace || !activeWorkspaceId ? <p role="status">{evidenceWording.unavailable}</p> : <CatalogSession key={`${workspaceId}:${user.id}:${user.role}`} workspaceId={workspaceId} workspaceName={workspace.name} writer={['admin', 'superadmin'].includes(user.role)} />}
  </>;
}
function CatalogSession({ workspaceId, workspaceName, writer }: { workspaceId: number; workspaceName: string; writer: boolean }) {
  const generation = useRef(new Generation());
  const controller = useRef<AbortController | null>(null);
  const reader = useRef<FileReader | null>(null);
  const mounted = useRef(true);
  const lock = useRef(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const [entries, setEntries] = useState<Entries | null>(null);
  const [batch, setBatch] = useState<Batch | null>(null);
  const [rows, setRows] = useState<Record<string, unknown>[] | null>(null);
  const [selection, setSelection] = useState<number[]>([]);
  const [request, setRequest] = useState<ApplyRequest | null>(null);
  const [unknown, setUnknown] = useState(false);
  const [busy, setBusy] = useState(true);
  const [message, setMessage] = useState<string>(w.loading);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState<'list' | 'import'>('list');
  const [detail, setDetail] = useState<CatalogRecord | null>(null);
  const [confirmation, setConfirmation] = useState<'apply' | 'rollback' | null>(null);
  const [typed, setTyped] = useState('');
  const [rollbackRevision, setRollbackRevision] = useState<number | null>(null);
  const [stale, setStale] = useState(false);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  useEffect(() => {
    mounted.current = true;
    const guard = generation.current;
    return () => { mounted.current = false; guard.next(); controller.current?.abort(); reader.current?.abort(); };
  }, []);
  function begin() {
    controller.current?.abort();
    const abort = new AbortController(); controller.current = abort;
    const version = generation.current.next();
    return { api: createCatalogApi(workspaceId, abort.signal), current: () => mounted.current && generation.current.is(version) && !abort.signal.aborted };
  }
  function error(e: unknown, mutation = false, rollback = false) {
    const status = e instanceof CatalogError ? e.status : undefined;
    if (status === 409) { setStale(true); setRequest(null); setConfirmation(null); setMessage(rollback ? w.rollbackConflict : w.conflict); }
    else if (status === 401 || status === 403) { setMessage(w.forbidden); setRows(null); setBatch(null); setSelection([]); setRequest(null); setConfirmation(null); if (fileInput.current) fileInput.current.value = ''; }
    else { if (mutation) setUnknown(true); setMessage(mutation ? w.unknownOutcome : w.error); }
  }
  async function load() {
    if (lock.current) return;
    lock.current = true; setBusy(true);
    const op = begin();
    try { const data = await op.api.entries(); if (op.current()) { setEntries(data); setMessage(data.entries.length ? '' : w.empty); } }
    catch (e) { if (op.current()) { setEntries(null); error(e); } }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  useEffect(() => {
    const abort = new AbortController();
    const version = generation.current.next();
    controller.current = abort;
    lock.current = true;
    createCatalogApi(workspaceId, abort.signal).entries().then(data => {
      if (mounted.current && generation.current.is(version)) { setEntries(data); setMessage(data.entries.length ? '' : w.empty); }
    }).catch((e: unknown) => {
      if (mounted.current && generation.current.is(version)) { setEntries(null); setMessage(e instanceof CatalogError && (e.status === 401 || e.status === 403) ? w.forbidden : w.error); }
    }).finally(() => {
      if (mounted.current && generation.current.is(version)) { lock.current = false; setBusy(false); }
    });
    return () => abort.abort();
  }, [workspaceId]);
  function clearDraft() {
    generation.current.next(); controller.current?.abort(); reader.current?.abort(); lock.current = false; setBusy(false);
    setRows(null); setBatch(null); setSelection([]); setRequest(null); setUnknown(false); setConfirmation(null); setTyped(''); setRollbackRevision(null); setStale(false);
  }
  function readFile(file?: File) {
    clearDraft(); setMessage('');
    if (!file) return;
    if (file.size > MAX_BYTES) { setMessage(w.fileError); if (fileInput.current) fileInput.current.value = ''; return; }
    const version = generation.current.next(); const r = new FileReader(); reader.current = r; setBusy(true);
    r.onload = () => {
      if (!mounted.current || !generation.current.is(version)) return;
      try { if (!(r.result instanceof ArrayBuffer)) throw new Error(); setRows(parseImport(new Uint8Array(r.result))); setMessage(w.fileRead); }
      catch { setMessage(w.fileError); if (fileInput.current) fileInput.current.value = ''; }
      setBusy(false);
    };
    r.onerror = () => { if (mounted.current && generation.current.is(version)) { setMessage(w.fileError); setBusy(false); } };
    r.readAsArrayBuffer(file);
  }
  async function preview() {
    if (!rows || lock.current) return;
    lock.current = true; setBusy(true); setBatch(null); setSelection([]); setRequest(null); setConfirmation(null); setTyped(''); setStale(false); setUnknown(false);
    const op = begin();
    try { const b = await op.api.preview(rows); if (op.current()) { setBatch(b); setMessage(w.previewDone); } }
    catch (e) { if (op.current()) error(e); }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  async function readback(api: ReturnType<typeof createCatalogApi>, id: string) {
    const b = await api.batch(id); if (b.id !== id) throw new CatalogError();
    const e = await api.entries();
    if (e.revision < (b.rolled_back_revision ?? b.applied_revision ?? b.revision)) throw new CatalogError();
    return { b, e };
  }
  async function reconcile() {
    if (!batch || lock.current) return;
    lock.current = true; setBusy(true); const op = begin();
    try { const { b, e } = await readback(op.api, batch.id); if (op.current()) {
      setBatch(b); setEntries(e); setUnknown(false);
      setMessage(b.status === 'applied' ? w.applied : b.status === 'rolled_back' ? w.rolledBack : w.reconciledPreview);
    } } catch (e) { if (op.current()) error(e, true); }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  async function openRollback() {
    if (!batch || unknown || lock.current) return;
    lock.current = true; setBusy(true); const op = begin();
    try { const { b, e } = await readback(op.api, batch.id); if (op.current()) { setBatch(b); setEntries(e); if (b.status !== 'applied') throw new CatalogError(409); setRollbackRevision(e.revision); setTyped(''); setConfirmation('rollback'); } }
    catch (e) { if (op.current()) error(e); }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  async function mutate() {
    if (!batch || !confirmation || typed !== `${workspaceId}/${confirmation === 'rollback' ? batch.selected_rows?.length : selection.length}` || lock.current || unknown) return;
    const action = confirmation;
    if (action === 'apply' && (!request || stale || !canSelect(batch))) return;
    if (action === 'rollback' && rollbackRevision === null) return;
    lock.current = true; setBusy(true); setConfirmation(null); const op = begin();
    try {
      if (action === 'apply') await op.api.apply(batch.id, request!);
      else await op.api.rollback(batch.id, rollbackRevision!);
      if (!op.current()) return;
      const { b, e } = await readback(op.api, batch.id);
      if (op.current()) {
        setBatch(b); setEntries(e);
        if (action === 'apply' ? b.status !== 'applied' || b.applied_revision === null : b.status !== 'rolled_back' || b.rolled_back_revision === null) throw new CatalogError();
        setUnknown(false); setMessage(action === 'apply' ? w.applied : w.rolledBack);
      }
    } catch (e) { if (op.current()) error(e, true, action === 'rollback'); }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  async function showDetail(id: string) {
    if (lock.current) return;
    lock.current = true; setBusy(true); const op = begin();
    try { const record = await op.api.detail(id); if (record.id !== id) throw new CatalogError(); if (op.current()) setDetail(record); }
    catch (e) { if (op.current()) error(e); }
    finally { if (op.current()) { lock.current = false; setBusy(false); } }
  }
  const selectable = !!batch && canSelect(batch, now) && !stale && !unknown;
  const visible = entries?.entries.filter(({ entry: e }) => `${e.name} ${e.platform_id}`.toLocaleLowerCase().includes(search.toLocaleLowerCase()) && (filter === 'all' || (filter === 'approved' ? e.provenance.dataset_rights.status === 'approved' && e.terms_review.status === 'approved' : e.provenance.dataset_rights.status !== 'approved' || e.terms_review.status !== 'approved')));
  return <section className={styles.root} aria-label={w.title} aria-busy={busy}>
    <header><h2>{w.title}</h2><p>{workspaceName} · Workspace #{workspaceId}</p><p>{w.private}</p><p>{w.note}</p></header>
    <RuntimeWorkflow workspaceId={workspaceId} writer={writer} entries={entries?.entries ?? []} />
    <nav aria-label="Catalog"><button aria-pressed={tab === 'list'} onClick={() => setTab('list')}>{w.list}</button>{writer && <button aria-pressed={tab === 'import'} onClick={() => setTab('import')}>{w.import}</button>}</nav>
    <p role="status" aria-live="polite">{busy ? w.loading : message}</p>
    {unknown && <p role="alert">{w.unknownOutcome}</p>}
    {tab === 'list' && <><div className={styles.toolbar}>
      <label>{w.search}<input type="search" value={search} onChange={e => setSearch(e.target.value)} /></label>
      <label>{w.filter}<select value={filter} onChange={e => setFilter(e.target.value)}><option value="all">{w.all}</option><option value="approved">{w.bothApproved}</option><option value="unknown">{w.notApproved}</option></select></label>
      <button disabled={busy} onClick={load}>{w.reread}</button></div>
      {!writer && <p>{w.readOnly}</p>}
      {entries && <><p>{w.listCounts(entries.revision, entries.entries.length, visible?.length ?? 0)}</p>
        <div className={styles.scroll} tabIndex={0} role="region" aria-label={w.list}><table><caption>{w.workspaceMetadata}</caption><thead><tr><th>{w.name}</th><th>{w.reviews}</th><th>{w.source}</th><th>{w.cost}</th><th>{w.detail}</th></tr></thead><tbody>
          {visible?.map(r => <tr key={r.id}><td>{r.entry.name}<small>{r.entry.platform_id}</small></td><td>{r.entry.provenance.dataset_rights.status} / {r.entry.terms_review.status}</td><td>{r.entry.provenance.source_name}</td><td>{r.entry.cost.status === 'unknown' ? w.unknown : `${r.entry.cost.amount_minor} ${r.entry.cost.currency} (minor)`}</td><td><button disabled={busy} onClick={() => showDetail(r.id)} aria-label={w.detailLabel(r.entry.name)}>{w.view}</button></td></tr>)}
        </tbody></table></div>{visible?.length === 0 && <p>{entries.entries.length ? w.noMatch : w.empty}</p>}</>}
    </>}
    {tab === 'import' && writer && <><h3>{w.steps}</h3><p>{w.fileHelp}</p>
      <label>{w.file}<input ref={fileInput} type="file" accept=".json,application/json" disabled={busy || unknown || batch?.status === 'applied'} onChange={e => readFile(e.target.files?.[0])} /></label>
      <div className={styles.toolbar}><button disabled={!rows || busy || unknown || batch?.status === 'applied'} onClick={preview}>{w.preview}</button><button disabled={busy || unknown} onClick={() => { clearDraft(); if (fileInput.current) fileInput.current.value = ''; setMessage(w.cleared); }}>{w.clear}</button></div>
      {batch && <><p>{w.batchInfo(batch.id, batch.status, batch.revision, batch.expires_at)}</p>
        <p>{w.reportCounts(batch.report.ready_count, batch.report.unreviewed_count, batch.report.excluded_count, batch.report.duplicate_count, batch.report.invalid_count, batch.report.unvalidated_count)}</p>
        {batch.report.errors.length > 0 && <p role="alert">{w.batchError}</p>}
        {!selectable && batch.status === 'preview' && <p>{w.blocked}</p>}
        <div className={styles.scroll} tabIndex={0} role="region" aria-label={w.previewResults}><table><thead><tr><th>{w.select}</th><th>{w.row}</th><th>{w.status}</th><th>{w.issues}</th><th>{w.change}</th></tr></thead><tbody>{batch.report.rows.map(r => <tr key={r.row}><td><input type="checkbox" aria-label={w.selectRow(r.row)} checked={selection.includes(r.row)} disabled={!selectable || r.status !== 'ready' || busy} onChange={e => { setSelection(prev => e.target.checked ? [...prev, r.row] : prev.filter(n => n !== r.row)); setRequest(null); setConfirmation(null); setTyped(''); }} /></td><td>{r.row}</td><td>{w.statuses[r.status]}</td><td>{r.errors.map((i, n) => <div key={`e${n}`}>{w.errorPrefix}: {i.field} · {i.code}</div>)}{r.warnings.map((i, n) => <div key={`w${n}`}>{w.warningPrefix}: {i.field} · {i.code}</div>)}</td><td>{selection.includes(r.row) ? w.addMetadata : w.unchanged}</td></tr>)}</tbody></table></div>
        <p>{w.selected(selection.length)}</p>
        <div className={styles.toolbar}>
          <button disabled={!selectable || !selection.length || busy} onClick={() => { try { setRequest(request ?? newApplyRequest(batch, selection)); setTyped(''); setConfirmation('apply'); } catch { setMessage(w.conflict); } }}>{w.confirm}</button>
          <button disabled={busy} onClick={reconcile}>{w.reconcile}</button>
          {batch.status === 'applied' && <button disabled={busy || unknown} onClick={openRollback}>{w.rollback}</button>}
        </div></>}
    </>}
    {detail && <Dialog title={w.detailTitle} close={() => setDetail(null)}><Evidence record={detail} /></Dialog>}
    {confirmation && batch && <Dialog title={confirmation === 'apply' ? w.applyTitle : w.rollbackTitle} close={() => { setConfirmation(null); setTyped(''); }}>
      <p>Workspace: {workspaceName} (#{workspaceId}) · Batch {batch.id}</p>
      <p>{confirmation === 'apply' ? w.confirmAdd(selection.length, batch.report.rows.length - selection.length) : w.confirmRollback(batch.selected_rows?.length ?? w.unknown, rollbackRevision)}</p>
      <p>{w.note}</p><label>{w.confirmInput(workspaceId, confirmation === 'rollback' ? batch.selected_rows?.length : selection.length)}<input autoComplete="off" value={typed} onChange={e => setTyped(e.target.value)} /></label>
      <button disabled={busy || typed !== `${workspaceId}/${confirmation === 'rollback' ? batch.selected_rows?.length : selection.length}` || (confirmation === 'apply' && !selectable)} onClick={mutate}>{confirmation === 'apply' ? w.apply : w.rollbackAction}</button>
    </Dialog>}
  </section>;
}
