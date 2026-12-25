"""Scene scope for the chapter passes (owner 2026-12-25, Ob-Scene Phase C): read only the creator's selections.

  --scope "L:C-L:C[,L:C-L:C...]"   one or more selections of one chapter, as the Akashic composer anchors them:
                                   1-based line, column in Unicode code points, end exclusive. Separate selections
                                   stay separate; nothing between them is read.

How it scopes without a synthetic manuscript: every character outside the selections is replaced by a space in the
pass's in-memory copy of the chapter, so each line keeps its length, every line number and character offset stays
the source's own, and Lexicon occurrence ids still map by offset. A line wholly outside is blank, which every pass
already skips, and blank lines end paragraphs, so no paragraph reaches across a selection's edge. Ledger
occurrences outside the selections are dropped before retrieval. The chapter file and the ledger are never written.
Without --scope a pass reads the whole chapter as before.
"""
from __future__ import annotations

import re

SPEC = re.compile(r"^(\d{1,6}):(\d{1,7})-(\d{1,6}):(\d{1,7})$")


class ScopeError(ValueError):
    pass


def parse(spec: str) -> list[tuple[int, int, int, int]]:
    spans = []
    for part in (spec or "").split(","):
        m = SPEC.fullmatch(part.strip())
        if not m:
            raise ScopeError(f"--scope expects L:C-L:C[,L:C-L:C...]: {part!r}")
        a, b, c, d = map(int, m.groups())
        if a < 1 or (c, d) <= (a, b):
            raise ScopeError(f"--scope selection {part!r} must start on line 1 or later and end after it starts")
        spans.append((a, b, c, d))
    return sorted(spans)


def canonical(spans: list[tuple[int, int, int, int]]) -> str:
    return ",".join(f"{a}:{b}-{c}:{d}" for a, b, c, d in spans)


def offsets(lines: list[str]) -> list[int]:
    out, pos = [], 0
    for ln in lines:
        out.append(pos)
        pos += len(ln) + 1
    return out


def ranges(lines: list[str], spans: list[tuple[int, int, int, int]]) -> list[tuple[int, int]]:
    """Each selection as [start, end) character offsets in the chapter text."""
    offs, out = offsets(lines), []
    for a, b, c, d in spans:
        if c > len(lines) or b > len(lines[a - 1]) or d > len(lines[c - 1]):
            raise ScopeError(f"--scope selection {a}:{b}-{c}:{d} is not inside this chapter ({len(lines)} lines)")
        out.append((offs[a - 1] + b, offs[c - 1] + d))
    return out


def mask(lines: list[str], spans: list[tuple[int, int, int, int]]) -> list[str]:
    """The chapter with every character outside the selections replaced by a space (same line lengths)."""
    keep = ranges(lines, spans)
    offs, out = offsets(lines), []
    for n, ln in enumerate(lines):
        s0 = offs[n]
        chars = [" "] * len(ln)
        for a, b in keep:
            for i in range(max(a, s0), min(b, s0 + len(ln))):
                chars[i - s0] = ln[i - s0]
        out.append("".join(chars))
    return out


def keep_occurrences(occ: list[dict], lines: list[str], spans: list[tuple[int, int, int, int]]) -> list[dict]:
    """Ledger occurrences that lie wholly inside a selection."""
    keep = ranges(lines, spans)
    return [o for o in occ if any(a <= o["start"] and o["end"] <= b for a, b in keep)]


def selection_of_line(spans: list[tuple[int, int, int, int]]) -> dict[int, int]:
    """Line number -> index of the selection holding it. Context never crosses from one selection to another:
    separate passages of a scene are not neighbouring paragraphs (the text does not say they are adjacent)."""
    return {n: i for i, (a, _, c, _) in enumerate(spans) for n in range(a, c + 1)}


def describe(spans: list[tuple[int, int, int, int]]) -> dict:
    return {"selections": canonical(spans), "basis": "scene scope: only these selections were read (tools/chapter-index/scope.py)"}


if __name__ == "__main__":  # self-check
    text = ["book 1", "chapter 001-x", "", "The pool lies by the forge.", "The Queen waits in the Citadel.", "Tran sits."]
    sp = parse("4:0-4:27,6:0-6:4")
    m = mask(text, sp)
    assert [len(x) for x in m] == [len(x) for x in text] and m[4].strip() == "" and m[5] == "Tran      "
    occ = [{"start": offsets(text)[4], "end": offsets(text)[4] + 3}, {"start": offsets(text)[3] + 4, "end": offsets(text)[3] + 8}]
    assert keep_occurrences(occ, text, sp) == [occ[1]]
    assert selection_of_line(parse("4:0-5:2,8:0-8:1")) == {4: 0, 5: 0, 8: 1}
    for bad in ("4:5-4:2", "x", "0:0-1:1"):
        try:
            parse(bad)
            raise AssertionError(bad)
        except ScopeError:
            pass
    print("scope self-check ok")
