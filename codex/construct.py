"""Construction compiler: an environment record's `spatial:` block -> the construction programs' own inputs.

Codex describes the environment; the engine builds it. This module only translates. It decides no geometry of its
own: it neither generates terrain nor holds spatial authority.
  - The block must pass codex.spatial.check_block first.
  - Terrain regions become WorldField authored strokes (worldfield_authored_sample_field.v1), WorldField's own operators.
  - The scene document declares the field as the scene's ground and as one Trixel lane B terrain slot. EngAInOS
    authorises it through scene truth and the signed field route; GodotSim simulates on the same field.
Construction is then validated with WorldField's own build: every region must come out at its declared height.

Implemented: construction 'terrain_field' (regions of form flat and mound), 'enclosed' and 'open_void'. Surfaces,
volumes and entrances go to Trixel's architectural builders (trixel.construction.v1), which answer with oriented solids
and the joints, openings and supports they checked; objects go to Trixel's placement maths on the terrain or on the
built surface their placement names. The scene document declares the terrain slot (terrain only), an `architecture`
block (Trixel's builder inputs + one entity per part) and a `placements` block; EngAInOS builds and applies them at
runtime and GodotSim collides with the exact solids. Entrances stay pending: no exits are constructed yet.
A door is an object fitted into an entrance (placement.in_opening) that carries `door`: how it hangs and starts. Its
values are copied into the scene's `doors` as they are; GodotSim owns and runs the door, nothing here does.
Every value keeps its basis: strokes say which region and basis they come from, and the source block names the
record and note hash. Numbers stay design values; evidence stays in the record.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

from . import obj_mesh
from .evidence import Manuscript
from .notes import read_vault
from .scenes import _resolve, entity_id_of, scene_id_of
from .spatial import check_block, load_consumers

COMPILER = "codex.construct.v1"
HEIGHT_TOLERANCE_M = 0.01
PLAYER_STEP_M = 1.0  # from the threshold, so the body (kit capsule radius 0.35) stands wholly on the floor
PLAYER_FLOOR_TOLERANCE_M = 0.5  # an entrance opens onto a floor at its own height
SPAWN_LIFT_M = 0.1  # the body starts just above its floor and settles under gravity, as the kit's exits place it
PATCH_CELLS = 16  # trixel.global_sample_patch.v1 cells per patch side (WorldField sample_field.PATCH_CELLS)


class ConstructionError(ValueError):
    """The record cannot be compiled as it stands; the message says why."""


def _worldfield(engain_root: str):
    """WorldField's own sample-field module from EngAIn (read-only; no bytecode written into EngAIn)."""
    sys.path.insert(0, engain_root)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        from tier2.worldfield import sample_field
    finally:
        sys.path.remove(engain_root)
        sys.dont_write_bytecode = saved
    if sample_field.PATCH_CELLS != PATCH_CELLS:
        raise ConstructionError(f"WorldField patch size {sample_field.PATCH_CELLS} != {PATCH_CELLS}")
    return sample_field


def _whole(value: float, what: str) -> int:
    if abs(value - round(value)) > 1e-9:
        raise ConstructionError(f"{what} = {value} is not a whole WorldField sample address")
    return int(round(value))


def _basis_note(item: dict) -> str:
    if item.get("basis") == "world_fact":
        lines = ",".join(e.rsplit("#", 1)[1] for e in item.get("evidence") or [])
        return f"exists per world_fact {lines}; position and height are design"
    return "design"


def compile_terrain(note, sample_field) -> tuple[dict, dict]:
    """Return (authored field document, field plan) for a terrain_field block."""
    p = note.props
    sp = p["spatial"]
    basis_id = sp["measurement_basis"]["basis_id"]
    basis = sample_field.resolve_basis(basis_id)
    cell, scale = float(basis["cell_size_m"]), float(basis["height_scale_m"])
    width, depth = float(sp["bounds_m"]["width"]), float(sp["bounds_m"]["depth"])
    patch_m = cell * PATCH_CELLS
    patches = [_whole(width / patch_m, f"bounds_m.width / {patch_m} m patch"),
               _whole(depth / patch_m, f"bounds_m.depth / {patch_m} m patch")]

    strokes, plan = [], []
    for r in sp["terrain"]["regions"]:
        rid, form, h = r["id"], r["form"], float(r["height_m"])
        x = _whole((r["center"][0] + width / 2) / cell, f"regions.{rid}.center x")
        z = _whole((r["center"][1] + depth / 2) / cell, f"regions.{rid}.center z")
        radius = _whole(r["radius_m"] / cell, f"regions.{rid}.radius_m / cell")
        entry = {"id": rid, "form": form, "sample": [x, z], "radius_samples": radius, "height_m": h,
                 "surface": r["surface"], "basis": r["basis"]}
        if form == "flat":
            if h != 0:
                raise ConstructionError(f"regions.{rid}: a flat region at {h} m needs a raised base, which WorldField's "
                                        "operators cannot hold level; only flat regions at 0 m compile")
        elif form == "mound":
            if not 0 < h <= scale:
                raise ConstructionError(f"regions.{rid}: mound height {h} m must be in (0, {scale}] "
                                        f"(the field's height scale, basis {basis_id})")
            strokes.append({"op": "add", "x": x, "z": z, "radius": radius, "strength": h / scale,
                            "note": f"region {rid} (mound, {_basis_note(r)})"})
        else:
            raise ConstructionError(f"regions.{rid}: form {form!r} has no WorldField operator mapping yet "
                                    "(compiles: flat at 0 m, mound)")
        plan.append(entry)
    if not strokes:
        raise ConstructionError("terrain has no relief: WorldField needs at least one stroke")

    field_id = "codex_" + scene_id_of(p["id"]).removeprefix("scene.codex_")
    doc = {
        "contract": sample_field.AUTHORED_CONTRACT,
        "field_id": field_id,
        "profile": sp["terrain"]["profile"],
        "measurement_basis": {"basis_id": basis_id},
        "patch_dimensions": patches,
        "chunk_size": max(256, 1 << (max(patches) * PATCH_CELLS).bit_length()),
        "strokes": strokes,
        "note": "Compiled from a Codex environment record (generated; do not hand-edit: recompile the record). "
                "Heights and positions are proposed design values unless a stroke note says world_fact.",
        "source": {"compiler": COMPILER, "contract": sp["contract"], "record_ref": p["id"], "note_path": note.path,
                   "note_sha256": note.sha256, "spatial_status": sp["status"],
                   "basis_status": sp["measurement_basis"]["basis_status"]},
    }
    return doc, {"basis": basis, "regions": plan, "origin": [-width / 2, 0.0, -depth / 2]}


def validate_field(packet: dict, plan: dict, materials: dict) -> tuple[list[str], list[dict]]:
    """Construction validation on WorldField's built field: (errors, per-region measurements)."""
    errors, measured = [], []
    samples, (sx, sz) = packet["samples"], packet["sample_dimensions"]
    scale = plan["basis"]["height_scale_m"]
    cells_x = packet["cell_dimensions"][0]

    def height(x, z):
        return samples[z * sx + x] * scale

    for r in plan["regions"]:
        (x, z), rad = r["sample"], r["radius_samples"]
        got = height(x, z)
        m = {"id": r["id"], "declared_height_m": r["height_m"], "built_height_m": round(got, 4)}
        if abs(got - r["height_m"]) > HEIGHT_TOLERANCE_M:
            errors.append(f"region {r['id']}: built {got:.3f} m at its centre, declared {r['height_m']} m "
                          "(another region reaches into it, or the field clips at its height scale)")
        if r["form"] == "flat":
            inside = [height(i, j) for j in range(max(0, z - rad), min(sz, z + rad + 1))
                      for i in range(max(0, x - rad), min(sx, x + rad + 1)) if (i - x) ** 2 + (j - z) ** 2 <= rad * rad]
            m["max_height_m"] = round(max(inside), 4)
            if max(inside) > HEIGHT_TOLERANCE_M:
                errors.append(f"region {r['id']}: flat region rises to {max(inside):.3f} m (a mound reaches into it)")
        cx, cz = min(x, cells_x - 1), min(z, packet["cell_dimensions"][1] - 1)
        built = packet["cell_recipe"][cz * cells_x + cx]
        wanted = (materials.get(r["surface"]) or {}).get("recipe")
        m.update(declared_surface=r["surface"], declared_recipe=wanted, built_recipe=built)
        if built != wanted:  # WorldField picks recipes by elevation band; a region cannot force its own
            errors.append(f"region {r['id']}: declared {r['surface']} ({wanted}) but the profile builds {built} there")
        measured.append(m)
    return errors, measured


def _trixel(trixel_root: str, module: str):
    """A module of Trixel's own maths, imported read-only from the trixel3.2d checkout."""
    sys.path.insert(0, trixel_root)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        return __import__(module, fromlist=["_"])
    finally:
        sys.path.remove(trixel_root)
        sys.dont_write_bytecode = saved


def _trixel_placement(trixel_root: str):
    """trixel.placement.v1"""
    return _trixel(trixel_root, "trixel.placement.placement_v1")


SURFACE_FIELDS = ("id", "kind", "at", "rotation_y_deg", "size_m", "support", "rise_m", "steps", "from", "to")
VOLUME_FIELDS = ("id", "kind", "at", "rotation_y_deg", "size_m")
ENTRANCE_FIELDS = ("id", "at", "facing_deg", "width_m", "height_m")


def build_architecture(note, builders, ground=None) -> dict | None:
    """Hand the record's surfaces, volumes and entrances to Trixel's builders; None when it declares none.

    The compiler passes the declared values through unchanged (the geometric fields only); Trixel builds and checks.
    """
    sp = note.props["spatial"]
    pick = lambda items, keys: [{k: i[k] for k in keys if k in i} for i in items or []]  # noqa: E731
    request = {"params": sp.get("construction_limits"), "surfaces": pick(sp.get("surfaces"), SURFACE_FIELDS),
               "volumes": pick(sp.get("volumes"), VOLUME_FIELDS), "entrances": pick(sp.get("entrances"), ENTRANCE_FIELDS)}
    if not request["surfaces"] and not request["volumes"]:
        return None
    try:
        result = builders.build(request, ground)
    except builders.ConstructionError as e:
        raise ConstructionError(f"{note.path}: Trixel refuses the architecture: {e}") from e
    return {**result, "requested": request}


def _ground(placement_v1, packet: dict, plan: dict):
    return placement_v1.Ground(packet["samples"], tuple(packet["sample_dimensions"]),
                               cell_size_m=plan["basis"]["cell_size_m"], height_scale_m=plan["basis"]["height_scale_m"],
                               origin=plan["origin"])


def image_size(path: str) -> tuple[int, int]:
    """Width and height of a sprite source: a PNG, or an Aseprite file (its canvas, which is one frame), read from
    the header only. The scene emit exports .aseprite sources to PNG with the owner's Aseprite (codex/scenes.py)."""
    if path.endswith(".aseprite"):
        with open(path, "rb") as fh:
            head = fh.read(12)
        if len(head) < 12 or int.from_bytes(head[4:6], "little") != 0xA5E0:
            raise ConstructionError(f"{path}: not an Aseprite file")
        return int.from_bytes(head[8:10], "little"), int.from_bytes(head[10:12], "little")
    return png_size(path)


def png_size(path: str) -> tuple[int, int]:
    """Width and height from a PNG header (no image library)."""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ConstructionError(f"{path}: not a PNG")
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def sprite_metrics(structure: dict | None, packs: dict | None) -> dict | None:
    """The asset Trixel scales, as the registry entry presents it (codex/scenes.py builds that entry from the same
    kit structure): a 2D sprite's pixels (its region, or the whole image when there is none), or a Trixel .obj
    mesh's bounding box in metres (codex/obj_mesh.py, which also refuses an unsafe or oversized mesh). None (the
    declared box) when the structure has no asset, or its pack is not given."""
    if not structure:
        return None
    region = structure.get("region")
    if not structure.get("asset") or not packs:
        return {"kind": "sprite_2d", "pixel_size": list(region[2:4])} if region else None
    errors: list = []
    path = _resolve(structure["asset"], packs, f"structure {structure.get('id')!r}", errors)
    if path is None:
        raise ConstructionError("; ".join(errors))
    if path.lower().endswith(".obj"):
        if region:
            raise ConstructionError(f"structure {structure.get('id')!r}: region cuts a sprite sheet; a mesh has none")
        try:
            mesh = obj_mesh.describe(path, packs[structure["asset"].split(":", 1)[0]], structure["asset"])
        except obj_mesh.ObjMeshError as e:
            raise ConstructionError(f"structure {structure.get('id')!r}: {e}") from e
        return {"kind": "mesh_3d", "aabb_min": mesh["aabb_min"], "aabb_max": mesh["aabb_max"]}
    w, h = image_size(path)
    if region:
        x, y, rw, rh = region
        if x < 0 or y < 0 or rw <= 0 or rh <= 0 or x + rw > w or y + rh > h:
            raise ConstructionError(f"structure {structure.get('id')!r}: region {region} is outside the {w}x{h} px "
                                    f"image {structure['asset']} (leave region out to use the whole image)")
        return {"kind": "sprite_2d", "pixel_size": [rw, rh]}
    return {"kind": "sprite_2d", "pixel_size": [w, h]}


def place_objects(note, placement_v1, ground, surfaces: dict, packs: dict | None = None,
                  cut: set | None = None) -> dict:
    """Hand the record's objects to Trixel's placement maths: on the terrain WorldField built (ground, None when the
    record has none) or on a built surface Trixel's builders made (surfaces: part id -> SurfaceGround).

    Positions are the record's metric design values. An object stands on what its placement.on names (a terrain
    region or a built surface), rests on another object (on_object) or is fitted into an entrance (in_opening) that
    Trixel cut in a wall (cut: those entrances' ids); anything else waits. A kit structure with a
    pixel region (or a measured sprite) is a 2D sprite of that size; anything else is its declared box.
    """
    sp, kit = note.props["spatial"], {s.get("id"): s for s in note.props.get("structures") or []}
    regions = {r["id"] for r in (sp.get("terrain") or {}).get("regions") or []}
    openings = {e["id"]: {k: e[k] for k in ENTRANCE_FIELDS[1:]} for e in sp.get("entrances") or [] if e["id"] in (cut or ())}
    ready, pending = [], []
    for o in sp.get("objects") or []:
        p = o["placement"]
        hole = p.get("in_opening")
        if hole is not None and hole not in openings:
            raise ConstructionError(f"{note.path}: object {o['id']!r}: entrance {hole!r} is not an opening cut in a "
                                    f"wall, so nothing can be fitted into it")
        on = p.get("on")
        stands = on in surfaces or (ground is not None and (on is None or on in regions))
        if not stands and hole is None and p.get("on_object") is None:
            pending.append(o["id"])
            continue
        asset = sprite_metrics(kit.get(o.get("kit_structure")), packs)
        if asset and asset["kind"] == "mesh_3d" and (o.get("presentation") or {}).get("type") != "mesh":
            raise ConstructionError(f"{note.path}: object {o['id']!r}: its asset is a 3D mesh, so presentation.type "
                                    f"must be mesh (billboard is for 2D sprites)")
        ready.append({**{k: o[k] for k in ("id", "dimensions_m", "anchor", "position_xz", "placement",
                                           "presentation", "collision") if k in o}, "asset": asset})
    ready.sort(key=lambda o: o["placement"].get("on_object") is not None)  # supporters before what rests on them
    try:
        result = placement_v1.place(ground, ready, surfaces=surfaces, openings=openings) if ready else \
            {"contract": placement_v1.CONTRACT, "ok": True, "placements": [], "violations": []}
    except placement_v1.PlacementError as e:
        raise ConstructionError(f"{note.path}: Trixel refuses the placements: {e}") from e
    result["waiting"] = pending
    result["requested"] = ready
    return result


def _godot_numbers(node):
    """Every number as a float: Godot parses JSON numbers as floats, and the scene doc it sends back to 8080
    must hash to the same revision as this file (16 and 16.0 serialize differently)."""
    if isinstance(node, bool) or node is None or isinstance(node, str):
        return node
    if isinstance(node, (int, float)):
        return float(node)
    if isinstance(node, list):
        return [_godot_numbers(v) for v in node]
    return {k: _godot_numbers(v) for k, v in node.items()}


def placement_block(note, stem: str, placement: dict, *, terrain: bool, architecture: bool) -> dict | None:
    """What the scene declares for EngAInOS to place at runtime: Trixel's own inputs, plus identity.

    An object's entity id is its own record id (entity_id_of(record, object id)); its asset is the kit structure it
    names (asset_ref = entity_id_of(record, kit_structure)), so assigning or replacing an asset never renames the
    entity. In the records shipped before 2026-12-22 every kit_structure equals its object's id, so those ids are
    unchanged. Nothing here writes the registry: an assignment is kept across rebuilds.
    """
    if not placement["requested"]:
        return None
    ref, by_id = note.props["id"], {o["id"]: o for o in note.props["spatial"].get("objects") or []}
    identity = {}
    for o in placement["requested"]:
        src = by_id[o["id"]]
        kit = src.get("kit_structure")
        identity[o["id"]] = {"entity_id": entity_id_of(ref, o["id"]),
                             "asset_ref": entity_id_of(ref, kit) if kit else None,
                             "basis": src["basis"]}
    return {"application_slot_id": f"slot-{stem}-placements",
            "terrain_slot": f"slot-{stem}-terrain" if terrain else None,
            "architecture_slot": f"slot-{stem}-architecture" if architecture else None,
            "objects": _godot_numbers(placement["requested"]), "identity": identity}


def architecture_block(note, stem: str, architecture: dict, *, terrain: bool) -> dict:
    """What the scene declares for EngAInOS to build at runtime: Trixel's builder inputs, plus each part's identity.

    One runtime entity per declared surface or volume (voids included: they are space, not solids), id
    entity_id_of(record, part id)."""
    ref, req = note.props["id"], architecture["requested"]
    basis = {i["id"]: i["basis"] for k in ("surfaces", "volumes") for i in note.props["spatial"].get(k) or []}
    identity = {i["id"]: {"entity_id": entity_id_of(ref, i["id"]), "basis": basis[i["id"]]}
                for k in ("surfaces", "volumes") for i in req[k]}
    return {"application_slot_id": f"slot-{stem}-architecture",
            "terrain_slot": f"slot-{stem}-terrain" if terrain else None,
            "request": _godot_numbers(req), "identity": identity}


def player_start(entrances: list | None, grounds: list, off_ground) -> dict | None:
    """Where the player stands: PLAYER_STEP_M from the first entrance that has a floor at its own height on one side
    (the way through it first; records face entrances either in or out). Heights are the ones Trixel places on
    (terrain and walkable surfaces). off_ground is Trixel's PlacementError (the point is not on that ground)."""
    for e in entrances or []:
        x, y, z = e["at"]
        t = math.radians(e.get("facing_deg") or 0)
        fx, fz = math.sin(t), -math.cos(t)  # Trixel's compass: 0 faces north (-z), 90 east (+x)
        for side in (1, -1):
            px, pz = x + side * fx * PLAYER_STEP_M, z + side * fz * PLAYER_STEP_M
            heights = []
            for g in grounds:
                try:
                    heights.append(g.height_at(px, pz))
                except off_ground:
                    continue
            floor = min(heights, key=lambda h: abs(h - y), default=None)
            if floor is not None and abs(floor - y) <= PLAYER_FLOOR_TOLERANCE_M:
                # floats: Godot sends the doc back to 8080 and it must hash to the same revision (see _godot_numbers)
                # + 0.0: no -0.0 (cos 270 deg is -1.8e-16), which Godot would send back as a different number
                return {"entrance": e["id"], "at": [round(v, 4) + 0.0 for v in (px, floor, pz)]}
    return None


def player_entity(player: dict, start: dict) -> dict:
    """The scene's player, under the entity id codex scenes gives it, so its art comes from that emit's asset pack."""
    pid = entity_id_of("codex.char", player["id"].rsplit(".", 1)[-1])
    x, y, z = start["at"]
    return {"entity_id": pid, "id": pid, "name": player.get("title", pid), "type": "player",
            "position": {"x": x, "y": round(y + SPAWN_LIFT_M, 4), "z": z}}


def scene_doc(note, field_doc: dict | None, plan: dict | None, placement: dict, architecture: dict | None,
              player: tuple[dict, dict] | None = None) -> dict:
    p, sp = note.props, note.props["spatial"]
    sid = scene_id_of(p["id"]) + "_constructed"
    stem = sid.removeprefix("scene.")
    terrain = field_doc is not None
    placed = {o["id"] for o in placement["requested"]}
    built = set((architecture or {}).get("parts") or {})
    pending = {k: [i["id"] for i in sp.get(k) or [] if i["id"] not in placed | built]
               for k in ("surfaces", "volumes", "objects")}
    # Entrances are built (cut as openings or reported as portals); travel through them is the kit's exits, not yet
    # constructed scenes'.
    # A door into nowhere else is complete: nothing about it waits.
    doors = {o["id"]: o["door"] for o in sp.get("objects") or [] if o.get("door") and o["id"] in placed}
    shut = {o["placement"]["in_opening"] for o in placement["requested"] if o["id"] in doors}
    pending["entrances"] = [e["id"] for e in sp.get("entrances") or [] if e["id"] not in shut or e.get("to")]
    block = placement_block(note, stem, placement, terrain=terrain, architecture=architecture is not None)
    constructed = (["terrain"] if terrain else []) + (["architecture"] if architecture else []) + \
        (["objects"] if block else [])
    text = (f"{p.get('title', p['id'])}, constructed from its Codex record: {', '.join(constructed)}"
            + (f" ({', '.join(k for k, v in pending.items() if v)} not yet constructed)." if any(pending.values())
               else "."))
    doc = {
        "scene_id": sid, "@id": sid, "title": f"{p.get('title', p['id'])} (constructed)",
        "segments": [{"id": f"{sid}.seg_0", "type": "environment", "text": text}],
        "events": [{"text": text}],
        "entities": [player_entity(*player)] if player else [],
    }
    if terrain:
        doc["ground"] = {"authored": field_doc["field_id"] + ".json", "origin": plan["origin"]}
        doc["trixel32d_terrain"] = [{"parent_kind": "SCENE_ROOT", "parent_id": f"{stem}-ground",
                                     "application_slot_id": f"slot-{stem}-terrain"}]
    doc["codex"] = {"record_ref": p["id"], "note_path": note.path, "note_sha256": note.sha256, "compiler": COMPILER,
                    "spatial_status": sp["status"], "construction": sp["construction"], "constructed": constructed,
                    "pending": {k: v for k, v in pending.items() if v}}
    if player:
        doc["codex"]["player"] = {"record_ref": player[0]["id"], "entity_id": doc["entities"][0]["entity_id"],
                                  **player[1]}
    if architecture:
        doc["architecture"] = architecture_block(note, stem, architecture, terrain=terrain)
    if block:
        doc["placements"] = block
    if doors:
        doc["doors"] = _godot_numbers(doors)
    return doc


def _write(path: str, body: dict, replace: bool) -> str:
    """Write deterministic JSON; refuse to change an existing different file unless replace."""
    text = json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if os.path.exists(path):
        old = open(path, encoding="utf-8").read()
        if old == text:
            return "unchanged"
        if not replace:
            raise ConstructionError(f"{path} exists with different content (recompile with --replace)")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
    return "written"


def construct(vault: str, record_ref: str, *, manuscript_root: str, engain_root: str, trixel_root: str,
              worldfield_dir: str | None = None, replace: bool = False, asset_packs: dict | None = None,
              player: str | None = None, library_pack: str | None = None) -> dict:
    """Compile one environment record. Writes only when worldfield_dir is given. player: a character record_ref
    to stand at the scene's first entrance. library_pack: see construct_note."""
    everything = read_vault(vault)
    notes = [n for n in everything if n.props.get("category") == "environment"]
    player_props = None
    if player is not None:
        player_props = next((n.props for n in everything if n.props.get("id") == player), None)
        if player_props is None or player_props.get("category") != "character":
            raise ConstructionError(f"player {player!r} is not a character record")
    note = next((n for n in notes if n.props.get("id") == record_ref), None)
    if note is None:
        raise ConstructionError(f"no environment record {record_ref!r}")
    return construct_note(note, {n.props.get("id") for n in notes}, manuscript_root=manuscript_root,
                          engain_root=engain_root, trixel_root=trixel_root, worldfield_dir=worldfield_dir,
                          replace=replace, asset_packs=asset_packs, player=player_props, library_pack=library_pack)


def construct_note(note, env_ids: set, *, manuscript_root: str, engain_root: str, trixel_root: str,
                   worldfield_dir: str | None = None, replace: bool = False, asset_packs: dict | None = None,
                   player: dict | None = None, library_pack: str | None = None, documents: bool = False) -> dict:
    """Compile one record that need not be in the vault (a proposal); env_ids are the ids its entrances may target.
    Writes only when worldfield_dir is given. library_pack: the directory of an engain.assets_manifest.v1 pack (the
    one `codex scenes` emits); with it, the scenes directory also gets an engain.manifest.v1 selecting its own
    scene_index.json and that pack, as `codex scenes` writes for its library, so a game can be pointed at it.
    documents: also return the scene (and terrain field) itself, for a caller that writes nothing here."""
    record_ref = note.props.get("id")
    pack = _library_pack(library_pack) if library_pack is not None else None
    sp = note.props.get("spatial")
    if not isinstance(sp, dict):
        raise ConstructionError(f"{note.path}: no spatial block")
    errs = check_block(sp, note.props, env_ids, Manuscript(os.path.abspath(manuscript_root)),
                       load_consumers(engain_root, trixel_root))
    if errs:
        raise ConstructionError(f"{note.path}: spatial block fails its check: {errs}")
    builders = _trixel(trixel_root, "trixel.construction.builders_v1")
    placement_v1 = _trixel_placement(trixel_root)
    errors, report = [], {"record_ref": record_ref, "construction": sp["construction"]}
    field_doc = plan = ground = None
    if sp["construction"] == "terrain_field":
        wf = _worldfield(engain_root)
        field_doc, plan = compile_terrain(note, wf)
        packet = wf.build_sample_field(field_doc)  # WorldField validates and builds its own input
        errors, measured = validate_field(packet, plan, sp.get("materials") or {})
        ground = _ground(placement_v1, packet, plan)
        report.update(field_id=field_doc["field_id"], regions=measured, recipes_used=packet["recipes_used"],
                      terrain_counts=packet["terrain_counts"],
                      field_sha256=hashlib.sha256(json.dumps(field_doc, sort_keys=True).encode()).hexdigest())
    architecture = build_architecture(note, builders, ground)
    if architecture is not None and not architecture["ok"]:
        errors += [f"architecture: {v}" for v in architecture["violations"]]
    if field_doc is None and architecture is None:
        errors.append(f"construction {sp['construction']!r} declares no surfaces or volumes to build")
    surfaces = builders.surface_grounds(architecture["solids"]) if architecture else {}
    cut = {o["entrance"] for o in architecture["openings"]} if architecture else set()
    placement = place_objects(note, placement_v1, ground, surfaces, asset_packs, cut)
    if architecture:  # objects may stand on architecture, never inside it
        conflicts = builders.object_conflicts(architecture["solids"], placement["placements"])
        placement["violations"] += conflicts
        placement["ok"] = placement["ok"] and not conflicts
    if not placement["ok"]:
        errors += [f"placement: {v}" for v in placement["violations"]]
    start = None
    if player is not None:
        start = player_start(sp.get("entrances"), ([ground] if ground is not None else []) + list(surfaces.values()),
                             placement_v1.PlacementError)
        if start is None:
            errors.append("player: no entrance of this record stands on built ground")
    doc = scene_doc(note, field_doc, plan, placement, architecture, (player, start) if start else None)
    report.update(ok=not errors, scene_id=doc["scene_id"], errors=errors, pending=doc["codex"]["pending"],
                  placement=placement, architecture=architecture, doors=doc.get("doors") or {})
    if documents:
        report.update(scene=doc, field=field_doc)
    if errors or worldfield_dir is None:
        return report
    scene_path = os.path.abspath(os.path.join(worldfield_dir, "scenes", doc["scene_id"] + ".json"))
    # Godot's scene loader stamps these onto the doc before activating it; carrying them keeps the revision that
    # 8080 stores (and scene truth names) identical to this file's.
    doc.update(source_path=scene_path, file={"source_path": scene_path, "path": {"source_path": scene_path}})
    report["written"] = {}
    if field_doc is not None:
        report["written"]["authored"] = [p := os.path.join(worldfield_dir, "authored", field_doc["field_id"] + ".json"),
                                         _write(p, field_doc, replace)]
    report["written"]["scene"] = [q := os.path.join(worldfield_dir, "scenes", doc["scene_id"] + ".json"),
                                  _write(q, doc, replace)]
    index_path = os.path.join(worldfield_dir, "scenes", "scene_index.json")
    index = json.load(open(index_path, encoding="utf-8")) if os.path.exists(index_path) else {"scenes": []}
    entry = {"scene_id": doc["scene_id"], "file": os.path.abspath(q), "name": doc["title"]}
    index["scenes"] = [e for e in index["scenes"] if e.get("scene_id") != doc["scene_id"]] + [entry]
    report["written"]["index"] = [index_path, _write(index_path, index, True)]
    if pack is not None:
        manifest_path = os.path.join(worldfield_dir, "scenes", "engain.manifest.json")
        manifest = {"spec_version": "engain.manifest.v1",
                    "active": {"scene_library": "constructed", "asset_pack": pack["id"]},
                    "asset_packs": {pack["id"]: {"root": pack["root"], "manifest": pack["manifest"]}},
                    "scene_libraries": {"constructed": {"root": os.path.abspath(os.path.dirname(index_path)),
                                                        "index": os.path.abspath(index_path)}}}
        report["written"]["manifest"] = [manifest_path, _write(manifest_path, manifest, replace)]
    return report


def _library_pack(root: str) -> dict:
    """An engain.assets_manifest.v1 pack directory, checked before anything is written."""
    manifest = os.path.abspath(os.path.join(root, "assets.manifest.json"))
    try:
        body = json.load(open(manifest, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConstructionError(f"library asset pack {root!r}: no readable assets.manifest.json ({exc})") from exc
    pack_id = body.get("asset_pack_id") if isinstance(body, dict) else None
    if body.get("spec_version") != "engain.assets_manifest.v1" or not isinstance(pack_id, str) or not pack_id:
        raise ConstructionError(f"library asset pack {root!r}: not an engain.assets_manifest.v1 pack with an asset_pack_id")
    return {"id": pack_id, "root": os.path.abspath(root), "manifest": manifest}
