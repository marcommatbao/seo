const fs = require('node:fs');
const assert = require('node:assert/strict');
const ts = require('../../frontend/node_modules/typescript');
const input = fs.readFileSync('frontend/src/app/content-engine/components/imageContext.ts', 'utf8');
const mod = {exports: {}};
new Function('module', 'exports', ts.transpileModule(input, {compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020}}).outputText)(mod, mod.exports);
const {imageSections} = mod.exports;
const {Schema} = require('node:module').createRequire(require('node:path').resolve('frontend/package.json'))('@tiptap/pm/model');
const schema = new Schema({nodes: {
  doc: {content: 'block*'}, text: {group: 'inline'},
  heading: {group: 'block', content: 'inline*', attrs: {level: {default: 1}}},
  paragraph: {group: 'block', content: 'inline*'},
  evidence: {group: 'block', content: 'block*'},
  image: {group: 'block', attrs: {alt: {default: ''}}},
}});
const h = (text, level) => schema.node('heading', {level}, schema.text(text));
const p = text => schema.node('paragraph', null, schema.text(text));
const nodes = [h('Title', 1), p('Intro'), h('Same', 2), p('NS change admin@example.com'),
  schema.node('evidence', null, [p('HIDDEN EVIDENCE')]), schema.node('image', {alt: 'PRIVATE ALT'}),
  h('Nested', 3), p('DNS records'), h('Same', 2), p('MX ' + 'x'.repeat(3000)), h('Next', 1), p('Outside')];
const doc = schema.node('doc', null, nodes);
const sections = imageSections(doc);
assert.equal(sections[0].context, 'Intro\nNS change [redacted]\nDNS records\nMX ' + 'x'.repeat(2000 - 'Intro\nNS change [redacted]\nDNS records\nMX '.length));
assert.equal(sections[1].context, 'NS change [redacted]\nDNS records');
assert.equal(sections[3].context.length, 2000);
assert(!sections[3].context.includes('Outside'));
assert.notEqual(sections[1].index, sections[3].index);
assert.equal(sections[2].context, 'DNS records');
assert(!sections[1].context.includes('admin@example.com'));
console.log('PASS: first title, nested boundary, duplicate headings, body context, redaction, 2000-character bound');

assert(!sections.some(s => /HIDDEN EVIDENCE|PRIVATE ALT/.test(s.context)));
