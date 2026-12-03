"""Read Sheetsmith character sheets as Codex properties, without the Sheetsmith plugin.

A Sheetsmith note names its layout in frontmatter (`sheet-layout`). Its body has one `## <label>` section per
layout component; a section holds at most one ```sheet block of `key: value` lines. The layout file
(`Sheetsmith layouts/<name>.sheetsmith`, JSON) maps each label to a component id.

Only layouts listed in LAYOUTS feed the Codex. Each sheet value maps to exactly one Codex property, named after
what EngAIn already reads (GodotSim kernel fields, or the Godot CodexBinding channels), so no second character
schema exists. A value lives either in the sheet or in frontmatter, never both: a note declaring a property in
both places is an error, never a silent precedence. Sheet values are creator design, so each gets
`<property>_basis: design`. Formulas and markdown sections (tables, prose) are not read here.
"""
from __future__ import annotations

import json
import os
import re

LAYOUT_DIR = "Sheetsmith layouts"   # Sheetsmith's default layout folder
SECTION = re.compile(r"^## (.+?)\s*$", re.M)
OPEN, CLOSE = re.compile(r"^```sheet\s*$"), re.compile(r"^```\s*$")

TEXT, NUM, BOOL = "text", "number", "bool"
# layout name -> {(component id, sheet key): (Codex property, value kind)}; key "*" = every key of that component.
LAYOUTS = {
    "Ob-Scene Character": {
        "category": "character",
        "fields": {
            ("passport", "name"): ("title", TEXT),
            ("passport", "role"): ("role", TEXT),
            ("passport", "archetype"): ("archetype", TEXT),
            ("health", "max"): ("stats_max_hp", NUM),           # combat max_health
            ("health", "current"): ("stats_start_hp", NUM),     # combat health at spawn
            ("load_allowed", "load_allowed"): ("load_allowed", NUM),
            ("solid", "value"): ("solid", BOOL),
            ("allow_diagonal", "value"): ("movement_allow_diagonal", BOOL),
            ("body", "radius"): ("physical_collision_radius", NUM),   # also spatial/perception radius
            ("body", "height"): ("physical_collision_height", NUM),
            ("movement", "step_distance"): ("movement_step_distance", NUM),
            ("movement", "move_duration"): ("movement_move_duration", NUM),
            ("movement", "max_step_height"): ("movement_max_step_height", NUM),
            ("senses", "*"): (None, NUM),          # vision_range, vision_fov, vision_height, hearing_range
            ("temperament", "*"): (None, NUM),     # aggression, caution, persistence
            ("actions", "*"): ("actions", BOOL),   # checked rows become the actions list
        },
    },
}


def sections(body: str) -> tuple[dict[str, dict[str, str]], list[str]]:
    """{section label: {key: raw value}} for every section holding a sheet block, and parse problems."""
    out, problems = {}, []
    parts = SECTION.split(body)
    for label, text in zip(parts[1::2], parts[2::2]):
        values, inside, blocks = {}, False, 0
        for line in text.splitlines():
            if not inside:
                if OPEN.match(line):
                    inside, blocks = True, blocks + 1
                continue
            if CLOSE.match(line):
                inside = False
                continue
            if not line.strip():
                continue
            k, sep, v = line.partition(":")
            if not sep:
                problems.append(f"sheet '{label}': line {line.strip()!r} is not 'key: value'")
            elif k.strip() in values:
                problems.append(f"sheet '{label}': duplicate key {k.strip()!r}")
            else:
                values[k.strip()] = v.strip()
        if inside:
            problems.append(f"sheet '{label}': sheet block never closed")
        if blocks > 1:
            problems.append(f"sheet '{label}': more than one sheet block")
        if blocks:
            out[label] = values
    return out, problems


def _components(cs):
    for c in cs:
        yield c
        yield from _components(c.get("children") or c.get("components") or [])


def load_layout(vault: str, name: str) -> dict[str, str]:
    """{component label: component id} from the vault's layout file. Raises OSError/ValueError."""
    with open(os.path.join(vault, LAYOUT_DIR, f"{name}.sheetsmith"), encoding="utf-8") as fh:
        layout = json.load(fh)
    return {c["label"]: c["id"] for c in _components(layout.get("components", [])) if c.get("label") and c.get("id")}


def _value(raw: str, kind: str):
    if kind == TEXT:
        return raw
    if kind == BOOL:
        if raw.lower() in ("yes", "no"):
            return raw.lower() == "yes"
        raise ValueError(f"{raw!r} is not yes or no")
    try:
        f = float(raw)
    except ValueError:
        raise ValueError(f"{raw!r} is not a number") from None
    return int(f) if f.is_integer() else f


def sheet_properties(vault: str, note) -> tuple[dict, list[str], list[str]]:
    """(properties to add to the note, errors, warnings) for a note on a Codex-mapped layout; ({}, [], []) otherwise."""
    spec = LAYOUTS.get(note.props.get("sheet-layout"))
    if spec is None:
        return {}, [], []
    try:
        ids = load_layout(vault, note.props["sheet-layout"])
    except (OSError, ValueError) as e:
        return {}, [f"sheet-layout {note.props['sheet-layout']!r}: layout file unreadable ({e})"], []
    secs, errors = sections(note.body)
    warnings, props, actions = [], {}, []
    for label, values in secs.items():
        cid = ids.get(label)
        if cid is None:
            warnings.append(f"sheet section '{label}' is not in layout {note.props['sheet-layout']!r}; ignored")
            continue
        for key, raw in values.items():
            prop, kind = spec["fields"].get((cid, key)) or spec["fields"].get((cid, "*")) or (False, None)
            if prop is False:
                warnings.append(f"sheet '{label}': key {key!r} has no EngAIn field; ignored")
                continue
            if raw == "":
                continue
            try:
                v = _value(raw, kind)
            except ValueError as e:
                errors.append(f"sheet '{label}' {key}: {e}")
                continue
            if prop == "actions":
                if v:
                    actions.append(key)
            else:
                props[prop or key] = v
    if actions:
        props["actions"] = sorted(actions)
    for k in [k for k in props if k in note.props or f"{k}_basis" in note.props]:
        errors.append(f"{k} is declared in both the sheet and frontmatter; keep one")
        del props[k]
    props.update({f"{k}_basis": "design" for k in list(props) if k != "title"})
    for k, v in (("category", spec["category"]),
                 ("id", f"proposed.{spec['category'][:4]}.{re.sub(r'[^a-z0-9]+', '_', note.stem.lower()).strip('_')}")):
        if not note.props.get(k):
            props[k] = v
    return props, errors, warnings
