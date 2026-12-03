"""Evidence references: '<manuscript-relative path>@<sha256>#L<start>[-<end>]'.

An evidence reference is a *document reference*: it locates evidence, it is not the identity of a fact.
One fact may cite several spans and one span may support several facts.

Verification follows the Ob-Scene T1 / EngAInOS Gate 1 rule: evidence is bound to source bytes.
If the file's current hash differs from the cited hash the evidence is STALE: it is never silently
re-pointed at the new text.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
from dataclasses import dataclass

REF = re.compile(r"^(?P<path>[^@]+)@(?P<sha>[0-9a-f]{64})#L(?P<a>\d+)(?:-(?P<b>\d+))?$")
DEFAULT_ENGAIN_ROOT = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn"


@dataclass(frozen=True)
class Span:
    path: str
    sha256: str
    line_start: int
    line_end: int

    def ref(self) -> str:
        tail = f"L{self.line_start}" + (f"-{self.line_end}" if self.line_end != self.line_start else "")
        return f"{self.path}@{self.sha256}#{tail}"


def parse(ref: str) -> Span:
    m = REF.match(ref)
    if not m:
        raise ValueError(f"not an evidence reference: {ref!r}")
    a = int(m["a"]); b = int(m["b"] or a)
    if b < a:
        raise ValueError(f"inverted span: {ref!r}")
    return Span(m["path"], m["sha"], a, b)


def resolve_manuscript_root(explicit: str | None = None, engain_root: str = DEFAULT_ENGAIN_ROOT) -> tuple[str, str]:
    """Use an explicit root, else EngAIn's own active-vault resolution (read-only)."""
    if explicit:
        return os.path.abspath(explicit), "explicit --manuscript-root"
    sys.path.insert(0, engain_root)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # never write caches into EngAIn
    try:
        from tier1.engainos.tools.vault_discovery import resolve_active_vault  # reuse, do not reimplement
    finally:
        sys.path.remove(engain_root)
        sys.dont_write_bytecode = saved
    r = resolve_active_vault()
    if r.get("status") != "ok":
        raise RuntimeError(f"EngAIn active vault did not resolve: {r.get('problems')}")
    return r["root"], f"EngAIn resolve_active_vault() via {r['source']}"


class Manuscript:
    """Read-only access to manuscript files, cached by path."""

    def __init__(self, root: str):
        self.root = root
        self._cache: dict[str, tuple[str, list[str]]] = {}

    def load(self, path: str) -> tuple[str, list[str]] | None:
        if path not in self._cache:
            full = os.path.realpath(os.path.join(self.root, path))
            if not full.startswith(os.path.realpath(self.root) + os.sep) or not os.path.isfile(full):
                return None
            raw = open(full, "rb").read()
            self._cache[path] = (hashlib.sha256(raw).hexdigest(), raw.decode("utf-8").splitlines())
        return self._cache[path]

    def verify(self, ref: str) -> tuple[str, str]:
        """Return (status, detail). status: ok | stale | missing | out_of_range | not_prose | malformed."""
        try:
            s = parse(ref)
        except ValueError as e:
            return "malformed", str(e)
        got = self.load(s.path)
        if got is None:
            return "missing", s.path
        sha, lines = got
        if sha != s.sha256:
            return "stale", f"cited {s.sha256[:12]}…, file is now {sha[:12]}…"
        if s.line_end > len(lines):
            return "out_of_range", f"file has {len(lines)} lines"
        text = lines[s.line_start - 1:s.line_end]
        if not any(t.strip() for t in text):
            return "not_prose", "span is blank"
        return "ok", text[0][:200]

    def text(self, ref: str) -> list[str]:
        s = parse(ref)
        got = self.load(s.path)
        return got[1][s.line_start - 1:s.line_end] if got else []
