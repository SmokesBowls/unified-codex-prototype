"""tools/sheet-check on the Ob-Scene Profile layout: mechanical values only where the source states them, the
Equipment table checked like Character's Starting items, and merge keeping supported and hand-written values.

Runs on a temporary vault (the real Profile layout plus two made-up characters); the Codex vault is never written.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "sheet-check"))
import merge_profile  # noqa: E402
import sheet_check  # noqa: E402

LAYOUT = os.path.join(ROOT, "codex_vault", "Sheetsmith layouts", "Ob-Scene Profile.sheetsmith")
SOURCE = """[1] The scout Ana wore a cloak, her bow slung and twelve arrows in her quiver.
[2] Bram raised the lantern high. Ana watched him.
[3] Ana had walked these hills for 30 years.
"""
EQUIP_HEAD = "| item | qty | worn | item_ref | durability | provenance |\n|---|---|---|---|---|---|\n"
ATTR_HEAD = "| element | base | effective | max_capacity | current | qualitative_capability | provenance |\n" \
            "|---|---|---|---|---|---|---|\n"


def sections():
    """The Profile's section labels in layout order (tab groups are not sections)."""
    kinds = sheet_check.layout_kinds(os.path.dirname(os.path.dirname(LAYOUT)), "Ob-Scene Profile")
    return [lb for lb in merge_profile.load_layout(os.path.dirname(os.path.dirname(LAYOUT)), "Ob-Scene Profile")
            if kinds.get(lb) not in sheet_check.CONTAINERS]


def profile(equipment="", hp="", attrs="", fm=""):
    """A complete Profile note: every heading, these sections filled, the rest empty (= absent)."""
    filled = {"Identity": "```sheet\nname: Ana\n```", "resource.hp": hp, "Attributes": ATTR_HEAD + attrs,
              "Equipment": EQUIP_HEAD + equipment, "Appearance": "A scout in a cloak. [1]"}
    body = "".join(f"## {lb}\n\n{filled.get(lb, '').strip()}\n\n" for lb in sections())
    return f"---\nsheet-layout: Ob-Scene Profile\n{fm}---\n\n{body}"


class ProfileTools(unittest.TestCase):
    def setUp(self):
        self.vault = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.vault)
        os.makedirs(os.path.join(self.vault, "Sheetsmith layouts"))
        os.makedirs(os.path.join(self.vault, "Characters"))
        shutil.copy(LAYOUT, os.path.join(self.vault, "Sheetsmith layouts"))
        for name in ("Ana", "Bram"):
            with open(os.path.join(self.vault, "Characters", f"{name}.md"), "w") as fh:
                fh.write(f"---\ntitle: {name}\n---\n")
        self.src = os.path.join(self.vault, "source.md")
        with open(self.src, "w") as fh:
            fh.write(SOURCE)

    def fails(self, text):
        path = os.path.join(self.vault, "note.md")
        with open(path, "w") as fh:
            fh.write(text)
        return [(r["check"], r["message"]) for r in sheet_check.check(path, self.src, self.vault)
                if r["level"] == "FAIL"]

    def test_clean_profile_passes_with_empty_sections_absent(self):
        self.assertEqual(self.fails(profile("| bow |  | no |  |  | [1] |\n| arrows | 12 | no |  |  | [1] |\n")), [])

    def test_missing_profile_headings_are_read_as_empty(self):
        path = os.path.join(self.vault, "note.md")
        with open(path, "w") as fh:
            fh.write("---\nsheet-layout: Ob-Scene Profile\n---\n\n## Appearance\n\nA scout in a cloak. [1]\n")
        res = sheet_check.check(path, self.src, self.vault, "Ana")
        self.assertFalse([r for r in res if r["level"] == "FAIL"], res)
        self.assertTrue(any(r["level"] == "WARN" and "read as empty" in r["message"] for r in res), res)

    def test_pool_value_is_never_extracted(self):
        f = self.fails(profile(hp="```sheet\ncurrent: 10\nmax: 10\n```\n"))
        self.assertTrue(any(c == "mechanical" and "resource.hp" in m for c, m in f), f)

    def test_table_number_needs_a_cited_line_that_states_it(self):
        self.assertEqual(self.fails(profile(attrs="| attr.end | 30 |  |  |  | walked the hills | [3] |\n")), [])
        f = self.fails(profile(attrs="| attr.end | 31 |  |  |  | walked the hills | [3] |\n"))
        self.assertTrue(any("attr.end base = 31" in m for c, m in f), f)
        f = self.fails(profile(attrs="| attr.str | 15 |  |  |  |  |  |\n"))
        self.assertTrue(any("attr.str base = 15" in m for c, m in f), f)

    def test_equipment_count_must_be_stated_and_owner_checked(self):
        f = self.fails(profile("| arrows | 3 | no |  |  | [1] |\n"))
        self.assertTrue(any(c == "counts" for c, m in f), f)
        f = self.fails(profile("| lantern |  | no |  |  | [2] |\n"))
        self.assertTrue(any("only to another character" in m for c, m in f), f)

    def test_profile_structure_errors_come_from_the_compiler_reader(self):
        f = self.fails(profile(attrs="| attr.str | strong |  |  |  |  |  |\n"))
        self.assertTrue(any(c == "profile" and "'strong' is not a number" in m for c, m in f), f)

    def test_merge_keeps_supported_values_and_hand_written_sections(self):
        goblin = profile("| arrows | 12 | no |  |  | [1] |\n")
        codex = ("---\ntitle: Ana\nspecies: null\nsheet-layout: Ob-Scene Profile\n---\n\n"
                 "## resource.hp\n\n```sheet\ncurrent: 40\nmax: 50\n```\n\n## Equipment\n\n")  # empty: fillable
        kinds = sheet_check.layout_kinds(self.vault, "Ob-Scene Profile")
        labels = [lb for lb in merge_profile.load_layout(self.vault, "Ob-Scene Profile")
                  if kinds.get(lb) not in sheet_check.CONTAINERS]
        declared = merge_profile.frontmatter_keys("Ob-Scene Profile", {}, {"title": "Ana", "species": None})
        self.assertEqual(declared, {"Identity": {"name", "species"}})
        merged, added, _ = merge_profile.merge(goblin, codex, labels, None, True, kinds, declared)
        self.assertIn("```sheet\ncurrent: 40\nmax: 50\n```", merged)      # designer's values survive
        self.assertIn("| arrows | 12 | no |  |  | [1] |", merged)          # supported count kept
        self.assertIn("```sheet\nname:\n```", merged)                      # declared in frontmatter: blanked
        self.assertNotIn("## Details", merged)                             # tab groups are not sections
        self.assertEqual(added, ["Identity", "Attributes", "Equipment", "Appearance"])


if __name__ == "__main__":
    unittest.main()
