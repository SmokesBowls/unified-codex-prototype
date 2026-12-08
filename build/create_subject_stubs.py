"""Stage 1, mechanical half: turn a subject-candidate list into near-empty subject notes.

Discovery is done elsewhere (the goblin's tools/subject-discovery.md writes `- type: Name` lines). This script
only decides, per candidate, without guessing:
  reused     the name (ignoring a leading "the" and letter case) is an existing subject's file name or title
  ambiguous  the name is an existing alias, or looks like an existing subject ("Compound 1" / compound_1,
             "Dragon Mail Armor" / Dragon Mail). Nothing is created or merged; the author decides.
  created    anything else: one stub with subject_type, status: stub and where it was found. No description.
Stubs carry `subject_type`, not `category`, so the Codex compiler does not treat them as records.
Re-running is safe: an existing file is never touched again.

  python3 build/create_subject_stubs.py "codex_vault/_AI/Subjects/030 candidates.md" codex_vault \
      --found-in "030_ummade_army.md (NotebookLM chapter 29)" --report "codex_vault/_AI/Subjects/030 report.md"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from codex.model import admitted  # noqa: E402
from codex.notes import read_vault  # noqa: E402

FOLDERS = {"character": "Characters", "group": "Characters", "location": "Locations", "region": "Regions",
           "faction": "Factions", "object": "Objects", "ability": "Abilities", "creature": "Creatures", "entity": "Entities",
           "event": "Events", "concept": "Concepts"}
SUBJECT_CATEGORIES = {"character", "location", "faction", "object"}
CANDIDATE = re.compile(r"^\s*-\s*([a-z]+)\s*:\s*(.+?)\s*$")
UNSAFE = re.compile(r'[\\/:*?"<>|#^\[\]]')


def plain(name: str) -> str:
    """Same name: case and a leading article ignored."""
    return re.sub(r"^the\s+", "", name.strip(), flags=re.I).casefold()


def core(name: str) -> list[str]:
    """Look-alike key: no parenthetical, underscores as spaces, punctuation dropped, plural s dropped."""
    s = re.sub(r"\(.*?\)", " ", plain(name)).replace("_", " ")
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9']+", s)]


def contains(big: list[str], small: list[str]) -> bool:
    return 0 < len(small) <= len(big) and any(big[i:i + len(small)] == small for i in range(len(big) - len(small) + 1))


def existing_subjects(vault: str) -> list[dict]:
    out = []
    for n in read_vault(vault):
        p = n.props
        if not admitted(n.path):  # AI drafts and test runs are not subjects
            continue
        if p.get("category") in SUBJECT_CATEGORIES or p.get("subject_type") or p.get("sheet-layout"):
            out.append({"stem": n.stem, "path": n.path, "title": str(p.get("title") or n.stem),
                        "type": p.get("subject_type") or p.get("category") or "character",
                        "aliases": [a for a in (p.get("aliases") or []) if isinstance(a, str)]})
    return out


def read_candidates(path: str) -> tuple[list[tuple[str, str]], list[str]]:
    cands, skipped, seen = [], [], set()
    for line in open(path, encoding="utf-8"):
        m = CANDIDATE.match(line)
        if not m:
            if line.strip():
                skipped.append(f"not a `- type: Name` line: {line.strip()}")
            continue
        typ, name = m.group(1), m.group(2).strip()
        if typ not in FOLDERS:
            skipped.append(f"unknown type {typ!r}: {name}")
        elif (typ, plain(name)) not in seen:
            seen.add((typ, plain(name)))
            cands.append((typ, name))
    return cands, skipped


def classify(typ: str, name: str, subjects: list[dict]) -> tuple[str, str]:
    for s in subjects:
        if plain(name) in (plain(s["stem"]), plain(s["title"])):
            note = "" if s["type"] == typ or (typ == "group" and s["type"] == "character") else f" (listed as {typ}, note says {s['type']})"
            return "reused", f"[[{s['stem']}]]{note}"
    for s in subjects:
        if plain(name) in map(plain, s["aliases"]):
            return "ambiguous", f"is an alias of [[{s['stem']}]]; same identity not assumed"
    a = core(name)
    alike = [s for s in subjects if (b := core(s["stem"])) == a or contains(a, b) or contains(b, a)]
    if alike:  # closest first: same words, then most words shared
        alike.sort(key=lambda s: (core(s["stem"]) != a, -len(set(core(s["stem"])) & set(a)), s["stem"]))
        return "ambiguous", "looks like " + ", ".join(f"[[{s['stem']}]]" for s in alike[:3]) + "; not merged"
    return "new", ""


def stub(typ: str, found_in: str) -> str:
    return (f"---\nsubject_type: {typ}\nstatus: stub\ndiscovered_in:\n- {json.dumps(found_in)}\ntags:\n- codex/subject\n---\n")


def run(candidates: str, vault: str, found_in: str) -> dict[str, list[str]]:
    cands, skipped = read_candidates(candidates)
    subjects = existing_subjects(vault)
    rep: dict[str, list[str]] = {"reused": [], "ambiguous": [], "created": [], "skipped": skipped}
    for typ, name in cands:
        kind, why = classify(typ, name, subjects)
        if kind == "reused":
            rep["reused"].append(f"{typ}: {name} -> {why}")
        elif kind == "ambiguous":
            rep["ambiguous"].append(f"{typ}: {name} {why}")
        else:
            stem = UNSAFE.sub("", name).strip()
            rel = os.path.join(FOLDERS[typ], stem + ".md")
            path = os.path.join(vault, rel)
            if os.path.exists(path):  # same file name in another form of the name: never overwrite
                rep["reused"].append(f"{typ}: {name} -> [[{stem}]] (file already there)")
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "x", encoding="utf-8") as fh:
                fh.write(stub(typ, found_in))
            subjects.append({"stem": stem, "path": rel, "title": stem, "type": typ, "aliases": []})
            rep["created"].append(f"{typ}: [[{stem}]] ({rel})")
    return rep


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates")
    ap.add_argument("vault")
    ap.add_argument("--found-in", required=True, help="where the subjects were found, written into each new stub")
    ap.add_argument("--report", help="also write the report to this Markdown file")
    a = ap.parse_args()
    rep = run(a.candidates, a.vault, a.found_in)
    titles = {"reused": "Existing subjects reused", "created": "New subjects created",
              "ambiguous": "Ambiguous: not created, author decides", "skipped": "Skipped lines"}
    text = f"# Stage 1 subject report: {a.found_in}\n\nCandidates: `{a.candidates}`\n"
    for k, t in titles.items():
        text += f"\n## {t} ({len(rep[k])})\n\n" + "".join(f"- {x}\n" for x in rep[k])
    print(text)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
