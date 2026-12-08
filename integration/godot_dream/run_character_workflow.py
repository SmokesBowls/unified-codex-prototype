"""Workflow test: one complete character profile -> Codex compile -> the reusable Godot character in two rooms.

Variants (each on a COPY of codex_vault; the real vault is never modified):
  profile  Geralt's note gets every profile channel as plain YAML frontmatter. No plugin is involved.
  plugins  the same frontmatter, plus what Sheetsmith and Windrose would add to the note: a `sheet-layout`
           property, a ```sheet block and a ```windrose-map block in the body. The compiler knows nothing
           about either plugin; this proves a note they touched compiles to the same character.
  invalid  the profile with physical_collision_radius = -1 (the Godot binding must refuse that channel).

Channel field names come from what godot-dream's working character consumes (GridActor, its capsule),
not from a schema invented ahead of evidence. Values are test design values in the copies only.

Usage: python3 integration/godot_dream/run_character_workflow.py [--godot-project DIR] [--godot BIN]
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from run_binding_workflow import GERALT, PACK, ROOT, VAULT, edit_properties  # noqa: E402
from codex.compile import compile_vault  # noqa: E402

D = "design"
# Must equal PROFILE in tests/codex_character/run_codex_character.gd.
CHANNELS = {
    "physical_collision_radius": 0.35, "physical_collision_radius_basis": D,
    "physical_collision_height": 1.8, "physical_collision_height_basis": D,
    "movement_step_distance": 0.5, "movement_step_distance_basis": D,
    "movement_move_duration": 0.25, "movement_move_duration_basis": D,
    "movement_allow_diagonal": False, "movement_allow_diagonal_basis": D,
    "movement_max_step_height": 0.6, "movement_max_step_height_basis": D,
    "actions": ["move", "jump", "carry"], "actions_basis": D,
    "runtime_scene": f"{PACK}:core/characters/codex_character.tscn", "runtime_scene_basis": D,
    "stats_max_hp": 100, "stats_max_mp": 40,  # *_basis: design is already on the note
}
PLUGIN_BODY = """
## Sheet
```sheet
HP: 100
MP: 40
```

## Where
```windrose-map
id: geralt-test-map
name: Geralt test map
type: grid
```
"""

# name -> (property edits, extra body text, expected compile validation ok)
VARIANTS = {
    "profile": (CHANNELS, "", True),
    "plugins": ({**CHANNELS, "sheet-layout": "Ob-Scene Character"}, PLUGIN_BODY, True),
    "invalid": ({**CHANNELS, "physical_collision_radius": -1}, "", True),  # the compiler is channel-agnostic
}
PLUGIN_ONLY = {"sheet-layout"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--godot-project", default="/mnt/data-drive/Ob-Scene-EngAIn/godot-dream-codex-binding")
    ap.add_argument("--godot", default="godot")
    a = ap.parse_args()
    out_dir = os.path.join(ROOT, "out", "workflow")
    os.makedirs(out_dir, exist_ok=True)
    failures, exports, records = [], {}, {}
    with tempfile.TemporaryDirectory(prefix="codex_character_") as tmp:
        for name, (edits, body, expect_ok) in VARIANTS.items():
            v = os.path.join(tmp, name)
            shutil.copytree(VAULT, v)
            note = os.path.join(v, GERALT)
            edit_properties(note, edits)
            if body:
                with open(note, "a", encoding="utf-8") as fh:
                    fh.write(body)
            out = compile_vault(v, None, {PACK: a.godot_project})
            path = os.path.join(out_dir, f"codex_export_character_{name}.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(out, fh, indent=1, ensure_ascii=False, sort_keys=True)
            ok = out["validation"]["ok"]
            print(f"compile {name:8s} ok={ok!s:5s} (expected {expect_ok})  errors={out['validation']['errors'][:2]}")
            if ok != expect_ok:
                failures.append(f"compile {name}: ok={ok}, expected {expect_ok}")
            records[name] = next(r for r in out["records"] if r["record_ref"] == "proposed.char.geralt")
            exports[name] = path

    plain = {k: v for k, v in records["profile"]["properties"].items() if k not in PLUGIN_ONLY}
    annotated = {k: v for k, v in records["plugins"]["properties"].items() if k not in PLUGIN_ONLY}
    same = plain == annotated
    print(f"plugins: compiled properties equal to the plain profile (ignoring {sorted(PLUGIN_ONLY)}): {same}")
    if not same:
        failures.append("plugin-annotated note compiled to different properties")
    print("profile channel values: " + json.dumps({k: v for k, v in CHANNELS.items() if not k.endswith("_basis")}))

    cmd = [a.godot, "--headless", "--path", a.godot_project, "-s", "res://tests/codex_character/run_codex_character.gd", "--"] + \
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
