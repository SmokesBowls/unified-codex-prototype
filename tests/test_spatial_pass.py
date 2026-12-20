"""tools/chapter-index/spatial_pass.py: Python side only (the model call is replaced)."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
import object_pass  # noqa: E402
import spatial_pass as sp  # noqa: E402

# the owner's four 'left' examples (2026-12-18): one spelling, four uses
TEXT = ["book 1", "chapter 001-left", "They traveled left. They left it behind.", "",
        "They left the village. Nothing was left.", "", "She stood in front of the gate."]


def occ_for(text):
    out, pos = [], 0
    for n, line in enumerate(text, 1):
        for i, m in enumerate(re.finditer(r"\w+", line)):
            out.append({"occ": f"w{n}_{i}", "line": n, "start": pos + m.start(), "end": pos + m.end(), "text": m.group()})
        pos += len(line) + 1
    return out


class SpatialPass(unittest.TestCase):
    def run_pass(self, answer):
        asked = []
        orig = object_pass.chat
        object_pass.chat = lambda user, think, p: asked.append(user) or {
            "content": answer, "seconds": 1.0, "prompt_tokens": 1, "generated_tokens": 1, "thinking_chars": 0,
            "truncated": False}
        try:
            offsets, pos = [], 0
            for ln in TEXT:
                offsets.append(pos)
                pos += len(ln) + 1
            res = sp.run(TEXT, occ_for(TEXT), offsets, "b/c", {"left", "behind", "front"},
                         [("in", "front", "of")], {1, 2}, batch=50)
            return res, asked[0]
        finally:
            object_pass.chat = orig

    def test_each_occurrence_is_read_in_its_own_sentence(self):
        res, asked = self.run_pass("1 | direction | physical\n2 | other | physical | abandonment\n3 | position | physical\n"
                                   "4 | departure | physical\n5 | other | ambiguous | amount remaining\n6 | position | physical\n")
        self.assertEqual([x["surface"] for x in res["occurrences"]],
                         ["left", "left", "behind", "left", "left", "in front of"])  # phrase beats its word
        self.assertIn("[1] They traveled ⟦left⟧.", asked)                        # first sentence: nothing before
        self.assertIn("[2] (before: They traveled left.) They ⟦left⟧ it behind.", asked)
        self.assertIn("[4] (before: They left it behind.) They ⟦left⟧ the village.", asked)  # from the previous line
        self.assertEqual(res["occurrences"][1]["sentence"], "They left it behind.")
        self.assertEqual(res["occurrences"][5]["occ"], ["w7_2", "w7_3", "w7_4"])
        self.assertEqual(res["occurrences"][0]["ref"], "b/c#w3_2")
        self.assertEqual(res["occurrences"][4]["reading"]["note"], "amount remaining")
        self.assertEqual(res["counts"]["other"], 2)
        self.assertEqual(res["occurrences"][4]["reading"]["context"], "ambiguous")
        self.assertEqual(res["counts"]["context_physical"], 5)

    def test_bad_answers_stay_unclassified_and_conflicts_become_ambiguous(self):
        res, _ = self.run_pass("1 | north-ish | physical\n2 | direction | physical\n2 | departure | physical\n"
                               "9 | position | physical\n3 | position\n4 | movement | sideways\nSure!\n")
        r = [x["reading"] for x in res["occurrences"]]
        self.assertIsNone(r[0])                                   # unknown label
        self.assertEqual(r[1]["labels"], ["ambiguous"])           # two different answers
        self.assertEqual(res["counts"]["unclassified"], 5)
        self.assertEqual(len(res["unparsed"]), 5)  # bad label, item never asked, no context, unknown context, chatter
        self.assertIn("## Unclassified", sp.note_md(res | {"chapter_number": "001",
                                                            "source": {"path": "p", "sha256": "s"}}))

    def test_regressions_report_without_changing_readings(self):
        import json, tempfile
        res, _ = self.run_pass("1 | direction | physical\n2 | departure | physical\n")
        cases = {"cases": [
            {"chapter": "b/c", "line": 3, "surface": "left", "quote": "They left it behind", "not_labels": ["departure"]},
            {"chapter": "b/c", "line": 3, "surface": "left", "quote": "They traveled left", "not_contexts": ["physical"]},
            {"chapter": "b/c", "line": 5, "surface": "left", "quote": "Nothing was left", "context": "temporal"},
            {"chapter": "b/c", "line": 9, "surface": "up", "quote": "gone", "context": "means"},
            {"chapter": "other/chapter", "line": 3, "surface": "left", "quote": "x"}]}
        path = tempfile.mktemp(suffix=".json")
        json.dump(cases, open(path, "w"))
        r = sp.check_regressions(res, path)
        self.assertEqual([x["problems"] for x in r], [["label departure"], ["context physical"], ["unclassified"],
                                                      ["occurrence not found"]])
        self.assertEqual(res["occurrences"][1]["reading"]["labels"], ["departure"])     # reported, not changed
        md = sp.note_md(res | {"chapter_number": "001", "source": {"path": "p", "sha256": "s"}, "regressions": r})
        self.assertIn("FAIL L3 `left`", md)
        self.assertIn("## Physical (spatial evidence)", md)

    def test_owner_cases_file_names_real_chapter_036_occurrences(self):
        import json
        cases = json.load(open(sp.REGRESSIONS))["cases"]
        self.assertEqual(len(cases), 4)
        src = open("/home/mytruelove/Downloads/obsidianburdenNov25/book_06_the_ragnarok/036_highland_giants.md",
                   encoding="utf-8").read().split("\n")
        for c in cases:
            self.assertIn(c["quote"], src[c["line"] - 1])

    def test_sentence_bounds(self):
        line = 'He said "go." Then she turned left. Done.'
        s = line.index("left")
        self.assertEqual(line[slice(*sp.sentence(line, s, s + 4))].strip(), "Then she turned left.")


if __name__ == "__main__":
    unittest.main()
