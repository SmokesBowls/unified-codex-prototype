"""Arena match built from the Test Bench notes and run by EngAIn (experimental)."""
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "integration", "engain"))
import arena_match  # noqa: E402
import testbench as tb  # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "testbench_placeholder_note.md")
VAULT = os.path.join(ROOT, "codex_vault")
gb = tb.engain(tb.ENGAIN)
from tier2.godotsim.arena_match import run_match  # noqa: E402

NO_PROD = {"values": []}


def build(**kw):
    return arena_match.build_match(arena_match.tn.NOTE, "Geralt", "Sythara", FIXTURE, power={"Geralt": 28},
                                   vault=VAULT, registry=gb.load_registry(), **kw)


class ArenaMatch(unittest.TestCase):
    def test_build_from_notes_and_run(self):
        m = build(seed=1)
        self.assertEqual(m["combatants"][0]["attributes"]["STR"], 18.0)
        self.assertEqual(m["combatants"][1]["armor"], 5.0)
        params = {r["parameter"]: r["value"] for r in m["test_bench"]["overrides"]}
        self.assertEqual(params["combat.hit_base_pct"], "75")
        self.assertEqual(params["arena.armor_applies_to"], "physical")
        self.assertNotIn("combat.carry_kg_per_str", params)  # not consumed by EngAIn
        r = run_match(m, production=NO_PROD)
        self.assertEqual(r["result"]["reason"], "last side standing")
        self.assertEqual(r, run_match(m, production=NO_PROD))

    def test_tp_variants(self):
        def caps(m):
            return sorted((r["scope"], r["target"], r["value"]) for r in m["test_bench"]["overrides"]
                          if r["parameter"] == "tp.capacity")
        self.assertEqual(caps(build(tp="equal:3")), [("global", "", 3)])
        self.assertEqual(caps(build(tp="attributes")), [("character", "Geralt", 17), ("character", "Sythara", 17)])
        self.assertEqual(len(caps(build())), 2)  # the bench note's own rows

    def test_same_config_as_live_load(self):
        # testbench.py load --math and the arena build the same combat rows
        errors, live = tb.validated(FIXTURE, VAULT, gb, arena_match.tn.NOTE)
        self.assertEqual(errors, [])
        _, arena = gb.validate_config(build()["test_bench"])
        self.assertEqual(live["overrides"], arena["overrides"])

    def test_unknown_entity(self):
        with self.assertRaises(SystemExit):
            arena_match.build_match(arena_match.tn.NOTE, "Nobody", "Sythara", FIXTURE, vault=VAULT,
                                    registry=gb.load_registry())


if __name__ == "__main__":
    unittest.main()
