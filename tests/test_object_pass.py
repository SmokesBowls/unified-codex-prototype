"""tools/chapter-index/object_pass.py: Python side only (the model call is replaced)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
import object_pass as op  # noqa: E402

TEXT = ["book 1", "chapter 001-test", "She pulled on ordinary gloves and a horn bow.",
        "",
        "The relic: *Ordinary Gloves*, stitched in gold.",
        "",
        "Later the ordinary gloves were torn."]


def occ_for(text):
    """Word occurrences with absolute offsets, like a Lexicon ledger."""
    out, pos = [], 0
    for n, line in enumerate(text, 1):
        for i, m in enumerate(__import__("re").finditer(r"\w+", line)):
            out.append({"occ": f"w{n}_{i}", "line": n, "start": pos + m.start(), "end": pos + m.end(), "text": m.group()})
        pos += len(line) + 1
    return out


class ObjectPass(unittest.TestCase):
    def run_pass(self, answer, prompt=op.PROMPT):
        orig = op.chat
        self.prompts = []
        op.chat = lambda user, think, p: self.prompts.append(p) or {"content": answer, "seconds": 1.0, "prompt_tokens": 1, "generated_tokens": 1,
                                       "thinking_chars": 0, "truncated": True}
        try:
            offsets, pos = [], 0
            for ln in TEXT:
                offsets.append(pos)
                pos += len(ln) + 1
            return op.run(TEXT, occ_for(TEXT), offsets, "b/c", 10000, False, prompt=prompt)
        finally:
            op.chat = orig

    def test_verify_keep_case_variants_unverified_and_text_matches(self):
        res = self.run_pass("3 | ordinary gloves\n3 | Horn Bow | ?\n5 | Ordinary Gloves\n5 | silver ring\n1 | book\n")
        e = {x["surface"]: x for x in res["entries"]}
        self.assertEqual(set(e), {"ordinary gloves", "horn bow", "Ordinary Gloves"})   # surface copied from the text
        self.assertEqual(e["ordinary gloves"]["count"], 2)                               # line 5 found by text match
        self.assertEqual([m["source"] for m in e["ordinary gloves"]["mentions"]], ["model", "text match"])
        self.assertEqual(e["Ordinary Gloves"]["variants"], ["ordinary gloves"])          # not merged: styling counts
        self.assertIn("emphasis", e["Ordinary Gloves"]["styling"])
        self.assertTrue(e["horn bow"]["unsure"])
        self.assertEqual(res["unverified"], [{"line": 5, "words": "silver ring", "unsure": False}, {"line": 1, "words": "book", "unsure": False}])
        self.assertEqual(e["horn bow"]["mentions"][0]["occ"], ["w3_7", "w3_8"])
        self.assertEqual(e["horn bow"]["mentions"][0]["ref"], "b/c#w3_7")

    def test_rejected_and_truncated_are_counted(self):
        res = self.run_pass("Here are the objects:\n3 | ordinary gloves\n")
        self.assertEqual(res["unparsed"], ["Here are the objects:"])
        self.assertEqual(res["counts"]["truncated_calls"], 1)

    def test_finished_chapter_is_not_redone(self):
        import tempfile, types, os, json
        d = tempfile.mkdtemp()
        meta = {"chapter_key": "b/c", "path": "book_01_x/003_c.md", "sha256": "abc"}
        a = types.SimpleNamespace(out=d, think=False, chunk=6000, kind="objects", model=op.MODEL, options=op.OPTIONS)
        cfg = op.settings(a)
        os.makedirs(os.path.join(d, "003 c"))
        json.dump({"source": {"sha256": "abc"}, "settings": cfg, "counts": {}},
                  open(os.path.join(d, "003 c", "003 objects.json"), "w"))
        res, new = op.process(meta, a, {}, cfg)          # no text, ledger or model needed: it is skipped
        self.assertFalse(new)
        self.assertIsNone(op.done(os.path.join(d, "003 c", "003 objects"), {**meta, "sha256": "changed"}, cfg))
        m, o = op.kind_defaults("locations")
        self.assertEqual(op.kind_defaults("objects"), (op.MODEL, op.OPTIONS))       # objects unchanged
        self.assertEqual((m, o["temperature"], o["presence_penalty"]), ("qwen3.5:9b", 0, 0))
        self.assertNotEqual(op.settings(types.SimpleNamespace(**{**vars(a), "kind": "locations", "model": m,
                                                                 "options": o})), cfg)

    def test_locations_use_their_own_prompt_and_note(self):
        res = self.run_pass("3 | horn bow | structure\n", prompt=op.LOCATIONS_PROMPT)
        self.assertEqual(self.prompts[0], op.LOCATIONS_PROMPT)
        res.update(chapter_number="003", source={"path": "p", "sha256": "s"})
        md = op.note_md(res, "locations")
        self.assertIn("index_kind: locations", md)
        self.assertIn("# Locations · b/c", md)


LOC = ["book 1", "chapter 002-places", "The Echo Tower rose over the stairwell and the Echo Tower gate.", "",
       "Snow-capped peaks. The stairwell was cold; Mika waited.", "", "Later the Echo Tower fell silent."]


class LocationPass(unittest.TestCase):
    def run_loc(self, answers):
        replies = list(answers)
        asked = []
        orig = op.chat
        op.chat = lambda user, think, p: asked.append(user) or replies.pop(0)
        try:
            offsets, pos = [], 0
            for ln in LOC:
                offsets.append(pos)
                pos += len(ln) + 1
            return op.run(LOC, occ_for(LOC), offsets, "b/c", 10000, False, {"echo tower": "location Echo Tower"},
                          prompt=op.LOCATIONS_PROMPT), asked
        finally:
            op.chat = orig

    @staticmethod
    def reply(text, truncated=False):
        return {"content": text, "seconds": 1.0, "prompt_tokens": 1, "generated_tokens": 1, "thinking_chars": 0,
                "truncated": truncated}

    def test_types_naming_rejections_and_text_matches(self):
        res, _ = self.run_loc([self.reply("3 | The Echo Tower | structure\n3 | the stairwell | structure\n3 | the | terrain\n"
                                          "5 | Snow-capped peaks | terrain\n5 | Mika | not_place\n5 | , | ambiguous\n"
                                          "5 | The stairwell | sideways\n")])
        e = {x["surface"]: x for x in res["entries"]}
        self.assertTrue(e["The Echo Tower"]["named"])                     # capital beyond the first word
        self.assertFalse(e["the stairwell"]["named"])
        self.assertFalse(e["Snow-capped peaks"]["named"])                 # sentence-initial capital only
        self.assertEqual(e["Mika"]["types"], ["not_place"])               # kept for review, not dropped
        self.assertEqual(e["The stairwell"]["types"], ["untyped"])        # unknown type is not guessed
        self.assertEqual([r["words"] for r in res["rejected"]], ["the", ","])
        self.assertNotIn("the", e)
        self.assertEqual(e["the stairwell"]["text_match_count"], 0)
        tm = [m for m in e["The Echo Tower"]["mentions"] if m["source"] == "text match"]
        self.assertEqual(tm, [])                                          # 'the Echo Tower' differs in case: own surface
        self.assertEqual(res["counts"]["incomplete_lines"], 0)
        self.assertEqual(e["The Echo Tower"]["location_ref"], "b/c#w3_0")                # first cited occurrence

    def test_text_matches_are_evidence_not_typed(self):
        res, _ = self.run_loc([self.reply("3 | Echo Tower | structure\n")])
        e = {x["surface"]: x for x in res["entries"]}["Echo Tower"]
        self.assertEqual((e["model_count"], e["text_match_count"]), (2, 1))  # both in the cited line; line 7 by text
        self.assertTrue(all("type" not in m for m in e["mentions"] if m["source"] == "text match"))
        md = op.note_md(res | {"chapter_number": "002", "source": {"path": "p", "sha256": "s"}}, "locations")
        self.assertIn("text matches ×1", md)

    def test_cut_off_reply_asks_again_and_records_incomplete(self):
        res, asked = self.run_loc([self.reply("3 | the stairwell | structure\n3 | the stairwell | structure", True),
                                   self.reply("7 | the Echo Tower | structure\n")])
        self.assertEqual(len(asked), 2)
        self.assertNotIn("[3]", asked[1])                                  # only the lines it never reached
        self.assertIn("[5]", asked[1])
        self.assertEqual(res["incomplete"][0]["lines"], [3, 3])
        md = op.note_md(res | {"chapter_number": "002", "source": {"path": "p", "sha256": "s"}}, "locations")
        self.assertIn("Incomplete extraction", md)

    def test_cut_off_with_nothing_reached_marks_the_whole_chunk(self):
        res, asked = self.run_loc([self.reply("I will list the places:", True)])
        self.assertEqual(len(asked), 1)
        self.assertEqual(res["incomplete"][0]["lines"], [3, 7])

if __name__ == "__main__":
    unittest.main()
