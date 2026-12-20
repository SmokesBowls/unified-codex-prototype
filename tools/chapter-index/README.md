# chapter-index: where every known name stands in the book (no model)

Index once, investigate on demand. For each chapter, this lists every Codex entry (Characters, Locations, Factions, Objects) the text names, with **Lexicon occurrence ids**. An id such as `the_ragnarok/highland_giants#w6822occ3` resolves to a line and character span in the source. Names the Codex doesn't have yet are listed separately: capitalised words that the manuscript never writes in lowercase.

An entry is a **mention**, not presence: the index never says who is physically there, who owns what, or anything else the text means.

**1. Build or update the Lexicon ledger** (cwd: EngAIn root; writes only inside `--out`; about 5 s for the manuscript):
```
PYTHONPATH=. python3 -m tier3.lexicon.manuscript ~/Downloads/obsidianburdenNov25 --out LEDGER \
  --exclusions tier3/lexicon/config/obsidianburdenNov25.exclusions.json
```
The current ledger is kept in `codex_vault/Index/_lexicon_ledger/` (see its `LEDGER.md`): use it as LEDGER and do not rebuild over it.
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

## Locations (`object_pass.py --kind locations`)

Every place a chapter mentions, named or unnamed (buildings, rooms, settlements, geographical features, regions, larger
environments), as worded. Same pass, same verification and occurrence ids as objects, with location-only additions
(objects keep their prompt, settings and results):
- Each place the model cites gets its type: structure, terrain, region, material (materials and vegetation),
  not_place or ambiguous. Named/unnamed comes from capitalisation (beyond the sentence's first word) or a Codex
  Locations match. Not-places and ambiguous ones are kept for review.
- A candidate made only of articles or punctuation (`the`, `,`) is rejected and listed.
- Text matches (the same words elsewhere in the chapter) are listed apart, untyped: evidence the words occur, not
  proof of the same place.
- A reply cut off at the token cap is asked again for the lines it never reached; lines still unread are shown in
  an "Incomplete extraction" warning at the top of the note, never treated as complete.
No coordinates, sizes or connections between places.

```
python3 tools/chapter-index/object_pass.py --ledger LEDGER_DIR --out codex_vault/Index --kind locations --chapter KEY
```

- cwd: this repo's root. Needs Ollama on localhost:11434 with qwen3:8b.
- Writes `Index/<NNN title>/<NNN> locations.md/.json` and `Index/locations_run.json`. Changes nothing else.
- Resumable like objects (`--all` continues where it stopped).

- Model (owner 2026-12-18): qwen3.5:9b at temperature 0 and presence_penalty 0 is the provisional working model for
  locations (`--model`, `--option name=value` override it); objects keep qwen3:8b and their settings. Each place
  gets a `location_ref`: its first cited occurrence, the temporary identity Pass 2 links to.

## Location descriptions (`location_description.py`, Pass 2)

Discovery (Pass 1, above) finds and types places; Pass 2 says what the text states about each one. It reads
`<NNN> locations.json`, takes every line Pass 1 cited for a place plus the paragraph before and after each, and asks
the model for phrases about that place only, by aspect (appearance, shape_size, material, terrain, vegetation, water,
light_atmosphere, structure, surroundings, spatial). Each phrase must be in the line it cites and gets its occurrence
ids. `none` is recorded as "no description"; unknown aspects, unverified phrases and unparseable replies are kept for
review; another place the model notices is a discovery candidate (marked new or already in Pass 1), never merged.
Materials and not-places are listed as not described.

```
python3 tools/chapter-index/location_description.py --ledger LEDGER_DIR --out codex_vault/Index --chapter KEY [--model TAG]
```

- cwd: this repo's root. Needs Pass 1 results for the chapter and Ollama with the locations model (qwen3.5:9b).
- Writes `Index/<NNN title>/<NNN> location descriptions.md/.json`; changes nothing else. Redone when Pass 1 results,
  the prompt or the model change.

## Environment inventory (`environment_inventory.py`, no model)

Owner 2026-12-18: the scene is the container for environmental information. This step turns the description pass
into one chapter-level inventory: every unique environmental detail once, with its occurrence id, grouped by category
(terrain, vegetation, water, structures, atmosphere and light, surroundings, materials, appearance, shape and size,
stated spatial phrases). The same source span collected for several places becomes one entry; a phrase inside a
longer one on the same line stays with it and is also shown under its own category. Pass 1 materials are included.
No place owns a detail and nothing says where it stands; scene grouping waits for scene boundaries.

```
python3 tools/chapter-index/environment_inventory.py --index codex_vault/Index --chapter-folder "036 highland giants"
```

- cwd: this repo's root; seconds. Writes `<NNN> environment.md/.json`; Pass 1 and Pass 2 files are not changed.
- Refuses when the descriptions were made from other discovery results.

## Spatial language (`spatial_pass.py`)

Direction, movement, orientation, position, distance and containment words, classified **one occurrence at a time** in
its own sentence. Lexicon finds the candidates from `spatial_vocabulary.json` (a word list is a place to look, never a
classification); the model labels each marked occurrence: direction, movement, departure, position, containment,
distance, orientation, time, other (not spatial, with a short note) or ambiguous. Python keeps only well-formed answers
for items it asked about; everything else stays `unclassified` for review. Readings are the model's, unreviewed.

```
python3 tools/chapter-index/spatial_pass.py --ledger LEDGER_DIR --out codex_vault/Index --chapter KEY [--batch 40]
```

- cwd: this repo's root. Needs Ollama on localhost:11434 with qwen3:8b.
- Writes `Index/<NNN title>/<NNN> spatial.md/.json` and `Index/spatial_run.json`. Changes nothing else.
- Editing `spatial_vocabulary.json` or the prompt redoes every chapter on the next run (settings hash).
- Deferred, not excluded (owner 2026-12-18): in, on, at, to, from, out, off, here, there, where. Many carry spatial
  meaning in phrases; they join the vocabulary after the ch036 review.
- Each reading also carries a context: physical, figurative, mental, temporal, means or ambiguous. Only a physical
  context is spatial evidence ("her voice cutting through the silence" is movement, figurative). The model also sees
  the sentence before, as context.
- `spatial_regressions.json`: owner-confirmed failures (line, surface, quote, what the reading must not or must be),
  checked after every run of their chapter and reported PASS/FAIL in the note. They are kept out of the prompt.
- Not reused: `tier3/mettaext/passroom/pass1_spatial.py` (EngAIn) labels a word by its spelling and has no
  occurrence ids; its trigger words seed the vocabulary.
