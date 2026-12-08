"""Workflow test: Obsidian property assignment -> Codex compile -> JSON export -> Godot texture binding.

For each variant, a COPY of codex_vault gets Geralt's sprite-role properties edited exactly as Obsidian stores
them (YAML frontmatter), is compiled by the Codex compiler, and the export is handed to the headless Godot runner
tests/codex_binding/run_codex_binding_red.gd in the godot-dream worktree. The real vault is never modified here.

Usage: python3 integration/godot_dream/run_binding_workflow.py [--godot-project DIR] [--godot BIN]
Exit code: 0 only if every compile expectation holds AND the Godot runner reports no failures.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from codex.compile import compile_vault  # noqa: E402
from codex.notes import split_frontmatter  # noqa: E402

VAULT = os.path.join(ROOT, "codex_vault")
GERALT = "Characters/Geralt.md"
PACK = "godot-dream"
SPRITES = "core/assets/proof_sprites/player"


def roles(idle, run, jump):
    ref = lambda f: None if f is None else f"{PACK}:{SPRITES}/{f}"
    return {"asset_sprite_idle": ref(idle), "asset_sprite_run": ref(run), "asset_sprite_jump": ref(jump),
            "asset_sprite_idle_basis": "design", "asset_sprite_run_basis": "design", "asset_sprite_jump_basis": "design",
            "asset_assignment_status": "temporary_test_asset"}


# name -> (property edits, register asset pack at compile time?, expected compile validation ok)
VARIANTS = {
    "set1": (roles("stand.png", "run.png", "jump.png"), True, True),
    "set2": (roles("stand2.png", "run2.png", "jump2.png"), True, True),
    "unassigned": (roles(None, None, None), True, True),   # explicitly cleared: the real vault may assign sprites
    # pack not registered -> Codex can only warn, so the bad reference reaches Godot, which must refuse it
    "invalid": (roles("stand2.png", "missing_run.png", "jump2.png"), False, True),
    # pack registered -> Codex itself rejects the missing file; Godot must refuse the whole export
    "rejected": (roles("stand2.png", "missing_run.png", "jump2.png"), True, False),
}


def edit_properties(note_path: str, edits: dict) -> None:
    text = open(note_path, encoding="utf-8").read()
    props, body = split_frontmatter(text)
    props.update(edits)
    fm = yaml.safe_dump(props, sort_keys=False, allow_unicode=True, width=10000)
    with open(note_path, "w", encoding="utf-8") as fh:
        fh.write(f"---\n{fm}---\n{body}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--godot-project", default="/mnt/data-drive/Ob-Scene-EngAIn/godot-dream-codex-binding")
    ap.add_argument("--godot", default="godot")
    a = ap.parse_args()
    out_dir = os.path.join(ROOT, "out", "workflow")
    os.makedirs(out_dir, exist_ok=True)
    failures, exports = [], {}
    with tempfile.TemporaryDirectory(prefix="codex_workflow_") as tmp:
        for name, (edits, register, expect_ok) in VARIANTS.items():
            v = os.path.join(tmp, name)
            shutil.copytree(VAULT, v)
            if edits:
                edit_properties(os.path.join(v, GERALT), edits)
            packs = {PACK: a.godot_project} if register else {}
            out = compile_vault(v, None, packs)
            path = os.path.join(out_dir, f"codex_export_{name}.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(out, fh, indent=1, ensure_ascii=False, sort_keys=True)
            ok = out["validation"]["ok"]
            note = [e for e in out["validation"]["errors"] + out["validation"]["warnings"] if "asset" in e and "unassigned" not in e]
            print(f"compile {name:10s} ok={ok!s:5s} (expected {expect_ok})  {note[:1]}")
            if ok != expect_ok:
                failures.append(f"compile {name}: ok={ok}, expected {expect_ok}")
            exports[name] = path
    cmd = [a.godot, "--headless", "--path", a.godot_project, "-s", "res://tests/codex_binding/run_codex_binding_red.gd", "--"] + \
          [f"--export-{n}={p}" for n, p in exports.items()]
    print("$ " + " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    lines = [l for l in r.stdout.splitlines() if l.startswith(("PASS", "FAIL", "[BLOCKED]", "===", "BLOCKED"))]
    print("\n".join(lines))
    if r.returncode != 0:
        failures.append(f"godot runner exit {r.returncode}")
    print("WORKFLOW:", "OK" if not failures else f"FAILED {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
