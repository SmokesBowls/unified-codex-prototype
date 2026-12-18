"""tools/sheet-check/merge_profile.py: keeps the Codex note's own parts, adds missing sections, blanks design values."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "sheet-check"))
import merge_profile  # noqa: E402

LABELS = ["Identity", "Vitality", "Starting items", "Appearance", "Backstory"]
KINDS = {"Identity": "passport", "Vitality": "pool", "Starting items": "table", "Appearance": "rich-text",
         "Backstory": "rich-text"}
GOBLIN = """---
sheet-layout: Ob-Scene Character
---

## Identity

```sheet
name: Ana
role: scout
```

## Vitality

```sheet
current: 10
max: 10
```

## Starting items

| Item | Qty | Worn |
|---|---|---|
| model bow |  | no |

## Appearance

Wiry. [1]

## Backstory

Model backstory. [1]
"""
CODEX = """---
id: proposed.char.ana
sheet-layout: Ob-Scene Character
---
Intro line.

## Starting items

| Item | Qty | Worn |
|---|---|---|
| [[bow]] | 1 |  |

## Backstory

Hand-written. [1]

## Notes

Not a layout section.
"""


class Merge(unittest.TestCase):
    def merged(self, take=None, keep=False):
        return merge_profile.merge(GOBLIN, CODEX, LABELS, take, keep, KINDS)

    def test_codex_parts_kept_exactly(self):
        text, added, _ = self.merged()
        self.assertTrue(text.startswith("---\nid: proposed.char.ana\nsheet-layout: Ob-Scene Character\n---\nIntro line.\n"))
        self.assertIn("## Starting items\n\n| Item | Qty | Worn |\n|---|---|---|\n| [[bow]] | 1 |  |\n", text)
        self.assertIn("## Backstory\n\nHand-written. [1]\n", text)
        self.assertNotIn("model bow", text)
        self.assertNotIn("Model backstory", text)
        self.assertTrue(text.rstrip().endswith("## Notes\n\nNot a layout section."))
        self.assertEqual(added, ["Identity", "Vitality", "Appearance"])

    def test_numbers_blanked_text_kept(self):
        text, _, _ = self.merged()
        self.assertIn("name: Ana\nrole: scout\n", text)
        self.assertIn("current:\nmax:\n", text)
        self.assertIn("current: 10", self.merged(keep=True)[0])

    def test_sections_option_limits_what_is_added(self):
        text, added, empty = self.merged(take={"Identity"})
        self.assertEqual(added, ["Identity"])
        self.assertEqual(empty, ["Vitality", "Appearance"])
        self.assertIn("## Appearance\n\n## Backstory", text)  # heading kept, Goblin prose not taken
        self.assertNotIn("Wiry.", text)

    def test_frontmatter_declared_keys_blanked(self):
        text, _, _ = merge_profile.merge(GOBLIN, CODEX, LABELS, None, True, KINDS, {"Identity": {"name"}})
        self.assertIn("name:\nrole: scout\n", text)
        self.assertIn("current: 10", text)

    def test_layout_order(self):
        text, _, _ = self.merged()
        pos = [text.index(f"## {h}") for h in ("Identity", "Vitality", "Starting items", "Appearance", "Backstory")]
        self.assertEqual(pos, sorted(pos))


if __name__ == "__main__":
    unittest.main()
