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


PROFILE = "Ob-Scene Profile"
PROFILE_CATEGORY = "character"
# Identity (passport) keys naming a record field the frontmatter may already declare: one place only.
PROFILE_IDENTITY_FIELDS = {"name": "title", "species": "species", "aliases": "aliases", "entity_id": "entity_id"}
# Table columns holding a record reference; the compiler resolves a [[wikilink]] there.
PROFILE_REF_COLUMNS = ("item_ref", "target_id", "profile_ref")


def sections(body: str) -> tuple[dict[str, dict[str, str]], list[str]]:
    """{section label: {key: raw value}} for every section holding a sheet block, and parse problems."""
    out, problems = {}, []
    for label, text in _split(body):
        values, blocks = _sheet_block(label, text, problems)
        if blocks:
            out[label] = values
    return out, problems


def _split(body: str) -> list[tuple[str, str]]:
    parts = SECTION.split(body)
    return list(zip(parts[1::2], parts[2::2]))


def _sheet_block(label: str, text: str, problems: list) -> tuple[dict[str, str], int]:
    """({key: raw value}, number of sheet blocks) of one section's text; parse problems are appended."""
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
    return values, blocks


# A table cell boundary: a pipe that is neither escaped (\|) nor inside a [[target|alias]] wikilink.
CELL = re.compile(r"(?<!\\)\|(?![^\[]*\]\])")


def table(text: str) -> tuple[list[str], list[list[str]]] | None:
    """(header cells, body rows of cells) of the first markdown table in a section, or None if it has none."""
    lines = [ln.strip() for ln in text.splitlines()]
    rows = []
    for ln in lines:
        if ln.startswith("|"):
            rows.append([c.strip().replace("\\|", "|") for c in CELL.split(ln.strip("|"))])
        elif rows:
            break
    if len(rows) < 2 or not all(set(c) <= set("-: ") and c for c in rows[1]):
        return None
    return rows[0], rows[2:]


def _components(cs):
    for c in cs:
        yield c
        yield from _components(c.get("children") or c.get("components") or [])


def load_components(vault: str, name: str) -> dict[str, dict]:
    """{component label: component} from the vault's layout file. Raises OSError/ValueError."""
    with open(os.path.join(vault, LAYOUT_DIR, f"{name}.sheetsmith"), encoding="utf-8") as fh:
        layout = json.load(fh)
    return {c["label"]: c for c in _components(layout.get("components", [])) if c.get("label") and c.get("id")}


def load_layout(vault: str, name: str) -> dict[str, str]:
    """{component label: component id} from the vault's layout file. Raises OSError/ValueError."""
    return {label: c["id"] for label, c in load_components(vault, name).items()}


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
    if note.props.get("sheet-layout") == PROFILE:
        return profile_properties(vault, note)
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
    _record_defaults(note, spec["category"], props)
    return props, errors, warnings


def _record_defaults(note, category: str, props: dict) -> None:
    """A sheet note without category/id frontmatter becomes a proposed record of the layout's category."""
    for k, v in (("category", category),
                 ("id", f"proposed.{category[:4]}.{re.sub(r'[^a-z0-9]+', '_', note.stem.lower()).strip('_')}")):
        if not note.props.get(k):
            props[k] = v


def _typed(raw: str, col: dict, where: str, errors: list):
    """A stored Profile value in its column's type; None when blank or invalid (invalid is an error)."""
    if raw == "":
        return None
    kind = col.get("type")
    try:
        if kind == "number":
            v = _value(raw, NUM)
            if "min" in col and v < col["min"]:
                raise ValueError(f"{raw!r} is below {col['min']}")
            return v
        if kind == "toggle":
            return _value(raw, BOOL)
        if kind == "level":  # enum columns store an index; 0 is "—" (unset)
            v = _value(raw, NUM)
            if not isinstance(v, int) or not 0 <= v < len(col["levels"]):
                raise ValueError(f"{raw!r} is not an index 0..{len(col['levels']) - 1} of {col['levels']}")
            return v
    except ValueError as e:
        errors.append(f"{where}: {e}")
        return None
    return raw


def profile_properties(vault: str, note) -> tuple[dict, list[str], list[str]]:
    """(properties, errors, warnings) for an Ob-Scene Profile note: one structured `profile` property.

    Section by component type: passport -> {key: text}; pool -> {current, max}; track -> {value} (an index when the
    track has levels, else yes/no); table -> {row name: {column: value}} with every column kept; rich-text -> text.
    A section with no stored content is absent. Values are stored as written, never defaulted or derived."""
    try:
        comps = load_components(vault, PROFILE)
    except (OSError, ValueError) as e:
        return {}, [f"sheet-layout {PROFILE!r}: layout file unreadable ({e})"], []
    errors, warnings, profile = [], [], {}
    seen = set()
    for label, text in _split(note.body):
        c = comps.get(label)
        if c is None:
            warnings.append(f"sheet section '{label}' is not in layout {PROFILE!r}; ignored")
            continue
        if label in seen:
            errors.append(f"sheet '{label}': section appears twice")
            continue
        seen.add(label)
        kind, where = c["type"], f"sheet '{label}'"
        if kind in ("passport", "pool", "track"):
            values, blocks = _sheet_block(label, text, errors)
            if not blocks:
                if text.strip():
                    errors.append(f"{where}: text outside a sheet block")
                continue
            if kind == "passport":
                allowed = {"name"} | {f["key"] for f in c.get("fields", [])}
                lists = {f["key"] for f in c.get("fields", []) if f.get("list")}
                data = {}
                for k, raw in values.items():
                    if k not in allowed:
                        errors.append(f"{where}: unknown key {k!r} (layout keys: {sorted(allowed)})")
                    elif k in lists:
                        data[k] = [s.strip() for s in raw.split(",") if s.strip()] or None
                    else:
                        data[k] = raw or None
            elif kind == "pool":
                data = {}
                for k, raw in values.items():
                    if k not in ("current", "max"):
                        errors.append(f"{where}: unknown key {k!r} (a pool stores current and max)")
                    else:
                        data[k] = _typed(raw, {"type": "number"}, f"{where} {k}", errors)
            else:
                if set(values) - {"value"}:
                    errors.append(f"{where}: a track stores only 'value'")
                raw = values.get("value", "")
                col = {"type": "level", "levels": c["levels"]} if c.get("levels") else {"type": "toggle"}
                data = {"value": _typed(raw, col, f"{where} value", errors)}
            profile[label] = data
        elif kind == "table":
            parsed = table(text)
            if parsed is None:
                if text.strip():
                    errors.append(f"{where}: content is not a markdown table")
                continue
            header, rows = parsed
            cols = {col["key"]: col for col in c.get("columns", [])}
            if header[0] != c.get("rowHeader") or set(header[1:]) - set(cols):
                errors.append(f"{where}: header {header} does not match the layout "
                              f"({[c.get('rowHeader'), *cols]})")
                continue
            data = {}
            for cells in rows:
                name = cells[0]
                if not name:
                    if any(cells[1:]):
                        errors.append(f"{where}: a row has values but no {c.get('rowHeader')}")
                    continue
                if name in data:
                    errors.append(f"{where}: row {name!r} appears twice")
                    continue
                row = dict.fromkeys(cols)
                for key, raw in zip(header[1:], cells[1:]):
                    row[key] = _typed(raw, cols[key], f"{where} {name} {key}", errors)
                data[name] = row
            profile[label] = data
        elif kind == "rich-text":
            if text.strip():
                profile[label] = text.strip()
    props = {}
    identity = profile.get("Identity") or {}
    for key, field in PROFILE_IDENTITY_FIELDS.items():
        if identity.get(key) not in (None, []) and (field in note.props or f"{field}_basis" in note.props):
            errors.append(f"Identity {key} and frontmatter {field} both declare it; keep one")
    if identity.get("entity_id"):
        warnings.append(f"Identity entity_id {identity['entity_id']!r} kept as written in the profile; the record's "
                        "entity_id stays unset (world entity ids are minted by EngAInOS only)")
    if identity.get("name") and not note.props.get("title"):
        props["title"] = identity["name"]
    if profile:
        props["profile"] = profile
        props["profile_basis"] = "design"
    _record_defaults(note, PROFILE_CATEGORY, props)
    return props, errors, warnings
