"""codex/sprite_sheet.py: Aseprite exports (made by the real Aseprite CLI, tests/fixtures/sprite_anim) -> animations."""
from __future__ import annotations

import json
import os
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from codex import scenes, sprite_sheet as ss  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "sprite_anim")


def _copy(tmp: str, stem: str, new: str | None = None, data: bool = True) -> str:
    new = new or stem
    shutil.copy(os.path.join(FIX, stem + ".png"), os.path.join(tmp, new + ".png"))
    if data:
        shutil.copy(os.path.join(FIX, stem + ".json"), os.path.join(tmp, new + ".json"))
    return os.path.join(tmp, new + ".png")


class AsepriteExports(unittest.TestCase):
    def test_horizontal_strip_tags_durations_and_facings(self) -> None:
        d = ss.read(os.path.join(FIX, "strip.png"))
        self.assertEqual(d["contract"], ss.CONTRACT)
        self.assertEqual((d["frame_size"], len(d["frames"]), d["tags_source"]), ([12, 20], 8, "aseprite"))
        self.assertEqual(d["frames"][3], {"rect": [36, 0, 12, 20], "offset": [0, 0], "duration_ms": 100})
        by = {a["name"]: a for a in d["animations"]}
        self.assertEqual((by["walk_right"]["action"], by["walk_right"]["facing"], by["walk_right"]["frames"]),
                         ("walk", "right", [2, 3, 4, 5]))
        self.assertEqual((by["idle_down"]["facing"], by["attack"]["facing"]), ("down", None))
        self.assertTrue(by["walk_right"]["loop"])
        self.assertFalse(by["attack"]["loop"])                       # repeat "1": plays once
        self.assertEqual((d["anchor_px"], d["anchor_source"]), ([6.0, 20.0], "frame_bottom_center"))
        self.assertFalse(d["needs_tags"])

    def test_trimmed_grid_keeps_one_frame_size_and_the_anchor_slice(self) -> None:
        d = ss.read(os.path.join(FIX, "grid_trimmed.png"))
        self.assertEqual(d["frame_size"], [16, 24])
        self.assertTrue(any(f["rect"][1] > 0 for f in d["frames"]))   # a second row of the grid
        self.assertTrue(all(f["rect"][2] < 16 for f in d["frames"]))   # trimmed cells...
        self.assertTrue(all(f["offset"][0] > 0 for f in d["frames"]))  # ...placed back inside the 16x24 frame
        self.assertEqual([f["duration_ms"] for f in d["frames"]], [50, 100, 150, 200, 250, 300])
        walk = next(a for a in d["animations"] if a["name"] == "walk_right")
        self.assertEqual((walk["direction"], walk["frames"], walk["loop"]), ("pingpong", [2, 3, 4, 5, 4, 3], False))
        self.assertEqual((d["anchor_px"], d["anchor_source"]), ([8.0, 23.0], "slice:anchor"))

    def test_the_artists_names_compass_points_and_hyphens(self) -> None:
        by = {a["name"]: a for a in ss.read(os.path.join(FIX, "compass.png"))["animations"]}
        self.assertEqual({n: (a["action"], a["facing"]) for n, a in by.items()},
                         {"idle": ("idle", None), "walk_east": ("walk", "right"), "walk_south-east": ("walk", "down_right"),
                          "walk_north": ("walk", "up"), "fist-charge": ("fist_charge", None)})

    def test_directions_expand_without_repeating_the_turn_frames(self) -> None:
        self.assertEqual(ss._sequence(0, 3, "reverse"), [3, 2, 1, 0])
        self.assertEqual(ss._sequence(0, 3, "pingpong_reverse"), [3, 2, 1, 0, 1, 2])
        self.assertEqual(ss._sequence(4, 4, "pingpong"), [4])


class NoGuessing(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"sprite_sheet_{os.getpid()}_{id(self)}")
        os.makedirs(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, name: str, obj) -> None:
        with open(os.path.join(self.tmp, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh)

    def test_a_png_without_metadata_needs_tags_and_gets_no_frames(self) -> None:
        d = ss.read(os.path.join(FIX, "plain_strip.png"))
        self.assertEqual((d["needs_tags"], d["frames"], d["animations"], d["frame_size"]), (True, [], [], None))
        self.assertEqual(ss.main([os.path.join(FIX, "plain_strip.png")]), 3)

    def test_an_export_without_tags_has_frames_but_no_animations(self) -> None:
        png = _copy(self.tmp, "strip", "untagged")
        data = json.load(open(png[:-4] + ".json"))
        data["meta"]["frameTags"] = []
        self._write("untagged.json", data)
        d = ss.read(png)
        self.assertEqual((len(d["frames"]), d["animations"], d["needs_tags"]), (8, [], True))

    def test_the_owners_ranges_for_a_plain_strip(self) -> None:
        png = _copy(self.tmp, "strip", "owner", data=False)
        self._write("owner.tags.json", {"frame_size": [12, 20], "duration_ms": 80,
                                        "frameTags": [{"name": "run_left", "from": 4, "to": 7}]})
        d = ss.read(png)
        self.assertEqual((len(d["frames"]), d["frames"][5]["rect"], d["frames"][5]["duration_ms"]), (8, [60, 0, 12, 20], 80))
        self.assertEqual((d["tags_source"], d["animations"][0]["facing"], d["animations"][0]["frames"]),
                         ("owner_ranges", "left", [4, 5, 6, 7]))

    def test_refusals(self) -> None:
        def refused(stem_obj: dict | None, tags: dict | None, match: str, base: str = "strip") -> None:
            name = f"r{len(os.listdir(self.tmp))}"
            png = _copy(self.tmp, base, name, data=stem_obj is not None)
            if stem_obj is not None:
                self._write(name + ".json", stem_obj)
            if tags is not None:
                self._write(name + ".tags.json", tags)
            with self.assertRaisesRegex(ss.SpriteSheetError, match):
                ss.read(png)

        good = json.load(open(os.path.join(FIX, "strip.json")))
        frames = list(good["frames"].values())

        def variant(**meta) -> dict:
            return {"frames": json.loads(json.dumps(frames)), "meta": {**good["meta"], **meta}}

        stale = variant(size={"w": 485, "h": 101})
        refused(stale, None, "export them together")
        off = variant()
        off["frames"][7]["frame"]["x"] = 90
        refused(off, None, "outside")
        mixed = variant()
        mixed["frames"][2]["sourceSize"] = {"w": 13, "h": 20}
        mixed["frames"][2]["spriteSourceSize"]["w"] = 12
        refused(mixed, None, "same size")
        rot = variant()
        rot["frames"][0]["rotated"] = True
        refused(rot, None, "rotated")
        refused(variant(frameTags=[{"name": "walk", "from": 6, "to": 9}]), None, r"frames 0\.\.7")
        refused(variant(frameTags=[{"name": "Walk Left", "from": 0, "to": 1}]), None, "lowercase")
        refused(variant(frameTags=[{"name": "idle", "from": 0, "to": 1}, {"name": "idle", "from": 2, "to": 3}]),
                None, "twice")
        refused(variant(frameTags=[{"name": "idle", "from": 0, "to": 1, "direction": "sideways"}]), None, "direction")
        refused(variant(frameTags=[{"name": "south-east", "from": 0, "to": 1}]), None, "names only a facing")
        refused(variant(frameTags=[{"name": "walk_east", "from": 0, "to": 1}, {"name": "walk_right", "from": 2, "to": 3}]),
                None, "second walk facing right")
        refused(variant(), {"frameTags": [{"name": "idle", "from": 0, "to": 1}]}, "both")
        refused(variant(frameTags=[]), {"frame_size": [12, 20], "duration_ms": 50}, "only for a PNG")
        refused(None, {"frame_size": [11, 20], "duration_ms": 50, "frameTags": []}, "divide")
        refused(None, {"frameTags": [{"name": "idle", "from": 0, "to": 1}]}, "frame_size")
        refused(variant(slices=[{"name": "anchor", "keys": [{"frame": 0, "bounds": {"x": 0, "y": 0, "w": 12, "h": 20}}]}]),
                None, "no pivot")


class CompiledIntoThePlayer(unittest.TestCase):
    def test_the_player_entry_carries_the_animation_or_reports_the_sheet(self) -> None:
        errors: list = []
        entry = scenes._sprite_frames(os.path.join(FIX, "strip.png"), "proposed.char.x", errors)
        self.assertEqual((errors, entry["frames"], entry["frame_w"], entry["frame_h"]), ([], 8, 12, 20))
        self.assertEqual(entry["animation"]["contract"], ss.CONTRACT)
        self.assertEqual(scenes._sprite_frames(os.path.join(FIX, "plain_strip.png"), "w", errors), {"frames": 1})
        self.assertEqual(errors, [])
        tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"sprite_stale_{os.getpid()}")
        os.makedirs(tmp, exist_ok=True)
        try:
            png = _copy(tmp, "strip", "stale")
            data = json.load(open(png[:-4] + ".json"))
            data["meta"]["size"] = {"w": 485, "h": 101}
            with open(png[:-4] + ".json", "w") as fh:
                json.dump(data, fh)
            self.assertEqual(scenes._sprite_frames(png, "proposed.char.mika: asset_sprite_run", errors), {"frames": 1})
            self.assertTrue(errors and errors[0].startswith("proposed.char.mika: asset_sprite_run: ") and "export them together" in errors[0])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class DescribeForDragon(unittest.TestCase):
    def test_describe_asset_lists_a_sheets_animations_or_what_is_missing(self) -> None:
        sys.path.insert(0, os.path.join(ROOT, "tools", "environment-spatial"))
        import dragon_validate as dv
        packs = {"fx": os.path.join(ROOT, "tests", "fixtures")}
        a = dv.describe_asset("fx:sprite_anim/strip.png", packs)["animation"]
        self.assertEqual((a["ok"], a["metadata"], a["frame_size"], a["frame_count"]),
                         (True, "fx:sprite_anim/strip.json", [12, 20], 8))
        walk = next(x for x in a["animations"] if x["name"] == "walk_right")
        self.assertEqual((walk["action"], walk["facing"], walk["frames"], walk["duration_ms"], walk["loop"]),
                         ("walk", "right", [2, 5], 400, True))
        none = dv.describe_asset("fx:sprite_anim/plain_strip.png", packs)["animation"]
        self.assertEqual((none["animations"], none["frame_size"]), ([], None))
        self.assertIn("plain_strip.tags.json", none["missing"])


if __name__ == "__main__":
    unittest.main()
