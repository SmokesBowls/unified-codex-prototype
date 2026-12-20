"""Discovery packet for one scene: the manuscript span plus the Stage 2 material that falls inside it.

Read-only experiment. Dragon and Foundry interpret; this only collects. A scene is a line span of one chapter
(scene boundaries are the owner's: pass them, nothing here guesses them). The packet holds three layers kept apart:

  manuscript  every non-blank source line in the span, verbatim, with its line number (the evidence)
  inventory   environment inventory entries on those lines (model-found spans, quotes verified against the text)
  readings    context-reading output for subjects mentioned on those lines (model judgements, unreviewed)

Output: <out>/<scene_id>.discovery.json. `python3 -m codex scenes --discovery-dir <out>` embeds it as the scene
doc's codex.discovery, which EngAIn keeps in scene_raw and Dragon's scene context reads.

  python3 tools/experiments/scene_discovery.py --ledger codex_vault/Index/_lexicon_ledger \
      --index experiments/stage2/index --chapter the_ragnarok/highland_giants \
      --scene scene.codex_heartpeak=74-86 --out experiments/stage2/scenes
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys

# Dragon's prompt goes to Hermes as one argv string (Linux caps one argument at 128 KiB) and the packet is
# base64-encoded inside it, so a packet over this size is refused rather than cut.
MAX_PACKET_BYTES = 48_000
BASIS = ("Unreviewed discovery material, not canon. 'manuscript' is the source text (authoritative). 'inventory' "
         "and 'readings' come from qwen3.5:9b passes: their quoted words were checked against the text, their "
         "categories, usages, verdicts and kinds were not. A verdict 'no' means the model judged a Pass 2 detail "
         "not stated about that subject; it can be wrong. Interpret from the manuscript; disagree openly.")


def chapter_meta(ledger: str, chapter: str) -> tuple[dict, dict]:
    manifest = json.load(open(os.path.join(ledger, "manifest.json"), encoding="utf-8"))
    meta = next((c for c in manifest["chapters"] if c["chapter_key"] == chapter), None)
    if meta is None:
        raise SystemExit(f"chapter {chapter!r} is not in the ledger")
    return manifest, meta


def stage2_file(index: str, number: str, kind: str) -> dict:
    hits = glob.glob(os.path.join(index, f"{number} *", f"{number} {kind}.json"))
    if len(hits) != 1:
        raise SystemExit(f"expected one '{number} {kind}.json' under {index}, found {len(hits)}")
    return json.load(open(hits[0], encoding="utf-8"))


def packet(lines: list[str], env: dict, ctx: dict, chapter: str, source: dict, scene_id: str,
           first: int, last: int) -> dict:
    inside = lambda n: first <= n <= last  # noqa: E731
    inventory = {}
    for category, entries in env["groups"].items():
        for e in entries:
            if inside(e["line"]):
                row = inventory.setdefault(e["ref"], {"line": e["line"], "words": e["words"], "ref": e["ref"],
                                                      "categories": []})
                row["categories"] = sorted(set(row["categories"]) | set(e.get("categories") or [category]))
    readings = []
    for s in ctx["subjects"]:
        occ = [{"line": o["line"], "text": o["text"], "usage": o.get("usage"), "ref": o["ref"]}
               for o in s["occurrences"] if inside(o["line"])]
        if not occ:
            continue
        readings.append({
            "subject": s["key"], "types": s.get("types"), "occurrences": occ,
            "facts": [{k: f.get(k) for k in ("line", "kind", "words", "ref")}
                      for f in s.get("facts") or [] if inside(f["line"])],
            "pass2_verdicts": [{k: f.get(k) for k in ("line", "words", "verdict", "ref")}
                               for f in s.get("pass2_facts") or [] if inside(f["line"])],
        })
    return {
        "kind": "codex.discovery_packet.v0", "scene_id": scene_id, "chapter": chapter, "source": source,
        "lines": [first, last], "basis": BASIS,
        "manuscript": [{"line": n, "text": lines[n - 1]} for n in range(first, last + 1) if lines[n - 1].strip()],
        "inventory": sorted(inventory.values(), key=lambda r: (r["line"], r["ref"])),
        "readings": readings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--index", required=True, help="Stage 2 index folder (<NNN> <title>/...)")
    ap.add_argument("--chapter", required=True, help="ledger chapter key")
    ap.add_argument("--scene", action="append", required=True, metavar="SCENE_ID=FIRST-LAST")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    manifest, meta = chapter_meta(a.ledger, a.chapter)
    raw = open(os.path.join(manifest["source_root"], meta["path"]), "rb").read()
    if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise SystemExit(f"{meta['path']} changed since the ledger was built: refusing to cite it")
    lines = raw.decode("utf-8").split("\n")
    number = os.path.basename(meta["path"]).split("_", 1)[0]
    env, ctx = stage2_file(a.index, number, "environment"), stage2_file(a.index, number, "context")
    source = {"path": meta["path"], "sha256": meta["sha256"]}
    for done in (env, ctx):
        if done["source"]["sha256"] != meta["sha256"]:
            raise SystemExit("Stage 2 output was built from a different version of the chapter")

    os.makedirs(a.out, exist_ok=True)
    for spec in a.scene:
        scene_id, _, span = spec.partition("=")
        try:
            first, last = (int(x) for x in span.split("-"))
        except ValueError:
            raise SystemExit(f"--scene expects SCENE_ID=FIRST-LAST: {spec!r}") from None
        if not scene_id or not 1 <= first <= last <= len(lines):
            raise SystemExit(f"bad scene span {spec!r} (chapter has {len(lines)} lines)")
        p = packet(lines, env, ctx, a.chapter, source, scene_id, first, last)
        data = json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_PACKET_BYTES:
            raise SystemExit(f"{scene_id}: packet is {len(data)} bytes (cap {MAX_PACKET_BYTES}); use a shorter span")
        with open(os.path.join(a.out, f"{scene_id}.discovery.json"), "w", encoding="utf-8") as fh:
            json.dump(p, fh, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"{scene_id}: lines {first}-{last}, {len(p['manuscript'])} manuscript lines, "
              f"{len(p['inventory'])} inventory, {len(p['readings'])} subjects read, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
