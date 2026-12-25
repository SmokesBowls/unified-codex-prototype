"""Scene scope (tools/chapter-index/scope.py) through the three model passes and the scene manifest: Python side, the
model call is replaced and what it was shown is recorded. The live-model isolation check is the Phase C acceptance
run, not this file."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
sys.path.insert(0, os.path.join(ROOT, "tools", "experiments"))
import context_reading as cr  # noqa: E402
import location_description as ld  # noqa: E402
import object_pass  # noqa: E402
import scene_manifest as sm  # noqa: E402
import scope  # noqa: E402

# the mandate's town example: scene 1 = lines 4, 6, 8; the Queen (line 5) is another scene
TEXT = ["book 2", "chapter 001-the square", "",
        "Tran is found by the pool near the blacksmith.",
        "Meanwhile, in the Crimson Citadel, the Queen is watching from a tower.",
        "Jorick enters the town walls and goes toward the barracks. The blacksmith watches.",
        "",
        "Keen comes out of Thang's house and sees Tran by the pool. Rain fell on the tower.", ""]
SCENE1 = scope.parse("4:0-4:46,6:0-6:82,8:0-8:58")   # line 8 only up to "...by the pool."


def occ_for(text):
    out, pos = [], 0
    for n, line in enumerate(text, 1):
        for i, m in enumerate(re.finditer(r"\w+", line)):
            out.append({"occ": f"w{n}_{i}", "line": n, "start": pos + m.start(), "end": pos + m.end(), "text": m.group()})
        pos += len(line) + 1
    return out


def offsets(text):
    return scope.offsets(text)


class FakeModel:
    def __init__(self, replies):
        self.replies, self.asked = list(replies), []

    def __enter__(self):
        self.orig = object_pass.chat
        object_pass.chat = lambda user, think, p=None, model=None, options=None: self.asked.append(user) or {
            "content": self.replies.pop(0) if self.replies else "none", "seconds": 0.1, "prompt_tokens": 1,
            "generated_tokens": 1, "thinking_chars": 0, "truncated": False}
        return self

    def __exit__(self, *exc):
        object_pass.chat = self.orig


class Scope(unittest.TestCase):
    def test_mask_keeps_offsets_and_ids(self):
        masked = scope.mask(TEXT, SCENE1)
        self.assertEqual([len(x) for x in masked], [len(x) for x in TEXT])
        self.assertEqual(masked[4].strip(), "")                               # the Queen's line is blank
        self.assertNotIn("tower", masked[7])                                  # line 8 after column 58 is blank
        kept = scope.keep_occurrences(occ_for(TEXT), TEXT, SCENE1)
        self.assertFalse([o for o in kept if o["line"] == 5])
        on8 = {o["text"]: o["occ"] for o in occ_for(TEXT) if o["line"] == 8}
        self.assertIn(on8["pool"], {o["occ"] for o in kept})                    # 'pool' on line 8 keeps its own id
        self.assertNotIn(on8["tower"], {o["occ"] for o in kept})                # 'tower' after the selection is gone
        self.assertEqual(scope.canonical(scope.parse("8:0-8:58,4:0-4:46")), "4:0-4:46,8:0-8:58")
        with self.assertRaises(scope.ScopeError):
            scope.ranges(TEXT, scope.parse("4:0-4:999"))                       # past the line's end

    def test_object_pass_model_sees_only_the_scene(self):
        masked = scope.mask(TEXT, SCENE1)
        with FakeModel(["4 | the pool | terrain\n4 | the blacksmith | structure\n5 | the Crimson Citadel | structure\n"
                        "6 | the barracks | structure\n8 | Thang's house | structure"]) as fake:
            res = object_pass.run(masked, scope.keep_occurrences(occ_for(TEXT), TEXT, SCENE1), offsets(TEXT),
                                  "b/c", 6000, False, {}, object_pass.LOCATIONS_PROMPT, model="m", options={})
        shown = "\n".join(fake.asked)
        self.assertNotIn("Queen", shown)
        self.assertNotIn("Citadel", shown)
        self.assertNotIn("tower", shown)
        surfaces = {e["surface"] for e in res["entries"]}
        self.assertEqual(surfaces, {"the pool", "the blacksmith", "the barracks", "Thang's house"})
        self.assertEqual([u["words"] for u in res["unverified"]], ["the Crimson Citadel"])  # not in the scope's text
        pool = next(e for e in res["entries"] if e["surface"] == "the pool")
        self.assertEqual(pool["lines"], [4, 8])                                  # text match within the scope only
        self.assertEqual(pool["mentions"][0]["ref"], "b/c#w4_4")                 # the source's own occurrence id

    def test_description_context_never_leaves_the_scene(self):
        masked = scope.mask(TEXT, SCENE1)
        disc = {"entries": [{"surface": "the barracks", "types": ["structure"], "named": False, "lines": [6],
                             "location_ref": "b/c#w6_9", "mentions": [{"line": 6, "source": "model", "ref": "b/c#w6_9"}]}]}
        with FakeModel(["6 | structure | the town walls\n5 | structure | a tower"]) as fake:
            res = ld.run(disc, masked, scope.keep_occurrences(occ_for(TEXT), TEXT, SCENE1), "b/c", "m", {})
        self.assertNotIn("[5]", fake.asked[0])
        self.assertNotIn("Queen", fake.asked[0])
        place = res["places"][0]
        self.assertEqual([f["words"] for f in place["facts"]], ["the town walls"])
        self.assertEqual(place["unverified"][0]["words"], "a tower")             # cited outside the scene: unverified

    def test_context_reading_retrieves_inside_the_scene_only(self):
        lines = scope.mask(TEXT, SCENE1)
        occ = scope.keep_occurrences(occ_for(TEXT), TEXT, SCENE1)
        subj = {"variants": [{"surface": "the pool", "types": ["terrain"], "named": False, "location_ref": "b/c#w4_4",
                              "mentions": [{"line": 4, "source": "model", "occ": ["w4_4"]}]}]}
        with FakeModel(["o1 | place\no2 | place"]) as fake:
            out = cr.read_subject("pool", subj, lines, occ, {}, "b/c", "m", {})
        self.assertEqual([r["line"] for r in out["occurrences"]], [4, 8])
        self.assertNotIn("Queen", fake.asked[0])
        self.assertNotIn("tower", fake.asked[0])


    def test_context_never_crosses_from_one_passage_to_the_next(self):
        lines = {4: "a" * 50, 8: "b" * 50, 12: "c" * 50}
        self.assertEqual(ld.context_lines(lines, [8]), [4, 8, 12])                     # whole chapter: neighbours
        self.assertEqual(ld.context_lines(lines, [8], groups=scope.selection_of_line(SCENE1)), [8])
        text = ["book 2", "chapter 001-x", "", "The pool.", "", "Rain fell on the pool and on the long roofs of the town."]
        spans = scope.parse("4:0-4:9,6:0-6:56")
        masked, occ = scope.mask(text, spans), scope.keep_occurrences(occ_for(text), text, spans)
        subj = {"variants": [{"surface": "pool", "types": ["terrain"], "named": False, "location_ref": "x",
                              "mentions": [{"line": 4, "source": "model", "occ": ["w4_1"]}]}]}
        with FakeModel(["o1 | place\no2 | place"]):
            whole = cr.read_subject("pool", subj, masked, occ, {}, "b/c", "m", {})
        with FakeModel(["o1 | place\no2 | place"]):
            scoped = cr.read_subject("pool", subj, masked, occ, {}, "b/c", "m", {}, spans)
        self.assertIn([4, 6], whole["paragraphs"])                                     # a short paragraph's neighbour
        self.assertEqual(scoped["paragraphs"], [[4, 4], [6, 6]])                       # each passage on its own


class Manifest(unittest.TestCase):
    def test_packets_split_at_lines_and_clip_columns(self):
        text = ["book 1", "chapter 001-x", ""] + [f"Line {n} by the shore. " + "sand " * 900 for n in range(4, 30)]
        sel = {"id": "sel.prov.0000000000000001", "start": {"line": 5, "col": 5}, "end": {"line": 20, "col": 10}}
        env = {"groups": {"terrain": [{"line": n, "words": "sand", "ref": f"b/c#w{n}_5", "categories": ["terrain"]}
                                      for n in range(4, 30)]}}
        ctx = {"subjects": []}
        scene = {"id": "scene.prov.0000000000000002", "number": 3, "label": "the landing",
                 "composition_revision": "comp-sha256:x"}
        packets = sm.packets_for(sel, text, env, ctx, "b/c", {"path": "p", "sha256": "s"}, scene, "5:5-20:10")
        self.assertGreater(len(packets), 1)
        for p in packets:
            size = len(json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
            self.assertLessEqual(size, sm.sd.MAX_PACKET_BYTES)
            self.assertEqual(p["scene"]["id"], scene["id"])
        self.assertEqual([p["part"] for p in packets], [[i, len(packets)] for i in range(1, len(packets) + 1)])
        lines = [m["line"] for p in packets for m in p["manuscript"]]
        self.assertEqual(lines, list(range(5, 21)))                                # every line once, in order
        self.assertEqual(packets[0]["manuscript"][0]["text"], text[4][5:])          # clipped to the selection
        self.assertEqual(packets[-1]["manuscript"][-1]["text"], text[19][:10])
        self.assertEqual({i["line"] for p in packets for i in p["inventory"]}, set(range(5, 21)))

    def test_a_line_too_large_alone_is_refused_not_cut(self):
        text = ["a", "b", "x " * 40000]
        sel = {"id": "sel.prov.0000000000000001", "start": {"line": 3, "col": 0}, "end": {"line": 3, "col": 80000}}
        with self.assertRaises(SystemExit):
            sm.packets_for(sel, text, {"groups": {}}, {"subjects": []}, "b/c", {"path": "p", "sha256": "s"},
                           {"id": "s", "number": 1, "label": "", "composition_revision": "c"}, "3:0-3:80000")


if __name__ == "__main__":
    unittest.main()
