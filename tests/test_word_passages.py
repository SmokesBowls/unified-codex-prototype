"""tools/experiments/word_passages.py: paragraph retrieval and merging."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "experiments"))
import word_passages as wp  # noqa: E402

LINES = ["book 1", "chapter 001-x", "", "Mika walked a long way across the dunes toward the tower that day.", "",
         "Mika?", "", "Oreck answered her at length, explaining the whole of the plan.", "", "first line",
         "second line with Mikas", "", "End."]


class Passages(unittest.TestCase):
    def test_paragraph_isolated_and_merge(self):
        ps, dup = wp.passages(LINES, [{"i": 3, "occ": "a"}, {"i": 5, "occ": "b"}, {"i": 10, "occ": "c"}], 12)
        self.assertEqual([(p["a"], p["b"]) for p in ps], [(3, 7), (9, 10)])  # lone "Mika?" pulls both neighbours
        self.assertEqual([h["occ"] for h in ps[0]["hits"]], ["a", "b"])       # overlap merged, both ids kept
        self.assertEqual(dup, 1)

    def test_phrase_runs(self):
        occ = [{"occ": o, "line": 1, "start": a, "end": b, "text": x} for o, a, b, x in
               [("w1", 0, 5, "Giant"), ("p1", 5, 7, "’s"), ("w2", 8, 12, "Rock"), ("w3", 13, 18, "cloud"),
                ("p2", 18, 19, "-"), ("w4", 19, 25, "bridge"), ("w2occ2", 30, 34, "rock")]]
        self.assertEqual([h["occs"] for h in wp.phrase_hits(occ, "Giant's Rock")], [["w1", "p1", "w2"]])
        self.assertEqual(wp.phrase_hits(occ, "cloud-bridge")[0]["text"], "cloud-bridge")
        self.assertEqual(len(wp.phrase_hits(occ, "Rock")), 2)

    def test_edges(self):
        self.assertEqual(wp.paragraph(LINES, 10), (9, 10))
        self.assertIsNone(wp.neighbour(LINES, 12, 1))


if __name__ == "__main__":
    unittest.main()
