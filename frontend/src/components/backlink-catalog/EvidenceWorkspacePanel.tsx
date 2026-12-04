'use client';
import { useEffect, useRef, useState } from 'react';
import EvidencePanel from './EvidencePanel';
import FetchJobsPanel from './FetchJobsPanel';
import { evidenceErrorMessage } from './evidence-api';
import { evidenceWriter, loadEvidenceWorkspaces, selectedEvidenceWorkspace, type EvidenceWorkspace } from './evidence-workspaces';
import { Generation } from './state';
import { displayUrl } from './evidence-contracts';
import { evidenceWording as w } from './evidence-wording';
import styles from './catalog.module.css';
export default function EvidenceWorkspacePanel({userId,role}:{userId:number;role:string}) {
 const [rows,setRows] = useState<EvidenceWorkspace[]>([]);
 const [selection,setSelection] = useState('');
 const [busy,setBusy] = useState(true);
 const [error,setError] = useState('');
 const [retry,setRetry] = useState(0);
 const generation = useRef(new Generation());
 useEffect(() => {
  const guard = generation.current;
  const version = guard.next();
  const controller = new AbortController();
  const current = () => guard.is(version) && !controller.signal.aborted;
  if (!evidenceWriter(role)) { return () => {guard.next();controller.abort();}; }
  loadEvidenceWorkspaces(role,controller.signal).then(data=>{if(current())setRows(data);})
   .catch((e:unknown)=>{if(current())setError(evidenceErrorMessage(e));})
   .finally(()=>{if(current())setBusy(false);});
  return () => {guard.next();controller.abort();};
 },[userId,role,retry]);
 const selected = selectedEvidenceWorkspace(rows,selection);
 if (!evidenceWriter(role)) return <p role="status">{w.readonly}</p>;
 return <section className={styles.root} aria-label={w.workspaceTitle} aria-busy={busy}>
  <h3>{w.workspaceTitle}</h3><p>{w.workspaceScope}</p>
  {busy ? <p role="status">{w.workspaceLoading}</p> : error ? <><p role="alert">{error}</p><button type="button" onClick={()=>{setRows([]);setSelection('');setError('');setBusy(true);setRetry(n=>n+1);}}>{w.retry}</button></> : rows.length===0 ? <p role="status">{w.workspaceEmpty}</p> : <>
   <label>{w.workspaceLabel}<select value={selection} onChange={e=>setSelection(selectedEvidenceWorkspace(rows,e.target.value)?e.target.value:'')}>
    <option value="">{w.workspaceChoose}</option>
    {rows.map(row=><option key={row.id} value={String(row.id)}>{row.name} · {displayUrl(row.site_url)} · {row.is_active?w.active:w.inactive}</option>)}
   </select></label>
   {selected && <EvidencePanel key={`${selected.id}:${userId}:${role}`} workspaceId={selected.id} writer={evidenceWriter(role)} />}
   {selected && <FetchJobsPanel key={`fetch:${selected.id}:${userId}:${role}`} workspaceId={selected.id} role={role} />}
  </>}
 </section>;
}
