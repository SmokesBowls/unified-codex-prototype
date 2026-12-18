# Ob-Scene Sheetsmith layouts: generator and checker

| File | Does |
|---|---|
| `build_layouts.py [vault]` | Writes the four Ob-Scene layouts to `codex_vault/Sheetsmith layouts/` and their note templates to `codex_vault/Templates/`. It overwrites those eight files only. |
| `check_layouts.js [vault] [files…]` | Checks every layout using the vault's own Sheetsmith 0.12.0 code. It runs the plugin's parser, its component-type check and its overlap test, checks grid bounds and unique ids/labels, and round-trips each value-holding component through the plugin's `sample()` and `read()`. It writes nothing. Exits 1 on any problem. |

Run both from the repo root. Edit `build_layouts.py`, not the generated layout files, then run the checker.

## Sources

- **Profile Contract v1.0:** structure and field semantics.
- **Task 4 consolidated registry B:** the authoritative element ids; the contract's elements are a subset of it.
- **v1.2 consistency corrections** (Part 1 of `Task 4 — v1.1 consistency correction`):
  - canonical ids and aliases (§1.2), and additive elements (§1.3);
  - blood loss as a rate (§1.5) and conditional Void/Vrill (§1.6);
  - element extraction overrides (§1.7) and visibility defaults (§1.8).
- **Task 4 A.1 decisions:**
  - `env.radiation` adopted as required and conditional on `environment`;
  - companions as separate profiles;
  - forms as profile refs;
  - `attr.end` conditional.
- **Task 4 A.2.3:** the qualitative-only rule.

| Layout | Holds |
|---|---|
| Ob-Scene Profile | One page per entity. Main page (player_visible): identity, the six pools, consciousness/exhaustion/pain-shock tracks, States with `threshold_warning`, Conditions, Derived (with `stale`), current-scene Environment. Tabs (detail_expanded): attributes and resource accounting, effects, physiology and traits, equipment, relationships, progression and initialization, forms, sources, narrative. |
| Ob-Scene Environment | The scene's `env.*` block, environmental effects, provenance. |
| Ob-Scene Item | `material.*`, `equip.*`, `struct.*`, granted effects, provenance. |
| Ob-Scene Test Bench | Test-only gameplay values for playtesting (not production, not canon). Tabs per category (TP, Actions, Resources); each row binds one override with `parameter`, `scope` (global/encounter/side/character), `target`, `value`, plus a tool-written `original`. Notes live in `codex_vault/Test Bench/`; `integration/engain/testbench.py` checks, compiles, compares, fills `original`, resets and loads them; EngAIn's `tier1/engainos/aproom/gameplay_balance.py` owns validation. |
| Ob-Scene Element | One registry element: id, type, subtype (v1.2 §1.1), deprecation, aliases. The Classification table has a `default` row plus §5.3 context-override rows, and includes the A.2.1 visibility column. Also: type-specific fields, the §1.7 extraction override, provenance. |

## Rules

- **Sheetsmith structure, no 5e mechanics.**
  - The layouts have no formulas, rest triggers, resets or Sheetsmith modifiers.
  - None of these exist: abilities, proficiency, armor class, initiative, hit dice, spell slots, death saves, coin or attunement.
- **The engine computes; the sheet stores** (contract §1.1, §22.3). These are fields the engine writes; nothing is recalculated on the sheet:
  - `effective`, `available`, each `cached_value`, `stale`, `threshold_warning`, and all runtime state.
- **Stored data is keyed by the canonical id.** Sheetsmith keeps a value under its section heading or table row label, so those are the registry ids (`## resource.hp`, row `attr.str`). Aliases are never rows; they go on Element notes.
- **Columns are contract field names** (A.2.1/A.2.2). A table reads straight to the §24 JSON shape: one object per row, keyed by column.
- **Enum columns and tracks store an index.** Index 0 is `—`, meaning unset, or "inherit" in an override row. `category: 4` means the 4th category; on a track, `state.consciousness: 0` means alert.
- **Conditional elements stay blank when they don't apply,** and are then treated as absent (v1.2 §1.3). This covers:
  - Void, Vrill, blood volume, barrier and `attr.end`;
  - radiation, hunger/thirst/caloric balance;
  - every other conditional element.

  A blank is never `not_required` (A.2.3). Each element's activation and scope tags are recorded on its Element note. The engine's projection decides which values it writes (§22.4).
- **Qualitative-only evidence** goes in `qualitative_capability`, with the numeric fields left empty (A.2.3).
- **Fixed-row tables also accept added rows.** Later registry additions don't need a layout change.

## Registry reconciliation (v1.2)

The templates use 153 registry ids. None is outside the registry, and no v1.2 alias is used as a row. In the families a profile, scene or item stores, every registry id is placed except:

| Id | Why it has no row |
|---|---|
| `state.fatigue` | Alias of `state.exhaustion` (v1.2 §1.3). |
| `struct.fracture` | A threshold/event, declared on its Element note. |
| `rel.occupation_behavior`, `rel.collective_resistance` | Behavioural processes, not relationships (v1.2 §1.1). |

**Conflict for DeepSeek:**
- Contract §13 names hunger, thirst and caloric balance `phys.*`; registry B names them `state.*`. The templates use `state.*`, because B is the authoritative registry.
- Registry B.1 still lists `resource.void`/`vrill` as R/U, while v1.2 §1.6 makes them conditional. The templates follow v1.2; B.1 needs updating.

Not given profile rows:
- `movement.position` is a runtime vector;
- `movement.distance` is pairwise, not a profile value.

## Sheetsmith capability flags (contract §3 S1–S10)

Found by reading and running the plugin code; the layouts have not been opened in the Obsidian UI.

| Flag | Sheetsmith 0.12.0 | Used here |
|---|---|---|
| S1 nested keys | No. Sheet blocks are flat `key: value`. | One table per family, one column per sub-field. |
| S2 lists | Only passport fields (several values). | `aliases`; other lists as comma text. |
| S3 schema per block | Partial. Column types; `read()` rejects malformed sections. | Typed columns. |
| S4 units, ranges, enums | Number min/max, select enums, toggles; no units. | `level` enum columns, `units` columns. |
| S5 id cross-reference | Wikilinks in prose and record bodies; fenced text refuses them; `promotedFields` copies a value to frontmatter. | Id text columns (`target_id`, `item_ref`, `profile_ref`). |
| S6 computed fields | Yes. | **Unused on purpose** (contract §1.1). |
| S7 conditional visibility | Only for fields inside records (`visibleWhen`). | Engine-side projection; the layout separates player_visible from detail_expanded. |
| S8 multi-document | Wikilinks. | Separate profiles for companions and forms. |
| S9 schema version | No. | `schema_version` in every Identity. |
| S10 conditions with active flag | Yes. | `cond` table. |

Sheetsmith 0.12.0 record-sets refuse text fields, which is why forms and companions are tables and relationships.

## Open

- **The compiler reads `Ob-Scene Profile` notes (2026-12-16).** `codex/sheet.py` compiles one structured `profile` property keyed by section label, row name and column, with nothing flattened, defaulted or derived. `Ob-Scene Character` is read for backward compatibility only. EngAIn has no profile reader yet.
- `check_layouts.js` depends on minified Sheetsmith 0.12.0 internals (`dt`, `Le`, `Ty`, `Sf`). After a plugin update it may fail with an error, never a false pass.
- Snapshot cadence for engine write-back is still undetermined (Task 4 A.1).
