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


class SceneEmitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="codex_scenes_")
        self.pack = os.path.join(self.tmp, "pack")
        os.makedirs(os.path.join(self.pack, "c"))
        for name in ("wall.png", "c/hero.png"):
            open(os.path.join(self.pack, name), "wb").write(b"png")
        json.dump({"frames": {"0": {"frame": {"x": 0, "y": 0, "w": 9, "h": 12}},
                              "1": {"frame": {"x": 9, "y": 0, "w": 9, "h": 12}}}},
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


if __name__ == "__main__":
    unittest.main()
