#!/usr/bin/env python3
"""Chapter environment inventory: every unique environmental detail the chapter states, with its evidence. No model.

Owner 2026-12-18: the scene is the container for environmental information. Codex keeps what is needed to construct
an environment (terrain, vegetation, water, structures, atmosphere, surroundings, materials), not which place owns
which tree. Dragon or the user constructs the environment; Codex later references the constructed asset.

  input   '<NNN> location descriptions.json' (Pass 2) and '<NNN> locations.json' (Pass 1, its material entries)
  dedupe  one entry per source span: the same words at the same place in the text, collected while describing
          several places, become one entry. A span inside a longer span on the same line is kept with the longer one
          ('rushing glacial stream' inside 'beside a rushing glacial stream'), with its own category, so no
          category or wording is lost.
  output  '<NNN> environment.md/.json', grouped by category in reading order. Chapter level: scene grouping waits for
          scene boundaries. No place ownership, placement or hierarchy; Pass 1 and Pass 2 files are not changed.

Usage (repo root):
  python3 tools/chapter-index/environment_inventory.py --index codex_vault/Index --chapter-folder "036 highland giants"
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys

CATEGORIES = {"terrain": "Terrain", "vegetation": "Vegetation", "water": "Water", "structure": "Structures",
              "light_atmosphere": "Atmosphere and light", "surroundings": "Surroundings",
              "material": "Materials", "appearance": "Appearance", "shape_size": "Shape and size",
              "spatial": "Stated spatial phrases"}


def build(desc: dict, disc: dict) -> dict:
    spans = {}  # (line, words) -> entry; the same words on the same line are the same source span

    def add(line, words, cat, occ, ref, source):
        e = spans.setdefault((line, words), {"line": line, "words": words, "occ": occ, "ref": ref,
                                             "categories": [], "sources": []})
        if cat not in e["categories"]:
            e["categories"].append(cat)
        if source not in e["sources"]:
            e["sources"].append(source)

    for p in desc["places"]:
        for f in p["facts"]:
            add(f["line"], f["words"], f["aspect"], f["occ"], f["ref"], "description pass")
    for e in disc["entries"]:  # Pass 1 materials: environment detail the description pass skips
        if e.get("types") and e["types"][0] == "material":
            for m in e["mentions"]:
                if m["source"] == "model":
                    add(m["line"], e["surface"], "material", m["occ"], m["ref"], "discovery (material)")
    copies = sum(len(p["facts"]) for p in desc["places"])
    items = sorted(spans.values(), key=lambda e: (e["line"], -len(e["words"])))
    kept = []
    for e in items:  # a phrase inside a longer kept phrase on the same line travels with it
        host = next((k for k in kept if k["line"] == e["line"] and set(e["occ"]) <= set(k["occ"]) and e["occ"]
                     and e["words"] != k["words"]), None)
        if host:
            host.setdefault("contains", []).append({"words": e["words"], "categories": e["categories"],
                                                    "ref": e["ref"]})
        else:
            kept.append(e)
    groups = {c: [] for c in CATEGORIES}
    for e in sorted(kept, key=lambda e: (e["line"], e["occ"][0] if e["occ"] else "")):
        groups.setdefault(e["categories"][0], []).append(e)
    return {"basis": "environmental details stated in the text, chapter level; no ownership, placement or hierarchy",
            "groups": {c: g for c, g in groups.items() if g},
            "counts": {"description_copies": copies, "unique_spans": len(spans), "entries": len(kept),
                       "nested": sum(len(e.get("contains", [])) for e in kept),
                       "by_category": {c: len(g) for c, g in groups.items() if g}}}


def note_md(res: dict) -> str:
    c = res["counts"]
    out = ["---", f"chapter_number: '{res['chapter_number']}'", f"chapter: {res['chapter']}",
           "index_kind: environment inventory", f"source: {res['source']['path']}",
           f"source_sha256: {res['source']['sha256']}", "index_basis: stated in the text, chapter level",
           "ids: temporary (unofficial Lexicon ledger)", "tags:", "- codex/index", "---", "",
           f"# Environment inventory · {res['chapter']}", "",
           "What the chapter states about its environments, for whoever constructs them. Each detail appears once, "
           "with its occurrence id; no place owns it and nothing says where it stands. Scene grouping waits for scene "
           "boundaries. Places themselves: see the locations index.", "",
           f"{c['entries']} details ({c['nested']} shorter phrases kept inside longer ones), from "
           f"{c['description_copies']} description-pass copies.", ""]
    # a phrase kept inside a longer one is also shown under its own category when that differs from the longer
    # phrase's (a water phrase inside a spatial one), pointing at it: a view, the stored entry stays single
    inner_by_cat = {}
    for items in res["groups"].values():
        for e in items:
            for n in e.get("contains", []):
                for cat in n["categories"]:
                    if cat != e["categories"][0]:
                        inner_by_cat.setdefault(cat, []).append((e, n))
    for cat in CATEGORIES:
        items = res["groups"].get(cat, [])
        inner = [(e, n) for e, n in inner_by_cat.get(cat, []) if not any(i["words"] == n["words"] for i in items)]
        if not items and not inner:
            continue
        out += [f"## {CATEGORIES.get(cat, cat)}", ""]
        rows = [(e["line"], f"- L{e['line']} “{n['words']}” ({n['ref'] or 'no id'}) · within “{e['words']}”")
                for e, n in inner]
        for e in items:
            also = e["categories"][1:]
            nested = "; ".join(f"“{n['words']}” ({', '.join(n['categories'])})" for n in e.get("contains", []))
            rows.append((e["line"], f"- L{e['line']} “{e['words']}” ({e['ref'] or 'no id'})"
                         + (f" · also {', '.join(also)}" if also else "") + (f" · contains {nested}" if nested else "")))
        out += [r for _, r in sorted(rows, key=lambda r: r[0])]
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--index", required=True)
    ap.add_argument("--chapter-folder", required=True)
    a = ap.parse_args(argv)
    folder = os.path.join(a.index, a.chapter_folder)
    dpath = glob.glob(os.path.join(folder, "* location descriptions.json"))
    lpath = glob.glob(os.path.join(folder, "* locations.json"))
    if not dpath or not lpath:
        print("needs '<NNN> locations.json' and '<NNN> location descriptions.json' in that folder", file=sys.stderr)
        return 2
    draw, lraw = open(dpath[0], "rb").read(), open(lpath[0], "rb").read()
    desc, disc = json.loads(draw), json.loads(lraw)
    if desc["discovery"]["sha256"] != hashlib.sha256(lraw).hexdigest():
        print("the descriptions were made from other discovery results: rerun location_description.py", file=sys.stderr)
        return 2
    res = build(desc, disc)
    res.update(chapter=desc["chapter"], chapter_number=desc["chapter_number"], source=desc["source"],
               inputs={"descriptions_sha256": hashlib.sha256(draw).hexdigest(),
                       "locations_sha256": hashlib.sha256(lraw).hexdigest()},
               **({"scope": desc["scope"]} if desc.get("scope") else {}))  # a scene-scoped Pass 2 keeps its scope
    base = os.path.join(folder, f"{desc['chapter_number']} environment")
    json.dump(res, open(base + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(base + ".md", "w", encoding="utf-8").write(note_md(res))
    print(json.dumps(res["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
