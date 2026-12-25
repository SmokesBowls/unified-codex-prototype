#!/usr/bin/env python3
"""Pass 2: what the chapter says about each place Pass 1 found. Discovery is not repeated; each place is already known.

  input    '<NNN> locations.json' (Pass 1, object_pass.py --kind locations): each place's temporary location_ref
           (its first cited occurrence, unofficial Lexicon ledger), type, surface and the lines the model cited.
  context  for each place: every line the discovery model cited for it, plus the paragraph before and after each
           (a description can sit in neighbouring sentences or paragraphs). Text-match lines are not used: the same
           words elsewhere are not proof of the same place.
  reading  the model lists phrases about THIS place by aspect: appearance, shape_size, material, terrain,
           vegetation, water, light_atmosphere, structure, surroundings, spatial. 'none' when the lines say nothing.
           Another place it notices is a discovery candidate, kept apart, never merged.
  verify   every phrase must stand in the line it cites, inside the context; the words are copied from the text and
           get their occurrence ids. Anything else is kept as unverified or unauthorized (unknown aspect) for review.

Only places typed structure, terrain, region or ambiguous are described; materials and not-places are listed as
skipped with the reason. Writes '<NNN> location descriptions.md/.json' beside '<NNN> locations.md'. Nothing here
changes Pass 1 results, the ledger, objects or Codex records.

Usage (repo root; Ollama on localhost:11434):
  python3 tools/chapter-index/location_description.py --ledger DIR --out DIR --chapter KEY [--model TAG]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import object_pass  # noqa: E402  (model call, verification helpers, resume check)
from chapter_index import chapter_folder, read_occurrences  # noqa: E402
import scope  # noqa: E402  (scene scope: --scope)

ASPECTS = ("appearance", "shape_size", "material", "terrain", "vegetation", "water", "light_atmosphere", "structure",
           "surroundings", "spatial")
DESCRIBE = ("structure", "terrain", "region", "ambiguous")
CONTEXT_CAP = 7000  # characters of numbered lines per place; anchors first, then their neighbours
# Examples are invented on purpose (see object_pass): a model copies examples.
PROMPT = """You extract what a novel says about ONE place. You get the place's name as written and numbered lines from
the novel around where it appears.
List every phrase in these lines that describes THIS place, with one aspect each:
appearance        how it looks
shape_size        its shape, size or dimensions
material          what it is made of
terrain           the ground and land forms of it
vegetation        plants, trees, grass
water             streams, ice, pools, rain
light_atmosphere  light, darkness, air, weather, smell, sound, temperature
structure         buildings or built things in it or part of it
surroundings      environmental features around it
spatial           a stated position relative to something else (beside the river, above the valley)
- Copy the words exactly as written in the line. One line per phrase:  <line number> | <aspect> | <exact words>
- The description can be in any of the lines, not only the line that names the place.
- Only what the lines state about this place. Do not guess or add anything.
- If the lines say nothing about how this place looks or what is around it, answer exactly:  none
- If the lines mention another place, add:  <line number> | new place | <exact words>
No explanations.
Format example (made-up words):
4 | material | walls of green glass
5 | vegetation | moss in every crack
5 | spatial | east of the mill
6 | new place | the old mill"""


def context_lines(lines: dict[int, str], anchors: list[int], cap: int = CONTEXT_CAP,
                  groups: dict[int, int] | None = None) -> list[int]:
    order = sorted(lines)
    pick, size = [], 0
    neighbours = []
    for n in sorted(set(anchors)):
        if n in lines and n not in pick:
            pick.append(n)
            size += len(lines[n])
        i = order.index(n) if n in lines else None
        if i is not None:
            neighbours += [order[j] for j in (i - 1, i + 1) if 0 <= j < len(order)
                           and (groups is None or groups.get(order[j]) == groups.get(n))]  # scoped: same selection
    for n in neighbours:  # the paragraph before and after each anchor, while the cap allows
        if n not in pick and size + len(lines[n]) <= cap:
            pick.append(n)
            size += len(lines[n])
    return sorted(pick)


def parse(text: str) -> tuple[list[dict], bool, list[str]]:
    facts, rejected = [], []
    if text.strip().lower().strip(".") == "none":
        return facts, True, rejected
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.strip().strip("-•").split("|")]
        if len(parts) < 3 or not parts[0].strip("[]").isdigit():
            if raw.strip() and raw.strip().lower() != "none":
                rejected.append(raw.strip()[:200])
            continue
        facts.append({"line": int(parts[0].strip("[]")), "aspect": parts[1].lower(),
                      "words": " | ".join(parts[2:]).strip("\"'*` ")})
    return facts, False, rejected


def describe(place: dict, lines: dict[int, str], occ: list[dict], offsets: list[int], key: str, model: str,
             options: dict, groups: dict[int, int] | None = None) -> dict:
    anchors = sorted({m["line"] for m in place["mentions"] if m["source"] == "model"})
    ctx = context_lines(lines, anchors, groups=groups)
    user = f"Place: {place['surface']} (named on line {', '.join(map(str, anchors))})\n\n" + \
        "\n\n".join(f"[{n}] {lines[n]}" for n in ctx)
    c = object_pass.chat(user, False, PROMPT, model, options)
    found, said_none, unparsed = parse(c["content"])
    by_tok = [(o["start"], o["end"], o["occ"]) for o in occ]
    facts, unverified, unauthorized, candidates = [], [], [], []
    for f in found:
        starts = object_pass.find_all(lines.get(f["line"], ""), f["words"]) if f["line"] in ctx else []
        if not starts:
            unverified.append(f)
            continue
        line = lines[f["line"]]
        s = starts[0]
        e = s + object_pass.span_len(line, s, f["words"])
        a, b = offsets[f["line"] - 1] + s, offsets[f["line"] - 1] + e
        ids = [i for x, y, i in by_tok if x >= a and y <= b]
        rec = {"line": f["line"], "aspect": f["aspect"], "words": line[s:e], "occ": ids,
               "ref": f"{key}#{ids[0]}" if ids else None}
        if f["aspect"] == "new place":
            candidates.append(rec)
        elif f["aspect"] in ASPECTS:
            facts.append(rec)
        else:
            unauthorized.append(rec)  # kept with the model's own aspect word, for later consideration
    status = ("incomplete" if c["truncated"] else "described" if facts else
              "no description" if said_none or not (unverified or unauthorized or unparsed) else "unresolved")
    return {"location_ref": place.get("location_ref"), "surface": place["surface"], "types": place["types"],
            "named": place["named"], "anchor_lines": anchors, "context_lines": ctx, "status": status,
            "model_said_none": said_none, "facts": facts, "unverified": unverified, "unauthorized": unauthorized,
            "discovery_candidates": candidates, "unparsed": unparsed,
            "call": {k: v for k, v in c.items() if k != "content"}}


def run(discovery: dict, chapter_text: list[str], occ: list[dict], key: str, model: str, options: dict,
        groups: dict[int, int] | None = None) -> dict:
    lines = {i: t for i, t in enumerate(chapter_text, 1) if t.strip() and i > 2}
    offsets, pos = [], 0
    for ln in chapter_text:
        offsets.append(pos)
        pos += len(ln) + 1
    known = {e["surface"].lower() for e in discovery["entries"]}
    places, skipped = [], []
    for e in sorted(discovery["entries"], key=lambda e: e["lines"][0]):
        t = (e.get("types") or ["untyped"])[0]
        if t not in DESCRIBE:
            skipped.append({"location_ref": e.get("location_ref"), "surface": e["surface"], "type": t,
                            "reason": "environment material: described with the places around it" if t == "material"
                            else "typed not a place by discovery" if t == "not_place" else f"type {t}"})
            continue
        places.append(describe(e, lines, occ, offsets, key, model, options, groups))
    cands = {}
    for p in places:
        for c in p["discovery_candidates"]:
            r = cands.setdefault(c["words"], {"words": c["words"], "seen_in": [], "refs": [],
                                              "already_discovered": c["words"].lower() in known})
            r["seen_in"].append(p["location_ref"])
            r["refs"].append(c["ref"])
    counts = {"places": len(places), "skipped": len(skipped),
              **{s: sum(p["status"] == s for p in places) for s in ("described", "no description", "unresolved",
                                                                     "incomplete")},
              "facts": sum(len(p["facts"]) for p in places),
              "unverified": sum(len(p["unverified"]) for p in places),
              "unauthorized": sum(len(p["unauthorized"]) for p in places),
              "unparsed_lines": sum(len(p["unparsed"]) for p in places),
              "new_candidates": sum(not c["already_discovered"] for c in cands.values()),
              "model_seconds": round(sum(p["call"]["seconds"] for p in places), 1)}
    return {"chapter": key, "basis": "descriptions stated in the text about places found by Pass 1; model reading, "
            "unreviewed; no inferred relations", "places": places, "skipped": skipped,
            "discovery_candidates": list(cands.values()), "counts": counts}


def note_md(res: dict) -> str:
    c = res["counts"]
    out = ["---", f"chapter_number: '{res['chapter_number']}'", f"chapter: {res['chapter']}",
           "index_kind: location descriptions", f"source: {res['source']['path']}",
           f"source_sha256: {res['source']['sha256']}", f"discovery: {res['discovery']['file']}",
           "index_basis: description stated in the text (model, unreviewed)",
           "ids: temporary (unofficial Lexicon ledger)", "tags:", "- codex/index", "---", "",
           f"# Location descriptions · {res['chapter']}", "",
           "Pass 2: for each place Pass 1 found, the phrases the text uses to describe it, copied from the source with "
           "their occurrence ids. Each place is linked by its location ref (its first cited occurrence). A phrase is "
           "the model's reading of what describes the place, checked only for being in the cited line.", "",
           f"{c['places']} places: {c['described']} described, {c['no description']} with no description in the "
           f"text, {c['unresolved']} unresolved, {c['incomplete']} incomplete. {c['skipped']} skipped "
           f"(materials, not places). {c['new_candidates']} new discovery candidates.", ""]
    for p in res["places"]:
        out += [f"## {p['surface']}", "",
                f"`{p['location_ref']}` · {', '.join(p['types'])}{' · named' if p['named'] else ''} · lines "
                f"{', '.join(map(str, p['anchor_lines']))} · context {p['context_lines'][0]}–{p['context_lines'][-1]}"
                f" · **{p['status']}**", ""]
        for a in ASPECTS:
            fs = [f for f in p["facts"] if f["aspect"] == a]
            if fs:
                out.append(f"- {a}: " + "; ".join(f"“{f['words']}” ({f['ref'] or 'L' + str(f['line'])})" for f in fs))
        for f in p["unauthorized"]:
            out.append(f"- *{f['aspect']} (not an aspect)*: “{f['words']}” ({f['ref']})")
        if p["unverified"]:
            out.append("- *not found in the cited line*: " + "; ".join(f"L{u['line']} {u['aspect']}: {u['words']}"
                                                                      for u in p["unverified"]))
        out.append("")
    if res["discovery_candidates"]:
        out += ["## Discovery candidates (from Pass 2, not merged)", ""]
        out += [f"- {'already in Pass 1' if d['already_discovered'] else '**new**'}: “{d['words']}” "
                f"({', '.join(r for r in d['refs'] if r)}) · noticed while describing {', '.join(map(str, d['seen_in']))}"
                for d in res["discovery_candidates"]]
        out.append("")
    if res["skipped"]:
        out += ["## Not described", ""] + [f"- {s['surface']} ({s['reason']})" for s in res["skipped"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--ledger", "--out", "--chapter"):
        ap.add_argument(f, required=True)
    ap.add_argument("--model")
    ap.add_argument("--scope", help="read only these selections: L:C-L:C[,...] (scope.py); Pass 1 must have the same scope")
    a = ap.parse_args(argv)
    spans = scope.parse(a.scope) if a.scope else None
    model, options = object_pass.kind_defaults("locations")
    model = a.model or model
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    meta = {c["chapter_key"]: c for c in manifest["chapters"]}.get(a.chapter)
    if not meta:
        print(f"not a chapter of this ledger: {a.chapter}", file=sys.stderr)
        return 2
    folder, num = chapter_folder(meta)
    disc_path = os.path.join(a.out, folder, f"{num} locations.json")
    raw = open(disc_path, "rb").read()
    discovery = json.loads(raw)
    if discovery["source"]["sha256"] != meta["sha256"]:
        print("Pass 1 results are for another revision of this chapter: run discovery first", file=sys.stderr)
        return 2
    if (discovery.get("scope") or {}).get("selections") != (scope.canonical(spans) if spans else None):
        print("Pass 1 results were made with another scope: run discovery with the same --scope", file=sys.stderr)
        return 2
    cfg = {"model": model, "options": options, "think": False,
           "prompt_sha": hashlib.sha256(PROMPT.encode()).hexdigest()[:12], "context_cap": CONTEXT_CAP,
           "discovery_sha": hashlib.sha256(raw).hexdigest()[:12]}
    if spans:  # context_rule: neighbours stay inside their own selection (2026-12-25)
        cfg.update(scope=scope.canonical(spans), context_rule="within-selection")
    base = os.path.join(a.out, folder, f"{num} location descriptions")
    if object_pass.done(base, meta, cfg):
        print(f"{a.chapter} already described with these settings")
        return 0
    text = open(os.path.join(manifest["source_root"], meta["path"]), encoding="utf-8").read().split("\n")
    occ = read_occurrences(os.path.join(a.ledger, "chapters", a.chapter, "occurrences.tsv"))
    if spans:  # read only the selections (scope.py): same line numbers, offsets and ids
        occ, text = scope.keep_occurrences(occ, text, spans), scope.mask(text, spans)
    t = time.time()
    res = run(discovery, text, occ, a.chapter, model, options, scope.selection_of_line(spans) if spans else None)
    if spans:
        res["scope"] = scope.describe(spans)
    res.update(seconds_total=round(time.time() - t, 1), chapter_number=num, settings=cfg,
               source={"path": meta["path"], "sha256": meta["sha256"]},
               discovery={"file": os.path.basename(disc_path), "sha256": hashlib.sha256(raw).hexdigest(),
                          "settings": discovery.get("settings")})
    json.dump(res, open(base + ".json.part", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(base + ".md", "w", encoding="utf-8").write(note_md(res))
    os.replace(base + ".json.part", base + ".json")
    print(json.dumps(res["counts"]), f"{res['seconds_total']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
