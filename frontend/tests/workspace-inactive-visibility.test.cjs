const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const source = fs.readFileSync('src/app/workspaces/page.tsx', 'utf8');
const tree = ts.createSourceFile('page.tsx', source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
function initializer(name) {
 let found;
 function visit(n) {
  if (ts.isVariableDeclaration(n) && n.name.getText(tree) === name) found = n.initializer;
  ts.forEachChild(n, visit);
 }
 visit(tree);
 assert.ok(found, name);
 return found.getText(tree);
}
test('edit form and PATCH body never inject activation; create retains server default', () => {
 const form = initializer('[form, setForm]');
 const edit = initializer('openEdit');
 const save = initializer('handleSave');
 assert.ok(!form.includes('is_active'));
 assert.ok(!edit.includes('is_active'));
 assert.ok(!save.includes('is_active'));
 assert.match(save, /Object.entries\(form\)/);
 assert.match(save, /editingWs \? "PATCH" : "POST"/);
});
test('role gate, default all filter and exact trailing slash query', () => {
 assert.match(initializer('canManageInactive'), /user\?\.role === "admin" \|\| user\?\.role === "superadmin"/);
 assert.match(source, /useState<"all" \| "active" \| "inactive">\("all"\)/);
 assert.match(initializer('fetchDashboard'), /\/api\/v1\/workspaces\/\$\{canManageInactive \? "\?include_inactive=true" : ""\}/);
 const expr = initializer('visibleWorkspaces');
 const js = ts.transpile(`const filter = (dashboard,canManageInactive,statusFilter) => ${expr};`, {target:ts.ScriptTarget.ES2020});
 const filter = new Function(`${js}; return filter;`)();
 const dashboard = {workspaces:[{id:1,is_active:true},{id:2,is_active:false}]};
 assert.deepEqual(filter(dashboard,true,'all').map(w=>w.id),[1,2]);
 assert.deepEqual(filter(dashboard,true,'active').map(w=>w.id),[1]);
 assert.deepEqual(filter(dashboard,true,'inactive').map(w=>w.id),[2]);
 assert.deepEqual(filter(dashboard,false,'all').map(w=>w.id),[1]);
});
