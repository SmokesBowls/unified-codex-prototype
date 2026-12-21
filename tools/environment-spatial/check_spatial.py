"""Check the `spatial:` block of Codex environment records (contract codex.environment_spatial.v1).

The block is what the construction compiler (not built yet) reads to hand WorldField, Topologist, Cartographer
and Trixel their own inputs. This checker proves a record is complete and consistent enough for that:
every id resolves, every number is in range, every recipe and basis exists in the consuming repos, and every
world_fact cites a span of the record's one chapter that still matches its hash. It writes nothing.

Usage (from unified-codex-prototype/):
  python3 tools/environment-spatial/check_spatial.py codex_vault \
    --manuscript-root /home/mytruelove/Downloads/obsidianburdenNov25 \
    --engain-root /home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn \
    --trixel-root /home/mytruelove/Desktop/burdens_of_a_forgotten_past/trixel3.2d
Exit 0 when every record with a spatial block passes, 1 otherwise. Prints one JSON report.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from codex.evidence import Manuscript  # noqa: E402
from codex.notes import read_vault  # noqa: E402
from codex.spatial import CONTRACT, check_block, load_consumers  # noqa: E402,F401


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="check_spatial")
    ap.add_argument("vault")
    ap.add_argument("--manuscript-root", required=True)
    ap.add_argument("--engain-root", required=True)
    ap.add_argument("--trixel-root", required=True)
    a = ap.parse_args(argv)
    consumers = load_consumers(a.engain_root, a.trixel_root)
    envs = [n for n in read_vault(a.vault) if n.props.get("category") == "environment"]
    env_ids = {n.props.get("id") for n in envs}
    ms = Manuscript(os.path.abspath(a.manuscript_root))
    report = {"contract": CONTRACT, "records": {}}
    for n in sorted(envs, key=lambda n: n.path):
        if "spatial" not in n.props:
            continue
        errs = check_block(n.props["spatial"], n.props, env_ids, ms, consumers)
        sp = n.props["spatial"] if isinstance(n.props["spatial"], dict) else {}
        report["records"][n.path] = {"ok": not errs, "errors": errs,
                                    "gaps": [f"{g.get('consumer')}: {g.get('missing')}" for g in sp.get("construction_gaps") or []]}
    report["ok"] = all(r["ok"] for r in report["records"].values())
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
