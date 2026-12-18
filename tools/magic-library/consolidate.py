#!/usr/bin/env python3
"""Copy the scattered magic and combat source material into one Magic Library folder of the Downloads vault.

Owner directive 2026-12-17: copy, never move; originals are only read. Each origin keeps its own folder and its own
relative paths, so identically named files from different places never meet. Archives found among the copies are also
unpacked under '_extracted/'. A rerun copies only what is new; a destination that exists with different bytes is never
overwritten: the new version is written beside it as '<name> (variant N)<ext>' and reported as a conflict.

Writes '<library>/source_manifest.json' (one row per file: original path, vault path, sha256, duplicate and variant
relations, category, archive of origin, verification) and '<library>/SOURCES.md'.

Usage:  python3 tools/magic-library/consolidate.py [--vault ~/Downloads/obsidianburdenNov25] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import time
import zipfile

HOME = os.path.expanduser("~")
BTW = f"{HOME}/Desktop/burdens_of_a_forgotten_past/building_the_world"
D = "/mnt/data-drive"
# selection by file name; '/'-anchored dirs are taken whole
KEYWORDS = re.compile(r"magic|spell|chain|effect|abilit|element|rune|combat|battle", re.I)
NOT_MAGIC = re.compile(r"accountab|probability_visions|prpbability|chains_of_light|Battle of Peaceful|Quest|non magic|"
                       r"capability negotiated|\.pyc$|Updated_RPG_Narrative_Independent_Elements", re.I)
# (folder in the library, original root, what to take: "all" | "keyword" | list of relative paths or dirs)
ORIGINS = [
    ("battletest", f"{BTW}/lore library/magic", "all"),
    ("building_the_world", BTW, "keyword"),
    ("intentioallyzipped building_the_world", f"{D}/intentioallyzipped/burdens_of_a_forgotten_past/building_the_world",
     "keyword"),
    ("lore drive", f"{D}/New Folder/Documents/lore drive", "keyword"),
    ("Aaaburdensbook-main", f"{D}/Aaaburdensbook-main", "keyword"),
    ("note magic (txt copies)", f"{D}/note/magic", "all"),
    ("mythtech-archive-main", f"{D}/retired ideas/codexorium/New Folder/mythtech-archive-main", ["chapter_magic"]),
    ("unclelore wiki", f"{D}/retired ideas/unclelore/wiki",
     ["characters/Magic.md", "characters/COMBAT.md", "characters/Chains.md", "terms/Chains.md", "terms/Earth_Magic.md",
      "artifacts/Magical_Abilities.md", "artifacts/Cosmic_Abilities.md", "artifacts/Magical_Infrastructure.md",
      "artifacts/Runestone.md", "artifacts/Runestones.md"]),
    ("EngAIn-Gameplay-Design", f"{D}/Ob-Scene-EngAIn/EngAIn-Gameplay-Design", "all"),
    ("Downloads", f"{HOME}/Downloads", ["ENGAIN_INTEGRATION_SOURCE.md"]),
]
# keyword origins: also take these folders whole (their files are magic whatever their names)
WHOLE_DIRS = re.compile(r"(^|/)(magic chains|magic_forge|magic society|codex triggers /magic|chapter_magic)(/|$)")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".obsidian", ".trash"}
ARCHIVE = re.compile(r"\.(zip|tar\.gz|tgz|tar)$", re.I)


def sha(data_or_path) -> str:
    h = hashlib.sha256()
    if isinstance(data_or_path, bytes):
        h.update(data_or_path)
    else:
        with open(data_or_path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()


def select(root: str, rule) -> list[str]:
    """Relative paths under root chosen by rule."""
    if isinstance(rule, list):
        out = []
        for rel in rule:
            p = os.path.join(root, rel)
            out += [os.path.relpath(os.path.join(d, f), root) for d, ds, fs in os.walk(p) for f in fs] \
                if os.path.isdir(p) else ([rel] if os.path.isfile(p) else [])
        return sorted(out)
    out = []
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in SKIP_DIRS and not (rule == "keyword" and x == "magic"
                                                                and d.endswith("lore library"))]
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if os.path.islink(os.path.join(d, f)):
                continue
            if rule == "all" or ((KEYWORDS.search(f) or WHOLE_DIRS.search(rel)) and not NOT_MAGIC.search(rel)):
                out.append(rel)
    return sorted(out)


def category(path: str) -> str:
    """Rough source category from the path (heuristic, for browsing; not a classification of content)."""
    p = path.lower()
    rules = [("battletest original source (49)", "drive-download-20261020t070630z-1-001/"),
             ("element chains", "chain"), ("magic tree", "magic tree"), ("character effects", "character effects"),
             ("faction magic", "faction"), ("npc magic", "magic society"), ("npc magic", "hall of magic"),
             ("personal magic", "personal spells"), ("personal magic", "old spells"),
             ("personal magic", r"(tran|keen|kien|thang|rongtai|vien|isla|vale|graviton)[ _]?magic"),
             ("personal magic", "abilities"), ("common magic", "extra spells"), ("common magic", "easter_egg"),
             ("battletest design", "battletest/"), ("battletest design", "handoff"), ("battletest design", "spec"),
             ("battletest design", "manifest"), ("battletest design", "reaction_matrix"), ("battletest design", ".py"),
             ("gameplay design", "gameplay-design"), ("wiki extract", "unclelore"), ("chapter magic", "chapter_magic"),
             ("chapter magic", "codex triggers"), ("integration source", "engain_integration_source")]
    for name, pat in rules:
        if re.search(pat, p):
            return name
    return "magic / combat design"


def safe_members(blob: bytes, name: str):
    """(member path, bytes) of an archive; skips links, devices and paths leaving the folder."""
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for i in z.infolist():
                if not i.is_dir():
                    yield i.filename, z.read(i)
    else:
        with tarfile.open(fileobj=io.BytesIO(blob)) as t:
            for m in t.getmembers():
                if m.isfile():
                    yield m.name, t.extractfile(m).read()


def clean_rel(member: str) -> str | None:
    parts = [p for p in member.replace("\\", "/").split("/") if p not in ("", ".")]
    return None if not parts or ".." in parts or member.startswith("/") else "/".join(parts)


def place(lib: str, rel: str, data_hash: str) -> tuple[str, str]:
    """Destination for rel: ('new'|'same'|'conflict', path). Never an existing file with other bytes."""
    dest = os.path.join(lib, rel)
    if not os.path.exists(dest):
        return "new", dest
    if sha(dest) == data_hash:
        return "same", dest
    stem, ext = re.match(r"^(.*?)((?:\.tar)?\.[^./]*)?$", dest).groups()
    n = 2
    while True:
        alt = f"{stem} (variant {n}){ext or ''}"
        if not os.path.exists(alt) or sha(alt) == data_hash:
            return ("same" if os.path.exists(alt) else "conflict"), alt
        n += 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", default=f"{HOME}/Downloads/obsidianburdenNov25")
    ap.add_argument("--library", default="Magic Library")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    lib = os.path.join(a.vault, a.library)
    rows, missing = [], []
    t0 = time.time()

    def record(original, label_rel, data_hash, size, archive, write):
        status, dest = place(lib, label_rel, data_hash)
        if not a.dry_run and status != "same":
            write(dest)
        verified = a.dry_run or sha(dest) == data_hash
        rows.append({"original_path": original, "vault_path": os.path.relpath(dest, a.vault), "sha256": data_hash,
                     "bytes": size, "category": category(original), "archive_of_origin": archive,
                     "copy": "dry run" if a.dry_run else ("already present" if status == "same" else status),
                     "verified": verified})
        return dest

    for label, root, rule in ORIGINS:
        if not os.path.isdir(root):
            missing.append(root)
            continue
        for rel in select(root, rule):
            src = os.path.join(root, rel)
            h = sha(src)

            def write(dest, src=src):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(src, dest)
            record(src, os.path.join(label, rel), h, os.path.getsize(src), None, write)
            if ARCHIVE.search(rel):
                try:
                    members = list(safe_members(open(src, "rb").read(), rel))
                except (zipfile.BadZipFile, tarfile.TarError, OSError) as e:
                    missing.append(f"{src} (archive unreadable: {e})")
                    continue
                for member, blob in members:
                    m = clean_rel(member)
                    if m is None:
                        missing.append(f"{src}!{member} (unsafe path, skipped)")
                        continue

                    def write_blob(dest, blob=blob):
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        open(dest, "wb").write(blob)
                    record(f"{src}!/{member}", os.path.join("_extracted", label, rel, m), sha(blob), len(blob),
                           src, write_blob)
    # duplicates: same bytes -> first copy (origin order) is the reference; variants: same file name, other bytes
    first, by_name = {}, {}
    for r in rows:
        first.setdefault(r["sha256"], r["vault_path"])
        name = re.sub(r"\.txt$", "", os.path.basename(r["original_path"].split("!/")[-1]).lower())  # note copies add .txt
        by_name.setdefault(name, set()).add(r["sha256"])
    for r in rows:
        r["duplicate_of"] = None if first[r["sha256"]] == r["vault_path"] else first[r["sha256"]]
        name = re.sub(r"\.txt$", "", os.path.basename(r["original_path"].split("!/")[-1]).lower())
        others = sorted(first[h] for h in by_name[name] if h != r["sha256"])
        r["variants"] = others  # same name elsewhere with different content (by its first copy)
    summary = {"files": len(rows), "unique_contents": len(first),
               "duplicates": sum(1 for r in rows if r["duplicate_of"]),
               "with_variants": sum(1 for r in rows if r["variants"]),
               "conflicts_written_as_variant_copies": sum(1 for r in rows if r["copy"] == "conflict"),
               "copied_now": sum(1 for r in rows if r["copy"] == "new"),
               "already_present": sum(1 for r in rows if r["copy"] == "already present"),
               "verified": sum(1 for r in rows if r["verified"]), "failed_verification":
               [r["vault_path"] for r in rows if not r["verified"]], "missing_or_skipped": missing,
               "bytes": sum(r["bytes"] for r in rows), "seconds": round(time.time() - t0, 1)}
    if not a.dry_run:
        os.makedirs(lib, exist_ok=True)
        json.dump({"contract": "obscene.magic_library_manifest.v1", "created": time.strftime("%Y-%m-%d"),
                   "rule": "copies only; originals untouched; indexes read these copies",
                   "origins": [{"folder": l, "original_root": r, "selection": s} for l, r, s in ORIGINS],
                   "summary": summary, "files": rows},
                  open(os.path.join(lib, "source_manifest.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        cats = {}
        for r in rows:
            cats[r["category"]] = cats.get(r["category"], 0) + 1
        md = ["# Magic Library", "", "Copies of the scattered magic and combat sources (originals untouched). "
              "Each folder is one origin; `_extracted/` holds the contents of archives found among them. "
              "Full record: `source_manifest.json`.", "",
              "| Folder | Original location |", "|---|---|"]
        md += [f"| {l} | `{r}` |" for l, r, _ in ORIGINS]
        md += ["", f"Files: {summary['files']} ({summary['unique_contents']} distinct contents, "
               f"{summary['duplicates']} duplicates). Verified: {summary['verified']}.", "", "| Category (from path) | Files |",
               "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(cats.items())]
        open(os.path.join(lib, "SOURCES.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(json.dumps(summary, indent=1))
    return 1 if summary["failed_verification"] else 0


if __name__ == "__main__":
    sys.exit(main())
