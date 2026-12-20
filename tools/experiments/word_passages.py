#!/usr/bin/env python3
"""Experiment (read-only): every manuscript passage containing chosen words, from the Lexicon ledger, in one Markdown file.

  words     matched to vocabulary entries by key, case ignored ('Mika' finds Mika, mika, MIKA); each entry's id is kept
  phrases   (--phrase) a run of adjacent ledger tokens whose texts match the phrase's tokens, case ignored and ’ read
            as ' ('Echo Tower', 'Giant's Rock', 'cloud-bridge'); a hit carries every occurrence id in the run
  passage   the paragraph holding the occurrence: the run of non-blank lines it sits in. An isolated line (a one-line
            paragraph of at most --isolated-words words, e.g. a lone line of dialogue) also gets the paragraph before
            and after it.
  dedupe    passages of one chapter that share a line become one passage carrying all their occurrence ids
  verify    an occurrence is located only when its chapter's source still has the ledger's sha256 and the text at its
            character span is the ledger's token; anything else is reported, never guessed

The text is copied exactly; nothing is summarized, classified or resolved. Reads the ledger and the manuscript and
writes only --out. Not part of the chapter-index tools.

Usage (repo root):
  python3 tools/experiments/word_passages.py --ledger codex_vault/Index/_lexicon_ledger --word Mika --word Mikas \
      --out experiments/mika_passages.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chapter-index"))
from chapter_index import read_occurrences  # noqa: E402


def paragraph(lines: list[str], i: int) -> tuple[int, int]:
    """0-based inclusive span of the non-blank run holding line i."""
    a = b = i
    while a > 0 and lines[a - 1].strip():
        a -= 1
    while b + 1 < len(lines) and lines[b + 1].strip():
        b += 1
    return a, b


def neighbour(lines: list[str], i: int, step: int) -> tuple[int, int] | None:
    j = i + step
    while 0 <= j < len(lines) and not lines[j].strip():
        j += step
    return paragraph(lines, j) if 0 <= j < len(lines) else None


def passages(lines: list[str], hits: list[dict], isolated_words: int) -> tuple[list[dict], int]:
    """hits: located occurrences (0-based 'i' line). Returns merged passages in text order and how many merged away."""
    spans = []
    for h in hits:
        a, b = paragraph(lines, h["i"])
        if a == b and len(lines[a].split()) <= isolated_words:
            a = (neighbour(lines, a, -1) or (a, a))[0]
            b = (neighbour(lines, b, 1) or (b, b))[1]
        spans.append({"a": a, "b": b, "hits": [h]})
    spans.sort(key=lambda s: (s["a"], s["b"]))
    merged = []
    for s in spans:
        if merged and s["a"] <= merged[-1]["b"]:  # shares a line with the previous passage
            merged[-1]["b"] = max(merged[-1]["b"], s["b"])
            merged[-1]["hits"] += s["hits"]
        else:
            merged.append(s)
    return merged, len(spans) - len(merged)


def norm(t: str) -> str:
    return t.lower().replace("’", "'")


def phrase_tokens(phrase: str) -> list[str]:
    # shortcut: approximates the Lexicon tokenizer (words, 's, single punctuation); a phrase it splits differently
    # simply finds nothing, which the report shows as 0 hits
    return [norm(t) for t in re.findall(r"[’']s\b|\w+|[^\w\s]", phrase)]


def phrase_hits(all_occ: list[dict], phrase: str) -> list[dict]:
    toks, hits = phrase_tokens(phrase), []
    for i in range(len(all_occ) - len(toks) + 1):
        run = all_occ[i:i + len(toks)]
        if all(norm(o["text"]) == t for o, t in zip(run, toks)) and \
                all(b["start"] - a["end"] <= 1 and a["line"] == b["line"] for a, b in zip(run, run[1:])):
            hits.append(dict(run[0], id=f"phrase:{phrase}", end=run[-1]["end"],
                             text="".join(o["text"] if j == 0 or o["start"] == run[j - 1]["end"] else " " + o["text"]
                                          for j, o in enumerate(run)), occs=[o["occ"] for o in run]))
    return hits


def collect(ledger: str, words: list[str], isolated_words: int, phrases: list[str] = (), chapters=None) -> dict:
    manifest = json.load(open(os.path.join(ledger, "manifest.json"), encoding="utf-8"))
    vocab = json.load(open(os.path.join(ledger, "vocab.json"), encoding="utf-8"))["entries"]
    wanted = {w.lower() for w in words}
    ids = {e["id"]: e["key"] for e in vocab if e["key"].lower() in wanted}
    ids.update({f"phrase:{p}": p for p in phrases})
    out = {"vocabulary": ids, "chapters": [], "unlocated": [], "occurrences": 0, "passages_before_dedupe": 0,
           "duplicates_removed": 0, "per_id": {i: 0 for i in ids}}
    for meta in sorted(manifest["chapters"], key=lambda m: m["path"]):  # book_NN/NNN_ order = manuscript order
        if chapters and meta["chapter_key"] not in chapters:
            continue
        all_occ = read_occurrences(os.path.join(ledger, "chapters", meta["chapter_key"], "occurrences.tsv"))
        occ = [o for o in all_occ if o["id"] in ids] + [h for p in phrases for h in phrase_hits(all_occ, p)]
        if not occ:
            continue
        out["occurrences"] += len(occ)
        for o in occ:
            out["per_id"][o["id"]] += 1
        raw = open(os.path.join(manifest["source_root"], meta["path"]), "rb").read()
        text = raw.decode("utf-8")
        same = hashlib.sha256(raw).hexdigest() == meta["sha256"]
        lines, hits = text.split("\n"), []
        for o in occ:
            if same and norm(text[o["start"]:o["end"]]) == norm(o["text"]) and 0 < o["line"] <= len(lines):
                hits.append(dict(o, i=o["line"] - 1))
            else:
                out["unlocated"].append({"chapter": meta["chapter_key"], **o,
                                         "reason": "source changed since the ledger" if not same else "span mismatch"})
        ps, dup = passages(lines, hits, isolated_words)
        out["passages_before_dedupe"] += len(ps) + dup
        out["duplicates_removed"] += dup
        out["chapters"].append({"key": meta["chapter_key"], "path": meta["path"],
                                "passages": [{"lines": (p["a"] + 1, p["b"] + 1), "text": lines[p["a"]:p["b"] + 1],
                                              "hits": p["hits"]} for p in ps]})
    out["passages"] = sum(len(c["passages"]) for c in out["chapters"])
    return out


def to_md(res: dict, words: list[str], isolated_words: int) -> str:
    out = ["---", "kind: experiment (word passages)", f"words: {', '.join(words)}",
           "ids: temporary (unofficial Lexicon ledger)", "---", "",
           f"# Passages containing {' / '.join(words)}", "",
           "Original wording, copied exactly, in manuscript order. Nothing is summarized, classified or resolved.", "",
           "Vocabulary ids: " + ", ".join(f"`{i}` {k} ({res['per_id'][i]})" for i, k in res["vocabulary"].items()), "",
           f"{res['occurrences']} occurrences · {res['passages']} passages · {res['duplicates_removed']} duplicate "
           f"passages merged · {len(res['unlocated'])} not located · isolated line = one-line paragraph of at most "
           f"{isolated_words} words", ""]
    for c in res["chapters"]:
        out += [f"## {c['key']}", "", f"`{c['path']}`", ""]
        for p in c["passages"]:
            refs = ", ".join(f"`{c['key']}#{h['occ']}` ({h['id']}, L{h['line']})" for h in p["hits"])  # phrase: first token
            out += [f"### Lines {p['lines'][0]}–{p['lines'][1]}", "", f"Occurrences: {refs}", "", *p["text"], "",
                    "---", ""]
    if res["unlocated"]:
        out += ["## Not located", ""] + [f"- {u['chapter']}#{u['occ']} ({u['id']}, L{u['line']}): {u['reason']}"
                                          for u in res["unlocated"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--word", action="append", default=[])
    ap.add_argument("--phrase", action="append", default=[])
    ap.add_argument("--chapter", action="append", help="limit to these chapter keys")
    ap.add_argument("--json", help="also write the full result as JSON here")
    ap.add_argument("--out", required=True)
    ap.add_argument("--isolated-words", type=int, default=12)
    a = ap.parse_args(argv)
    res = collect(a.ledger, a.word, a.isolated_words, a.phrase, a.chapter)
    if not res["vocabulary"]:
        print(f"no vocabulary entry for {a.word} and no phrase", file=sys.stderr)
        return 2
    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(to_md(res, a.word + a.phrase, a.isolated_words))
    print(json.dumps({"vocabulary": res["vocabulary"], "per_id": res["per_id"], "occurrences": res["occurrences"],
                      "passages_before_dedupe": res["passages_before_dedupe"], "passages": res["passages"],
                      "duplicates_removed": res["duplicates_removed"], "unlocated": len(res["unlocated"]),
                      "chapters": len(res["chapters"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
