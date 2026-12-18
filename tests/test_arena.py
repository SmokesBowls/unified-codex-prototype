"""Gameplay arena scene document (integration/engain/arena.py build_scene): profile values win, placeholders are
labelled, bad values are refused. Records here are minimal stand-ins; the roster is the real arena_roster.json."""
import copy
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "integration", "engain"))
import arena  # noqa: E402

with open(arena.ROSTER, encoding="utf-8") as fh:
    ROSTER = json.load(fh)


def record(**props):
    return {"record_ref": "proposed.char.geralt", "title": "Geralt", "properties": props}


class ArenaScene(unittest.TestCase):
    def build(self, rec=None, roster=ROSTER):
        return arena.build_scene(roster, rec or record(), "scene.gameplay_arena")

    def test_profile_without_stats_uses_labelled_placeholders(self):
        doc, errors = self.build()
        self.assertEqual(errors, [])
        player = doc["entities"][0]
        self.assertEqual((player["entity_id"], player["side"]), ("proposed.char.geralt", "player"))
        self.assertEqual({e["side"] for e in doc["entities"][1:]}, {"enemy"})
        origins = doc["arena"]["value_origins"]["proposed.char.geralt"]
        self.assertEqual(origins["health.max"], arena.PLACEHOLDER)
        self.assertTrue(doc["arena"]["test_only"])
        self.assertNotIn("resource.tp", player.get("resources", {}))  # TP comes from the Test Bench each turn

    def test_profile_value_wins_and_starts_full(self):
        doc, errors = self.build(record(stats_max_hp=40, stats_max_mp=7))
        self.assertEqual(errors, [])
        player = doc["entities"][0]
        self.assertEqual((player["health"], player["max_health"]), (40.0, 40.0))
        self.assertEqual(player["resources"]["resource.mp"], {"current": 7.0, "max": 7.0})
        self.assertEqual(doc["arena"]["value_origins"]["proposed.char.geralt"]["health.max"],
                         "Codex profile stats_max_hp")

    def test_bad_values_are_refused(self):
        roster = copy.deepcopy(ROSTER)
        roster["enemies"][0]["placeholder"]["health"] = 99
        roster["enemies"][1]["entity_id"] = roster["enemies"][0]["entity_id"]
        roster["basic_attack"]["damage"] = 5
        _, errors = self.build(roster=roster)
        text = "\n".join(errors)
        self.assertIn("current 99 is above max", text)
        self.assertIn("not unique", text)
        self.assertIn("must not set damage", text)


if __name__ == "__main__":
    unittest.main()
