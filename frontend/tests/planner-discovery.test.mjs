import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Module, { createRequire } from 'node:module';
import ts from 'typescript';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
const require = createRequire(import.meta.url);
function compile(file, overrides={}) {
 const mod=new Module(file); mod.paths=require.resolve.paths('react');
 mod.require=id=>id in overrides ? overrides[id] : require(id);
 mod._compile(ts.transpileModule(fs.readFileSync(new URL(file,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020,jsx:ts.JsxEmit.ReactJSX,esModuleInterop:true}}).outputText,file); return mod.exports;
}
const words=compile('../src/app/content-planner/wording.ts');
const backlog=compile('../src/app/content-planner/backlog.ts');
let previewState={limit:3,expanded:true,toggle:()=>{}};
const Calendar=compile('../src/app/content-planner/components/CalendarTab.tsx',{
 react:{...React,useMemo:f=>f(),useRef:()=>({current:null})},
 '@fullcalendar/react':()=>null,'@fullcalendar/daygrid':{},'@fullcalendar/interaction':{},
 '../backlog':backlog, '../useBacklogPreview':{useBacklogPreview:()=>previewState},
 '../wording':words,'../ContentPlanner.module.css':{__esModule:true,default:new Proxy({}, {get:(_,key)=>key})},
}).default;
function nodes(tree, predicate) {
 if (!tree || typeof tree!=='object') return [];
 return [...(predicate(tree)?[tree]:[]),...React.Children.toArray(tree.props?.children).flatMap(x=>nodes(x,predicate))];
}
const items=[1,2,3].map(id=>({id:String(id),title:`Pilot ${id}`,status:'writing',article_id:id,plan_id:'pilot',workspace_id:2,publish_date:null,deadline:null}));
test('renders all three filtered unscheduled titles, status and named actions; excludes dated items',()=>{
 const calls=[];const tree=Calendar({items:[...items,{...items[0],id:'dated',title:'Scheduled',publish_date:'2026-12-12'},{...items[0],id:'deadline',title:'Deadline',deadline:'2026-12-13'}],month:'2026-12',onItemClick:(...a)=>calls.push(a),onShowList:()=>calls.push('list')});
 const html=renderToStaticMarkup(tree);
 for(const item of items) assert.ok(html.includes(item.title));
 assert.ok(!html.includes('Scheduled'));assert.ok(!html.includes('Deadline'));assert.ok(html.includes('Đang viết'));assert.ok(!html.includes('>writing<'));assert.ok(!html.includes('>idea<'));assert.equal(nodes(tree,n=>n.type==='li').length,3);assert.match(html,/unscheduledCount">3</);assert.match(html,/unscheduledTitleButton/);assert.ok(html.includes('Chưa lên lịch'));
 const buttons=nodes(tree,n=>n.type==='button');
 buttons.find(n=>n.props['aria-label']==='Xem brief: Pilot 1').props.onClick();
 buttons.find(n=>n.props['aria-label']==='Căn cứ & đánh giá: Pilot 1').props.onClick();
 assert.deepEqual(calls[0],[items[0],'brief']);assert.deepEqual(calls[1],[items[0],'evidence']);
 buttons.find(n=>n.props.children==='Pilot 1').props.onClick();assert.deepEqual(calls[2],[items[0]]);
 buttons.find(n=>n.props.className==='unscheduledListLink').props.onClick();assert.equal(calls[3],'list');
});
test('empty filtered scope keeps section and list navigation discoverable',()=>{
 const html=renderToStaticMarkup(Calendar({items:[],month:'2026-12'}));
 assert.ok(html.includes(words.plannerWording.unscheduledEmpty));assert.ok(html.includes(words.plannerWording.viewAll(0)));
});
test('page keeps workspace and plan server filters, updates filter dependencies and wires modal tab',()=>{
 const page=fs.readFileSync(new URL('../src/app/content-planner/page.tsx',import.meta.url),'utf8');
 for(const text of ['workspace_id: wsId','params.set("plan_id", currentPlanId)','[currentPlanId, wsId, filters, setError]','initialTab={initialTab}','setInitialTab("info")']) assert.ok(page.includes(text));
 const modal=fs.readFileSync(new URL('../src/app/content-planner/components/ContentItemModal.tsx',import.meta.url),'utf8');
 assert.ok(modal.includes('initialTab = "info"'));assert.ok(modal.includes('useState<ContentItemTab>(initialTab)'));
});
test('manual title/note and h2/note plus generated text/notes render as safe text documents',()=>{
 const {briefDocument}=compile('../src/components/ContentPlanner/briefDocument.ts');
 const doc=briefDocument({title_suggestions:['Pilot'],outline:[{title:'Manual',note:'Source S1'},{h2:'Answer',note:'<img onerror=bad>'},{type:'H3',text:'Generated',notes:'Review',children:[{text:'Child'}]}]});
 const text=JSON.stringify(doc);
 for(const value of ['Manual','Source S1','Answer','<img onerror=bad>','Generated','Review','Child']) assert.ok(text.includes(value));
 assert.ok(doc.content.every(n=>n.content[0].type==='text'));
});
test('native selects use scoped dark menus with readable contrast',()=>{
 const css=fs.readFileSync(new URL('../src/app/content-planner/ContentPlanner.module.css',import.meta.url),'utf8');
 assert.match(css,/\.plannerControls select option/);assert.match(css,/\.planSelector option/);assert.match(css,/color-scheme: dark/);
 const luminance=h=>{const v=h.match(/../g).map(x=>parseInt(x,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return v[0]*.2126+v[1]*.7152+v[2]*.0722;};
 assert.ok((luminance('e2e2e2')+.05)/(luminance('1a1a1a')+.05)>7);
});
test('modal actually renders initial brief/evidence tab; default is info',()=>{
 const Modal=compile('../src/app/content-planner/components/ContentItemModal.tsx',{
 '@/components/draft-review/DraftReviewPanel':()=>React.createElement('p',null,'Draft review'),
 '@/components/ContentPlanner/BriefGeneratorForm':()=>React.createElement('p',null,'Stored brief'),
 '@/components/content-evidence/EvidencePanel':()=>React.createElement('p',null,'Source S1'),
 '@/components/content-evidence/wording':{wording:{title:'Căn cứ & đánh giá'}},
 '../ContentPlanner.module.css':{},
 }).default;
 const props={item:items[0],workspaceId:'2',plans:[],onClose:()=>{},onSaved:()=>{}};
 assert.ok(renderToStaticMarkup(React.createElement(Modal,{...props,initialTab:'brief'})).includes('Stored brief'));
 assert.ok(renderToStaticMarkup(React.createElement(Modal,{...props,initialTab:'evidence'})).includes('Source S1'));
 assert.ok(renderToStaticMarkup(React.createElement(Modal,props)).includes('Ngày đăng'));
});
test('AIEditor receives manual brief document containing visible heading and source note',()=>{
 const document=compile('../src/components/ContentPlanner/briefDocument.ts');
 let received;
 const Editor=compile('../src/components/ContentPlanner/AIEditor.tsx',{
 react:{...React,useEffect:()=>{}},
 '@tiptap/react':{useEditor:options=>{received=options.content;return {isActive:()=>false,getText:()=>'',storage:{characterCount:{characters:()=>0,words:()=>0}}};},EditorContent:()=>React.createElement('div',null,received.content.map((n,i)=>React.createElement(n.type==='heading'?'h2':'p',{key:i},n.content[0].text)))},
 '@tiptap/starter-kit':{},'@tiptap/extension-placeholder':{configure:()=>({})},'@tiptap/extension-character-count':{configure:()=>({})},'./briefDocument':document,
 }).default;
 const html=renderToStaticMarkup(React.createElement(Editor,{brief:{outline:[{heading:'Manual heading',notes:'Source S1 <script>alert(1)</script>'}]}}));
 assert.ok(html.includes('Manual heading'));assert.ok(html.includes('Source S1'));assert.ok(!html.includes('<script>'));
});

test('long titles wrap in scoped cards and responsive CSS keeps accessible controls',()=>{
 const title='Một tiêu đề bài viết rất dài '.repeat(15);
 const html=renderToStaticMarkup(Calendar({items:[{...items[0],title}],month:'2026-12'}));
 assert.ok(html.includes(title));assert.match(html,/class="unscheduledTitleButton"/);
 const css=fs.readFileSync(new URL('../src/app/content-planner/ContentPlanner.module.css',import.meta.url),'utf8');
 for(const rule of [/min-width: 768px/,/min-width: 1200px/,/repeat\(2, minmax\(0, 1fr\)\)/,/repeat\(3, minmax\(0, 1fr\)\)/,/overflow-wrap: anywhere/,/-webkit-line-clamp: 3/,/min-height: 44px/,/button:focus-visible/,/prefers-reduced-motion: reduce/]) assert.match(css,rule);
 const lum=h=>{const c=h.match(/../g).map(x=>parseInt(x,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return c[0]*.2126+c[1]*.7152+c[2]*.0722;};
 for(const foreground of ['ababab','e2e2e2','63b0bd']) assert.ok((lum(foreground)+.05)/(lum('222222')+.05)>=4.5);
});

const fixture30=Array.from({length:30},(_,i)=>({...items[0],id:String(i+1).padStart(2,'0'),title:`Fixture ${i+1}`,content_type:'blog',priority:'medium',word_count_pct:0,updated_at:`2026-12-${String(i+1).padStart(2,'0')}T00:00:00Z`}));
test('30 fixture items render only responsive preview slice with full filtered count',()=>{
 for(const [limit,count] of [[3,3],[2,2],[1,1]]) {
  previewState={limit,expanded:true,toggle:()=>{}};
  const html=renderToStaticMarkup(Calendar({items:fixture30,month:'2026-12'}));
  assert.equal((html.match(/class="unscheduledCard"/g)||[]).length,count);
  assert.ok(html.includes(`Đang hiển thị ${count}/30 bài`));
  assert.ok(html.includes('Xem tất cả 30 bài'));assert.ok(html.includes('Fixture 30'));
 }
 previewState={limit:3,expanded:false,toggle:()=>{}};
 const html=renderToStaticMarkup(Calendar({items:fixture30,month:'2026-12'}));
 assert.ok(html.includes('aria-expanded="false"'));assert.ok(html.includes('aria-controls="planner-backlog-preview"'));
 assert.ok(!html.includes('class="unscheduledCard"'));
 previewState={limit:3,expanded:true,toggle:()=>{}};
});
test('latest timestamp respects timezone, created fallback, deterministic equal IDs and unknown dates last stable',()=>{
 const rows=[
  {id:'unknownB'}, {id:'b',updated_at:'2026-12-02T07:00:00+07:00'},
  {id:'a',updated_at:'2026-12-02T00:00:00Z'},
  {id:'fallback',updated_at:'invalid',created_at:'2026-12-01T00:00:00Z'},
  {id:'unknownA',updated_at:'invalid'},
 ];
 assert.deepEqual(backlog.latestFirst(rows).map(x=>x.id),['a','b','fallback','unknownB','unknownA']);
 assert.equal(rows[0].id,'unknownB');
 assert.deepEqual([backlog.previewLimit(true,true),backlog.previewLimit(false,true),backlog.previewLimit(false,false)],[3,2,1]);
});
test('collapse storage is scoped to workspace and plan and tolerates denied access',()=>{
 const values=new Map();globalThis.localStorage={getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v)};
 assert.equal(backlog.readExpanded('[1,1]'),true);
 backlog.writeExpanded('[1,1]',false);
 assert.equal(backlog.readExpanded('[1,1]'),false);assert.equal(backlog.readExpanded('[1,2]'),true);assert.equal(backlog.readExpanded('[2,1]'),true);
 globalThis.localStorage={getItem:()=>{throw Error('denied')},setItem:()=>{throw Error('denied')}};
 assert.equal(backlog.readExpanded('denied'),true);assert.doesNotThrow(()=>backlog.writeExpanded('denied',false));
 delete globalThis.localStorage;
});
test('List reuses TanStack pagination: renders ten of 30, searchable scope chip, direct brief/evidence',()=>{
 const List=compile('../src/app/content-planner/components/ListView.tsx',{
  '../wording':words,'../ContentPlanner.module.css':{},
 }).default;
 const html=renderToStaticMarkup(React.createElement(List,{items:fixture30,unscheduledOnly:true,onItemClick:()=>{},onCreateItem:()=>{}}));
 assert.ok(html.includes('Đang hiển thị 10/30 bài'));assert.ok(html.includes('Trang 1/3'));
 assert.ok(html.includes('Bỏ lọc chưa lên lịch'));assert.ok(html.includes('Tìm tiêu đề, từ khóa'));
 assert.ok(html.includes('Fixture 10'));assert.ok(!html.includes('Fixture 11'));
 assert.ok(html.includes('Xem brief: Fixture 1'));assert.ok(html.includes('Căn cứ &amp; đánh giá: Fixture 1'));
});
test('partial loaded coverage never claims all items',()=>{
 const html=renderToStaticMarkup(Calendar({items:fixture30,month:'2026-12',complete:false}));
 assert.ok(html.includes(words.plannerWording.partialCoverage));assert.ok(html.includes('Xem 30 bài đã tải'));assert.ok(!html.includes('Xem tất cả'));
});
test('scope transfer preserves upstream filters, date exclusions, page resets and bulk safety guards',()=>{
 const page=fs.readFileSync(new URL('../src/app/content-planner/page.tsx',import.meta.url),'utf8');
 assert.ok(page.includes('setUnscheduledScope(JSON.stringify([wsId, currentPlanId]))'));
 assert.ok(page.includes('latestFirst(items.filter(isUnscheduled))'));
 assert.ok(page.includes('params.set("content_type", filters.page_type)'));
 for(const row of [{publish_date:'2026-12-01'},{deadline:'2026-12-01'},{publish_date:'2026-12-01',deadline:'2026-12-01'}]) assert.equal(backlog.isUnscheduled(row),false);
 assert.equal(backlog.isUnscheduled({}),true);
 const list=fs.readFileSync(new URL('../src/app/content-planner/components/ListView.tsx',import.meta.url),'utf8');
 assert.ok(list.includes('getToggleAllPageRowsSelectedHandler'));
 assert.ok(list.includes('pageRows.filter(row => row.getIsSelected()).map(row => row.id)'));
 assert.ok(list.includes('table.setPageIndex(0)'));assert.ok(list.includes('if (!selectedIds.length) return'));
 assert.ok(page.includes('key={JSON.stringify([wsId, currentPlanId, filters, unscheduledScope])}'));
});
test('responsive hook hydrates without cards, responds to media changes, toggles with denied storage',()=>{
 let server=true,refs=[],refIndex=0,subscriptions=[];
 const events=new Map();let desktop=false,tablet=false;
 const media=new Map(['(min-width: 1200px)','(min-width: 768px)'].map(query=>[query,{get matches(){return query.includes('1200')?desktop:tablet},addEventListener:(_,fn)=>events.set(query,fn),removeEventListener:()=>{}}]));
 globalThis.window={matchMedia:q=>media.get(q),addEventListener:(e,fn)=>events.set(e,fn),removeEventListener:()=>{},dispatchEvent:e=>events.get(e.type)?.()};
 globalThis.localStorage={getItem:()=>{throw Error('denied')},setItem:()=>{throw Error('denied')}};
 const hook=compile('../src/app/content-planner/useBacklogPreview.ts',{
  './backlog':backlog,
  react:{useCallback:fn=>fn,useRef:value=>refs[refIndex++]??(refs[refIndex-1]={current:value}),useSyncExternalStore:(subscribe,snapshot,ssr)=>{subscriptions.push(subscribe);return server?ssr():snapshot();}},
 }).useBacklogPreview;
 const render=scope=>{refIndex=0;return hook(scope)};
 assert.deepEqual([render('a').limit,render('a').expanded],[0,false]);
 server=false;assert.equal(render('a').limit,1);assert.equal(render('a').expanded,true);
 tablet=true;assert.equal(render('a').limit,2);desktop=true;assert.equal(render('a').limit,3);
 let notified=0;const cleanup=subscriptions[0](()=>notified++);events.get('(min-width: 1200px)')();assert.equal(notified,1);cleanup();
 render('a').toggle();assert.equal(render('a').expanded,false);assert.equal(render('b').expanded,true);
 delete globalThis.window;delete globalThis.localStorage;
});
test('real TanStack rows paginate/search and select only current page',()=>{
 const {createTable,getCoreRowModel,getFilteredRowModel,getPaginationRowModel}=require('@tanstack/react-table');
 let state={pagination:{pageIndex:0,pageSize:10},globalFilter:'',rowSelection:{}};
 const table=createTable({data:fixture30,columns:[{accessorKey:'title'}],state,getRowId:r=>r.id,getCoreRowModel:getCoreRowModel(),getFilteredRowModel:getFilteredRowModel(),getPaginationRowModel:getPaginationRowModel(),onStateChange:updater=>{state=typeof updater==='function'?updater(state):updater;table.setOptions(o=>({...o,state}));}});
 table.toggleAllPageRowsSelected(true);assert.equal(table.getRowModel().rows.filter(r=>r.getIsSelected()).length,10);
 table.nextPage();assert.equal(table.getRowModel().rows.filter(r=>r.getIsSelected()).length,0);
 table.setGlobalFilter('Fixture 30');table.setPageIndex(0);
 assert.deepEqual(table.getRowModel().rows.map(r=>r.original.title),['Fixture 30']);assert.equal(table.getRowModel().rows.filter(r=>r.getIsSelected()).length,0);
});
