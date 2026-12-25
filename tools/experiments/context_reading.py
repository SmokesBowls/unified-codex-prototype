#!/usr/bin/env python3
"""Experiment: read each discovered subject in its own paragraphs and compare with discovery and description.

Per chapter, for every subject Pass 1 discovered (case and determiner variants grouped for retrieval only:
'The Echo Tower' and 'the Echo Tower' share the key 'echo tower'; each variant keeps its own surface, type and ids):
  retrieval   every occurrence of the key in the chapter and its paragraphs (word_passages.py rules)
  mechanical  which occurrences Pass 1 cited / only text-matched / missed; the types the variants were given
  reading     place subjects (structure, terrain, region, ambiguous) get one model call over their paragraphs plus
              the lines Pass 2 took details from. The model labels each occurrence's usage (place, figurative,
              adjective, other, unclear), judges each Pass 2 detail (does the text say it about THIS subject: yes, no,
              unclear) and lists what the text states about the subject, with exact words: appearance, surroundings,
              spatial, former_state, function, guardian, inhabitant, rule, alias (another name the text uses for it).
  verify      every quoted phrase must be in the line it cites, inside the given text; ids come from the ledger
Materials and not-places get retrieval and the mechanical join only. Nothing is corrected or merged: a grouped key is
not a claim that the variants are one entity, and alias answers are recorded as identity evidence only.

Results are saved per subject as they finish ('<NNN> context.jsonl'), so a stopped run resumes; '<NNN> context.json'
and '.md' are written when the chapter is complete. Pass 1, Pass 2 and inventory files are read, never changed.

Usage (repo root; Ollama, qwen3.5:9b unless --model TAG):
  python3 tools/experiments/context_reading.py --ledger codex_vault/Index/_lexicon_ledger \
      --index experiments/stage2/index --chapter the_ragnarok/highland_giants
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "chapter-index"))
import object_pass  # noqa: E402
import word_passages as wp  # noqa: E402
import scope  # noqa: E402  (tools/chapter-index/scope.py: --scope)
from chapter_index import chapter_folder, read_occurrences  # noqa: E402

PLACE_TYPES = ("structure", "terrain", "region", "ambiguous")
USAGES = ("place", "figurative", "adjective", "other", "unclear")
VERDICTS = ("yes", "no", "unclear")
KINDS = ("appearance", "surroundings", "spatial", "former_state", "function", "guardian", "inhabitant", "rule", "alias")
DESCRIPTIVE = ("appearance", "surroundings", "spatial")
CAP_CHARS, CAP_OCC, CAP_FACTS = 9000, 30, 40
PROMPT = """You check what a novel says about ONE subject. You get the subject's words, numbered lines from the novel,
a list of the subject's occurrences (o1, o2 ...) and a list of details another reader attached to it (f1, f2 ...).
This is a fantasy novel: magical, impossible or unusual places are still places.

1. For each occurrence, say how the words are used there:
   place       they name or point to a location in the story, ordinary or magical, including 'here' and 'there'
   figurative  only a comparison or metaphor: the thing is not there (moved like a mountain goat, a silent mountain)
   adjective   they describe another thing (mountain light, Akashic energy)
   other       any other use
   unclear     the lines do not show
2. For each detail, say if the lines state it about THIS subject, its parts or its inside: yes, no or unclear.
   yes when the words describe this subject or something in it; no when they describe a different place or thing.
3. List what the lines state about THIS subject, copying exact words from one line. Look at the words right before
   and after the subject's name too: a description is often placed next to the name.
   appearance    how it looks, its shape, size, material, ground, plants, water, light, air
   surroundings  what is around it
   spatial       where it is relative to something else
   former_state  what it was or how it was before, or what happened to it
   function      what it is for or what it does
   guardian      who guards, rules or keeps it
   inhabitant    who lives or stays there
   rule          how it behaves or what it demands
   alias         another name the lines use for this same subject
   Do not repeat the details f1, f2 ... in step 3 unless you add new words.
Answer one item per line, nothing else:
o1 | place
f1 | no
<line number> | <kind> | <exact words>
Only what the lines state. Do not guess.
Format example (made-up words):
o1 | place
o2 | figurative
f1 | yes
f2 | no
12 | appearance | a low hall of green glass
14 | guardian | the old keeper"""


def subject_key(surface: str) -> str:
    toks = surface.split()
    while len(toks) > 1 and toks[0].lower() in object_pass.DETERMINERS:
        toks = toks[1:]
    return wp.norm(" ".join(toks))


def snippet(line: str, a: int, b: int, w: int = 70) -> str:
    return ("…" if a > w else "") + line[max(0, a - w):b + w] + ("…" if b + w < len(line) else "")


def parse(text: str) -> tuple[dict, dict, list[dict], list[str]]:
    usage, verdict, facts, bad = {}, {}, [], []
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.strip().strip("-•").split("|")]
        if not raw.strip():
            continue
        head = parts[0].lower()
        if len(parts) >= 2 and head[:1] in "of" and head[1:].isdigit():  # models sometimes echo the words after
            (usage if head[0] == "o" else verdict)[int(head[1:])] = parts[1].lower().strip(".* ")
        elif len(parts) >= 3 and head.strip("[]").isdigit():
            facts.append({"line": int(head.strip("[]")), "kind": parts[1].lower(),
                          "words": " | ".join(parts[2:]).strip("\"'*` ")})
        else:
            bad.append(raw.strip()[:200])
    return usage, verdict, facts, bad


def group(discovery: dict) -> dict:
    subjects = {}
    for e in discovery["entries"]:
        s = subjects.setdefault(subject_key(e["surface"]), {"variants": []})
        s["variants"].append(e)
    return subjects


def read_subject(key: str, subj: dict, lines: list[str], occ: list[dict], places: dict, chapter: str, model: str,
                 options: dict, spans: list | None = None) -> dict:
    hits = wp.phrase_hits(occ, key)
    if spans:  # scoped: passages are built inside each selection, so none reaches into another selection
        ps = []
        for sp in spans:
            mine = [dict(h, i=h["line"] - 1) for h in hits if sp[0] <= h["line"] <= sp[2]]
            if mine:
                ps += wp.passages(scope.mask(lines, [sp]), mine, 12)[0]
        ps.sort(key=lambda p: (p["a"], p["b"]))
    else:
        ps, _ = wp.passages(lines, [dict(h, i=h["line"] - 1) for h in hits], 12)
    variants = subj["variants"]
    model_occ = {o for e in variants for m in e["mentions"] if m["source"] == "model" for o in m["occ"]}
    match_occ = {o for e in variants for m in e["mentions"] if m["source"] != "model" for o in m["occ"]}
    rows = [{"ref": f"{chapter}#{h['occ']}", "occs": h["occs"], "line": h["line"], "text": h["text"],
             "pass1": "model" if set(h["occs"]) & model_occ else "text match" if set(h["occs"]) & match_occ
             else "missing"} for h in hits]
    types = sorted({t for e in variants for t in e["types"]})
    p2 = [places[e["surface"]] for e in variants if e["surface"] in places]
    p2facts = list({(f["line"], f["words"]): dict(f, place=p["surface"]) for p in p2 for f in p["facts"]}.values())
    out = {"key": key, "variants": [{"surface": e["surface"], "types": e["types"], "named": e["named"],
                                     "location_ref": e.get("location_ref")} for e in variants],
           "types": types, "occurrences": rows, "paragraphs": [[p["a"] + 1, p["b"] + 1] for p in ps],
           "pass2": [{"surface": p["surface"], "status": p["status"], "facts": len(p["facts"])} for p in p2],
           "read": False}
    if not hits:
        out["failure"] = "retrieval found no occurrence of the key in its own chapter"
        return out
    if not set(types) & set(PLACE_TYPES):
        return out
    # the text the model sees: the subject's paragraphs, then the lines Pass 2 took details from, within the cap
    want = [n for p in ps for n in range(p["a"] + 1, p["b"] + 2)] + sorted({f["line"] for f in p2facts})
    shown, size, unread = [], 0, []
    for n in dict.fromkeys(want):
        if not lines[n - 1].strip():
            continue
        if size + len(lines[n - 1]) > CAP_CHARS and shown:
            unread.append(n)
            continue
        shown.append(n)
        size += len(lines[n - 1])
    shown_set = set(shown)
    listed = [r for r in rows if r["line"] in shown_set][:CAP_OCC]
    facts = p2facts[:CAP_FACTS]
    starts = {h["occ"]: h for h in hits}
    olines = []
    for i, r in enumerate(listed, 1):
        h = starts[r["occs"][0]]
        ln = lines[r["line"] - 1]
        a = h["start"] - sum(len(x) + 1 for x in lines[:r["line"] - 1])
        olines.append(f"o{i} line {r['line']}: {snippet(ln, a, a + len(r['text']))}")
    user = (f"Subject: {variants[0]['surface']}\n\nLines:\n" + "\n\n".join(f"[{n}] {lines[n - 1]}" for n in sorted(shown))
            + "\n\nOccurrences:\n" + "\n".join(olines) + "\n\nDetails:\n"
            + ("\n".join(f"f{i} line {f['line']}: {f['words']}" for i, f in enumerate(facts, 1)) or "(none)"))
    c = object_pass.chat(user, False, PROMPT, model, options)
    usage, verdict, found, bad = parse(c["content"])
    offsets, pos = [], 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln) + 1
    by_tok = [(o["start"], o["end"], o["occ"]) for o in occ]
    verified, unverified = [], []
    for f in found:
        line = lines[f["line"] - 1] if 0 < f["line"] <= len(lines) else ""
        st = object_pass.find_all(line, f["words"]) if f["line"] in shown_set else []
        if not st or f["kind"] not in KINDS:
            unverified.append(dict(f, reason="not in the cited line" if not st else "unknown kind"))
            continue
        e = st[0] + object_pass.span_len(line, st[0], f["words"])
        a, b = offsets[f["line"] - 1] + st[0], offsets[f["line"] - 1] + e
        ids = [i for x, y, i in by_tok if x >= a and y <= b]
        verified.append({"line": f["line"], "kind": f["kind"], "words": line[st[0]:e], "occ": ids,
                         "ref": f"{chapter}#{ids[0]}" if ids else None})
    for i, r in enumerate(listed, 1):
        r["usage"] = usage.get(i) if usage.get(i) in USAGES else None
    for i, f in enumerate(facts, 1):
        f["verdict"] = verdict.get(i) if verdict.get(i) in VERDICTS else None
    p2occ = {o for f in p2facts for o in f["occ"]}
    for v in verified:
        v["in_pass2"] = bool(set(v["occ"]) & p2occ)
    out.update(read=True, shown_lines=sorted(shown), unread_lines=unread,
               unlisted_occurrences=len(rows) - len(listed), unjudged_facts=len(p2facts) - len(facts),
               pass2_facts=[{k: f[k] for k in ("line", "words", "ref", "place", "verdict")} for f in facts],
               facts=verified, unverified=unverified, unparsed=bad,
               invalid_answers={"usage": {k: v for k, v in usage.items() if v not in USAGES},
                                "verdict": {k: v for k, v in verdict.items() if v not in VERDICTS}},
               call={k: v for k, v in c.items() if k != "content"}, raw=c["content"])
    return out


def summarize(subjects: list[dict]) -> dict:
    read = [s for s in subjects if s["read"]]
    occ = [o for s in subjects for o in s["occurrences"]]
    return {"subjects": len(subjects), "read": len(read),
            "occurrences": len(occ), **{f"pass1_{k}": sum(o["pass1"] == k for o in occ)
                                        for k in ("model", "text match", "missing")},
            "usage": {u: sum(o.get("usage") == u for o in occ) for u in USAGES + (None,)},
            "type_conflicts": sum(len(s["types"]) > 1 for s in subjects),
            "pass2_judged": {v: sum(f["verdict"] == v for s in read for f in s["pass2_facts"]) for v in VERDICTS + (None,)},
            "facts": {k: sum(f["kind"] == k for s in read for f in s["facts"]) for k in KINDS},
            "missed_descriptions": sum(f["kind"] in DESCRIPTIVE and not f["in_pass2"] for s in read for f in s["facts"]),
            "unverified": sum(len(s["unverified"]) for s in read), "unparsed": sum(len(s["unparsed"]) for s in read),
            "truncated": sum(bool(s["call"].get("truncated")) for s in read),
            "failures": sum("failure" in s for s in subjects),
            "model_seconds": round(sum(s["call"]["seconds"] for s in read), 1)}


def note_md(res: dict) -> str:
    c = res["counts"]
    out = ["---", f"chapter: {res['chapter']}", "kind: experiment (context reading)",
           "ids: temporary (unofficial Lexicon ledger)", "basis: model reading of retrieved paragraphs, unreviewed",
           "---", "", f"# Context reading · {res['chapter']}", "",
           f"{c['subjects']} subjects ({c['read']} read) · {c['occurrences']} occurrences: Pass 1 model "
           f"{c['pass1_model']}, text match {c['pass1_text match']}, missing {c['pass1_missing']} · usage {c['usage']}"
           f" · Pass 2 details judged {c['pass2_judged']} · missed descriptions {c['missed_descriptions']} · "
           f"unverified {c['unverified']} · failures {c['failures']}", ""]
    for s in res["subjects"]:
        if not s["read"] and "failure" not in s and len(s["types"]) < 2:
            continue
        out += [f"## {s['key']}", "", "Variants: " + "; ".join(f"“{v['surface']}” {'/'.join(v['types'])}"
                                                              for v in s["variants"]), ""]
        if "failure" in s:
            out += [f"**Failure:** {s['failure']}", ""]
            continue
        for o in s["occurrences"]:
            if o["pass1"] == "missing" or o.get("usage") not in (None, "place"):
                out.append(f"- `{o['ref']}` L{o['line']} {o['text']} · Pass 1 {o['pass1']} · usage {o.get('usage')}")
        for f in s.get("pass2_facts", []):
            if f["verdict"] != "yes":
                out.append(f"- Pass 2 detail “{f['words']}” (L{f['line']}, from {f['place']}): **{f['verdict']}**")
        for f in s.get("facts", []):
            if f["kind"] not in DESCRIPTIVE or not f["in_pass2"]:
                out.append(f"- {f['kind']}: “{f['words']}” ({f['ref']})" + ("" if f["in_pass2"] or f["kind"] not in
                                                                             DESCRIPTIVE else " · not in Pass 2"))
        out.append("")
    return "\n".join(out) + "\n"


def run_chapter(ledger: str, index: str, chapter: str, model: str, options: dict, spans: list | None = None) -> dict:
    manifest = json.load(open(os.path.join(ledger, "manifest.json"), encoding="utf-8"))
    meta = {c["chapter_key"]: c for c in manifest["chapters"]}[chapter]
    folder_name, num = chapter_folder(meta)
    folder = os.path.join(index, folder_name)
    disc_raw = open(os.path.join(folder, f"{num} locations.json"), "rb").read()
    desc_raw = open(os.path.join(folder, f"{num} location descriptions.json"), "rb").read()
    cfg = {"model": model, "options": options, "prompt_sha": hashlib.sha256(PROMPT.encode()).hexdigest()[:12],
           "caps": [CAP_CHARS, CAP_OCC, CAP_FACTS], "discovery_sha": hashlib.sha256(disc_raw).hexdigest()[:12],
           "descriptions_sha": hashlib.sha256(desc_raw).hexdigest()[:12]}
    if spans:  # a scoped result is never reused for another scope or the whole chapter; passages per selection
        cfg.update(scope=scope.canonical(spans), context_rule="within-selection")
    base = os.path.join(folder, f"{num} context")
    try:
        old = json.load(open(base + ".json", encoding="utf-8"))
        if old.get("settings") == cfg:
            return old
    except (OSError, ValueError):
        pass
    disc, desc = json.loads(disc_raw), json.loads(desc_raw)
    raw = open(os.path.join(manifest["source_root"], meta["path"]), "rb").read()
    if hashlib.sha256(raw).hexdigest() != meta["sha256"] or disc["source"]["sha256"] != meta["sha256"]:
        raise ValueError("chapter source changed since the ledger or discovery")
    want = scope.canonical(spans) if spans else None
    if any((d.get("scope") or {}).get("selections") != want for d in (disc, desc)):
        raise ValueError("Pass 1 or Pass 2 results were made with another scope: run them with the same --scope")
    lines = raw.decode("utf-8").split("\n")
    occ = read_occurrences(os.path.join(ledger, "chapters", chapter, "occurrences.tsv"))
    if spans:  # retrieval sees only the selections: occurrences outside are dropped, text outside is blank
        occ, lines = scope.keep_occurrences(occ, lines, spans), scope.mask(lines, spans)
    places = {p["surface"]: p for p in desc["places"]}
    done = {}
    if os.path.exists(base + ".jsonl"):  # finished subjects of an interrupted run with the same settings
        for ln in open(base + ".jsonl", encoding="utf-8"):
            r = json.loads(ln)
            if r.get("settings") == cfg:
                done[r["subject"]["key"]] = r["subject"]
    t = time.time()
    subjects = []
    with open(base + ".jsonl", "a", encoding="utf-8") as fh:
        for key, subj in sorted(group(disc).items(), key=lambda kv: min(e["lines"][0] for e in kv[1]["variants"])):
            if key in done:
                subjects.append(done[key])
                continue
            s = read_subject(key, subj, lines, occ, places, chapter, model, options, spans)
            fh.write(json.dumps({"settings": cfg, "subject": s}, ensure_ascii=False) + "\n")
            fh.flush()
            subjects.append(s)
    res = {"chapter": chapter, "chapter_number": num, "settings": cfg, "source": {"path": meta["path"],
           "sha256": meta["sha256"]}, **({"scope": scope.describe(spans)} if spans else {}),
           "subjects": subjects, "counts": summarize(subjects),
           "seconds_this_run": round(time.time() - t, 1)}
    json.dump(res, open(base + ".json.part", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(base + ".md", "w", encoding="utf-8").write(note_md(res))
    os.replace(base + ".json.part", base + ".json")
    os.remove(base + ".jsonl")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--ledger", "--index", "--chapter"):
        ap.add_argument(f, required=True)
    ap.add_argument("--scope", help="read only these selections: L:C-L:C[,...] (scope.py); Passes 1 and 2 must have the same scope")
    ap.add_argument("--model", help="Ollama tag (default: the locations kind's own, see object_pass.kind_defaults)")
    a = ap.parse_args(argv)
    model, options = object_pass.kind_defaults("locations")
    model = a.model or model
    res = run_chapter(a.ledger, a.index, a.chapter, model, options, scope.parse(a.scope) if a.scope else None)
    print(json.dumps(res["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
