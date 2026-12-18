// Wait until a panel's text has not changed for 60 s (max __maxMs), then return its tail. Globals: __leafType, __out, __maxMs.
const sleep = ms => new Promise(r => setTimeout(r, ms));
const root = app.workspace.getLeavesOfType(__leafType)[0].view.containerEl;
const t = Date.now(); let last = "", since = Date.now();
while (Date.now() - t < __maxMs) { await sleep(5000);
  [...root.querySelectorAll("button")].filter(b => /^(allow|approve|yes|run|accept)( once| always)?$/i.test(b.innerText.trim())).forEach(b => b.click());
  const txt = root.innerText.replace(/Indexing vault[^\n]*/g, ""); if (txt !== last) { last = txt; since = Date.now(); } else if (Date.now() - since > 60000) break; }
return { seconds: (Date.now() - t) / 1000, wrote_note: !!app.vault.getAbstractFileByPath(__out), tail: root.innerText.replace(/Indexing vault[^\n]*/g, "").slice(-1500) };
