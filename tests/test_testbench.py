"""Gameplay Test Bench note <-> EngAIn test configuration (integration/engain/testbench.py).

Works on temporary copies; the vault's own notes are never written. Values are the example note's PLACEHOLDERS.
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "integration", "engain"))
import testbench  # noqa: E402

VAULT = os.path.join(ROOT, "codex_vault")
# A frozen copy of the example note as first written: the vault copy is the owner's to edit.
NOTE = os.path.join(ROOT, "tests", "fixtures", "testbench_placeholder_note.md")
GB = testbench.engain(testbench.ENGAIN)


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = testbench.main(list(args))
    return code, out.getvalue()


class TestBenchNote(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.note = os.path.join(self.dir, "bench.md")
        shutil.copy(NOTE, self.note)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def edit(self, old, new):
        with open(self.note, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(old, text)
        with open(self.note, "w", encoding="utf-8") as fh:
            fh.write(text.replace(old, new))

    def test_example_note_is_a_valid_test_only_config(self):
        errors, config = testbench.validated(self.note, VAULT, GB)
        self.assertEqual(errors, [])
        self.assertTrue(config["test_only"])
        self.assertEqual({(r["parameter"], r["scope"], r["target"], r["value"]) for r in config["overrides"]
                          if r["parameter"] == "tp.capacity"},
                         {("tp.capacity", "global", "", 1), ("tp.capacity", "side", "enemy", 2)})

    def test_bad_values_give_row_level_errors(self):
        self.edit("| everyone 1 TP | tp.capacity | 1 |  | 1 |", "| everyone 1 TP | tp.capacity | 1 |  | -2 |")
        self.edit("| attack TP | action.basic_attack.tp_cost", "| attack TP | tp.capacity")
        code, out = run("check", self.note)
        self.assertEqual(code, 1)
        self.assertIn("everyone 1 TP: value -2 is negative", out)
        self.assertIn("Action costs / attack TP: parameter 'tp.capacity' belongs in another tab", out)

    def test_original_fills_only_the_original_column(self):
        with open(self.note, encoding="utf-8") as fh:
            before = fh.read()
        code, _ = run("original", self.note)
        self.assertEqual(code, 0)
        with open(self.note, encoding="utf-8") as fh:
            after = fh.read()
        self.assertEqual(before.replace(" |  | PLACEHOLDER", " | — | PLACEHOLDER"), after)
        self.assertEqual(testbench.validated(self.note, VAULT, GB)[0], [])

    def test_reset_removes_named_rows_and_reports_them(self):
        code, out = run("reset", self.note, "heal MP")
        self.assertEqual(code, 0)
        self.assertIn("heal MP", out)
        _, config = testbench.validated(self.note, VAULT, GB)
        self.assertNotIn("action.heal.cost.resource.mp", {r["parameter"] for r in config["overrides"]})
        self.assertEqual(len(config["overrides"]), 5)

    def test_compare_two_configs(self):
        other = os.path.join(self.dir, "other.md")
        shutil.copy(self.note, other)
        self.edit("| enemies 2 TP | tp.capacity | 3 | enemy | 2 |", "| enemies 2 TP | tp.capacity | 3 | enemy | 3 |")
        code, out = run("compare", self.note, other)
        self.assertEqual(code, 0)
        self.assertIn("1 difference(s)", out)

    def test_non_test_bench_note_is_refused(self):
        with self.assertRaises(SystemExit):
            testbench.read_note(os.path.join(VAULT, "Templates", "Ob-Scene Profile.md"))

    def test_nothing_writes_production(self):
        prod = os.path.join(testbench.ENGAIN, "tier1", "engainos", "aproom", "gameplay", "PRODUCTION_BALANCE_V0.json")
        with open(prod, "rb") as fh:
            before = fh.read()
        run("compile", self.note, "--out", os.path.join(self.dir, "c.json"))
        run("original", self.note)
        run("reset", self.note)
        with open(prod, "rb") as fh:
            self.assertEqual(fh.read(), before)


if __name__ == "__main__":
    unittest.main()
