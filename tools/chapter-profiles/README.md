# chapter-profiles: one chapter → a Profile draft per character → a capsule per character

`chapter_run.py` runs on one chapter. It writes nothing into the Codex vault.

1. **Cast:** finds every `Characters/` note whose title or alias appears in the chapter as exact text (whole names; possessives count).
2. **Evidence:** collects each character's lines as `[n] text` with chapter line numbers, in chunks under 12,000 characters. Leads get several chunks.
3. **Extract:** runs the Busy Goblins Profile preset on each chunk, building the requests the way Goblin does (num_ctx 8192). Every block's output is saved (`tryN.blockK.md`).
4. **Correct** (`correct.py`, Python, no model): runs before `sheet_check`, using sheet_check's own row rule (`item_findings`):
   - a quantity the character's lines do not state is cleared; stated quantities stay;
   - a citation whose line lacks the item is dropped when another cited line holds it;
   - a row with no valid citation, or tied only to someone else, is **quarantined**: taken out of the draft and kept in `quarantine.md` with the original row, its cited lines, the reasons and the lines where the item does stand with the character.

   A new model try (`--attempts`, default 2, saved tries included) is spent only on failures Python cannot fix.
5. **Checkpoint/resume:** each chunk lives in `REVIEW/<Name>/parts/<key>/` (key = chapter hash + the chunk's line numbers): evidence, tries, corrected tries, `state.json`. On a rerun:
   - accepted chunks are reused;
   - saved tries are re-judged with the current rules before any model call;
   - a chunk whose lines changed gets a new key, and the old folder stays as it was.
6. **Combine:** merges the accepted chunks into one draft, corrects it and checks it again against all of the character's lines. A chunk that never passes is left out and named (status `partial`); the rest is kept.
7. **Stage:** writes `REVIEW/<Character>/` with the evidence, `draft.md`, `quarantine.md` and `merge_preview.md` (a `merge_profile` dry run). Notes without a sheet layout are previewed on the Profile layout.
8. **Output:** writes `report.json` (saved after each character, with model seconds per chunk) and `cast.json`.

```
python3 tools/chapter-profiles/chapter_run.py CHAPTER.md --out OUT [--only Jorik,Mika] [--attempts 3] [--dry-run]
```
`--dry-run` stops after cast and evidence, with no model calls. Exit code 0 means every character has a staged draft.

**After review**, `merge_preview.md` is the complete merged note: copy it over `codex_vault/Characters/<Name>.md`. A note that had no sheet layout gets `sheet-layout: Ob-Scene Profile` here; `merge_profile.py --write` alone would not add that line. Its own sections, frontmatter and citations are kept exactly; only empty sections are filled.

**Capsules:** pass the chapter's `cast.json` to the scene builder. It adds `scene.codex_cast_<chapter>`: one capsule per cast character (the host's `procedural_capsule`), linked to its record, with the player in front.
```
python3 -m codex scenes codex_vault --temporary-asset-pack temp=/mnt/data-drive/Ob-Scene-EngAIn/temporary-assets \
  --player proposed.char.jorik --kit res://acceptance_game/kit --out-dir out/engain_ch036 \
  --cast OUT/cast.json --cast-ground-from 'proposed.loc.heartpeak#environment'
```
**Headless check:** `semantic_copy/acceptance_game/kit/tests/drive_cast.gd -- <shots> scene.codex_cast_036 8`. It PASSED on 2026-12-16.

**Discovery packets for Dragon and Foundry (experiment, 2026-12-19):** the owner gives a scene's line span; the packet holds those manuscript lines verbatim plus the Stage 2 inventory and readings on them (unreviewed). The scene builder embeds it as `codex.discovery`, and Dragon's scene context passes it on. Foundry reads a copy under `res://acceptance_game/discovery/`.
```
python3 tools/experiments/scene_discovery.py --ledger codex_vault/Index/_lexicon_ledger --index experiments/stage2/index \
  --chapter the_ragnarok/highland_giants --scene scene.codex_heartpeak=74-86 \
  --scene scene.codex_obsidian_stairwell=86-106 --out experiments/stage2/scenes
python3 -m codex scenes codex_vault --temporary-asset-pack temp=/mnt/data-drive/Ob-Scene-EngAIn/temporary-assets \
  --player proposed.char.jorik --kit res://acceptance_game/kit --out-dir out/engain_ch036 --discovery-dir experiments/stage2/scenes
cp experiments/stage2/scenes/*.discovery.json /mnt/data-drive/engain_acceptance/semantic_copy/acceptance_game/discovery/
```
Reads only the source, the ledger and Stage 2 output. It writes the packets, the scene docs and the Foundry copy. It refuses to build a packet if the chapter has changed since the ledger was built, or if the packet exceeds 48 KB (Dragon's prompt is one argv string, capped at 128 KiB).
