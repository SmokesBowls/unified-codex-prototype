"""Ob-Scene Profile compilation.

Geralt fixture (tests/fixtures/geralt_profile.md): a byte-for-byte copy of the owner's hand-filled
`codex_vault/Templates/geralt profile.md`. Its numbers are authored design values, not manuscript evidence; the test
proves they survive compilation unchanged and structured (pools keep current/max apart, tables keep every column).

Run from the repo root:  python3 -m pytest -q -p no:cacheprovider tests/test_profile.py
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True
sys.path.insert(0, ROOT)

from codex import evidence as ev  # noqa: E402
from codex.compile import compile_vault  # noqa: E402

LAYOUT = os.path.join(ROOT, "codex_vault", "Sheetsmith layouts", "Ob-Scene Profile.sheetsmith")
GERALT = os.path.join(HERE, "fixtures", "geralt_profile.md")
# Jorik fixture: verbatim Busy Goblins output of preset `jorik ch036 profile` (qwen3:8b, run 5 of 6, 2026-12-16) on the
# ch036 evidence lines (jorik_ch036_evidence.md, a copy of the Goblin Sources note). It passes sheet_check, yet its prose
# was reviewed and is NOT accurate: "calloused hands" is invented, line 100's Sound Aspect redirect is Geralt's, the
# alias "scout" is a role, and the bow is missing from Equipment. The test proves only what tools can: a valid Profile
# with no manufactured mechanical values. Prose accuracy is the author's review.
JORIK = os.path.join(HERE, "fixtures", "jorik_profile_goblin.md")
JORIK_EVIDENCE = os.path.join(HERE, "fixtures", "jorik_ch036_evidence.md")
ATTR_COLS = ("base", "effective", "max_capacity", "current", "qualitative_capability", "provenance")
BOW = ("---\nid: proposed.obj.horn_bow\ncategory: object\ntitle: horn bow\n---\n")


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms_root, _ = ev.resolve_manuscript_root()

    def setUp(self):
        self.v = tempfile.mkdtemp(prefix="profile_test_")
        self.addCleanup(shutil.rmtree, self.v)
        os.makedirs(os.path.join(self.v, "Sheetsmith layouts"))
        shutil.copy(LAYOUT, os.path.join(self.v, "Sheetsmith layouts"))
        os.makedirs(os.path.join(self.v, "Characters"))

    def note(self, name, text):
        with open(os.path.join(self.v, "Characters", name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def compile(self):
        return compile_vault(self.v, self.ms_root)

    def record(self, out, stem):
        return next(r for r in out["records"] if r["document_ref"]["path"] == f"Characters/{stem}.md")

    def errors_for(self, body, fm=""):
        self.note("T.md", f"---\nsheet-layout: Ob-Scene Profile\n{fm}---\n\n{body}")
        return self.compile()["validation"]["errors"]

    # --- Geralt: authored mechanical values survive compilation unchanged ---
    def test_geralt_authored_values_survive_unchanged(self):
        shutil.copy(GERALT, os.path.join(self.v, "Characters", "Geralt profile.md"))
        out = self.compile()
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"])
        r = self.record(out, "Geralt profile")
        self.assertEqual((r["record_ref"], r["category"], r["title"], r["entity_id"]),
                         ("proposed.char.geralt_profile", "character", "Geralt", None))
        p = r["properties"]
        self.assertEqual(p["profile_basis"], "design")
        prof = p["profile"]
        self.assertEqual(prof["Identity"], {"name": "Geralt", "entity_id": "n/a", "species": "Human",
                                            "active_form_id": "Slave", "level": "01", "progression_stage": "01",
                                            "schema_version": "n/a"})
        self.assertEqual(prof["resource.hp"], {"current": 100, "max": 100})
        self.assertEqual(prof["resource.stamina"], {"current": 100, "max": 100})
        self.assertEqual(prof["resource.void"], {"current": 0, "max": 0})   # written "00"
        self.assertEqual(prof["resource.vrill"], {"current": 30, "max": 30})
        base = {"attr.str": 15, "attr.agi": 12, "attr.con": 14, "attr.per": 12, "attr.int": 13, "attr.wil": 14,
                "attr.end": 16}
        self.assertEqual(list(prof["Attributes"]), list(base))
        for row, value in base.items():
            self.assertEqual(prof["Attributes"][row], {c: (value if c == "base" else None) for c in ATTR_COLS})
        # empty headings stay absent: nothing is defaulted or derived
        self.assertEqual(set(prof), {"Identity", "resource.hp", "resource.stamina", "resource.void",
                                     "resource.vrill", "Attributes"})
        # nothing is flattened into scalar properties
        self.assertFalse({"hp", "max_hp", "stats_max_hp", "attr.str", "resource.hp", "species"} & set(p))
        self.assertTrue(any("entity_id 'n/a' kept as written" in w for w in out["validation"]["warnings"]))

    # --- Jorik: narrative extraction yields a valid Profile without manufactured mechanical values ---
    def test_jorik_extraction_is_valid_and_has_no_mechanical_values(self):
        sys.path.insert(0, os.path.join(ROOT, "tools", "sheet-check"))
        import sheet_check
        fails = [r for r in sheet_check.check(JORIK, JORIK_EVIDENCE, self.v, "Jorik") if r["level"] == "FAIL"]
        self.assertEqual(fails, [])
        shutil.copy(JORIK, os.path.join(self.v, "Characters", "Jorik.md"))
        out = self.compile()
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"])
        prof = self.record(out, "Jorik")["properties"]["profile"]
        self.assertEqual(set(prof), {"Identity", "Appearance", "Backstory", "Equipment"})  # no resource/state/attr
        self.assertEqual(prof["Equipment"]["quiver"]["qty"], 1)  # "a quiver of heavy arrows" [58]: stated
        self.assertEqual({row["durability"] for row in prof["Equipment"].values()}, {None})

    # --- structure is enforced, never guessed ---
    def test_pool_keeps_only_current_and_max(self):
        errs = self.errors_for("## resource.hp\n\n```sheet\ncurrent: 5\nmax: 10\nregen: 2\n```\n")
        self.assertTrue(any("unknown key 'regen'" in e for e in errs), errs)

    def test_track_level_is_an_index_within_the_levels(self):
        errs = self.errors_for("## state.consciousness\n\n```sheet\nvalue: 7\n```\n")
        self.assertTrue(any("not an index 0..3" in e for e in errs), errs)

    def test_table_header_must_match_the_layout(self):
        errs = self.errors_for("## Attributes\n\n| element | base | bonus |\n|---|---|---|\n| attr.str | 3 | 1 |\n")
        self.assertTrue(any("does not match the layout" in e for e in errs), errs)

    def test_number_column_refuses_words(self):
        errs = self.errors_for("## Attributes\n\n| element | base |\n|---|---|\n| attr.str | strong |\n")
        self.assertTrue(any("'strong' is not a number" in e for e in errs), errs)

    def test_identity_and_frontmatter_cannot_both_declare_the_name(self):
        errs = self.errors_for("## Identity\n\n```sheet\nname: Testa\n```\n", fm="title: Testa\n")
        self.assertTrue(any("Identity name and frontmatter title" in e for e in errs), errs)

    def test_equipment_link_resolves_to_a_record_reference(self):
        with open(os.path.join(self.v, "horn bow.md"), "w", encoding="utf-8") as fh:
            fh.write(BOW)
        self.note("Jor.md", "---\nsheet-layout: Ob-Scene Profile\n---\n\n## Equipment\n\n"
                            "| item | qty | worn | item_ref | durability | provenance |\n|---|---|---|---|---|---|\n"
                            "| horn bow | 1 | no | [[horn bow]] |  | [54] |\n| arrows |  |  |  |  | [58] |\n")
        out = self.compile()
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"])
        eq = self.record(out, "Jor")["properties"]["profile"]["Equipment"]
        self.assertEqual(eq["horn bow"], {"qty": 1, "worn": False, "item_ref": "proposed.obj.horn_bow",
                                          "durability": None, "provenance": "[54]"})
        self.assertEqual(eq["arrows"]["qty"], None)

    def test_unresolved_equipment_link_is_an_error(self):
        errs = self.errors_for("## Equipment\n\n| item | item_ref |\n|---|---|\n| sword | [[no such sword]] |\n")
        self.assertTrue(any("unresolved link [[no such sword]]" in e for e in errs), errs)

    def test_wikilink_alias_pipe_is_not_a_cell_boundary(self):
        with open(os.path.join(self.v, "horn bow.md"), "w", encoding="utf-8") as fh:
            fh.write(BOW)
        self.note("Jor.md", "---\nsheet-layout: Ob-Scene Profile\n---\n\n## Equipment\n\n"
                            "| item | item_ref |\n|---|---|\n| bow | [[horn bow|the bow]] |\n")
        out = self.compile()
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"])
        self.assertEqual(self.record(out, "Jor")["properties"]["profile"]["Equipment"]["bow"]["item_ref"],
                         "proposed.obj.horn_bow")


if __name__ == "__main__":
    unittest.main()
