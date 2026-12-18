"""Gameplay arena: build its EngAIn scene document from the Codex and launch the Godot arena against a runtime.

The arena is one permanent test encounter: the player character (from a Codex character profile) and the enemies in
arena_roster.json, on a flat floor in the EngAIn Godot app (engain-chapter-selector, res://arena/arena.tscn).
Godot presents and requests an attack intent (source, target, action_id); EngAIn governs, resolves the damage and
executes (gateway AP rules, Test Bench values incl. combat.* / arena.*, tick boundary);
the SheetSmith Test Bench supplies adjustable test values (testbench.py load).

Values: a value the Codex profile declares wins; anything it leaves out comes from arena_roster.json, where every
number is a TEST-ONLY PLACEHOLDER. The scene document records which one each value came from (arena.value_origins).
Nothing here writes the vault, the profile or EngAIn.

Usage (from the repo root):
  python3 integration/engain/arena.py build [--out FILE]     (default out/engain/arena/arena_scene.json)
  python3 integration/engain/arena.py run   [--runtime URL]  (build, check the runtime, open the arena window)
Common options: --vault DIR, --engain DIR, --roster FILE. Exit code 1 on any refused value or failed check.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codex_to_engain import entity_from_record  # noqa: E402

ENGAIN = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn"
GODOT_PROJECT = "/mnt/data-drive/Ob-Scene-EngAIn/devvm-projects/engain-chapter-selector"
ROSTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arena_roster.json")
OUT = os.path.join(ROOT, "out", "engain", "arena", "arena_scene.json")
# The selector's client id in EngAIn's production activation policy (SCENE_ACTIVATION_CLIENT_POLICY_V1.json).
ACTIVATOR = "engain-chapter-selector"
PLACEHOLDER = "arena_roster.json PLACEHOLDER (test only)"
# Codex profile property -> pool it fills. Health is the entity's health/max_health; others are resources.
PROFILE_POOLS = {"stats_max_hp": ("health", "max"), "stats_start_hp": ("health", "current"),
                 "stats_max_mp": ("resource.mp", "max")}


def _pools(placeholder: dict, profile: dict) -> tuple[dict, dict]:
    """(pools {pool: {current, max}}, origins {"pool.current|max": origin}) with profile values winning."""
    pools = {"health": {"current": placeholder.get("health"), "max": placeholder.get("max_health")}}
    pools.update({rid: dict(p) for rid, p in (placeholder.get("resources") or {}).items()})
    origins = {f"{pool}.{k}": PLACEHOLDER for pool, p in pools.items() for k in p}
    for prop, (pool, key) in PROFILE_POOLS.items():
        if profile.get(prop) is not None:
            pools.setdefault(pool, {})[key] = profile[prop]
            origins[f"{pool}.{key}"] = f"Codex profile {prop}"
            if key == "max" and profile.get(prop.replace("_max_", "_start_")) is None:
                pools[pool]["current"] = profile[prop]  # a declared max with no declared start starts full
                origins[f"{pool}.current"] = f"Codex profile {prop} (starts full)"
    return pools, origins


COMBAT_FIELDS = ("attributes", "abilities")  # what EngAIn's combat resolution reads; profiles don't declare them yet


def _entity(base: dict, pools: dict, side: str, placeholder: dict) -> tuple[dict, list[str]]:
    errors, ent = [], dict(base, side=side)
    for k in COMBAT_FIELDS:
        if k in placeholder:
            ent[k] = json.loads(json.dumps(placeholder[k]))
    for pool, p in pools.items():
        cur, mx = p.get("current"), p.get("max")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 for v in (cur, mx)):
            errors.append(f"{ent['entity_id']}: {pool} needs numbers current and max >= 0, got {p}")
        elif cur > mx:
            errors.append(f"{ent['entity_id']}: {pool} current {cur} is above max {mx}")
        elif pool == "health":
            ent.update(health=float(cur), max_health=float(mx))
        else:
            ent.setdefault("resources", {})[pool] = {"current": float(cur), "max": float(mx)}
    return ent, errors


def build_scene(roster: dict, player_record: dict, runtime_scene_id: str) -> tuple[dict, list[str]]:
    """The arena scene document (EngAIn activation shape plus an `arena` presentation block), and errors."""
    errors = []
    base, refused, _ = entity_from_record(player_record)
    errors += [f"{base['entity_id']}: profile value refused: {r}" for r in refused]
    for k in ("health", "max_health"):  # pools below own health; the profile's values arrive through _pools
        base.pop(k, None)
    pools, origins = _pools(roster["player"]["placeholder"], player_record["properties"])
    player, errs = _entity(base, pools, "player", roster["player"]["placeholder"])
    origins.update({k: PLACEHOLDER for k in COMBAT_FIELDS if k in roster["player"]["placeholder"]})
    errors += errs
    entities, value_origins = [player], {player["entity_id"]: origins}
    placements = {player["entity_id"]: roster["player"]["position"]}
    for spec in roster["enemies"]:
        pools, origins = _pools(spec["placeholder"], {})
        ent, errs = _entity({"entity_id": spec["entity_id"], "name": spec["name"], "tags": ["arena_enemy"]},
                            pools, "enemy", spec["placeholder"])
        origins.update({k: PLACEHOLDER for k in COMBAT_FIELDS if k in spec["placeholder"]})
        errors += errs
        entities.append(ent)
        value_origins[ent["entity_id"]] = origins
        placements[ent["entity_id"]] = spec["position"]
    ids = [e["entity_id"] for e in entities]
    if len(set(ids)) != len(ids):
        errors.append(f"entity ids are not unique: {ids}")
    for eid, pos in placements.items():
        if not (isinstance(pos, list) and len(pos) == 3 and all(isinstance(v, (int, float)) for v in pos)):
            errors.append(f"{eid}: position must be [x, y, z], got {pos!r}")
    for ent in entities:
        ent["pos"] = [float(v) for v in placements[ent["entity_id"]]]
    attack = roster["basic_attack"]
    if "damage" in attack:  # EngAIn resolves damage; a client-side amount is refused by its AP rules
        errors.append("basic_attack must not set damage: EngAIn resolves it (set the ability's power instead)")
    for ent in entities:
        if attack.get("action_id") not in (ent.get("abilities") or {}):
            errors.append(f"{ent['entity_id']}: no ability {attack.get('action_id')!r} for the arena attack")
    doc = {
        "scene_id": roster["scene_id"], "title": roster["title"],
        "=segments": [{"type": "narration", "text": "Gameplay test arena. Test-only placeholder values."}],
        "entities": entities,
        "arena": {"test_only": True, "placeholder_notice": roster["PLACEHOLDER"], "runtime_scene_id": runtime_scene_id,
                  "player": player["entity_id"], "basic_attack": attack, "placements": placements,
                  "value_origins": value_origins, "codex_record": player_record["record_ref"]},
    }
    return doc, errors


def build(vault: str, engain: str, roster_path: str) -> tuple[dict, list[str]]:
    sys.path[:0] = [ROOT, engain]
    from codex.compile import compile_vault
    from tier2.godotsim.scene_manager import canonical_scene_id

    with open(roster_path, encoding="utf-8") as fh:
        roster = json.load(fh)
    out = compile_vault(vault)
    if not out["validation"]["ok"]:
        return {}, ["Codex compile failed:", *out["validation"]["errors"][:10]]
    name = roster["player"]["codex_record"]
    recs = [r for r in out["records"] if name in (r["record_ref"], r["title"]) and r.get("category") == "character"]
    if len(recs) != 1:
        return {}, [f"{len(recs)} Codex character records match {name!r}"]
    return build_scene(roster, recs[0], canonical_scene_id(roster["scene_id"]))


def _http(url: str, data: bytes | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, {}
    except (urllib.error.URLError, OSError):
        return -1, {}


def run(doc_path: str, runtime: str, engain: str, project: str) -> int:
    start = f"cd {engain} && ENGAIN_SCENE_ACTIVATION_AUTH=1 python3 -m tier2.godotsim.sim_runtime --engionality-clock"
    if _http(runtime + "/health")[0] != 200:
        print(f"No EngAIn runtime at {runtime}. Start it with:\n  {start}")
        return 1
    # An unsigned, empty request: refused without effect. 404 means the runtime was started without the flag.
    if _http(runtime + "/scene/activate", b"{}")[0] == 404:
        print(f"The runtime at {runtime} has signed scene activation switched off, so the arena cannot start or "
              f"reset its encounter. Stop it and start it again with:\n  {start}")
        return 1
    key = os.path.join(engain, "runtime", "engain_transport", "8080_activation", f"{ACTIVATOR}.key")
    if not os.path.isfile(key):
        print(f"No activation key at {key}; is {runtime} the runtime started from {engain}?")
        return 1
    env = dict(os.environ, ENGAIN_ARENA_SCENE=doc_path, ENGAIN_RUNTIME_URL=runtime,
               ENGAIN_ACTIVATOR_CLIENT_ID=ACTIVATOR, ENGAIN_ACTIVATOR_KEY_FILE=key)
    print(f"Opening the arena ({project}); close the window to finish.")
    return subprocess.run(["godot", "--path", project, "res://arena/arena.tscn"], env=env).returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["build", "run"])
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--engain", default=ENGAIN)
    ap.add_argument("--roster", default=ROSTER)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--runtime", default="http://127.0.0.1:8080")
    ap.add_argument("--godot-project", default=GODOT_PROJECT)
    a = ap.parse_args()
    doc, errors = build(a.vault, a.engain, a.roster)
    if errors:
        print("Arena NOT built:", *errors, sep="\n  ")
        return 1
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
    print(f"Arena scene {doc['arena']['runtime_scene_id']} written to {a.out}")
    for eid, origins in doc["arena"]["value_origins"].items():
        placeholders = sorted(k for k, v in origins.items() if v == PLACEHOLDER)
        profile = sorted(k for k, v in origins.items() if v != PLACEHOLDER)
        print(f"  {eid}: profile {profile or 'none'}; PLACEHOLDER {placeholders}")
    return run(a.out, a.runtime, a.engain, a.godot_project) if a.action == "run" else 0


if __name__ == "__main__":
    raise SystemExit(main())
