"""Read historical Godex / MythTech '@tag' Codex files into the unified record shape (read-only).

Semantics chosen (GODEX_FORMAT_COMPARISON.md §2 documents three conflicting historical parsers):
  - entry splitting: a new entry starts when @title, @id or @category repeats. (MythTech's extractor split only at
    '@category:', which hands a title-first entry's @title/@id to the previous entry; Godex documents title-first
    order. Historical files hold up to 50 entries.)
  - values are JSON when they parse as JSON, else '[a, b]' lists are split, else plain strings
    (MythTech behaviour; Godex parse_to_json only JSON-typed six list tags);
  - only lines that START with '@' are tags, including inside code fences (all historical parsers read them there,
    and at least one real entry file keeps its entries fenced);
  - '# Heading' fills title only when no @title was given (MythTech overwrote it).
Renames for the unified model: @timeline -> era (era label, not per-scene state);
@version -> revision (numeric) or status (word). Nothing is executed; there is no eval().
"""
from __future__ import annotations

import json
import re

ENTRY_KEYS = {"title", "id", "category"}
TAG = re.compile(r"^@([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$")


def _value(raw: str):
    raw = raw.strip()
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        pass
    if raw.startswith("[") and raw.endswith("]"):
        return [p.strip().strip('"').strip("'") for p in raw[1:-1].split(",") if p.strip()]
    return raw.strip('"')


def read_legacy(text: str, source: str = "") -> list[dict]:
    entries, cur, body = [], None, []

    def close():
        if cur is not None:
            cur["body"] = "\n".join(body).strip()
            entries.append(cur)

    for line in text.splitlines():
        m = TAG.match(line.strip())
        if m and cur is not None and m.group(1) in ENTRY_KEYS and m.group(1) in cur["legacy_tags"]:
            close(); cur, body = None, []    # a repeated title/id/category starts the next entry
        if m:
            if cur is None:
                cur = {"legacy_source": source, "legacy_tags": {}}
            cur["legacy_tags"][m.group(1)] = _value(m.group(2))
        elif cur is not None:
            if line.startswith("# ") and "title" not in cur["legacy_tags"]:
                cur["legacy_tags"]["title"] = line[2:].strip()
            body.append(line)
    close()
    return [_to_record(e) for e in entries]


def _to_record(e: dict) -> dict:
    t = dict(e["legacy_tags"])
    rec = {"record_ref": t.pop("id", None), "category": t.pop("category", None), "title": t.pop("title", None),
           "properties": {}, "legacy_source": e["legacy_source"], "body": e["body"],
           "entity_id": None, "basis": "unknown",
           "note": "historical Codex entry: candidate material only, not canon"}
    if "timeline" in t:
        rec["properties"]["era"] = t.pop("timeline")
    if "version" in t:
        v = str(t.pop("version"))
        rec["properties"]["revision" if re.fullmatch(r"[0-9.]+", v) else "status"] = v
    rec["properties"].update(t)
    return rec
