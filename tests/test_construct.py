"""codex/construct.py: spatial block -> WorldField authored field + terrain scene doc (needs EngAIn and trixel3.2d)."""
import copy
import json
import os
import tempfile
import unittest

import yaml

from codex.construct import ConstructionError, construct

ENGAIN = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn"
TRIXEL = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/trixel3.2d"
REF = "test.loc.dunes#environment"


def region(id, form, center, radius, height, surface="sand"):
    return {"id": id, "form": form, "center": center, "radius_m": radius, "height_m": height, "roughness": 0.2,
            "surface": surface, "basis": "design"}


BLOCK = {
    "contract": "codex.environment_spatial.v1", "status": "proposed",
    "measurement_basis": {"basis_id": "pyroclast_10m", "basis_status": "provisional"},
    "bounds_m": {"width": 64, "depth": 32, "height": 20}, "construction": "terrain_field",
    "materials": {"sand": {"recipe": "desert.arid_flats", "fit": "exact"},
                  "rock": {"recipe": "mountain.rocky_ridge", "fit": "exact"}},
    "terrain": {"profile": "arid_desert", "regions": [region("yard", "flat", [-20, 0], 8, 0),
                                                      region("dune", "mound", [16, 0], 10, 2)]},
    "objects": [{"id": "crate", "kit_structure": None, "dimensions_m": {"width": 1, "height": 1, "depth": 1},
                 "anchor": "bottom_center", "position_xz": [-20, 0],
                 "placement": {"mode": "upright", "on": "yard", "rotation_y_deg": 0, "ground_snap": True,
                               "max_slope_deg": 10, "clearance_m": 0.5},
                 "presentation": {"type": "billboard", "axis": "y"}, "collision": {"shape": "box"}, "basis": "design"}],
}


LIMITS = {"wall_thickness_m": 0.5, "max_walk_slope_deg": 30, "max_riser_m": 0.35, "min_tread_m": 0.25,
          "joint_tolerance_m": 0.01}
WALL = {"id": "yard_wall", "kind": "wall", "surface": "rock", "at": [-20, 1.5, -6],
        "size_m": {"width": 8, "depth": 0.5, "height": 3}, "basis": "design"}


def with_door(block):
    """A hollow hut round the crate, with a door in its south wall."""
    block["construction_limits"] = dict(LIMITS)
    block["volumes"] = [{"id": "hut", "kind": "enclosure", "surface": "rock", "at": [-20, 1.5, 0],
                         "size_m": {"width": 6, "depth": 6, "height": 3}, "basis": "design"}]
    block["entrances"] = [{"id": "hut_door", "kind": "door", "at": [-20, 0, 3], "facing_deg": 0, "width_m": 1.2, "height_m": 2.2,
                           "to": None, "to_note": "inside the hut", "basis": "design"}]
    block["objects"].append({
        "id": "leaf", "kit_structure": None, "dimensions_m": {"width": 1.2, "height": 2.2, "depth": 0.12}, "anchor": "bottom_center",
        "placement": {"mode": "fixed", "in_opening": "hut_door", "clearance_m": 0}, "presentation": {"type": "mesh"},
        "collision": {"shape": "box"}, "door": {"hinge": "left", "swing": "both", "frame_m": 0.075, "state": "closed"},
        "basis": "design"})


@unittest.skipUnless(os.path.isdir(ENGAIN) and os.path.isdir(TRIXEL), "EngAIn or trixel3.2d not on this machine")
class Construct(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = os.path.join(self.tmp.name, "vault")
        self.out = os.path.join(self.tmp.name, "worldfield")
        os.makedirs(os.path.join(self.vault, "Environments"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, mutate=None, write=False, replace=False, structures=None, player=None, library_pack=None):
        block = copy.deepcopy(BLOCK)
        if mutate:
            mutate(block)
        note = {"id": REF, "category": "environment", "title": "Env · dunes", "spatial": block,
                **({"structures": structures} if structures else {})}
        with open(os.path.join(self.vault, "Environments", "Env · dunes.md"), "w", encoding="utf-8") as f:
            f.write("---\n" + yaml.safe_dump(note, sort_keys=False, allow_unicode=True) + "---\nbody\n")
        return construct(self.vault, REF, manuscript_root=self.tmp.name, engain_root=ENGAIN, trixel_root=TRIXEL,
                         worldfield_dir=self.out if write else None, replace=replace, player=player,
                         library_pack=library_pack)

    def test_compiles_and_validates_heights_on_worldfields_own_build(self):
        r = self.run_with()
        self.assertTrue(r["ok"], r)
        self.assertEqual({m["id"]: m["built_height_m"] for m in r["regions"]}, {"yard": 0.0, "dune": 2.0})
        self.assertEqual(r["pending"], {})  # the crate is placed, so nothing waits
        # Trixel's placement maths puts the crate on the ground WorldField built (flat yard: height 0, no foundation).
        (crate,) = r["placement"]["placements"]
        self.assertTrue(r["placement"]["ok"], r["placement"]["violations"])
        self.assertEqual(crate["anchor_position"], [-20.0, 0.0, 0.0])
        self.assertEqual(crate["support"]["foundation_depth_m"], 0.0)

    def test_a_door_is_copied_from_the_record_and_fitted_into_its_opening(self):
        r = self.run_with(with_door, write=True)
        self.assertTrue(r["ok"], r["errors"])
        scene = json.load(open(r["written"]["scene"][0], encoding="utf-8"))
        self.assertEqual(scene["doors"], {"leaf": {"hinge": "left", "swing": "both", "frame_m": 0.075, "state": "closed"}})
        (leaf,) = [o for o in scene["placements"]["objects"] if o["id"] == "leaf"]
        self.assertNotIn("position_xz", leaf)
        self.assertEqual(leaf["placement"], {"mode": "fixed", "in_opening": "hut_door", "clearance_m": 0.0})
        (placed,) = [p for p in r["placement"]["placements"] if p["id"] == "leaf"]
        self.assertEqual((placed["anchor_position"], placed["support"]["kind"]), ([-20.0, 0.0, 3.0], "opening"))
        self.assertEqual(r["pending"], {})  # it leads nowhere else, so nothing about it waits
        self.assertNotIn("doors", json.load(open(self.run_with(write=True, replace=True)["written"]["scene"][0])))

    def test_a_door_that_cannot_work_is_refused(self):
        def leaf(**change):
            def mutate(b):
                with_door(b)
                b["objects"][-1].update(change)
            return mutate
        door = {"hinge": "left", "swing": "both", "frame_m": 0.075, "state": "closed"}

        def outside(b):
            with_door(b)
            b["entrances"][0]["at"] = [-20, 0, 6]

        def two(b):
            with_door(b)
            b["objects"].append({**b["objects"][-1], "id": "leaf_2"})
        for mutate, why in ((leaf(door={**door, "hinge": "top"}), "door must be exactly"),
                            (leaf(door={**door, "locked": True}), "door must be exactly"),
                            (leaf(door={**door, "frame_m": 0.4}), "frame_m must be"),
                            (leaf(collision={"shape": "none"}), "collision shape box"),
                            (leaf(position_xz=[-20, 3]), "takes its place"),
                            (leaf(placement={"mode": "fixed", "in_opening": "gone", "clearance_m": 0}), "not an entrance id"),
                            (leaf(placement=BLOCK["objects"][0]["placement"], position_xz=[-20, 3]), "fitted with placement.in_opening"),
                            (two, "already holds the door"), (outside, "not an opening cut")):
            with self.assertRaisesRegex(ConstructionError, why):
                self.run_with(mutate)
        small = self.run_with(leaf(dimensions_m={"width": 1.0, "height": 2.2, "depth": 0.1}))
        self.assertIn("the opening is 1.2 m", " ".join(small["errors"]))

    def test_a_sprite_region_must_lie_inside_its_image(self):
        from codex.construct import ConstructionError, sprite_metrics
        with tempfile.TemporaryDirectory() as pack:
            with open(os.path.join(pack, "c.aseprite"), "wb") as fh:   # Aseprite header: magic at 4, size at 8
                fh.write((0).to_bytes(4, "little") + (0xA5E0).to_bytes(2, "little") + (1).to_bytes(2, "little")
                         + (84).to_bytes(2, "little") + (84).to_bytes(2, "little") + bytes(116))
            st = {"id": "c", "asset": "temp:c.aseprite"}
            self.assertEqual(sprite_metrics(st, {"temp": pack}), {"kind": "sprite_2d", "pixel_size": [84, 84]})
            self.assertEqual(sprite_metrics({**st, "region": [10, 0, 40, 84]}, {"temp": pack})["pixel_size"], [40, 84])
            with self.assertRaisesRegex(ConstructionError, "outside the 84x84 px image"):
                sprite_metrics({**st, "region": [60, 0, 40, 84]}, {"temp": pack})

    def test_assigning_an_asset_never_renames_the_entity(self):
        # The entity is the object's own id; the kit structure it names is only its asset (asset_ref).
        doc_of = lambda r: json.load(open(r["written"]["scene"][0]))
        before = doc_of(self.run_with(write=True))["placements"]["identity"]["crate"]
        kit = [{"id": "barrel_kit", "kind": "prop", "at": [0, 0], "size": [1, 1]}]
        after = doc_of(self.run_with(lambda b: b["objects"][0].update(kit_structure="barrel_kit"), write=True,
                                     replace=True, structures=kit))["placements"]["identity"]["crate"]
        self.assertEqual(before, {"entity_id": "dunes__crate", "asset_ref": None, "basis": "design"})
        self.assertEqual(after, {"entity_id": "dunes__crate", "asset_ref": "dunes__barrel_kit", "basis": "design"})

    def test_placement_reports_faults_and_waits_for_builders(self):
        def on_dune_slope(b):
            b["objects"][0].update(position_xz=[10, 0])
            b["objects"][0]["placement"].update(on=None)
        r = self.run_with(on_dune_slope, write=True)
        self.assertEqual(r["regions"][1]["built_height_m"], 2.0)  # the field is fine; the placement is not
        self.assertFalse(r["placement"]["ok"])
        self.assertTrue(any("slopes" in v or "foundation" in v for v in r["placement"]["violations"]),
                        r["placement"]["violations"])
        # A scene must not declare a placement Trixel refuses: nothing is written.
        self.assertFalse(r["ok"])
        self.assertTrue(any(e.startswith("placement: crate") for e in r["errors"]), r["errors"])
        self.assertNotIn("written", r)

    def test_writes_deterministic_files_with_provenance(self):
        r = self.run_with(write=True)
        authored = json.load(open(r["written"]["authored"][0]))
        self.assertEqual(authored["patch_dimensions"], [4, 2])  # 64 m x 32 m at 1 m cells, 16-cell patches
        self.assertEqual(authored["strokes"], [{"op": "add", "x": 48, "z": 16, "radius": 10, "strength": 0.2,
                                                "note": "region dune (mound, design)"}])
        self.assertEqual(authored["source"]["record_ref"], REF)
        doc = json.load(open(r["written"]["scene"][0]))
        self.assertEqual(doc["ground"], {"authored": "codex_dunes.json", "origin": [-32.0, 0.0, -16.0]})
        self.assertEqual(doc["source_path"], os.path.abspath(r["written"]["scene"][0]))
        # The scene declares Trixel's own inputs and a stable Codex id for each object EngAInOS will place.
        pl = doc["placements"]
        self.assertEqual(pl["application_slot_id"], "slot-codex_dunes_constructed-placements")
        self.assertEqual(pl["terrain_slot"], "slot-codex_dunes_constructed-terrain")
        self.assertIsNone(pl["architecture_slot"])
        self.assertNotIn("architecture", doc)
        self.assertEqual([o["id"] for o in pl["objects"]], ["crate"])
        self.assertEqual(pl["objects"][0]["position_xz"], [-20.0, 0.0])
        self.assertIsInstance(pl["objects"][0]["position_xz"][0], float)  # survives Godot's JSON round trip
        self.assertEqual(pl["identity"]["crate"]["entity_id"], "dunes__crate")
        self.assertEqual(doc["codex"]["constructed"], ["terrain", "objects"])
        self.assertEqual(self.run_with(write=True)["written"]["scene"][1], "unchanged")  # same record, same bytes
        with self.assertRaisesRegex(ConstructionError, "--replace"):
            self.run_with(lambda b: b["terrain"]["regions"][1].update(height_m=3), write=True)
        self.assertEqual(self.run_with(lambda b: b["terrain"]["regions"][1].update(height_m=3), write=True,
                                       replace=True)["written"]["authored"][1], "written")

    def test_overlap_fails_construction_validation(self):
        r = self.run_with(lambda b: b["terrain"]["regions"][1].update(center=[-12, 0]))
        self.assertFalse(r["ok"])
        self.assertTrue(any("yard: flat region rises" in e for e in r["errors"]), r["errors"])
        self.assertNotIn("written", r)

    def test_declared_surface_must_be_what_worldfield_builds(self):
        r = self.run_with(lambda b: b["terrain"]["regions"][1].update(surface="rock"))
        self.assertFalse(r["ok"])
        self.assertTrue(any("declared rock" in e for e in r["errors"]), r["errors"])

    def test_walls_go_to_trixels_builders_on_the_built_ground(self):
        def walls(b, y):
            b.update(construction_limits=LIMITS, volumes=[{**WALL, "at": [-20, y, -6]}])
        r = self.run_with(lambda b: walls(b, 1.5))
        self.assertTrue(r["ok"], r["errors"])
        (wall,) = r["architecture"]["solids"]
        self.assertEqual((wall["center"], wall["size_m"]), ([-20.0, 1.5, -6.0], [8.0, 3.0, 0.5]))
        self.assertEqual(r["architecture"]["supports"][0]["ground_min_m"], 0.0)
        self.assertNotIn("volumes", r["pending"])  # built: the scene declares it for EngAInOS to apply
        r = self.run_with(lambda b: walls(b, 1.8), write=True)  # a wall hovering 0.3 m over the yard
        self.assertFalse(r["ok"])
        self.assertIn("architecture: yard_wall: its base is 0.300 m above the ground in places", r["errors"])
        self.assertNotIn("written", r)

    def test_enclosed_records_become_architecture_scenes_with_objects_on_their_floor(self):
        table = {**BLOCK["objects"][0], "id": "table", "position_xz": [0, -1],
                 "dimensions_m": {"width": 4, "height": 1, "depth": 2},
                 "placement": {**BLOCK["objects"][0]["placement"], "on": "floor"}}

        def room(b):
            b.update(construction="enclosed", terrain=None, objects=[table], construction_limits=LIMITS,
                     surfaces=[{"id": "floor", "kind": "floor", "surface": "sand", "at": [0, 0, 6], "rotation_y_deg": 0,
                                "size_m": {"width": 16, "depth": 12, "thickness": 0.3}, "support": "ground",
                                "basis": "design"}],
                     volumes=[{"id": "room", "kind": "enclosure", "surface": "sand", "at": [0, 2, 0],
                               "size_m": {"width": 16, "depth": 12, "height": 4}, "basis": "design"}])
        r = self.run_with(room, write=True)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(len(r["architecture"]["solids"]), 1 + 5)
        (t,) = r["placement"]["placements"]
        self.assertEqual((t["support"]["kind"], t["support"]["on"], t["anchor_position"]),
                         ("surface", "floor", [0.0, 0.0, -1.0]))
        self.assertEqual(set(r["written"]), {"scene", "index"})  # no terrain: no authored field
        doc = json.load(open(r["written"]["scene"][0]))
        self.assertNotIn("ground", doc)
        self.assertNotIn("trixel32d_terrain", doc)
        arch = doc["architecture"]
        self.assertEqual((arch["application_slot_id"], arch["terrain_slot"]),
                         ("slot-codex_dunes_constructed-architecture", None))
        self.assertEqual(arch["identity"], {"floor": {"entity_id": "dunes__floor", "basis": "design"},
                                            "room": {"entity_id": "dunes__room", "basis": "design"}})
        self.assertEqual(arch["request"]["params"]["max_walk_slope_deg"], 30.0)  # floats: Godot's round trip
        pl = doc["placements"]
        self.assertEqual((pl["terrain_slot"], pl["architecture_slot"]),
                         (None, "slot-codex_dunes_constructed-architecture"))
        self.assertEqual(doc["codex"]["constructed"], ["architecture", "objects"])

    def test_refusals(self):
        cases = [
            (lambda b: b["terrain"]["regions"][1].update(form="ridge"), "no WorldField operator"),
            (lambda b: b["terrain"]["regions"][0].update(height_m=1), "raised base"),
            (lambda b: b["terrain"]["regions"][1].update(height_m=12), r"\(0, 10.0\]"),
            (lambda b: b["terrain"]["regions"][1].update(center=[16.5, 0]), "whole WorldField sample"),
            (lambda b: b["bounds_m"].update(width=60), "patch"),
            (lambda b: b.update(volumes=[WALL]), "construction_limits are required"),
            (lambda b: b["materials"]["sand"].update(recipe="sand.nope"), "fails its check"),
        ]
        for mutate, message in cases:
            with self.subTest(message), self.assertRaisesRegex(ConstructionError, message):
                self.run_with(mutate)

    def test_the_player_stands_on_the_built_ground_at_the_first_entrance(self):
        os.makedirs(os.path.join(self.vault, "Characters"))
        with open(os.path.join(self.vault, "Characters", "Mika.md"), "w", encoding="utf-8") as f:
            f.write("---\nid: proposed.char.mika\ncategory: character\ntitle: Mika\n---\nbody\n")
        gate = {"id": "gate", "kind": "gate", "at": [16, 2, 0], "facing_deg": 0, "width_m": 4, "height_m": 3,
                "to": None, "to_note": "the open dunes", "kit_entrance": None, "basis": "design"}
        r = self.run_with(lambda b: b.update(entrances=[gate]), write=True, player="proposed.char.mika")
        self.assertTrue(r["ok"], r["errors"])
        doc = json.load(open(r["written"]["scene"][0], encoding="utf-8"))
        (ent,) = doc["entities"]
        self.assertEqual((ent["entity_id"], ent["type"], ent["name"]), ("char__mika", "player", "Mika"))
        start = doc["codex"]["player"]
        from codex.construct import _godot_numbers  # Godot reads every number as a float; the revision must survive
        self.assertEqual(json.dumps([ent, start]), json.dumps(_godot_numbers([ent, start])))
        self.assertEqual((start["record_ref"], start["entrance"]), ("proposed.char.mika", "gate"))
        self.assertTrue(1.5 < start["at"][1] < 2.0, start)  # on the dune (2 m top), one step down its flank
        from codex.construct import SPAWN_LIFT_M
        # One step through the gate (facing 0 = north, -z), where the dune still stands.
        self.assertEqual([start["at"][0], start["at"][2]], [16.0, -1.0])
        self.assertEqual(ent["position"], {"x": 16.0, "y": round(start["at"][1] + SPAWN_LIFT_M, 4), "z": -1.0})
        # Without --player nothing stands there; a player that is not a character, or no entrance, is refused.
        self.assertEqual(self.run_with(lambda b: b.update(entrances=[gate]))["scene_id"], r["scene_id"])
        with self.assertRaises(ConstructionError):
            self.run_with(lambda b: b.update(entrances=[gate]), player=REF)
        # Checked against EngAIn's own bridge: the position clients draw at is the declared one, unchanged.
        import contextlib, io, sys
        sys.path.insert(0, ENGAIN)
        from tier2.godotsim.bridge_integration import bridge_entities_for_scene
        with contextlib.redirect_stdout(io.StringIO()):
            (godot,) = bridge_entities_for_scene(doc)
        self.assertEqual(godot["transform"]["position"], ent["position"])
        bare = self.run_with(player="proposed.char.mika")
        self.assertFalse(bare["ok"])
        self.assertIn("player: no entrance of this record stands on built ground", bare["errors"])

    def test_a_build_with_a_library_pack_is_a_library_a_game_can_load(self):
        """2026-12-24 (production stage 15): construct writes the engain.manifest.v1 a game is pointed at, in the
        shape `codex scenes` writes for its own library: this build's scene_index.json and the named asset pack."""
        from codex.construct import ConstructionError
        pack = os.path.join(self.tmp.name, "pack")
        os.makedirs(pack)
        with open(os.path.join(pack, "assets.manifest.json"), "w", encoding="utf-8") as fh:
            json.dump({"spec_version": "engain.assets_manifest.v1", "asset_pack_id": "codex", "entities": {}}, fh)
        r = self.run_with(write=True, library_pack=pack)
        path, state = r["written"]["manifest"]
        self.assertEqual((path, state), (os.path.join(self.out, "scenes", "engain.manifest.json"), "written"))
        scenes = os.path.join(self.out, "scenes")
        self.assertEqual(json.load(open(path)), {
            "spec_version": "engain.manifest.v1", "active": {"scene_library": "constructed", "asset_pack": "codex"},
            "asset_packs": {"codex": {"root": pack, "manifest": os.path.join(pack, "assets.manifest.json")}},
            "scene_libraries": {"constructed": {"root": scenes, "index": os.path.join(scenes, "scene_index.json")}}})
        index = json.load(open(os.path.join(scenes, "scene_index.json")))
        self.assertEqual([e["file"] for e in index["scenes"]], [r["written"]["scene"][0]])
        self.assertEqual(self.run_with(write=True, library_pack=pack)["written"]["manifest"][1], "unchanged")
        # without a pack nothing is written (the repo's own worldfield manifest is maintained by hand)
        bare = os.path.join(self.tmp.name, "bare")
        self.out = bare
        self.assertNotIn("manifest", self.run_with(write=True)["written"])
        self.assertFalse(os.path.exists(os.path.join(bare, "scenes", "engain.manifest.json")))
        # a directory that is not an asset pack is refused before anything is written
        self.out = os.path.join(self.tmp.name, "refused")
        with self.assertRaisesRegex(ConstructionError, "no readable assets.manifest.json"):
            self.run_with(write=True, library_pack=os.path.join(self.tmp.name, "vault"))
        self.assertFalse(os.path.exists(self.out))


if __name__ == "__main__":
    unittest.main()
