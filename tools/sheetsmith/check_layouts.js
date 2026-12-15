// Check Sheetsmith layouts with the vault's own Sheetsmith code (read-only; nothing is written).
// Usage: node tools/sheetsmith/check_layouts.js [vault dir] [layout files...]
//   default vault: this repo's codex_vault; default files: every layout in "<vault>/Sheetsmith layouts"
// Runs: the plugin's layout parser, its component-type check, its overlap test, the grid bounds, unique ids/labels,
// and a round trip of every value-holding component: the plugin's sample() section read back by its read().
const Module = require('module'), fs = require('fs'), path = require('path');
const vault = process.argv[2] || path.join(__dirname, '..', '..', 'codex_vault');
const plugin = path.join(vault, '.obsidian/plugins/sheetsmith/main.js');
const stub = new Proxy(function () {}, { get: (t, k) => k === '__esModule' ? false : stub, apply: () => stub, construct: () => stub });
const load = Module._load; Module._load = (r, ...a) => r === 'obsidian' ? stub : load(r, ...a);
const m = new Module(plugin); m.filename = plugin; m.paths = [];
// shortcut: reaches minified Sheetsmith 0.12.0 internals (dt, Le, Ty, Sf); a plugin update may rename them, then this throws.
m._compile(fs.readFileSync(plugin, 'utf8') + '\n;module.exports.__ss={dt,Le,Ty,Sf};', plugin);
const S = m.exports.__ss;
const dir = path.join(vault, 'Sheetsmith layouts');
const files = process.argv.length > 3 ? process.argv.slice(3)
  : fs.readdirSync(dir).filter(f => f.endsWith('.sheetsmith')).map(f => path.join(dir, f));
let problems = 0; const bad = (f, msg) => { problems++; console.log('  PROBLEM', f, '-', msg); };
for (const f of files) {
  const name = path.basename(f); let L;
  try { L = S.dt(fs.readFileSync(f, 'utf8')); } catch (e) { bad(name, 'parse: ' + e.message); continue; }
  const ids = new Set(), labels = new Set(); let n = 0, stored = 0;
  const level = (cs, width, isTabs) => {
    if (!isTabs) for (const i of S.Sf(cs)) bad(name, 'overlap: ' + cs[i].id);  // tabs share one frame by design
    for (const c of cs) {
      n++;
      const d = S.Le(c.type), t = S.Ty(c, d); if (t) bad(name, t);
      if (ids.has(c.id)) bad(name, 'duplicate id ' + c.id); ids.add(c.id);
      if (labels.has(c.label)) bad(name, 'duplicate label ' + c.label); labels.add(c.label);
      const p = c.position; if (p.col + p.width - 1 > width) bad(name, `${c.id} exceeds ${width} columns`);
      if (d && d.sample && d.read) {
        stored++;
        for (const body of [d.sample(c) ?? '', '']) { const r = d.read(body, c); if (!r.ok) bad(name, `${c.id} read: ${r.error}`); }
      }
      if (c.children) level(c.children, p.width, c.type === 'tab-set');
    }
  };
  level(L.components, L.columns ?? 12, false);
  console.log(`${name}: ${n} components, ${stored} value-holding, round trip ok`);
}
console.log(problems ? `${problems} problem(s)` : 'no problems'); process.exit(problems ? 1 : 0);
