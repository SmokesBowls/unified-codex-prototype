"""Codex prototype CLI (no Obsidian required).

  python3 -m codex compile  <vault> [--manuscript-root DIR] [--out FILE]   validate + machine-readable JSON
  python3 -m codex validate <vault> [--manuscript-root DIR]                 validation report only
  python3 -m codex legacy   <file.md> [...]                                 read historical @tag entries
Exit code 1 when validation fails.
"""
import argparse
import json
import os
import sys

from .compile import compile_vault
from .legacy import read_legacy


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="codex")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("compile", "validate"):
        p = sub.add_parser(name)
        p.add_argument("vault")
        p.add_argument("--manuscript-root")
        p.add_argument("--asset-pack", action="append", default=[], metavar="NAME=DIR",
                       help="register an asset pack so assigned asset references can be verified")
        if name == "compile":
            p.add_argument("--out")
    p = sub.add_parser("legacy")
    p.add_argument("files", nargs="+")
    a = ap.parse_args(argv)

    if a.cmd == "legacy":
        recs = [r for f in a.files for r in read_legacy(open(f, encoding="utf-8").read(), f)]
        json.dump(recs, sys.stdout, indent=1, ensure_ascii=False); print()
        return 0
    packs = {}
    for spec in a.asset_pack:
        name, sep, d = spec.partition("=")
        if not sep or not name or not os.path.isdir(d):
            raise SystemExit(f"--asset-pack expects NAME=DIR with an existing DIR: {spec!r}")
        packs[name] = os.path.abspath(d)
    out = compile_vault(a.vault, a.manuscript_root, packs)
    v = out["validation"]
    if a.cmd == "compile" and a.out:
        if not a.out.endswith(".json"):
            raise SystemExit("--out must be a .json file")
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1, ensure_ascii=False, sort_keys=True)
    print(json.dumps({"ok": v["ok"], "counts": out["counts"], "errors": len(v["errors"]),
                      "warnings": len(v["warnings"]), "evidence_status": v["evidence_status"],
                      "manuscript": out["manuscript"], "content_sha256": out["content_sha256"]}, indent=1))
    for e in v["errors"][:40]:
        print("ERROR", e)
    for w in v["warnings"][:15]:
        print("WARN ", w)
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
