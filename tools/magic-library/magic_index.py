#!/usr/bin/env python3
"""Index the named entries (spells, combinations, abilities) in the organized Magic Library. Python only, no LLM.

Reads 'Magic Library Organized/' (the working copies; owner 2026-12-17) and writes an index into the Codex
(codex_vault/Index/Magic/). Nothing is merged, approved, owned or made playable.

  entry     a short name line followed by 'Label: value' lines (Effect, Element, Damage, Visual/Auditory Cue, ...);
            indented or bulleted lines after a field belong to that field. Text is kept word for word.
  numbers   percentages, turns, costs: kept as written, marked as placeholders (not balance values).
  book      each entry name is looked up, exact and case-sensitive, in every chapter of the Lexicon ledger; hits get
            the temporary occurrence id of their first word (unofficial ledger).
  folder    the organized folder an entry came from is a source fact, not ownership or eligibility.

Usage:  python3 tools/magic-library/magic_index.py --ledger LEDGER_DIR [--vault DOWNLOADS_VAULT] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
from chapter_index import read_occurrences  # noqa: E402

FIELD = re.compile(r"^\s*(?:[-*•·]\s*)?\**([A-Z][\w /&'’()+-]{1,40}?)\**\s*:\s*\**\s*(.*?)\s*$")
NUMBER = re.compile(r"\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?\s*(?:turns?|rounds?|seconds?|MP|HP|AP|SP|tiles?)\b", re.I)
SPELL_FIELDS = {"effect", "element", "damage", "status", "mp cost", "visual/auditory cue", "battlefield effect", "aoe",
                "debuff", "healing", "duration", "base effect", "visual", "ability", "co-op effect", "cost",
                "level 1", "level 2", "level 3", "infusion", "synergy", "resource", "risk", "description",
                "basic attack", "enhanced attack", "ultimate", "mp cost"}
SKIP_DIRS = ("11 Battletest", "10 Combat and Gameplay Design", "12 Research and Historical Notes", "13 Media")
GENERIC = re.compile(r"^(level \d+|basic attack|enhanced attack|ultimate|core spells.*|advanced spells.*|"
                     r"passive.*|role|personality|example|note|summary|overview)$", re.I)


def clean_name(line: str) -> str:
    s = re.sub(r"^\s*(#+|\d+[.)]|[-*•·])\s*", "", line.strip())
    s = s.strip("*_` ").rstrip(":").strip("*_` ")
    return re.sub(r"\s+", " ", s)


def is_name(line: str) -> bool:
    s = clean_name(line)
    f = FIELD.match(line)
    return 1 < len(s) <= 70 and not (f and (f.group(2) or line[:1].isspace())) and not s.endswith((".", "?", "!", ",")) \
        and s[:1].isupper() and len(s.split()) <= 9


def name_line(raw: str) -> tuple[str, bool] | None:
    """(name, bulleted 'Name:' line) when raw names an entry. 'Flame's Fury:' or '· Phoenix's Mercy (...):' alone on
    a line is a name; an empty known field ('    Base Effect:') is not."""
    bullet = raw.lstrip()[:1] in "-*•·"
    m = FIELD.match(raw)
    label = m.group(1).strip() if m else ""
    if m and not m.group(2) and (label.lower() not in SPELL_FIELDS or GENERIC.match(label)) \
            and (not raw[:1].isspace() or bullet):  # an empty 'Level 1:' heads the lines below it
        return clean_name(raw), bullet
    if m:
        return None
    return (clean_name(raw), bullet and raw.rstrip().endswith(":")) if is_name(raw) else None


def entries(lines: list[str]) -> list[dict]:
    """Named entries with their fields; a name must be followed by a field before the next name. A bulleted
    'Name:' line may instead be followed by one prose paragraph, kept as its Description. A generic name
    ('Level 1') takes the heading above it: 'LIGHTNING — Level 1'."""
    out, cur, last, heading = [], None, None, None
    for n, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        nm = name_line(raw)
        m = FIELD.match(raw) if nm is None else None
        if m and cur is not None:
            last = {"label": m.group(1).strip(), "text": m.group(2), "line": n}
            cur["fields"].append(last)
        elif nm and not (raw[:1].isspace() and last is not None and not nm[1]):
            if cur and cur["fields"]:
                out.append(cur)
            elif cur and not GENERIC.match(cur["name"]):
                heading = cur["name"]                                  # a name with no fields heads what follows
            name = f"{heading} — {nm[0]}" if GENERIC.match(nm[0]) and heading else nm[0]
            cur, last = {"name": name, "line": n, "fields": [], "prose_ok": nm[1]}, None
        elif last is not None and (raw[:1].isspace() or raw.lstrip()[:1] in "-*•·"):
            last["text"] = (last["text"] + " " + raw.strip()).strip()   # continuation of the field above
        elif cur is not None and not cur["fields"] and cur["prose_ok"]:
            last = {"label": "Description", "text": raw.strip(), "line": n, "from_prose": True}
            cur["fields"].append(last)
        elif cur is not None and not cur["fields"]:
            cur = None                                                 # prose after a short line: not an entry
    if cur and cur["fields"]:
        out.append(cur)
    for e in out:
        e.pop("prose_ok", None)
        e["spell_like"] = any(f["label"].lower() in SPELL_FIELDS for f in e["fields"])
        e["placeholder_numbers"] = sorted({x.group(0) for f in e["fields"] for x in NUMBER.finditer(f["text"])})
    return out


def chapter_texts(ledger: str) -> list[tuple[str, str, str]]:
    m = json.load(open(os.path.join(ledger, "manifest.json"), encoding="utf-8"))
    return [(c["chapter_key"], c["path"], open(os.path.join(m["source_root"], c["path"]), encoding="utf-8").read())
            for c in m["chapters"]]


def book_hits(names: set[str], chapters, ledger: str) -> dict[str, list[dict]]:
    hits: dict[str, list[dict]] = {}
    pats = {n: re.compile(r"(?<![\w'’])" + re.escape(n) + r"(?![\w])") for n in names}
    for key, path, text in chapters:
        found = [(n, m.start()) for n, p in pats.items() for m in p.finditer(text)]
        if not found:
            continue
        occ = read_occurrences(os.path.join(ledger, "chapters", key, "occurrences.tsv"))
        starts = {o["start"]: o["occ"] for o in occ}
        for n, s in found:
            hits.setdefault(n, []).append({"chapter": key, "path": path, "line": text.count("\n", 0, s) + 1,
                                           "occ": starts.get(s), "ref": f"{key}#{starts[s]}" if s in starts else None})
    return hits


def note_md(idx: dict) -> str:
    out = ["---", "index_kind: magic", "source: Magic Library Organized (Downloads vault)",
           "index_basis: named entries with fields, Python only", "ids: temporary (unofficial Lexicon ledger)",
           "tags:", "- codex/index", "---", "", "# Magic index", "",
           "Named entries found in the organized magic sources, word for word. Numbers are placeholders, not balance. "
           "The folder is where the source sits: not ownership, not availability. Nothing here is approved.", "",
           "| | |", "|---|---|"] + [f"| {k.replace('_', ' ')} | {v} |" for k, v in idx["counts"].items()]
    hits = [e for e in idx["entries"] if e["book"]]
    out += ["", f"## Named in the manuscript ({len({e['name'] for e in hits})} names)", ""]
    seen = set()
    for e in sorted(hits, key=lambda e: -len(e["book"])):
        if e["name"] in seen:
            continue
        seen.add(e["name"])
        chs = sorted({h["chapter"] for h in e["book"]})
        refs = ", ".join(h["ref"] or f"{h['chapter']} L{h['line']}" for h in e["book"][:4])
        out.append(f"- **{e['name']}** ×{len(e['book'])} in {len(chs)} chapter(s): {refs}"
                   + (" …" if len(e["book"]) > 4 else ""))
    for cat in sorted({e["category"] for e in idx["entries"]}):
        out += ["", f"## {cat}", ""]
        for src in sorted({e["source"] for e in idx["entries"] if e["category"] == cat}):
            es = [e for e in idx["entries"] if e["source"] == src]
            out += [f"### {os.path.basename(src)}", ""]
            for e in es:
                f = {x["label"]: x["text"] for x in e["fields"]}
                bits = [f"{k}: {v[:140]}{'…' if len(v) > 140 else ''}" for k, v in f.items()
                        if k.lower() in ("element", "effect", "visual/auditory cue", "visual", "base effect")][:3]
                out.append(f"- **{e['name']}** (L{e['line']}{', book ×' + str(len(e['book'])) if e['book'] else ''})"
                           + (": " + " · ".join(bits) if bits else f": {len(e['fields'])} fields"))
            out.append("")
    if idx["no_entries"]:
        out += ["## Sources with no named entries (prose; read directly)", ""]
        out += [f"- {s}" for s in idx["no_entries"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--vault", default=os.path.expanduser("~/Downloads/obsidianburdenNov25"))
    ap.add_argument("--out", default=os.path.join(ROOT, "codex_vault", "Index", "Magic"))
    a = ap.parse_args(argv)
    lib = os.path.join(a.vault, "Magic Library Organized")
    org = json.load(open(os.path.join(lib, "organized_manifest.json"), encoding="utf-8"))
    sha_of = {i["dest"]: i["sha256"] for i in org["items"]}
    all_entries, no_entries = [], []
    for dest in sorted(sha_of):
        if not dest.endswith((".txt", ".md")) or dest.startswith(SKIP_DIRS):
            continue
        lines = open(os.path.join(lib, dest), encoding="utf-8", errors="replace").read().split("\n")
        es = [e for e in entries(lines) if not GENERIC.match(e["name"])]
        if not es:
            no_entries.append(dest)
        for e in es:
            e.update({"source": dest, "category": dest.split("/")[0], "source_sha256": sha_of[dest]})
        all_entries += es
    names = {e["name"] for e in all_entries if len(e["name"]) > 3 and "+" not in e["name"]}
    hits = book_hits(names, chapter_texts(a.ledger), a.ledger)
    for e in all_entries:
        e["book"] = hits.get(e["name"], [])
    idx = {"basis": "named entries + fields, Python only; numbers are placeholders; not approved or owned",
           "entries": all_entries, "no_entries": no_entries,
           "counts": {"sources_read": len({e["source"] for e in all_entries}) + len(no_entries),
                      "sources_with_entries": len({e["source"] for e in all_entries}),
                      "entries": len(all_entries), "spell_like_entries": sum(e["spell_like"] for e in all_entries),
                      "distinct_names": len({e["name"] for e in all_entries}),
                      "names_found_in_manuscript": len({e["name"] for e in all_entries if e["book"]}),
                      "manuscript_mentions": sum(len(v) for v in hits.values()),
                      "entries_with_placeholder_numbers": sum(bool(e["placeholder_numbers"]) for e in all_entries)}}
    os.makedirs(a.out, exist_ok=True)
    json.dump(idx, open(os.path.join(a.out, "magic index.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(a.out, "magic index.md"), "w", encoding="utf-8").write(note_md(idx))
    print(json.dumps(idx["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
