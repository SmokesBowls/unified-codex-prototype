"""Deterministic corrections to a Goblin Profile draft, applied before sheet_check. Python enforces; the model extracts.

Equipment rows are judged with sheet_check's own rule (item_findings), so the corrector and the checker cannot drift:
  - a qty the character's lines do not state is cleared (stated quantities stay as written)
  - a citation whose line lacks the item word is removed when another cited line does hold the item
  - a row whose item or citation does not hold (cited line lacks the item word, the item is not in the lines, or the
    lines tie it to someone else) is taken out of the draft and QUARANTINED: kept in full in the review report with
    its cited lines, the reasons, and the lines where the item word does stand with this character
Only Goblin drafts are corrected. Codex notes (authored values) are never touched here: merge_profile fills only
their empty sections.
"""
from __future__ import annotations

import re

from codex.notes import split_frontmatter
from codex.sheet import CELL, SECTION, table
from sheet_check import CITE, character_names, cites_in, item_findings

ROW_WRONG = {"no_item_word", "citation", "absent", "other_owner"}


def _table_span(lines: list[str]) -> tuple[int, int] | None:
    start = next((i for i, ln in enumerate(lines) if ln.strip().startswith("|")), None)
    if start is None:
        return None
    end = start
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    return start, end


def correct(text: str, src: dict[int, str], vault: str, character: str) -> tuple[str, list[dict], list[dict]]:
    """(corrected draft, corrections, quarantined rows). A draft without an Equipment table comes back unchanged."""
    props, _ = split_frontmatter(text)
    head = re.search(r"^## Equipment[ \t]*$", text, re.M)
    if not head:
        return text, [], []
    nxt = SECTION.search(text, head.end())
    sec = text[head.end(): nxt.start() if nxt else len(text)]
    parsed, lines = table(sec), sec.split("\n")
    span = _table_span(lines)
    if not parsed or not span:
        return text, [], []
    header, rows = parsed
    col = {k: i for i, k in enumerate(header)}
    raw = lines[span[0]:span[1]]
    mine, others = character_names(vault, character, props)
    kept, corrections, quarantine = [], [], []
    for raw_ln, cells in zip(raw[2:], rows):
        cell = lambda k: cells[col[k]] if k in col and col[k] < len(cells) else ""
        if not cells or not cells[0]:
            kept.append(raw_ln)
            continue
        cites = cells[0] + " " + cell("provenance")
        found = list(item_findings(cells[0], cell("qty"), cites, src, mine, others, character))
        wrong = [f for f in found if f[0] == "FAIL" and f[3] in ROW_WRONG]
        bad_cites = {f[4][0] for f in wrong if f[3] == "citation"}
        cited = cites_in(cell("provenance"))
        good = [n for n in cited if n not in bad_cites]
        if wrong and all(f[3] == "citation" for f in wrong) and good and not CITE.search(cells[0]):
            # some citations hold: keep the row, drop only the ones that do not
            parts = CELL.split(raw_ln.strip().strip("|"))
            parts[col["provenance"]] = f" [{', '.join(map(str, good))}] "
            raw_ln = "|" + "|".join(parts) + "|"
            corrections.append({"item": cells[0], "field": "provenance", "was": cell("provenance"),
                                "now": f"[{', '.join(map(str, good))}]", "reason": "; ".join(f[2] for f in wrong)})
            wrong = []
        if wrong:
            quarantine.append({
                "item": cells[0], "row": raw_ln.strip(), "reasons": [f[2] for f in wrong],
                "cited_lines": {n: src.get(n) for n in sorted(set(cites_in(cites)))},
                "lines_with_character": next((f[4] for f in found if f[3] == "tied"), [])})
            continue
        count = next((f for f in found if f[3] == "count"), None)
        if count:
            parts = CELL.split(raw_ln.strip().strip("|"))
            parts[col["qty"]] = "  "
            raw_ln = "|" + "|".join(parts) + "|"
            corrections.append({"item": cells[0], "field": "qty", "was": cell("qty"), "now": "", "reason": count[2]})
        kept.append(raw_ln)
    if not quarantine and not corrections:
        return text, [], []
    # no rows left: the section is empty (a bare header would read as an authored, empty table)
    new_lines = lines[:span[0]] + (raw[:2] + kept if kept else []) + lines[span[1]:]
    new_sec = "\n".join(new_lines)
    if not kept:
        new_sec = "\n\n" if nxt else "\n"
    return text[:head.end()] + new_sec + text[nxt.start() if nxt else len(text):], corrections, quarantine


def quarantine_md(name: str, items: list[dict]) -> str:
    """The review report's quarantine section: each row in full, why it was held back, and its cited lines."""
    out = [f"# Quarantined equipment rows: {name}\n",
           "Rows taken out of the draft because their item or citation did not hold. Nothing is lost: restore a row "
           "by hand after checking it against the lines.\n"]
    for q in items:
        out.append(f"## {q['item']}  ({q.get('from', '')})\n\n`{q['row']}`\n")
        out += [f"- {r}" for r in q["reasons"]]
        out.append("")
        for n, line in q["cited_lines"].items():
            out.append(f"> [{n}] {line if line is not None else '(not a line of this evidence)'}\n")
        if q["lines_with_character"]:
            out.append(f"Lines where the item word stands with {name}: {q['lines_with_character']}\n")
    return "\n".join(out) + "\n"
