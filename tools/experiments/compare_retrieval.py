#!/usr/bin/env python3
"""Experiment (read-only): paragraph retrieval against the chapter's discovery, description and inventory results.

For each subject (a word or phrase) in one chapter:
  retrieval   every occurrence of the subject (word_passages.py) and the paragraphs around it
  discovery   Pass 1 entries whose surface contains the subject: which retrieved occurrences the model cited, which only
              the text match found, which neither; the types given to each surface variant
  description Pass 2 status of those entries and which retrieved paragraph lines Pass 2 never read
  inventory   environment details (inventory entries) standing in the retrieved paragraphs, and how many of them came
              from describing this subject versus describing other places
  identity    other Pass 1 places and reference words (default Mika, Mikas) in the same paragraphs; how many other
              chapters use the subject, novel-wide (counts only)
Everything is joined on occurrence ids and line numbers; nothing is judged here. Writes only --out (a folder):
comparison.json and COMPARISON.md with the retrieved paragraphs verbatim.

Usage (repo root):
  python3 tools/experiments/compare_retrieval.py --ledger codex_vault/Index/_lexicon_ledger \
      --index codex_vault/Index --chapter the_ragnarok/highland_giants --subject "Echo Tower" ... --out experiments/ch036_comparison
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chapter-index"))
import word_passages as wp  # noqa: E402
from chapter_index import chapter_folder  # noqa: E402


def lines_of(passages) -> set[int]:
    return {n for p in passages for n in range(p["lines"][0], p["lines"][1] + 1)}


def compare(subject: str, ret: dict, disc: dict, desc: dict, env: dict, refs: dict, spread: dict) -> dict:
    ch = ret["chapters"][0] if ret["chapters"] else {"passages": []}
    hits = [h for p in ch["passages"] for h in p["hits"]]
    plines = lines_of(ch["passages"])
    s = wp.norm(subject)
    entries = [e for e in disc["entries"] if s in wp.norm(e["surface"])]
    model_occ = {o for e in entries for m in e["mentions"] if m["source"] == "model" for o in m["occ"]}
    match_occ = {o for e in entries for m in e["mentions"] if m["source"] != "model" for o in m["occ"]}
    rows = []
    for h in hits:
        occs = set(h["occs"])
        rows.append({"ref": f"{ret['chapters'][0]['key']}#{h['occ']}", "line": h["line"], "text": h["text"],
                     "pass1": "model" if occs & model_occ else "text match" if occs & match_occ else "missing"})
    surfaces = {e["surface"] for e in entries}
    places = {p["surface"]: p for p in desc["places"]}
    described = [places[x] for x in surfaces if x in places]
    read = {n for p in described for n in p["context_lines"]}
    own = {(f["line"], f["words"]) for p in described for f in p["facts"]}
    inv = [e for g in env["groups"].values() for e in g if e["line"] in plines]
    others = sorted({e["surface"] for e in disc["entries"] if e["surface"] not in surfaces and e["types"][0] not in
                     ("not_place", "material") and set(e["lines"]) & plines})
    return {
        "subject": subject, "occurrences": len(hits), "paragraphs": len(ch["passages"]),
        "paragraph_lines": sorted(plines), "rows": rows,
        "pass1": {"model": sum(r["pass1"] == "model" for r in rows),
                  "text_match_only": sum(r["pass1"] == "text match" for r in rows),
                  "missing": [r for r in rows if r["pass1"] == "missing"],
                  "entries": [{"surface": e["surface"], "types": e["types"], "named": e["named"],
                               "model_lines": sorted({m["line"] for m in e["mentions"] if m["source"] == "model"}),
                               "location_ref": e.get("location_ref")} for e in entries],
                  "types": sorted({t for e in entries for t in e["types"]})},
        "pass2": {"places": [{"surface": p["surface"], "status": p["status"], "facts": len(p["facts"]),
                              "context_lines": p["context_lines"]} for p in described],
                  "skipped": [x["surface"] for x in desc["skipped"] if x["surface"] in surfaces],
                  "unread_paragraph_lines": sorted(plines - read)},
        "inventory": {"in_paragraphs": len(inv),
                      "from_this_subject": sum((e["line"], e["words"]) in own for e in inv),
                      "by_category": {c: sum(e["categories"][0] == c for e in inv) for c in
                                      sorted({e["categories"][0] for e in inv})}},
        "identity": {"other_places_in_paragraphs": others,
                     "reference_words": {w: [h["line"] for h in r] for w, r in refs.items() if r},
                     "novel_chapters": spread},
        "passages": ch["passages"]}


def note_md(res: list[dict], chapter: str) -> str:
    out = ["---", "kind: experiment (comparative: retrieval vs discovery/description/inventory)", f"chapter: {chapter}",
           "ids: temporary (unofficial Lexicon ledger)", "---", "", f"# Comparison · {chapter}", "",
           "Mechanical join on occurrence ids and lines. Pass 1 = location discovery, Pass 2 = location description, "
           "inventory = chapter environment inventory. Retrieved paragraphs are verbatim.", "",
           "| Subject | Occ | Paragraphs | Pass 1 model | text match only | missing | types | Pass 2 unread lines | "
           "inventory in paragraphs (from this subject) | other chapters |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        out.append(f"| {r['subject']} | {r['occurrences']} | {r['paragraphs']} | {r['pass1']['model']} | "
                   f"{r['pass1']['text_match_only']} | {len(r['pass1']['missing'])} | {', '.join(r['pass1']['types'])} | "
                   f"{len(r['pass2']['unread_paragraph_lines'])} | {r['inventory']['in_paragraphs']} "
                   f"({r['inventory']['from_this_subject']}) | {len(r['identity']['novel_chapters']) - 1} |")
    for r in res:
        out += ["", f"## {r['subject']}", ""]
        out.append("Pass 1 surfaces: " + ("; ".join(f"“{e['surface']}” {'/'.join(e['types'])}"
                                                    f"{' named' if e['named'] else ''} model L{e['model_lines']}"
                                                    for e in r["pass1"]["entries"]) or "none"))
        out.append("")
        out.append("Pass 2: " + ("; ".join(f"“{p['surface']}” {p['status']} ({p['facts']} facts, read "
                                           f"L{p['context_lines']})" for p in r["pass2"]["places"]) or "none")
                   + (f"; skipped: {', '.join(r['pass2']['skipped'])}" if r["pass2"]["skipped"] else ""))
        out += ["", f"Retrieved paragraph lines Pass 2 never read: {r['pass2']['unread_paragraph_lines'] or 'none'}", "",
                f"Inventory details in these paragraphs: {r['inventory']['by_category']}", "",
                f"Other places in these paragraphs: {', '.join(r['identity']['other_places_in_paragraphs']) or 'none'}",
                "", f"Reference words in these paragraphs: {r['identity']['reference_words'] or 'none'}", "",
                "Novel-wide (chapter: occurrences): " + ", ".join(f"{k} {v}" for k, v in
                                                                 r["identity"]["novel_chapters"].items()), "",
                "| Occurrence | Line | Text | Pass 1 |", "|---|---|---|---|"]
        out += [f"| `{x['ref']}` | {x['line']} | {x['text']} | {x['pass1']} |" for x in r["rows"]]
        out.append("")
        for p in r["passages"]:
            out += [f"### Lines {p['lines'][0]}–{p['lines'][1]}", "", *p["text"], ""]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--ledger", "--index", "--chapter", "--out"):
        ap.add_argument(f, required=True)
    ap.add_argument("--subject", action="append", required=True)
    ap.add_argument("--reference", action="append", default=None, help="identity reference words (default Mika, Mikas)")
    a = ap.parse_args(argv)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    meta = {c["chapter_key"]: c for c in manifest["chapters"]}[a.chapter]
    folder = os.path.join(a.index, chapter_folder(meta)[0])
    load = lambda pat: json.load(open(glob.glob(os.path.join(folder, pat))[0], encoding="utf-8"))  # noqa: E731
    disc, desc, env = load("* locations.json"), load("* location descriptions.json"), load("* environment.json")
    refwords = a.reference or ["Mika", "Mikas"]
    ref_ret = {w: wp.collect(a.ledger, [w], 12, chapters=[a.chapter]) for w in refwords}
    res = []
    for s in a.subject:
        ret = wp.collect(a.ledger, [], 12, [s], chapters=[a.chapter])
        plines = lines_of(ret["chapters"][0]["passages"]) if ret["chapters"] else set()
        refs = {w: [h for c in r["chapters"] for p in c["passages"] for h in p["hits"] if h["line"] in plines]
                for w, r in ref_ret.items()}
        novel = wp.collect(a.ledger, [], 0, [s])  # counts only: no novel-wide passages are written
        spread = {c["key"]: sum(len(p["hits"]) for p in c["passages"]) for c in novel["chapters"]}
        res.append(compare(s, ret, disc, desc, env, refs, spread))
        print(s, res[-1]["occurrences"], "occ;", len(res[-1]["pass1"]["missing"]), "missing in Pass 1;",
              len(spread), "chapters novel-wide")
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "comparison.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(a.out, "COMPARISON.md"), "w", encoding="utf-8").write(note_md(res, a.chapter))
    return 0


if __name__ == "__main__":
    sys.exit(main())
