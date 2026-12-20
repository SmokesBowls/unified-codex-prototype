#!/usr/bin/env python3
"""Compare model_eval runs (and preserved Index runs) of one chapter: read-only, prints a Markdown report.

For each run: spatial regressions, unclassified, unparsed reply lines, unauthorized labels/contexts/types (kept as they
were written, for later consideration), answer-key accuracy, location type errors, unverified evidence, truncation
and timing. The answer keys are reference readings in the comparison folder (answer_key_*.json), not owner canon.

Usage (repo root):
  python3 tools/chapter-index/model_eval_compare.py --chapter-folder "036 highland giants" --keys DIR NAME=DIR ...
  (DIR holds '<NNN> locations.json' and '<NNN> spatial.json', or is a model_eval run folder)
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from object_pass import LOCATION_TYPES  # noqa: E402
from spatial_pass import CONTEXTS, LABELS  # noqa: E402

PLACE_TYPES = {"structure", "terrain", "region"}


def find(d: str, folder: str, kind: str) -> str:
    hits = glob.glob(os.path.join(d, f"* {kind}.json")) + glob.glob(os.path.join(d, folder, f"* {kind}.json"))
    return hits[0]


def unauthorized_spatial(lines: list[str]) -> collections.Counter:
    c = collections.Counter()
    for raw in lines:
        parts = [p.strip() for p in raw.split("|")]
        if len(parts) < 2:
            c["(no columns) " + raw[:40]] += 1
            continue
        for lab in (x.strip().lower() for x in parts[1].split(",")):
            if lab and lab not in LABELS:
                c[f"label:{lab}"] += 1
        ctx = parts[2].lower() if len(parts) > 2 else ""
        if not ctx:
            c["context:(missing)"] += 1
        elif ctx not in CONTEXTS:
            c[f"context:{ctx}"] += 1
    return c


def spatial(res: dict, key: dict) -> dict:
    occ = {(x["line"], x["start"]): x for x in res["occurrences"]}
    lab_ok = ctx_ok = ctx_n = 0
    for k in key["items"]:
        r = occ[(k["line"], k["start"])]["reading"]
        if r and set(r["labels"]) & set(k["labels"]):
            lab_ok += 1
        if k["contexts"]:
            ctx_n += 1
            ctx_ok += bool(r and r["context"] in k["contexts"])
    calls = res["calls"]
    return {"regressions": [(r["line"], r["surface"], r["passed"],
                             f"{', '.join(r['reading']['labels'])} / {r['reading']['context']}" if r["reading"] else "none")
                            for r in res.get("regressions", [])],
            "unclassified": res["counts"]["unclassified"], "unparsed": len(res["unparsed"]),
            "unauthorized": unauthorized_spatial(res["unparsed"]),
            "key_labels": f"{lab_ok}/{len(key['items'])}", "key_contexts": f"{ctx_ok}/{ctx_n}",
            "truncated": sum(c["truncated"] for c in calls), "calls": len(calls),
            "model_seconds": round(sum(c["seconds"] for c in calls), 1),
            "thinking_chars": sum(c.get("thinking_chars") or 0 for c in calls),
            "contexts": {c: res["counts"].get(f"context_{c}", 0) for c in CONTEXTS}}


def locations(res: dict, key: dict) -> dict:
    surf = key["surfaces"]
    wrong, scored, unauthorized = [], 0, collections.Counter()
    for e in res["entries"]:
        for m in e["mentions"]:
            if m["source"] == "model" and m.get("type_given") and m["type_given"] not in LOCATION_TYPES:
                unauthorized[f"type:{m['type_given']}"] += 1
        truth = surf.get(e["surface"].lower())
        t = e["types"][0] if e.get("types") else "untyped"
        if not truth or t in ("ambiguous", "untyped"):
            continue
        scored += 1
        ok = (truth == "place" and t in PLACE_TYPES) or (truth == "material" and t in {"material", "terrain"}) \
            or (truth == "not_place" and t == "not_place")
        if not ok:
            wrong.append(f"{e['surface']} ({t}, key {truth})")
    for u in res["unverified"]:
        if u.get("type") and u["type"] not in LOCATION_TYPES:
            unauthorized[f"type:{u['type']}"] += 1
    calls = res["calls"]
    return {"entries": len(res["entries"]), "model_mentions": res["counts"]["model_mentions"],
            "text_matches": res["counts"]["text_match_mentions"], "unverified": len(res["unverified"]),
            "unparsed": len(res["unparsed"]), "rejected": len(res.get("rejected", [])),
            "unauthorized": unauthorized, "scored": scored, "wrong": wrong,
            "non_place_as_place": [w for w in wrong if "key not_place" in w],
            "place_as_not_place": [w for w in wrong if "(not_place, key place)" in w],
            "incomplete": [i["lines"] for i in res.get("incomplete", [])],
            "truncated": sum(c["truncated"] for c in calls), "calls": len(calls),
            "model_seconds": round(sum(c["seconds"] for c in calls), 1),
            "thinking_chars": sum(c.get("thinking_chars") or 0 for c in calls)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chapter-folder", required=True)
    ap.add_argument("--keys", required=True)
    ap.add_argument("runs", nargs="+")
    a = ap.parse_args(argv)
    sk = json.load(open(os.path.join(a.keys, "answer_key_spatial.json"), encoding="utf-8"))
    lk = json.load(open(os.path.join(a.keys, "answer_key_locations.json"), encoding="utf-8"))
    rows = {}
    for spec in a.runs:
        name, d = spec.split("=", 1)
        sp = json.load(open(find(d, a.chapter_folder, "spatial"), encoding="utf-8"))
        lo = json.load(open(find(d, a.chapter_folder, "locations"), encoding="utf-8"))
        rows[name] = {"settings": sp["settings"], "spatial": spatial(sp, sk), "locations": locations(lo, lk)}
    print(json.dumps(rows, indent=1, ensure_ascii=False, default=dict))
    return 0


if __name__ == "__main__":
    sys.exit(main())
