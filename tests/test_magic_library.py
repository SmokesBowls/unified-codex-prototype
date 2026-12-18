import io, json, os, sys, tempfile, unittest, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "magic-library"))
import consolidate as c  # noqa: E402


class MagicLibrary(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, "src")
        os.makedirs(self.src)
        open(os.path.join(self.src, "fire chain.txt"), "w").write("v1")
        open(os.path.join(self.src, "notes.txt"), "w").write("not selected")
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("inner/water chain.txt", "w")
            zf.writestr("../escape.txt", "x")
        open(os.path.join(self.src, "magic chains.zip"), "wb").write(z.getvalue())
        self.vault = os.path.join(self.d, "vault")
        self.orig = c.ORIGINS
        c.ORIGINS = [("lore", self.src, "keyword")]

    def tearDown(self):
        c.ORIGINS = self.orig

    def run_it(self):
        c.main(["--vault", self.vault])
        return json.load(open(os.path.join(self.vault, "Magic Library", "source_manifest.json")))

    def test_copy_extract_verify_and_never_overwrite(self):
        m = self.run_it()
        paths = {r["vault_path"] for r in m["files"]}
        self.assertIn("Magic Library/lore/fire chain.txt", paths)
        self.assertNotIn("Magic Library/lore/notes.txt", paths)                       # not magic by name
        self.assertIn("Magic Library/_extracted/lore/magic chains.zip/inner/water chain.txt", paths)
        self.assertTrue(any("unsafe path" in s for s in m["summary"]["missing_or_skipped"]))
        self.assertFalse(os.path.exists(os.path.join(self.vault, "Magic Library", "_extracted", "lore", "escape.txt")))
        self.assertEqual(m["summary"]["verified"], len(m["files"]))
        open(os.path.join(self.src, "fire chain.txt"), "w").write("v2")              # original changes later
        m = self.run_it()
        lib = os.path.join(self.vault, "Magic Library", "lore")
        self.assertEqual(open(os.path.join(lib, "fire chain.txt")).read(), "v1")     # first copy kept
        self.assertEqual(open(os.path.join(lib, "fire chain (variant 2).txt")).read(), "v2")
        self.assertEqual(m["summary"]["conflicts_written_as_variant_copies"], 1)


if __name__ == "__main__":
    unittest.main()


import organize as o  # noqa: E402


def row(vp, h, arc=None, orig=None):
    return {"vault_path": "Magic Library/" + vp, "sha256": h, "archive_of_origin": arc,
            "original_path": orig or "/src/" + vp}


class Organize(unittest.TestCase):
    def test_norm_is_for_grouping_only(self):
        self.assertEqual(o.norm("Trần personal_spells(2).txt"), "tran personal spells")
        self.assertEqual(o.norm("chain_mr_sketch.py.txt"), "chain mr sketch.py")

    def test_plan(self):
        rows = [row("lore/heros/tran personal spells.txt", "a"),
                row("lore/heros/tran personal spells(1).txt", "a"),            # numbered copy, same bytes: once
                row("old/heros/tran personal spells.txt", "b"),                # same name, other bytes: kept
                row("lore/x/notes about stuff.txt", "c"),                      # no rule: unclassified
                row("lore/chains.zip", "z", orig="/src/chains.zip"),
                row("_extracted/lore/chains.zip/fire chain.txt", "d", arc="/src/chains.zip"),
                row("lore/fire chain.txt", "d"),
                row("lore/kien personal spells.txt", "k"), row("lore/codex triggers /magic/Spark_merge.md", "r"),
                row("lore/might want/extra spells.txt", "e"), row("lore/.directory", "j")]
        p = o.plan({"files": rows})
        dests = sorted(i["dest"] for i in p["items"])
        self.assertEqual(dests, ["01 Character Magic/Keen/kien personal spells.txt",   # one character
                                 "01 Character Magic/Tran/tran personal spells (version 2).txt",
                                 "01 Character Magic/Tran/tran personal spells.txt",
                                 "03 Chains and Combinations/fire chain.txt",
                                 "14 Unclassified/notes about stuff.txt", "15 Common Magic/extra spells.txt",
                                 "16 Rune Magic — Game Two/Spark_merge.md"])                  # no owner assumed
        self.assertEqual(p["excluded"], [{"vault_path": "Magic Library/lore/.directory", "why": "clutter"}])
        self.assertEqual(p["skipped_archives"], ["Magic Library/lore/chains.zip"])
        tran = next(i for i in p["items"] if i["dest"].endswith("spells.txt"))
        self.assertEqual(len(tran["sources"]), 2)                               # every source path recorded


import magic_index as mi  # noqa: E402


class MagicIndex(unittest.TestCase):
    def test_entries_keep_text_and_mark_numbers(self):
        lines = ["Core Spells (3-5)", "Crimson Flames", "", "    Effect: A fire attack with a 10% Burn for 2 turns.",
                 "    Element: Fire", "Flame's Fury:", "    Base Effect:", "        Deals direct damage.",
                 "A paragraph of prose that is not a spell.", "Lonely Title", "more prose follows here."]
        es = mi.entries(lines)
        self.assertEqual([e["name"] for e in es], ["Crimson Flames", "Flame's Fury"])
        self.assertEqual(es[0]["fields"][0]["text"], "A fire attack with a 10% Burn for 2 turns.")
        self.assertEqual(es[0]["placeholder_numbers"], ["10%", "2 turns"])
        self.assertEqual(es[1]["fields"][0]["text"], "Deals direct damage.")   # continuation joined
        self.assertTrue(all(e["spell_like"] for e in es))

    def test_level_headings_and_bulleted_prose(self):
        lines = ["LIGHTNING:", "Level 1:", "* Basic Attack: Thunder strike (95 damage)", "* MP Cost: 30",
                 "In Game:", "· Phoenix's Mercy (Single-Target Rebirth):", "Revives one ally at low health.",
                 "Crucially:", "This prose belongs to no entry."]
        es = mi.entries(lines)
        self.assertEqual([e["name"] for e in es], ["LIGHTNING — Level 1", "Phoenix's Mercy (Single-Target Rebirth)"])
        self.assertEqual(es[1]["fields"], [{"label": "Description", "text": "Revives one ally at low health.",
                                            "line": 7, "from_prose": True}])
