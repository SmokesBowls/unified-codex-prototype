"""Dry-run validation for an agent's environment proposal: one JSON request on stdin, one JSON report on stdout.

Runs the same code the owner runs: codex.compile.compile_vault (the record rules of `codex validate`),
codex.spatial.check_block (the spatial checker), codex.construct.construct_note
with no output folder (the construction compiler: WorldField, Trixel builders and placement maths, all in memory),
and codex.evidence.Manuscript.verify. Writes nothing. Dragon's adapter (dragon_retrieval.py) runs it in a read-only
bubblewrap sandbox, so a write would fail even if one were attempted.

Usage (any cwd):
  python3 tools/environment-spatial/dragon_validate.py --vault DIR --manuscript-root DIR --engain-root DIR \
      --trixel-root DIR [--asset-pack NAME=DIR ...]  < request.json

Requests:
  {"op": "capabilities"}
  {"op": "validate_spatial", "record_yaml": "<record front matter as YAML>"}   or  "record_ref": "<record id>"
  {"op": "construct_dry_run", "record_yaml": "..."}                             or  "record_ref": "..."
  {"op": "construct_scene", "record_yaml": "...", "player": "<character id>"?}   the dry run, plus the scene and field
                                                                                 documents it would write (for a test view)
  {"op": "verify_evidence", "refs": ["<file>@<sha256>#L<n>[-<m>]", ...]}
A proposal must carry `id`, `category: environment` and a `spatial` mapping; it is validated against the vault's
real environment ids (so its entrances may target existing records), never written into it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import yaml  # noqa: E402

from codex import spatial  # noqa: E402
from codex import obj_mesh  # noqa: E402
from codex import sprite_sheet  # noqa: E402
from codex.compile import compile_vault  # noqa: E402
from codex.construct import ConstructionError, construct_note, image_size  # noqa: E402
from codex.scenes import _resolve  # noqa: E402
from codex.evidence import Manuscript  # noqa: E402
from codex.notes import LinkIndex, Note, NoteError, links_in, read_vault  # noqa: E402

MAX_ERRORS = 80
MAX_REFS = 60
# Documented, not computed: what the builders and runtime cannot do yet (dragon_instructions/reference/construction.md).
KNOWN_LIMITS = [
    "a working door is an object with `door: {hinge, swing, frame_m, state}`, collision box, no position_xz, and placement "
    "{mode: fixed, in_opening: <entrance id>, clearance_m: 0}; the entrance must be in an enclosure's wall or a wall volume, and the leaf as "
    "wide and high as it (at most 0.05 m less). GodotSim runs it: E opens and closes it, and it never changes scenes",
    "no step-up: a walker climbs only risers lower than its radius (0.5 m default); keep max_riser_m <= 0.35",
    "discrete contacts: fast movers can pass a wall thinner than wall_thickness_m",
    "at most one opening per wall face",
    "entrances to other environments are built and reported, but walking through does not change scenes yet",
    "terrain regions compile only as flat (0 m) and mound; arid_desert colours by height band, so a region's "
    "surface cannot force its recipe",
    "ground support is not checked inside an enclosure: mark raised parts there floating",
    "an object's visual asset is a kit structure: a top-level `structures` entry {id, kind: prop, asset: "
    "'<pack>:<path>' (a .png or the owner's .aseprite; the assets read gives each image's px size), region: "
    "[x, y, w, h] px inside that size, only to cut one sprite out of a sheet (leave it out for the whole image), "
    "at: [x, z], size: [w, h]} named by the object's kit_structure. A .png/.aseprite is a 2D sprite, drawn with "
    "presentation billboard. A Trixel .obj (pack trixel) is a 3D mesh, drawn with presentation mesh only (no region); "
    "the assets read gives its full description (bounds in metres, frame, pivot, materials, textures, hashes). "
    "presentation mesh without a mesh asset draws the declared box. The entity keeps the object's own id",
    "visual size is separate from dimensions_m (which size only the collider and footprint): an asset is scaled "
    "uniformly, keeping its proportions, to presentation.height_m metres tall (default: the physical height); "
    "presentation.fit: stretch fits each axis to dimensions_m instead and distorts the artwork, so use it only when "
    "asked. When assigning art, you may also revise dimensions_m to suit it; each placement reports visual_size_m",
    "a mesh's scale has one control: presentation.height_m (default: the physical height of dimensions_m), applied "
    "uniformly; its AABB bottom centre sits on the anchor, then rotation_y_deg turns it. The structure's at/size "
    "are not a second world-size control for a placed object. OBJ is metres, right-handed, +y up, front -z. Each "
    "placement reports visual_size_m next to dimensions_m, and fit_warning when they differ by more than 25% on an axis",
    "Trixel meshes are only read from existing exports (OBJ + MTL + PNG textures inside the pack); generating a new "
    "mesh on request is not connected",
    "rotation_y_deg is a compass bearing: 0 faces north (-z), 90 east (+x), clockwise seen from above",
]


def _link_errors(note: Note, all_notes: list) -> list[str]:
    """The vault compiler's own rule (codex.compile): every [[link]] in the record's properties must resolve to a
    record note. The spatial checker does not look at links; the scene emit does, and refuses the record."""
    idx, errs = LinkIndex(all_notes), []
    for key, value in note.props.items():
        if key == "spatial":
            continue
        for v in value if isinstance(value, list) else [value]:
            for link in links_in(v) if isinstance(v, str) else []:
                try:
                    t = idx.resolve(link)
                except NoteError as e:
                    errs.append(f"{key}: {e}")
                    continue
                if t is None:
                    errs.append(f"{key}: unresolved link [[{link}]]: no such note; use plain text or an existing record")
                elif not t.props.get("category"):
                    errs.append(f"{key}: link [[{link}]] points at a non-record note {t.path}")
    return errs


def _record_errors(note: Note, a: argparse.Namespace, packs: dict) -> list[str]:
    """What `codex validate` would say about this record once it is in the vault. Links are left to _link_errors,
    which reports the same ones with the field and the fix."""
    errors = compile_vault(a.vault, a.manuscript_root, packs, proposal=note)["validation"]["errors"]
    own = [e[len(note.path) + 2:] for e in errors if e.startswith(note.path + ": ")]
    return [e for e in own if not e.startswith(("unresolved link [[", "link [[", "ambiguous link [["))]


def _proposal(request: dict, notes: list) -> Note:
    if "record_yaml" in request:
        try:
            props = yaml.safe_load(request["record_yaml"])
        except yaml.YAMLError as exc:
            raise ValueError(f"record_yaml is not valid YAML: {exc}") from None
        if not isinstance(props, dict):
            raise ValueError("record_yaml must be one YAML mapping (the record's front matter)")
        if not isinstance(props.get("id"), str) or props.get("category") != "environment":
            raise ValueError("the proposal needs an `id` (text) and `category: environment`")
        raw = request["record_yaml"].encode("utf-8")
        return Note(f"proposal:{props['id']}", hashlib.sha256(raw).hexdigest(), props, "")
    ref = request.get("record_ref")
    note = next((n for n in notes if n.props.get("id") == ref), None)
    if note is None:
        raise ValueError(f"no environment record {ref!r}; give record_yaml or an existing record id")
    return note


FIT_TOLERANCE = 0.25


def fit_warning(p: dict) -> str | None:
    """Says when the drawn size differs from the physical (collider) size by more than FIT_TOLERANCE on an axis.
    A flat sprite's depth is not compared. A warning only: visual and physical sizes are independent on purpose."""
    vis, dims = p.get("visual_size_m"), p.get("dimensions_m")
    if not vis or not dims:
        return None
    axes = [(n, v, d) for n, v, d in zip("xyz", vis, dims) if v > 0 and d > 0]
    off = [f"{n} {v:.2f} m drawn vs {d:.2f} m physical" for n, v, d in axes if abs(v - d) > FIT_TOLERANCE * d]
    return "visual and collider differ: " + ", ".join(off) if off else None


def describe_asset(ref, packs: dict) -> dict:
    """One asset as construction sees it: a sprite's px size, or a Trixel mesh's full description (codex/obj_mesh.py)
    with every file named as <pack>:<path> and pinned by SHA-256."""
    errors: list = []
    path = _resolve(ref, packs, "asset", errors) if isinstance(ref, str) else None
    if path is None:
        return {"ok": False, "errors": errors or ["asset must be '<pack>:<relative path>'"]}
    pack = ref.split(":", 1)[0]
    if not path.lower().endswith(".obj"):
        try:
            w, h = image_size(path)
        except ConstructionError as e:
            return {"ok": False, "errors": [str(e)]}
        out = {"ok": True, "asset": ref, "kind": "sprite_2d", "pixel_size": [w, h], "presentation": "billboard"}
        if path.lower().endswith(".png"):
            out["animation"] = _animation(path, packs[pack], pack)
        return out
    try:
        d = obj_mesh.describe(path, packs[pack], ref)
    except obj_mesh.ObjMeshError as e:
        return {"ok": False, "asset": ref, "errors": [str(e).replace(packs[pack].rstrip("/") + "/", f"{pack}:")]}
    as_ref = lambda f: f and {**f, "path": f"{pack}:" + os.path.relpath(f["path"], packs[pack])}
    d.update(obj=as_ref(d["obj"]), mtl=as_ref(d["mtl"]), textures=[as_ref(t) for t in d["textures"]],
             materials={n: {**m, "texture": m["texture"] and f"{pack}:" + os.path.relpath(m["texture"], packs[pack])}
                        for n, m in d["materials"].items()}, presentation="mesh")
    return {"ok": True, **d}


def _animation(png: str, root: str, pack: str) -> dict:
    """A character sheet's animations as the Codex compiles them (codex/sprite_sheet.py), files as <pack>:<path>."""
    try:
        d = sprite_sheet.read(png)
    except (OSError, sprite_sheet.SpriteSheetError) as e:
        return {"ok": False, "error": str(e).replace(root.rstrip("/") + "/", f"{pack}:")}
    ref = lambda f: f and f"{pack}:" + os.path.relpath(f["path"], root)
    out = {"ok": True, "metadata": ref(d["data"]), "ranges": ref(d["ranges"]), "frame_size": d["frame_size"],
           "frame_count": len(d["frames"]), "anchor_px": d["anchor_px"], "anchor_source": d["anchor_source"],
           "animations": [{"name": a["name"], "action": a["action"], "facing": a["facing"], "frames": [a["from"], a["to"]],
                           "direction": a["direction"], "steps": len(a["frames"]), "loop": a["loop"],
                           "duration_ms": sum(d["frames"][i]["duration_ms"] for i in a["frames"])}
                          for a in d["animations"]]}
    if d["needs_tags"]:
        out["missing"] = d["missing"]
    return out


def _summary(report: dict) -> dict:
    arch, place = report.get("architecture") or {}, report.get("placement") or {}
    out = {"ok": report.get("ok"), "doors": report.get("doors") or {}, "construction": report.get("construction"), "scene_id": report.get("scene_id"),
           "errors": (report.get("errors") or [])[:MAX_ERRORS], "pending": report.get("pending")}
    if arch:
        out["architecture"] = {
            "ok": arch.get("ok"), "violations": (arch.get("violations") or [])[:MAX_ERRORS],
            "parts": {pid: {"kind": p.get("kind"), "status": p.get("status")} for pid, p in (arch.get("parts") or {}).items()},
            "openings": arch.get("openings"), "portals": arch.get("portals"), "supports": arch.get("supports"),
            "joints": arch.get("joints")}
    if place:
        out["placement"] = {
            "ok": place.get("ok"), "violations": (place.get("violations") or [])[:MAX_ERRORS],
            "waiting": place.get("waiting"),
            "objects": [{"id": p.get("id"), "anchor_position": p.get("anchor_position"),
                         "on": (p.get("support") or {}).get("on"), "support": (p.get("support") or {}).get("kind"),
                         "asset_kind": p.get("asset_kind"), "dimensions_m": p.get("dimensions_m"),
                         "visual_size_m": p.get("visual_size_m"),
                         **({"fit_warning": w} if (w := fit_warning(p)) else {}),
                         "violations": p.get("violations")} for p in place.get("placements") or []]}
    return out


def run(request: dict, a: argparse.Namespace) -> dict:
    op = request.get("op")
    packs = dict(spec.split("=", 1) for spec in a.asset_pack)
    if op == "capabilities":
        consumers = spatial.load_consumers(a.engain_root, a.trixel_root)
        return {"ok": True, "contract": spatial.CONTRACT,
                "construction": sorted(spatial.CONSTRUCTION), "region_forms": sorted(spatial.REGION_FORMS),
                "region_forms_the_compiler_builds": ["flat", "mound"],
                "surface_kinds": sorted(spatial.SURFACE_KINDS), "support": sorted(spatial.SUPPORT),
                "volume_kinds": sorted(spatial.VOLUME_KINDS), "entrance_kinds": sorted(spatial.ENTRANCE_KINDS),
                "anchors": sorted(spatial.ANCHORS), "placement_modes": sorted(spatial.PLACEMENT_MODES),
                "presentation": sorted(spatial.PRESENTATION), "presentation_fit": sorted(spatial.PRESENTATION_FIT),
                "collision": sorted(spatial.COLLISION),
                "door": {"hinge": sorted(spatial.DOOR_HINGE), "swing": sorted(spatial.DOOR_SWING),
                         "state": sorted(spatial.DOOR_STATE), "frame_m": "0 to less than a quarter of the leaf's width"},
                "surface_classes": sorted(spatial.SURFACE_CLASSES), "materials_fit": sorted(spatial.FIT),
                "relations": sorted(spatial.RELATIONS), "construction_limit_keys": sorted(spatial.LIMIT_KEYS),
                "measurement_bases": sorted(consumers["bases"]), "terrain_profiles": sorted(consumers["profiles"]),
                "trixel_recipes": sorted(consumers["recipes"]), "known_limits": KNOWN_LIMITS}
    if op == "describe_asset":
        return describe_asset(request.get("asset"), packs)
    if op == "verify_evidence":
        refs = request.get("refs")
        if not isinstance(refs, list) or not refs or not all(isinstance(r, str) for r in refs):
            raise ValueError("refs must be a non-empty list of evidence references")
        ms = Manuscript(os.path.abspath(a.manuscript_root))
        rows = []
        for ref in refs[:MAX_REFS]:
            status, detail = ms.verify(ref)
            rows.append({"ref": ref, "status": status, "detail": detail,
                         **({"text": ms.text(ref)} if status == "ok" else {})})
        return {"ok": all(r["status"] == "ok" for r in rows), "refs": rows,
                **({"truncated_to": MAX_REFS} if len(refs) > MAX_REFS else {})}
    if op not in ("validate_spatial", "construct_dry_run", "construct_scene"):
        raise ValueError(f"unknown op {op!r}")
    all_notes = read_vault(a.vault)
    notes = [n for n in all_notes if n.props.get("category") == "environment"]
    note = _proposal(request, notes)
    env_ids = {n.props.get("id") for n in notes} | {note.props.get("id")}
    if op == "validate_spatial":
        sp = note.props.get("spatial")
        if not isinstance(sp, dict):
            return {"ok": False, "errors": ["the record has no `spatial` mapping"]}
        errs = _link_errors(note, all_notes) + _record_errors(note, a, packs) + spatial.check_block(
            sp, note.props, env_ids, Manuscript(os.path.abspath(a.manuscript_root)),
            spatial.load_consumers(a.engain_root, a.trixel_root))
        return {"ok": not errs, "record": note.path, "errors": errs[:MAX_ERRORS],
                "gaps": [f"{g.get('consumer')}: {g.get('missing')}" for g in sp.get("construction_gaps") or []]}
    player = next((n.props for n in all_notes if n.props.get("category") == "character"
                   and n.props.get("id") == request.get("player")), None)
    if request.get("player") is not None and player is None:
        raise ValueError(f"player {request['player']!r} is not a character record")
    try:
        report = construct_note(note, env_ids, manuscript_root=a.manuscript_root, engain_root=a.engain_root,
                                trixel_root=a.trixel_root, worldfield_dir=None, asset_packs=packs or None,
                                player=player, documents=op == "construct_scene")
    except ConstructionError as exc:
        return {"ok": False, "record": note.path, "errors": [str(exc)]}
    return {"record": note.path, "dry_run": True, **_summary(report),
            **({k: report[k] for k in ("scene", "field")} if op == "construct_scene" and report.get("ok") else {})}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dragon_validate")
    for flag in ("--vault", "--manuscript-root", "--engain-root", "--trixel-root"):
        ap.add_argument(flag, required=True)
    ap.add_argument("--asset-pack", action="append", default=[], metavar="NAME=DIR")
    a = ap.parse_args(argv)
    try:
        request = json.loads(sys.stdin.read())
        if not isinstance(request, dict):
            raise ValueError("the request must be one JSON object")
        result = run(request, a)
    except (ValueError, KeyError, TypeError) as exc:
        result = {"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]}
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
