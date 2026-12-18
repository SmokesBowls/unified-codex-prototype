#!/usr/bin/env python3
"""One chapter -> a staged Ob-Scene Profile draft per character, for review. Writes nothing into the Codex vault.

  cast      Codex Characters/ notes whose title or alias appears, as exact text, in the chapter
  evidence  each character's lines, '[n] text' with chapter line numbers, split into chunks under the model budget
  extract   the Busy Goblins Profile preset (its prompt notes and block wiring), run outside Obsidian the way
            Goblin builds each request
  correct   correct.py before sheet_check: unsupported quantities cleared, bad citations dropped, rows that do
            not hold quarantined (kept in the report). A new model try is spent only on what Python cannot fix.
  checkpoint REVIEW/<Character>/parts/<key>/ per chunk (key = chapter hash + its line numbers): evidence, every
            try with each block's output, state.json. A rerun reuses accepted chunks and re-judges saved tries
            before calling the model; changed evidence gets a new key, and old parts stay as they were.
  combine   a character's accepted chunk drafts -> one draft (Identity: first value per key; Equipment: rows by
            item; Appearance/Backstory: sentences in chunk order); corrected and checked against all its lines.
            Chunks that never pass are left out and named in the report (status "partial"); the rest is kept.
  stage     REVIEW/<Character>/: evidence, draft, quarantine.md, merge preview (merge_profile dry run)
  cast.json the chapter's cast as record refs, for `codex scenes --cast` (one capsule per character)

Nothing lands in a Codex note: after reading a draft, the author runs merge_profile.py --write for it.

Usage (repo root):
  python3 tools/chapter-profiles/chapter_run.py CHAPTER_FILE --out DIR [--vault codex_vault]
      [--preset _AI/BusyGoblins/Presets/jorik-ch036-profile.json] [--only Name,Name] [--attempts 2] [--dry-run]
--attempts caps the tries per chunk, saved tries included (rerun with a higher value to try more).
--dry-run stops after cast and evidence (no model calls). Exit 0 when every character has a passing draft.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools", "sheet-check")]
import correct  # noqa: E402
import merge_profile  # noqa: E402
import sheet_check  # noqa: E402
from codex.notes import NoteError, split_frontmatter  # noqa: E402
from codex.sheet import PROFILE, table  # noqa: E402

OLLAMA = "http://localhost:11434/api/chat"
SOURCE_CAP = 16000   # Busy Goblins cuts a source note at 16,000 characters (main.js: 16e3)
CHUNK = 12000        # evidence per run: leaves room for the prompt and the reply in an 8K context
NUM_CTX, TEMPERATURE = 8192, 0.4   # what the Goblin benchmark used (replayed requests)


def cast(chapter_lines: list[str], vault: str) -> list[dict]:
    """[{name, record_ref, names, lines}] for each Codex character named in the chapter (exact text, no inference)."""
    out = []
    for path in sorted(os.listdir(os.path.join(vault, "Characters"))):
        if not path.endswith(".md"):
            continue
        try:
            fm, _ = split_frontmatter(open(os.path.join(vault, "Characters", path), encoding="utf-8").read())
        except (NoteError, ValueError):
            continue
        stem = path[:-3]
        names = sorted({str(fm.get("title") or stem), *(str(a) for a in fm.get("aliases") or [])}, key=len, reverse=True)
        # whole names only: not inside a longer word or name ("Xal" in "Xal'Zirith"), but possessives count ("Bram's")
        pats = [re.compile(rf"(?<![\w'’]){re.escape(n)}(?!\w|['’](?!s\b)\w)") for n in names if n.strip()]
        lines = [i for i, line in enumerate(chapter_lines, 1) if any(p.search(line) for p in pats)]
        if lines and fm.get("id"):
            out.append({"name": stem, "record_ref": fm["id"], "names": names, "lines": lines,
                        "layout": fm.get("sheet-layout")})
    return out


def chunks(lines: list[int], chapter_lines: list[str], cap: int = CHUNK) -> list[list[int]]:
    """Consecutive runs of line numbers whose text stays under cap characters; a longer single line is its own chunk."""
    out, cur, size = [], [], 0
    for n in lines:
        ln = len(chapter_lines[n - 1]) + 8
        if cur and size + ln > cap:
            out.append(cur)
            cur, size = [], 0
        cur.append(n)
        size += ln
    return out + ([cur] if cur else [])


def evidence_text(name: str, lines: list[int], chapter_lines: list[str], source_id: str, part: str = "") -> str:
    head = (f"Source: {source_id}.\nEvidence profile for {name}{part}: the chapter's own lines that name {name}, "
            "copied unchanged. Line number in brackets.\n\n")
    return head + "".join(f"[{n}] {chapter_lines[n - 1]}\n\n" for n in lines)


def chat(model: str, system: str, user: str) -> tuple[str, dict]:
    body = {"model": model, "stream": False, "options": {"temperature": TEMPERATURE, "num_ctx": NUM_CTX},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    # Another Ollama client can hold the 8 GB card (seen 2026-12-16: qwen2.5:7b from a second app), so the model
    # load waits or fails; retry a few times, then stop: the run resumes from its checkpoints.
    for wait in (30, 60, 120, None):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=600))
            break
        except (OSError, urllib.error.HTTPError) as e:  # URLError, TimeoutError and HTTP 500 are all OSError
            if wait is None:
                raise SystemExit(f"Ollama call failed 4 times ({e}); rerun the same command to resume") from e
            print(f"    Ollama call failed ({e}); retrying in {wait}s", flush=True)
            time.sleep(wait)
    return r["message"]["content"].strip() + "\n", {"in": r.get("prompt_eval_count"), "out": r.get("eval_count")}


def run_chain(vault: str, preset: dict, evidence: str) -> tuple[str, list, list]:
    """Run a Goblin preset's blocks on one evidence text, building requests as Goblin's runProcess does:
    the prompt note (frontmatter stripped) is the system message, the previous output is prepended when
    injectPrevious, and a block whose source is an earlier block's destination reads that block's output."""
    strip = lambda t: re.sub(r"\A---\n.*?\n---\n?", "", t, count=1, flags=re.S)
    outputs, prev, log, blocks = {}, "", [], []
    for b in preset["blocks"]:
        prompt = open(os.path.join(vault, b["promptFile"]), encoding="utf-8").read()
        model = re.search(r"^model: (.+)$", prompt, re.M).group(1).strip()
        system = strip(prompt).replace("{{previous}}", prev)
        if b.get("injectPrevious") and prev:
            system = "\n".join(["Output from the previous step in this chain:", "", prev, "", "---", "", system])
        if b.get("sourceType") == "previous":
            user = prev[:SOURCE_CAP]
        else:
            src = outputs.get(b["sourcePath"], evidence)
            user = (f"=== {b['sourcePath']} ===\n" + src)[:SOURCE_CAP]
        t = time.time()
        prev, usage = chat(model, system, user)
        outputs[b["destPath"]] = prev
        blocks.append(prev)
        log.append({"block": b["id"], "model": model, "seconds": round(time.time() - t), **usage})
    return prev, log, blocks


def table_section(header: list[str], rows: list[list[str]]) -> str:
    return "| " + " | ".join(header) + " |\n|" + "---|" * len(header) + "\n" + \
        "".join("| " + " | ".join(r + [""] * (len(header) - len(r))) + " |\n" for r in rows)


def combine(drafts: list[str], labels: list[str]) -> str:
    """Passing chunk drafts of one character -> one Profile draft. Only the four extracted sections carry over."""
    identity, equip_header, equip, prose = {}, None, {}, {"Appearance": [], "Backstory": []}
    for d in drafts:
        _, _, secs, _ = merge_profile.split_note(d)
        for line in secs.get("Identity", "").splitlines():
            k, sep, v = line.partition(":")
            if sep and not line.startswith("```") and v.strip() and k.strip() not in identity:
                identity[k.strip()] = v.strip()
        parsed = table(secs.get("Equipment", ""))
        if parsed:
            equip_header = equip_header or parsed[0]
            for r in parsed[1]:
                if r and r[0] and r[0].lower() not in equip:
                    equip[r[0].lower()] = dict(zip(parsed[0], r))
        for label in prose:
            for s in re.split(r"(?<=[.!?\]])\s+", secs.get(label, "").strip()):
                if s and s not in prose[label]:
                    prose[label].append(s)
    body = {}
    if identity:
        body["Identity"] = "```sheet\n" + "".join(f"{k}: {v}\n" for k, v in identity.items()) + "```"
    if equip:
        body["Equipment"] = table_section(equip_header, [[row.get(h, "") for h in equip_header] for row in equip.values()]).rstrip()
    for label, sents in prose.items():
        if sents:
            body[label] = " ".join(sents)
    return f"---\nsheet-layout: {PROFILE}\n---\n\n" + "".join(
        f"## {lb}\n\n{body[lb]}\n\n" if lb in body else f"## {lb}\n\n" for lb in labels).rstrip("\n") + "\n"


def fails(note_path: str, evidence_path: str, vault: str, name: str) -> list[dict]:
    return [r for r in sheet_check.check(note_path, evidence_path, vault, name) if r["level"] == "FAIL"]


def part_key(chapter_sha: str, lines: list[int]) -> str:
    return hashlib.sha256(f"{chapter_sha}:{','.join(map(str, lines))}".encode()).hexdigest()[:12]


def judge(raw_path: str, ev: str, vault: str, name: str) -> dict:
    """Correct one saved try and check it: the state record for that try (the corrected text is written beside it)."""
    text, cor, q = correct.correct(open(raw_path, encoding="utf-8").read(), sheet_check.read_source(ev), vault, name)
    fixed = raw_path[:-3] + ".corrected.md"
    open(fixed, "w", encoding="utf-8").write(text)
    return {"fails_raw": [x["message"] for x in fails(raw_path, ev, vault, name)], "corrections": cor,
            "quarantine": q, "fails": [x["message"] for x in fails(fixed, ev, vault, name)]}


def run_part(char_dir: str, lines: list[int], evidence: str, chapter_sha: str, a, preset: dict, name: str) -> dict:
    """One chunk, resumable: re-judge saved tries first, call the model only while none passes and tries remain."""
    pdir = os.path.join(char_dir, "parts", part_key(chapter_sha, lines))
    os.makedirs(pdir, exist_ok=True)
    ev = os.path.join(pdir, "evidence.md")
    open(ev, "w", encoding="utf-8").write(evidence)
    state_path = os.path.join(pdir, "state.json")
    state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {"lines": lines, "tries": {}}
    save = lambda: json.dump(state, open(state_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    n = 0
    while True:
        n += 1
        raw = os.path.join(pdir, f"try{n}.md")
        if not os.path.exists(raw):
            if n > a.attempts:
                break
            draft, log, blocks = run_chain(a.vault, preset, evidence)
            for k, out in enumerate(blocks, 1):
                open(os.path.join(pdir, f"try{n}.block{k}.md"), "w", encoding="utf-8").write(out)
            open(raw, "w", encoding="utf-8").write(draft)
            state["tries"][str(n)] = {"log": log}
        rec = state["tries"].setdefault(str(n), {})
        rec.update(judge(raw, ev, a.vault, name))  # cheap: saved tries are re-judged with the current rules
        save()
        print(f"    try {n}: {len(rec['fails_raw'])} FAIL as written -> {len(rec['fails'])} after correction "
              f"({len(rec['corrections'])} corrected, {len(rec['quarantine'])} quarantined)", flush=True)
        if not rec["fails"]:
            state["accepted"] = n
            save()
            return {"lines": [lines[0], lines[-1]], "key": os.path.basename(pdir), "accepted": n, "tries": n,
                    "text": open(raw[:-3] + ".corrected.md", encoding="utf-8").read(),
                    "corrections": rec["corrections"], "quarantine": rec["quarantine"],
                    "model_seconds": model_seconds(state)}
    state["accepted"] = None
    save()
    return {"lines": [lines[0], lines[-1]], "key": os.path.basename(pdir), "accepted": None, "tries": n - 1,
            "corrections": [], "quarantine": [], "model_seconds": model_seconds(state),
            "fails": state["tries"].get(str(n - 1), {}).get("fails", [])}


def model_seconds(state: dict) -> int:
    return sum(b["seconds"] for r in state["tries"].values() for b in r.get("log", []))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("chapter")
    ap.add_argument("--out", required=True)
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--preset", default="_AI/BusyGoblins/Presets/jorik-ch036-profile.json")
    ap.add_argument("--only", help="comma-separated character names")
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    raw = open(a.chapter, encoding="utf-8").read()
    chapter_lines = raw.split("\n")
    chapter_sha = hashlib.sha256(raw.encode()).hexdigest()
    source_id = f"{os.path.basename(os.path.dirname(a.chapter))}/{os.path.basename(a.chapter)}, " \
                f"sha256 {hashlib.sha256(raw.encode()).hexdigest()}"
    preset = json.load(open(os.path.join(a.vault, a.preset), encoding="utf-8"))
    kinds = sheet_check.layout_kinds(a.vault, PROFILE)
    labels = [lb for lb in merge_profile.load_layout(a.vault, PROFILE) if kinds.get(lb) not in sheet_check.CONTAINERS]
    people = cast(chapter_lines, a.vault)
    if a.only:
        keep = {s.strip() for s in a.only.split(",")}
        people = [p for p in people if p["name"] in keep]
    os.makedirs(a.out, exist_ok=True)
    report = {"chapter": source_id, "preset": a.preset, "characters": []}

    for p in people:
        d = os.path.join(a.out, "REVIEW", p["name"])
        os.makedirs(d, exist_ok=True)
        ev_all = os.path.join(d, "evidence.md")
        open(ev_all, "w", encoding="utf-8").write(evidence_text(p["name"], p["lines"], chapter_lines, source_id))
        parts = chunks(p["lines"], chapter_lines)
        entry = {"name": p["name"], "record_ref": p["record_ref"], "lines": len(p["lines"]), "chunks": [],
                 "codex_layout": p["layout"]}
        report["characters"].append(entry)
        print(f"{p['name']}: {len(p['lines'])} lines, {len(parts)} chunk(s)", flush=True)
        if a.dry_run:
            continue
        drafts, quarantined = [], []
        for i, part in enumerate(parts, 1):
            tag = f" (part {i} of {len(parts)})" if len(parts) > 1 else ""
            c = run_part(d, part, evidence_text(p["name"], part, chapter_lines, source_id, tag), chapter_sha,
                         a, preset, p["name"])
            c["part"] = i
            entry["chunks"].append(c)
            if c["accepted"]:
                drafts.append(c.pop("text"))
                quarantined += [dict(q, **{"from": f"part {i}, try {c['accepted']}"}) for q in c["quarantine"]]
            print(f"  part {i}: {'accepted try ' + str(c['accepted']) if c['accepted'] else 'NOT accepted'}"
                  f" ({c['tries']} tries, {c['model_seconds']}s model time)", flush=True)
        entry["model_seconds"] = sum(c["model_seconds"] for c in entry["chunks"])
        missing = [c["part"] for c in entry["chunks"] if not c["accepted"]]
        if not drafts:
            entry["status"] = "no chunk passed"
            save_report(a.out, report)
            continue
        draft = os.path.join(d, "draft.md")
        text, cor, q = correct.correct(combine(drafts, labels), sheet_check.read_source(ev_all), a.vault, p["name"])
        quarantined += [dict(x, **{"from": "combined draft"}) for x in q]
        open(draft, "w", encoding="utf-8").write(text)
        entry["combined_corrections"] = cor
        entry["quarantined"] = [x["item"] for x in quarantined]
        with open(os.path.join(d, "quarantine.md"), "w", encoding="utf-8") as fh:
            fh.write(correct.quarantine_md(p["name"], quarantined))
        f = fails(draft, ev_all, a.vault, p["name"])
        entry["combined_fails"] = [x["message"] for x in f]
        if f:
            entry["status"] = "combined draft fails sheet_check"
            save_report(a.out, report)
            continue
        codex_note = os.path.join(a.vault, "Characters", f"{p['name']}.md")
        if p["layout"] in (PROFILE, None):
            codex_text = open(codex_note, encoding="utf-8").read()
            if p["layout"] is None:  # no sheet yet: the preview puts the note on the Profile layout, nothing else
                codex_text = re.sub(r"\A(---\n.*?\n)(---\n)", rf"\1sheet-layout: {PROFILE}\n\2", codex_text,
                                    count=1, flags=re.S)
                entry["preview_adds_layout"] = True
            props = split_frontmatter(codex_text)[0]
            declared = merge_profile.frontmatter_keys(PROFILE, {}, props)
            merged, added, _ = merge_profile.merge(open(draft, encoding="utf-8").read(), codex_text, labels, None,
                                                   True, kinds, declared)
            open(os.path.join(d, "merge_preview.md"), "w", encoding="utf-8").write(merged)
            entry["merge_would_fill"] = added
        else:
            entry["merge_would_fill"] = None
            entry["note"] = (f"Codex note is on {p['layout']}: move it to {PROFILE} "
                             "before merging (merge_profile merges same-layout notes)")
        entry["status"] = f"partial: parts {missing} never passed, staged without them" if missing \
            else "staged for review"
        save_report(a.out, report)

    save_report(a.out, report)
    with open(os.path.join(a.out, "cast.json"), "w", encoding="utf-8") as fh:
        label = re.match(r"\d+", os.path.basename(a.chapter))
        json.dump({"label": label.group(0) if label else os.path.splitext(os.path.basename(a.chapter))[0],
                   "chapter": source_id, "cast": [{"name": p["name"], "record_ref": p["record_ref"]} for p in people]},
                  fh, indent=1, ensure_ascii=False)
    print(json.dumps({c["name"]: c.get("status", "dry run") for c in report["characters"]}, indent=1))
    return 0 if a.dry_run or all(c.get("status") == "staged for review" for c in report["characters"]) else 1


def save_report(out: str, report: dict) -> None:
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    sys.exit(main())
