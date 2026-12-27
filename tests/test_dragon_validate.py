"""tools/environment-spatial/dragon_validate.py: an agent's proposal, never in the vault, checked and compiled as a
dry run that writes nothing."""
import argparse
import copy
import importlib.util
import os
import tempfile
import unittest

import yaml

from tests.test_construct import BLOCK, ENGAIN, REF, TRIXEL

_spec = importlib.util.spec_from_file_location(
    "dragon_validate", os.path.join(os.path.dirname(__file__), "..", "tools", "environment-spatial", "dragon_validate.py"))
dv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dv)


def _listing(root):
    return sorted(os.path.join(r, f) for r, _, fs in os.walk(root) for f in fs)


@unittest.skipUnless(os.path.isdir(ENGAIN) and os.path.isdir(TRIXEL), "EngAIn or trixel3.2d not on this machine")
class DragonValidate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, "vault", "Environments"))
        self.args = argparse.Namespace(vault=os.path.join(self.tmp.name, "vault"), manuscript_root=self.tmp.name,
                                       engain_root=ENGAIN, trixel_root=TRIXEL, asset_pack=[])

    def tearDown(self):
        self.tmp.cleanup()

    def proposal(self, block):
        return yaml.safe_dump({"id": REF, "category": "environment", "basis": "design",
                               "title": "Env · dunes", "spatial": block})

    def test_a_proposal_outside_the_vault_validates_and_dry_runs_without_writing(self):
        before = _listing(self.tmp.name)
        checked = dv.run({"op": "validate_spatial", "record_yaml": self.proposal(BLOCK)}, self.args)
        built = dv.run({"op": "construct_dry_run", "record_yaml": self.proposal(BLOCK)}, self.args)
        self.assertTrue(checked["ok"], checked)
        self.assertTrue(built["ok"] and built["dry_run"], built.get("errors"))
        self.assertEqual(_listing(self.tmp.name), before)

    def test_a_broken_proposal_reports_why(self):
        block = copy.deepcopy(BLOCK)
        del block["bounds_m"]
        result = dv.run({"op": "validate_spatial", "record_yaml": self.proposal(block)}, self.args)
        self.assertFalse(result["ok"])
        self.assertTrue(any("bounds_m" in e for e in result["errors"]))
        with self.assertRaises(ValueError):
            dv.run({"op": "validate_spatial", "record_yaml": "id: x\n"}, self.args)

    def test_a_record_the_vault_compiler_would_refuse_fails_the_check_too(self):
        good = yaml.safe_load(self.proposal(BLOCK))
        cases = {"environment records are design (basis: design)": {"basis": None},
                 "asset assignments are design": {"asset_scene": "temp:x.png"},
                 "mood: world_fact without evidence": {"mood_basis": "world_fact"}}
        for expected, change in cases.items():
            props = {k: v for k, v in {**good, **change}.items() if v is not None}
            result = dv.run({"op": "validate_spatial", "record_yaml": yaml.safe_dump(props)}, self.args)
            self.assertFalse(result["ok"], expected)
            self.assertTrue(any(expected in e for e in result["errors"]), result["errors"])

    def test_a_revision_of_a_saved_record_replaces_it_for_the_check(self):
        path = os.path.join(self.args.vault, "Environments", "Env · dunes.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("---\n" + self.proposal(BLOCK) + "---\n")
        for request in ({"record_yaml": self.proposal(BLOCK)}, {"record_ref": REF}):
            result = dv.run({"op": "validate_spatial", **request}, self.args)
            self.assertTrue(result["ok"], result["errors"])

    def test_capabilities_come_from_the_code(self):
        caps = dv.run({"op": "capabilities"}, self.args)
        self.assertIn("stairs", caps["surface_kinds"])
        self.assertIn("pyroclast_10m", caps["measurement_bases"])

    def test_an_unresolved_link_is_reported_like_the_vault_compiler_does(self):
        with open(os.path.join(self.args.vault, "Environments", "Env · tower.md"), "w", encoding="utf-8") as f:
            f.write("---\nid: test.loc.tower#environment\ncategory: environment\ntitle: Env · tower\n---\n")
        props = {"id": REF, "category": "environment", "basis": "design",
                               "title": "Env · dunes", "spatial": BLOCK}
        missing = dv.run({"op": "validate_spatial", "record_yaml": yaml.safe_dump(
            {**props, "location": "[[Nowhere Tower]]"})}, self.args)
        self.assertFalse(missing["ok"])
        self.assertIn("location: unresolved link [[Nowhere Tower]]", missing["errors"][0])
        found = dv.run({"op": "validate_spatial", "record_yaml": yaml.safe_dump(
            {**props, "location": "[[Env · tower]]"})}, self.args)
        self.assertTrue(found["ok"], found["errors"])


if __name__ == "__main__":
    unittest.main()
