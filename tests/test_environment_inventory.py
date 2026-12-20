"""tools/chapter-index/environment_inventory.py (no model)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
import environment_inventory as ei  # noqa: E402


def fact(line, aspect, words, occ):
    return {"line": line, "aspect": aspect, "words": words, "occ": occ, "ref": f"b/c#{occ[0]}"}


DESC = {"places": [
    {"facts": [fact(34, "terrain", "rocky plateaus", ["w1", "w2"]),
               fact(34, "spatial", "beside a rushing glacial stream", ["w5", "w6", "w7", "w8", "w9"])]},
    {"facts": [fact(34, "terrain", "rocky plateaus", ["w1", "w2"]),            # same span, second place
               fact(34, "water", "rushing glacial stream", ["w7", "w8", "w9"]),  # inside the longer span
               fact(36, "structure", "hide tents", ["w20", "w21"])]},
    {"facts": [fact(34, "surroundings", "rocky plateaus", ["w1", "w2"])]}]}   # same span, other category
DISC = {"entries": [{"surface": "packed earth", "types": ["material"],
                     "mentions": [{"line": 34, "source": "model", "occ": ["w12", "w13"], "ref": "b/c#w12"},
                                  {"line": 40, "source": "text match", "occ": ["w30"], "ref": "b/c#w30"}]},
                    {"surface": "Jorik", "types": ["not_place"],
                     "mentions": [{"line": 48, "source": "model", "occ": ["w40"], "ref": "b/c#w40"}]}]}


class Inventory(unittest.TestCase):
    def test_dedupe_nesting_and_materials(self):
        res = ei.build(DESC, DISC)
        flat = {e["words"]: e for g in res["groups"].values() for e in g}
        self.assertEqual(set(flat), {"rocky plateaus", "beside a rushing glacial stream", "hide tents", "packed earth"})
        self.assertEqual(flat["rocky plateaus"]["categories"], ["terrain", "surroundings"])   # once, nothing lost
        self.assertEqual(flat["beside a rushing glacial stream"]["contains"][0]["categories"], ["water"])
        self.assertEqual(flat["packed earth"]["sources"], ["discovery (material)"])
        self.assertEqual(flat["packed earth"]["line"], 34)                    # model mention only, no text match
        self.assertEqual(res["counts"], {"description_copies": 6, "unique_spans": 5, "entries": 4, "nested": 1,
                                         "by_category": {"terrain": 1, "structure": 1, "material": 1, "spatial": 1}})
        md = ei.note_md(res | {"chapter": "b/c", "chapter_number": "001", "source": {"path": "p", "sha256": "s"}})
        self.assertIn("contains “rushing glacial stream” (water)", md)
        self.assertNotIn("Jorik", md)
        water = md.split("## Water")[1].split("##")[0]                     # shown under its own category too
        self.assertIn("“rushing glacial stream” (b/c#w7) · within “beside a rushing glacial stream”", water)


if __name__ == "__main__":
    unittest.main()
