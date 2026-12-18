#!/usr/bin/env python3
"""Objects a chapter mentions, as the book words them. The model identifies; Python verifies and indexes.

Coverage, not ranking (owner 2026-12-16): ordinary objects and named artifacts alike, once-mentioned ones included.
Nothing is ranked, filtered by importance, owned, valued or promoted into Codex records.

  model    each chunk of the chapter (numbered lines): '<line> | <exact words>' per object mention, '| ?' when unsure
           (thinking off). Identification only.
  verify   the words must stand in that line (case-insensitive search); the surface is then copied FROM THE TEXT,
           so the book's spelling and capitals are kept. Words not found are kept under 'unverified', not dropped.
  index    every verified surface gets its temporary Lexicon occurrence ids (unofficial ledger); every other exact,
           same-case occurrence of that surface in the chapter is attached too, marked 'text match'.
  entries  one entry per exact surface. Surfaces that differ only in case or styling ('ordinary gloves' vs
           '*Ordinary Gloves*') are NOT merged: they are listed as variants of each other, because styling can mark
           a relic. Counts are information only.

Usage (repo root):
  python3 tools/chapter-index/object_pass.py --ledger DIR --out DIR (--chapter KEY ... | --all) [--chunk 6000] [--think]

Resumable: a chapter whose '<NNN> objects.json' already holds the same source sha256 and settings is skipped, so an
interrupted --all run continues where it stopped. A chapter whose model call fails is reported and left for the next run.
The run's totals go to '<out>/objects_run.json'.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from chapter_index import chapter_folder, read_occurrences  # noqa: E402

MODEL = "qwen3:8b"
# Qwen3's own settings for non-thinking mode (temperature 0.7, top_p 0.8, presence_penalty 1.5) against the repetition
# loops seen 2026-12-16 at temperature 0.2 (12-18k generated tokens per call); num_predict caps any loop that remains.
OPTIONS = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5, "num_ctx": 8192,
           "num_predict": 3000}
# Examples are invented on purpose: a model copies examples, and book terms would fake recall (2026-12-16).
PROMPT = """You list objects. Below are numbered lines from a novel.
List EVERY physical object or item the lines mention: weapons, tools, armor, clothing, jewellery, containers,
devices, artifacts, vessels, furniture, food and drink, documents, and things made from materials. Ordinary or
special, mentioned once or many times: list them all.
- Copy the words exactly as written in the line, keeping the words that belong to the object's name.
  Never copy these instructions: a line you list must contain those exact words.
- One line per object mention:  <line number> | <exact words>
- If you are not sure it is an object, list it anyway and add:  | ?
- Do not say who owns it, what it is worth or how important it is. No explanations.
Not objects: people, creatures, body parts, places, landscape, weather, light, sound, feelings, ideas.
Format example (made-up words, not from these lines):
12 | brass lantern
12 | the Saltwick ledger | ?"""


def chat(user: str, think: bool) -> dict:
    body = {"model": MODEL, "stream": False, "think": think, "options": OPTIONS,
            "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": user}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    for wait in (30, 60, None):  # another Ollama client can hold the card; see chapter_run.chat
        try:
            t = time.time()
            r = json.load(urllib.request.urlopen(req, timeout=600))
            break
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)
    return {"content": r["message"]["content"], "seconds": round(time.time() - t, 1),
            "truncated": r.get("done_reason") == "length",
            "prompt_tokens": r.get("prompt_eval_count"), "generated_tokens": r.get("eval_count"),
            "thinking_chars": len(r["message"].get("thinking") or "")}


def chunks(lines: dict[int, str], cap: int) -> list[list[int]]:
    out, cur, size = [], [], 0
    for n, text in lines.items():
        if cur and size + len(text) > cap:
            out.append(cur)
            cur, size = [], 0
        cur.append(n)
        size += len(text) + 8
    return out + ([cur] if cur else [])


def fold(s: str) -> str:
    return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').lower()


def find_all(line: str, words: str) -> list[int]:
    """Start positions of words in line: case-insensitive, quote-shape-insensitive, whole words only."""
    pat = r"(?<!\w)" + r"\s+".join(re.escape(fold(w)) for w in words.split()) + r"(?!\w)"
    return [m.start() for m in re.finditer(pat, fold(line))] if words.split() else []


def span_len(line: str, start: int, words: str) -> int:
    m = re.match(r"\s+".join(re.escape(fold(w)) for w in words.split()), fold(line)[start:])
    return m.end() if m else len(words)


def styling(line: str, s: int, e: int) -> list[str]:
    flags = []
    before, after = line[max(0, s - 2):s], line[e:e + 2]
    if before.endswith("*") and after.startswith("*") or before.endswith("_") and after.startswith("_"):
        flags.append("emphasis")
    surface = line[s:e]
    if surface.isupper() and len(surface) > 1:
        flags.append("all caps")
    elif all(w[:1].isupper() for w in re.findall(r"[^\W\d_]+", surface)) and s > 0 \
            and not re.search(r"[.!?\"“”*]\s*$", line[:s]):
        flags.append("capitalised mid-sentence")
    return flags


def parse(text: str, lines: dict, rejected: list | None = None) -> list[dict]:
    out = []
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.strip().strip("-•").split("|")]
        if len(parts) < 2 or not re.fullmatch(r"\[?\d+\]?", parts[0]):
            if raw.strip() and rejected is not None:
                rejected.append(raw.strip()[:200])  # not in '<line> | <words>' form
            continue
        out.append({"line": int(parts[0].strip("[]")), "words": parts[1].strip("\"'*` "),
                    "unsure": len(parts) > 2 and parts[2].strip() == "?"})
    return out


def run(chapter_text: list[str], occ: list[dict], line_offsets: list[int], key: str, cap: int, think: bool,
        codex_names: dict | None = None) -> dict:
    # the chapter's two heading lines ('book 6', 'chapter 036-...') are structure, not text (as in chapter_index)
    lines = {i: t for i, t in enumerate(chapter_text, 1) if t.strip() and i > 2}
    calls, mentions, unverified, unparsed = [], [], [], []
    for part in chunks(lines, cap):
        c = chat("\n\n".join(f"[{n}] {lines[n]}" for n in part), think)
        calls.append({k: v for k, v in c.items() if k != "content"} | {"lines": [part[0], part[-1]]})
        for m in parse(c["content"], lines, unparsed):
            starts = find_all(lines.get(m["line"], ""), m["words"]) if m["line"] in part else []
            if not starts:
                unverified.append(m)
                continue
            line = lines[m["line"]]
            for s in starts:
                e = s + span_len(line, s, m["words"])
                mentions.append({"line": m["line"], "start": s, "end": e, "surface": line[s:e],
                                 "unsure": m["unsure"], "source": "model"})
    # consolidate: dedupe spans, then attach every other exact (same-case) occurrence of each surface
    seen = {(x["line"], x["start"]) for x in mentions}
    unsure = {x["surface"]: x["unsure"] for x in mentions}
    for surface in sorted(unsure):
        for n, line in lines.items():
            for m in re.finditer(r"(?<!\w)" + re.escape(surface) + r"(?!\w)", line):
                if (n, m.start()) not in seen:
                    seen.add((n, m.start()))
                    mentions.append({"line": n, "start": m.start(), "end": m.end(), "surface": surface,
                                     "unsure": unsure[surface], "source": "text match"})
    uniq = {}
    for x in mentions:
        uniq.setdefault((x["line"], x["start"]), x)
    by_tok = [(o["start"], o["end"], o["occ"]) for o in occ]
    entries = {}
    for x in sorted(uniq.values(), key=lambda x: (x["line"], x["start"])):
        a, b = line_offsets[x["line"] - 1] + x["start"], line_offsets[x["line"] - 1] + x["end"]
        ids = [i for s, e, i in by_tok if s >= a and e <= b]
        ent = entries.setdefault(x["surface"], {"surface": x["surface"], "count": 0, "lines": [], "mentions": [],
                                                "unsure": x["unsure"], "styling": set()})
        ent["count"] += 1
        ent["lines"] = sorted(set(ent["lines"]) | {x["line"]})
        ent["styling"] |= set(styling(chapter_text[x["line"] - 1], x["start"], x["end"]))
        ent["mentions"].append({"line": x["line"], "occ": ids, "ref": f"{key}#{ids[0]}" if ids else None,
                                "source": x["source"]})
    variants = {}
    for s in entries:
        variants.setdefault(re.sub(r"\s+", " ", fold(s)).strip("*_ "), []).append(s)
    for s, ent in entries.items():
        ent["styling"] = sorted(ent["styling"])
        hit = (codex_names or {}).get(re.sub(r"^(the|a|an)\s+", "", s, flags=re.I).lower())
        if hit:  # labelled, not dropped: the creator decides
            ent["codex_name"] = hit
        ent["variants"] = [v for v in variants[re.sub(r"\s+", " ", fold(s)).strip("*_ ")] if v != s]
    return {"chapter": key, "think": think, "basis": "identification only: no owner, value, rank or approval",
            "entries": list(entries.values()), "unverified": unverified, "unparsed": unparsed, "calls": calls,
            "counts": {"entries": len(entries), "mentions": len(uniq),
                       "model_mentions": sum(1 for x in uniq.values() if x["source"] == "model"),
                       "text_match_mentions": sum(1 for x in uniq.values() if x["source"] == "text match"),
                       "unsure_entries": sum(1 for e in entries.values() if e["unsure"]),
                       "unverified": len(unverified), "unparsed_lines": len(unparsed),
                       "calls": len(calls), "truncated_calls": sum(1 for c in calls if c["truncated"])}}


def note_md(res: dict) -> str:
    out = ["---", f"chapter_number: '{res['chapter_number']}'", f"chapter: {res['chapter']}", "index_kind: objects", f"source: {res['source']['path']}",
           f"source_sha256: {res['source']['sha256']}", "index_basis: identification only",
           "ids: temporary (unofficial Lexicon ledger)", "tags:", "- codex/index", "---", "",
           f"# Objects · {res['chapter']}", "",
           "Identification only: every object the text mentions, as worded. No owner, value, rank or approval.",
           "Count is information, not priority. `?` = the model was unsure; kept for review.", ""]
    for e in sorted(res["entries"], key=lambda e: e["lines"][0]):
        flags = ", ".join(e["styling"] + (["?"] if e["unsure"] else []) + [f"variant of {v}" for v in e["variants"]]
                          + ([f"also a Codex name: {e['codex_name']}"] if e.get("codex_name") else []))
        refs = ", ".join(m["ref"] or f"L{m['line']}" for m in e["mentions"][:6]) + (" …" if len(e["mentions"]) > 6 else "")
        out.append(f"- **{e['surface']}** ×{e['count']} (lines {', '.join(map(str, e['lines']))})"
                   + (f" [{flags}]" if flags else "") + f": {refs}")
    if res["unverified"]:
        out += ["", "## Not found in the cited line (kept for review)", ""]
        out += [f"- L{u['line']}: {u['words']}" + (" | ?" if u["unsure"] else "") for u in res["unverified"]]
    if res["calls"] and any(c["truncated"] for c in res["calls"]):
        cut = [f"{c['lines'][0]}–{c['lines'][1]}" for c in res["calls"] if c["truncated"]]
        out += ["", f"> Output cut off at the token cap for lines {', '.join(cut)}: objects late in those lines may be missing."]
    return "\n".join(out) + "\n"


def settings(a) -> dict:
    return {"model": MODEL, "options": OPTIONS, "chunk": a.chunk, "think": a.think, "prompt_sha": __import__(
        "hashlib").sha256(PROMPT.encode()).hexdigest()[:12]}


def done(base: str, meta: dict, cfg: dict) -> dict | None:
    try:
        old = json.load(open(base + ".json", encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return old if old.get("source", {}).get("sha256") == meta["sha256"] and old.get("settings") == cfg else None


def process(meta: dict, a, names: dict, cfg: dict) -> tuple[dict, bool]:
    folder, num = chapter_folder(meta)
    base = os.path.join(a.out, folder, f"{num} objects" + (" (think)" if a.think else ""))
    old = done(base, meta, cfg)
    if old:
        return old, False
    manifest_root = a.source_root
    text = open(os.path.join(manifest_root, meta["path"]), encoding="utf-8").read().split("\n")
    offsets, pos = [], 0
    for ln in text:
        offsets.append(pos)
        pos += len(ln) + 1
    occ = read_occurrences(os.path.join(a.ledger, "chapters", meta["chapter_key"], "occurrences.tsv"))
    t = time.time()
    res = run(text, occ, offsets, meta["chapter_key"], a.chunk, a.think, names)
    res["seconds_total"] = round(time.time() - t, 1)
    res["chapter_number"] = num
    res["source"] = {"path": meta["path"], "sha256": meta["sha256"]}
    res["settings"] = cfg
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
    ap.add_argument("--all", action="store_true", help="every chapter of the ledger, resuming finished ones")
    ap.add_argument("--chunk", type=int, default=6000)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--vault", default=os.path.join(os.path.dirname(os.path.dirname(HERE)), "codex_vault"))
    a = ap.parse_args(argv)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    a.source_root = manifest["source_root"]
    chapters = {c["chapter_key"]: c for c in manifest["chapters"]}
    keys = list(chapters) if a.all else (a.chapter or [])
    if not keys or any(k not in chapters for k in keys):
        print(f"give --all or ledger chapter keys; unknown: {[k for k in keys if k not in chapters]}", file=sys.stderr)
        return 2
    import chapter_index
    _, tok = chapter_index.lexicon(chapter_index.DEFAULT_ENGAIN)
    names = {" ".join(form).lower(): f"{v['group'][:-1].lower()} {v['title']}"
             for form, v in chapter_index.codex_names(a.vault, tok).items() if v["group"] != "Objects"}
    cfg = settings(a)
    report = {"settings": cfg, "ledger_chapters": len(chapters), "processed": [], "resumed": [], "failed": []}
    t0 = time.time()
    for i, k in enumerate(keys, 1):
        try:
            res, new = process(chapters[k], a, names, cfg)
        except (OSError, ValueError, KeyError) as e:  # model unreachable after retries, bad reply: next run retries
            report["failed"].append({"chapter": k, "error": f"{type(e).__name__}: {e}"})
            print(f"[{i}/{len(keys)}] {k} FAILED {e}", flush=True)
            continue
        report["processed" if new else "resumed"].append({"chapter": k, **res["counts"],
                                                         "seconds": res["seconds_total"]})
        print(f"[{i}/{len(keys)}] {k} {'done' if new else 'already done'} {json.dumps(res['counts'])} "
              f"{res['seconds_total']}s", flush=True)
    rows = report["processed"] + report["resumed"]
    report["totals"] = {f: sum(r[f] for r in rows) for f in
                        ("entries", "mentions", "unsure_entries", "unverified", "unparsed_lines", "calls",
                         "truncated_calls", "seconds")}
    report["wall_seconds_this_run"] = round(time.time() - t0, 1)
    os.makedirs(a.out, exist_ok=True)
    json.dump(report, open(os.path.join(a.out, "objects_run.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(report["totals"]), f"failed {len(report['failed'])}")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
