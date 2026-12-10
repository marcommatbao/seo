const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup: render } = require('react-dom/server');
const base = path.resolve(__dirname, '../src/app/content-engine');
const css = fs.readFileSync(process.env.LAYOUT_CSS || path.join(base, 'ContentEngine.module.css'), 'utf8');
const source = fs.readFileSync(path.join(base, 'components/ContentEditor.tsx'), 'utf8');
const styles = new Proxy({}, { get: (_, name) => name });
const code = ts.transpileModule(source.slice(source.indexOf('function EditorToolbar(')), { compilerOptions: { jsx: ts.JsxEmit.React, target: ts.ScriptTarget.ES2020 } }).outputText;
const Toolbar = vm.runInNewContext(`${code}\nEditorToolbar`, { React, styles });
const toolbar = render(React.createElement(Toolbar, { editor: { isActive: () => false }, briefData: {}, wordCount: 1800, targetWordCount: 2000, wordCountPct: 90, lastSavedAt: new Date(), sidebarOpen: true }));
const playwrightPath = process.env.PLAYWRIGHT_MODULE || 'playwright';
let chromium;
try { ({ chromium } = require(playwrightPath)); } catch { /* Explicit skip on machines without browser tooling. */ }
test('offline real toolbar + page CSS: intrinsic widths, local content overflow, reachable SEO/actions', { skip: !chromium && 'Set PLAYWRIGHT_MODULE to an installed Playwright package' }, async () => {
 const browser = await chromium.launch({ headless: true, ...(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE } : {}) });
 try {
  const page = await browser.newPage();
  await page.route('**/*', route => route.abort());
  for (const width of [1920, 1440, 1366, 375]) {
   for (const nav of (width === 375 ? [0] : [210, 240, 68])) {
    // AppShell main is a flex item with margin-left and no min-width:0.
    // Additional nested constraint checks responsiveness independent of viewport.
    for (const inset of [0, 180]) {
     await page.setViewportSize({ width, height: 1080 });
     await page.setContent(`<style>*{box-sizing:border-box}body{margin:0;font:16px Arial}.shell{display:flex;min-height:100vh}main{flex:1;margin-left:${nav}px}.nested{padding-right:${inset}px}${css}</style><div class="shell"><main><div class="nested"><div class="root"><div class="pageHeader"><div><h1>Content Engine</h1><div style="display:flex">AI Brief Generator ❯ Chỉnh sửa nội dung</div></div></div><div style="flex:1;position:relative"><div class="editorContainer"><div class="editorHeader"><button>Quay lại Dàn bài</button><div style="display:flex;gap:8px;align-items:center"><button>Lưu vào Planner</button><button>Lưu nháp</button><button>Xuất bản (WP)</button></div></div><div class="editorLayout"><aside class="briefSidebar"><div class="briefSidebarContent">Outline ${'heading'.repeat(60)}</div></aside><div class="editorMain">${toolbar}<div class="editorScroll"><div class="editorPaper"><div class="tiptapContent"><h1>Readable article</h1><p>${'long-url-'.repeat(160)}</p><img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='2400' height='100'%3E%3C/svg%3E" width="2400" height="100" alt="offline image"><div class="tableWrapper"><table><tr>${'<td style="min-width:200px">Table content</td>'.repeat(12)}</tr></table></div><pre>${'code'.repeat(250)}</pre></div></div></div></div><details open class="qualityDisclosure"><summary>Chất lượng & SEO</summary><aside class="seoSidebar"><h2>Kiểm tra cấu trúc bài</h2><p>${'keyword'.repeat(70)}</p><button>Kiểm tra</button></aside></details></div></div></div></div></div></main></div>`);
     if (process.env.LAYOUT_SCREENSHOT_DIR && inset === 0 && (nav === 240 || nav === 0)) await page.screenshot({ path: path.join(process.env.LAYOUT_SCREENSHOT_DIR, `editor-layout-${width}.png`), fullPage: true });
     const result = await page.evaluate(() => {
      const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.left >= -1 && r.right <= innerWidth + 1 && getComputedStyle(el).visibility !== 'hidden'; };
      const aside = document.querySelector('.seoSidebar').getBoundingClientRect();
      return { viewport: innerWidth, document: document.documentElement.scrollWidth, client: document.documentElement.clientWidth, asideRight: aside.right, buttons: [...document.querySelectorAll('button')].every(visible), localTable: [...document.querySelectorAll('.tableWrapper, .tiptapContent table')].some(el => el.scrollWidth > el.clientWidth), article: document.querySelector('.editorPaper').getBoundingClientRect().width, labels: [...document.querySelectorAll('button')].map(x => x.textContent) };
     });
     console.log(JSON.stringify({ width, nav, inset, ...result }));
     assert.ok(result.document <= result.client, JSON.stringify(result));
     assert.ok(result.asideRight <= width + 1);
     assert.ok(result.buttons, 'all toolbar and top action buttons fit horizontally');
     assert.ok(result.localTable, 'wide table remains locally scrollable');
     assert.ok(result.article <= 800);
     assert.ok(result.labels.includes('💾 Save') && result.labels.includes('Xuất bản (WP)'));
    }
   }
  }
 } finally { await browser.close(); }
});
