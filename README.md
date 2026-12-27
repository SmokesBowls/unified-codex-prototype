# Unified Codex prototype (Godex + Ob-Scene + Obsidian)

**Status:** working authoring prototype, built 2026-12-01.

**Isolation:** a new, isolated workspace. Nothing in Godex, Ob-Scene, EngAIn, the Downloads vault or the mnt/not editorial vault was modified.

**Scope:** Chapter 030 only, built from `/mnt/data-drive/EngAIn_Recovery/CH030_WORLD_REGISTRIES_DOWNLOADS/`.

**Manuscript source:** EngAIn's active vault, `/home/mytruelove/Downloads/obsidianburdenNov25`. It is resolved by EngAIn's own `resolve_active_vault()`, never hard-coded.

## Use it

```bash
cd /mnt/data-drive/Ob-Scene-EngAIn/unified-codex-prototype

# validate + compile the vault to JSON (Obsidian not needed or running)
python3 -m codex compile codex_vault --out out/codex_export.json
python3 -m codex validate codex_vault

# read historical Godex/MythTech @tag files into the same record shape (read-only)
python3 -m codex legacy "<file.md>"

# tests (17)
python3 -m pytest -q -p no:cacheprovider tests

# regenerate the vault from the registry dataset (deletes only notes marked codex_generated: true)
python3 build/import_registry.py /mnt/data-drive/EngAIn_Recovery/CH030_WORLD_REGISTRIES_DOWNLOADS codex_vault --replace-generated

# linked reading copy of a chapter: same text, entry names become [[links]]; manuscript is only read.
# Overwrites the output file; prints mentions per entry, entries never matched, and unlinked capitalised words.
python3 build/link_reading_copy.py /home/mytruelove/Downloads/obsidianburdenNov25/book_06_the_ragnarok/030_ummade_army.md codex_vault codex_vault/Reading/030_ummade_army.md

# Stage 1 subject stubs. Discovery is the goblin preset "subject discovery" (tools/subject-discovery.md -> _AI/Subjects/<ch> candidates.md).
# This creates near-empty notes for new subjects only (subject_type, not category: the compiler ignores them).
# It reuses existing ones and reports look-alikes without merging. Rerunning creates nothing new.
# Note: NotebookLM "chapter N" is manuscript file N+1 (it numbers by the chapter headings inside the text).
python3 build/create_subject_stubs.py "codex_vault/_AI/Subjects/030 candidates.md" codex_vault \
    --found-in "030_ummade_army.md (NotebookLM chapter 29)" --report "codex_vault/_AI/Subjects/030 report.md"
```

**Authoring in Obsidian:** Open folder as vault → `codex_vault`, then open `Codex Home.md`.
- Templates live in `Templates/` (Character, Location, Environmental scene, Event, Object, Faction, Game Blueprint, Explore Blueprint, Assertion, Ability).
- Views live in `Codex.base`.
- Every entity note embeds "Facts linked to this note".

## What it demonstrates

| Requirement | Where |
|---|---|
| Browsable characters | `Characters/` (18), Bases view **Characters** (cards) |
| Location hierarchy | `Locations/` (16) via `parent`; view **Location hierarchy**; `views.location_tree` in the JSON (Earth → desert region → compounds → buildings; the city-ship → cargo bay, command center, corridors) |
| Environmental scenes (a location may hold several) | `Environments/` (7, `basis: design`), linked from locations and events; view **Environmental scenes** |
| Object and inventory relationships | `held_by` / `located_at` on objects (stored once); view **Inventory**; `views.inventory` (Geralt: Dragon Mail, access key) |
| Factions | `Factions/` (4); views **Factions** and **Faction members**; `views.faction_members` |
| Events across entities and locations | `Events/` (7): participants, locations (from the registry, verified links, and timeline states inside the event's sections), environments, objects, state changes (links to the timeline assertions), prerequisites, consequences |
| Game blueprints | `Game Blueprints/` (7): Game Bible direction per event, `basis: design`, `presentation_decision: undecided` (formerly Display; record IDs unchanged) |
| Explore blueprints | `Explore Blueprints/` (none yet): a choreographed, non-playable scene about one `subject`, with `environments` and `cast`; export view `explore_blueprints` lists them per subject |
| Accessories | `Accessories/Acc · <name>.md` (`category: accessory`, basis design): a reusable sprite set, one `asset_sprite_<direction>` slot per direction, optional `variant_of` for a recolor; registered from Akashic's Accessories page; never a world entity |
| Explore defaults | `Explore Blueprints/Explore defaults.md` (`category: explore_defaults`, at most one): behaviour every explore blueprint inherits unless it sets the same field; merged per blueprint into `views.explore_readiness.<id>.effective` |
| Explore readiness | `views.explore_readiness`: per explore blueprint `ready` / `ready_temporary` / `blocked` with `reasons` (no record, environment not assigned, slot not assigned). Nothing is substituted; `optional_asset_slots` in the defaults relaxes slots |
| Temporary assets | `--temporary-asset-pack NAME=DIR` registers a pack whose every use is reported as temporary (`temporary_asset_packs` in the export) |
| Record admission | Notes under `_AI/` (AI drafts, experiment and test-run outputs) never become records, whatever their category; they are listed in `validation.not_admitted` |
| Source evidence | 348 evidence references `path@sha256#Lnn`, verified against the live Downloads files; each assertion note quotes its lines |
| Asset references | `asset_*` slots on characters, objects and environments; view **Asset slots**; `views.assets` / `unassigned_assets` (all 15 empty: no assets exist yet) |
| World fact vs gameplay design | `basis` / `canon_status` on every value and assertion; view **World facts vs design**. Design is never canon; blueprint and environment records must be design (enforced) |
| Machine-readable, Obsidian-independent | `out/codex_export.json` (`codex.export.v0-prototype`). The compile result is identical with `.obsidian/`, `Templates/`, `Codex.base` and the home note deleted (tested) |
| Godex compatibility | All Godex fields kept on every record (`id, category, title, summary, chapter, tags, status, revision, era, connected_*, unlock_condition, dialogue_triggers`); `connected_*` is derived and checked. `out/legacy_records.json` holds 435 historical entries read into the same shape |

## Model, in brief (`codex/model.py`)

- **Godex information model kept.**
  - `@version` is split into `status` + `revision`.
  - `@timeline` becomes `era`, so the word "timeline" no longer collides with per-scene state.
  - MythTech typed tags map onto properties: `species` (from `@race`), `faction`, `abilities`, `stats_*`, `asset_*` (from `@media`/`@sprite`).
- **Ob-Scene evidence and scope added.**
  - Every world fact carries hash-bound evidence spans.
  - Assertions carry the five T6 scopes: `time_from`/`time_to`, `epistemic`, `perspective`, `branch`.
  - Assertions also carry `canon_status`, plus author-confirmation fields (`confirmed_by/at/hash`, preparation only, not authority).
- **Three reference kinds, no allocator:**
  - **Document reference:** a note path plus content sha256, or a manuscript span `path@sha256#Lnn`. Spans are *evidence*: one fact can cite many spans, and one span can support many facts (tested).
  - **Record reference:** the note's `id`, which is its origin id, preserved (e.g. `proposed.char.geralt`, `proposed.char.geralt#abilities[0]`). Uniqueness is checked; nothing is minted.
  - **World entity id:** `entity_id`, always null here. Only EngAInOS mints it (Lexicon layer 4). The validator rejects any value.
- **Scene concepts:**
  - environment = physical area (design segmentation of a location);
  - event = what happens, across one or more locations or environments;
  - game blueprint = game design and progression; explore blueprint = a choreographed scene about one subject (both design, not world truth, and both use the same assets).

  These are not new subsystems, only record categories.
- **Authorities kept:**
  - Nothing here admits anything. The export is shaped for the proposed EngAInOS Gate 1: source path + sha256 + span, null canonical ids.
  - Temporal evaluation stays ZON4D's. `time_from` is a narrative-section anchor (ordered, not clocked).

## Files

**Created** (all inside this workspace, except the one dataset file listed at the end):

| File | Purpose |
|---|---|
| `codex/notes.py` | reads frontmatter and wikilinks; alias-aware link index; ambiguous links are errors |
| `codex/evidence.py` | evidence-span parsing and verification (stale / out of range / missing / blank); manuscript root via EngAIn |
| `codex/model.py` | categories, basis values, scope fields, Godex fields |
| `codex/compile.py` | validation plus JSON compile plus derived views (location tree, inventory, faction members, events, assets, facts by subject) |
| `codex/legacy.py` | safe reader for historical `@tag` files (no `eval`) |
| `codex/__main__.py` | CLI |
| `build/import_registry.py` | one-shot import from the registry YAML to vault notes; refuses to delete author notes |
| `build/vault_support.py` | `.obsidian` (core plugins, `types.json`, templates folder), `Templates/`, `Codex.base`, `Codex Home.md`. Written only if missing |
| `tests/test_codex.py` | 17 tests |
| `codex_vault/` | generated vault: 184 record notes + 9 templates + base + home |
| `out/codex_export.json`, `out/legacy_records.json` | machine-readable outputs |
| `/mnt/data-drive/EngAIn_Recovery/CH030_WORLD_REGISTRIES_DOWNLOADS/link_verification.yaml` | verdicts on the 11 unverified CH030 links, with line evidence |

**Modified outside this workspace:** none.

Two Python bytecode caches were written into EngAIn by an early run that imported `vault_discovery`, before `sys.dont_write_bytecode` was added. Both are gitignored, and EngAIn's git status is unchanged:
- `tier1/engainos/__pycache__/__init__.cpython-314.pyc`
- `tier1/engainos/tools/__pycache__/vault_discovery.cpython-314.pyc`

## Reused

| What | How |
|---|---|
| EngAIn `tier1.engainos.tools.vault_discovery.resolve_active_vault()` | imported and called, read-only, to locate the manuscript |
| Godex information model (README / `parse_to_json.py` fields) | kept as record fields; parsing re-implemented safely (`parse_to_tres.py` is never run) |
| MythTech `codex_extractor_codexmode.py` value typing; MythTech Tag Reference typed tags | re-implemented in `legacy.py`; mapped in the model. The entry-splitting rule was corrected (see Limitations) |
| Ob-Scene T1 / Book 11 evidence binding (sha256 + 1-indexed line spans; no silent transfer) | followed, not imported |
| Ob-Scene T6 scope list | assertion properties |
| CH030 `check_registries.py` derivations (store once, derive containment and inverses) | re-expressed in `compile.py` |
| EngAInOS evidence-admission contract field shapes | followed by the export |
| Obsidian core Properties, Templates, Bases, Backlinks | used; no community plugins |

## Test results

`python3 -m pytest -q -p no:cacheprovider tests` gives **17 passed**.

**Demonstrations covered:**
- the vault validates;
- all evidence verifies;
- the browsable structures exist;
- facts and design are separated;
- the three reference kinds stay distinct;
- spans are not fact ids;
- the link verification is applied;
- the output is Obsidian-independent.

**Failure detection covered:**
- a stale source (copied manuscript edited) is reported, never transferred;
- an out-of-range span;
- an unresolved link;
- a world fact without evidence;
- a minted `entity_id`;
- a game blueprint marked as world fact;
- a duplicate id;
- the importer refusing to delete author notes;
- the legacy reader on a real historical entry;
- legacy multi-entry splitting with no `eval`.

**Compile:** `ok: true`, 0 errors, 1 warning (15 unassigned asset slots), 348 of 348 evidence references `ok`. `content_sha256 328244c6…`.

**Legacy corpus** (145 unique historical files):
- 435 entries read;
- of the 137 files with `@category`, 128 give exactly one entry per category;
- 22 entries have no category and are surfaced as such.

**Bugs found by the tests and fixed:**
- a duplicate-id crash in the derived views;
- MythTech's split-at-`@category` rule, which mis-assigned title-first entries.

## Limitations (known, not hidden)

1. **Not opened in the Obsidian app by me.**
   - `Codex.base` and the templates follow the official Bases and Templates documentation (`filters`, `groupBy`, `order`, `file.hasLink(this.file)`), but were not exercised in Obsidian 1.15.1.
   - The vault is not registered in `obsidian.json`; open it with "Open folder as vault".
   - EngAIn's interactive vault scan will now also *list* `codex_vault`. The active vault is unaffected, because it is set by `engain_manifest.json`.
2. **Scope fields are `unassessed`** (epistemic, perspective, branch). The registry carried none of them. Chapter 030's key case (rewritten records vs Geralt's memory) still has to be authored as two assertions with different perspectives.
3. **Time** is a narrative-section anchor only. There is no ZON4D evaluation and no story-time domain decision.
4. **Environmental scenes** are a default of one per location an event uses (design). Extent, structures, entrances and connections are empty. A location *can* hold several, as the model and the views show, but splitting space is design work.
5. **Assets:** 15 slots, all unassigned. No CH030 asset files exist on disk.
6. **Record ids from the registry are positional** (`#abilities[0]`). Ids of notes authored in Obsidian are whatever the author writes; the validator only checks uniqueness.
7. **Location titles:**
   - some fall back to id tails (`compound_1`) because their names were editorial meta and were removed;
   - the ids themselves still read like those meta names;
   - "command center" (city-ship) vs "command center (former Overseer's quarters)" is a confusing pair.
8. **Only two consumers so far:** Obsidian Bases and the JSON export. The in-game Codex projection (Godex `.tres` schema plus the dex-explorer layout) and the OSP / environment projection are not built.
9. **No EngAInOS gate exists**, so the export's admission-readiness is by shape only.
10. **Historical entries are not imported into the vault.** They are candidate material, not canon.
11. **Out of scope:** Book 11 and every chapter other than 030.

## Godot consumer: godot-dream binding (added 2026-12-01)

**Third consumer:** the existing godot-dream player, bound to Geralt's Codex record.

**Where:** git worktree `/mnt/data-drive/Ob-Scene-EngAIn/godot-dream-codex-binding`, branch **`codex-binding`**, created from `main` @ `03b9769`.
- The original checkout `/mnt/data-drive/Ob-Scene-EngAIn/godot-dream` (branch `main`) is untouched.
- Checkpoint: `/mnt/data-drive/_checkpoints/godot-dream_20261201_1729_pre_codex_binding.zip`, sha256 `9f0eded0…`, 441 files, verified.
- Nothing is committed.

**Authoring control demonstrated:**
- `Characters/Geralt.md` now assigns `asset_sprite_idle/run/jump` to the `stand2/run2/jump2` proof set.
- It is marked `asset_assignment_status: temporary_test_asset`, with a note that it is not canonical art.
- It is now `codex_generated: false` (author-owned), so `import_registry.py --replace-generated` refuses to run rather than overwrite it.
- `out/codex_export.json` was recompiled with `--asset-pack godot-dream=/mnt/data-drive/Ob-Scene-EngAIn/godot-dream`.

**Codex changes:**
- `compile.py`:
  - `asset_packs` parameter;
  - asset references must be `<pack>:<relative path>`, with `basis: design`;
  - references into a registered pack must exist;
  - references into an unregistered pack produce a warning.
- `__main__.py`: `--asset-pack NAME=DIR`.
- `vault_support.py`: the Character template gains the sprite-role fields.
- `tests/test_codex.py`: 4 asset tests, for **21 tests** in total.
- New file: `integration/godot_dream/run_binding_workflow.py`.

**Workflow test:** `python3 integration/godot_dream/run_binding_workflow.py`.
- Compiles five variants: set1, set2, unassigned, invalid-unverified, and rejected-by-Codex.
- Runs Godot: **16/16 PASS**.
# unified-codex-prototype

## Compile command (current)

```
python3 -m codex compile codex_vault --manuscript-root /home/mytruelove/Downloads/obsidianburdenNov25 \
  --asset-pack godot-dream=/mnt/data-drive/Ob-Scene-EngAIn/godot-dream \
  --temporary-asset-pack temp=/mnt/data-drive/Ob-Scene-EngAIn/temporary-assets \
  --out out/codex_export.json
```
Run from `unified-codex-prototype/`. Writes `out/codex_export.json`; exit 1 if validation fails. Paths are arguments, never code.

## Playable scenes through EngAIn (added 2026-12-09)

`python3 -m codex scenes` turns environment records that lay out their space (`extent`, `structures`,
`entrances`, `connects_to`; all `basis: design`) into EngAIn scene documents plus an
`engain.assets_manifest.v1` pack (`codex/scenes.py`):

```
python3 -m codex scenes codex_vault \
  --temporary-asset-pack temp=/mnt/data-drive/Ob-Scene-EngAIn/temporary-assets \
  --player proposed.char.mika --kit res://acceptance_game/kit --out-dir out/engain
```
Writes `out/engain/{scenes/*.json, scene_index.json, assets.manifest.json, engain.manifest.json}`; vault unchanged.
Exit 1 on any unresolved asset or exit. Laid out today: `Env · compound_1` ⇄ `Env · command center
(former Overseer's quarters)` (ch030); player Mika with the temporary `keen` sheet.

Path: scene doc → host scene chooser → signed `/scene/load` (EngAIn runtime, isolated 8790) → snapshot
`bridge_entities` (ids + authored positions kept) → asset manifest per entity id → kit piece
(`semantic_copy/acceptance_game/kit/`: ground, water, wall, prop, exit, player). Exits call the host's
own scene-load path. Dragon's scene context reads Codex scenes from the runtime snapshot (`source: codex`).

Run it live: `/mnt/data-drive/EngAIn_Recovery/bin/engain_acceptance.sh start --with-codex-scenes --with-edit-authority`,
then "Launch Dragon" in the editor and pick a Codex scene in the game's chooser. Headless check (world running):
`semantic_copy/acceptance_game/kit/tests/drive_two_scenes.gd` (10 checks, screenshots). Tests: `tests/test_scenes.py`.

Limitations of this test: entity ids are derived from record refs (no EngAInOS minting); movement is local
to the Godot client (not an EngAIn command); layouts are hand-authored design values; the host is the
disposable acceptance copy; the scenes are not Stageroom packets, so 8785 does not serve them.

## Chapter 036 slice: Jorik in Heartpeak and the obsidian stairwell (added 2026-12-15)

**The profile pipeline** (Ob-Scene Profile since 2026-12-16; see "Ob-Scene Profile" below):
1. **Busy Goblins** preset `jorik ch036 profile` writes `_AI/BusyGoblins/Test runs/Jorik P (3 final).md`.
2. **`tools/sheet-check/sheet_check.py`** checks it (must show no FAIL).
3. **`tools/sheet-check/merge_profile.py`** adds the sections the Codex note lacks. `--sections` picks which; without `--write` it is a dry run.

The Variant D preset (`jorik ch036 variant D`, Character layout) is kept but no longer developed.

**Scenes:** `Env · Heartpeak` (with the Heartpeak spire) ⇄ `Env · obsidian stairwell`, joined through the spire's fold. Their layouts are **placeholders** (`layout_status: placeholder`) built from the temporary pack. Jorik uses the temporary `keen` sheet.

Build:
```
python3 -m codex scenes codex_vault \
  --temporary-asset-pack temp=/mnt/data-drive/Ob-Scene-EngAIn/temporary-assets \
  --player proposed.char.jorik --kit res://acceptance_game/kit --out-dir out/engain_ch036
```

Play live:
```
CODEX_OUT=/mnt/data-drive/Ob-Scene-EngAIn/unified-codex-prototype/out/engain_ch036 \
  /mnt/data-drive/EngAIn_Recovery/bin/engain_acceptance.sh start --with-codex-scenes
```
Then pick `Env · Heartpeak` in the game's chooser.

**Headless check:** `semantic_copy/acceptance_game/kit/tests/drive_ch036.gd`, 11 checks, PASS on 2026-12-15. Screenshots are in `EngAIn_Recovery/CH036_PLAYABLE_2026-12-15/`.

**Items: deferred by owner decision (2026-12-15).** Player inventory in EngAIn is not needed now; scene load registers combat stats only. The game's item list will live in its own place once the in-game items are decided. A bow can be one of them, and Jorik can get an item invented for his profile then. Codex already links the horn bow (`held_by: [[Jorik]]` → export `views.inventory`) if the runtime ever picks it up.

## Ob-Scene Profile: the character layout (2026-12-16)

The owner's decision: `Ob-Scene Profile` replaces `Ob-Scene Character` for character development. Character notes are still compiled, for backward compatibility only.

**Compiler** (`codex/sheet.py`, `profile_properties`):
- A Profile note compiles to one structured `profile` property (with `profile_basis: design`). It is keyed exactly as the note is: section labels (registry ids such as `resource.hp`), table row names (`attr.str`) and column keys.
- A pool keeps `current` and `max` apart. A table keeps every column, and a blank cell is `null`. A track stores its index or yes/no. Identity stays text, so `level: 01` stays `"01"`.
- Nothing is flattened into scalar properties, defaulted or derived. An empty section is absent.
- Errors: a table header that doesn't match the layout, a word in a number column, an enum or track index out of range, a duplicate row, and Identity and frontmatter both declaring a field (`name`/title, `species`, `aliases`, `entity_id`).
- A `[[link]]` in `item_ref`, `target_id` or `profile_ref` compiles to the record reference; an unresolved link is an error.
- An Identity `entity_id` is kept as written, with a warning; the record's `entity_id` stays unset, because EngAInOS mints ids.

**Test fixtures:**
- **Geralt:** `tests/fixtures/geralt_profile.md` is a byte-for-byte copy of the owner's hand-filled `Templates/geralt profile.md`. Its numbers are authored design values, not book evidence. `tests/test_profile.py` proves they compile unchanged and structured.
- **Jorik:** `Characters/Jorik.md` is on the Profile layout since 2026-12-16. The checkpoint is `EngAIn_Recovery/checkpoints/codex_profile_switch_pre_2026-12-16.zip`. Its frontmatter, citations, links, Appearance and Backstory are unchanged. Archetype moved from the old sheet into frontmatter (`archetype: scout`, `archetype_basis: design`), so it compiles to the same property.

**Goblin preset** `jorik ch036 profile`, with prompts `tools/obscene-profile-fill.md`, `goblin-profile-verify.md` and `goblin-profile-complete.md`:
- It runs three passes: fill, verify, complete. There is no count-stripping pass.
- It fills only Identity, Equipment, Appearance and Backstory, with a rule that a fact goes in only when this character acts, holds or is described in that line.
- Mechanical sections stay empty for the designer. A number goes in only when the book states it, and sheet_check enforces that.
