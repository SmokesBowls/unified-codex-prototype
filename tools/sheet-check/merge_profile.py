#!/usr/bin/env python3
"""Copy sections from a checked Goblin note into a Codex character note. Last step of the profile pipeline.

  Goblin (Profile preset) -> sheet_check.py (no FAIL) -> merge_profile.py -> Codex note

Rules:
- The Codex note's frontmatter and every section with content are kept exactly as they are, so values the
  designer wrote by hand always survive.
- Only sections the Codex note lacks or has empty are filled, in layout order; --sections limits which ones.
- Keys the frontmatter already declares are blanked (the compiler refuses a value declared twice).
- Ob-Scene Profile (target layout): Goblin's values are kept as checked. sheet_check has already refused every
  mechanical value the source does not state, so what remains is supported.
- Ob-Scene Character (backward compatibility): number and yes/no values in ```sheet blocks are blanked as before,
  unless --keep-sheet-values.
- The Goblin note must pass sheet_check with no FAIL, or nothing is written.

Usage (repo root):
  python3 tools/sheet-check/merge_profile.py GOBLIN_NOTE CODEX_NOTE SOURCE [--vault codex_vault]
      [--sections Identity,Appearance] [--keep-sheet-values] [--write]
Without --write the merged note is printed and nothing changes. Exit 0 ok, 1 refused, 2 bad input.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sheet_check  # noqa: E402
from codex.sheet import LAYOUTS, PROFILE, PROFILE_IDENTITY_FIELDS, load_layout  # noqa: E402  (sheet_check put the repo root on sys.path)

HEADING = re.compile(r"^## ([^\n]*?)[ \t]*$", re.M)  # unlike codex.sheet.SECTION, keeps the blank lines after it
DESIGN_VALUE = re.compile(r"^\s*(-?\d+(\.\d+)?|yes|no|true|false)\s*$", re.I)


def split_note(text: str) -> tuple[str, str, dict[str, str], list[str]]:
    """(frontmatter block incl. '---' lines, text before the first section, {label: section text}, label order)."""
    m = re.match(r"\A---\n.*?\n---\n", text, re.S)
    head, body = (m.group(0), text[m.end():]) if m else ("", text)
    parts = HEADING.split(body)
    return head, parts[0], dict(zip(parts[1::2], parts[2::2])), parts[1::2]


def blank_sheet_values(section: str, declared: set[str] = frozenset(), keep_values: bool = False) -> str:
    """Blank keys the frontmatter already declares, and (unless keep_values) number/yes-no values."""
    out, inside = [], False
    for line in section.split("\n"):
        if re.match(r"^```sheet\s*$", line):
            inside = True
        elif inside and re.match(r"^```\s*$", line):
            inside = False
        elif inside and ":" in line and (line.split(":", 1)[0].strip() in declared
                                         or (not keep_values and DESIGN_VALUE.match(line.split(":", 1)[1]))):
            line = line.split(":", 1)[0] + ":"  # numbers and switches are design decisions; text (name, role) stays
        out.append(line)
    return "\n".join(out)


def frontmatter_keys(layout: str, ids: dict[str, str], props: dict) -> dict[str, set[str]]:
    """{section label: sheet keys} whose Codex property the frontmatter already declares (the compiler refuses
    a value declared in both places)."""
    if layout == PROFILE:  # the compiler's rule: a field present in frontmatter (even null) is declared there
        keys = {key for key, field in PROFILE_IDENTITY_FIELDS.items() if field in props or f"{field}_basis" in props}
        return {"Identity": keys} if keys else {}
    label_of = {cid: label for label, cid in ids.items()}
    out: dict[str, set[str]] = {}
    for (cid, key), (prop, _kind) in (LAYOUTS.get(layout) or {}).get("fields", {}).items():
        if key != "*" and props.get(prop) not in (None, "", []) and cid in label_of:
            out.setdefault(label_of[cid], set()).add(key)
    return out


def merge(goblin_text: str, codex_text: str, labels: list[str], take: set[str] | None, keep_values: bool,
          kinds: dict[str, str], declared: dict[str, set[str]] | None = None) -> tuple[str, list[str], list[str]]:
    """(merged note, sections filled from Goblin, layout sections added as empty headings)."""
    declared = declared or {}
    head, pre, have, order = split_note(codex_text)
    if not head:
        raise ValueError("Codex note has no frontmatter")
    _, _, goblin, _ = split_note(goblin_text)
    added, empty, out = [], [], [head + pre.rstrip("\n") + ("\n\n" if pre.strip() else "\n")]
    for label in labels:
        if have.get(label, "").strip():  # a section with content is the author's: kept exactly
            out.append(f"## {label}{have[label].rstrip()}\n\n")
        elif goblin.get(label, "").strip() and (take is None or label in take):  # an empty Goblin section adds nothing
            sec = goblin[label]
            if kinds.get(label) not in ("table", "rich-text"):
                sec = blank_sheet_values(sec, declared.get(label, set()), keep_values)
            out.append(f"## {label}{sec.rstrip()}\n\n")
            added.append(label)
        else:  # keep the layout complete: SheetSmith expects every section
            out.append(f"## {label}\n\n")
            empty.append(label)
    for label in order:  # sections that are not part of the layout stay, after the layout's
        if label not in labels:
            out.append(f"## {label}{have[label].rstrip()}\n\n")
    return "".join(out).rstrip("\n") + "\n", added, empty


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("goblin_note")
    ap.add_argument("codex_note")
    ap.add_argument("source")
    ap.add_argument("--vault", default=os.path.join(sheet_check.ROOT, "codex_vault"))
    ap.add_argument("--sections", help="comma-separated section names to take (default: every missing one)")
    ap.add_argument("--keep-sheet-values", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    try:
        goblin_text = open(a.goblin_note, encoding="utf-8").read()
        codex_text = open(a.codex_note, encoding="utf-8").read()
        results = sheet_check.check(a.goblin_note, a.source, a.vault)
        layout = sheet_check.split_frontmatter(goblin_text)[0].get("sheet-layout")
        kinds = sheet_check.layout_kinds(a.vault, layout)
        labels = [lb for lb in load_layout(a.vault, layout) if kinds.get(lb) not in sheet_check.CONTAINERS]
    except (OSError, ValueError) as e:
        print(f"cannot read input: {e}", file=sys.stderr)
        return 2
    fails = [r for r in results if r["level"] == "FAIL"]
    if fails:
        print("refused: the Goblin note does not pass sheet_check:", file=sys.stderr)
        for r in fails:
            print(f"  FAIL {r['check']}: {r['message']}", file=sys.stderr)
        return 1
    take = {s.strip() for s in a.sections.split(",")} if a.sections else None
    if take and (unknown := take - set(labels)):
        print(f"not sections of layout {layout!r}: {sorted(unknown)}", file=sys.stderr)
        return 2
    try:
        props = sheet_check.split_frontmatter(codex_text)[0]
        declared = frontmatter_keys(layout, load_layout(a.vault, layout), props)
        keep = a.keep_sheet_values or layout == PROFILE
        merged, added, empty = merge(goblin_text, codex_text, labels, take, keep, kinds, declared)
    except ValueError as e:
        print(f"cannot merge: {e}", file=sys.stderr)
        return 2
    if a.write:
        with open(a.codex_note, "w", encoding="utf-8") as fh:
            fh.write(merged)
        print(f"wrote {a.codex_note}: filled {added or 'nothing'}; empty headings {empty or 'none'}")
    else:
        print(merged)
        print(f"--- dry run: would fill {added or 'nothing'}; empty headings {empty or 'none'}; nothing written",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
