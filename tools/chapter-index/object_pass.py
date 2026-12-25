#!/usr/bin/env python3
"""Objects (or, with --kind locations, places) a chapter mentions, as the book words them. The model identifies;
Python verifies and indexes.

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

Locations (owner 2026-12-18): the same pass with its own prompt and four differences, all locations-only (objects
keep their prompt, settings and behaviour):
  type        the model gives each place a type (structure, terrain, region, material, not_place, ambiguous) for the
              mention it cites; Python adds named/unnamed from capitalisation and Codex matches.
  rejected    a surface of only articles/determiners or punctuation ('the', 'The') is never a candidate.
  text match  other exact occurrences of a surface are evidence that the words occur, listed apart and never typed:
              they are not proof of the same place.
  cut-off     when a reply hits the token cap, the lines after the last line it reached are asked again; whatever stays
              unread is recorded as incomplete, never treated as done.
Identification only: no coordinates, sizes or relations between places. Writes '<NNN> locations.md/.json'.

Usage (repo root):
  python3 tools/chapter-index/object_pass.py --ledger DIR --out DIR (--chapter KEY ... | --all) [--kind objects|locations]
      [--chunk 6000] [--think]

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
import scope  # noqa: E402  (scene scope: --scope)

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
LOCATIONS_PROMPT = """You list places and environment. Below are numbered lines from a novel.
List every place the lines mention, named or unnamed, and the environment it is made of. Give each one a type:
structure  a building, room, hall, corridor, stair, door, gate, bridge, camp or any other built or carved space
terrain    land and natural features: mountain, peak, ridge, slope, valley, cave, chasm, river, plain, shore, sky
region     a settlement, city, region, realm, world or other larger area
material   what the surroundings are made of or covered with: stone, ice, sand, snow, water, mist, grass, trees
not_place  you thought of it but it is not a place (a person, creature, carried object, body part, idea)
ambiguous  the line does not settle it
- Copy the words exactly as written in the line, keeping the words that belong to the place's name.
  Never copy these instructions: a line you list must contain those exact words.
- List each different place once per line, even if the line names it several times.
- One line per place:  <line number> | <exact words> | <type>
- Do not say where it is, how big it is or how places connect. No explanations.
Format example (made-up words, not from these lines):
7 | the Brindlewatch granary | structure
7 | a narrow ravine | terrain
9 | moss | material
9 | the Ashen Reach | region"""
LOCATION_TYPES = ("structure", "terrain", "region", "material", "not_place", "ambiguous")
DETERMINERS = {"the", "a", "an", "this", "that", "these", "those"}
PROMPTS = {"objects": PROMPT, "locations": LOCATIONS_PROMPT}


def chat(user: str, think: bool, prompt: str = PROMPT, model: str | None = None, options: dict | None = None) -> dict:
    body = {"model": model or MODEL, "stream": False, "think": think, "options": options or OPTIONS,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": user}]}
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


def parse(text: str, lines: dict, rejected: list | None = None, typed: bool = False) -> list[dict]:
    out = []
    for raw in text.splitlines():
        parts = [p.strip() for p in raw.strip().strip("-•").split("|")]
        if len(parts) < 2 or not re.fullmatch(r"\[?\d+\]?", parts[0]):
            if raw.strip() and rejected is not None:
                rejected.append(raw.strip()[:200])  # not in '<line> | <words>' form
            continue
        out.append({"line": int(parts[0].strip("[]")), "words": parts[1].strip("\"'*` "),
                    "unsure": len(parts) > 2 and parts[2].strip() == "?"}
                   | ({"type": parts[2].strip().lower() if len(parts) > 2 and parts[2].strip() not in ("", "?")
                       else None} if typed else {}))
    return out


def named(line: str, s: int, surface: str) -> bool:
    """A capitalised word that is not just the sentence's first word ('The stairwell' no, 'The Echo Tower' yes)."""
    words = re.findall(r"[^\W\d_][\w'’-]*", surface)
    initial = s == 0 or bool(re.search(r"[.!?\"“”*:—]\s*$", line[:s]))
    return any(w[:1].isupper() and (i > 0 or not initial) and w.lower() not in DETERMINERS
               for i, w in enumerate(words))


def kind_defaults(kind: str) -> tuple[str, dict]:
    """Model and options a kind runs with unless given. Locations (owner 2026-12-18): qwen3.5:9b, the provisional
    working model, at temperature 0 and presence_penalty 0 as compared on ch036. Objects keep MODEL and OPTIONS."""
    if kind == "locations":
        return "qwen3.5:9b", {**OPTIONS, "temperature": 0, "presence_penalty": 0}
    return MODEL, OPTIONS


def run(chapter_text: list[str], occ: list[dict], line_offsets: list[int], key: str, cap: int, think: bool,
        codex_names: dict | None = None, prompt: str = PROMPT, model: str | None = None,
        options: dict | None = None) -> dict:
    locations = prompt == LOCATIONS_PROMPT
    # the chapter's two heading lines ('book 6', 'chapter 036-...') are structure, not text (as in chapter_index)
    lines = {i: t for i, t in enumerate(chapter_text, 1) if t.strip() and i > 2}
    calls, mentions, unverified, unparsed, rejected, incomplete = [], [], [], [], [], []
    queue = chunks(lines, cap)
    while queue:
        part = queue.pop(0)
        c = chat("\n\n".join(f"[{n}] {lines[n]}" for n in part), think, prompt,
                 **({"model": model, "options": options} if model else {}))
        calls.append({k: v for k, v in c.items() if k != "content"} | {"lines": [part[0], part[-1]]})
        found = parse(c["content"], lines, unparsed, typed=locations)
        if locations and c["truncated"]:
            reached = [m["line"] for m in found if m["line"] in part]
            last = max(reached) if reached else None
            rest = [n for n in part if last is not None and n > last]
            incomplete.append({"lines": [last, last] if last else [part[0], part[-1]],
                               "reason": "reply cut off at the token cap while listing this line" if last
                               else "reply cut off before reaching any line"})
            if rest:
                queue.insert(0, rest)  # ask again for the lines it never reached
        for m in found:
            if locations and not any(w.lower() not in DETERMINERS for w in re.findall(r"\w+", m["words"])):
                rejected.append(m | {"reason": "only articles or punctuation"})
                continue
            starts = find_all(lines.get(m["line"], ""), m["words"]) if m["line"] in part else []
            if not starts:
                unverified.append(m)
                continue
            line = lines[m["line"]]
            for s in starts:
                e = s + span_len(line, s, m["words"])
                mentions.append({"line": m["line"], "start": s, "end": e, "surface": line[s:e],
                                 "unsure": m["unsure"], "source": "model",
                                 **({"type": m["type"] if m["type"] in LOCATION_TYPES else None,
                                     "type_given": m["type"], "named": named(line, s, line[s:e])}
                                    if locations else {})})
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
                                "source": x["source"],
                                **({k: x[k] for k in ("type", "type_given", "named")} if "named" in x else {})})
    variants = {}
    for s in entries:
        variants.setdefault(re.sub(r"\s+", " ", fold(s)).strip("*_ "), []).append(s)
    for s, ent in entries.items():
        ent["styling"] = sorted(ent["styling"])
        hit = (codex_names or {}).get(re.sub(r"^(the|a|an)\s+", "", s, flags=re.I).lower())
        if hit:  # labelled, not dropped: the creator decides
            ent["codex_name"] = hit
        ent["variants"] = [v for v in variants[re.sub(r"\s+", " ", fold(s)).strip("*_ ")] if v != s]
        if locations:  # only the model's own mentions are typed; a text match is evidence the words occur, no more
            typed = [m for m in ent["mentions"] if m["source"] == "model"]
            ent["types"] = sorted({m["type"] or "untyped" for m in typed})
            ent["named"] = any(m["named"] for m in typed) or "location" in (ent.get("codex_name") or "")
            ent["model_count"], ent["text_match_count"] = len(typed), ent["count"] - len(typed)
            # temporary location identity: the first occurrence the model cited (unofficial ledger id); the
            # description pass and any later record link to this, never to the surface text
            ent["location_ref"] = next((m["ref"] for m in typed if m["ref"]), None)
    extra = {}
    if locations:
        extra = {"rejected": rejected, "incomplete": incomplete}
    res = {"chapter": key, "think": think, "basis": "identification only: no owner, value, rank or approval",
            "entries": list(entries.values()), "unverified": unverified, "unparsed": unparsed, "calls": calls,
            "counts": {"entries": len(entries), "mentions": len(uniq),
                       "model_mentions": sum(1 for x in uniq.values() if x["source"] == "model"),
                       "text_match_mentions": sum(1 for x in uniq.values() if x["source"] == "text match"),
                       "unsure_entries": sum(1 for e in entries.values() if e["unsure"]),
                       "unverified": len(unverified), "unparsed_lines": len(unparsed),
                       "calls": len(calls), "truncated_calls": sum(1 for c in calls if c["truncated"])}}
    if locations:
        res.update(extra)
        res["counts"].update(rejected=len(rejected), incomplete_lines=len(incomplete),
                             named_entries=sum(1 for e in entries.values() if e["named"]),
                             **{f"type_{t}": sum(1 for e in entries.values() if t in e["types"])
                                for t in LOCATION_TYPES + ("untyped",)})
    return res


def locations_md(res: dict) -> list[str]:
    out = []
    if res.get("incomplete"):
        out += ["> [!warning] Incomplete extraction", "> The model's reply was cut off; places on these lines may be "
                "missing: " + "; ".join(f"L{i['lines'][0]}" + (f"–{i['lines'][1]}" if i["lines"][1] != i["lines"][0]
                                                                    else "") + f" ({i['reason']})"
                                            for i in res["incomplete"]), ""]
    ents = res["entries"]
    out += ["Type: the model's reading of the mention it cited. Named: a capitalised word beyond the sentence's first "
            "word, or a Codex Locations match. Text matches: the same words elsewhere in the chapter, listed as "
            "evidence that the words occur, not proof of the same place and never typed.", "",
            "| type | named | unnamed |", "|---|---|---|"]
    order = LOCATION_TYPES + ("untyped",)
    for t in order:
        n = [e for e in ents if t in e["types"]]
        if n:
            out.append(f"| {t} | {sum(1 for e in n if e['named'])} | {sum(1 for e in n if not e['named'])} |")
    heads = {"structure": "Architectural spaces and structures", "terrain": "Terrain and environmental features",
             "region": "Settlements, regions and larger environments", "material": "Environmental materials and vegetation",
             "not_place": "Not locations (kept for review)", "ambiguous": "Ambiguous (kept for review)",
             "untyped": "Untyped (the model gave no known type)"}
    for t in order:
        group = sorted((e for e in ents if e["types"] and e["types"][0] == t), key=lambda e: e["lines"][0])
        if not group:
            continue
        out += ["", f"## {heads[t]}", ""]
        for e in group:
            flags = ", ".join((["named"] if e["named"] else []) + [f"also typed {x}" for x in e["types"][1:]]
                              + e["styling"] + [f"variant of {v}" for v in e["variants"]]
                              + ([f"also a Codex name: {e['codex_name']}"] if e.get("codex_name") else []))
            model = [m for m in e["mentions"] if m["source"] == "model"]
            other = [m for m in e["mentions"] if m["source"] != "model"]
            out.append(f"- **{e['surface']}**" + (f" [{flags}]" if flags else "") + ": "
                       + ", ".join(m["ref"] or f"L{m['line']}" for m in model)
                       + (f" · text matches ×{len(other)}: " + ", ".join(m["ref"] or f"L{m['line']}" for m in other[:6])
                          + (" …" if len(other) > 6 else "") if other else ""))
    if res.get("rejected"):
        out += ["", "## Rejected candidates", ""]
        out += [f"- L{r['line']}: {r['words']!r} ({r['reason']})" for r in res["rejected"]]
    return out


def note_md(res: dict, kind: str = "objects") -> str:
    out = ["---", f"chapter_number: '{res['chapter_number']}'", f"chapter: {res['chapter']}", f"index_kind: {kind}", f"source: {res['source']['path']}",
           f"source_sha256: {res['source']['sha256']}", "index_basis: identification only",
           "ids: temporary (unofficial Lexicon ledger)", "tags:", "- codex/index", "---", "",
           f"# {kind.capitalize()} · {res['chapter']}", "",
           ("Identification only: every object the text mentions, as worded. No owner, value, rank or approval."
            if kind == "objects" else
            "Identification only: every place the text mentions, as worded. No coordinates, size or connections."),
           "Count is information, not priority. `?` = the model was unsure; kept for review.", ""]
    if kind == "locations":
        out += locations_md(res)
    for e in sorted(res["entries"], key=lambda e: e["lines"][0]) if kind != "locations" else []:
        flags = ", ".join(e["styling"] + (["?"] if e["unsure"] else []) + [f"variant of {v}" for v in e["variants"]]
                          + ([f"also a Codex name: {e['codex_name']}"] if e.get("codex_name") else []))
        refs = ", ".join(m["ref"] or f"L{m['line']}" for m in e["mentions"][:6]) + (" …" if len(e["mentions"]) > 6 else "")
        out.append(f"- **{e['surface']}** ×{e['count']} (lines {', '.join(map(str, e['lines']))})"
                   + (f" [{flags}]" if flags else "") + f": {refs}")
    if res["unverified"]:
        out += ["", "## Not found in the cited line (kept for review)", ""]
        out += [f"- L{u['line']}: {u['words']}" + (" | ?" if u["unsure"] else "") for u in res["unverified"]]
    if kind != "locations" and res["calls"] and any(c["truncated"] for c in res["calls"]):
        cut = [f"{c['lines'][0]}–{c['lines'][1]}" for c in res["calls"] if c["truncated"]]
        out += ["", f"> Output cut off at the token cap for lines {', '.join(cut)}: {kind} late in those lines may be missing."]
    return "\n".join(out) + "\n"


def settings(a) -> dict:
    cfg = {"model": a.model, "options": a.options, "chunk": a.chunk, "think": a.think, "prompt_sha": __import__(
        "hashlib").sha256(PROMPTS[a.kind].encode()).hexdigest()[:12]}
    if getattr(a, "scope", None):  # a scoped result is never reused for another scope or the whole chapter
        cfg["scope"] = scope.canonical(a.scope)
    return cfg


def done(base: str, meta: dict, cfg: dict) -> dict | None:
    try:
        old = json.load(open(base + ".json", encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return old if old.get("source", {}).get("sha256") == meta["sha256"] and old.get("settings") == cfg else None


def process(meta: dict, a, names: dict, cfg: dict) -> tuple[dict, bool]:
    folder, num = chapter_folder(meta)
    base = os.path.join(a.out, folder, f"{num} {a.kind}" + (" (think)" if a.think else ""))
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
    if getattr(a, "scope", None):  # read only the selections (scope.py): same line numbers, offsets and ids
        occ = scope.keep_occurrences(occ, text, a.scope)
        text = scope.mask(text, a.scope)
    t = time.time()
    res = run(text, occ, offsets, meta["chapter_key"], a.chunk, a.think, names, PROMPTS[a.kind],
              **({"model": a.model, "options": a.options} if a.kind != "objects" else {}))
    res["seconds_total"] = round(time.time() - t, 1)
    res["chapter_number"] = num
    res["source"] = {"path": meta["path"], "sha256": meta["sha256"]}
    res["settings"] = cfg
    if getattr(a, "scope", None):
        res["scope"] = scope.describe(a.scope)
    os.makedirs(os.path.dirname(base), exist_ok=True)
    json.dump(res, open(base + ".json.part", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(base + ".md", "w", encoding="utf-8").write(note_md(res, a.kind))
    os.replace(base + ".json.part", base + ".json")  # the .json is the checkpoint: written last
    return res, True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chapter", action="append")
    ap.add_argument("--all", action="store_true", help="every chapter of the ledger, resuming finished ones")
    ap.add_argument("--kind", choices=sorted(PROMPTS), default="objects")
    ap.add_argument("--chunk", type=int, default=6000)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--model", help="Ollama tag (default: the kind's own, see kind_defaults)")
    ap.add_argument("--option", action="append", default=[], help="name=number over the kind's options")
    ap.add_argument("--vault", default=os.path.join(os.path.dirname(os.path.dirname(HERE)), "codex_vault"))
    ap.add_argument("--scope", help="read only these selections of the one --chapter: L:C-L:C[,...] (scope.py)")
    a = ap.parse_args(argv)
    if a.scope:
        if a.all or len(a.chapter or []) != 1:
            print("--scope needs exactly one --chapter", file=sys.stderr)
            return 2
        a.scope = scope.parse(a.scope)
    model, a.options = kind_defaults(a.kind)
    a.model = a.model or model
    a.options = dict(a.options)
    for o in a.option:
        k, v = o.split("=", 1)
        if k not in a.options:
            print(f"unknown option {k}; known: {sorted(a.options)}", file=sys.stderr)
            return 2
        a.options[k] = float(v) if "." in v else int(v)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    a.source_root = manifest["source_root"]
    chapters = {c["chapter_key"]: c for c in manifest["chapters"]}
    keys = list(chapters) if a.all else (a.chapter or [])
    if not keys or any(k not in chapters for k in keys):
        print(f"give --all or ledger chapter keys; unknown: {[k for k in keys if k not in chapters]}", file=sys.stderr)
        return 2
    import chapter_index
    _, tok = chapter_index.lexicon(chapter_index.DEFAULT_ENGAIN)
    # objects: flag surfaces that are another kind of Codex entry; locations: flag every Codex entry, so a named
    # place links to its Locations note (a label for the creator, not a merge)
    names = {" ".join(form).lower(): f"{v['group'][:-1].lower()} {v['title']}"
             for form, v in chapter_index.codex_names(a.vault, tok).items()
             if a.kind != "objects" or v["group"] != "Objects"}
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
    json.dump(report, open(os.path.join(a.out, f"{a.kind}_run.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(report["totals"]), f"failed {len(report['failed'])}")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
