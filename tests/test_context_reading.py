"""tools/experiments/context_reading.py: Python side (no model)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "experiments"))
import context_reading as cr  # noqa: E402


class ContextReading(unittest.TestCase):
    def test_key_groups_case_and_determiners_only(self):
        self.assertEqual(cr.subject_key("The Echo Tower"), cr.subject_key("the Echo Tower"))
        self.assertEqual(cr.subject_key("Giant’s Rock"), "giant's rock")
        self.assertEqual(cr.subject_key("the"), "the")                     # never empties a key

    def test_parse(self):
        usage, verdict, facts, bad = cr.parse("o1 | place\nO2 | Figurative | You're here\nf1 | no\n58 | appearance | a massive, "
                                              "weathered monolith\n[76] | rule | it | holds\nThe stone is old.")
        self.assertEqual(usage, {1: "place", 2: "figurative"})
        self.assertEqual(verdict, {1: "no"})
        self.assertEqual([f["line"] for f in facts], [58, 76])
        self.assertEqual(facts[1]["words"], "it | holds")
        self.assertEqual(bad, ["The stone is old."])


if __name__ == "__main__":
    unittest.main()
