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


@unittest.skipUnless(os.path.isdir(ENGAIN) and os.path.isdir(TRIXEL), "EngAIn or trixel3.2d not on this machine")
class Construct(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = os.path.join(self.tmp.name, "vault")
        self.out = os.path.join(self.tmp.name, "worldfield")
        os.makedirs(os.path.join(self.vault, "Environments"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, mutate=None, write=False, replace=False, structures=None):
        block = copy.deepcopy(BLOCK)
        if mutate:
            mutate(block)
        note = {"id": REF, "category": "environment", "title": "Env · dunes", "spatial": block,
                **({"structures": structures} if structures else {})}
        with open(os.path.join(self.vault, "Environments", "Env · dunes.md"), "w", encoding="utf-8") as f:
            f.write("---\n" + yaml.safe_dump(note, sort_keys=False, allow_unicode=True) + "---\nbody\n")
        return construct(self.vault, REF, manuscript_root=self.tmp.name, engain_root=ENGAIN, trixel_root=TRIXEL,
                         worldfield_dir=self.out if write else None, replace=replace)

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


if __name__ == "__main__":
    unittest.main()
