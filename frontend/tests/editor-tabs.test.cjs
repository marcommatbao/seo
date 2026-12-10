const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
// Small offline CommonJS packer: production React, TipTap and actual editor source.
function bundle(entry) {
 const modules = []; const ids = new Map();
 function add(file) {
  file = fs.realpathSync(file);
  if (ids.has(file)) return ids.get(file);
  const id = modules.length; ids.set(file, id); modules.push('');
  if (file.endsWith('.css')) { modules[id] = `module.exports = {__esModule:true, default:new Proxy({}, {get:(_, key)=>key})};`; return id; }
  if (file.endsWith('.json')) { modules[id] = `module.exports=${fs.readFileSync(file, 'utf8')}`; return id; }
  let code = fs.readFileSync(file, 'utf8');
  if (/\.tsx?$/.test(file)) code = ts.transpileModule(code, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true } }).outputText;
  code = code.replace(/require\(["']([^"']+)["']\)/g, (_, name) => {
   const target = name.startsWith('@/') ? path.join(root, 'src', name.slice(2)) : name;
   let resolved; for (const suffix of ['', '.ts', '.tsx']) { try { resolved = require.resolve(target + suffix, { paths: [path.dirname(file), path.join(root, 'node_modules')] }); break; } catch {} } if (!resolved) throw new Error('Cannot bundle ' + target);
   return `require(${add(resolved)})`;
  });
  modules[id] = code; return id;
 }
 const id = add(entry);
 return `(function(){const process={env:{NODE_ENV:'production',NEXT_PUBLIC_API_URL:''}};const modules={${modules.map((code,i)=>`${i}:function(module,exports,require){${code}\n}`).join(',')}};const cache={};function require(id){if(cache[id])return cache[id].exports;const module={exports:{}};cache[id]=module;modules[id](module,module.exports,require);return module.exports}require(${id});})();`;
}
let chromium; try { ({chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright')); } catch {}
test('actual React/TipTap workspace: mounted content, undo, images, selection, keyboard, shared benchmark and zero toggle writes', {skip: !chromium && 'External Playwright required'}, async () => {
 const fixture = path.join(root, 'tests/.editor-tabs-fixture.cjs');
 fs.writeFileSync(fixture, `const React=require('react'); const {createRoot}=require('react-dom/client'); const Editor=require('../src/app/content-engine/components/ContentEditor.tsx').default;
 createRoot(document.getElementById('app')).render(React.createElement(Editor,{articleId:'123',workspaceId:'1',primaryKeyword:'kiểm tra',initialContent:'<h2>Kiểm tra</h2><p>Nội dung ban đầu.</p><img src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" alt="Ảnh đã sửa">',articleMetadata:{title:'Tiêu đề thực',meta_title:'Meta thực',meta_description:'Mô tả thực'},onRegisterSave:save=>{window.registeredSave=save},briefData:{outline:[],language:'vi'}}));`);
 let script; try { script = bundle(fixture); } finally { fs.unlinkSync(fixture); }
 const browser = await chromium.launch({headless:true, executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
 try {
  const page = await browser.newPage({viewport:{width:1366,height:1080}});
  page.setDefaultTimeout(10000);
  const errors=[]; page.on('pageerror', e=>errors.push(e.message));
  const writes=[]; const toolRequests=[];
  await page.route('**/*', route => { const req=route.request(); if(/schema|seo-copilot|suggest-internal-links/.test(req.url())) toolRequests.push({url:req.url(),method:req.method()}); if(req.method()!=='GET') writes.push(req.url()); return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({success:true,serp_benchmark:{avg_word_count:1700,provenance:{status:'observed',source:'offline-fixture',successpages:2,fetched_at:'2026-12-10T12:00:00Z'}}})}); });
  await page.setContent(`<base href="https://editor-fixture.test/"><style>${fs.readFileSync(path.join(root,'src/app/content-engine/ContentEngine.module.css'),'utf8')}</style><div id="app" class="root"></div>`);
  await page.addScriptTag({content:script});
  await page.locator('.tiptap').waitFor();
  await page.locator('.tiptap').click(); await page.keyboard.press('Control+End'); await page.keyboard.type(' UNSAVED_SENTINEL');
  const before = await page.locator('.tiptap').innerHTML();
  await page.evaluate(()=>{window.editorNode=document.querySelector('.tiptap');window.editorScroll=document.querySelector('.editorScroll');window.editorScroll.style.maxHeight='250px';window.editorScroll.scrollTop=100;window.selectionBefore=window.editorNode.editor.state.selection.toJSON();window.scrollBefore=window.editorScroll.scrollTop;});
  // Ignore the existing debounced autosave; the fixture intercepts every request.
  await page.waitForTimeout(2200); assert.ok(writes.every(url=>!url.includes('/content/score')), 'mount must not refresh benchmark'); writes.length=0;
  await page.getByRole('tab',{name:'Kiểm tra bài',exact:true}).click();
  await page.getByRole('button',{name:'Rà soát câu',exact:true}).click();
  assert.doesNotMatch(await page.locator('#workspace-panel-checks').innerText(), /Dễ đọc|đọc dễ|96|Flesch/);
  await page.getByRole('tab',{name:'Benchmark SERP',exact:true}).click();
  assert.equal(writes.length,0);
  await page.getByRole('button',{name:'Cập nhật benchmark',exact:true}).click();
  await page.getByText(/1,700 từ trung bình/).waitFor(); assert.equal(writes.length,1); writes.length=0;
  await page.getByRole('tab',{name:'Soạn thảo',exact:true}).click();
  assert.equal(await page.locator('.tiptap').innerHTML(),before);
  assert.equal(await page.evaluate(()=>window.editorNode===document.querySelector('.tiptap')),true);
  assert.equal(await page.locator('.tiptap img').count(),1);
  assert.deepEqual(await page.evaluate(()=>window.editorNode.editor.state.selection.toJSON()), await page.evaluate(()=>window.selectionBefore));
  assert.equal(await page.evaluate(()=>window.editorScroll.scrollTop),await page.evaluate(()=>window.scrollBefore));
  assert.equal(await page.evaluate(()=>typeof window.registeredSave),'function');
  await page.getByRole('tab',{name:'Soạn thảo',exact:true}).focus(); await page.keyboard.press('End');
  assert.equal(await page.getByRole('tab',{name:'Benchmark SERP',exact:true}).getAttribute('aria-selected'),'true');
  await page.getByText(/1,700 từ trung bình/).waitFor();
  await page.keyboard.press('Home'); assert.equal(await page.getByRole('tab',{name:'Soạn thảo',exact:true}).getAttribute('aria-selected'),'true');
  await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowLeft');
  assert.equal(writes.length,0);
  assert.equal(await page.locator('aside.seoSidebar').count(),0);
  for (const width of [375,768,1366,1440,1920]) {
   await page.setViewportSize({width,height:1080});
   for (const name of ['Soạn thảo','Kiểm tra bài','Benchmark SERP']) {
    await page.getByRole('tab',{name,exact:true}).click();
    const result=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,buttons:[...document.querySelectorAll('.editorToolbar button, [role=tab]')].filter(el=>el.getBoundingClientRect().width).every(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1})}));
    assert.ok(result.scroll<=result.width,JSON.stringify({width,name,...result}));assert.ok(result.buttons);
   }
  }
  assert.deepEqual(toolRequests,[], 'workspace navigation must never mount tools or fetch schema');
  await page.getByRole('tab',{name:'Kiểm tra bài',exact:true}).click();
  assert.equal(await page.getByRole('button',{name:'Copilot',exact:true}).count(),0);
  await page.getByRole('button',{name:'Công cụ bổ sung',exact:true}).click();
  assert.deepEqual(toolRequests,[], 'opening section does not choose a tool');
  await page.getByRole('button',{name:'Copilot',exact:true}).click();
  assert.equal(await page.getByRole('button',{name:'Gửi',exact:true}).count(),1);
  await page.getByRole('button',{name:'Gợi ý liên kết nội bộ',exact:true}).click();
  assert.equal(await page.getByRole('button',{name:/Phân tích Internal Links/}).count(),1);
  assert.deepEqual(toolRequests,[], 'copilot and links never auto-request');
  await page.getByRole('button',{name:'Schema',exact:true}).click();
  await page.waitForTimeout(150);
  assert.equal(toolRequests.length,1); assert.equal(toolRequests[0].method,'GET');
  assert.match(toolRequests[0].url,/\/articles\/123\/schema$/);
  await page.locator('#supplemental-editor-tools select').first().selectOption('custom_append_only');
  assert.equal(toolRequests.length,1, 'schema mode changes never generate');
  await page.getByRole('tab',{name:'Soạn thảo',exact:true}).click();
  await page.getByRole('tab',{name:'Kiểm tra bài',exact:true}).click();
  assert.equal(await page.getByRole('button',{name:'Schema',exact:true}).count(),0);
  assert.equal(toolRequests.length,1, 'returning to checks requires explicit reopen');
  await page.getByRole('tab',{name:'Soạn thảo',exact:true}).click();
  assert.equal(writes.length,0);
  await page.locator('.tiptap').click(); await page.keyboard.press('Control+z');
  assert.doesNotMatch(await page.locator('.tiptap').innerText(),/UNSAVED_SENTINEL/);
  assert.equal(await page.locator('.tiptap img').count(),1);
  assert.deepEqual(errors,[]);
 } finally {await browser.close();}
});
