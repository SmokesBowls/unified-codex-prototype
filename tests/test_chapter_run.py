"""tools/chapter-profiles/chapter_run.py: the deterministic parts (cast, evidence, chunks, combine). No model calls."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-profiles"))
import chapter_run  # noqa: E402
import sheet_check  # noqa: E402  (chapter_run put tools/sheet-check on the path)

CHAPTER = ["The camp was quiet.", "Ana strung her bow.", "Bram's lantern swung.", "The scout Anabel waited.",
           "Ana and Bram climbed.", "Bram\u2019s pack and Ana'Vel's map."]


class ChapterRun(unittest.TestCase):
    def setUp(self):
        self.vault = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.vault)
        os.makedirs(os.path.join(self.vault, "Characters"))
        for name, extra in (("Ana", ""), ("Bram", "aliases:\n- the lantern man\n"), ("Cole", "")):
            with open(os.path.join(self.vault, "Characters", f"{name}.md"), "w") as fh:
                fh.write(f"---\nid: proposed.char.{name.lower()}\ntitle: {name}\n{extra}---\n")

    def test_cast_is_exact_text_only(self):
        people = {p["name"]: p["lines"] for p in chapter_run.cast(CHAPTER, self.vault)}
        self.assertEqual(people, {"Ana": [2, 5], "Bram": [3, 5, 6]})  # possessives count; "Anabel" and "Ana'Vel" are not Ana

    def test_chunks_stay_under_the_cap_and_keep_order(self):
        lines = ["x" * 50] * 10
        parts = chapter_run.chunks(list(range(1, 11)), lines, cap=130)
        self.assertEqual(parts, [[1, 2], [3, 4], [5, 6], [7, 8], [9, 10]])

    def test_evidence_is_read_back_with_chapter_line_numbers(self):
        path = os.path.join(self.vault, "ev.md")
        open(path, "w").write(chapter_run.evidence_text("Ana", [2, 5], CHAPTER, "test.md"))
        self.assertEqual(sheet_check.read_source(path), {2: CHAPTER[1], 5: CHAPTER[4]})

    def test_combine_unions_equipment_and_prose_in_order(self):
        head = "---\nsheet-layout: Ob-Scene Profile\n---\n\n"
        eq = "| item | qty | worn | item_ref | durability | provenance |\n|---|---|---|---|---|---|\n"
        d1 = head + "## Identity\n\n```sheet\nname: Ana\naliases:\n```\n\n## Equipment\n\n" + eq + \
            "| bow |  | no |  |  | [2] |\n\n## Backstory\n\nShe strung her bow [2].\n"
        d2 = head + "## Identity\n\n```sheet\nname: Ana\naliases: the scout\n```\n\n## Equipment\n\n" + eq + \
            "| Bow |  | no |  |  | [5] |\n| rope |  | no |  |  | [5] |\n\n## Backstory\n\nShe climbed [5].\n"
        out = chapter_run.combine([d1, d2], ["Identity", "resource.hp", "Equipment", "Appearance", "Backstory"])
        self.assertIn("name: Ana\naliases: the scout\n", out)
        self.assertIn("| bow |  | no |  |  | [2] |\n| rope |  | no |  |  | [5] |", out)   # "Bow" is the same item
        self.assertIn("## Backstory\n\nShe strung her bow [2]. She climbed [5].", out)
        self.assertIn("## resource.hp\n\n## Equipment", out)   # mechanical sections stay empty


SRC = {10: "Ana strung her bow and slung two quivers.", 11: "Bram lifted his lantern.",
       12: "Ana checked the rope at her belt."}
EQ_HEAD = "| item | qty | worn | item_ref | durability | provenance |\n|---|---|---|---|---|---|\n"


def draft(rows: str) -> str:
    return ("---\nsheet-layout: Ob-Scene Profile\n---\n\n## Identity\n\n```sheet\nname: Ana\n```\n\n"
            "## Equipment\n\n" + EQ_HEAD + rows + "\n## Backstory\n\nShe strung her bow [10].\n")


class Corrections(ChapterRun):
    def correct(self, rows):
        import correct
        return correct.correct(draft(rows), SRC, self.vault, "Ana")

    def test_unstated_qty_cleared_stated_qty_kept(self):
        text, cor, q = self.correct("| bow | 1 | no |  |  | [10] |\n| quivers | 2 | no |  |  | [10] |\n")
        self.assertIn("| bow |  | no |  |  | [10] |", text)
        self.assertIn("| quivers | 2 | no |  |  | [10] |", text)    # "two quivers" states the count
        self.assertEqual([(c["item"], c["field"], c["was"]) for c in cor], [("bow", "qty", "1")])
        self.assertEqual(q, [])

    def test_bad_citation_dropped_when_another_holds(self):
        text, cor, q = self.correct("| rope |  | no |  |  | [10, 12] |\n")
        self.assertIn("| rope |  | no |  |  | [12] |", text)
        self.assertEqual(cor[0]["field"], "provenance")

    def test_row_quarantined_with_lines_and_reason_not_lost(self):
        text, cor, q = self.correct("| rope |  | no |  |  | [10] |\n| lantern |  | no |  |  | [11] |\n"
                                    "| bow |  | no |  |  | [10] |\n")
        self.assertNotIn("| rope |", text)
        self.assertNotIn("| lantern |", text)
        self.assertIn("| bow |  | no |  |  | [10] |", text)
        rope, lantern = q
        self.assertEqual(rope["row"], "| rope |  | no |  |  | [10] |")
        self.assertEqual(rope["cited_lines"], {10: SRC[10]})
        self.assertEqual(rope["lines_with_character"], [12])        # where the item does stand with Ana
        self.assertIn("only to another character", lantern["reasons"][0])
        import correct
        md = correct.quarantine_md("Ana", q)
        self.assertIn("`| rope |  | no |  |  | [10] |`", md)
        self.assertIn("> [10] " + SRC[10], md)

    def test_every_row_quarantined_leaves_an_empty_section(self):
        text, _, q = self.correct("| rope |  | no |  |  | [10] |\n")
        self.assertIn("## Equipment\n\n## Backstory", text)
        self.assertEqual(len(q), 1)

    def test_clean_draft_unchanged(self):
        d = draft("| bow |  | no |  |  | [10] |\n")
        import correct
        self.assertEqual(correct.correct(d, SRC, self.vault, "Ana"), (d, [], []))


class Resume(ChapterRun):
    def setUp(self):
        super().setUp()
        shutil.copytree(os.path.join(ROOT, "codex_vault", "Sheetsmith layouts"),
                        os.path.join(self.vault, "Sheetsmith layouts"))

    def resume(self, calls, attempts=2):
        import types
        a = types.SimpleNamespace(vault=self.vault, attempts=attempts)
        ev = "\n".join(f"[{n}] {line}" for n, line in SRC.items()) + "\n"
        orig = chapter_run.run_chain

        def fake(vault, preset, evidence):
            calls.append(1)
            return draft("| bow |  | no |  |  | [10] |\n"), [{"block": "b", "seconds": 5}], ["x"]
        chapter_run.run_chain = fake
        try:
            return chapter_run.run_part(self.vault, [10, 12], ev, "sha", a, {}, "Ana")
        finally:
            chapter_run.run_chain = orig

    def test_saved_failing_try_is_corrected_without_a_model_call(self):
        pdir = os.path.join(self.vault, "parts", chapter_run.part_key("sha", [10, 12]))
        os.makedirs(pdir)
        open(os.path.join(pdir, "try1.md"), "w").write(draft("| bow | 1 | no |  |  | [10] |\n"))
        calls = []
        c = self.resume(calls)
        self.assertEqual((c["accepted"], calls), (1, []))
        self.assertEqual(c["corrections"][0]["field"], "qty")

    def test_accepted_chunk_is_not_run_again(self):
        calls = []
        self.assertEqual(self.resume(calls)["accepted"], 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.resume(calls)["accepted"], 1)
        self.assertEqual(len(calls), 1)                              # resumed: no second call
        self.assertTrue(os.path.exists(os.path.join(self.vault, "parts", chapter_run.part_key("sha", [10, 12]),
                                                    "try1.block1.md")))


if __name__ == "__main__":
    unittest.main()
