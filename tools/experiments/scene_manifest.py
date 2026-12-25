#!/usr/bin/env python3
"""Reference manifest for one composed scene, with bounded discovery packets (Ob-Scene Phase C, owner 2026-12-25).

A composed scene (Akashic composer) is one or more selections, possibly from several chapters of its book. Its
evidence comes from scene-scoped passes (object_pass --kind locations, location_description, environment_inventory,
context_reading, each with --scope): this tool only collects, checks and packages it. Dragon and Foundry interpret.

  input     --scene-input: the run's 'akashic.scene_input.v1' (the scene, its selections in the creator's order and,
            per chapter, the scope given to the passes); --index: the run's index folder with each chapter's scoped
            '<NNN> locations / location descriptions / environment / context .json'; --ledger: the Lexicon ledger.
  checks    each chapter's source sha256 equals the ledger's and the composition's; each selection's text still
            hashes to its anchor; every pass output names the same scope; the inventory was built from these
            descriptions and the reading from these descriptions. Any mismatch refuses: nothing is written.
  packets   one or more 'codex.discovery_packet.v0' per selection (scene_discovery.packet, so the existing reader and
            Dragon's scene context read them), the manuscript lines clipped to the selection's own columns. A packet
            over scene_discovery's 48 KB cap is split at line boundaries into ordered parts; a single line that still
            exceeds it is refused, never cut.
  manifest  'codex.scene_manifest.v0': the scene (provisional identity, number, composition revision), every
            selection with its source, anchors and packets (file, lines, bytes, sha256) in order, the pass outputs it
            rests on, and what stays unresolved. Packets are retrieved one at a time; no reader needs all at once.

Usage (repo root):
  python3 tools/experiments/scene_manifest.py --ledger L --index I --scene-input RUN/scene.json --out RUN/discovery
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "chapter-index"))
import scene_discovery as sd  # noqa: E402
import scope  # noqa: E402

UNRESOLVED = [
    {"topic": "time", "detail": "No temporal-applicability contract exists (ZON4D is a delta kernel only): when each "
     "fact applies, and whether evidence from different periods or realities belongs together, is unresolved. "
     "'former_state' readings are kept as stated."},
    {"topic": "space", "detail": "Topologist and Cartographer are not operational services: no topology, metric grant "
     "or placement exists for this scene. Spatial words are kept as the text states them."},
    {"topic": "identity", "detail": "The scene id is provisional (Akashic composer). Occurrence ids come from this "
     "run's Lexicon ledger and are evidence references, not identities."},
]


def _sha_file(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def _read(folder: str, number: str, kind: str) -> tuple[dict, str]:
    path = os.path.join(folder, f"{number} {kind}.json")
    if not os.path.isfile(path):
        raise SystemExit(f"missing {path}: run the scoped {kind} pass first")
    return json.load(open(path, encoding="utf-8")), path


def clip(packet: dict, sel: dict, lines: list[str]) -> None:
    """Manuscript lines cut to the selection's own columns on its first and last line."""
    s, e = sel["start"], sel["end"]
    out = []
    for m in packet["manuscript"]:
        n, text = m["line"], lines[m["line"] - 1]
        a = s["col"] if n == s["line"] else 0
        b = e["col"] if n == e["line"] else len(text)
        if text[a:b].strip():
            out.append({"line": n, "text": text[a:b], **({"from_col": a} if a else {}),
                        **({"to_col": b} if b != len(text) else {})})
    packet["manuscript"] = out


def packets_for(sel: dict, lines: list[str], env: dict, ctx: dict, chapter: str, source: dict, scene: dict,
                spec: str) -> list[dict]:
    """The selection's packets, split at line boundaries until each fits the cap."""
    def build(first: int, last: int) -> dict:
        p = sd.packet(lines, env, ctx, chapter, source, scene["id"], first, last)
        clip(p, sel, lines)
        p.update(selection=sel["id"], scope={"selections": spec},
                 scene={k: scene[k] for k in ("id", "number", "label", "composition_revision")})
        return p

    def size(p: dict) -> int:
        return len(json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))

    todo, done = [(sel["start"]["line"], sel["end"]["line"])], []
    while todo:
        first, last = todo.pop(0)
        p = build(first, last)
        if size(p) <= sd.MAX_PACKET_BYTES:
            done.append(p)
        elif first == last:
            raise SystemExit(f"{sel['id']}: line {first} alone makes a {size(p)}-byte packet (cap "
                             f"{sd.MAX_PACKET_BYTES}); refusing rather than cutting evidence")
        else:
            mid = (first + last) // 2
            todo[:0] = [(first, mid), (mid + 1, last)]  # keep reading order
    for i, p in enumerate(done, 1):
        p["part"] = [i, len(done)]
    return done


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--ledger", "--index", "--scene-input", "--out"):
        ap.add_argument(f, required=True)
    a = ap.parse_args(argv)
    si = json.load(open(a.scene_input, encoding="utf-8"))
    if si.get("contract") != "akashic.scene_input.v1":
        raise SystemExit(f"{a.scene_input} is not an akashic.scene_input.v1")
    scene, sels = si["scene"], {s["id"]: s for s in si["selections"]}
    by_chapter, rests_on = {}, []
    for ch in si["chapters"]:
        manifest, meta = sd.chapter_meta(a.ledger, ch["key"])
        raw = open(os.path.join(manifest["source_root"], meta["path"]), "rb").read()
        sha = hashlib.sha256(raw).hexdigest()
        if not sha == meta["sha256"] == ch["chapter_sha256"]:
            raise SystemExit(f"{meta['path']}: the chapter, the ledger and the composition disagree on its sha256")
        lines = raw.decode("utf-8").split("\n")
        folder = os.path.join(a.index, ch["folder"])
        files = {k: _read(folder, ch["number"], k) for k in ("locations", "location descriptions", "environment", "context")}
        for kind, (doc, path) in files.items():
            if (doc.get("scope") or {}).get("selections") != ch["scope"]:
                raise SystemExit(f"{path} was not made with this scene's scope {ch['scope']}")
            if doc.get("source", {}).get("sha256") != sha:
                raise SystemExit(f"{path} was made from another revision of {meta['path']}")
        desc_sha = _sha_file(files["location descriptions"][1])
        if files["environment"][0]["inputs"]["descriptions_sha256"] != desc_sha:
            raise SystemExit(f"{files['environment'][1]} was built from other descriptions")
        if files["context"][0]["settings"]["descriptions_sha"] != desc_sha[:12]:
            raise SystemExit(f"{files['context'][1]} was read from other descriptions")
        rests_on += [{"kind": k, "path": p, "sha256": _sha_file(p)} for k, (_, p) in files.items()]
        offs = scope.offsets(lines)
        for sid in ch["selections"]:
            s = sels[sid]
            text = "\n".join(lines)[offs[s["start"]["line"] - 1] + s["start"]["col"]:offs[s["end"]["line"] - 1] + s["end"]["col"]]
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != s["text_sha256"]:
                raise SystemExit(f"{sid}: the selected text no longer matches its anchor")
        by_chapter[ch["path"]] = (lines, files["environment"][0], files["context"][0], ch["key"],
                                  {"path": meta["path"], "sha256": sha}, ch["scope"])

    os.makedirs(os.path.join(a.out, "packets"), exist_ok=True)
    out_sels, n = [], 0
    for s in si["selections"]:  # the creator's selection order
        lines, env, ctx, key, source, spec = by_chapter[s["chapter"]]
        refs = []
        for p in packets_for(s, lines, env, ctx, key, source, scene, spec):
            n += 1
            name = f"{n:03d}-{s['id'].rsplit('.', 1)[-1]}-p{p['part'][0]}.discovery.json"
            data = json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True)
            with open(os.path.join(a.out, "packets", name), "w", encoding="utf-8") as fh:
                fh.write(data)
            refs.append({"order": n, "file": f"packets/{name}", "lines": p["lines"], "part": p["part"],
                         "bytes": len(data.encode("utf-8")), "sha256": hashlib.sha256(data.encode("utf-8")).hexdigest(),
                         # the cap is on this compact form (what Dragon's context sends), not the indented file
                         "compact_bytes": len(json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
                         "manuscript_lines": len(p["manuscript"]), "inventory": len(p["inventory"]),
                         "readings": len(p["readings"])})
        out_sels.append({**{k: s[k] for k in ("id", "chapter", "chapter_key", "chapter_sha256", "start", "end", "text_sha256")},
                         "packets": refs})
    manifest = {"kind": "codex.scene_manifest.v0", "basis": sd.BASIS + " Scene-scoped: every pass read only this "
                "scene's selections (tools/chapter-index/scope.py).",
                "scene": {**{k: scene[k] for k in ("id", "number", "label", "composition_revision")},
                          "book": si["book"], "provisional": True},
                "selections": out_sels, "packet_count": n, "max_packet_bytes": sd.MAX_PACKET_BYTES,
                "rests_on": rests_on, "unresolved": UNRESOLVED}
    tmp = os.path.join(a.out, "scene.manifest.json.part")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(a.out, "scene.manifest.json"))
    print(f"{scene['id']} (scene {scene['number']}): {len(out_sels)} selection(s), {n} packet(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
