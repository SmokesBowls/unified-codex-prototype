"""Codex prototype CLI (no Obsidian required).

  python3 -m codex compile  <vault> [--manuscript-root DIR] [--asset-pack NAME=DIR] [--temporary-asset-pack NAME=DIR]
                            [--out FILE]   validate + machine-readable JSON
  python3 -m codex validate <vault> [--manuscript-root DIR]                 validation report only
  python3 -m codex scenes   <vault> [compile options] --player REF --kit RES_DIR --out-dir DIR
                                                                            EngAIn scene docs + asset pack (codex/scenes.py)
  python3 -m codex construct <vault> --record REF --manuscript-root DIR --engain-root DIR --trixel-root DIR
                            [--asset-pack NAME=DIR] [--temporary-asset-pack NAME=DIR] [--player REF] [--worldfield-dir DIR [--replace]]              compile a spatial block (codex/construct.py)
  python3 -m codex legacy   <file.md> [...]                                 read historical @tag entries
Exit code 1 when validation fails.
"""
import argparse
import json
import os
import sys

from .compile import compile_vault
from .legacy import read_legacy
from .scenes import emit_scenes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="codex")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("compile", "validate", "scenes"):
        p = sub.add_parser(name)
        p.add_argument("vault")
        p.add_argument("--manuscript-root")
        p.add_argument("--asset-pack", action="append", default=[], metavar="NAME=DIR",
                       help="register an asset pack so assigned asset references can be verified")
        p.add_argument("--temporary-asset-pack", action="append", default=[], metavar="NAME=DIR",
                       help="register an asset pack whose assets are stand-ins; every use is marked temporary")
        if name == "compile":
            p.add_argument("--out")
        if name == "scenes":
            p.add_argument("--player", required=True, help="character record_ref the player controls")
            p.add_argument("--kit", required=True, help="host res:// folder holding codex_piece.tscn and codex_player.tscn")
            p.add_argument("--out-dir", required=True)
            p.add_argument("--cast", action="append", default=[], metavar="CAST_JSON",
                           help="a chapter run's cast.json: adds a cast scene with one capsule per character")
            p.add_argument("--cast-ground-from", metavar="ENV_RECORD_REF",
                           help="environment whose ground structure the cast scenes copy as their floor")
            p.add_argument("--discovery-dir", metavar="DIR",
                           help="embed <scene_id>.discovery.json packets (tools/experiments/scene_discovery.py)")
    p = sub.add_parser("construct")
    p.add_argument("vault")
    p.add_argument("--record", required=True, help="environment record_ref, e.g. 'proposed.loc.compound_1#environment'")
    for root in ("--manuscript-root", "--engain-root", "--trixel-root"):
        p.add_argument(root, required=True)
    p.add_argument("--worldfield-dir", help="write authored/<field>.json and scenes/<scene>.json here (EngAIn tier2/worldfield)")
    p.add_argument("--replace", action="store_true", help="overwrite files that differ from this compile")
    p.add_argument("--asset-pack", action="append", default=[], metavar="NAME=DIR",
                   help="asset packs, so kit sprites without a pixel region are measured (as for codex scenes)")
    p.add_argument("--temporary-asset-pack", action="append", default=[], metavar="NAME=DIR")
    p.add_argument("--library-asset-pack", metavar="DIR",
                   help="an engain.assets_manifest.v1 pack (the codex scenes output); also write scenes/engain.manifest.json "
                        "selecting this scene_index.json and that pack, so a game can load this build")
    p.add_argument("--player", metavar="CHARACTER_REF",
                   help="stand this character at the first entrance (its art: the codex scenes emit for the same --player)")
    p = sub.add_parser("legacy")
    p.add_argument("files", nargs="+")
    a = ap.parse_args(argv)

    if a.cmd == "legacy":
        recs = [r for f in a.files for r in read_legacy(open(f, encoding="utf-8").read(), f)]
        json.dump(recs, sys.stdout, indent=1, ensure_ascii=False); print()
        return 0
    packs, temporary = {}, set()
    for spec in a.temporary_asset_pack:
        temporary.add(spec.partition("=")[0])
    for spec in a.asset_pack + a.temporary_asset_pack:
        name, sep, d = spec.partition("=")
        if not sep or not name or not os.path.isdir(d):
            raise SystemExit(f"--asset-pack expects NAME=DIR with an existing DIR: {spec!r}")
        if name in packs:
            raise SystemExit(f"asset pack {name!r} registered twice")
        packs[name] = os.path.abspath(d)
    if a.cmd == "construct":
        from .construct import ConstructionError, construct
        try:
            res = construct(a.vault, a.record, manuscript_root=a.manuscript_root, engain_root=a.engain_root,
                            trixel_root=a.trixel_root, worldfield_dir=a.worldfield_dir, replace=a.replace,
                            asset_packs=packs, player=a.player, library_pack=a.library_asset_pack)
        except ConstructionError as e:
            print(json.dumps({"ok": False, "errors": [str(e)]}, indent=1, ensure_ascii=False))
            return 1
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 0 if res["ok"] else 1
    out = compile_vault(a.vault, a.manuscript_root, packs, temporary)
    v = out["validation"]
    if a.cmd == "scenes":
        if not v["ok"]:
            print("\n".join("ERROR " + e for e in v["errors"][:40]))
            return 1
        casts = [json.load(open(f, encoding="utf-8")) for f in a.cast]
        res = emit_scenes(out, a.player, a.kit.rstrip("/"), a.out_dir, casts, a.cast_ground_from,
                          a.discovery_dir)
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 0 if res["ok"] else 1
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
