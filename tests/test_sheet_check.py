"""tools/sheet-check: structure, item-owner, count and citation checks on a SheetSmith character note.

Runs on a temporary vault (the real layout file plus two made-up characters); the Codex vault is never written.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "sheet-check"))
import sheet_check  # noqa: E402

LAYOUT = os.path.join(ROOT, "codex_vault", "Sheetsmith layouts", "Ob-Scene Character.sheetsmith")
SOURCE = """[1] The scout Ana wore a cloak, her bow slung and twelve arrows in her quiver.
[2] Bram raised the lantern high. Ana watched him.
"""
SHEETS = {"Identity": "name: Ana\nrole: scout\narchetype: scout", "Vitality": "current: 1\nmax: 1",
          "Carrying capacity": "load_allowed: 1", "Solid": "value: yes", "Diagonal movement": "value: yes",
          "Actions": "move: yes", "Body": "radius: 0.3\nheight: 1.7", "Movement": "step_distance: 1",
          "Senses": "vision_range: 1", "Temperament": "aggression: 0.5"}


def note(items, head="---\nsheet-layout: Ob-Scene Character\n---\n", backstory="Ana scouts ahead. [1]"):
    parts = [head]
    for label, body in SHEETS.items():
        parts.append(f"## {label}\n\n```sheet\n{body}\n```\n")
    rows = "".join(f"| {i} | {q} | no |\n" for i, q in items)
    parts.append(f"## Starting items\n\n| Item | Qty | Worn |\n|---|---|---|\n{rows}\n")
    for label in ("Starting knowledge", "Appearance", "Traits"):
        parts.append(f"## {label}\n\nText.\n")
    parts.append(f"## Backstory\n\n{backstory}\n")
    return "\n".join(parts)


class SheetCheck(unittest.TestCase):
    def setUp(self):
        self.vault = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.vault, "Sheetsmith layouts"))
        os.makedirs(os.path.join(self.vault, "Characters"))
        shutil.copy(LAYOUT, os.path.join(self.vault, "Sheetsmith layouts"))
        for name in ("Ana", "Bram"):
            with open(os.path.join(self.vault, "Characters", f"{name}.md"), "w") as fh:
                fh.write(f"---\ntitle: {name}\n---\n")
        self.src = os.path.join(self.vault, "source.md")
        with open(self.src, "w") as fh:
            fh.write(SOURCE)

    def tearDown(self):
        shutil.rmtree(self.vault)

    def run_check(self, text):
        path = os.path.join(self.vault, "note.md")
        with open(path, "w") as fh:
            fh.write(text)
        return [(r["level"], r["check"], r["message"]) for r in sheet_check.check(path, self.src, self.vault)]

    def fails(self, text):
        return [r for r in self.run_check(text) if r[0] == "FAIL"]

    def test_clean_note_passes(self):
        self.assertEqual(self.fails(note([("bow", ""), ("quiver", "")])), [])

    def test_trailing_spaces_on_frontmatter_fail(self):
        got = self.fails(note([("bow", "")], head="---  \nsheet-layout: Ob-Scene Character\n---  \n"))
        self.assertTrue(any(c == "frontmatter" and "'---  '" in m for _, c, m in got), got)

    def test_item_tied_only_to_another_character_fails(self):
        got = self.fails(note([("lantern", "")]))
        self.assertTrue(any(c == "items" and "Bram" in m for _, c, m in got), got)

    def test_count_must_be_stated_next_to_the_item(self):
        self.assertEqual(self.fails(note([("arrows", "12")])), [])
        got = self.fails(note([("bow", "1")]))
        self.assertTrue(any(c == "counts" for _, c, _m in got), got)

    def test_item_not_in_source_fails(self):
        got = self.fails(note([("sword", "")]))
        self.assertTrue(any(c == "items" and "not in the source" in m for _, c, m in got), got)

    def test_citation_of_missing_line_fails(self):
        got = self.fails(note([("bow", "")], backstory="Ana scouts ahead. [9]"))
        self.assertTrue(any(c == "citations" and "[9]" in m for _, c, m in got), got)

    def test_table_section_turned_into_sheet_block_fails(self):
        text = note([("bow", "")]).replace("| Item | Qty | Worn |\n|---|---|---|\n| bow |  | no |\n",
                                           "```sheet\nbow: 1\n```\n")
        got = self.fails(text)
        self.assertTrue(any(c == "sheet blocks" and "Starting items" in m for _, c, m in got), got)


if __name__ == "__main__":
    unittest.main()
