"""tools/chapter-index: names -> Lexicon occurrences. Uses EngAIn's tokenizer read-only (skipped if absent)."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "chapter-index"))
import chapter_index as ci  # noqa: E402

ENGAIN = ci.DEFAULT_ENGAIN


@unittest.skipUnless(os.path.isdir(os.path.join(ENGAIN, "tier3", "lexicon")), "EngAIn Lexicon not present")
class ChapterIndex(unittest.TestCase):
    def setUp(self):
        self.manuscript, self.tok = ci.lexicon(ENGAIN)
        self.vault = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.vault)
        for group, name, extra in (("Characters", "Ana", "aliases:\n- the Seer\n"), ("Locations", "Star Needle", ""),
                                   ("Locations", "Star Needle Spire", "")):
            os.makedirs(os.path.join(self.vault, group), exist_ok=True)
            ref = name.lower().replace(" ", "_")
            with open(os.path.join(self.vault, group, f"{name}.md"), "w") as fh:
                fh.write(f"---\nid: proposed.x.{ref}\ntitle: {name}\n{extra}---\n")

    def occ(self, text):
        v = self.tok.Vocab()
        toks, _, _ = self.tok.tokenize(text, v)
        seen = {}
        out = []
        for t in toks:
            seen[t["id"]] = seen.get(t["id"], 0) + 1
            k = seen[t["id"]]
            out.append({"occ": t["id"] if k == 1 else f"{t['id']}occ{k}", "line": t["line"], "start": t["start"],
                        "end": t["end"], "text": t["text"]})
        return out

    def index(self, text, counts=None):
        return ci.index_chapter("b/c", self.occ(text), ci.codex_names(self.vault, self.tok), counts or {},
                                self.manuscript, set())

    def test_longest_name_wins_and_possessives_count(self):
        idx = self.index("Ana’s gaze rose to the Star Needle Spire. Then the Star Needle hummed.\n")
        k = idx["known"]
        self.assertEqual(len(k["proposed.x.ana"]["occurrences"]), 1)
        self.assertEqual(len(k["proposed.x.star_needle_spire"]["occurrences"]), 1)
        self.assertEqual(len(k["proposed.x.star_needle"]["occurrences"]), 1)

    def test_lowercase_alias_matches_sentence_initially_and_occurrence_ids_resolve(self):
        text = "The Seer waited. Later the Seer spoke.\n"
        idx = self.index(text)
        occ = idx["known"]["proposed.x.ana"]["occurrences"]
        self.assertEqual([o["text"] for o in occ], ["The Seer", "the Seer"])
        self.assertEqual([text[o["start"]:o["end"]] for o in occ], ["The Seer", "the Seer"])

    def test_candidates_need_a_mid_sentence_use_or_repeats(self):
        idx = self.index("Unwrapping it, Sella smiled. Sella left.\n", counts={"Sella": 2, "Unwrapping": 1})
        self.assertEqual(list(idx["candidates"]), ["Sella"])

    def test_tsv_with_bare_quote_tokens_is_read_whole(self):
        path = os.path.join(self.vault, "o.tsv")
        with open(path, "w") as fh:
            fh.write('occ\tid\tn\tline\tstart\tend\ttext\np1\tp1\t1\t1\t0\t1\t"\nw2\tw2\t1\t1\t1\t4\tAna\np1occ2\tp1\t2\t1\t4\t5\t"\n')
        self.assertEqual([r["text"] for r in ci.read_occurrences(path)], ['"', "Ana", '"'])


if __name__ == "__main__":
    unittest.main()
