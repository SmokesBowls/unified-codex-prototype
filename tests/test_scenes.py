"""codex/scenes.py: environment layouts -> EngAIn scene docs + asset pack. Self-contained (temp dirs only).

Run from the workspace root:  python3 -m pytest -q -p no:cacheprovider tests/test_scenes.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, ROOT)

from codex.scenes import emit_scenes  # noqa: E402

A, B = "proposed.loc.yard#environment", "proposed.loc.hall#environment"


def env(ref, other, structures):
    return {"record_ref": ref, "category": "environment", "title": ref, "document_ref": {"path": f"{ref}.md"},
            "properties": {"location": ref.split("#")[0], "extent": [10, 8], "connects_to": [other],
                           "structures": structures,
                           "entrances": [{"id": "door", "at": [0, -3], "size": [1, 1], "to": other, "arrive": [0, -1]}]}}


def _png(path: str, w: int, h: int) -> None:
    """A valid w x h transparent RGBA PNG (stdlib only)."""
    import struct
    import zlib
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x00" * (4 * w) for _ in range(h))
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                 + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class SceneEmitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="codex_scenes_")
        self.pack = os.path.join(self.tmp, "pack")
        os.makedirs(os.path.join(self.pack, "c"))
        open(os.path.join(self.pack, "wall.png"), "wb").write(b"png")
        _png(os.path.join(self.pack, "c/hero.png"), 18, 12)   # a sheet the Aseprite JSON below describes
        json.dump({"frames": {"0": {"frame": {"x": 0, "y": 0, "w": 9, "h": 12}, "duration": 100},
                              "1": {"frame": {"x": 9, "y": 0, "w": 9, "h": 12}, "duration": 100}},
                   "meta": {"size": {"w": 18, "h": 12}, "frameTags": [{"name": "walk", "from": 0, "to": 1}]}},
                  open(os.path.join(self.pack, "c/hero.json"), "w"))
        wall = {"id": "wall", "kind": "wall", "asset": "temp:wall.png", "at": [2, -4], "size": [4, 2]}
        self.export = {
            "asset_packs": {"temp": self.pack}, "temporary_asset_packs": ["temp"], "content_sha256": "x1",
            "records": [
                {"record_ref": "proposed.char.hero", "category": "character", "title": "Hero",
                 "document_ref": {"path": "Hero.md"}, "properties": {"asset_sprite_run": "temp:c/hero.png"}},
                env(A, B, [wall]), env(B, A, [dict(wall)]),
                {"record_ref": "proposed.loc.empty#environment", "category": "environment", "title": "empty",
                 "document_ref": {"path": "e.md"}, "properties": {"structures": []}},
            ]}
        self.out = os.path.join(self.tmp, "out")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def emit(self):
        return emit_scenes(self.export, "proposed.char.hero", "res://kit", self.out)

    def test_two_connected_scenes_with_player_exits_and_pack(self):
        res = self.emit()
        self.assertTrue(res["ok"], res)
        self.assertEqual(sorted(res["scenes"]), ["scene.codex_hall", "scene.codex_yard"])
        self.assertEqual(res["skipped"], ["proposed.loc.empty#environment"])
        doc = json.load(open(os.path.join(self.out, "scenes", "scene.codex_yard.json")))
        by_id = {e["entity_id"]: e for e in doc["entities"]}
        # ground [x, z] -> EngAIn's z-up authored position {x, y: z, z: 0}
        self.assertEqual(by_id["yard__wall"]["position"], {"x": 2.0, "y": -4.0, "z": 0.0})
        self.assertEqual(by_id["char__hero"]["position"], {"x": 0.0, "y": -1.0, "z": 0.0})  # first arrive point
        manifest = json.load(open(os.path.join(self.out, "assets.manifest.json")))
        self.assertEqual(manifest["spec_version"], "engain.assets_manifest.v1")
        wall = manifest["entities"]["yard__wall"]
        self.assertEqual((wall["mode"], wall["path"]), ("scene", "res://kit/codex_piece.tscn"))
        self.assertEqual(wall["codex"]["texture"], os.path.join(self.pack, "wall.png"))
        self.assertTrue(wall["codex"]["temporary"])
        door = manifest["entities"]["yard__door"]["codex"]
        self.assertEqual((door["kind"], door["to_scene"], door["to_env"]), ("exit", "scene.codex_hall", B))
        hero = manifest["entities"]["char__hero"]
        self.assertEqual((hero["path"], hero["codex"]["frames"]), ("res://kit/codex_player.tscn", 2))
        index = json.load(open(os.path.join(self.out, "scene_index.json")))["scenes"]
        self.assertTrue(all(os.path.isfile(s["file"]) for s in index))
        top = json.load(open(os.path.join(self.out, "engain.manifest.json")))
        self.assertEqual(top["active"], {"asset_pack": "codex", "scene_library": "codex"})

    @unittest.skipUnless(shutil.which("aseprite"), "the aseprite command is not installed")
    def test_an_aseprite_source_is_exported_to_png_outside_the_pack(self):
        import subprocess
        from codex.construct import image_size
        src = os.path.join(self.tmp, "src.png")       # a 6x10 RGBA PNG, saved as .aseprite by Aseprite itself
        import struct, zlib
        raw = b"".join(b"\x00" + b"\xff\x00\x00\xff" * 6 for _ in range(10))
        chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        open(src, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 6, 10, 8, 6, 0, 0, 0))
                              + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        ase = os.path.join(self.pack, "pillar.aseprite")
        subprocess.run(["aseprite", "-b", src, "--save-as", ase], check=True, capture_output=True)
        self.assertEqual(image_size(ase), (6, 10))
        before = sorted(os.listdir(self.pack))
        self.export["records"][1]["properties"]["structures"].append(
            {"id": "pillar", "kind": "prop", "asset": "temp:pillar.aseprite", "at": [0, 0], "size": [1, 2]})
        res = self.emit()
        self.assertTrue(res["ok"], res)
        tex = json.load(open(os.path.join(self.out, "assets.manifest.json")))["entities"]["yard__pillar"]["codex"]["texture"]
        self.assertTrue(tex.startswith(os.path.join(self.out, "aseprite", "pillar-")) and tex.endswith(".png"), tex)
        self.assertEqual(image_size(tex), (6, 10))
        self.assertEqual(sorted(os.listdir(self.pack)), before)       # the asset pack is never written

    def test_asset_paths_may_hold_inner_spaces_only(self):
        from codex.compile import ASSET_REF
        self.assertEqual(ASSET_REF.match("temp:characters/New Folder/c.aseprite")["path"], "characters/New Folder/c.aseprite")
        for bad in ("temp: c.png", "temp:c.png ", "temp:a\tb.png", "temp:a\nb.png", "temp:a:b.png", "temp:"):
            self.assertIsNone(ASSET_REF.match(bad), bad)

    def test_missing_asset_and_unconnected_exit_write_nothing(self):
        self.export["records"][1]["properties"]["structures"][0]["asset"] = "temp:nope.png"
        self.export["records"][2]["properties"]["entrances"][0]["to"] = "proposed.loc.elsewhere#environment"
        res = self.emit()
        self.assertFalse(res["ok"])
        self.assertTrue(any("asset not found" in e for e in res["errors"]), res["errors"])
        self.assertTrue(any("must be one of connects_to" in e for e in res["errors"]), res["errors"])
        self.assertFalse(os.path.exists(self.out))

    def test_player_must_be_a_character(self):
        with self.assertRaises(ValueError):
            emit_scenes(self.export, A, "res://kit", self.out)

    # --- cast scenes: one capsule per cast character, linked to its record ---
    def cast_export(self):
        ground = {"id": "ground", "kind": "ground", "asset": "temp:wall.png", "at": [0, 0], "size": [10, 8],
                  "region": [0, 0, 16, 16], "tile": 1.5}
        self.export["records"][1]["properties"]["structures"].append(ground)
        for name, prof in (("ana", True), ("bram", False)):
            self.export["records"].append({"record_ref": f"proposed.char.{name}", "category": "character",
                                           "title": name.title(), "document_ref": {"path": f"{name}.md"},
                                           "properties": {"profile": {}} if prof else {}})
        return [{"label": "036", "cast": [{"record_ref": "proposed.char.ana"}, {"record_ref": "proposed.char.bram"},
                                          {"record_ref": "proposed.char.hero"}]}]

    def test_cast_scene_has_a_capsule_per_character_and_the_player(self):
        res = emit_scenes(self.export, "proposed.char.hero", "res://kit", self.out, self.cast_export(), A)
        self.assertTrue(res["ok"], res)
        self.assertIn("scene.codex_cast_036", res["scenes"])
        doc = json.load(open(os.path.join(self.out, "scenes", "scene.codex_cast_036.json")))
        by_type = {}
        for e in doc["entities"]:
            by_type.setdefault(e["type"], []).append(e)
        self.assertEqual([e["name"] for e in by_type["character"]], ["Ana", "Bram"])   # the player is not a capsule
        self.assertEqual([e["codex_record_ref"] for e in by_type["character"]], ["proposed.char.ana", "proposed.char.bram"])
        self.assertEqual(len(by_type["player"]), 1)
        self.assertEqual(len(by_type["ground"]), 1)
        pack = json.load(open(os.path.join(self.out, "assets.manifest.json")))["entities"]
        ana = pack["cast_036__ana"]
        self.assertEqual(ana["mode"], "procedural_capsule")
        self.assertEqual((ana["codex"]["record_ref"], ana["codex"]["profile"]), ("proposed.char.ana", True))
        self.assertFalse(pack["cast_036__bram"]["codex"]["profile"])
        self.assertEqual(pack["cast_036__ground"]["codex"]["region"], [0, 0, 16, 16])

    def test_cast_member_must_be_a_character_record(self):
        casts = self.cast_export()
        casts[0]["cast"].append({"record_ref": "proposed.char.nobody"})
        res = emit_scenes(self.export, "proposed.char.hero", "res://kit", self.out, casts, A)
        self.assertFalse(res["ok"])
        self.assertTrue(any("proposed.char.nobody is not a character record" in e for e in res["errors"]), res)


    def test_discovery_packet_is_embedded_only_in_its_own_scene(self):
        disc = os.path.join(self.tmp, "disc")
        os.makedirs(disc)
        json.dump({"scene_id": "scene.codex_yard", "manuscript": [{"line": 3, "text": "x"}]},
                  open(os.path.join(disc, "scene.codex_yard.discovery.json"), "w"))
        res = emit_scenes(self.export, "proposed.char.hero", "res://kit", self.out, discovery_dir=disc)
        self.assertEqual(res["discovery"], ["scene.codex_yard"])
        yard = json.load(open(os.path.join(self.out, "scenes", "scene.codex_yard.json")))
        hall = json.load(open(os.path.join(self.out, "scenes", "scene.codex_hall.json")))
        self.assertEqual(yard["codex"]["discovery"]["manuscript"][0]["line"], 3)
        self.assertNotIn("discovery", hall["codex"])

    def test_discovery_packet_for_another_scene_writes_nothing(self):
        disc = os.path.join(self.tmp, "disc")
        os.makedirs(disc)
        json.dump({"scene_id": "scene.codex_hall"}, open(os.path.join(disc, "scene.codex_yard.discovery.json"), "w"))
        res = emit_scenes(self.export, "proposed.char.hero", "res://kit", self.out, discovery_dir=disc)
        self.assertFalse(res["ok"])
        self.assertFalse(os.path.exists(self.out))


if __name__ == "__main__":
    unittest.main()
