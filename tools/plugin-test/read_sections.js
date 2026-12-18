// Read chosen note sections with the installed Sheetsmith reader (read-only). Usage: node read_sections.js VAULT NOTE LAYOUT
const Module = require('module'), fs = require('fs'), path = require('path');
const [vault, note, layoutName] = process.argv.slice(2);
const plugin = path.join(vault, '.obsidian/plugins/sheetsmith/main.js');
const stub = new Proxy(function () {}, { get: (t, k) => k === '__esModule' ? false : stub, apply: () => stub, construct: () => stub });
const load = Module._load; Module._load = (r, ...a) => r === 'obsidian' ? stub : load(r, ...a);
const m = new Module(plugin); m.filename = plugin; m.paths = [];
m._compile(fs.readFileSync(plugin, 'utf8') + '\n;module.exports.__ss={dt,Le};', plugin);
const S = m.exports.__ss;
const L = S.dt(fs.readFileSync(path.join(vault, 'Sheetsmith layouts', layoutName + '.sheetsmith'), 'utf8'));
const text = fs.readFileSync(path.join(vault, note), 'utf8').split(/\n---\n/).slice(1).join('\n---\n');
const sections = {}; let cur = null;
for (const line of text.split('\n')) { const h = line.match(/^## (.+?)\s*$/); if (h) { cur = h[1]; sections[cur] = []; } else if (cur) sections[cur].push(line); }
const all = []; const walk = cs => cs.forEach(c => { all.push(c); if (c.children) walk(c.children); }); walk(L.components);
for (const [label, lines] of Object.entries(sections)) {
  const c = all.find(c => c.label === label); if (!c) { console.log('NO COMPONENT for', label); continue; }
  const r = S.Le(c.type).read(lines.join('\n').trim(), c);
  console.log(label, '(' + c.type + '):', r.ok ? 'ok ' + JSON.stringify(r.value ?? r.data ?? r).slice(0, 300) : 'ERROR ' + r.error);
}
