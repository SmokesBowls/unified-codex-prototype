// Screenshot the test Obsidian main window. Usage: node shot.mjs OUT.png
import fs from 'fs';
const page = (await (await fetch('http://127.0.0.1:9333/json/list')).json()).find(t => t.type === 'page' && t.url.startsWith('app://'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id === 1) { fs.writeFileSync(process.argv[2], Buffer.from(d.result.data, 'base64')); process.exit(0); } };
ws.send(JSON.stringify({ id: 1, method: 'Page.captureScreenshot', params: { format: 'png' } }));
