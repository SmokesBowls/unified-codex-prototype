#!/usr/bin/env python3
"""Sort the consolidated Magic Library into topic folders by file name and parent-folder context.

Owner directive 2026-12-17. Deterministic: no content parsing, no LLM, no merging, no ids. Reads the library's
source_manifest.json; the library itself is only read.

  unique     one copy per sha256. The copy keeps the original file name of its best source (a direct copy before an
             archive member, a plain name before a '(1)'/'(copy)' name, then manifest order); every source path is
             recorded.
  versions   different contents that would land on the same path are all kept: '<name> (version N)<ext>'.
  units      code that runs together stays together: the battletest tree keeps its own layout under '11 Battletest/',
             and an archived prototype ('engain_zw_chain_prototype.zip') is copied whole, duplicates included.
  archives   a .zip/.tar.gz whose members are all in the library is not copied (its members are).
  unsure     a name that matches no rule goes to '14 Unclassified'.

Usage:  python3 tools/magic-library/organize.py [--vault DIR] [--apply] [--report FILE]
        (without --apply nothing is written to the vault)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import unicodedata

HOME = os.path.expanduser("~")
CATS = ["01 Character Magic", "02 Elemental Magic", "03 Chains and Combinations", "04 NPC Magic", "05 Faction Magic",
        "06 Magic Trees and Progression", "07 Effects and Resources", "08 Magical Artifacts and Infrastructure",
        "09 Chapter and Narrative Magic", "10 Combat and Gameplay Design", "11 Battletest",
        "12 Research and Historical Notes", "13 Media", "14 Unclassified", "15 Common Magic",
        "16 Rune Magic — Game Two"]
# Placement is source organization only: not canonical ownership and not gameplay eligibility (owner 2026-12-17).
# Rune magic is the Game Two system (Act II flash-forward); not assigned to Geralt despite the old manifest's guess.
RUNE_MAGIC = {"blood echo", "last ember", "psionic fracture", "spark merge"}
COMMON_MAGIC = {"extra spells"}
CHARACTER_ALIASES = {"Keen": ["Keen", "Kien"]}  # owner 2026-12-17: one character, both spellings kept
CLUTTER = re.compile(r"(^|/)(\.directory|scheduled_tasks\.lock)$")
C = {c[:2]: c for c in CATS}
ARCHIVE = re.compile(r"\.(zip|tar\.gz|tgz|tar)$", re.I)
MEDIA = re.compile(r"\.(wav|mp3|ogg|flac|png|jpe?g|gif|mp4)$", re.I)
WHOLE_UNITS = ("engain_zw_chain_prototype.zip",)  # archived prototypes kept runnable: copied whole
# characters by name in the normalized file name; checked in this order
CHARACTERS = [("Tran + Keen", r"\btran and keen\b"), ("Tran", r"\btran(s)?\b|\btranmagic\b"),
              ("Keen", r"\bkeen\b|\bkeenmagic\b|\bkeen easter egg\b|\bkien\b"),
              ("Thang", r"\bthang\b"), ("Rongtai", r"\brongtai\b"), ("Vien", r"\bvien\b"), ("Isla", r"\bisla\b"),
              ("Vale", r"\bvale\b"), ("Rest of the Cast", r"\bthe rest of the cast\b")]
RULES = [  # (category, regex on 'parent folders/normalized name'), first match wins
    ("04", r"hall of magic|magic society|magical society|faelan|kaela|seraphine|thaddeus"),
    ("05", r"faction|celestial veil|veilbreaker|wardens of the eclipse|graviton|magic sect"),
    ("03", r"chain|combination|reaction"),
    ("06", r"magic tree"),
    ("07", r"effect"),
    ("08", r"artifact|rune|infrastructure|vrill"),
    ("09", r"chapter|ch 3 magic|intro magic log|codex triggers|in game narrative"),
    ("02", r"element|(^|/)(fire|water|earth|lightning|shadow|ice|moon|spirit)$|gptelements"),
    ("10", r"combat|battle|mechanic|magic sheet|restrictive rule|claude magic|gpt magic"),
]


def norm(name: str) -> str:
    """Grouping key only: lower case, no accents, no copy suffixes, '_' as space, '.py.txt' -> '.py', no extension."""
    s = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower().replace("’", "'")
    s = re.sub(r"\.(py|md|json|gd|zw|tscn|godot)\.txt$", r".\1", s)
    s = re.sub(r"\.(txt|md|docx)$", "", s)
    s = re.sub(r"\s*\((\d+|copy)\)\s*", " ", s)
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip()


def copy_suffix(name: str) -> bool:
    return bool(re.search(r"\((\d+|copy)\)", name))


def where(row: dict) -> tuple[str, str]:
    """(category folder, path inside it) for a manifest row, from its library path and original file name."""
    vp = row["vault_path"].split("/", 1)[1]                     # drop 'Magic Library/'
    parts = vp.split("/")
    extracted = parts[0] == "_extracted"
    origin = parts[1] if extracted else parts[0]
    rel = "/".join(parts[2:] if extracted else parts[1:])
    name = os.path.basename(rel)
    for unit in WHOLE_UNITS:
        if f"{unit}/" in rel:
            return C["11"], f"{unit.removesuffix('.zip')}/{rel.split(unit + '/', 1)[1]}"
    if "drive-download-20261020T070630Z-1-001/" in rel:          # the 49 battletest sources: sorted by name below
        pass
    elif origin in ("battletest", "note magic (txt copies)"):
        r = re.sub(r"\.txt$", "", rel) if origin.startswith("note") and re.search(r"\.\w+\.txt$", rel) else rel
        return C["11"], ("_older copies/" + origin + "/" if extracted else "") + r
    elif extracted and "/magic/" in "/" + rel and "magic_system_before" in rel:
        arc = next(x for x in rel.split("/") if "magic_system_before" in x)
        return C["11"], f"_older copies/{arc.removesuffix('.tar.gz')}/" + rel.split("/magic/", 1)[1]
    if MEDIA.search(name):
        return C["13"], name
    if origin == "EngAIn-Gameplay-Design":
        return C["10"], f"{origin}/{name}"
    if origin == "unclelore wiki":
        return C["12"], f"unclelore wiki/{rel}"
    if origin == "Downloads" or name.lower().endswith(".pdf"):
        return C["12"], name
    key = norm(name)
    if key in RUNE_MAGIC:
        return C["16"], name
    if key in COMMON_MAGIC:
        return C["15"], name
    for who, pat in CHARACTERS:
        if re.search(pat, key):
            return C["01"], f"{who}/{name}"
    context = "/".join(norm(p) for p in rel.split("/")[:-1]) + "/" + key
    for cat, pat in RULES:
        if re.search(pat, context):
            sub = ""
            if cat == "05":
                m = re.search(r"celestial veil|veilbreakers|wardens of the eclipse", context)
                sub = (m.group(0).title() + "/") if m and "npc" in key else ""
            return C[cat], sub + name
    return C["14"], name


def plan(manifest: dict, vault: str | None = None) -> dict:
    """vault: when given, whitespace-only files are left out as empty (needs to read them)."""
    rows, excluded = [], []
    for r in manifest["files"]:
        empty = vault and r["bytes"] < 64 and not open(os.path.join(vault, r["vault_path"]), "rb").read().strip()
        if CLUTTER.search(r["vault_path"]) or empty:
            excluded.append({"vault_path": r["vault_path"], "why": "empty" if empty else "clutter"})
        else:
            rows.append(r)
    members_of = {}
    for r in rows:
        if r["archive_of_origin"]:
            members_of.setdefault(r["archive_of_origin"], []).append(r)
    have = {r["sha256"] for r in rows if not ARCHIVE.search(r["vault_path"])}
    # an archive is redundant when every member is in the library; its other copies (same bytes, e.g. a '.zip.txt'
    # copy or one nested in another archive) are then redundant too
    redundant = {r["sha256"] for r in rows if ARCHIVE.search(r["vault_path"])
                 and members_of.get(r["original_path"]) and all(m["sha256"] in have
                                                                for m in members_of[r["original_path"]])}
    by_hash, skipped_archives = {}, []
    for r in rows:
        if r["sha256"] in redundant:
            skipped_archives.append(r["vault_path"])
            continue
        by_hash.setdefault(r["sha256"], []).append(r)
    items = []
    for h, rs in by_hash.items():
        rank = sorted(rs, key=lambda r: (bool(r["archive_of_origin"]), copy_suffix(os.path.basename(r["vault_path"])),
                                         rows.index(r)))
        cat, path = where(rank[0])
        if cat == C["14"]:  # another copy's folders may say what it is (e.g. 'codex triggers/magic/')
            for r in rank[1:]:
                c2, p2 = where(r)
                if c2 != C["14"] and not c2 == C["11"]:
                    cat, path = c2, p2
                    break
        items.append({"sha256": h, "category": cat, "path": path, "from": rank[0]["vault_path"],
                      "sources": [r["original_path"] for r in rank], "library_copies": [r["vault_path"] for r in rank]})
        for r in rs:  # whole units: every member keeps its place even if its content is elsewhere too
            if r is not rank[0] and any(f"{u}/" in r["vault_path"] for u in WHOLE_UNITS):
                c2, p2 = where(r)
                items.append({"sha256": h, "category": c2, "path": p2, "from": r["vault_path"],
                              "sources": [r["original_path"]], "library_copies": [r["vault_path"]],
                              "unit_copy": True})
    taken, versions = {}, []
    for it in sorted(items, key=lambda i: (i["category"], i["path"], i["from"])):
        dest = f"{it['category']}/{it['path']}"
        if dest in taken and taken[dest] != it["sha256"]:
            stem, ext = re.match(r"^(.*?)((?:\.tar)?\.[^./]*)?$", dest).groups()
            n = 2
            while f"{stem} (version {n}){ext or ''}" in taken:
                n += 1
            versions.append({"name": dest, "version": f"{stem} (version {n}){ext or ''}"})
            dest = f"{stem} (version {n}){ext or ''}"
        taken[dest] = it["sha256"]
        it["dest"] = dest
    return {"items": items, "skipped_archives": skipped_archives, "versions": versions, "excluded": excluded,
            "character_aliases": CHARACTER_ALIASES,
            "counts": {"library_files": len(rows) + len(excluded), "excluded_clutter_or_empty": len(excluded), "unique_contents": len(by_hash), "files_to_write": len(items),
                       "unit_duplicates_kept": sum(1 for i in items if i.get("unit_copy")),
                       "duplicates_not_copied": len(rows) - len(skipped_archives) - len(by_hash),
                       "per_category": {c: sum(1 for i in items if i["category"] == c) for c in CATS},
                       "archive_containers_not_copied": len(skipped_archives), "versions_kept": len(versions),
                       "unclassified": sum(1 for i in items if i["category"] == C["14"])}}


def report_md(p: dict) -> str:
    out = ["# Magic Library Organized: dry run", "", "| | |", "|---|---|"]
    out += [f"| {k.replace('_', ' ')} | {v} |" for k, v in p["counts"].items() if k != "per_category"]
    out += ["", "Placement organizes sources only: it is not canonical ownership or gameplay eligibility. "
            "Keen folder spellings: Keen, Kien. 16 Rune Magic is the Game Two system (Act II flash-forward), "
            "not assigned to any character."]
    for cat in CATS:
        its = sorted((i for i in p["items"] if i["category"] == cat), key=lambda i: i["dest"])
        out += ["", f"## {cat} ({len(its)})", ""]
        out += [f"- `{i['dest'].split('/', 1)[1]}`" + (f"  ← {len(i['sources'])} sources" if len(i["sources"]) > 1 else "")
                + ("  (unit copy)" if i.get("unit_copy") else "") for i in its]
    out += ["", "## Versions kept (same name, different content)", ""]
    out += [f"- `{v['version']}` (beside `{v['name']}`)" for v in p["versions"]] or ["- none"]
    out += ["", "## Archive containers not copied (members are in the library)", ""]
    out += [f"- `{a}`" for a in p["skipped_archives"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", default=f"{HOME}/Downloads/obsidianburdenNov25")
    ap.add_argument("--apply", action="store_true", help="write the organized folder (default: dry run)")
    ap.add_argument("--report", help="where to write the dry-run report (.md; a .json is written beside it)")
    a = ap.parse_args(argv)
    lib = os.path.join(a.vault, "Magic Library")
    out = os.path.join(a.vault, "Magic Library Organized")
    p = plan(json.load(open(os.path.join(lib, "source_manifest.json"), encoding="utf-8")), a.vault)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(report_md(p))
        json.dump(p, open(re.sub(r"\.md$", "", a.report) + ".json", "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
    if a.apply:
        import hashlib
        for it in p["items"]:
            dest = os.path.join(out, it["dest"])
            src = os.path.join(a.vault, it["from"])
            if os.path.exists(dest):
                if hashlib.sha256(open(dest, "rb").read()).hexdigest() != it["sha256"]:
                    print(f"exists with other content, left alone: {dest}", file=sys.stderr)
                    return 1
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(src, dest)
            if hashlib.sha256(open(dest, "rb").read()).hexdigest() != it["sha256"]:
                print(f"verification failed: {dest}", file=sys.stderr)
                return 1
        json.dump({"contract": "obscene.magic_library_organized.v1", "built_from": "Magic Library/source_manifest.json",
                   "rule": "one copy per sha256; filename rules only; no parsing, merging or ids", **p},
                  open(os.path.join(out, "organized_manifest.json"), "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
        open(os.path.join(out, "ORGANIZED.md"), "w", encoding="utf-8").write(report_md(p).replace(": dry run", ""))
    print(json.dumps(p["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
