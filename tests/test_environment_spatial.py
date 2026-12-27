"""tools/environment-spatial/check_spatial.py: the codex.environment_spatial.v1 checker."""
import copy
import hashlib
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "environment-spatial"))
import check_spatial as cs  # noqa: E402
from codex.evidence import Manuscript  # noqa: E402

TEXT = "line one\nan icy causeway over a chasm\n\nthe spire in the floor\n"
OTHER = "another chapter\n"
CONSUMERS = {"bases": {"basis_4m"}, "profiles": {"arid_desert"}, "recipes": {"tundra.frozen_plain", "desert.arid_flats"}}


def ref(path, text, line):
    return f"{path}@{hashlib.sha256(text.encode()).hexdigest()}#L{line}"


class Checker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        for name, text in (("ch.md", TEXT), ("other.md", OTHER)):
            with open(os.path.join(self.tmp.name, name), "w") as f:
                f.write(text)
        self.ms = Manuscript(self.tmp.name)
        fact = {"basis": "world_fact", "says": "a causeway over a chasm", "evidence": [ref("ch.md", TEXT, 2)]}
        place = {"mode": "embedded", "on": "floor", "rotation_y_deg": 0, "ground_snap": True,
                 "max_slope_deg": 10, "clearance_m": 1}
        self.block = {
            "contract": cs.CONTRACT, "status": "proposed",
            "measurement_basis": {"basis_id": "basis_4m", "basis_status": "provisional"},
            "bounds_m": {"width": 20, "depth": 20, "height": 10}, "construction": "enclosed",
            "construction_limits": {"wall_thickness_m": 0.5, "max_walk_slope_deg": 30, "max_riser_m": 0.35,
                                    "min_tread_m": 0.25, "joint_tolerance_m": 0.01},
            "materials": {"ice": {"recipe": "tundra.frozen_plain", "fit": "substitute"}},
            "surfaces": [
                {"id": "floor", "kind": "floor", "surface": "ice", "at": [0, 0, 5], "rotation_y_deg": 0,
                 "size_m": {"width": 10, "depth": 10, "thickness": 1}, "support": "ground", "basis": "design"},
                {"id": "steps", "kind": "stairs", "surface": "ice", "at": [0, 0, -5], "rotation_y_deg": 90,
                 "size_m": {"width": 2, "depth": 4, "thickness": 0.5}, "support": "floating", "rise_m": -2,
                 "steps": 6, "from": "floor", **fact}],
            "volumes": [{"id": "gap", "kind": "void", "at": [0, -5, 0], "size_m": {"width": 4, "depth": 4, "height": 4},
                         "basis": "design"}],
            "objects": [
                {"id": "spire", "kit_structure": "spire_prop", "dimensions_m": {"width": 1, "height": 2, "depth": 1},
                 "anchor": "bottom_center", "position_xz": [0, 0], "placement": dict(place),
                 "presentation": {"type": "mesh"}, "collision": {"shape": "cylinder"},
                 "basis": "world_fact", "says": "the spire in the floor", "evidence": [ref("ch.md", TEXT, 4)]},
                {"id": "cup", "kit_structure": None, "dimensions_m": {"width": 0.1, "height": 0.1, "depth": 0.1},
                 "anchor": "bottom_center", "position_xz": [0, 0],
                 "placement": {**place, "on": None, "ground_snap": False, "on_object": "spire"},
                 "presentation": {"type": "billboard", "axis": "y"}, "collision": {"shape": "none"}, "basis": "design"}],
            "entrances": [{"id": "fold", "kind": "fold", "at": [0, 0, 0], "facing_deg": 0, "width_m": 1, "height_m": 2,
                           "to": "env.b", "kit_entrance": "kit_fold", "basis": "design"}],
            "relations": [{"subject": "steps", "relation": "above", "object": "gap", "basis": "design"}],
            "construction_gaps": [{"consumer": "trixel", "missing": "stairs builder"}]}
        self.kit = {"structures": [{"id": "spire_prop"}], "entrances": [{"id": "kit_fold"}]}

    def tearDown(self):
        self.tmp.cleanup()

    def errors(self, mutate=None):
        b = copy.deepcopy(self.block)
        if mutate:
            mutate(b)
        return cs.check_block(b, self.kit, {"env.a", "env.b"}, self.ms, CONSUMERS)

    def assertRefused(self, mutate, fragment):
        errs = self.errors(mutate)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} not in {errs}")

    def test_complete_block_passes(self):
        self.assertEqual(self.errors(), [])

    def test_world_fact_needs_live_evidence_from_one_chapter(self):
        self.assertRefused(lambda b: b["surfaces"][1].update(evidence=[]), "world_fact without evidence")
        self.assertRefused(lambda b: b["surfaces"][1].update(evidence=[ref("ch.md", "old text", 2)]), "evidence stale")
        self.assertRefused(lambda b: b["surfaces"][1].update(evidence=[ref("ch.md", TEXT, 3)]), "evidence not_prose")
        self.assertRefused(lambda b: b["surfaces"][1].pop("says"), "needs 'says'")
        self.assertRefused(lambda b: b["objects"][0].update(evidence=[ref("other.md", OTHER, 1)]), "one chapter per record")

    def test_consumer_vocabularies(self):
        self.assertRefused(lambda b: b["materials"]["ice"].update(recipe="ice.glacial"), "not a Trixel terrain recipe")
        self.assertRefused(lambda b: b["materials"]["ice"].update(fit="missing"), "a missing recipe")
        self.assertRefused(lambda b: b["measurement_basis"].update(basis_id="nope"), "measurement_bases.json")
        self.assertRefused(lambda b: b.update(construction="terrain_field"), "terrain is required")
        self.assertRefused(lambda b: b.update(terrain={"profile": "glacier", "regions": []}), "terrain is required")
        self.assertRefused(lambda b: b["relations"][0].update(relation="under"), "Topologist vocabulary")
        self.assertRefused(lambda b: b["surfaces"][0].update(surface="lava"), "surface 'lava'")

    def test_geometry(self):
        self.assertRefused(lambda b: b["surfaces"][0].update(at=[11, 0, 0]), "outside bounds")
        self.assertRefused(lambda b: b["surfaces"][1].pop("steps"), "whole number of steps")
        self.assertRefused(lambda b: b["surfaces"][1].pop("rise_m"), "needs rise_m")
        self.assertRefused(lambda b: b.pop("construction_limits"), "construction_limits are required")
        self.assertRefused(lambda b: b["construction_limits"].pop("min_tread_m"), "construction_limits must hold")
        self.assertRefused(lambda b: b["construction_limits"].update(max_riser_m=0), "construction_limits must hold")
        self.assertRefused(lambda b: b["objects"][0]["placement"].update(max_slope_deg=90), "max_slope_deg")
        self.assertRefused(lambda b: b["objects"][0]["dimensions_m"].update(height=0), "dimensions_m")

    def test_visual_size_is_its_own_and_stretch_is_explicit(self):
        for pres in ({"fit": "uniform", "height_m": 3.0}, {"fit": "stretch"}, {"height_m": 1}):
            self.assertEqual(self.errors(lambda b: b["objects"][0]["presentation"].update(pres)), [], pres)
        self.assertRefused(lambda b: b["objects"][0]["presentation"].update(fit="squash"), "presentation.fit")
        self.assertRefused(lambda b: b["objects"][0]["presentation"].update(height_m=0), "presentation.height_m")
        self.assertRefused(lambda b: b["objects"][0]["presentation"].update(fit="stretch", height_m=2),
                           "only with fit uniform")

    def test_ids_resolve(self):
        self.assertRefused(lambda b: b["surfaces"][1].update(id="floor"), "id already used")
        self.assertRefused(lambda b: b["surfaces"][1].update(**{"from": "nowhere"}), "not an id in this block")
        self.assertRefused(lambda b: b["objects"][0].update(kit_structure="ghost"), "not in this record's structures")
        self.assertRefused(lambda b: b["objects"][0]["placement"].update(on="gap"), "not a region or surface id")
        self.assertRefused(lambda b: b["objects"][1]["placement"].update(on_object="cup"), "not another object id")
        self.assertRefused(lambda b: b["objects"][1]["placement"].update(ground_snap=True), "rests on another object")
        self.assertRefused(lambda b: b["entrances"][0].update(to="env.c"), "not an environment record id")
        self.assertRefused(lambda b: b["entrances"][0].update(to=None), "to_note")
        self.assertRefused(lambda b: b["relations"][0].update(object="ghost"), "not an id in this block")


VAULT_ARGS = {"manuscript": "/home/mytruelove/Downloads/obsidianburdenNov25",
              "engain": "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn",
              "trixel": "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/trixel3.2d"}


@unittest.skipUnless(all(os.path.isdir(p) for p in VAULT_ARGS.values()), "manuscript, EngAIn or trixel3.2d not on this machine")
class VaultRecords(unittest.TestCase):
    def test_the_vault_records_pass(self):
        import contextlib
        import io
        import json
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cs.main([os.path.join(ROOT, "codex_vault"), "--manuscript-root", VAULT_ARGS["manuscript"],
                            "--engain-root", VAULT_ARGS["engain"], "--trixel-root", VAULT_ARGS["trixel"]])
        report = json.loads(out.getvalue())
        self.assertEqual(code, 0, report)
        self.assertEqual(sorted(os.path.basename(p) for p in report["records"]),
                         sorted(["Env · Book One island coast.md", "Env · Heartpeak.md", "Env · obsidian stairwell.md", "Env · compound_1.md",
                                 "Env · command center (former Overseer's quarters).md"]))


if __name__ == "__main__":
    unittest.main()
