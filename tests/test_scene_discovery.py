import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "experiments"))
from scene_discovery import packet  # noqa: E402

LINES = ["a", "", "The creature", "had deep ocean-", "colored eyes.", "", "z"]
ENV = {"groups": {"appearance": [{"line": 4, "words": "deep ocean-", "ref": "c#w1", "categories": ["appearance"]}],
                  "terrain": [{"line": 7, "words": "z", "ref": "c#w9", "categories": ["terrain"]}]}}
CTX = {"subjects": [
    {"key": "ocean", "types": ["terrain"], "occurrences": [{"line": 4, "text": "ocean", "usage": "adjective", "ref": "c#w2"}],
     "facts": [{"line": 4, "kind": "guardian", "words": "ocean-", "ref": "c#w2"}],
     "pass2_facts": [{"line": 7, "words": "z", "verdict": "no", "ref": "c#w9"}]},
    {"key": "elsewhere", "occurrences": [{"line": 7, "text": "z", "ref": "c#w9"}]}]}


class PacketTests(unittest.TestCase):
    def test_span_keeps_wrapped_lines_verbatim_and_only_material_inside(self):
        p = packet(LINES, ENV, CTX, "c", {"sha256": "s"}, "scene.x", 3, 5)
        self.assertEqual([m["text"] for m in p["manuscript"]], ["The creature", "had deep ocean-", "colored eyes."])
        self.assertEqual([i["ref"] for i in p["inventory"]], ["c#w1"])
        self.assertEqual([r["subject"] for r in p["readings"]], ["ocean"])
        self.assertEqual(p["readings"][0]["facts"][0]["kind"], "guardian")  # model reading passed on, not judged
        self.assertEqual(p["readings"][0]["pass2_verdicts"], [])  # line 7 is outside the span


if __name__ == "__main__":
    unittest.main()
