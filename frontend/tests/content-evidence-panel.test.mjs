import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import ts from 'typescript';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const require = createRequire(import.meta.url);
function compile(file, overrides={}) {
  const mod=new Module(file);mod.paths=require.resolve.paths('react');
  mod.require=id=>id in overrides ? overrides[id] : require(id);
  mod._compile(ts.transpileModule(fs.readFileSync(new URL(file,import.meta.url),'utf8'),{compilerOptions:{
    module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020,jsx:ts.JsxEmit.ReactJSX,esModuleInterop:true,
  }}).outputText,file);return mod.exports;
}
const words=compile('../src/components/content-evidence/wording.ts');
let values=[];
const panel=compile('../src/components/content-evidence/EvidencePanel.tsx',{
  react:{...React,useState:()=>[values.shift(),()=>{}],useRef:()=>({current:null}),useEffect:()=>{}},
  './api':{}, './wording':words,'../../app/content-planner/ContentPlanner.module.css':{default:{evidence:'evidence'}},
}).default;
const evidence={decision:'defer',confidence:'needs_review',rationale:'Review pending',priority_reason:'Useful',content_owner:null,effort_reason:null,public_urls:[],sources:[]};
function render(state,record=null,draft=evidence) {
  values=[record,draft,state,false];
  return renderToStaticMarkup(React.createElement(panel,{workspace:2,item:4}));
}
test('loading, denied, error, conflict and unconfirmed use distinct readable messages',()=>{
  for(const state of ['loading','denied','error','conflict','unconfirmed']) {
    const html=render(state);assert.ok(html.includes(words.wording[state]));
    assert.ok(!html.includes('<textarea'));
  }
});
test('empty persisted scope provides editable form and pending review without approval',()=>{
  const html=render('ready',{version:0,evidence:null,updated_at:null});
  assert.ok(html.includes(words.wording.empty));assert.ok(html.includes(words.wording.pending));
  assert.match(html,/type="checkbox"/);assert.match(html,/disabled=""/);
});
test('partial, stale, unknown and saving retain source meaning and disable edits',()=>{
  const draft={...evidence,sources:[{kind:'cdp_needs',reference:'M0:needs',status:'stale',count:null,count_unit:'unknown',completeness:'partial',watermark:null}]};
  const html=render('saving',{version:1,evidence:draft,updated_at:null},draft);
  for(const key of ['saving','partial','stale','unknown'])assert.ok(html.includes(words.wording[key]));
  assert.match(html,/<fieldset disabled=""/);assert.ok(!html.includes('approved'));
});
