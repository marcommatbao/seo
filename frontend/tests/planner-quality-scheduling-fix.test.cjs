// Run the actual components with controlled hooks and real React rendering.
// No browser, live server, provider, scheduler or network is required.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const {renderToStaticMarkup} = require('react-dom/server');
const root = path.resolve(__dirname, '..');
function harness(file, transform = s => s) {
 const states = []; let cursor = 0; const effects = []; const toasts = [];
 const hooks = {...React, useState(initial) {
   const i = cursor++; if (!(i in states)) states[i] = typeof initial === 'function' ? initial() : initial;
   return [states[i], value => {states[i] = typeof value === 'function' ? value(states[i]) : value;}];
 }, useMemo: fn => fn(), useRef: value => ({current:value}), useEffect: fn => effects.push(fn)};
 const source = transform(fs.readFileSync(path.join(root, file), 'utf8'));
 const code = ts.transpileModule(source, {compilerOptions:{module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2020, jsx:ts.JsxEmit.ReactJSX, esModuleInterop:true}}).outputText;
 const module = {exports:{}};
 let fetcher = () => {throw Error('Unexpected network');};
 const fakeImport = name => {
   if (name === 'react') return hooks;
   if (name === 'react/jsx-runtime') return require(name);
   if (name === 'sonner') return {toast:{success:m=>toasts.push(m), error:m=>toasts.push(m)}};
   if (name === 'next/navigation') return {useSearchParams:()=>new URLSearchParams('workspace_id=2')};
   if (name.endsWith('workspaceUrl')) return {getUrlWorkspaceId:()=>2};
   if (name.endsWith('useWorkspaceContextSync')) return {useWorkspaceContextSync:()=>{}};
   if (name.endsWith('.css')) return {__esModule:true, default:new Proxy({}, {get:(_, key)=>String(key)})};
   return new Proxy({__esModule:true, default:()=>null}, {get:(obj,k)=> k in obj ? obj[k] : ()=>null});
 };
 vm.runInNewContext(code, {require:fakeImport, module, exports:module.exports, process:{env:{}},
   fetch:(...args)=>fetcher(...args), URLSearchParams, Intl, Date, console});
 return {toasts, effects, setFetch: fn=>fetcher=fn, render(props={}) {
   cursor = 0; effects.length = 0;
   return module.exports.default(props);
 }};
}
function nodes(element) {
 if (!element || typeof element !== 'object') return [];
 return [element, ...React.Children.toArray(element.props?.children).flatMap(nodes)];
}
function text(element) {return renderToStaticMarkup(element);}
const modalFile = 'src/app/content-planner/components/ContentItemModal.tsx';
const props = {item:{id:2, article_id:'actual',title:'Fixture'},workspaceId:'2',plans:[],onClose(){},onSaved(){}};
async function quality(h, status, body) {
 const calls=[];
 h.setFetch(async (url, options) => {calls.push({url, options}); return {ok:status===200,status,json:async()=>body};});
 const tree = h.render(props);
 const button = nodes(tree).find(n=>n.type==='button' && text(n).includes('Quality Check'));
 await button.props.onClick();
 assert.equal(calls.length,1); assert.equal(calls[0].options.method,'POST');
 assert.match(calls[0].url,/items\/2\/quality-check\?workspace_id=2$/);
 return text(h.render(props));
}
test('actual modal renders exact SQLite endpoint response and null scores', async()=> {
 const fixture = process.env.QUALITY_RESPONSE_FIXTURE;
 assert.ok(fixture, 'Set QUALITY_RESPONSE_FIXTURE to the response exported by the SQLite API regression');
 const response = JSON.parse(fs.readFileSync(fixture,'utf8'));
 const h = harness(modalFile);
 const html = await quality(h,200,response);
 assert.match(html,/Chưa có dữ liệu so sánh/);
 assert.match(html,/không xác định nguồn gốc AI/);
 assert.doesNotMatch(html,/NaN|undefined|0\.0%/);
 const measured = await quality(h,200,{...response,plagiarism_score:23.5});
 assert.match(measured,/23\.5%/);
 assert.match(measured,/Mở bản nháp/);
});
test('actual modal handles structured 409, legacy detail and raw failures safely', async()=> {
 for (const [status,detail,expected] of [
   [409,{code:'ARTICLE_DRAFT_REQUIRED',message:'SECRET'},/Mở bản nháp đã có/],
   [409,{code:'ARTICLE_LINK_CONFLICT',message:'SECRET'},/quản trị viên/],
   [422,{code:'ARTICLE_CONTENT_TOO_SHORT',message:'SECRET'},/50 ký tự/],
   [500,'SECRET traceback',/Hãy thử lại sau/],
   [500,{message:'SECRET'},/Hãy thử lại sau/],
   [401,'SECRET',/đăng nhập/],
 ]) {
   const h=harness(modalFile); await quality(h,status,{detail});
   assert.match(h.toasts.at(-1),expected);
   assert.doesNotMatch(h.toasts.at(-1),/SECRET|\[object Object\]|HTTP 500/);
 }
});
const engineFile = 'src/app/content-engine/page.tsx';
test('actual capability effect accepts structured + legacy hold and renders distinct disabled reasons',async()=> {
 for (const [status,body,expected] of [
   [409,{detail:{ready:false,code:'WORKSPACE_PUBLICATION_HELD'}},/Workspace chưa được cho phép xuất bản/],
   [409,{detail:'workspace_publication_held'},/Workspace chưa được cho phép xuất bản/],
   [200,{ready:false,code:'PUBLISH_WORKER_UNAVAILABLE'},/kiểm tra worker/],
   [503,{detail:'SECRET'},/Chưa xác định được/],
 ]) {
   const inner = harness(engineFile, s=>s.replace('idFromUrl ? \"editor\" : \"generator\"', '\"editor\"').replace('const [showNewsModal, setShowNewsModal] = useState(false)', 'const [showNewsModal, setShowNewsModal] = useState(true)').replace('export default function ContentEnginePage()', 'function ContentEnginePage()')+'\nexport default ContentEngineContent;');
   const calls=[]; inner.setFetch(async url=>{calls.push(url); return {ok:status===200,status,json:async()=>body};});
   inner.render();
   const effect = inner.effects.find(fn=>fn.toString().includes('scheduling-capability'));
   assert.ok(effect); effect();
   await new Promise(resolve=>setImmediate(resolve));
   const tree=inner.render(); const html=text(tree);
   assert.match(html,expected); assert.doesNotMatch(html,/SECRET/);
   const schedule=nodes(tree).find(n=>n.type==='button' && text(n).includes('📅 Đặt lịch'));
   assert.ok(schedule); assert.equal(schedule.props.disabled,true);
   assert.equal(calls.length,1);
 }
});
