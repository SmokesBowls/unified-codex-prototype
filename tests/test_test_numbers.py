"""MATH TEST NUMBERS worked examples: the three result kinds stay separate, and test coefficients drive balance."""
import os
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "integration", "engain"))
import test_numbers as tn  # noqa: E402


def by(results, kind, check):
    return next(r["result"] for r in results if r["kind"] == kind and r["check"] == check)


class TestNumbers(unittest.TestCase):
    def test_spec_note(self):
        r = tn.run(tn.NOTE)
        self.assertEqual(by(r, "calculation", "Geralt HP"), "PASS")
        self.assertEqual(by(r, "calculation", "scenario_b_net_damage"), "PASS")
        self.assertEqual(by(r, "calculation", "barrier_cooldown_ticks"), "FAIL")  # spec text: 12 s != 120 ticks
        self.assertEqual({x["result"] for x in r if x["kind"] == "contract"}, {"FAIL"})
        self.assertEqual(by(r, "balance", "Anunnaki Overseer holding a full Void pool"), "FAIL")

    def test_test_coefficient_changes_balance_only(self):
        d = tempfile.mkdtemp()
        try:
            path = os.path.join(d, "n.md")
            with open(tn.NOTE, encoding="utf-8") as fh:
                text = fh.read()
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace("| void_safe_per_wil | 5 | 5 |", "| void_safe_per_wil | 5 | 10 |"))
            r = tn.run(path)
            self.assertEqual(by(r, "balance", "Anunnaki Overseer holding a full Void pool"), "PASS")
            self.assertEqual(by(r, "calculation", "Anunnaki Overseer HP"), "PASS")  # spec arithmetic unaffected
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
