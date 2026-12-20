#!/usr/bin/env python3
"""Spatial and directional language in a chapter, classified one occurrence at a time. Lexicon finds; the model reads.

  candidates  every Lexicon occurrence (unofficial ledger, temporary ids) of a word or phrase in
              spatial_vocabulary.json, matched case-insensitively on Lexicon's own tokens. A listed word is a place
              to look, never a classification: 'left' is not spatial by spelling.
  reading     the model gets each candidate's own sentence with the words marked (and the sentence before it, as
              context) and answers with labels from a fixed set ('ambiguous' allowed) plus one context qualifier
              (owner 2026-12-18): physical, figurative, mental, temporal, means or ambiguous. The labels say what kind
              of spatial word it is; the context says whether the sentence uses it for real space. Only a physical
              context is spatial evidence. Python keeps only answers for an item it asked about with known labels and
              context; anything else stays 'unclassified'. A reading is the model's, unreviewed.
  regressions spatial_regressions.json: owner-confirmed failures, checked on every run of their chapter and reported.
  evidence    occurrence ids, line, span and the exact sentence are copied from the source, never from the model.

Nothing here infers relations between places or writes Codex records. Writes '<NNN> spatial.md/.json' beside
'<NNN> names.md' and '<NNN> locations.md'.

Usage (repo root; needs Ollama on localhost:11434 with qwen3:8b):
  python3 tools/chapter-index/spatial_pass.py --ledger DIR --out DIR (--chapter KEY ... | --all) [--batch 40]
Resumable like object_pass: a chapter whose '<NNN> spatial.json' holds the same source sha256 and settings is skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import object_pass  # noqa: E402  (model call, resume check)
from chapter_index import DEFAULT_ENGAIN, chapter_folder, lexicon, read_occurrences  # noqa: E402

VOCAB = os.path.join(HERE, "spatial_vocabulary.json")
LABELS = ("direction", "movement", "departure", "position", "containment", "distance", "orientation", "time",
          "other", "ambiguous")
CONTEXTS = ("physical", "figurative", "mental", "temporal", "means", "ambiguous")
REGRESSIONS = os.path.join(HERE, "spatial_regressions.json")
# Examples are invented on purpose (see object_pass): a model copies examples.
PROMPT = """You classify words in context. Each item is one sentence from a novel with some words marked like ⟦this⟧.
Some items start with (before: ...): the sentence that comes before it, for context only.
Say how the MARKED words are used in the marked sentence. First the kind of word, one label or two if both apply:
direction    which way: a side or heading (turned left, sailed north, looked ahead)
movement     motion into, through, across, along, up, down or toward something
departure    leaving a place or a person
position     where something is relative to something else (behind the wall, above the door)
containment  being inside, outside or within something
distance     how near or far
orientation  which way something faces or is turned
time         about time, not space (before dawn, after the meal)
other        none of these (an amount left over, putting something down, being right)
ambiguous    the sentence does not settle it
Then the context, exactly one:
physical     real bodies or things in real space: someone walks through a door, a cup sits above a shelf
figurative   a figure of speech: a voice cuts through noise, hope sinks below zero
mental       thoughts, feelings, attention or memory: her mind wandered north, fear crept into him
temporal     time: before dawn, years back
means        a way or medium: speaks through an interpreter, sends word through the guild
ambiguous    cannot tell, or none of these
Answer one line per item and nothing else:  <item number> | <label>[, <label>] | <context> | <a few words, only if useful>
Format example (made-up sentences):
1 | direction | physical
2 | other | physical | set down
3 | movement | figurative
4 | ambiguous | ambiguous | time or place"""
SENTENCE_END = re.compile(r"[.!?…]+[\"”’')*_]*\s+")


def load_vocab(path: str, tok) -> tuple[set[str], list[tuple[str, ...]]]:
    v = json.load(open(path, encoding="utf-8"))
    phrases = []
    for p in v["phrases"]:
        toks, _, _ = tok.tokenize(p, tok.Vocab())
        phrases.append(tuple(t["text"].lower() for t in toks))
    return {w.lower() for w in v["words"]}, sorted(phrases, key=len, reverse=True)


def candidates(occ: list[dict], words: set[str], phrases: list[tuple[str, ...]], skip_lines: set[int]) -> list[list[dict]]:
    """Runs of occurrences (one per phrase or word), longest phrase first, never across lines."""
    out, i = [], 0
    while i < len(occ):
        if occ[i]["line"] in skip_lines:
            i += 1
            continue
        hit = next((len(p) for p in phrases if tuple(o["text"].lower() for o in occ[i:i + len(p)]) == p
                    and occ[i]["line"] == occ[i + len(p) - 1]["line"]), 0)
        if not hit and occ[i]["text"].lower() in words:
            hit = 1
        if hit:
            out.append(occ[i:i + hit])
        i += hit or 1
    return out


def sentence(line: str, s: int, e: int) -> tuple[int, int]:
    """Bounds of the sentence of line that holds s..e."""
    a, b = 0, len(line)
    for m in SENTENCE_END.finditer(line):
        if m.end() <= s:
            a = m.end()
        elif m.start() >= e:
            b = m.end()
            break
    return a, b


def before(lines: dict[int, str], n: int, a: int) -> str:
    """The sentence before the one starting at a on line n: earlier on the line, else the last of the previous line."""
    line = lines[n]
    if line[:a].strip():
        end = len(line[:a].rstrip())
        return line[sentence(line, end - 1, end)[0]:a].strip()
    prev = [m for m in lines if m < n and lines[m].strip()]
    if not prev:
        return ""
    p = lines[prev[-1]].rstrip()
    return p[sentence(p, max(0, len(p) - 1), len(p))[0]:].strip()


def parse(text: str, asked: set[int]) -> tuple[dict[int, dict], list[str]]:
    got, rejected = {}, []
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.strip().strip("-•").split("|")]
        if len(parts) < 2 or not re.fullmatch(r"\[?\d+\]?", parts[0]):
            if raw.strip():
                rejected.append(raw.strip()[:200])
            continue
        k = int(parts[0].strip("[]"))
        labels = [x.strip().lower() for x in parts[1].split(",") if x.strip()]
        context = parts[2].lower() if len(parts) > 2 else ""
        if k not in asked or not labels or len(labels) > 2 or any(x not in LABELS for x in labels) \
                or context not in CONTEXTS:
            rejected.append(raw.strip()[:200])
            continue
        r = {"labels": labels, "context": context, "note": parts[3][:80] if len(parts) > 3 and parts[3] else None}
        if k in got and (got[k]["labels"], got[k]["context"]) != (labels, context):  # two answers: ambiguous
            r = {"labels": ["ambiguous"], "context": "ambiguous",
                 "note": f"model answered both {got[k]['labels']}/{got[k]['context']} and {labels}/{context}"}
        got[k] = r
    return got, rejected


def run(chapter_text: list[str], occ: list[dict], line_offsets: list[int], key: str, words: set[str],
        phrases: list, skip_lines: set[int], batch: int, think: bool = False) -> dict:
    items = []
    nonblank = {i: t for i, t in enumerate(chapter_text, 1) if t.strip() and i not in skip_lines}
    for run_ in candidates(occ, words, phrases, skip_lines):
        n = run_[0]["line"]
        line = chapter_text[n - 1]
        s, e = run_[0]["start"] - line_offsets[n - 1], run_[-1]["end"] - line_offsets[n - 1]
        a, b = sentence(line, s, e)
        items.append({"occ": [o["occ"] for o in run_], "ref": f"{key}#{run_[0]['occ']}", "line": n, "start": s,
                      "end": e, "surface": line[s:e], "sentence": line[a:b].strip(),
                      "before": before(nonblank, n, a), "reading": None})
    calls, unparsed = [], []
    for j in range(0, len(items), batch):
        part = items[j:j + batch]
        asked = {}
        for k, it in enumerate(part, 1):
            line = chapter_text[it["line"] - 1]
            a, b = sentence(line, it["start"], it["end"])
            ctx = f"(before: {it['before']}) " if it["before"] else ""
            asked[k] = f"[{k}] {ctx}{line[a:it['start']]}⟦{it['surface']}⟧{line[it['end']:b]}".strip()
        c = object_pass.chat("\n".join(asked.values()), think, PROMPT)
        calls.append({k: v for k, v in c.items() if k != "content"} | {"items": [j + 1, j + len(part)]})
        got, rej = parse(c["content"], set(asked))
        unparsed += rej
        for k, r in got.items():
            part[k - 1]["reading"] = r | {"source": "model", "status": "unreviewed"}
    counts = {"occurrences": len(items), "unclassified": sum(1 for x in items if not x["reading"]),
              "calls": len(calls), "truncated_calls": sum(1 for c in calls if c["truncated"]),
              "unparsed_lines": len(unparsed)}
    for x in items:
        for lab in (x["reading"] or {}).get("labels", []):
            counts[lab] = counts.get(lab, 0) + 1
        if x["reading"]:
            counts[f"context_{x['reading']['context']}"] = counts.get(f"context_{x['reading']['context']}", 0) + 1
    return {"chapter": key, "think": think,
            "basis": "candidates found by Lexicon word list; each reading is the model's classification of that one "
                     "occurrence, unreviewed; only a physical context is spatial evidence; no relations between places",
            "occurrences": items, "unparsed": unparsed, "calls": calls, "counts": counts}


def check_regressions(res: dict, path: str = REGRESSIONS) -> list[dict]:
    """Owner-confirmed failures for this chapter: each case names an occurrence (line + surface) and what its reading
    must not, or must, be. Reported, never used to change a reading."""
    cases = [c for c in json.load(open(path, encoding="utf-8"))["cases"] if c["chapter"] == res["chapter"]]
    out = []
    for c in cases:
        hits = [x for x in res["occurrences"] if x["line"] == c["line"] and x["surface"].lower() == c["surface"].lower()
                and c["quote"] in x["sentence"]]
        r = hits[0]["reading"] if hits else None
        problems = [] if hits else ["occurrence not found"]
        if hits and not r:
            problems.append("unclassified")
        if r:
            problems += [f"label {lab}" for lab in c.get("not_labels", []) if lab in r["labels"]]
            if r["context"] in c.get("not_contexts", []):
                problems.append(f"context {r['context']}")
            if c.get("context") and r["context"] != c["context"]:
                problems.append(f"context {r['context']}, expected {c['context']}")
        out.append({"quote": c["quote"], "surface": c["surface"], "line": c["line"], "reading": r,
                    "passed": not problems, "problems": problems})
    return out


def note_md(res: dict) -> str:
    out = ["---", f"chapter_number: '{res['chapter_number']}'", f"chapter: {res['chapter']}", "index_kind: spatial",
           f"source: {res['source']['path']}", f"source_sha256: {res['source']['sha256']}",
           "index_basis: occurrence reading (model, unreviewed)", "ids: temporary (unofficial Lexicon ledger)",
           "tags:", "- codex/index", "---", "", f"# Spatial language · {res['chapter']}", "",
           "Evidence: the quoted sentence and the occurrence id, copied from the source. Reading: the model's label for "
           "that one occurrence, unreviewed. A word is never classified by its spelling; nothing here says how places "
           "relate.", "",
           "| label | occurrences |", "|---|---|"]
    out += [f"| {lab} | {res['counts'][lab]} |" for lab in LABELS + ("unclassified",) if res["counts"].get(lab)]
    out += ["", "| context | occurrences |", "|---|---|"]
    out += [f"| {c} | {res['counts'][f'context_{c}']} |" for c in CONTEXTS if res["counts"].get(f"context_{c}")]
    if res.get("regressions"):
        out += ["", "## Regression cases (owner-confirmed)", ""]
        for r in res["regressions"]:
            got = f"{', '.join(r['reading']['labels'])} / {r['reading']['context']}" if r["reading"] else "none"
            out.append(f"- {'PASS' if r['passed'] else 'FAIL'} L{r['line']} `{r['surface']}` in \"{r['quote']}\": "
                       f"{got}" + (f" ({'; '.join(r['problems'])})" if r["problems"] else ""))
    heads = {"physical": "Physical (spatial evidence)", "figurative": "Figurative", "mental": "Mental or emotional",
             "temporal": "Temporal", "means": "Means or medium", "ambiguous": "Ambiguous or other context"}
    groups: dict[tuple, list] = {}
    for x in res["occurrences"]:
        key = (x["reading"]["context"], ", ".join(x["reading"]["labels"])) if x["reading"] else ("unclassified", "")
        groups.setdefault(key, []).append(x)
    order = {c: i for i, c in enumerate(CONTEXTS + ("unclassified",))}
    last = None
    for ctx, labs in sorted(groups, key=lambda k: (order[k[0]], k[1])):
        if ctx != last:
            out += ["", f"## {heads.get(ctx, 'Unclassified')}"]
            last = ctx
        if labs:
            out += ["", f"### {labs}"]
        out.append("")
        for x in groups[(ctx, labs)]:
            q = x["sentence"].replace(x["surface"], f"**{x['surface']}**", 1)
            note = f" ({x['reading']['note']})" if x["reading"] and x["reading"].get("note") else ""
            out.append(f"- L{x['line']} `{x['surface']}`{note}: {x['ref']} · {q}")
    if res["counts"]["truncated_calls"]:
        out += ["", "> Some answers were cut off at the token cap; their items stay unclassified."]
    return "\n".join(out) + "\n"


def settings(a) -> dict:
    sha = lambda b: hashlib.sha256(b).hexdigest()[:12]  # noqa: E731
    return {"model": object_pass.MODEL, "options": object_pass.OPTIONS, "batch": a.batch, "think": False,
            "prompt_sha": sha(PROMPT.encode()), "vocabulary_sha": sha(open(VOCAB, "rb").read()),
            "method": "context-qualifier-v1"}  # code change that alters readings without a prompt change


def process(meta: dict, a, vocab, cfg: dict, tok) -> tuple[dict, bool]:
    folder, num = chapter_folder(meta)
    base = os.path.join(a.out, folder, f"{num} spatial")
    old = object_pass.done(base, meta, cfg)
    if old:
        return old, False
    text = open(os.path.join(a.source_root, meta["path"]), encoding="utf-8").read().split("\n")
    offsets, pos = [], 0
    for ln in text:
        offsets.append(pos)
        pos += len(ln) + 1
    # the chapter's two heading lines and scene headers are structure, not text (as in chapter_index)
    skip = {i for i, ln in enumerate(text, 1) if tok.SCENE_HEADER.match(ln.strip().lower())} | {1, 2}
    occ = read_occurrences(os.path.join(a.ledger, "chapters", meta["chapter_key"], "occurrences.tsv"))
    t = time.time()
    res = run(text, occ, offsets, meta["chapter_key"], *vocab, skip, a.batch)
    res["regressions"] = check_regressions(res)
    res.update(seconds_total=round(time.time() - t, 1), chapter_number=num,
               source={"path": meta["path"], "sha256": meta["sha256"]}, settings=cfg)
    os.makedirs(os.path.dirname(base), exist_ok=True)
    json.dump(res, open(base + ".json.part", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(base + ".md", "w", encoding="utf-8").write(note_md(res))
    os.replace(base + ".json.part", base + ".json")  # the .json is the checkpoint: written last
    return res, True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chapter", action="append")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--batch", type=int, default=40)
    ap.add_argument("--engain", default=DEFAULT_ENGAIN)
    a = ap.parse_args(argv)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    a.source_root = manifest["source_root"]
    chapters = {c["chapter_key"]: c for c in manifest["chapters"]}
    keys = list(chapters) if a.all else (a.chapter or [])
    if not keys or any(k not in chapters for k in keys):
        print(f"give --all or ledger chapter keys; unknown: {[k for k in keys if k not in chapters]}", file=sys.stderr)
        return 2
    _, tok = lexicon(a.engain)
    vocab = load_vocab(VOCAB, tok)
    cfg = settings(a)
    report = {"settings": cfg, "processed": [], "resumed": [], "failed": []}
    for i, k in enumerate(keys, 1):
        try:
            res, new = process(chapters[k], a, vocab, cfg, tok)
        except (OSError, ValueError, KeyError) as e:  # model unreachable after retries: the next run retries
            report["failed"].append({"chapter": k, "error": f"{type(e).__name__}: {e}"})
            print(f"[{i}/{len(keys)}] {k} FAILED {e}", flush=True)
            continue
        report["processed" if new else "resumed"].append({"chapter": k, **res["counts"],
                                                         "seconds": res["seconds_total"]})
        print(f"[{i}/{len(keys)}] {k} {'done' if new else 'already done'} {json.dumps(res['counts'])} "
              f"{res['seconds_total']}s", flush=True)
    os.makedirs(a.out, exist_ok=True)
    json.dump(report, open(os.path.join(a.out, "spatial_run.json"), "w", encoding="utf-8"), indent=1)
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
