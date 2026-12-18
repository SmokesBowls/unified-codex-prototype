// Evaluate JS inside the test Obsidian (debug port 9333). Usage: node cdp.mjs FILE.js  or  node cdp.mjs -e 'expr'. Prints the JSON result.
import fs from 'fs';
const src = process.argv[2] === '-e' ? process.argv[3] : fs.readFileSync(process.argv[2], 'utf8');
const page = (await (await fetch('http://127.0.0.1:9333/json/list')).json()).find(t => t.type === 'page' && t.url.startsWith('app://'));
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id !== 1) return;
  const r = d.result?.result, ex = d.result?.exceptionDetails;
  console.log(ex ? 'EXCEPTION ' + (ex.exception?.description || ex.text) : (typeof r?.value === 'string' ? r.value : JSON.stringify(r?.value, null, 1)));
  ws.close(); process.exit(0); };
ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: `(async () => { ${src} })()`, awaitPromise: true, returnByValue: true, timeout: 1800000 } }));
