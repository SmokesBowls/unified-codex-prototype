"""codex.environment_spatial.v1: validation of an environment record's `spatial:` block.

Shared by tools/environment-spatial/check_spatial.py (the CLI) and codex/construct.py (the construction compiler,
which refuses to compile a block that does not pass). Contract: tools/environment-spatial/README.md.
"""
from __future__ import annotations

import glob
import json
import os
import sys

from .evidence import Manuscript, parse

CONTRACT = "codex.environment_spatial.v1"
CONSTRUCTION = {"terrain_field", "enclosed", "open_void"}
SURFACE_CLASSES = {"sand", "rock", "ice", "stone", "obsidian", "metal", "mist"}
REGION_FORMS = {"flat", "mound", "depression", "ridge", "plateau", "chasm"}
SURFACE_KINDS = {"floor", "platform", "terrace", "stairs", "ramp", "causeway"}
SUPPORT = {"ground", "span", "floating"}
VOLUME_KINDS = {"enclosure", "wall", "void"}
ANCHORS = {"bottom_center", "center"}
PLACEMENT_MODES = {"upright", "surface_aligned", "embedded", "fixed"}
PRESENTATION = {"billboard", "mesh"}
PRESENTATION_FIT = {"uniform", "stretch"}   # uniform (default) keeps the artwork's proportions; stretch is explicit
COLLISION = {"box", "cylinder", "none"}
# A door leaf: an object fitted into an entrance, with how it hangs. GodotSim's own terms (tier2/godotsim/doors.py), which
# runs the door; the record only says what it is.
OPENING_KEYS = {"mode", "in_opening", "clearance_m"}
DOOR_HINGE = {"left", "right"}
DOOR_SWING = {"front", "back", "both"}
DOOR_STATE = {"closed", "open"}
DOOR_KEYS = {"hinge", "swing", "frame_m", "state"}
ENTRANCE_KINDS = {"archway", "door", "gate", "fold", "opening"}
FIT = {"exact", "substitute", "missing"}
# Topologist PGT_ARTIFACT_v0.1: RCC-8 QSLINK + OLINK, plus the two links construction needs.
RELATIONS = {"DC", "EC", "PO", "EQ", "TPP", "TPPI", "NTPP", "NTPPI",
             "beside", "behind", "inFront", "above", "below", "left", "right", "near",
             "connected", "on"}
# Trixel's builders (trixel.construction.v1) check built geometry against these; the record holds them, as data.
LIMIT_KEYS = {"wall_thickness_m", "max_walk_slope_deg", "max_riser_m", "min_tread_m", "joint_tolerance_m"}
CONSUMERS = {"worldfield", "topologist", "cartographer", "trixel", "godotsim", "assets", "codex"}


def _num(v, positive=False):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and (v > 0 if positive else True)


def load_consumers(engain_root: str, trixel_root: str) -> dict:
    """Read the consuming repos' own vocabularies (read-only; no bytecode written into EngAIn)."""
    bases = json.load(open(os.path.join(engain_root, "tier2", "worldfield", "measurement_bases.json")))["bases"]
    sys.path.insert(0, engain_root)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        from tier2.worldfield.terrain_thresholds import TERRAIN_PROFILES
    finally:
        sys.path.remove(engain_root)
        sys.dont_write_bytecode = saved
    recipes = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(trixel_root, "recipes", "terrain", "*.json"))}
    if not recipes:
        raise RuntimeError(f"no Trixel terrain recipes under {trixel_root}/recipes/terrain")
    return {"bases": set(bases), "profiles": set(TERRAIN_PROFILES), "recipes": recipes}


def check_block(sp: dict, kit: dict, env_ids: set, ms: Manuscript, consumers: dict) -> list[str]:
    """Return the problems in one record's spatial block (empty list = passes)."""
    errs: list[str] = []
    E = errs.append
    if not isinstance(sp, dict) or sp.get("contract") != CONTRACT:
        return [f"contract must be {CONTRACT}"]
    if sp.get("status") not in ("proposed", "accepted"):
        E("status must be proposed or accepted")

    mb = sp.get("measurement_basis") or {}
    if mb.get("basis_id") not in consumers["bases"]:
        E(f"measurement_basis.basis_id {mb.get('basis_id')!r} not in WorldField measurement_bases.json")
    if mb.get("basis_status") not in ("provisional", "evidence"):
        E("measurement_basis.basis_status must be provisional or evidence")
    b = sp.get("bounds_m") or {}
    if not all(_num(b.get(k), True) for k in ("width", "depth", "height")):
        E("bounds_m needs positive width, depth, height")
        return errs
    hw, hd, top = b["width"] / 2, b["depth"] / 2, b["height"]

    def inside(at, label, needs_y=True):
        n = 3 if needs_y else 2
        if not (isinstance(at, list) and len(at) == n and all(_num(v) for v in at)):
            E(f"{label}: position must be {n} numbers")
            return
        x, z = at[0], at[-1]
        if abs(x) > hw or abs(z) > hd:
            E(f"{label}: position {at} outside bounds")
        if needs_y and not (-top <= at[1] <= top):
            E(f"{label}: height {at[1]} outside ±{top}")

    chapter_files = set()

    def claim(item, label):
        basis = item.get("basis")
        if basis not in ("world_fact", "design"):
            E(f"{label}: basis must be world_fact or design")
        refs = item.get("evidence") or []
        if basis == "world_fact" and not refs:
            E(f"{label}: world_fact without evidence")
        if basis == "world_fact" and not item.get("says"):
            E(f"{label}: world_fact needs 'says' (what the text states)")
        for r in refs:
            st, detail = ms.verify(r)
            if st != "ok":
                E(f"{label}: evidence {st}: {r} ({detail})")
            else:
                chapter_files.add(parse(r).path)

    materials = sp.get("materials") or {}
    for cls, m in materials.items():
        if cls not in SURFACE_CLASSES:
            E(f"materials.{cls}: unknown surface class")
        if m.get("fit") not in FIT:
            E(f"materials.{cls}.fit must be one of {sorted(FIT)}")
        if m.get("fit") == "missing":
            if m.get("recipe") is not None or not m.get("needed"):
                E(f"materials.{cls}: a missing recipe has recipe null and says what is needed")
        elif m.get("recipe") not in consumers["recipes"]:
            E(f"materials.{cls}.recipe {m.get('recipe')!r} is not a Trixel terrain recipe")

    def surface_ok(cls, label):
        if cls not in SURFACE_CLASSES:
            E(f"{label}: surface {cls!r} not in {sorted(SURFACE_CLASSES)}")
        elif cls not in materials:
            E(f"{label}: surface {cls!r} has no materials entry")

    ids: dict[str, str] = {}

    def register(item, section):
        i = item.get("id")
        if not isinstance(i, str) or not i:
            E(f"{section}: every entry needs an id")
            return None
        if i in ids:
            E(f"{section}.{i}: id already used in {ids[i]}")
        ids[i] = section
        return i

    limits = sp.get("construction_limits")
    if limits is not None and not (isinstance(limits, dict) and set(limits) == LIMIT_KEYS
                                   and all(_num(limits[k], True) for k in LIMIT_KEYS)):
        E(f"construction_limits must hold exactly {sorted(LIMIT_KEYS)}, each a positive number")
    if limits is None and (sp.get("surfaces") or sp.get("volumes")):
        E("construction_limits are required to build surfaces or volumes (no limits are assumed)")

    construction = sp.get("construction")
    if construction not in CONSTRUCTION:
        E(f"construction must be one of {sorted(CONSTRUCTION)}")
    terrain = sp.get("terrain")
    if (construction == "terrain_field") != isinstance(terrain, dict):
        E("terrain is required exactly when construction is terrain_field")
    if isinstance(terrain, dict):
        if terrain.get("profile") not in consumers["profiles"]:
            E(f"terrain.profile {terrain.get('profile')!r} is not a WorldField terrain profile")
        for r in terrain.get("regions") or []:
            i = register(r, "terrain.regions")
            L = f"terrain.regions.{i}"
            if r.get("form") not in REGION_FORMS:
                E(f"{L}: form must be one of {sorted(REGION_FORMS)}")
            inside(r.get("center"), L, needs_y=False)
            if not _num(r.get("radius_m"), True) or not _num(r.get("height_m")):
                E(f"{L}: needs radius_m > 0 and height_m")
            if not (_num(r.get("roughness")) and 0 <= r["roughness"] <= 1):
                E(f"{L}: roughness must be 0..1")
            surface_ok(r.get("surface"), L)
            claim(r, L)

    for s in sp.get("surfaces") or []:
        i = register(s, "surfaces")
        L = f"surfaces.{i}"
        k = s.get("kind")
        if k not in SURFACE_KINDS:
            E(f"{L}: kind must be one of {sorted(SURFACE_KINDS)}")
        inside(s.get("at"), L)
        sz = s.get("size_m") or {}
        if not all(_num(sz.get(d), True) for d in ("width", "depth", "thickness")):
            E(f"{L}: size_m needs positive width, depth, thickness")
        if not _num(s.get("rotation_y_deg")):
            E(f"{L}: rotation_y_deg required")
        if s.get("support") not in SUPPORT:
            E(f"{L}: support must be one of {sorted(SUPPORT)}")
        if k in ("stairs", "ramp", "causeway") and not _num(s.get("rise_m")):
            E(f"{L}: {k} needs rise_m (negative = descends along +depth)")
        if k == "stairs" and not (isinstance(s.get("steps"), int) and s["steps"] >= 1):
            E(f"{L}: stairs need a whole number of steps")
        surface_ok(s.get("surface"), L)
        claim(s, L)

    for v in sp.get("volumes") or []:
        i = register(v, "volumes")
        L = f"volumes.{i}"
        if v.get("kind") not in VOLUME_KINDS:
            E(f"{L}: kind must be one of {sorted(VOLUME_KINDS)}")
        inside(v.get("at"), L)
        sz = v.get("size_m") or {}
        if not all(_num(sz.get(d), True) for d in ("width", "depth", "height")):
            E(f"{L}: size_m needs positive width, depth, height")
        if v.get("kind") != "void":
            surface_ok(v.get("surface"), L)
        claim(v, L)

    kit_structures = {s.get("id") for s in kit.get("structures") or []}
    for o in sp.get("objects") or []:
        i = register(o, "objects")
        L = f"objects.{i}"
        if o.get("kit_structure") is not None and o["kit_structure"] not in kit_structures:
            E(f"{L}: kit_structure {o['kit_structure']!r} is not in this record's structures")
        d = o.get("dimensions_m") or {}
        if not all(_num(d.get(k), True) for k in ("width", "height", "depth")):
            E(f"{L}: dimensions_m needs positive width, height, depth")
        if o.get("anchor") not in ANCHORS:
            E(f"{L}: anchor must be one of {sorted(ANCHORS)}")
        p = o.get("placement") or {}
        fitted = p.get("in_opening") is not None
        if fitted:
            if set(p) != OPENING_KEYS or p["mode"] != "fixed" or o.get("anchor") != "bottom_center" or "position_xz" in o:
                E(f"{L}: a part in an opening takes its place and facing from the entrance: anchor bottom_center, no "
                  f"position_xz, and placement exactly {{mode: fixed, in_opening: <entrance id>, clearance_m: 0}}")
        else:
            inside(o.get("position_xz"), L, needs_y=False)
        if p.get("mode") not in PLACEMENT_MODES:
            E(f"{L}: placement.mode must be one of {sorted(PLACEMENT_MODES)}")
        if not fitted and not isinstance(p.get("ground_snap"), bool):
            E(f"{L}: placement.ground_snap must be true or false")
        if fitted:
            if p.get("clearance_m") != 0:
                E(f"{L}: placement.clearance_m is 0 for a part in an opening")
        elif not _num(p.get("rotation_y_deg")) or not _num(p.get("clearance_m")) or p["clearance_m"] < 0:
            E(f"{L}: placement needs rotation_y_deg and clearance_m >= 0")
        if not fitted and not (_num(p.get("max_slope_deg")) and 0 <= p["max_slope_deg"] < 90):
            E(f"{L}: placement.max_slope_deg must be 0..90")
        on = p.get("on")
        if on is not None and ids.get(on) not in ("terrain.regions", "surfaces"):
            E(f"{L}: placement.on {on!r} is not a region or surface id")
        if p.get("on_object") is not None and (on is not None or p.get("ground_snap") is not False):
            E(f"{L}: placement.on_object rests on another object: no 'on' and ground_snap false")
        pres = o.get("presentation") or {}
        if pres.get("type") not in PRESENTATION:
            E(f"{L}: presentation.type must be one of {sorted(PRESENTATION)}")
        if pres.get("fit", "uniform") not in PRESENTATION_FIT:
            E(f"{L}: presentation.fit must be one of {sorted(PRESENTATION_FIT)}")
        if pres.get("height_m") is not None and (not _num(pres["height_m"], True) or pres.get("fit", "uniform") != "uniform"):
            E(f"{L}: presentation.height_m (the drawn height) must be a positive number, and only with fit uniform")
        if (o.get("collision") or {}).get("shape") not in COLLISION:
            E(f"{L}: collision.shape must be one of {sorted(COLLISION)}")
        door = o.get("door")
        if door is not None:
            if not isinstance(door, dict) or set(door) != DOOR_KEYS or door["hinge"] not in DOOR_HINGE \
                    or door["swing"] not in DOOR_SWING or door["state"] not in DOOR_STATE:
                E(f"{L}: door must be exactly hinge {sorted(DOOR_HINGE)}, swing {sorted(DOOR_SWING)}, frame_m and "
                  f"state {sorted(DOOR_STATE)}")
            elif not _num(door["frame_m"]) or not _num(d.get("width")) or not 0 <= door["frame_m"] < d["width"] / 4:
                E(f"{L}: door.frame_m must be from 0 to less than a quarter of the leaf's width")
            if not fitted or (o.get("collision") or {}).get("shape") != "box":
                E(f"{L}: a door is fitted with placement.in_opening and has collision shape box")
        if o.get("surface") is not None:
            surface_ok(o["surface"], L)
        claim(o, L)

    kit_entrances = {e.get("id") for e in kit.get("entrances") or []}
    for e in sp.get("entrances") or []:
        i = register(e, "entrances")
        L = f"entrances.{i}"
        if e.get("kind") not in ENTRANCE_KINDS:
            E(f"{L}: kind must be one of {sorted(ENTRANCE_KINDS)}")
        inside(e.get("at"), L)
        if not (_num(e.get("width_m"), True) and _num(e.get("height_m"), True) and _num(e.get("facing_deg"))):
            E(f"{L}: needs width_m, height_m > 0 and facing_deg")
        if e.get("to") is None:
            if not e.get("to_note"):
                E(f"{L}: an entrance to no environment record says where it leads in to_note")
        elif e["to"] not in env_ids:
            E(f"{L}: to {e['to']!r} is not an environment record id")
        if e.get("kit_entrance") is not None and e["kit_entrance"] not in kit_entrances:
            E(f"{L}: kit_entrance {e['kit_entrance']!r} is not in this record's entrances")
        claim(e, L)

    filled: dict[str, str] = {}
    for o in sp.get("objects") or []:
        hole = (o.get("placement") or {}).get("in_opening")
        if hole is not None and ids.get(hole) != "entrances":
            E(f"objects.{o.get('id')}.placement.in_opening: {hole!r} is not an entrance id")
        elif hole is not None and o.get("door") is not None and filled.setdefault(hole, o.get("id")) != o.get("id"):
            E(f"objects.{o.get('id')}: {hole!r} already holds the door {filled[hole]!r}")
        under = (o.get("placement") or {}).get("on_object")
        if under is not None and (ids.get(under) != "objects" or under == o.get("id")):
            E(f"objects.{o.get('id')}.placement.on_object: {under!r} is not another object id")

    for s in sp.get("surfaces") or []:
        for end in ("from", "to"):
            if s.get(end) is not None and s[end] not in ids:
                E(f"surfaces.{s.get('id')}.{end}: {s[end]!r} is not an id in this block")

    for n, r in enumerate(sp.get("relations") or []):
        L = f"relations[{n}]"
        if r.get("relation") not in RELATIONS:
            E(f"{L}: relation {r.get('relation')!r} not in Topologist vocabulary")
        for end in ("subject", "object"):
            if r.get(end) != "self" and r.get(end) not in ids:
                E(f"{L}: {end} {r.get(end)!r} is not an id in this block (or 'self')")
        claim(r, L)

    for n, g in enumerate(sp.get("construction_gaps") or []):
        if g.get("consumer") not in CONSUMERS or not g.get("missing"):
            E(f"construction_gaps[{n}]: needs consumer in {sorted(CONSUMERS)} and missing")

    if len(chapter_files) > 1:
        E(f"evidence cites more than one manuscript file {sorted(chapter_files)}: one chapter per record")
    return errs
