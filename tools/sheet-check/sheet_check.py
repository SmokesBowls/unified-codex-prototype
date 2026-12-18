#!/usr/bin/env python3
"""Check one SheetSmith character note against the book lines it was written from. Read-only.

Independent of Busy Goblins and of any AI: same answer every run. It checks structure and the facts a game would
use (items, counts, line citations). It does not judge prose wording; that is left to the author.

Layouts: Ob-Scene Profile (the target; its Equipment table) and Ob-Scene Character (backward compatibility; its
Starting items table). On a Profile, structure is checked with the compiler's own reader (codex.sheet), and a
mechanical value is only accepted where the source states it: pool and track values never (they are the designer's),
a table number only when a line cited in that row's provenance cell states that number, an Equipment qty only when
this character's lines state the count.

Usage (from the repo root):
  python3 tools/sheet-check/sheet_check.py NOTE SOURCE [--vault codex_vault] [--character NAME] [--json]

  NOTE    the note to check (e.g. a Goblin '(4 final)' note)
  SOURCE  an evidence file whose lines start with '[n] ' (Goblin Sources), or a chapter file (line n = file line n)
  --vault Codex vault: layout file + Characters/ notes (other characters' names, this character's aliases)

Exit code: 0 no FAIL, 1 at least one FAIL, 2 the inputs could not be read.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from codex.notes import NoteError, split_frontmatter  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from codex.sheet import PROFILE, SECTION, load_components, load_layout, profile_properties, sections, table  # noqa: E402

NUMBER_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                           "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")  # [12] and lists: [10, 12], [68,80]


def cites_in(text: str) -> list[int]:
    """Every cited line number, single or listed, in order of appearance."""
    return [int(n) for g in CITE.findall(text) for n in g.split(",")]
CONTAINERS = ("group", "tab-set")  # layout components that frame others; they hold no value and have no section


def read_source(path: str) -> dict[int, str]:
    text = open(path, encoding="utf-8").read()
    tagged = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\[(\d+)\] (.*)$", text, re.M)}
    return tagged or {i: line for i, line in enumerate(text.splitlines(), 1)}


def vault_names(vault: str, character: str) -> tuple[set[str], set[str]]:
    """(names of this character, names of every other character) from Characters/*.md stems, titles and aliases."""
    mine, others = {character}, set()
    for path in glob.glob(os.path.join(vault, "Characters", "*.md")):
        try:
            props, _ = split_frontmatter(open(path, encoding="utf-8").read())
        except (NoteError, ValueError):
            continue
        names = {os.path.splitext(os.path.basename(path))[0], str(props.get("title") or "")}
        names |= {str(a) for a in (props.get("aliases") or [])}
        names = {n for n in names if len(n) >= 3 and n[0].isupper()}  # proper names only; 'the Applicator' is an item
        (mine if character in names else others).update(names)
    return mine, others - mine


def character_names(vault: str, character: str, props: dict) -> tuple[set[str], set[str]]:
    """vault_names plus the note's own capitalised aliases."""
    mine, others = vault_names(vault, character)
    return mine | {str(a) for a in (props.get("aliases") or []) if str(a)[:1].isupper()}, others


def head_noun(item: str) -> str:
    """'longbow of horn and sinew' -> 'longbow'; 'heavy arrows (obsidian head) [54]' -> 'arrows'; '[[horn bow]]' -> 'bow'."""
    item = re.sub(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]", r"\1", item)  # [[horn bow]] / [[target|shown]] -> target
    name = re.split(r"\s+(?:of|with|from|for)\s+|[(\[,]", item.lower())[0]
    words = re.findall(r"[a-z]+", name)
    return words[-1] if words else ""


def stem(word: str) -> str:
    return re.sub(r"(es|s)$", "", word.lower()) if len(word) > 4 else word.lower()


def mentions(line: str, noun: str) -> list[int]:
    """Positions of words naming the item: same word (any plural), or the end of a compound ('bow' in 'longbow')."""
    n = stem(noun)
    return [m.start() for m in re.finditer(r"[A-Za-z]+", line)
            if stem(m.group()) == n or (len(stem(m.group())) >= 3 and n.endswith(stem(m.group())))]


def owner_at(line: str, pos: int, mine: set[str], others: set[str]) -> str | None:
    """The character named nearest before pos in the line; else the first named after it in the same sentence.
    shortcut: nearest-name heuristic, not grammar ('handed Geralt an arrow' reads as Geralt's); upgrade to a parser
    if it misjudges real notes."""
    hits = []
    for name in mine | others:
        for m in re.finditer(rf"\b{re.escape(name)}\b", line):
            hits.append((m.start(), "self" if name in mine else name))
    before = [h for h in hits if h[0] < pos]
    if before:
        return max(before)[1]
    end = re.search(r"[.!?]", line[pos:])
    after = [h for h in hits if pos < h[0] < pos + (end.start() if end else len(line) - pos)]
    return min(after)[1] if after else None


def table_rows(text: str) -> list[list[str]]:
    rows = []
    for row in text.splitlines():
        if not row.strip().startswith("|"):
            continue
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if cells and cells[0] and not set(cells[0]) <= set("-: ") and cells[0].lower() != "item":
            rows.append(cells)
    return rows


def _sections(body: str) -> list[tuple[str, str]]:
    parts = SECTION.split(body)
    return list(zip(parts[1::2], parts[2::2]))


def item_rows(sec_text: dict[str, str], profile: bool) -> list[tuple[str, str, str]]:
    """(item name, qty, text holding its citations) per equipment row: Profile Equipment, or Character Starting items."""
    if not profile:
        return [(c[0], c[1] if len(c) > 1 else "", c[0]) for c in table_rows(sec_text.get("Starting items", ""))]
    parsed = table(sec_text.get("Equipment", ""))
    if not parsed:
        return []
    header, rows = parsed
    col = {k: i for i, k in enumerate(header)}
    cell = lambda r, k: r[col[k]] if k in col and col[k] < len(r) else ""
    return [(r[0], cell(r, "qty"), r[0] + " " + cell(r, "provenance")) for r in rows if r and r[0]]


def stated_number(value, line: str) -> bool:
    """Does the line state this number (digits, or a number word for 0-20)?"""
    words = [w for w, v in NUMBER_WORDS.items() if v == value]
    return bool(re.search(rf"\b({'|'.join([re.escape(str(value))] + words)})\b", line, re.I))


def check_profile_values(props: dict, body: str, note_path: str, src: dict[int, str], vault: str, add) -> None:
    """Profile structure through the compiler's reader, then: no mechanical value the source does not state."""
    note = SimpleNamespace(props=props, body=body, stem=os.path.splitext(os.path.basename(note_path))[0])
    compiled, errors, _ = profile_properties(vault, note)
    for e in errors:
        add("FAIL", "profile", e)
    comps = load_components(vault, PROFILE)
    for label, data in (compiled.get("profile") or {}).items():
        kind = comps[label]["type"]
        if kind in ("pool", "track"):
            for key, v in data.items():
                if v is not None:
                    add("FAIL", "mechanical", f"'{label}' {key} = {v!r}: pool and track values are the designer's; "
                        "leave them blank")
        elif kind == "table":
            numeric = {c["key"] for c in comps[label].get("columns", []) if c.get("type") == "number"}
            for row, cells in data.items():
                cites = cites_in(str(cells.get("provenance") or ""))
                for key in sorted(numeric):
                    v = cells.get(key)
                    if v is None or (label == "Equipment" and key == "qty"):  # qty: the count rule below
                        continue
                    if not any(n in src and stated_number(v, src[n]) for n in cites):
                        add("FAIL", "mechanical", f"'{label}' {row} {key} = {v!r}: no line cited in its provenance "
                            "states it (unsupported mechanical values stay blank)")


def layout_kinds(vault: str, name: str) -> dict[str, str]:
    """{component label: component type} (passport, table, rich-text, ...) from the vault's layout file."""
    with open(os.path.join(vault, "Sheetsmith layouts", f"{name}.sheetsmith"), encoding="utf-8") as fh:
        stack, kinds = list(json.load(fh).get("components", [])), {}
    while stack:
        c = stack.pop()
        kinds[c.get("label")] = c.get("type")
        stack += c.get("children") or c.get("components") or []
    return kinds


def item_findings(item: str, qty: str, cites: str, src: dict[int, str], mine: set[str], others: set[str],
                  character: str):
    """One equipment row against the source: (level, check, message, kind, lines). Kinds: no_item_word, citation,
    absent, other_owner (the row is wrong), count (only the qty is), tied/unowned/name_note (not failures)."""
    if CITE.search(item.replace("[[", "").replace("]]", "")) or "(" in item:
        yield "WARN", "items", f"{item!r}: line number or note inside the item name; the game will use the name as written", "name_note", []
    noun = head_noun(item)
    if not noun:
        yield "FAIL", "items", f"{item!r}: no item word to look for", "no_item_word", []
        return
    for n in cites_in(cites):
        if n in src and not mentions(src[n], noun):
            yield "FAIL", "items", f"{item!r}: cited line [{n}] does not mention {noun!r}", "citation", [n]
    owners = {}
    for n, line in src.items():
        for pos in mentions(line, noun):
            owners.setdefault(owner_at(line, pos, mine, others), []).append(n)
    lines = sorted({n for ns in owners.values() for n in ns})
    if not lines:
        yield "FAIL", "items", f"{item!r}: {noun!r} is not in the source lines", "absent", []
    elif "self" in owners:
        yield "OK", "items", f"{item!r}: with {character} on line(s) {sorted(set(owners['self']))}", "tied", sorted(set(owners["self"]))
    elif any(o for o in owners if o):
        other = ", ".join(f"{o} {sorted(set(ns))}" for o, ns in owners.items() if o)
        yield "FAIL", "items", f"{item!r}: the lines tie {noun!r} only to another character ({other}), never to {character}", "other_owner", lines
    else:
        yield "WARN", "items", f"{item!r}: {noun!r} is on line(s) {lines} but no character is named with it", "unowned", lines
    if qty:
        tied = [src[n] for n in owners.get("self", [])]
        spelled = "|".join([re.escape(qty)] + [w for w, v in NUMBER_WORDS.items() if str(v) == qty]
                           + (["a", "an"] if qty == "1" and stem(noun) == noun.lower() else []))  # "a bow" states one; not for plurals
        # the number must stand just before the item word ('twelve heavy arrows'): up to two plain words between,
        # no comma and no article/possessive, so 'a cloak, her bow' does not count the bow
        gap = r"(?:\s+(?!(?:a|an|the|his|her|their|its|my|your|and|or|of)\b)[a-z-]+){0,2}"
        stated = qty.isdigit() and any(re.search(rf"\b({spelled})\b{gap}\s+[a-z]*{re.escape(stem(noun))}", t, re.I)
                                       for t in tied)
        if not stated:
            yield "FAIL", "counts", f"{item!r}: Qty {qty!r} is not stated in {character}'s lines (counts are the designer's)", "count", []


def check(note_path: str, source_path: str, vault: str, character: str | None = None) -> list[dict]:
    out = []

    def add(level, check_name, msg):
        out.append({"level": level, "check": check_name, "message": msg})

    text = open(note_path, encoding="utf-8").read()
    src = read_source(source_path)

    # --- structure: what SheetSmith and the Codex compiler need to read the note at all
    first = text.split("\n", 1)[0]
    if first != "---":
        add("FAIL", "frontmatter", f"first line is {first!r}, not exactly '---' (trailing spaces count): "
            "Obsidian will not see the properties, so SheetSmith reads nothing")
        props, body = {}, text
    else:
        try:
            props, body = split_frontmatter(text)
        except (NoteError, ValueError) as e:
            add("FAIL", "frontmatter", str(e))
            props, body = {}, text
    layout_name = props.get("sheet-layout")
    labels = {}
    if not layout_name:
        add("FAIL", "frontmatter", "no sheet-layout property: SheetSmith will not show this note as a sheet")
    else:
        try:
            labels = load_layout(vault, layout_name)
        except (OSError, ValueError) as e:
            add("FAIL", "layout", f"layout {layout_name!r} unreadable in vault: {e}")
    if labels:
        layout_types = layout_kinds(vault, layout_name)
        heads = SECTION.findall(body)
        labels = {k: v for k, v in labels.items() if layout_types.get(k) not in CONTAINERS}
        expected = list(labels)
        missing = [h for h in expected if h not in heads]
        extra = [h for h in heads if h not in labels]
        if missing and layout_name == PROFILE:  # on a Profile an absent section is an empty one; merge re-adds it
            add("WARN", "headings", f"missing sections, read as empty (merge_profile adds the headings): {missing}")
        elif missing:
            add("FAIL", "headings", f"missing sections: {missing}")
        if extra:
            add("WARN", "headings", f"sections not in layout {layout_name!r} (ignored by SheetSmith): {extra}")
        present = [h for h in heads if h in labels]
        if present != [h for h in expected if h in present]:
            add("WARN", "headings", "sections are not in layout order")
        sheet_secs, problems = sections(body)
        for p in problems:
            add("FAIL", "sheet blocks", p)
        for label, kind in layout_types.items():
            if label not in heads:
                continue
            if kind in ("table", "rich-text") and label in sheet_secs:
                add("FAIL", "sheet blocks", f"'{label}' is a {kind} section but holds a ```sheet block: SheetSmith reads it as empty")
            elif kind not in ("table", "rich-text") and label not in sheet_secs:
                section_text = dict(_sections(body)).get(label, "")
                if layout_name != PROFILE or section_text.strip():  # an empty Profile section is simply absent
                    add("FAIL", "sheet blocks", f"'{label}' has no ```sheet block")

    parts = SECTION.split(body)
    sec_text = dict(zip(parts[1::2], parts[2::2]))
    if not character:
        ident = re.search(r"^name:[ \t]*(\S.*)$", sec_text.get("Identity", ""), re.M)
        character = ident.group(1).strip() if ident else str(props.get("title") or "")
    if not character:
        add("FAIL", "identity", "no character name (Identity name: is empty); pass --character")
        return out
    mine, others = character_names(vault, character, props)

    # --- citations: every [n] must be a line of the source
    for n in sorted(set(cites_in(body))):
        if n not in src:
            add("FAIL", "citations", f"[{n}] is cited but is not one of the source's lines")

    profile = layout_name == PROFILE and labels
    if profile:
        check_profile_values(props, body, note_path, src, vault, add)

    # --- items: each row must be in the text, tied to this character, and carry no invented count
    for item, qty, cites in item_rows(sec_text, profile):
        for level, check_name, msg, _kind, _lines in item_findings(item, qty, cites, src, mine, others, character):
            add(level, check_name, msg)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("note")
    ap.add_argument("source")
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--character")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        results = check(a.note, a.source, a.vault, a.character)
    except OSError as e:
        print(f"cannot read input: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(results, indent=1))
    else:
        for r in results:
            print(f"{r['level']:4}  {r['check']}: {r['message']}")
        fails = sum(r["level"] == "FAIL" for r in results)
        print(f"\n{fails} FAIL, {sum(r['level'] == 'WARN' for r in results)} WARN")
    return 1 if any(r["level"] == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
