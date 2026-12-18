# sheet-check

Checks one SheetSmith character note against the book lines it was written from. It is read-only and uses no AI, so it gives the same answer on every run. Written 2026-12-15 to catch the mistakes Busy Goblins' 7B models make. It works on any note, whoever wrote it.

```
cd /mnt/data-drive/Ob-Scene-EngAIn/unified-codex-prototype
python3 tools/sheet-check/sheet_check.py NOTE SOURCE [--vault codex_vault] [--character NAME] [--json]
```

- **NOTE**: the note to check, e.g. `codex_vault/_AI/BusyGoblins/Test runs/Jorik P (3 final).md`.
- **Layouts:** `Ob-Scene Profile` is the target; `Ob-Scene Character` is still checked, for backward compatibility only.
- **SOURCE**: either a Goblin Sources file (lines start with `[n] `) or a whole chapter file (line n is file line n).
- **--vault**: the vault to read the layout file and `Characters/` notes from. The default is this repo's `codex_vault`.
- **--character**: the character's name. Needed only when neither the Identity `name:` nor the frontmatter `title` gives it.

**Output:** one line per finding, `OK`, `WARN` or `FAIL`. Exit code 0 means no FAIL, 1 means at least one FAIL, 2 means an input couldn't be read. It changes nothing.

| Check | What it catches | Level |
|---|---|---|
| frontmatter | The first line isn't exactly `---` (trailing spaces count), or there's no `sheet-layout`. SheetSmith then reads nothing. | FAIL |
| headings | Sections the layout file declares that the note is missing (on a Profile a WARN: an absent section is an empty one, and merge_profile adds the heading). Extra or out-of-order sections are a WARN. | FAIL |
| sheet blocks | A table or prose section turned into a sheet block (SheetSmith reads it as empty), a sheet section without one, or a broken block. Uses the Codex compiler's own reader. | FAIL |
| citations | A cited line (`[n]`, or one in a list such as `[10, 12]`; lists were not read before 2026-12-16) that isn't one of the source's lines. | FAIL |
| items | An item missing from the source lines. An item whose cited line doesn't mention it. An item that only another character from `Characters/` is named with. | FAIL |
| items | An item no character is named with, or a line number or note inside the item name. | WARN |
| counts | A Qty that the character's lines don't state right before the item word ("twelve arrows"; "a bow" counts as 1). On a Profile this is the Equipment `qty` column; on a Character, Starting items `Qty`. | FAIL |
| profile | (Profile only.) Anything the Codex compiler's own Profile reader refuses: a table header that doesn't match the layout, a word in a number column, a track index outside its levels, Identity and frontmatter both naming the character. | FAIL |
| mechanical | (Profile only.) Any pool or track value (`resource.*`, `state.*`): those are the designer's, never extracted. A number in any other table that no line cited in that row's `provenance` cell states. | FAIL |

**What it doesn't check:** whether the prose is well written. That's deliberately left to you.

**How an item's owner is decided:** by the character named nearest before the item word in the same line, or else the first one named after it in the same sentence. That's a rule of thumb, not grammar: "handed Geralt an arrow" counts as Geralt's. An item passes if any of its lines ties it to the character.

**Mechanical values:** sheet_check never removes a number; it refuses an unsupported one. A number the book states (cited in the row's provenance) passes, so narrative quantities survive. Values a designer typed by hand are never checked against the book: merge_profile keeps the Codex note's existing sections exactly.

**merge_profile.py** (the last step): adds the sections the Codex note lacks, keeps every section it has. On a Profile it keeps the checked values as they are; on a Character it still blanks numbers and yes/no values. Keys the frontmatter declares are blanked on both.

**Tests:** `python3 -m pytest tests/test_sheet_check.py tests/test_profile_tools.py tests/test_merge_profile.py`. They use a temporary vault; the Codex vault is never written.
