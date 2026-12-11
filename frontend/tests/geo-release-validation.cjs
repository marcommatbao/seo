/* Offline validation using an existing dependency tree without installing or changing it. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createRequire } = require('node:module');
const { spawnSync } = require('node:child_process');
const modules = process.env.GEO_NODE_MODULES;
if (!modules || !path.isAbsolute(modules)) throw new Error('Set GEO_NODE_MODULES to the existing absolute node_modules path');
const req = createRequire(path.join(modules, '../package.json'));
const root = path.resolve(__dirname, '..');
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'geo-release-'));
(async () => {
  try {
    const ts = req('typescript');
    for (const name of ['components/geo-prompt-sets/contracts.ts', 'components/geo-prompt-sets/api.ts', 'lib/apiFetch.ts']) {
      const output = path.join(temp, name.replace(/\.ts$/, '.js'));
      fs.mkdirSync(path.dirname(output), { recursive: true });
      fs.writeFileSync(output, ts.transpileModule(fs.readFileSync(path.join(root, 'src', name), 'utf8'), {
        compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
      }).outputText);
    }
    const loader = path.join(temp, 'loader.mjs');
    fs.writeFileSync(loader, `import {createRequire} from 'node:module';
const req=createRequire(${JSON.stringify(path.join(modules, '../package.json'))});
export async function resolve(s,c,next){if(!s.startsWith('.')&&!s.startsWith('/')&&!s.startsWith('node:')){try{return {url:new URL('file://'+req.resolve(s)).href,shortCircuit:true}}catch{}}return next(s,c)}`);
    const tests = spawnSync(process.execPath, ['--experimental-loader='+loader, '--test',
      'tests/ai-defense-lifecycle.test.mjs', 'tests/geo-prompt-sets.test.cjs'], {
      cwd: root, stdio: 'inherit', env: { ...process.env, NODE_PATH: modules, GEO_TEST_BUILD: temp },
    });
    if (tests.status !== 0) process.exitCode = 1;
    const { ESLint } = req('eslint');
    const eslint = new ESLint({ cwd: root, overrideConfigFile: true, overrideConfig: [
      ...req('eslint-config-next/core-web-vitals'), ...req('eslint-config-next/typescript'),
    ] });
    const result = await eslint.lintFiles(['src/app/ai-defense/page.tsx', 'src/app/geo-monitor/page.tsx', 'src/components/dashboard/types.ts']);
    console.log(await (await eslint.loadFormatter('stylish')).format(result));
    if (result.some(row => row.errorCount)) process.exitCode = 1;
  } finally {
    fs.rmSync(temp, { recursive: true, force: true });
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
