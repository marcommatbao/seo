'use client';
import { useEffect, useRef, useState } from 'react';
import { EvidenceBoundary } from './evidence-api';
import { evidenceWriter } from './evidence-workspaces';
import { displayUrl } from './evidence-contracts';
import { epochLabel } from './fetchjob-helpers';
import { fetchJobWording as j, scheduleWording as w } from './fetchjob-wording';
import { intervalDays, type ScheduleView } from './schedule-contracts';
import { ScheduleIntent } from './schedule-helpers';
import { listSchedules, patchSchedule, scheduleError } from './schedule-api';
import styles from './catalog.module.css';
// Parent FetchJobsPanel is keyed by workspace:user:role; unmount clears all private fields.
export default function SchedulePanel({workspaceId,role}:{workspaceId:number;role:string}){
 const [source,setSource]=useState(''),[target,setTarget]=useState(''),[days,setDays]=useState('1'),[terms,setTerms]=useState(false);
 const [rows,setRows]=useState<ScheduleView[]|null>(null),[offset,setOffset]=useState(0),[busy,setBusy]=useState(true),[message,setMessage]=useState('');
 const [sent,setSent]=useState(false),[chosen,setChosen]=useState<ScheduleView|null>(null),[consent,setConsent]=useState(false),[detail,setDetail]=useState<ScheduleView|null>(null);
 const operation=useRef<EvidenceBoundary|null>(null),lock=useRef(false),intent=useRef<ScheduleIntent|null>(null);
 const writer=evidenceWriter(role);
 useEffect(()=>{const b=new EvidenceBoundary();operation.current=b;if(writer){lock.current=true;listSchedules(workspaceId,role,b.signal).then(v=>{if(b.accepts())setRows(v);}).catch(e=>{if(b.accepts())setMessage(scheduleError(e));}).finally(()=>{if(b.accepts()){lock.current=false;setBusy(false);}});}return()=>{b.dispose();operation.current?.dispose();intent.current=null;};},[workspaceId,role,writer]);
 async function run(task:(b:EvidenceBoundary)=>Promise<void>){if(!writer||lock.current)return;lock.current=true;setBusy(true);setMessage('');operation.current?.dispose();const b=new EvidenceBoundary();operation.current=b;try{await task(b);}catch(e){if(b.accepts())setMessage(scheduleError(e));}finally{if(b.accepts()){lock.current=false;setBusy(false);}}}
 function edit(change:()=>void){if(lock.current||sent)return;change();setTerms(false);intent.current=null;}
 async function refresh(page=offset){await run(async b=>{setRows(null);setDetail(null);setChosen(null);setConsent(false);const v=await listSchedules(workspaceId,role,b.signal,page);if(b.accepts()){setRows(v);setOffset(page);}});}
 async function submit(){await run(async b=>{
  if(!terms||sent)return;let pending:ScheduleIntent;
  try{pending=new ScheduleIntent(workspaceId,{source_url:source,target_url:target,terms_reviewed:true,enabled:false,interval_seconds:intervalDays(days)});intent.current=pending;}catch{setMessage(w.invalid);return;}
  try{const row=await pending.submit(role,b.signal);if(b.accepts()){setDetail(row);setMessage(w.accepted);}}
  catch(e){if(b.accepts())setMessage((pending.submitted?w.ambiguous+' ':'')+scheduleError(e));}
  finally{if(b.accepts())setSent(pending.submitted);}
 });}
 async function confirm(){const row=chosen;if(!row||(!row.enabled&&!consent))return;await run(async b=>{
  setChosen(null);setConsent(false);setRows(null);setDetail(null);
  try{const result=await patchSchedule(workspaceId,role,b.signal,row.id,{expected_version:row.version,enabled:!row.enabled,terms_reviewed:!row.enabled});if(b.accepts()){setDetail(result);setMessage(w.changed);}}
  catch(e){if(b.accepts())setMessage(w.ambiguous+' '+scheduleError(e));}
 });}
 function summary(row:ScheduleView){return <><p>{row.id} · {row.enabled?w.enabled:w.disabled} · {w.version}: {row.version}</p><p>{displayUrl(row.source_url)} → {displayUrl(row.target_url)}</p><p>SHA-256: {row.target_digest}</p><p>{row.interval_seconds} {w.seconds} · {w.due}: {epochLabel(row.next_due)} · {w.retry}: {epochLabel(row.retry_after)}</p></>;}
 if(!writer)return <p role="status">{j.readonly}</p>;
 return <section id="fetch-schedules" tabIndex={-1} aria-label={w.title} aria-busy={busy}>
  <h3>{w.title}</h3><p>{w.scope}</p><p>{w.runtime}</p><p>{w.provenance}</p>
  <form autoComplete="off" onSubmit={e=>{e.preventDefault();void submit();}}><p id="schedule-privacy">{j.warning}</p>
   <fieldset disabled={busy||sent||chosen!==null}><div className={styles.formGrid}>
    <label>{j.source}<input required maxLength={2048} spellCheck={false} value={source} aria-describedby="schedule-privacy" onChange={e=>edit(()=>setSource(e.target.value))}/></label>
    <label>{j.target}<input required maxLength={2048} spellCheck={false} value={target} aria-describedby="schedule-privacy" onChange={e=>edit(()=>setTarget(e.target.value))}/></label>
    <label>{w.days}<input required type="number" min="1" max="365" step="any" value={days} onChange={e=>edit(()=>setDays(e.target.value))}/></label>
   </div><label><input type="checkbox" checked={terms} onChange={e=>{if(!lock.current)setTerms(e.target.checked);}}/>{w.terms}</label><button type="submit" disabled={!terms}>{w.create}</button></fieldset>
  </form>
  {sent&&<p>{w.locked}</p>}<p role="status" aria-live="polite">{busy?j.busy:''}</p><p role="alert">{message}</p>
  <button type="button" disabled={busy} onClick={()=>void refresh()}>{j.refresh}</button>
  {chosen&&<fieldset><legend>{chosen.enabled?w.confirmDisable:w.confirmEnable}</legend>{summary(chosen)}
   {!chosen.enabled&&<label><input type="checkbox" checked={consent} disabled={busy} onChange={e=>setConsent(e.target.checked)}/>{w.terms}</label>}
   <button type="button" autoFocus disabled={busy} onClick={()=>{setChosen(null);setConsent(false);}}>{j.back}</button><button type="button" disabled={busy||(!chosen.enabled&&!consent)} onClick={()=>void confirm()}>{j.confirm}</button>
  </fieldset>}
  {rows===null?<p>{busy?j.busy:j.network}</p>:rows.length===0?<p>{w.empty}</p>:<ol>{rows.map(row=><li key={row.id}>{summary(row)}<button type="button" disabled={busy||chosen!==null} onClick={()=>{setChosen(row);setConsent(false);}}>{row.enabled?w.disable:w.enable}</button></li>)}</ol>}
  <div className={styles.toolbar}><button type="button" disabled={busy||offset===0||chosen!==null} onClick={()=>void refresh(offset-20)}>{j.previous}</button><span>{j.page}: {offset+1} · {j.count}: {rows===null?j.unknown:rows.length}</span><button type="button" disabled={busy||chosen!==null||rows?.length!==20||offset>=10000} onClick={()=>void refresh(offset+20)}>{j.next}</button></div>
  {detail&&<article>{summary(detail)}</article>}
 </section>;
}
