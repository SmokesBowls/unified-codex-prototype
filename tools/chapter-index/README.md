# chapter-index: where every known name stands in the book (no model)

Index once, investigate on demand. For each chapter, this lists every Codex entry (Characters, Locations, Factions, Objects) the text names, with **Lexicon occurrence ids**. An id such as `the_ragnarok/highland_giants#w6822occ3` resolves to a line and character span in the source. Names the Codex doesn't have yet are listed separately: capitalised words that the manuscript never writes in lowercase.

An entry is a **mention**, not presence: the index never says who is physically there, who owns what, or anything else the text means.

**1. Build or update the Lexicon ledger** (cwd: EngAIn root; writes only inside `--out`; about 5 s for the manuscript):
```
PYTHONPATH=. python3 -m tier3.lexicon.manuscript ~/Downloads/obsidianburdenNov25 --out LEDGER \
  --exclusions tier3/lexicon/config/obsidianburdenNov25.exclusions.json
```
The ledger is an **unofficial Lexicon ledger with temporary ids**: occurrence ids are stable only within one ledger build and are not official identifiers. Official ids are not decided yet.

**2. Index** (cwd: this repo; writes only inside `--out`; about 9 s for all 103 chapters):
```
python3 tools/chapter-index/chapter_index.py --ledger LEDGER --out OUT [--chapter the_ragnarok/highland_giants]
```
Output per chapter: `OUT/<book>__<chapter>.md` (a readable note linking the Codex entries) and `.json` (every occurrence with line, start and end). It changes nothing in the vault.

## Objects (`object_pass.py`)

Every object a chapter mentions, as worded. The model (qwen3:8b, thinking off) only identifies; Python verifies the
words stand in the cited line, copies the surface from the text, and attaches temporary Lexicon occurrence ids
(unofficial ledger). No ranking, ownership, value or promotion into Codex records.

```
python3 tools/chapter-index/object_pass.py --ledger LEDGER_DIR --out codex_vault/Index --all
```

- cwd: this repo's root. Needs Ollama on localhost:11434 with qwen3:8b.
- Writes `Index/<NNN title>/<NNN> objects.md/.json` beside `<NNN> names.md`, and `Index/objects_run.json` (totals).
- Resumable: chapters whose `.json` has the same source sha256 and settings are skipped; failed chapters are listed and
  retried by the next run. Changing chunk, prompt or options redoes every chapter.
- In each note: `?` = model unsure; "Not found in the cited line" = model output that failed verification (kept);
  a closing note marks calls cut off at the token cap.
