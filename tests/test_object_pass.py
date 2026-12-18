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
    def run_pass(self, answer):
        orig = op.chat
        op.chat = lambda user, think: {"content": answer, "seconds": 1.0, "prompt_tokens": 1, "generated_tokens": 1,
                                       "thinking_chars": 0, "truncated": True}
        try:
            offsets, pos = [], 0
            for ln in TEXT:
                offsets.append(pos)
                pos += len(ln) + 1
            return op.run(TEXT, occ_for(TEXT), offsets, "b/c", 10000, False)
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
        a = types.SimpleNamespace(out=d, think=False, chunk=6000)
        cfg = op.settings(a)
        os.makedirs(os.path.join(d, "003 c"))
        json.dump({"source": {"sha256": "abc"}, "settings": cfg, "counts": {}},
                  open(os.path.join(d, "003 c", "003 objects.json"), "w"))
        res, new = op.process(meta, a, {}, cfg)          # no text, ledger or model needed: it is skipped
        self.assertFalse(new)
        self.assertIsNone(op.done(os.path.join(d, "003 c", "003 objects"), {**meta, "sha256": "changed"}, cfg))


if __name__ == "__main__":
    unittest.main()
