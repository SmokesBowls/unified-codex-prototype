"""Validate a Codex vault and compile it to machine-readable JSON, without the Obsidian application.

compile_vault() returns {records, assertions, views, validation}. EngAIn-facing fields follow the
EngAInOS evidence-admission contract (proposed): evidence carries source path + sha256 + span,
canonical entity ids stay null. Nothing here admits anything: admission is EngAInOS's.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re

from . import evidence as ev
from .model import (BASIS, BLUEPRINTS, CATEGORIES, CONNECTED, ENTITY_CATEGORIES, LINK_FIELDS, RECORD_META, SCOPES,
                    admitted)
from .notes import LinkIndex, Note, NoteError, links_in, read_vault
from .sheet import PROFILE_REF_COLUMNS, sheet_properties

CONTRACT = "codex.export.v0-prototype"
# Asset references are asset identities, not engine paths: "<pack>:<path relative to the pack root>".
# Spaces may sit inside a path (owners' folders have them: "New Folder"); never at its ends, never tabs or newlines.
ASSET_REF = re.compile(r"^(?P<pack>[a-z0-9_-]+):(?P<path>[^\s:](?:[^\t\n\r:]*[^\s:])?)$")
ASSET_META = ("_basis", "_note", "_status")


def is_asset_slot(key: str) -> bool:
    return key.startswith("asset_") and not key.endswith(ASSET_META)


def compile_vault(vault: str, manuscript_root: str | None = None, asset_packs: dict | None = None,
                  temporary_packs: set | None = None, proposal: Note | None = None) -> dict:
    """asset_packs: {pack name: directory}. Assigned asset references in a registered pack must exist there;
    references to unregistered packs are reported as unverified warnings.
    temporary_packs: names of registered packs whose assets are stand-ins; uses of them are reported as temporary.
    proposal: a note not saved in the vault, compiled as if it were (in place of the record with the same id)."""
    asset_packs = dict(asset_packs or {})
    temporary_packs = set(temporary_packs or ())
    if temporary_packs - set(asset_packs):
        raise ValueError(f"temporary packs not registered: {sorted(temporary_packs - set(asset_packs))}")
    root, resolved_via = ev.resolve_manuscript_root(manuscript_root)
    ms = ev.Manuscript(root)
    notes = read_vault(vault)
    if proposal is not None:
        notes = [n for n in notes if n.props.get("id") != proposal.props.get("id")] + [proposal]
    idx = LinkIndex(notes)
    errors, warnings = [], []
    E = lambda n, m: errors.append(f"{n.path}: {m}")
    W = lambda n, m: warnings.append(f"{n.path}: {m}")

    for n in notes:  # Sheetsmith sheets on a Codex-mapped layout become properties of their note
        add, errs, warns = sheet_properties(vault, n)
        n.props.update(add)
        for m in errs:
            E(n, m)
        for m in warns:
            W(n, m)

    recs = [n for n in notes if n.props.get("category") and admitted(n.path)]
    not_admitted = sorted(n.path for n in notes if n.props.get("category") and not admitted(n.path))
    by_id, by_path = {}, {}
    for n in recs:
        p = n.props
        if p["category"] not in CATEGORIES:
            E(n, f"unknown category {p['category']!r}"); continue
        rid = p.get("id")
        if not rid:
            E(n, "missing id (record reference)"); continue
        if rid in by_id:
            E(n, f"duplicate id {rid} (also {by_id[rid].path})"); continue
        by_id[rid] = n; by_path[n.path] = n
        if p["category"] in ENTITY_CATEGORIES and p.get("entity_id") not in (None, ""):
            E(n, "entity_id is set: world entity ids are minted by EngAInOS only")

    def target(n, link_text):
        try:
            t = idx.resolve(link_text)
        except NoteError as e:
            E(n, str(e)); return None
        if t is None:
            E(n, f"unresolved link [[{link_text}]]"); return None
        if t.path not in by_path:
            E(n, f"link [[{link_text}]] points at a non-record note {t.path}"); return None
        return t

    def ref_of(n, value):
        """Property value -> record reference(s); keeps non-link values as-is."""
        if isinstance(value, list):
            return [ref_of(n, v) for v in value]
        if isinstance(value, str) and links_in(value):
            t = target(n, links_in(value)[0])
            return t.props["id"] if t else None
        return value

    ev_status = collections.Counter()

    def check_evidence(n, refs, field):
        out = []
        for r in refs or []:
            st, detail = ms.verify(r)
            ev_status[st] += 1
            if st != "ok":
                E(n, f"{field}: evidence {st}: {r} ({detail})")
            out.append({"ref": r, "status": st, "text": detail if st == "ok" else None})
        return out

    records, assertions = [], []
    for n in recs:
        p = n.props
        if n.path not in by_path:
            continue
        cat = p["category"]
        rec = {"record_ref": p["id"], "category": cat, "title": p.get("title") or n.stem,
               "document_ref": {"path": n.path, "sha256": n.sha256},
               "entity_id": p.get("entity_id") if cat in ENTITY_CATEGORIES else None,
               "properties": {}, "evidence": {}}
        for k, v in p.items():
            if k in ("id", "category", "title", "entity_id", "codex_generated"):
                continue
            if k.endswith("_evidence"):
                base = k[: -len("_evidence")]
                basis = p.get(f"{base}_basis")
                rec["evidence"][base] = check_evidence(n, v, k)
                continue
            if k.endswith("_basis") and v not in BASIS:
                E(n, f"{k}: basis must be one of {sorted(BASIS)}")
            rec["properties"][k] = ref_of(n, v)
        if isinstance(p.get("profile"), dict):  # Profile reference columns ([[horn bow]]) -> record references
            rec["properties"]["profile"] = {
                label: {row: {col: ref_of(n, val) if col in PROFILE_REF_COLUMNS else val for col, val in cells.items()}
                        for row, cells in data.items()}
                if isinstance(data, dict) and all(isinstance(r, dict) for r in data.values()) and data else data
                for label, data in p["profile"].items()}
        for k, v in p.items():  # every *_basis world_fact must have evidence
            if k.endswith("_basis") and v == "world_fact" and not p.get(k[:-6] + "_evidence"):
                E(n, f"{k[:-6]}: world_fact without evidence")
        if cat == "assertion":
            basis = p.get("basis")
            if basis not in BASIS:
                E(n, f"basis must be one of {sorted(BASIS)}")
            for s in SCOPES:
                if s not in p:
                    E(n, f"missing scope field {s}")
            evs = check_evidence(n, p.get("evidence"), "evidence")
            if basis == "world_fact" and not evs:
                E(n, "world_fact assertion without evidence")
            if basis == "world_fact" and p.get("canon_status") == "design_decision":
                E(n, "world_fact marked design_decision")
            rec["evidence"]["assertion"] = evs
            assertions.append(rec)
        else:
            if (cat in BLUEPRINTS or cat in ("environment", "explore_defaults", "accessory")) and p.get("basis") != "design":
                E(n, f"{cat} records are design (basis: design), never world facts")
            if cat == "explore_blueprint" and not p.get("subject"):
                E(n, "explore_blueprint needs a subject (the record the camera stays on)")
            records.append(rec)

    # ---- derived views (relations are stored once; inverses are derived here) ----
    R = {r["record_ref"]: r for r in records + assertions}
    prop = lambda r, k: r["properties"].get(k)
    cats = lambda c: [r for r in records if r["category"] == c]

    children = collections.defaultdict(list)
    for r in cats("location"):
        if prop(r, "parent"):
            children[prop(r, "parent")].append(r["record_ref"])
    seen = set()
    def tree(ref, path=()):
        if ref in path:
            errors.append(f"location cycle at {ref}"); return {}
        seen.add(ref)
        node = {"ref": ref, "title": R[ref]["title"],
                "environments": sorted(e["record_ref"] for e in cats("environment") if prop(e, "location") == ref),
                "children": [tree(c, path + (ref,)) for c in sorted(children[ref])]}
        return node
    roots = [r["record_ref"] for r in cats("location") if not prop(r, "parent")]
    location_tree = [tree(x) for x in sorted(roots)]

    inventory = collections.defaultdict(list)
    for o in cats("object"):
        if prop(o, "held_by") and prop(o, "located_at"):
            errors.append(f"{o['record_ref']}: both held_by and located_at (store one place)")
        if prop(o, "held_by"):
            inventory[prop(o, "held_by")].append(o["record_ref"])
    members = collections.defaultdict(list)
    for c in cats("character"):
        if prop(c, "faction"):
            members[prop(c, "faction")].append(c["record_ref"])
    events = []
    for e in cats("event"):
        events.append({"event": e["record_ref"], "title": e["title"],
                       "participants": prop(e, "participants") or [], "locations": prop(e, "locations") or [],
                       "environments": prop(e, "environments") or [], "objects": prop(e, "objects_involved") or [],
                       "state_changes": prop(e, "state_changes") or [],
                       "game_blueprints": [d["record_ref"] for d in cats("game_blueprint")
                                           if prop(d, "presents") == e["record_ref"]]})
    explore = collections.defaultdict(list)   # subject -> its explore blueprints (what Explore World can play)
    for b in cats("explore_blueprint"):
        if prop(b, "subject"):
            explore[prop(b, "subject")].append(b["record_ref"])
    facts_by_subject = collections.defaultdict(lambda: {"world_fact": 0, "design": 0, "unknown": 0, "registry_structure": 0})
    for a in assertions:
        if prop(a, "subject") is None:          # subject failed to resolve; already reported as an error
            continue
        facts_by_subject[prop(a, "subject")][prop(a, "basis")] += 1
    for r in records:
        path = r["document_ref"]["path"]
        for k, v in r["properties"].items():
            if not is_asset_slot(k) or v in (None, ""):
                continue
            if r["properties"].get(f"{k}_basis") != "design":
                errors.append(f"{path}: {k}: asset assignments are design (basis: design)")
            m = ASSET_REF.match(str(v))
            if not m or ".." in m["path"].split("/"):
                errors.append(f"{path}: {k}: asset reference must be '<pack>:<relative path>': {v!r}")
                continue
            root_dir = asset_packs.get(m["pack"])
            if root_dir is None:
                warnings.append(f"{path}: {k}: asset pack {m['pack']!r} not registered; {v} unverified")
            elif not os.path.isfile(os.path.join(root_dir, m["path"])):
                errors.append(f"{path}: {k}: asset not found in pack {m['pack']}: {m['path']}")
    assets = {r["record_ref"]: {k: v for k, v in r["properties"].items() if is_asset_slot(k)}
              for r in records if any(is_asset_slot(k) for k in r["properties"])}
    unassigned = sorted(f"{ref}.{k}" for ref, a in assets.items() for k, v in a.items() if not v)
    if unassigned:
        warnings.append(f"{len(unassigned)} asset references unassigned (design work outstanding)")

    explore_readiness = readiness(records, R, assets, temporary_packs, errors)

    # Godex compatibility: connected_* lists must match the links the record actually has
    for r in records:
        expect = collections.defaultdict(set)
        for k, v in r["properties"].items():
            if k.startswith("connected_"):
                continue
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str) and x in R and R[x]["category"] in CONNECTED:
                    expect[CONNECTED[R[x]["category"]]].add(x)
        for a in assertions:
            if prop(a, "subject") == r["record_ref"] and prop(a, "value_ref") in R:
                t = R[prop(a, "value_ref")]
                if t["category"] in CONNECTED:
                    expect[CONNECTED[t["category"]]].add(t["record_ref"])
        for field in CONNECTED.values():
            have = set(x for x in (prop(r, field) or []) if x)
            if have != expect[field] - {r["record_ref"]}:
                warnings.append(f"{r['document_ref']['path']}: {field} differs from derived links "
                                f"(missing {sorted(expect[field] - have - {r['record_ref']})}, extra {sorted(have - expect[field])})")

    out = {
        "contract": CONTRACT,
        "manuscript": {"root": root, "resolved_via": resolved_via},
        "asset_packs": asset_packs,
        "temporary_asset_packs": sorted(temporary_packs),
        "counts": dict(collections.Counter(r["category"] for r in records + assertions)),
        "records": records,
        "assertions": assertions,
        "views": {"location_tree": location_tree, "inventory": dict(inventory), "faction_members": dict(members),
                  "events": events, "facts_by_subject": dict(facts_by_subject), "assets": assets,
                  "unassigned_assets": unassigned, "explore_blueprints": dict(explore),
                  "explore_readiness": explore_readiness},
        "validation": {"ok": not errors, "errors": errors, "warnings": warnings, "not_admitted": not_admitted,
                       "evidence_status": dict(ev_status)},
    }
    body = json.dumps({k: v for k, v in out.items() if k != "validation"}, sort_keys=True, ensure_ascii=False)
    out["content_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    return out


def readiness(records: list, R: dict, assets: dict, temporary_packs: set, errors: list) -> dict:
    """Per explore blueprint: can Explore World play it, and if not, what is missing.

    status  ready            every linked record exists and every required asset slot is assigned
            ready_temporary  as ready, but at least one assigned asset comes from a temporary pack
            blocked          `reasons` says what is missing; nothing is ever substituted
    effective: the explore_defaults settings with the blueprint's own values on top.
    """
    defaults = [r for r in records if r["category"] == "explore_defaults"]
    if len(defaults) > 1:
        errors.append("more than one explore_defaults note: " + ", ".join(r["document_ref"]["path"] for r in defaults))
    settings = {k: v for k, v in (defaults[0]["properties"] if defaults else {}).items()
                if k not in RECORD_META and not k.startswith("connected_")}
    out = {}
    for b in (r for r in records if r["category"] == "explore_blueprint"):
        p = b["properties"]
        effective = {k: v if p.get(k) is None else p[k] for k, v in settings.items()}
        optional = set(effective.get("optional_asset_slots") or [])
        reasons, temporary, linked = [], [], []

        def need(value, what):
            for v in value if isinstance(value, list) else [value]:
                if v in (None, ""):
                    continue
                if isinstance(v, str) and v in R:
                    linked.append(R[v])
                else:  # a plain name: the author wrote it, but no record exists to load
                    reasons.append(f"{what} {v}: no Codex record")

        need(p.get("subject"), "subject")
        need(p.get("place"), "place")
        need(p.get("environments"), "environment")
        need(p.get("cast"), "cast")
        need(p.get("props"), "prop")
        envs = [r for r in linked if r["category"] == "environment"]
        for place in (R.get(p.get("place")),):
            if place and place["category"] == "location":
                envs += [r for r in records if r["category"] == "environment"
                         and r["properties"].get("location") == place["record_ref"]]
        if not envs:
            reasons.append("environment not assigned")
        seen = set()
        for r in linked + envs:
            if r["record_ref"] in seen or r["category"] == "location":
                continue  # a location is loaded through its environments
            seen.add(r["record_ref"])
            slots = {k: v for k, v in assets.get(r["record_ref"], {}).items() if k not in optional}
            if not slots:
                reasons.append(f"{r['title']}: no asset slots")
            for k, v in sorted(slots.items()):
                if not v:
                    reasons.append(f"{r['title']}: {k} not assigned")
                elif str(v).split(":", 1)[0] in temporary_packs:
                    temporary.append(f"{r['title']}: {k} = {v}")
        status = "blocked" if reasons else ("ready_temporary" if temporary else "ready")
        out[b["record_ref"]] = {"status": status, "reasons": reasons, "temporary_assets": temporary,
                                "environments": sorted({e["record_ref"] for e in envs}), "effective": effective}
    return out
