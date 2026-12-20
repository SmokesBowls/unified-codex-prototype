#!/usr/bin/env python3
"""Stage 2 experiment driver: discovery, description, inventory and context reading for every ledger chapter, then
novel-wide retrieval of every discovered subject, then one overall report. Resumable at every step.

  chapters   (manuscript order) per chapter, each step skipped when its saved result is still valid:
             1 discovery    object_pass.py --kind locations       '<NNN> locations.json'
             2 description  location_description.py               '<NNN> location descriptions.json'
             3 inventory    environment_inventory.py (no model)    '<NNN> environment.json'
             4 reading      context_reading.py (per subject saved) '<NNN> context.json'
             All under --out/index/<NNN title>/, the Codex Index layout, apart from codex_vault/Index.
  retrieve   every subject key from every chapter's discovery, searched in all chapters (no model), in batches of
             --batch keys: '--out/retrieval/batch_NNNN.json' (occurrence ids, lines, paragraph spans, and in each
             chapter whether that chapter's discovery found the key and how it typed it). Text is not copied here:
             word_passages.py renders any subject's paragraphs verbatim on demand.
  report     '--out/REPORT.md', '--out/report.json', '--out/SEMANTIC_FINDINGS.md' from the saved results.
Progress, timings and failures: '--out/progress.json' (rewritten after every step) and '--out/run.log'.

Usage (repo root; Ollama with qwen3.5:9b):
  python3 tools/experiments/stage2.py --ledger codex_vault/Index/_lexicon_ledger --out experiments/stage2 \
      [chapters|retrieve|report|all] [--chapter KEY ...]
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import glob
import hashlib
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "chapter-index"))
import context_reading as cr  # noqa: E402
import environment_inventory  # noqa: E402
import location_description  # noqa: E402
import object_pass  # noqa: E402
import word_passages as wp  # noqa: E402
from chapter_index import chapter_folder, read_occurrences  # noqa: E402

STEPS = ("discovery", "description", "inventory", "reading")


class Progress:
    def __init__(self, out: str):
        self.path = os.path.join(out, "progress.json")
        try:
            self.data = json.load(open(self.path, encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {"chapters": {}, "retrieval": {}, "runs": []}
        self.log = open(os.path.join(out, "run.log"), "a", encoding="utf-8")

    def note(self, msg: str):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        self.log.write(line + "\n")
        self.log.flush()

    def save(self):
        json.dump(self.data, open(self.path + ".part", "w", encoding="utf-8"), indent=1)
        os.replace(self.path + ".part", self.path)


def step(prog: Progress, key: str, name: str, fn, expect: str):
    """Run one step unless its result file already holds; record status and seconds."""
    rec = prog.data["chapters"].setdefault(key, {})
    t = time.time()
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fn()
        if rc not in (0, None) or not os.path.exists(expect):
            raise RuntimeError(f"exit {rc}: {buf.getvalue().strip()[-300:]}")
        said = buf.getvalue()
        reused = "already" in said
        rec[name] = {"status": "reused" if reused and rec.get(name, {}).get("status") != "done" else "done",
                     "seconds": rec.get(name, {}).get("seconds", 0) if reused else round(time.time() - t, 1)}
        if reused and rec[name]["status"] == "reused":
            rec[name]["seconds"] = 0
    except Exception as e:  # noqa: BLE001  one chapter's failure must not stop the run; recorded and retried next run
        rec[name] = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:500], "seconds": round(time.time() - t, 1)}
    prog.save()
    prog.note(f"{key} {name} {rec[name]['status']} {rec[name]['seconds']}s" +
              (f" {rec[name]['error']}" if rec[name]["status"] == "failed" else ""))
    return rec[name]["status"] != "failed"


def run_chapters(a, manifest, prog: Progress):
    index = os.path.join(a.out, "index")
    model, options = object_pass.kind_defaults("locations")
    metas = sorted(manifest["chapters"], key=lambda m: m["path"])
    if a.chapter:
        metas = [m for m in metas if m["chapter_key"] in a.chapter]
    for i, meta in enumerate(metas, 1):
        key = meta["chapter_key"]
        folder, num = chapter_folder(meta)
        base = os.path.join(index, folder, num)
        prog.note(f"[{i}/{len(metas)}] {key}")
        if not step(prog, key, "discovery", lambda: object_pass.main(
                ["--ledger", a.ledger, "--out", index, "--kind", "locations", "--chapter", key]),
                base + " locations.json"):
            continue
        if not step(prog, key, "description", lambda: location_description.main(
                ["--ledger", a.ledger, "--out", index, "--chapter", key]), base + " location descriptions.json"):
            continue
        step(prog, key, "inventory", lambda: environment_inventory.main(["--index", index, "--chapter-folder", folder]),
             base + " environment.json")

        def reading():
            before = os.path.exists(base + " context.json") and json.load(open(base + " context.json"))
            res = cr.run_chapter(a.ledger, index, key, model, options)
            if before and before.get("settings") == res["settings"]:
                print("already done")
            return 0
        step(prog, key, "reading", reading, base + " context.json")


def load_novel(ledger: str, manifest: dict) -> list[dict]:
    chapters = []
    for meta in sorted(manifest["chapters"], key=lambda m: m["path"]):
        occ = read_occurrences(os.path.join(ledger, "chapters", meta["chapter_key"], "occurrences.tsv"))
        text = open(os.path.join(manifest["source_root"], meta["path"]), encoding="utf-8").read().split("\n")
        chapters.append({"meta": meta, "occ": occ, "lines": text, "norm": [wp.norm(o["text"]) for o in occ]})
    return chapters


def run_retrieval(a, manifest, prog: Progress):
    index = os.path.join(a.out, "index")
    disc = {}
    for meta in manifest["chapters"]:
        folder, num = chapter_folder(meta)
        p = os.path.join(index, folder, f"{num} locations.json")
        if os.path.exists(p):
            disc[meta["chapter_key"]] = json.load(open(p, encoding="utf-8"))
    subjects = collections.defaultdict(dict)  # key -> chapter -> {variants, types, model_occ, match_occ}
    for ch, d in disc.items():
        for key, s in cr.group(d).items():
            subjects[key][ch] = {"variants": [e["surface"] for e in s["variants"]],
                                 "types": sorted({t for e in s["variants"] for t in e["types"]}),
                                 "model": {o for e in s["variants"] for m in e["mentions"] if m["source"] == "model"
                                           for o in m["occ"]},
                                 "match": {o for e in s["variants"] for m in e["mentions"] if m["source"] != "model"
                                           for o in m["occ"]}}
    keys = sorted(subjects)
    inputs = hashlib.sha256("".join(sorted(f"{k}{d['source']['sha256']}{d.get('settings')}" for k, d in disc.items()))
                            .encode()).hexdigest()[:12]
    novel = None
    first = None
    outdir = os.path.join(a.out, "retrieval")
    os.makedirs(outdir, exist_ok=True)
    nb = (len(keys) + a.batch - 1) // a.batch
    prog.data["retrieval"] = {"subjects": len(keys), "batches": nb, "chapters_with_discovery": len(disc),
                              "inputs": inputs, **{k: v for k, v in prog.data.get("retrieval", {}).items()
                                                   if k in ("seconds",)}}
    t0 = time.time()
    for b in range(nb):
        batch = keys[b * a.batch:(b + 1) * a.batch]
        path = os.path.join(outdir, f"batch_{b + 1:04d}.json")
        sig = hashlib.sha256(("\n".join(batch) + inputs).encode()).hexdigest()[:12]
        try:
            if json.load(open(path, encoding="utf-8")).get("signature") == sig:
                continue
        except (OSError, ValueError):
            pass
        if novel is None:
            prog.note("loading every chapter's occurrences for retrieval")
            novel = load_novel(a.ledger, manifest)
            first = collections.defaultdict(list)
            for ci, c in enumerate(novel):
                for pi, t in enumerate(c["norm"]):
                    first[t].append((ci, pi))
        out = []
        for key in batch:
            toks = wp.phrase_tokens(key)
            per = collections.defaultdict(list)
            for ci, pi in first.get(toks[0], []) if toks else []:
                c = novel[ci]
                run = c["occ"][pi:pi + len(toks)]
                if len(run) == len(toks) and c["norm"][pi:pi + len(toks)] == toks and \
                        all(y["start"] - x["end"] <= 1 and x["line"] == y["line"] for x, y in zip(run, run[1:])):
                    per[ci].append({"line": run[0]["line"], "occs": [o["occ"] for o in run], "i": run[0]["line"] - 1,
                                    "occ": run[0]["occ"]})
            chapters = []
            for ci, hits in sorted(per.items()):
                c = novel[ci]
                ck = c["meta"]["chapter_key"]
                ps, _ = wp.passages(c["lines"], hits, 12)
                found = subjects[key].get(ck)
                chapters.append({"chapter": ck, "discovered": bool(found), "types": found["types"] if found else [],
                                 "variants": found["variants"] if found else [],
                                 "hits": [{"line": h["line"], "occs": h["occs"],
                                           "pass1": ("model" if found and set(h["occs"]) & found["model"] else
                                                     "text match" if found and set(h["occs"]) & found["match"] else
                                                     "missing" if found else "not discovered in this chapter")}
                                          for h in hits],
                                 "paragraphs": [[p["a"] + 1, p["b"] + 1] for p in ps]})
            out.append({"key": key, "discovered_in": sorted(subjects[key]),
                        "types_by_chapter": {ck: v["types"] for ck, v in subjects[key].items()},
                        "occurrences": sum(len(c["hits"]) for c in chapters), "chapters": chapters})
        json.dump({"signature": sig, "batch": b + 1, "keys": batch, "subjects": out},
                  open(path + ".part", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(path + ".part", path)
        prog.note(f"retrieval batch {b + 1}/{nb} ({len(batch)} subjects, "
                  f"{sum(s['occurrences'] for s in out)} occurrences)")
    prog.data["retrieval"]["seconds"] = round(prog.data["retrieval"].get("seconds", 0) + time.time() - t0, 1)
    prog.save()


def report(a, manifest, prog: Progress):
    index = os.path.join(a.out, "index")
    metas = sorted(manifest["chapters"], key=lambda m: m["path"])
    R = {"chapters": {}, "missed": [], "wrong": [], "semantic": [], "aliases": [], "variant_conflicts": [],
         "failures": [], "unread": 0}
    totals = collections.Counter()
    for meta in metas:
        key = meta["chapter_key"]
        folder, num = chapter_folder(meta)
        p = os.path.join(index, folder, f"{num} context.json")
        st = prog.data["chapters"].get(key, {})
        R["chapters"][key] = {s: st.get(s, {}).get("status", "not run") for s in STEPS}
        for s in STEPS:
            if st.get(s, {}).get("status") == "failed":
                R["failures"].append({"chapter": key, "step": s, "error": st[s]["error"]})
        if not os.path.exists(p):
            continue
        ctx = json.load(open(p, encoding="utf-8"))
        disc = json.load(open(os.path.join(index, folder, f"{num} locations.json"), encoding="utf-8"))
        totals["entries"] += len(disc["entries"])
        totals["named"] += sum(e["named"] for e in disc["entries"])
        for e in disc["entries"]:
            totals[f"type {e['types'][0] if e['types'] else 'none'}"] += 1
        totals["incomplete_lines"] += len(disc.get("incomplete", []))
        c = ctx["counts"]
        for k in ("subjects", "read", "occurrences", "pass1_model", "pass1_text match", "pass1_missing",
                  "type_conflicts", "missed_descriptions", "unverified", "unparsed", "truncated", "failures"):
            totals[k] += c[k]
        for u, n in c["usage"].items():
            totals[f"usage {u}"] += n
        for v, n in c["pass2_judged"].items():
            totals[f"pass2 {v}"] += n
        for s in ctx["subjects"]:
            if len(s["types"]) > 1:
                R["variant_conflicts"].append({"chapter": key, "key": s["key"], "variants": s["variants"]})
            if "failure" in s:
                R["failures"].append({"chapter": key, "step": "reading", "error": f"{s['key']}: {s['failure']}"})
            if not s["read"]:
                continue
            totals["unread_lines"] += len(s["unread_lines"])
            totals["unlisted_occurrences"] += s["unlisted_occurrences"]
            totals["unjudged_facts"] += s["unjudged_facts"]
            for f in s["facts"]:
                row = {"chapter": key, "subject": s["key"], **{k: f[k] for k in ("kind", "words", "ref", "line")}}
                if f["kind"] in cr.DESCRIPTIVE and not f["in_pass2"]:
                    R["missed"].append(row)
                elif f["kind"] == "alias":
                    R["aliases"].append(row)
                elif f["kind"] not in cr.DESCRIPTIVE:
                    R["semantic"].append(row)
            for f in s["pass2_facts"]:
                if f["verdict"] == "no":
                    R["wrong"].append({"chapter": key, "subject": s["key"], "words": f["words"], "ref": f["ref"],
                                       "line": f["line"], "from_place": f["place"]})
        totals["model_seconds_reading"] += c["model_seconds"]
    # novel-wide retrieval
    ret = {"subjects": 0, "occurrences": 0, "cross_type_conflicts": [], "undiscovered_occurrences": 0,
           "multi_chapter": 0}
    for b in sorted(glob.glob(os.path.join(a.out, "retrieval", "batch_*.json"))):
        for s in json.load(open(b, encoding="utf-8"))["subjects"]:
            ret["subjects"] += 1
            ret["occurrences"] += s["occurrences"]
            ret["undiscovered_occurrences"] += sum(len(c["hits"]) for c in s["chapters"] if not c["discovered"])
            ret["multi_chapter"] += len(s["chapters"]) > 1
            kinds = {t for ts in s["types_by_chapter"].values() for t in ts}
            if len({tuple(ts) for ts in s["types_by_chapter"].values()}) > 1 and len(kinds) > 1:
                ret["cross_type_conflicts"].append({"key": s["key"], "types_by_chapter": s["types_by_chapter"]})
    seconds = collections.Counter()
    for st in prog.data["chapters"].values():
        for s in STEPS:
            seconds[s] += st.get(s, {}).get("seconds", 0)
    seconds["retrieval"] = prog.data.get("retrieval", {}).get("seconds", 0)
    json.dump({"totals": totals, "retrieval": ret, "seconds": seconds, **R},
              open(os.path.join(a.out, "report.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(a.out, "REPORT.md"), "w", encoding="utf-8").write(report_md(totals, ret, seconds, R, manifest))
    open(os.path.join(a.out, "SEMANTIC_FINDINGS.md"), "w", encoding="utf-8").write(semantic_md(R))
    prog.note("report written")


def hms(s: float) -> str:
    return f"{int(s // 3600)}h {int(s % 3600 // 60)}m"


def report_md(t, ret, sec, R, manifest) -> str:
    done = {s: sum(v[s] in ("done", "reused") for v in R["chapters"].values()) for s in STEPS}
    n = len(R["chapters"])
    ex = lambda rows, k=8: [f"- {r['chapter']} · {r['subject']}: “{r['words']}” ({r['ref']})" for r in rows[:k]]  # noqa
    out = ["---", "kind: experiment (Stage 2 overall report)", "ids: temporary (unofficial Lexicon ledger)",
           "basis: mechanical joins plus model readings (qwen3.5:9b), unreviewed", "---", "",
           "# Stage 2 · overall report", "",
           "Discovery, description, inventory and context reading per chapter; novel-wide retrieval of every "
           "discovered subject. Model readings are evidence to review, not decisions. Detail per chapter: "
           "`index/<chapter>/<NNN> context.md`; additional semantic information: `SEMANTIC_FINDINGS.md`.", "",
           "## Chapters processed", "",
           f"{n} ledger chapters (excluded by the ledger: {', '.join(manifest.get('excluded', []))}).", "",
           "| Step | Done or reused | Failed | Not run |", "|---|---|---|---|"]
    for s in STEPS:
        out.append(f"| {s} | {done[s]} | {sum(v[s] == 'failed' for v in R['chapters'].values())} | "
                   f"{sum(v[s] == 'not run' for v in R['chapters'].values())} |")
    types = {k[5:]: v for k, v in t.items() if k.startswith("type ")}
    out += ["", "## Subjects discovered", "",
            f"{t['entries']} discovery entries ({t['named']} named) grouped into {t['subjects']} chapter subjects "
            f"({t['read']} place subjects read by the model); {ret['subjects']} distinct subject keys novel-wide, "
            f"{ret['multi_chapter']} of them occurring in more than one chapter. Types: {types}. "
            f"Discovery lines left incomplete (cut-off replies): {t['incomplete_lines']}.", "",
            "## Occurrences retrieved", "",
            f"In their own chapters: {t['occurrences']} (Pass 1 cited {t['pass1_model']}, text match only "
            f"{t['pass1_text match']}, missing {t['pass1_missing']}). Novel-wide: {ret['occurrences']}, of which "
            f"{ret['undiscovered_occurrences']} are in chapters whose discovery did not find that subject.", "",
            "## Agreements and discrepancies", "",
            f"- Usage of own-chapter occurrences (model): place {t['usage place']}, figurative {t['usage figurative']}, "
            f"adjective {t['usage adjective']}, other {t['usage other']}, unclear {t['usage unclear']}, "
            f"not labelled {t['usage None']}.",
            f"- Pass 2 details judged against the subject's own text: yes {t['pass2 yes']}, no {t['pass2 no']}, "
            f"unclear {t['pass2 unclear']}, not judged {t['pass2 None'] + t['unjudged_facts']}.", "",
            "## Missed descriptions", "",
            f"{len(R['missed'])} descriptive phrases (appearance, surroundings, spatial) the reading found in a "
            "subject's own paragraphs that Pass 2 did not give that subject. Examples:", "", *ex(R["missed"]), "",
            "## Incorrect attributions", "",
            f"{len(R['wrong'])} Pass 2 details the reading judged not stated about the subject. Examples:", "",
            *[f"- {r['chapter']} · {r['subject']}: “{r['words']}” ({r['ref']})" for r in R["wrong"][:8]], "",
            "## Classification conflicts", "",
            f"- Within a chapter, variants of one key typed differently: {len(R['variant_conflicts'])} "
            "(e.g. " + "; ".join(f"{c['chapter']} {c['key']}: " + ", ".join(f"“{v['surface']}” {'/'.join(v['types'])}"
                                                                        for v in c["variants"])
                                 for c in R["variant_conflicts"][:3]) + ").",
            f"- Across chapters, one key typed differently: {len(ret['cross_type_conflicts'])} (e.g. "
            + "; ".join(f"{c['key']}: {sorted({x for ts in c['types_by_chapter'].values() for x in ts})}"
                        for c in ret["cross_type_conflicts"][:5]) + ").", "",
            "## Identity ambiguities", "",
            f"- {ret['multi_chapter']} subject keys occur in several chapters; a shared key is not a shared entity.",
            f"- {ret['undiscovered_occurrences']} novel-wide occurrences sit in chapters whose discovery did not "
            "find the subject (another place of the same name, a non-place use, or a discovery miss).",
            f"- {len(R['aliases'])} alias statements (another name the text uses for a subject), kept as evidence "
            "only. Examples:", "", *ex(R["aliases"]), "",
            "## Additional semantic information", "",
            f"{len(R['semantic'])} statements: " + ", ".join(
                f"{k} {sum(r['kind'] == k for r in R['semantic'])}" for k in
                ("former_state", "function", "guardian", "inhabitant", "rule")) + ". All in `SEMANTIC_FINDINGS.md`.",
            "", "## Processing failures and unresolved findings", "",
            f"- Step failures: {len(R['failures'])}" + "".join(f"\n  - {f['chapter']} {f['step']}: {f['error']}"
                                                               for f in R["failures"][:20]),
            f"- Reading: unverified phrases {t['unverified']}, unparseable reply lines {t['unparsed']}, cut-off "
            f"replies {t['truncated']}; lines over the size cap not read {t['unread_lines']}; occurrences not "
            f"listed (cap) {t['unlisted_occurrences']}; Pass 2 details not judged (cap) {t['unjudged_facts']}.", "",
            "## Processing duration", "",
            "| Step | Time |", "|---|---|"] + [f"| {k} | {hms(v)} |" for k, v in sec.items()] + \
        [f"| total | {hms(sum(sec.values()))} |", ""]
    return "\n".join(out) + "\n"


def semantic_md(R) -> str:
    out = ["---", "kind: experiment (Stage 2 additional semantic information)",
           "basis: model reading, phrase verified in its cited line; unreviewed", "---", "",
           "# Additional semantic information", "",
           "What the text states about a subject beyond its looks: former state, function, guardian, inhabitant, "
           "rule, plus alias statements. Kept here only; no inventory category exists for these yet.", ""]
    rows = R["semantic"] + R["aliases"]
    by_ch = collections.defaultdict(list)
    for r in rows:
        by_ch[r["chapter"]].append(r)
    for ch, rs in by_ch.items():
        out += [f"## {ch}", ""] + [f"- {r['subject']} · {r['kind']}: “{r['words']}” ({r['ref']})" for r in rs] + [""]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("chapters", "retrieve", "report", "all"))
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chapter", action="append")
    ap.add_argument("--batch", type=int, default=250)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    manifest = json.load(open(os.path.join(a.ledger, "manifest.json"), encoding="utf-8"))
    prog = Progress(a.out)
    prog.data["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "what": a.what})
    prog.save()
    if a.what in ("chapters", "all"):
        run_chapters(a, manifest, prog)
    if a.what in ("retrieve", "all"):
        run_retrieval(a, manifest, prog)
    if a.what in ("report", "all"):
        report(a, manifest, prog)
    prog.data["runs"][-1]["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
    prog.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
