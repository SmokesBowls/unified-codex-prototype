"""Codex character record -> EngAIn runtime entity, checked by GodotSim's own code.

entity_from_record() turns a compiled Codex character into the entity dict GodotSim's scene loader puts in
snapshot["entities"], using only field names the kernels/adapters already read. It invents nothing: a value
the record does not declare is left out, so the kernel's own default (or rule) applies and is reported.
Values outside a range a kernel documents are refused here, because the kernels do not check them.

This is not EngAInOS admission (governance) and writes nothing to EngAIn. Placement (pos) is not character
data: the entity starts at the origin, as the scene loader does for an entity without a position.

Usage: python3 integration/engain/codex_to_engain.py [--vault DIR] [--engain DIR] RECORD_REF_OR_TITLE
Exit code: 0 only if the record converts with no refused value and every kernel check below accepts it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True

# Codex property -> runtime entity field, for fields whose names differ. Others keep their name.
RENAME = {"title": "name", "physical_collision_radius": "radius", "stats_max_hp": "max_health",
          "stats_start_hp": "health"}
PASS = ("role", "archetype", "solid", "load_allowed", "vision_range", "vision_fov", "vision_height",
        "hearing_range", "aggression", "caution", "persistence")
# Ranges the consuming code documents: behavior3d_mr "static trait" 0.0-1.0 (persistence > 1 turns decay into
# growth), perception field of view in degrees.
RANGES = {"aggression": (0, 1), "caution": (0, 1), "persistence": (0, 1), "vision_fov": (0, 360)}
POSITIVE = ("radius", "vision_range", "hearing_range", "load_allowed", "max_health")


def entity_from_record(rec: dict) -> tuple[dict, list[str], list[str]]:
    """(entity dict, refused values, notes on engine defaults)."""
    p = rec["properties"]
    ent = {"entity_id": rec["record_ref"], "codex_record_ref": rec["record_ref"], "name": rec["title"],
           "pos": [0.0, 0.0, 0.0], "tags": ["character"]}
    for k in ("physical_collision_radius", "stats_max_hp", "stats_start_hp", *PASS):
        if p.get(k) is not None:
            ent[RENAME.get(k, k)] = p[k]
    refused, defaults = [], []
    for k, (lo, hi) in RANGES.items():
        if k in ent and not lo <= ent[k] <= hi:
            refused.append(f"{k}={ent[k]}: must be {lo}..{hi}")
    for k in POSITIVE:
        if k in ent and not ent[k] > 0:
            refused.append(f"{k}={ent[k]}: must be > 0")
    if "health" in ent and "max_health" in ent and ent["health"] > ent["max_health"]:
        refused.append(f"health={ent['health']} is above max_health={ent['max_health']}")
    if "health" in ent and "max_health" not in ent:
        defaults.append("no max_health (Vitality max): combat registers only entities with both health and max_health")
    for k in [k for k in ent if any(r.startswith(f"{k}=") for r in refused)]:
        del ent[k]
    return ent, refused, defaults


def kernel_checks(ent: dict) -> list[tuple[str, bool, str]]:
    """Run the entity through GodotSim's own builders/kernels/adapters. Returns (consumer, ok, detail)."""
    from tier2.godotsim.adapters.combat3d_adapter import Combat3DAdapter
    from tier2.godotsim.adapters.dialogue3d_integration import Dialogue3DAdapter
    from tier2.godotsim.adapters.inventory3d_integration import Inventory3DAdapter
    from tier2.godotsim.kernels import perception_mr, spatial3d_mr
    from tier2.godotsim.kernels.behavior3d_mr import BehaviorState, update_behavior_mr
    from tier2.godotsim.slice_builders import build_entity_kview_v1

    eid, out = ent["entity_id"], []
    world = {"entities": {eid: ent}}
    kv = build_entity_kview_v1(world, eid)
    out.append(("slice_builders", True, f"pos {kv.pos}, health {kv.health}/{kv.max_health}"))

    sw = spatial3d_mr._parse_world(world).entities[eid]
    out.append(("spatial3d", True, f"radius {sw.radius}, solid {sw.solid}"))

    pe = perception_mr._parse_world({"spatial3d": world}, []).entities[eid]
    out.append(("perception", True, f"vision {pe.vision_range} / {pe.vision_fov} deg / eye {pe.vision_height}, "
                                    f"hearing {pe.hearing_range}"))

    bs = BehaviorState(aggression=ent.get("aggression", 0.5), caution=ent.get("caution", 0.5),
                       persistence=ent.get("persistence", 0.5))
    nxt = update_behavior_mr(bs, {}, {}, {})
    out.append(("behavior", 0 <= nxt.alertness <= 1, f"traits {bs.aggression}/{bs.caution}/{bs.persistence}, "
                                                    f"one idle tick -> alertness {nxt.alertness:.3f}"))

    # scene_manager registers combat only when both are numbers (same rule here).
    if isinstance(ent.get("health"), (int, float)) and isinstance(ent.get("max_health"), (int, float)):
        c = Combat3DAdapter()
        c.register_entity(eid, float(ent["health"]), float(ent["max_health"]))
        out.append(("combat", c.is_alive(eid), f"health {c.get_entity_health(eid)}"))
    else:
        out.append(("combat", False, "not registered: needs both health and max_health"))

    inv = Inventory3DAdapter()
    if "load_allowed" in ent:
        inv.register_entity(eid, load_allowed=ent["load_allowed"])
    else:
        inv.register_entity(eid)
    out.append(("inventory", True, f"load_allowed {inv.state['entities'][eid]['load_allowed']}"))

    dlg = Dialogue3DAdapter()
    dlg.register_entity(eid, knowledge_flags=[])
    out.append(("dialogue", True, "registered (starting knowledge is prose; not converted to flags yet)"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--engain", default="/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn")
    a = ap.parse_args()
    sys.path[:0] = [ROOT, a.engain]
    from codex.compile import compile_vault

    out = compile_vault(a.vault)
    if not out["validation"]["ok"]:
        print("Codex compile FAILED:", *out["validation"]["errors"][:10], sep="\n  ")
        return 1
    recs = [r for r in out["records"] if a.record in (r["record_ref"], r["title"])]
    if len(recs) != 1:
        print(f"{len(recs)} records match {a.record!r}")
        return 1
    ent, refused, defaults = entity_from_record(recs[0])
    print(f"record {recs[0]['record_ref']} ({recs[0]['document_ref']['path']})")
    print("entity:", json.dumps(ent, ensure_ascii=False))
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):  # adapters print registration chatter
        checks = kernel_checks(ent)
    for name, ok, detail in checks:
        print(f"  {'OK ' if ok else 'NO '} {name:15s} {detail}")
    for r in refused:
        print(f"  REFUSED {r}")
    for d in defaults:
        print(f"  NOTE    {d}")
    accepted = not refused and all(ok for _, ok, _ in checks)
    print("ACCEPTED" if accepted else "NOT ACCEPTED")
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
