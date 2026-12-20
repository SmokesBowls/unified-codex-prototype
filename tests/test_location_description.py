"""tools/chapter-index/location_description.py: Python side only (the model call is replaced)."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
import location_description as ld  # noqa: E402
import object_pass  # noqa: E402

TEXT = ["book 1", "chapter 001-camp", "Below lay a small encampment beside a rushing stream.", "",
        "Hide tents ringed a central fire pit; smoke drifted low.", "", "Far off, the Old Mill stood empty.", "",
        "Mika slept."]


def occ_for(text):
    out, pos = [], 0
    for n, line in enumerate(text, 1):
        for i, m in enumerate(re.finditer(r"\w+", line)):
            out.append({"occ": f"w{n}_{i}", "line": n, "start": pos + m.start(), "end": pos + m.end(), "text": m.group()})
        pos += len(line) + 1
    return out


def entry(surface, line, typ, ref):
    return {"surface": surface, "types": [typ], "named": False, "lines": [line], "location_ref": ref,
            "mentions": [{"line": line, "source": "model", "ref": ref}, {"line": 9, "source": "text match", "ref": "x"}]}


DISCOVERY = {"entries": [entry("a small encampment", 3, "structure", "b/c#w3_2"),
                         entry("smoke", 5, "material", "b/c#w5_9"),
                         entry("Mika", 9, "not_place", "b/c#w9_0"),
                         entry("the Old Mill", 7, "structure", "b/c#w7_2")]}


class Describe(unittest.TestCase):
    def go(self, replies):
        asked = []
        orig = object_pass.chat
        object_pass.chat = lambda user, think, p, model=None, options=None: asked.append(user) or {
            "content": replies.pop(0), "seconds": 1.0, "prompt_tokens": 1, "generated_tokens": 1, "thinking_chars": 0,
            "truncated": False}
        try:
            return ld.run(DISCOVERY, TEXT, occ_for(TEXT), "b/c", "m", {}), asked
        finally:
            object_pass.chat = orig

    def test_facts_verified_none_skips_and_candidates(self):
        res, asked = self.go([
            "3 | spatial | beside a rushing stream\n5 | structure | Hide tents\n5 | structure | central fire pit\n"
            "5 | light_atmosphere | smoke drifted low\n5 | vegetation | pine trees\n5 | mood | ringed\n"
            "3 | new place | a small encampment\n3 | new place | a rushing stream\n7 | new place | the Old Mill\n",
            "none"])
        p = {x["surface"]: x for x in res["places"]}
        camp = p["a small encampment"]
        self.assertEqual(camp["status"], "described")
        self.assertEqual([f["words"] for f in camp["facts"]],
                         ["beside a rushing stream", "Hide tents", "central fire pit", "smoke drifted low"])
        self.assertEqual(camp["facts"][1]["ref"], "b/c#w5_0")                 # description from the next paragraph
        self.assertEqual(camp["unverified"], [{"line": 5, "aspect": "vegetation", "words": "pine trees"},
                                              {"line": 7, "aspect": "new place", "words": "the Old Mill"}])  # outside context
        self.assertEqual(camp["unauthorized"][0]["aspect"], "mood")            # kept, not dropped
        self.assertEqual(camp["context_lines"], [3, 5])                        # anchor + neighbour, no text-match line 9
        self.assertNotIn("[9]", asked[0])
        self.assertEqual(p["the Old Mill"]["status"], "no description")
        self.assertEqual({s["surface"] for s in res["skipped"]}, {"smoke", "Mika"})
        cands = {c["words"]: c for c in res["discovery_candidates"]}
        self.assertTrue(cands["a small encampment"]["already_discovered"])
        self.assertFalse(cands["a rushing stream"]["already_discovered"])
        self.assertEqual(res["counts"]["new_candidates"], 1)
        md = ld.note_md(res | {"chapter_number": "001", "source": {"path": "p", "sha256": "s"},
                               "discovery": {"file": "001 locations.json"}})
        self.assertIn("**no description**", md)
        self.assertIn("“beside a rushing stream” (b/c#w3_5)", md)

    def test_unparseable_reply_is_unresolved_not_no_description(self):
        res, _ = self.go(["The camp is cozy.", "none"])
        self.assertEqual(res["places"][0]["status"], "unresolved")
        self.assertEqual(res["places"][0]["unparsed"], ["The camp is cozy."])

    def test_context_cap_keeps_anchors_first(self):
        lines = {n: "x" * 4000 for n in (3, 5, 7)}
        self.assertEqual(ld.context_lines(lines, [5]), [5])                    # neighbours would pass the cap


if __name__ == "__main__":
    unittest.main()
