"use strict";
(() => {
 const w = window.WORKFLOW_WORDING, page = document.body.dataset.page;
 const $ = id => document.getElementById(id);
 document.querySelectorAll('[data-word]').forEach(el => { el.textContent = w[el.dataset.word]; });
 document.querySelector('h1').textContent = w[page];
 document.querySelectorAll('nav a').forEach(a => { if (a.getAttribute('href') === (page === 'brand' ? 'index.html' : page + '.html')) a.setAttribute('aria-current', 'page'); });
 const node = (tag, text, parent) => { const el = document.createElement(tag); if (text) el.textContent = text; if (parent) parent.append(el); return el; };
 const scenario = $('scenario'), surface = $('surface'), status = $('status');
 ['normal','empty','loading','forbidden','error','partial','unknown','stale','collision'].forEach(key => { const option = node('option', w[key], scenario); option.value = key; });
 let snapshot = null, revision = 1, approved = null, claimed = false, returnFocus;
 const dialog = $('review');
 function render() {
  surface.replaceChildren(); status.textContent = scenario.value === 'normal' ? '' : w[scenario.value];
  if (['loading','forbidden','error','unknown','stale','collision'].includes(scenario.value)) { if (page === 'evidence') { node('p',w.monitor,surface); if(scenario.value==='stale')node('p',w.staleEvidence,surface); } return; }
  if (page === 'brand') brand(); else if (page === 'content') content(); else evidence();
 }
 function brand() {
  node('p',w.brandHelp,surface);
  const form = node('form','',surface); form.addEventListener('submit',e => e.preventDefault());
  const fields = ['brand_name','site_url','short_description','long_description','language','industry','regions','reviewed_claim_text'];
  const limits = [255,2048,500,8000,32,255,5119,8000];
  const values = () => Object.fromEntries([...form.querySelectorAll('input,textarea')].map(i => [i.name, i.value.trim() || null]));
  function field(key,max,parent) { const label=node('label','',parent); node('span',w[key],label); const input=node(key.includes('description') || key === 'reviewed_claim_text' ? 'textarea':'input','',label); input.name=key; input.maxLength=max; input.value=snapshot?.[key] || ''; input.setAttribute('aria-label',w[key]); }
  fields.forEach((key,i)=>field(key,limits[i],form));
  const nap=node('fieldset','',form); nap.className='wide fields'; node('legend',w.nap,nap);
  ['business_name','street_address','locality','region','postal_code','country_code','phone'].forEach((key,i)=>field(key,[255,500,255,255,32,2,32][i],nap));
  const save=node('button',w.save,form); save.type='button'; save.className='wide primary';
  save.onclick=()=>{ returnFocus=save; $('diff').textContent=w.before+'\n'+JSON.stringify(snapshot || w.missing,null,2)+'\n'+w.after+'\n'+JSON.stringify(values(),null,2); dialog.showModal(); $('confirm').onclick=()=>{snapshot=values(); dialog.close(); status.textContent=w.saved;}; };
 }
 function content() {
  node('p',w.contentHelp,surface); const rev=node('p','',surface), message=node('p','',surface);
  const label=node('label','',surface); node('span',w.body,label); const body=node('textarea','',label); body.maxLength=8000; body.value=scenario.value==='empty' ? '' : 'TEST ONLY · '+w.short_description;
  const actions=node('div','',surface); actions.className='actions';
  const approve=node('button',w.approve,actions), copy=node('button',w.copy,actions), claim=node('button',w.claim,actions), output=node('output','',surface);
  function update(){rev.textContent=w.revision+' '+revision; message.textContent=claimed?w.claimed:approved===revision?w.approved:w.draft; approve.disabled=!body.value.trim(); copy.disabled=claim.disabled=approved!==revision || !body.value.trim();}
  body.oninput=()=>{revision++;approved=null;claimed=false;output.textContent='';update();};
  approve.onclick=()=>{approved=revision;update();}; copy.onclick=()=>{output.textContent=w.copyResult+'\n'+body.value;}; claim.onclick=()=>{claimed=true;update();};update();node('p',w.claimHelp,surface);
 }
 function evidence(){[w.monitor,w.observation,w.source,w.observed,w.freshness,w.claimHelp].forEach(text=>node('p',text,surface));if(scenario.value==='partial')node('p',w.partialEvidence,surface);}
 $('cancel').onclick=()=>dialog.close(); dialog.addEventListener('close',()=>returnFocus?.focus());
 scenario.onchange=()=>{snapshot=null;revision=1;approved=null;claimed=false;if(dialog.open)dialog.close();render();};render();
})();
