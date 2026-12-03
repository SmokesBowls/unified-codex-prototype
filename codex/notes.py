"""Read Codex notes from a vault folder without Obsidian: YAML frontmatter, wikilinks, link resolution.

A note is a Markdown file whose YAML frontmatter is delimited by '---' lines at the very top
(the format Obsidian writes for properties). Wikilinks are resolved the way Obsidian resolves
them for unique names: by file stem, or by an entry in the note's `aliases` property.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field

import yaml

LINK = re.compile(r"\[\[([^\]|#^]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
SKIP_DIRS = {".obsidian", ".trash", ".git", "Templates"}


class NoteError(ValueError):
    pass


@dataclass
class Note:
    path: str          # vault-relative path (document reference locator)
    sha256: str        # content hash of the file as read
    props: dict
    body: str
    stem: str = field(init=False)

    def __post_init__(self):
        self.stem = os.path.splitext(os.path.basename(self.path))[0]


def split_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        raise NoteError("frontmatter opened but never closed")
    data = yaml.safe_load(text[4:end]) or {}
    if not isinstance(data, dict):
        raise NoteError("frontmatter is not a mapping")
    return data, text[end + 5:]


def read_note(root: str, rel: str) -> Note:
    raw = open(os.path.join(root, rel), "rb").read()
    props, body = split_frontmatter(raw.decode("utf-8"))
    return Note(rel, hashlib.sha256(raw).hexdigest(), props, body)


def read_vault(root: str) -> list[Note]:
    notes = []
    for r, ds, fs in os.walk(root):
        # hidden folders hold app/plugin data (.obsidian, .pkm-assistant, ...), never Codex notes
        ds[:] = sorted(d for d in ds if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(fs):
            if f.endswith(".md"):
                notes.append(read_note(root, os.path.relpath(os.path.join(r, f), root)))
    return notes


def links_in(value) -> list[str]:
    """All wikilink targets inside a property value (str, list or nested)."""
    if isinstance(value, str):
        return [m.group(1).strip() for m in LINK.finditer(value)]
    if isinstance(value, list):
        return [t for v in value for t in links_in(v)]
    if isinstance(value, dict):
        return [t for v in value.values() for t in links_in(v)]
    return []


class LinkIndex:
    """Resolve link text -> Note. Ambiguous names are reported, never guessed."""

    def __init__(self, notes: list[Note]):
        self.by_name: dict[str, list[Note]] = {}
        for n in notes:
            names = {n.stem, n.path[:-3]}
            for a in n.props.get("aliases") or []:
                if isinstance(a, str):
                    names.add(a)
            for name in names:
                self.by_name.setdefault(name.lower(), []).append(n)

    def resolve(self, target: str) -> Note | None:
        hits = self.by_name.get(target.lower(), [])
        uniq = {h.path: h for h in hits}
        if len(uniq) == 1:
            return next(iter(uniq.values()))
        if len(uniq) > 1:
            raise NoteError(f"ambiguous link [[{target}]] -> {sorted(uniq)}")
        return None
