# Plugin test kit

Tests Obsidian AI plugins hands-off, on a copy of a vault. Written 2026-12-15 for the plugin capability test
(report: `~/Downloads/OBSIDIAN_PLUGIN_TEST_AND_SURVEY_2026-12-15.md`).

1. Copy the vault: `rsync -a "<vault>/" WORK/vault/`. Never run this on a real vault.
2. `./start.sh WORK` starts Obsidian on the copy (virtual screen, own config dir, debug port 9333) and
   `ollama_tap.py`, a logging proxy on 11500 in front of Ollama (11434). It writes every request's model,
   options (num_ctx, temperature), size and time to `WORK/tap.log`, and request bodies to `tap.log.bodies`.
   `--allow-openrouter-headers` lets through the `HTTP-Referer` header that Agentic Chat sends; without it
   Ollama's CORS check blocks that plugin.
3. Point each plugin at `http://localhost:11500` in the copy (from cdp.mjs: set `app.plugins.plugins[id].settings`
   and call `saveSettings()`), answer the "trust this vault" prompt, and leave Restricted Mode
   (`app.plugins.setEnable(true)`).
4. Drive: `node cdp.mjs FILE.js` or `node cdp.mjs -e 'return …'` runs JS in Obsidian; `chat_drive.js` and
   `wait_quiet.js` send `agent_task.txt` to a chat panel and wait; `shot.mjs out.png` screenshots;
   `console.mjs MS 'js'` prints console and network errors (that is how the CORS failure was found).
5. Score: `python3 score_sheet.py NOTE SOURCE VAULT` checks an Ob-Scene Character note with SheetSmith's own
   reader (`read_sections.js`) plus a rough word-overlap check against the source lines.
6. Ollama's own log shows the context it really used: `journalctl -u ollama | grep -E "n_ctx_slot|truncated = 1"`.
