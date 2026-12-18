// Run JS in the test Obsidian and print console/network errors raised in the next N ms. Usage: node console.mjs MS 'js'
const [ms, js] = [Number(process.argv[2]), process.argv[3]];
const page = (await (await fetch('http://127.0.0.1:9333/json/list')).json()).find(t => t.type === 'page' && t.url.startsWith('app://'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const send = (method, params = {}) => ws.send(JSON.stringify({ id: ++id, method, params }));
ws.onmessage = m => { const d = JSON.parse(m.data);
  if (d.method === 'Runtime.consoleAPICalled' && /error|warn/.test(d.params.type)) console.log('CONSOLE', d.params.type, d.params.args.map(a => a.value ?? a.description ?? '').join(' ').slice(0, 400));
  if (d.method === 'Runtime.exceptionThrown') console.log('EXCEPTION', (d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text).slice(0, 400));
  if (d.method === 'Network.loadingFailed') console.log('NETFAIL', d.params.errorText, d.params.blockedReason || '', d.params.corsErrorStatus ? JSON.stringify(d.params.corsErrorStatus) : '');
  if (d.method === 'Network.requestWillBeSent' && !/^(app|data|blob):/.test(d.params.request.url)) console.log('REQ', d.params.request.method, d.params.request.url.slice(0, 120));
};
send('Runtime.enable'); send('Network.enable');
send('Runtime.evaluate', { expression: `(async()=>{${js}})()`, awaitPromise: true });
setTimeout(() => process.exit(0), ms);
