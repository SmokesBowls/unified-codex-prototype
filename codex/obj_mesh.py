"""Reads a Trixel-exported Wavefront OBJ (and its MTL) without trusting it, and describes it for placement.

Trixel's pixel geometry exports OBJ + MTL only (trixel3.2d tools/export_*): metres, right-handed, +Y up; its face
winding is not consistent across exports (FRAME). This module is the Codex side of that format, not a converter: it measures the
mesh (Trixel's placement scales and anchors its AABB, trixel/placement/placement_v1.asset_frame) and pins the whole
render dependency closure (OBJ, MTL, every texture) by SHA-256, so a changed MTL or texture cannot alter a pinned mesh
unnoticed. Godot reads the same files at runtime (trixel_proof/trixel32d_placement/godot/trixel_obj_mesh.gd) under the same limits and
refuses any file whose hash differs.

Refused: files over the size limits, directives other than OBJ_DIRECTIVES / MTL_DIRECTIVES, malformed or out-of-range
indices, a mtllib or map_Kd that is absolute, contains "..", is a symlink, or resolves outside the asset pack root,
and textures that are not PNG. A missing MTL, material or map_Kd is reported (fallback material), never silent.
"""
from __future__ import annotations

import hashlib
import math
import os

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_VERTICES = 200_000
MAX_FACES = 200_000
MAX_FACE_VERTICES = 64
OBJ_DIRECTIVES = {"v", "vt", "vn", "f", "o", "g", "s", "usemtl", "mtllib"}
MTL_DIRECTIVES = {"newmtl", "Kd", "Ka", "Ks", "Ke", "Ns", "Ni", "d", "Tr", "illum", "map_Kd"}
# What Godot shows when a material or its texture is missing: stated, so it is never an unreported failure.
FALLBACK_MATERIAL = {"albedo": [0.62, 0.55, 0.45], "texture": None}
# Winding is not assumed: Trixel's exports differ (pillar/ramps/walls clockwise seen from outside, terraces/hub
# counter-clockwise, some mixed) and some are open shells, so Godot draws every face on both sides.
FRAME = {"units": "m", "handedness": "right", "up": "+y", "forward": "-z", "winding": "not_assumed_double_sided",
         "pivot": "aabb_bottom_center",
         "transform_order": "anchor the AABB bottom centre, scale uniformly about it, then rotate by the placement "
                            "basis (rotation_y_deg, tilt) about the anchor"}


class ObjMeshError(ValueError):
    pass


def _sha256(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _read(path: str) -> str:
    if os.path.islink(path) or not os.path.isfile(path):
        raise ObjMeshError(f"{path}: not a regular file")
    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise ObjMeshError(f"{path}: larger than {MAX_FILE_BYTES} bytes")
    with open(path, "rb") as fh:
        try:
            return fh.read().decode("utf-8")
        except UnicodeDecodeError as e:
            raise ObjMeshError(f"{path}: not UTF-8 text") from e


def _inside(root: str, base_dir: str, rel: str, what: str) -> str:
    """rel (as written in the file, relative to base_dir) resolved inside root, never through a symlink."""
    if not rel or os.path.isabs(rel) or "\\" in rel or rel.startswith("~"):
        raise ObjMeshError(f"{what} {rel!r}: must be a relative path")
    path = os.path.normpath(os.path.join(base_dir, rel))
    root = os.path.normpath(root)
    if os.path.commonpath([root, path]) != root:
        raise ObjMeshError(f"{what} {rel!r}: resolves outside the asset pack")
    probe = path
    while probe != root:   # no symlink anywhere between the pack root and the file
        if os.path.islink(probe):
            raise ObjMeshError(f"{what} {rel!r}: passes through a symlink")
        probe = os.path.dirname(probe)
    return path


def _floats(parts: list[str], n_min: int, n_max: int, where: str) -> list[float]:
    if not n_min <= len(parts) <= n_max:
        raise ObjMeshError(f"{where}: expected {n_min}-{n_max} numbers")
    try:
        out = [float(p) for p in parts]
    except ValueError as e:
        raise ObjMeshError(f"{where}: not a number") from e
    if not all(math.isfinite(v) for v in out):
        raise ObjMeshError(f"{where}: not a finite number")
    return out


def _index(token: str, count: int, where: str) -> int:
    try:
        i = int(token)
    except ValueError as e:
        raise ObjMeshError(f"{where}: bad index {token!r}") from e
    i = i - 1 if i > 0 else count + i   # 1-based, or negative = relative to the end so far
    if not 0 <= i < count:
        raise ObjMeshError(f"{where}: index {token} out of range")
    return i


def parse_mtl(path: str, pack_root: str) -> dict:
    materials: dict = {}
    cur = None
    for n, line in enumerate(_read(path).splitlines(), 1):
        parts = line.split("#", 1)[0].split()
        if not parts:
            continue
        key, args, where = parts[0], parts[1:], f"{path}:{n}"
        if key not in MTL_DIRECTIVES:
            raise ObjMeshError(f"{where}: unsupported MTL directive {key!r}")
        if key == "newmtl":
            if len(args) != 1:
                raise ObjMeshError(f"{where}: newmtl needs one name")
            cur = materials.setdefault(args[0], {"albedo": [1.0, 1.0, 1.0], "texture": None})
        elif cur is None:
            raise ObjMeshError(f"{where}: {key} before newmtl")
        elif key == "Kd":
            cur["albedo"] = _floats(args, 3, 3, where)
        elif key == "map_Kd":
            if len(args) != 1:
                raise ObjMeshError(f"{where}: map_Kd takes one path (no options)")
            tex = _inside(pack_root, os.path.dirname(path), args[0], f"{where}: map_Kd")
            if not tex.lower().endswith(".png"):
                raise ObjMeshError(f"{where}: map_Kd must be a .png")
            cur["texture"] = tex
        else:
            _floats(args, 1, 3, where)   # read and checked; Godot's reader uses Kd and map_Kd only
    return materials


def describe(path: str, pack_root: str, asset_ref: str = "") -> dict:
    """Bounds, counts, frame, materials and the hashed dependency closure of one OBJ inside pack_root."""
    pack_root = os.path.abspath(pack_root)
    path = _inside(pack_root, pack_root, os.path.relpath(os.path.abspath(path), pack_root), "obj")
    v = vt = vn = faces = triangles = 0
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    mtllib, used = None, []
    for n, line in enumerate(_read(path).splitlines(), 1):
        parts = line.split("#", 1)[0].split()
        if not parts:
            continue
        key, args, where = parts[0], parts[1:], f"{path}:{n}"
        if key not in OBJ_DIRECTIVES:
            raise ObjMeshError(f"{where}: unsupported OBJ directive {key!r}")
        if key == "v":
            p = _floats(args, 3, 4, where)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
            v += 1
        elif key == "vt":
            _floats(args, 2, 3, where)
            vt += 1
        elif key == "vn":
            _floats(args, 3, 3, where)
            vn += 1
        elif key == "f":
            if not 3 <= len(args) <= MAX_FACE_VERTICES:
                raise ObjMeshError(f"{where}: a face needs 3-{MAX_FACE_VERTICES} vertices")
            for corner in args:
                refs = corner.split("/")
                if len(refs) > 3 or not refs[0]:
                    raise ObjMeshError(f"{where}: bad face corner {corner!r}")
                _index(refs[0], v, where)
                if len(refs) > 1 and refs[1]:
                    _index(refs[1], vt, where)
                if len(refs) > 2 and refs[2]:
                    _index(refs[2], vn, where)
            faces += 1
            triangles += len(args) - 2
        elif key == "mtllib":
            if mtllib is not None or len(args) != 1:
                raise ObjMeshError(f"{where}: one mtllib with one file name")
            mtllib = _inside(pack_root, os.path.dirname(path), args[0], f"{where}: mtllib")
        elif key == "usemtl":
            if len(args) != 1:
                raise ObjMeshError(f"{where}: usemtl needs one name")
            if args[0] not in used:
                used.append(args[0])
        if v > MAX_VERTICES or faces > MAX_FACES:
            raise ObjMeshError(f"{path}: more than {MAX_VERTICES} vertices or {MAX_FACES} faces")
    if v == 0 or faces == 0 or any(hi[i] - lo[i] <= 0 for i in range(3)):
        raise ObjMeshError(f"{path}: needs vertices, faces and a positive extent on every axis")
    warnings, materials, textures = [], {}, {}
    mtl = None
    if mtllib is None:
        warnings.append("no mtllib: drawn with the fallback material")
    elif not os.path.isfile(mtllib):
        warnings.append(f"mtllib {os.path.basename(mtllib)} is missing: drawn with the fallback material")
    else:
        mtl = {"path": mtllib, "sha256": _sha256(mtllib)}
        defined = parse_mtl(mtllib, pack_root)
        for name in used:
            m = defined.get(name)
            if m is None:
                warnings.append(f"material {name!r} is not in the MTL: fallback material")
                continue
            tex = m["texture"]
            if tex and not os.path.isfile(tex):
                warnings.append(f"material {name!r}: texture {os.path.basename(tex)} is missing: drawn untextured")
                tex = None
            if tex:
                textures[tex] = _sha256(tex)
            materials[name] = {"albedo": m["albedo"], "texture": tex}
    deps = [{"path": path, "sha256": _sha256(path)}] + ([mtl] if mtl else []) + \
        [{"path": t, "sha256": h} for t, h in sorted(textures.items())]
    closure = hashlib.sha256("".join(f"{os.path.relpath(d['path'], pack_root)}\0{d['sha256']}\n"
                                     for d in deps).encode()).hexdigest()
    return {"asset": asset_ref, "kind": "mesh_3d", "format": "obj",
            "aabb_min": [round(x, 6) + 0.0 for x in lo], "aabb_max": [round(x, 6) + 0.0 for x in hi],
            "size_m": [round(hi[i] - lo[i], 6) for i in range(3)], "authored_height_m": round(hi[1] - lo[1], 6),
            **FRAME, "vertices": v, "faces": faces, "triangles": triangles,
            "has_uv": vt > 0, "has_normals": vn > 0, "materials": materials, "fallback_material": FALLBACK_MATERIAL,
            "obj": deps[0], "mtl": mtl, "textures": deps[1 + bool(mtl):], "closure_sha256": closure,
            "compatibility": "ok" if not warnings else "ok_with_fallbacks", "warnings": warnings,
            "limits": {"max_file_bytes": MAX_FILE_BYTES, "max_vertices": MAX_VERTICES, "max_faces": MAX_FACES}}
