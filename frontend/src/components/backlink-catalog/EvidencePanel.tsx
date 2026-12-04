'use client';
import { useEffect, useRef, useState } from 'react';
import { analyzeHTML, decodeHTML, EvidenceBoundary, evidenceErrorMessage } from './evidence-api';
import { FLAGS, displayUrl, parseRequest, type Envelope, type EvidenceResult } from './evidence-contracts';
import { evidenceWording as w } from './evidence-wording';
import styles from './catalog.module.css';
import { Generation } from './state';
import { createReport, downloadReport, reportable } from './evidence-report';
const initial: Envelope = { source_url:'',final_url:'',target_url:'',captured_at:null,method:'unknown',http_status:null,content_type:null,body_complete:null,truncated:null,browser_rendered:null,js_required:null,login_required:null,challenge:null };
export default function EvidencePanel({workspaceId,writer}:{workspaceId:number;writer:boolean}) {
 const [form,setForm] = useState(initial);
 const [html,setHTML] = useState<string | null>(null);
 const [result,setResult] = useState<EvidenceResult | null>(null);
 const [resultWorkspace,setResultWorkspace] = useState<number | null>(null);
 const [message,setMessage] = useState<string>('');
 const [busy,setBusy] = useState(false);
 const [consent,setConsent] = useState(false);
 const generation = useRef(new Generation());
 function begin() { const version = generation.current.next(); return new EvidenceBoundary(() => generation.current.is(version)); }
 const op = useRef<EvidenceBoundary | null>(null);
 const reader = useRef<FileReader | null>(null);
 const lock = useRef(false);
 const fileInput = useRef<HTMLInputElement>(null);
 useEffect(() => () => { generation.current.next(); op.current?.dispose(); reader.current?.abort(); },[workspaceId,writer]);
 function invalidate() { generation.current.next(); op.current?.dispose(); reader.current?.abort(); lock.current = false; setBusy(false); setResult(null); setMessage(''); setConsent(false); }
 function field<K extends keyof Envelope>(key:K,value:Envelope[K]) { invalidate(); setForm(prev => ({...prev,[key]:value})); }
 function read(file?:File) {
  invalidate(); setHTML(null);
  if (!file) return;
  if (file.size > 1000000) { setMessage(w.invalid); if(fileInput.current) fileInput.current.value=''; return; }
  const boundary = begin(); op.current=boundary;
  const r = new FileReader(); reader.current=r; lock.current=true; setBusy(true);
  r.onload=()=>{ if(!boundary.accepts()) return; try { if(!(r.result instanceof ArrayBuffer)) throw Error(); setHTML(decodeHTML(new Uint8Array(r.result))); } catch {setMessage(w.invalid); if(fileInput.current)fileInput.current.value='';} lock.current=false;setBusy(false); };
  r.onerror=()=>{if(boundary.accepts()){setMessage(w.invalid);lock.current=false;setBusy(false);}};
  r.readAsArrayBuffer(file);
 }
 async function submit() {
  if(!writer || lock.current || html===null || !consent) return;
  lock.current=true; setBusy(true);setResult(null);setMessage('');
  const boundary=begin();op.current?.dispose();op.current=boundary;
  try { const request=parseRequest({envelope:form,html});const data=await analyzeHTML(workspaceId,request,boundary.signal);if(boundary.accepts()){setResult(data);setResultWorkspace(workspaceId);} }
  catch(e){if(boundary.accepts())setMessage(evidenceErrorMessage(e));}
  finally{if(boundary.accepts()){lock.current=false;setBusy(false);}}
 }
 function exportReport() {
  if (!writer || busy || lock.current || !result || resultWorkspace !== workspaceId || !reportable(result)) return;
  try { downloadReport(createReport(workspaceId,result,new Date().toISOString())); } catch { setMessage(w.reportError); }
 }
 return <section aria-label={w.title} aria-busy={busy}>
  <h3>{w.title}</h3><p>{w.scope}</p>
  {!writer ? <p role="status">{w.readonly}</p> : <form onSubmit={e=>{e.preventDefault();void submit();}} autoComplete="off">
   <p id="evidence-privacy">{w.warning}</p>
   <div className={styles.formGrid}>
    {(['source_url','final_url','target_url'] as const).map(k=><label key={k}>{w.labels[k]}<input required type="text" maxLength={2048} value={form[k]} spellCheck={false} onChange={e=>field(k,e.target.value)}/></label>)}
    <label>{w.labels.captured_at}<input type="text" maxLength={40} placeholder="2026-12-03T10:00:00+07:00" value={form.captured_at??''} onChange={e=>field('captured_at',e.target.value||null)}/></label>
    <label>{w.labels.method}<select value={form.method} onChange={e=>field('method',e.target.value as Envelope['method'])}><option value="unknown">{w.unknown}</option><option value="GET">GET</option><option value="browser">browser</option></select></label>
    <label>{w.labels.http_status}<input type="number" min={100} max={599} step={1} value={form.http_status??''} onChange={e=>field('http_status',e.target.value===''?null:Number(e.target.value))}/></label>
    <label>{w.labels.content_type}<input maxLength={256} value={form.content_type??''} onChange={e=>field('content_type',e.target.value||null)}/></label>
    {FLAGS.map(k=><label key={k}>{w.labels[k]}<select value={form[k]===null?'unknown':String(form[k])} onChange={e=>field(k,e.target.value==='unknown'?null:e.target.value==='true')}><option value="unknown">{w.unknown}</option><option value="true">{w.yes}</option><option value="false">{w.no}</option></select></label>)}
   </div>
   <label>{w.file}<input ref={fileInput} type="file" accept=".html,.htm,text/html" aria-describedby="evidence-privacy" onClick={()=>{invalidate();setHTML(null);if(fileInput.current)fileInput.current.value='';}} onChange={e=>read(e.target.files?.[0])}/></label>
   <label><input type="checkbox" checked={consent} onChange={e=>{setResult(null);setConsent(e.target.checked);}} disabled={busy}/>{w.consent}</label>
   <div className={styles.toolbar}><button type="submit" disabled={busy||html===null||!consent}>{w.submit}</button><button type="button" onClick={()=>{invalidate();setHTML(null);if(fileInput.current)fileInput.current.value='';}}>{w.cancel}</button></div>
  </form>}
  <p role={message?'alert':'status'} aria-live="polite">{busy?w.loading:message||(!result&&writer?w.empty:'')}</p>
  {result&&resultWorkspace===workspaceId&&writer&&<div><h4>{w.states[result.state]}</h4><p>{w.scope}</p>
   <dl>{(['source_url','final_url','target_url'] as const).map(k=><div key={k}><dt>{w.labels[k]}</dt><dd>{result[k]===null?w.unknown:displayUrl(result[k])}</dd></div>)}
    <dt>{w.labels.captured_at}</dt><dd>{result.captured_at??w.unknown}</dd>
    <dt>{w.labels.method}</dt><dd>{result.method}</dd><dt>{w.labels.http_status}</dt><dd>{result.http_status??w.unknown}</dd>
    <dt>{w.labels.content_type}</dt><dd>{result.content_type??w.unknown}</dd>
    {FLAGS.map(k=><div key={k}><dt>{w.labels[k]}</dt><dd>{result[k]===null?w.unknown:result[k]?w.yes:w.no}</dd></div>)}
   </dl>
   {reportable(result)&&<><div className={styles.toolbar}><button type="button" disabled={busy} aria-describedby="evidence-report-note" onClick={exportReport}>{w.reportDownload}</button></div><p id="evidence-report-note">{w.reportNote}</p></>}
   <p>{w.parser}: {result.parser_policy} · {result.match_policy}</p><p>{result.reason??''}</p>
   <p>{result.limitations.join(' · ')}</p>
   {result.matches_truncated&&<p role="status">{w.partial}</p>}
   <ol>{result.matches.map(m=><li key={m.ordinal}><p>#{m.ordinal} · {displayUrl(m.href)}</p><p>{m.text||w.emptyAnchor}</p><p>rel: {m.rel.join(' ')||w.noRel} · nofollow: {m.nofollow?w.yes:w.no} · sponsored: {m.sponsored?w.yes:w.no} · ugc: {m.ugc?w.yes:w.no}</p><p>{m.follow_interpretation}</p></li>)}</ol>
  </div>}
 </section>;
}
