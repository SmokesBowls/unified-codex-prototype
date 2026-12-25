"""Codex environments -> EngAIn scene documents + an engain.assets_manifest.v1 pack + a scene library index.

Input is a compiled export (compile_vault). An environment record becomes a scene when it lays out its space:
  extent:      [width, depth] in metres
  structures:  [{id, kind: ground|water|wall|prop, asset: '<pack>:<path>', at: [x, z], size: [w, h_or_depth],
                 region?: [x, y, w, h] px, tile?: metres per texture repeat, solid?: bool}]
  entrances:   [{id, at: [x, z], size: [w, d], to: '<environment record_ref>', arrive: [x, z]}]
Records without structures are skipped (reported). Nothing here admits or mints anything: entity ids are
derived from record refs and stay provisional until EngAInOS mints world ids.

Cast scenes (one per chapter, from a chapter run's cast.json): every cast character except the player stands in a
row as a capsule (the host's procedural_capsule: no sprite needed), linked to its record; the floor copies the ground
structure of a named environment. Scene id `scene.codex_cast_<chapter>`.

Outputs, all in out_dir:
  scenes/<scene_id>.json   scene doc for EngAIn /scene/load (scene_id, segments, entities with authored positions)
  scene_index.json         scene library index ({"scenes": [{id, name, file}]}) for EngAIn clients
  assets.manifest.json     engain.assets_manifest.v1: entity id -> {mode: scene, path: <kit piece>, codex: {...}}
  engain.manifest.json     engain.manifest.v1 selecting this library and pack (point a client at it)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess

from . import obj_mesh, sprite_sheet
from .compile import ASSET_REF

KINDS = {"ground", "water", "wall", "prop"}
SCENE_PREFIX = "scene.codex_"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def scene_id_of(env_ref: str) -> str:
    return SCENE_PREFIX + _slug(env_ref.split("#", 1)[0].rsplit(".", 1)[-1])


def entity_id_of(env_ref: str, local_id: str) -> str:
    # Godot node names cannot hold . : @ / " %, and the host names nodes after entity ids.
    return f"{_slug(scene_id_of(env_ref)[len(SCENE_PREFIX):])}__{_slug(local_id)}"


def _resolve(ref: str, packs: dict, where: str, errors: list) -> str | None:
    m = ASSET_REF.match(str(ref or ""))
    if not m or ".." in m["path"].split("/"):
        errors.append(f"{where}: asset reference must be '<pack>:<relative path>': {ref!r}")
        return None
    root = packs.get(m["pack"])
    path = os.path.join(root, m["path"]) if root else None
    if not path or not os.path.isfile(path):
        errors.append(f"{where}: asset not found: {ref}")
        return None
    return path


def _export_aseprite(src: str, out_dir: str, where: str, errors: list) -> str | None:
    """An Aseprite source -> PNG sheet + JSON sidecar in out_dir/aseprite/, exported by the owner's Aseprite CLI
    (frames left to right, with its tags and slices: the sidecar codex/sprite_sheet.py reads). Named by the source's
    content hash: the same source is exported once, a changed one gets a new file. The asset pack is never written."""
    exe = shutil.which("aseprite")
    if exe is None:
        errors.append(f"{where}: {src} is an Aseprite source and the aseprite command is not installed; "
                      "export a PNG and reference that")
        return None
    with open(src, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()[:16]
    # "-t": exported with tags and slices (an earlier export of the same source had neither).
    stem = os.path.join(os.path.abspath(out_dir), "aseprite", f"{_slug(os.path.basename(src)[:-9])}-{digest}-t")
    if not os.path.isfile(stem + ".png"):
        os.makedirs(os.path.dirname(stem), exist_ok=True)
        r = subprocess.run([exe, "-b", src, "--sheet", stem + ".png", "--sheet-type", "horizontal",
                            "--data", stem + ".json", "--format", "json-hash", "--list-tags", "--list-slices"],
                           capture_output=True, text=True,
                           timeout=120)
        if r.returncode != 0 or not os.path.isfile(stem + ".png"):
            errors.append(f"{where}: aseprite could not export {src}: {r.stderr.strip()[-300:]}")
            return None
    return stem + ".png"


def _xz(v, where: str, errors: list, name: str) -> list | None:
    if (isinstance(v, list) and len(v) == 2 and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)):
        return [float(v[0]), float(v[1])]
    errors.append(f"{where}: {name} must be [number, number], got {v!r}")
    return None


def _sprite_frames(png: str, where: str, errors: list) -> dict:
    """A character sheet's animations (codex/sprite_sheet.py: its Aseprite JSON, or the owner's ranges file) ->
    {frames, frame_w, frame_h, animation}; one frame and no animation when the sheet has no metadata at all."""
    stem = os.path.splitext(png)[0]
    if not (os.path.isfile(stem + ".json") or os.path.isfile(stem + ".tags.json")):
        return {"frames": 1}
    try:
        desc = sprite_sheet.read(png)
    except (OSError, sprite_sheet.SpriteSheetError) as e:
        errors.append(f"{where}: {e}")
        return {"frames": 1}
    if desc["frame_size"] is None:
        return {"frames": 1}
    return {"frames": len(desc["frames"]), "frame_w": desc["frame_size"][0], "frame_h": desc["frame_size"][1],
            "animation": desc}


CAST_SPACING = 2.0   # metres between capsules in a cast row


def cast_scene(label: str, refs: list[str], R: dict, player_id: str, player: dict, ground_from: str | None,
               packs: dict, temporary: set, kit: str, errors: list, entities: dict) -> dict | None:
    """A chapter's cast as a scene doc: one capsule per character record, the player in front."""
    where = f"cast {label}"
    people = []
    for ref in refs:
        r = R.get(ref)
        if not r or r["category"] != "character":
            errors.append(f"{where}: {ref} is not a character record")
        elif ref != player["record_ref"]:
            people.append(r)
    sid = f"{SCENE_PREFIX}cast_{_slug(label)}"
    width = max(10.0, CAST_SPACING * (len(people) + 1))
    extent = [width, 10.0]
    doc_entities = []
    if ground_from:
        env = R.get(ground_from) or {}
        g = next((s for s in (env.get("properties") or {}).get("structures") or [] if s.get("kind") == "ground"), None)
        if not g:
            errors.append(f"{where}: {ground_from} has no ground structure to copy")
        else:
            tex = _resolve(g.get("asset"), packs, f"{where}: ground from {ground_from}", errors)
            if tex:
                eid = f"{_slug(sid[len(SCENE_PREFIX):])}__ground"
                doc_entities.append({"entity_id": eid, "name": "ground", "type": "ground", "at": [0.0, 0.0]})
                entities[eid] = {"mode": "scene", "path": f"{kit}/codex_piece.tscn",
                                 "codex": {"record_ref": ground_from, "structure": g["id"], "kind": "ground",
                                           "texture": tex, "asset": g["asset"],
                                           "temporary": g["asset"].split(":", 1)[0] in temporary,
                                           "region": g.get("region"), "size": extent, "tile": g.get("tile"),
                                           "solid": g.get("solid", True)}}
    for i, r in enumerate(people):
        x = (i - (len(people) - 1) / 2) * CAST_SPACING
        eid = f"{_slug(sid[len(SCENE_PREFIX):])}__{_slug(r['record_ref'].rsplit('.', 1)[-1])}"
        doc_entities.append({"entity_id": eid, "name": r["title"], "type": "character", "at": [x, -2.0],
                             "codex_record_ref": r["record_ref"]})
        entities[eid] = {"mode": "procedural_capsule",
                         "codex": {"record_ref": r["record_ref"], "kind": "character",
                                   "profile": "profile" in r["properties"]}}
    doc_entities.append({"entity_id": player_id, "name": player["title"], "type": "player", "at": [0.0, 3.0]})
    return {
        "scene_id": sid, "@id": sid, "title": f"Cast \u00b7 ch{label}",
        "segments": [{"id": f"{sid}.seg_0", "type": "environment",
                      "text": f"Chapter {label} cast: " + ", ".join(r["title"] for r in people), "evidence": []}],
        "entities": [{"entity_id": d["entity_id"], "id": d["entity_id"], "name": d["name"], "type": d["type"],
                      "position": {"x": d["at"][0], "y": d["at"][1], "z": 0.0},
                      **({"codex_record_ref": d["codex_record_ref"]} if "codex_record_ref" in d else {})}
                     for d in doc_entities],
        "codex": {"cast_chapter": label, "cast": [r["record_ref"] for r in people], "extent": extent,
                  "export_sha256": None},
    }


def emit_scenes(export: dict, player_ref: str, kit: str, out_dir: str, casts: list[dict] | None = None,
                cast_ground_from: str | None = None, discovery_dir: str | None = None) -> dict:
    """casts: [{"label": "036", "cast": [{"record_ref": ...}, ...]}] (chapter_run.py cast.json files).
    discovery_dir: <scene_id>.discovery.json packets (tools/experiments/scene_discovery.py) embedded as
    codex.discovery, unreviewed material for Dragon; a scene without a packet gets none."""
    packs = export.get("asset_packs") or {}
    temporary = set(export.get("temporary_asset_packs") or ())
    R = {r["record_ref"]: r for r in export["records"]}
    errors, skipped, scenes, entities = [], [], [], {}

    player = R.get(player_ref)
    if not player or player["category"] != "character":
        raise ValueError(f"player {player_ref!r} is not a character record")
    sprite_ref = player["properties"].get("asset_sprite_run") or player["properties"].get("asset_sprite_idle")
    sprite = _resolve(sprite_ref, packs, f"{player_ref}: asset_sprite_run", errors)
    if sprite and sprite.endswith(".aseprite"):
        sprite = _export_aseprite(sprite, out_dir, f"{player_ref}: asset_sprite_run", errors)
    player_id = entity_id_of("codex.char", player_ref.rsplit(".", 1)[-1])
    if sprite:
        entities[player_id] = {"mode": "scene", "path": f"{kit}/codex_player.tscn",
                               "codex": {"record_ref": player_ref, "kind": "player", "texture": sprite,
                                         "asset": sprite_ref, "temporary": sprite_ref.split(":", 1)[0] in temporary,
                                         **_sprite_frames(sprite, f"{player_ref}: asset_sprite_run", errors)}}

    envs = [r for r in export["records"] if r["category"] == "environment"]
    for env in envs:
        p, ref = env["properties"], env["record_ref"]
        if not p.get("structures"):
            skipped.append(ref)
            continue
        sid, where = scene_id_of(ref), env["document_ref"]["path"]
        doc_entities = []
        for s in p["structures"]:
            w = f"{where}: structures[{s.get('id')!r}]"
            kind = s.get("kind")
            if kind not in KINDS or not s.get("id"):
                errors.append(f"{w}: needs id and kind in {sorted(KINDS)}")
                continue
            tex, at, size = _resolve(s.get("asset"), packs, w, errors), _xz(s.get("at"), w, errors, "at"), \
                _xz(s.get("size"), w, errors, "size")
            mesh = None
            if tex and tex.lower().endswith(".obj"):
                # A Trixel mesh: the entry pins its whole render closure (OBJ, MTL, textures) by SHA-256; Godot
                # reads exactly these files and refuses any whose hash differs (trixel_proof/trixel32d_placement/godot/trixel_obj_mesh.gd).
                try:
                    mesh = obj_mesh.describe(tex, packs[s["asset"].split(":", 1)[0]], s["asset"])
                except obj_mesh.ObjMeshError as e:
                    errors.append(f"{w}: {e}")
                    continue
                tex = None
            elif tex and tex.endswith(".aseprite"):
                tex = _export_aseprite(tex, out_dir, w, errors)
            if not ((tex or mesh) and at and size):
                continue
            eid = entity_id_of(ref, s["id"])
            doc_entities.append({"entity_id": eid, "name": s["id"], "type": kind, "at": at})
            entities[eid] = {"mode": "scene", "path": f"{kit}/codex_piece.tscn", **({"mesh": mesh} if mesh else {}),
                             "codex": {"record_ref": ref, "structure": s["id"], "kind": kind, "texture": tex,
                                       "asset": s["asset"], "temporary": s["asset"].split(":", 1)[0] in temporary,
                                       "region": s.get("region"), "size": size, "tile": s.get("tile"),
                                       "solid": s.get("solid", True)}}
        for e in p.get("entrances") or []:
            w = f"{where}: entrances[{e.get('id')!r}]"
            at, size, arrive = (_xz(e.get("at"), w, errors, "at"), _xz(e.get("size"), w, errors, "size"),
                                _xz(e.get("arrive"), w, errors, "arrive"))
            to = e.get("to")
            if to not in (p.get("connects_to") or []):
                errors.append(f"{w}: 'to' must be one of connects_to: {to!r}")
                continue
            if not (R.get(to) or {}).get("properties", {}).get("structures"):
                errors.append(f"{w}: {to} has no layout (structures)")
                continue
            if not (at and size and arrive and e.get("id")):
                continue
            eid = entity_id_of(ref, e["id"])
            doc_entities.append({"entity_id": eid, "name": e["id"], "type": "exit", "at": at})
            entities[eid] = {"mode": "scene", "path": f"{kit}/codex_piece.tscn",
                             "codex": {"record_ref": ref, "structure": e["id"], "kind": "exit", "size": size,
                                       "to_scene": scene_id_of(to), "to_env": to, "arrive": arrive}}
        start = next((e.get("arrive") for e in p.get("entrances") or [] if e.get("arrive")), [0, 0])
        doc_entities.append({"entity_id": player_id, "name": player["title"], "type": "player", "at": start})

        loc = R.get(p.get("location")) or {}
        facts = [f"{k}: {v}" for k, v in sorted((loc.get("properties") or {}).items())
                 if k in ("role", "type") and v]
        evidence = sorted({x["ref"] for xs in (loc.get("evidence") or {}).values() for x in xs})
        doc = {
            "scene_id": sid, "@id": sid, "title": env["title"],
            "segments": [{"id": f"{sid}.seg_0", "type": "environment",
                          "text": f"{env['title']}. " + "; ".join(facts), "evidence": evidence}],
            # authored positions: EngAIn's bridge reads (x, y, z) with z up, so ground [x, z] -> {x, y: z, z: 0}
            "entities": [{"entity_id": d["entity_id"], "id": d["entity_id"], "name": d["name"], "type": d["type"],
                          "position": {"x": d["at"][0], "y": d["at"][1], "z": 0.0}} for d in doc_entities],
            "codex": {"record_ref": ref, "location": p.get("location"), "extent": p.get("extent"),
                      "export_sha256": export.get("content_sha256")},
        }
        scenes.append(doc)

    for c in casts or []:
        doc = cast_scene(str(c["label"]), [m["record_ref"] for m in c.get("cast", [])], R, player_id, player,
                         cast_ground_from, packs, temporary, kit, errors, entities)
        doc["codex"]["export_sha256"] = export.get("content_sha256")
        scenes.append(doc)

    discovered = []
    for doc in scenes if discovery_dir else ():
        path = os.path.join(discovery_dir, doc["scene_id"] + ".discovery.json")
        if os.path.exists(path):
            disc = json.load(open(path, encoding="utf-8"))
            if disc.get("scene_id") != doc["scene_id"]:
                errors.append(f"{path}: packet is for {disc.get('scene_id')!r}")
                continue
            doc["codex"]["discovery"] = disc
            discovered.append(doc["scene_id"])
    if errors:
        return {"ok": False, "errors": errors, "skipped": skipped}
    os.makedirs(os.path.join(out_dir, "scenes"), exist_ok=True)
    index = []
    for doc in scenes:
        path = os.path.abspath(os.path.join(out_dir, "scenes", doc["scene_id"] + ".json"))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False, sort_keys=True)
        index.append({"id": doc["scene_id"], "name": doc["title"], "file": path, "format_status": "playable"})
    out = os.path.abspath(out_dir)
    files = {
        "scene_index.json": {"scenes": index},
        "assets.manifest.json": {"spec_version": "engain.assets_manifest.v1", "asset_pack_id": "codex",
                                 "fallback": {"entity": {"mode": "procedural_capsule"},
                                              "assistant_avatar": {"mode": "procedural_dragon"}},
                                 "entities": entities, "types": {}},
        "engain.manifest.json": {"spec_version": "engain.manifest.v1",
                                 "active": {"asset_pack": "codex", "scene_library": "codex"},
                                 "asset_packs": {"codex": {"root": out, "manifest": f"{out}/assets.manifest.json"}},
                                 "scene_libraries": {"codex": {"root": f"{out}/scenes",
                                                               "index": f"{out}/scene_index.json"}}},
    }
    for name, body in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
            json.dump(body, fh, indent=1, ensure_ascii=False, sort_keys=True)
    return {"ok": True, "scenes": [d["scene_id"] for d in scenes], "entities": len(entities), "skipped": skipped,
            "discovery": discovered, "out_dir": out}
