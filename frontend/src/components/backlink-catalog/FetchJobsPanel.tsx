'use client';
import { useEffect, useRef, useState } from 'react';
import { listJobs, getJob, getCapture, dispatchPending, fetchJobErrorMessage } from './fetchjob-api';
import { FetchIntent, changeAndReadback, epochLabel } from './fetchjob-helpers';
import { type FetchJob, type FetchCapture } from './fetchjob-contracts';
import { evidenceWriter } from './evidence-workspaces';
import { EvidenceBoundary } from './evidence-api';
import { displayUrl, FLAGS } from './evidence-contracts';
import { evidenceWording as ew } from './evidence-wording';
import { fetchJobWording as w } from './fetchjob-wording';
import styles from './catalog.module.css';
import SchedulePanel from './SchedulePanel';
type Confirmation={action:'cancel'|'revoke-terms';job:FetchJob}|{action:'dispatch'};
export default function FetchJobsPanel({workspaceId,role}:{workspaceId:number;role:string}){
 const [source,setSource]=useState(''),[target,setTarget]=useState(''),[terms,setTerms]=useState(false);
 const [jobs,setJobs]=useState<FetchJob[]|null>(null),[offset,setOffset]=useState(0);
 const [detail,setDetail]=useState<FetchJob|null>(null),[capture,setCapture]=useState<FetchCapture|null>(null);
 const [busy,setBusy]=useState(true),[message,setMessage]=useState(''),[confirmation,setConfirmation]=useState<Confirmation|null>(null);
 const [submitted,setSubmitted]=useState(false),[known,setKnown]=useState(false);
 const intent=useRef<FetchIntent|null>(null),operation=useRef<EvidenceBoundary|null>(null),lock=useRef(false);
 const writer=evidenceWriter(role);
 useEffect(()=>{
  const boundary=new EvidenceBoundary();operation.current=boundary;
  if(writer){lock.current=true;listJobs(workspaceId,role,boundary.signal).then(rows=>{if(boundary.accepts())setJobs(rows);}).catch(e=>{if(boundary.accepts())setMessage(fetchJobErrorMessage(e));}).finally(()=>{if(boundary.accepts()){lock.current=false;setBusy(false);}});}
  return()=>boundary.dispose();
 },[workspaceId,role,writer]);
 useEffect(()=>()=>{operation.current?.dispose();intent.current=null;},[]);
 async function run(task:(boundary:EvidenceBoundary)=>Promise<void>){
  if(!writer||lock.current)return;
  lock.current=true;setBusy(true);setMessage('');operation.current?.dispose();const boundary=new EvidenceBoundary();operation.current=boundary;
  try{await task(boundary);}catch(e){if(boundary.accepts())setMessage(fetchJobErrorMessage(e));}
  finally{if(boundary.accepts()){lock.current=false;setBusy(false);}}
 }
 function edit(key:'source'|'target',value:string){if(lock.current)return;if(key==='source')setSource(value);else setTarget(value);intent.current=null;setSubmitted(false);setKnown(false);setTerms(false);setDetail(null);setCapture(null);setMessage('');}
 async function refresh(page=offset){await run(async b=>{setJobs(null);setDetail(null);setCapture(null);const rows=await listJobs(workspaceId,role,b.signal,page);if(b.accepts()){setJobs(rows);setOffset(page);}});}
 async function submit(){await run(async b=>{
  if(!terms)return;
  let pending=intent.current;
  if(!pending){try{pending=new FetchIntent(workspaceId,source,target,terms);intent.current=pending;}catch{setMessage(w.invalid);return;}}
  setDetail(null);setCapture(null);
  try{const job=await pending.submit(role,b.signal);if(b.accepts()){setDetail(job);setMessage(w.accepted);}}
  catch(e){if(b.accepts())setMessage(pending.submitted?w.ambiguous+' '+fetchJobErrorMessage(e):fetchJobErrorMessage(e));}
  finally{if(b.accepts()){setSubmitted(pending.submitted);setKnown(!!pending.knownJobID);}}
 });}
 async function confirm(){const chosen=confirmation;if(!chosen)return;await run(async b=>{
  setConfirmation(null);setDetail(null);setCapture(null);
  try{if(chosen.action==='dispatch'){const result=await dispatchPending(workspaceId,role,b.signal);if(b.accepts())setMessage(`${w.dispatchDone} ${result.examined} / ${result.dispatched}`);}
  else{const job=await changeAndReadback(workspaceId,role,chosen.job.id,chosen.action,b.signal);if(b.accepts()){setDetail(job);setMessage(w.actionDone);}}}
  catch(e){if(b.accepts())setMessage(w.ambiguous+' '+fetchJobErrorMessage(e));}
 });}
 if(!writer)return <p role="status">{w.readonly}</p>;
 return <section aria-label={w.title} aria-busy={busy}>
  <h3>{w.title}</h3><p>{w.scope}</p><p><button type="button" onClick={()=>{const panel=document.getElementById('fetch-schedules');panel?.focus();panel?.scrollIntoView();}}>{w.schedules}</button></p>
  <form autoComplete="off" onSubmit={e=>{e.preventDefault();void submit();}}>
   <p id="fetchjob-privacy">{w.warning}</p>
   <fieldset disabled={busy||confirmation!==null}><div className={styles.formGrid}>
    <label>{w.source}<input required type="text" maxLength={2048} spellCheck={false} value={source} aria-describedby="fetchjob-privacy" onChange={e=>edit('source',e.target.value)}/></label>
    <label>{w.target}<input required type="text" maxLength={2048} spellCheck={false} value={target} aria-describedby="fetchjob-privacy" onChange={e=>edit('target',e.target.value)}/></label>
   </div><label><input type="checkbox" checked={terms} disabled={submitted} onChange={e=>{if(lock.current)return;setTerms(e.target.checked);intent.current=null;}}/>{w.terms}</label>
   <button type="submit" disabled={!terms||submitted}>{w.create}</button></fieldset>
  </form>
  {submitted&&<p>{w.blockedIntent} {w.newIntent}</p>}
  <div className={styles.toolbar}>
   <button type="button" disabled={busy||confirmation!==null} onClick={()=>void refresh()}>{w.refresh}</button>
   {known&&<button type="button" disabled={busy||confirmation!==null} onClick={()=>void run(async b=>{setDetail(null);setCapture(null);const row=await intent.current!.readback(role,b.signal);if(b.accepts()){setDetail(row);setMessage(w.accepted);}})}>{w.detail} (ID)</button>}
   <button type="button" disabled={busy||confirmation!==null} onClick={()=>setConfirmation({action:'dispatch'})}>{w.dispatch}</button>
  </div>
  <p role="status" aria-live="polite">{busy?w.busy:''}</p><p role="alert">{message}</p>
  {confirmation&&<fieldset><legend>{confirmation.action==='dispatch'?w.confirmDispatch:confirmation.action==='cancel'?w.confirmCancel:w.confirmRevoke}</legend>
   {'job'in confirmation&&<p>{confirmation.job.id} · {displayUrl(confirmation.job.source_url)} → {displayUrl(confirmation.job.target_url)}</p>}
   <button type="button" autoFocus disabled={busy} onClick={()=>setConfirmation(null)}>{w.back}</button><button type="button" disabled={busy} onClick={()=>void confirm()}>{w.confirm}</button>
  </fieldset>}
  {jobs===null?<p role="status">{busy?w.busy:w.network}</p>:jobs.length===0?<p>{w.empty}</p>:<ol>{jobs.map(job=><li key={job.id}>
   <p>{job.id} · {w.states[job.state]} · {epochLabel(job.created_at)}</p><p>{displayUrl(job.source_url)} → {displayUrl(job.target_url)}</p>
   <button type="button" disabled={busy||confirmation!==null} onClick={()=>void run(async b=>{setDetail(null);setCapture(null);const row=await getJob(workspaceId,role,job.id,b.signal);if(b.accepts())setDetail(row);})}>{w.detail}</button>
  </li>)}</ol>}
  <div className={styles.toolbar}><button type="button" disabled={busy||confirmation!==null||offset===0} onClick={()=>void refresh(Math.max(0,offset-20))}>{w.previous}</button><span>{w.page}: {offset+1} · {w.count}: {jobs===null?w.unknown:jobs.length}</span><button type="button" disabled={busy||confirmation!==null||jobs?.length!==20||offset>=10000} onClick={()=>void refresh(offset+20)}>{w.next}</button></div>
  {detail&&<article><h4>{detail.id} · {w.states[detail.state]}</h4>
   <p>{displayUrl(detail.source_url)} → {displayUrl(detail.target_url)}</p><p>SHA-256: {detail.target_digest}</p><p>{w.attempts}: {detail.attempts} · {w.updated}: {epochLabel(detail.updated_at)} · {w.lease}: {detail.lease_until===null?w.unknown:epochLabel(detail.lease_until)}</p>
   <p>{detail.reason?(w.reasons[detail.reason as keyof typeof w.reasons]??w.reasonUnknown):''}</p>
   <p>{w.terms} {detail.terms_reviewed?ew.yes:ew.no}</p>
   {(detail.state==='queued'||detail.state==='running')&&<><p>{w.queued}</p><button type="button" disabled={busy||confirmation!==null} onClick={()=>setConfirmation({action:'cancel',job:detail})}>{w.cancel}</button></>}
   {detail.terms_reviewed&&<button type="button" disabled={busy||confirmation!==null} onClick={()=>setConfirmation({action:'revoke-terms',job:detail})}>{w.revoke}</button>}
   {detail.capture_id&&<button type="button" disabled={busy||confirmation!==null} onClick={()=>void run(async b=>{setCapture(null);const row=await getCapture(workspaceId,role,detail.capture_id!,detail.id,b.signal);if(b.accepts())setCapture(row);})}>{w.capture}</button>}
  </article>}
  {capture&&<article><h4>{w.result}: {ew.states[capture.result.state]}</h4><p>{w.unverified}</p>
   <dl><dt>{w.stored}</dt><dd>{epochLabel(capture.stored_at)}</dd><dt>{w.captured}</dt><dd>{capture.result.captured_at??w.unknown}</dd><dt>{w.method}</dt><dd>{capture.transport_method} · {capture.result.method}</dd>
    {(['source_url','final_url','target_url'] as const).map(k=><div key={k}><dt>{ew.labels[k]}</dt><dd>{capture.result[k]===null?w.unknown:displayUrl(capture.result[k])}</dd></div>)}
    {FLAGS.map(k=><div key={k}><dt>{ew.labels[k]}</dt><dd>{capture.result[k]===null?w.unknown:capture.result[k]?ew.yes:ew.no}</dd></div>)}
   </dl><p>{capture.result.parser_policy} · {capture.result.match_policy}</p><p>{ew.labels.http_status}: {capture.result.http_status??w.unknown} · {ew.labels.content_type}: {capture.result.content_type??w.unknown}</p>
   <p>{capture.result.reason?(w.resultReasons[capture.result.reason as keyof typeof w.resultReasons]??w.reasonUnknown):''}</p>{capture.result.matches_truncated&&<p>{w.partial}</p>}
   <ol>{capture.result.matches.map(m=><li key={m.ordinal}><p>{displayUrl(m.href)}</p><p>{m.text||ew.emptyAnchor}</p><p>rel: {m.rel.join(' ')||ew.noRel} · nofollow: {m.nofollow?ew.yes:ew.no} · sponsored: {m.sponsored?ew.yes:ew.no} · ugc: {m.ugc?ew.yes:ew.no}</p><p>{w.followNote}</p></li>)}</ol>
  </article>}
  <SchedulePanel workspaceId={workspaceId} role={role}/>
 </section>;
}
