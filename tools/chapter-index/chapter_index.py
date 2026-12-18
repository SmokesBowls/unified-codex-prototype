#!/usr/bin/env python3
"""Index a chapter, don't interpret it: which Codex entries the chapter names, and exactly where (Lexicon occurrences).

  known       every Codex entry (Characters, Locations, Factions, Objects) whose title or alias occurs in the chapter
              as exact text, matched on Lexicon's own tokens (same tokenizer, case-sensitive; an alias that starts
              with a lowercase word also matches sentence-initially). Longest name wins where names overlap.
  candidates  capitalised words the Codex does not cover and the manuscript never writes in lowercase (Lexicon
              counts): names worth a look. Not classified.
Every entry is a MENTION, not presence: a name in the text says nothing about who is physically there.
Occurrence ids are temporary ids from an unofficial Lexicon ledger, per chapter: '<chapter key>#w6822occ3' resolves to line, start, end in the source.
No model, no attribution, no Codex writes. Reads the ledger (python3 -m tier3.lexicon.manuscript) and the vault.

Output: OUT/<NNN chapter title>/<NNN> names.md (+ .json), one folder per chapter (the object pass writes
<NNN> objects.md beside it). Notes carry no 'category', so the Codex compiler never reads them as records.

Usage (repo root):
  python3 tools/chapter-index/chapter_index.py --ledger DIR --out DIR [--chapter KEY ...] [--vault codex_vault]
      [--engain /home/.../EngAIn]
Without --chapter every chapter in the ledger is indexed.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
from codex.notes import NoteError, split_frontmatter  # noqa: E402

GROUPS = ("Characters", "Locations", "Factions", "Objects")
SENTENCE_OPENERS = {".", "!", "?", ":", "—", "…", '"', "“", "‘", "*", "**", "(", "["}
DEFAULT_ENGAIN = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn"


def lexicon(engain: str):
    sys.path.insert(0, engain)
    from tier3.lexicon import manuscript, tokenizer  # read-only use of EngAIn's tokenizer
    return manuscript, tokenizer


def name_forms(name: str, tok) -> list[tuple[str, ...]]:
    """A name as Lexicon token texts; an alias starting lowercase ('the Harbinger') also as sentence-initial."""
    v = tok.Vocab()
    toks, _, _ = tok.tokenize(name, v)
    seq = tuple(t["text"] for t in toks)
    forms = [seq] if seq else []
    if seq and seq[0][:1].islower():
        forms.append((seq[0][:1].upper() + seq[0][1:],) + seq[1:])
    return forms


def codex_names(vault: str, tok) -> dict[tuple[str, ...], dict]:
    """token sequence -> {record_ref, title, group, surface}"""
    out = {}
    for group in GROUPS:
        folder = os.path.join(vault, group)
        for fn in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not fn.endswith(".md"):
                continue
            try:
                fm, _ = split_frontmatter(open(os.path.join(folder, fn), encoding="utf-8").read())
            except (NoteError, ValueError):
                continue
            if not fm.get("id"):
                continue
            title = str(fm.get("title") or fn[:-3])
            for surface in {title, fn[:-3], *(str(a) for a in fm.get("aliases") or [])}:
                for form in name_forms(surface, tok):
                    prev = out.get(form)
                    if prev and prev["record_ref"] != fm["id"]:
                        prev.setdefault("also", []).append(fm["id"])  # one surface, two entries: shown, not resolved
                        continue
                    out[form] = {"record_ref": fm["id"], "title": title, "group": group, "surface": surface,
                                 "note": f"{group}/{fn[:-3]}"}
    return out


def read_occurrences(path: str) -> list[dict]:
    # Lexicon writes plain tab-joined text (no CSV quoting): a bare '"' token must not be read as a quote
    with open(path, encoding="utf-8", newline="") as fh:
        return [dict(r, line=int(r["line"]), start=int(r["start"]), end=int(r["end"]))
                for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)]


def index_chapter(key: str, occ: list[dict], names: dict, counts: dict, manuscript, header_lines: set) -> dict:
    by_len = sorted({len(f) for f in names}, reverse=True)
    known, used = {}, set()
    i = 0
    while i < len(occ):
        hit = None
        for n in by_len:
            seq = tuple(o["text"] for o in occ[i:i + n])
            if len(seq) == n and seq in names and occ[i]["line"] == occ[i + n - 1]["line"]:
                hit = (n, names[seq])
                break
        if not hit:
            i += 1
            continue
        n, ent = hit
        rec = known.setdefault(ent["record_ref"], {"title": ent["title"], "group": ent["group"], "note": ent["note"],
                                                    "occurrences": [], "surfaces": {}})
        if ent.get("also"):
            rec["shared_surface_with"] = sorted(set(ent["also"]))
        rec["occurrences"].append({"occ": occ[i]["occ"], "line": occ[i]["line"], "start": occ[i]["start"],
                                   "end": occ[i + n - 1]["end"], "text": " ".join(o["text"] for o in occ[i:i + n])})
        rec["surfaces"][ent["surface"]] = rec["surfaces"].get(ent["surface"], 0) + 1
        used.update(range(i, i + n))
        i += n
    cands = {}
    for j, o in enumerate(occ):
        w = o["text"]
        if j in used or not o["occ"].startswith("w") or not w[:1].isupper() or len(w) < 3 or o["line"] in header_lines:
            continue
        if manuscript.lowercase_share(w, counts) == 0.0:  # never written lowercase anywhere in the manuscript
            prev = occ[j - 1] if j and occ[j - 1]["line"] == o["line"] else None
            initial = prev is None or prev["text"] in SENTENCE_OPENERS
            cands.setdefault(w, []).append({"occ": o["occ"], "line": o["line"], "sentence_initial": initial})
    # a word seen only at sentence starts, and rarely, is just a capitalised word ('Unwrapping'), not a name
    cands = {w: oc for w, oc in cands.items() if not all(x["sentence_initial"] for x in oc) or counts.get(w, 0) >= 3}
    return {"chapter": key, "basis": "mention (an occurrence is a name in the text, not presence)",
            "known": dict(sorted(known.items(), key=lambda kv: (GROUPS.index(kv[1]["group"]), -len(kv[1]["occurrences"])))),
            "candidates": dict(sorted(cands.items(), key=lambda kv: -len(kv[1])))}


def chapter_folder(meta: dict) -> tuple[str, str]:
    """'book_06_the_ragnarok/036_highland_giants.md' -> ('036 highland giants', '036')."""
    stem = os.path.splitext(os.path.basename(meta["path"]))[0]
    num = stem.split("_", 1)[0]
    return stem.replace("_", " "), num


def note_md(idx: dict, meta: dict) -> str:
    folder, num = chapter_folder(meta)
    out = ["---", f"chapter_number: '{num}'", f"chapter: {idx['chapter']}", "index_kind: names",
           f"source: {meta['path']}", f"source_sha256: {meta['sha256']}", "index_basis: mention",
           "ids: temporary (unofficial Lexicon ledger)", "tags:", "- codex/index", "---", "",
           f"# Index · {idx['chapter']}", "",
           "Names only: an occurrence is where a name stands in the text, not proof the character is present.", ""]
    for group in GROUPS:
        rows = [(ref, r) for ref, r in idx["known"].items() if r["group"] == group]
        if not rows:
            continue
        out += [f"## {group}", ""]
        for ref, r in rows:
            lines = {}
            for o in r["occurrences"]:
                lines.setdefault(o["line"], []).append(o["occ"])
            via = ", ".join(f"{s} ×{c}" for s, c in r["surfaces"].items())
            extra = f" (same name as {', '.join(r['shared_surface_with'])})" if r.get("shared_surface_with") else ""
            out.append(f"- [[{r['note']}|{r['title']}]]: {len(r['occurrences'])} mentions on {len(lines)} lines "
                       f"(as {via}){extra}")
            out.append("  - " + "; ".join(f"L{ln}: {', '.join(ids)}" for ln, ids in lines.items()))
        out.append("")
    if idx["candidates"]:
        out += ["## Names not in the Codex", "",
                "Capitalised and never written lowercase in the manuscript. Not classified.", ""]
        for w, oc in idx["candidates"].items():
            out.append(f"- {w}: {len(oc)} mentions")
            out.append("  - " + "; ".join(f"L{o['line']}: {o['occ']}" for o in oc))
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chapter", action="append", help="chapter key, e.g. the_ragnarok/highland_giants")
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--engain", default=DEFAULT_ENGAIN)
    a = ap.parse_args(argv)
    t0 = time.time()
    manuscript, tok = lexicon(a.engain)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    chapters = {c["chapter_key"]: c for c in manifest["chapters"]}
    keys = a.chapter or list(chapters)
    unknown = [k for k in keys if k not in chapters]
    if unknown:
        print(f"not chapters of this ledger: {unknown}", file=sys.stderr)
        return 2
    names = codex_names(a.vault, tok)
    counts = manuscript.load_counts(__import__("pathlib").Path(a.ledger))
    summary = []
    for k in keys:
        occ = read_occurrences(os.path.join(a.ledger, "chapters", k, "occurrences.tsv"))
        src = os.path.join(manifest["source_root"], chapters[k]["path"])
        text = open(src, encoding="utf-8").read().split("\n") if os.path.exists(src) else []
        header = {i for i, ln in enumerate(text, 1) if tok.SCENE_HEADER.match(ln.strip().lower())} | {1, 2}
        idx = index_chapter(k, occ, names, counts, manuscript, header)
        idx["source"] = {"path": chapters[k]["path"], "sha256": chapters[k]["sha256"],
                         "ledger_token_stream_sha256": manifest["token_stream_sha256"]}
        folder, num = chapter_folder(chapters[k])
        os.makedirs(os.path.join(a.out, folder), exist_ok=True)
        base = os.path.join(a.out, folder, f"{num} names")
        json.dump(idx, open(base + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        open(base + ".md", "w", encoding="utf-8").write(note_md(idx, chapters[k]))
        summary.append({"chapter": k, "known": len(idx["known"]), "candidates": len(idx["candidates"])})
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8"), indent=1)
    print(f"{len(keys)} chapter(s) indexed in {time.time() - t0:.1f}s; known entries per chapter: "
          f"{sum(s['known'] for s in summary)} total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
