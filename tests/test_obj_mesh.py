"""codex/obj_mesh.py and its wiring: a Trixel OBJ is measured, pinned (OBJ + MTL + textures), refused when unsafe,
placed by Trixel as mesh_3d, registered with its closure, and described for Dragon."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import tempfile
import unittest

from codex import obj_mesh
from codex.construct import ConstructionError, construct, sprite_metrics
from tests.test_construct import BLOCK, ENGAIN, REF, TRIXEL

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
                    "0000000d49444154789c6360f8cf000000030101005b2c9e2f0000000049454e44ae426082")
OBJ = """mtllib parts/m.mtl
o box
v 10 0 -5
v 12 0 -5
v 12 3 -5
v 10 3 -5
v 10 0 -4
vt 0 0
vt 1 0
vt 1 1
usemtl skin
f 1/1 2/2 3/3
f 1/1 3/3 4/3 5/1
"""
MTL = "newmtl skin\nKd 1 1 1\nillum 1\nmap_Kd ../tex/skin.png\n"


def _pack(root, obj=OBJ, mtl=MTL):
    for d in ("parts", "tex"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    open(os.path.join(root, "box.obj"), "w").write(obj)
    if mtl is not None:
        open(os.path.join(root, "parts", "m.mtl"), "w").write(mtl)
    open(os.path.join(root, "tex", "skin.png"), "wb").write(PNG)
    return os.path.join(root, "box.obj")


class ObjMesh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="codex_obj_")
        self.pack = os.path.join(self.tmp, "pack")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_measures_and_pins_the_whole_closure(self):
        d = obj_mesh.describe(_pack(self.pack), self.pack, "trixel:box.obj")
        self.assertEqual((d["aabb_min"], d["aabb_max"], d["size_m"]), ([10, 0, -5], [12, 3, -4], [2, 3, 1]))
        self.assertEqual((d["vertices"], d["faces"], d["triangles"], d["has_uv"], d["has_normals"]), (5, 2, 3, True, False))
        self.assertEqual([os.path.relpath(x["path"], self.pack) for x in [d["obj"], d["mtl"], *d["textures"]]],
                         ["box.obj", "parts/m.mtl", "tex/skin.png"])
        self.assertEqual(d["textures"][0]["sha256"], hashlib.sha256(PNG).hexdigest())
        self.assertEqual((d["pivot"], d["up"], d["units"], d["compatibility"]), ("aabb_bottom_center", "+y", "m", "ok"))
        before = d["closure_sha256"]
        open(os.path.join(self.pack, "tex", "skin.png"), "ab").write(b"\0")   # only the texture changes
        self.assertNotEqual(obj_mesh.describe(os.path.join(self.pack, "box.obj"), self.pack)["closure_sha256"], before)

    def test_missing_mtl_or_material_falls_back_and_says_so(self):
        d = obj_mesh.describe(_pack(self.pack, mtl=None), self.pack)
        self.assertEqual((d["mtl"], d["compatibility"]), (None, "ok_with_fallbacks"))
        self.assertIn("fallback material", d["warnings"][0])
        d = obj_mesh.describe(_pack(self.pack, mtl="newmtl other\nKd 1 0 0\n"), self.pack)
        self.assertIn("'skin' is not in the MTL", d["warnings"][0])

    def test_refuses_unsafe_or_malformed_files(self):
        cases = {
            "unsupported OBJ directive": OBJ + "call evil.obj\n",
            "out of range": OBJ + "f 1 2 99\n",
            "bad index": OBJ + "f 1 x 3\n",
            "a face needs": OBJ + "f 1 2\n",
            "not a finite number": OBJ + "v nan 0 0\n",
            "outside the asset pack": OBJ.replace("parts/m.mtl", "../../etc/m.mtl"),
            "must be a relative path": OBJ.replace("parts/m.mtl", "/etc/m.mtl"),
        }
        for message, text in cases.items():
            with self.subTest(message):
                self.assertRaisesRegex(obj_mesh.ObjMeshError, message, obj_mesh.describe, _pack(self.pack, obj=text), self.pack)
        for message, mtl in {"unsupported MTL directive": MTL + "map_Bump x.png\n",
                             "outside the asset pack": MTL.replace("../tex/skin.png", "../../x.png"),
                             "must be a .png": MTL.replace("skin.png", "skin.tga")}.items():
            with self.subTest(message):
                self.assertRaisesRegex(obj_mesh.ObjMeshError, message, obj_mesh.describe, _pack(self.pack, mtl=mtl), self.pack)
        path = _pack(self.pack)
        os.rename(os.path.join(self.pack, "tex"), os.path.join(self.tmp, "real_tex"))
        os.symlink(os.path.join(self.tmp, "real_tex"), os.path.join(self.pack, "tex"))
        self.assertRaisesRegex(obj_mesh.ObjMeshError, "symlink", obj_mesh.describe, path, self.pack)

    def test_refuses_oversized_meshes(self):
        old = obj_mesh.MAX_VERTICES
        obj_mesh.MAX_VERTICES = 4
        try:
            self.assertRaisesRegex(obj_mesh.ObjMeshError, "more than 4 vertices", obj_mesh.describe, _pack(self.pack), self.pack)
        finally:
            obj_mesh.MAX_VERTICES = old

    def test_construct_measures_an_obj_as_mesh_3d_and_refuses_a_region(self):
        _pack(self.pack)
        st = {"id": "m", "asset": "trixel:box.obj"}
        self.assertEqual(sprite_metrics(st, {"trixel": self.pack}),
                         {"kind": "mesh_3d", "aabb_min": [10, 0, -5], "aabb_max": [12, 3, -4]})
        self.assertRaisesRegex(ConstructionError, "a mesh has none", sprite_metrics, {**st, "region": [0, 0, 1, 1]},
                               {"trixel": self.pack})


@unittest.skipUnless(os.path.isdir(ENGAIN) and os.path.isdir(TRIXEL), "EngAIn or trixel3.2d not on this machine")
class MeshPlacement(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="codex_objp_")
        self.pack = os.path.join(self.tmp, "pack")
        _pack(self.pack)
        os.makedirs(os.path.join(self.tmp, "vault", "Environments"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def place(self, presentation):
        block = copy.deepcopy(BLOCK)
        block["objects"][0].update(kit_structure="m", presentation=presentation,
                                   dimensions_m={"width": 1, "height": 6, "depth": 1})
        note = {"id": REF, "category": "environment", "basis": "design", "title": "Env · dunes", "spatial": block,
                "structures": [{"id": "m", "kind": "prop", "asset": "trixel:box.obj", "at": [-20, 0], "size": [1, 6]}]}
        import yaml
        open(os.path.join(self.tmp, "vault", "Environments", "dunes.md"), "w").write(
            "---\n" + yaml.safe_dump(note) + "---\n")
        return construct(os.path.join(self.tmp, "vault"), REF, manuscript_root=self.tmp, engain_root=ENGAIN,
                         trixel_root=TRIXEL, asset_packs={"trixel": self.pack})

    def test_trixel_scales_the_mesh_uniformly_to_the_physical_height(self):
        (p,) = self.place({"type": "mesh"})["placement"]["placements"]
        self.assertEqual((p["asset_kind"], p["scale"]), ("mesh_3d", [2.0, 2.0, 2.0]))
        self.assertEqual(p["visual_size_m"], [4.0, 6.0, 2.0])     # drawn 6 m tall, proportions kept
        self.assertEqual(p["dimensions_m"], [1, 6, 1])            # the collider keeps the physical size

    def test_a_mesh_asset_needs_presentation_mesh(self):
        self.assertRaisesRegex(ConstructionError, "presentation.type must be mesh", self.place,
                               {"type": "billboard", "axis": "y"})


class RegistryEntry(unittest.TestCase):
    def test_a_mesh_structure_registers_its_pinned_closure(self):
        from codex.scenes import emit_scenes
        from tests.test_scenes import A, B, env
        tmp = tempfile.mkdtemp(prefix="codex_objr_")
        try:
            _pack(os.path.join(tmp, "pack"))
            open(os.path.join(tmp, "pack", "hero.png"), "wb").write(PNG)
            mesh = {"id": "pillar", "kind": "prop", "asset": "trixel:box.obj", "at": [1, 1], "size": [1, 3]}
            export = {"asset_packs": {"trixel": os.path.join(tmp, "pack")}, "temporary_asset_packs": [],
                      "content_sha256": "x", "records": [
                          {"record_ref": "proposed.char.hero", "category": "character", "title": "Hero",
                           "document_ref": {"path": "Hero.md"}, "properties": {"asset_sprite_run": "trixel:hero.png"}},
                          env(A, B, [mesh]), env(B, A, [dict(mesh)])]}
            emit_scenes(export, "proposed.char.hero", "res://kit", os.path.join(tmp, "out"))
            entities = json.load(open(os.path.join(tmp, "out", "assets.manifest.json")))["entities"]
            entry = next(v for k, v in entities.items() if k.endswith("__pillar"))
            self.assertIsNone(entry["codex"]["texture"])
            self.assertEqual(entry["mesh"]["closure_sha256"],
                             obj_mesh.describe(os.path.join(tmp, "pack", "box.obj"), os.path.join(tmp, "pack"))["closure_sha256"])
            self.assertEqual(len(entry["mesh"]["textures"]), 1)
        finally:
            shutil.rmtree(tmp)


class DescribeForDragon(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("dragon_validate", os.path.join(
            os.path.dirname(__file__), "..", "tools", "environment-spatial", "dragon_validate.py"))
        self.dv = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.dv)
        self.tmp = tempfile.mkdtemp(prefix="codex_objd_")
        _pack(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_describe_asset_names_every_file_by_pack_ref(self):
        d = self.dv.describe_asset("trixel:box.obj", {"trixel": self.tmp})
        self.assertTrue(d["ok"])
        self.assertEqual([d["obj"]["path"], d["mtl"]["path"], d["textures"][0]["path"]],
                         ["trixel:box.obj", "trixel:parts/m.mtl", "trixel:tex/skin.png"])
        self.assertEqual((d["materials"]["skin"]["texture"], d["presentation"]), ("trixel:tex/skin.png", "mesh"))
        self.assertNotIn(self.tmp, json.dumps(d))
        self.assertEqual(self.dv.describe_asset("trixel:tex/skin.png", {"trixel": self.tmp})["pixel_size"], [1, 1])
        self.assertFalse(self.dv.describe_asset("trixel:../x.obj", {"trixel": self.tmp})["ok"])

    def test_fit_warning_only_past_the_tolerance_and_never_for_sprite_depth(self):
        self.assertIsNone(self.dv.fit_warning({"visual_size_m": [2.6, 6.2, 2.7], "dimensions_m": [2.6, 6.2, 2.6]}))
        self.assertIn("x 4.05 m drawn vs 2.60 m physical", self.dv.fit_warning(
            {"visual_size_m": [4.05, 6.2, 4.05], "dimensions_m": [2.6, 6.2, 2.6]}))
        self.assertIsNone(self.dv.fit_warning({"visual_size_m": [2.6, 6.2, 0.0], "dimensions_m": [2.6, 6.2, 2.6]}))


if __name__ == "__main__":
    unittest.main()
