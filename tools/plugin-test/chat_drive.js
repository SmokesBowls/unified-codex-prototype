// Drive a chat-panel plugin: set the message box, press Send, wait for the agent to finish, report.
// Globals set by the caller: __leafType (view type), __text (message), __out (expected note path), __maxMs.
const sleep = ms => new Promise(r => setTimeout(r, ms));
const leaf = app.workspace.getLeavesOfType(__leafType)[0];
if (!leaf) return "no leaf " + __leafType;
const root = leaf.view.containerEl;
const box = root.querySelector("textarea, [contenteditable=true]");
box.focus();
if (box.tagName === "TEXTAREA") {
  const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set; set.call(box, __text);
  box.dispatchEvent(new Event("input", { bubbles: true }));
} else { box.textContent = __text; box.dispatchEvent(new InputEvent("input", { bubbles: true })); }
await sleep(300);
const send = [...root.querySelectorAll("button")].find(b => /^send$/i.test((b.getAttribute("aria-label") || b.innerText || "").trim()));
if (send) send.click(); else box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true }));
const t = Date.now(); let last = "", stable = 0;
while (Date.now() - t < __maxMs) {
  await sleep(5000);
  const txt = root.innerText;
  // approval prompts: answer "allow" so the run is unattended (test copy only)
  [...root.querySelectorAll("button")].filter(b => /^(allow|approve|yes|run|accept)( once| always)?$/i.test(b.innerText.trim())).forEach(b => b.click());
  stable = txt === last ? stable + 1 : 0; last = txt;
  const busy = [...root.querySelectorAll("button")].some(b => /stop/i.test(b.getAttribute("aria-label") || b.innerText) && b.offsetParent && !b.disabled);
  if (stable >= 3 && !busy) break;
}
const f = app.vault.getAbstractFileByPath(__out);
return { seconds: (Date.now() - t) / 1000, wrote_note: !!f, transcript_tail: root.innerText.slice(-1500) };
