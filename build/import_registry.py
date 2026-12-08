"""One-shot import: CH030 Downloads-anchored registry YAML -> Obsidian Codex vault (notes, templates, Bases).

Usage:
  python3 -I build/import_registry.py <dataset_dir> <vault_dir> [--manuscript-root DIR] [--replace-generated]

- Manuscript root defaults to EngAIn's resolve_active_vault() (the Downloads testing vault). Read-only.
- The dataset's recorded chapter hash must equal the live chapter hash, else the import stops.
- --replace-generated only deletes notes carrying `codex_generated: true`; any author-made note stops it.
- Unknown registry shapes raise instead of being converted silently.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from codex import evidence as ev  # noqa: E402
from codex.model import CONNECTED  # noqa: E402
from vault_support import write_support  # noqa: E402

CHAPTER = "book_06_the_ragnarok/030_ummade_army.md"
BIBLE_DIR = "game_sequence_from_editorial_vault_not_downloads_vault"
ORIGIN = "ch030-downloads-registry"
FOLDER = {"character": "Characters", "location": "Locations", "object": "Objects", "faction": "Factions",
          "event": "Events", "environment": "Environments", "game_blueprint": "Game Blueprints", "explore_blueprint": "Explore Blueprints",
          "assertion": "Assertions"}
BASIS = {"book": "world_fact", "design": "design", "unknown": "unknown"}
CANON = {"world_fact": "proposed", "design": "design_decision", "unknown": "unassessed", "registry_structure": "unassessed"}


def safe(name: str) -> str:
    return re.sub(r"[#|^:\[\]%/\\*?\"<>]", "-", name).strip()[:90]


class Importer:
    def __init__(self, data: str, ms_root: str):
        self.ms = ev.Manuscript(ms_root)
        sha, self.ch_lines = self.ms.load(CHAPTER)
        self.ch_sha = sha
        banner = open(os.path.join(data, "chapter_030_manifest.yaml"), encoding="utf-8").read()
        if sha not in banner:
            raise SystemExit(f"dataset was built against a different chapter hash; live is {sha}")
        self.reg = {n: yaml.safe_load(open(os.path.join(data, f"{n}.yaml"), encoding="utf-8"))
                    for n in ("characters", "locations", "objects", "factions", "events")}
        self.verif = yaml.safe_load(open(os.path.join(data, "link_verification.yaml"), encoding="utf-8"))["verifications"]
        self.notes: dict[str, dict] = {}      # record id -> {"cat","title","props","body"}
        self.timeline_note: dict[tuple, str] = {}
        self.log: list[str] = []

    # ---------- evidence ----------
    def bible_span(self, label: str) -> str:
        files = sorted(f for f in os.listdir(os.path.join(self.ms.root, BIBLE_DIR)) if f.endswith(".md"))
        key = label.split(" Stage ")[0]
        for f in files:
            rel = f"{BIBLE_DIR}/{f}"
            sha, lines = self.ms.load(rel)
            heads = [i for i, l in enumerate(lines, 1) if re.match(r"^#{1,4} ", l)]
            for i in heads:
                if key.lower() in lines[i - 1].lower():
                    level = len(lines[i - 1]) - len(lines[i - 1].lstrip("#"))
                    end = next((j - 1 for j in heads if j > i and len(lines[j - 1]) - len(lines[j - 1].lstrip("#")) <= level), len(lines))
                    return ev.Span(rel, sha, i, end).ref()
        raise SystemExit(f"Game Bible section not found: {label}")

    def evid(self, src: list[str]) -> list[str]:
        out = []
        for s in src or []:
            if s.startswith("P:"):
                n = int(s[2:])
                out.append(ev.Span(CHAPTER, self.ch_sha, n, n).ref())
            elif s.startswith("B:"):
                out.append(self.bible_span(s[2:]))
            else:
                raise SystemExit(f"unexpected evidence form {s!r}")
        return sorted(set(out), key=out.index)

    # ---------- helpers ----------
    def title_of(self, rid: str) -> str:
        return self.notes[rid]["title"]

    def link(self, rid):
        return f"[[{self.title_of(rid)}]]" if isinstance(rid, str) and rid in self.notes else rid

    def new_note(self, rid, cat, title, props, body=""):
        base = safe(title)
        used = {n["title"].lower() for n in self.notes.values()}
        t = base if base.lower() not in used else safe(f"{title} ({cat})")
        if t.lower() in used:
            raise SystemExit(f"title collision {t}")
        p = {"id": rid, "category": cat, "title": t}
        p.update(props)
        p.setdefault("codex_generated", True)
        self.notes[rid] = {"cat": cat, "title": t, "props": p, "body": body}
        return t

    def godex_defaults(self, cat):
        d = {"summary": None, "chapter": "030", "tags": [f"codex/{cat}"], "status": "proposed", "revision": 1,
             "era": None, "unlock_condition": None, "dialogue_triggers": [], "record_origin": ORIGIN}
        if cat in ("character", "location", "object", "faction"):
            d["entity_id"] = None
        return d

    def quote_body(self, refs):
        lines = []
        for r in refs:
            s = ev.parse(r)
            txt = " ".join(t.strip() for t in self.ms.text(r))[:300]
            where = s.path.split("/")[-1]
            lines.append(f"> {where} L{s.line_start}{'-' + str(s.line_end) if s.line_end != s.line_start else ''}: {txt}")
        return "\n".join(lines)

    def assertion(self, rid, subject_id, predicate, kd, value=None, value_ref=None, time=None, extra=None):
        basis = BASIS.get(kd.get("k"), None) if kd.get("k") else "registry_structure"
        if basis is None:
            raise SystemExit(f"unknown kind in {rid}: {kd.get('k')}")
        refs = self.evid(kd.get("src"))
        p = {"subject": self.link(subject_id), "predicate": predicate,
             "value": value if value is not None else (kd.get("v") if not str(kd.get("v", "")).startswith("proposed.") else None),
             "value_ref": self.link(value_ref) if value_ref else None,
             "basis": basis, "canon_status": CANON[basis],
             "time_from": time, "time_to": None, "epistemic": "unassessed", "perspective": "unassessed", "branch": "unassessed",
             "evidence": refs, "origin": extra.pop("origin", ORIGIN) if extra else ORIGIN,
             "confirmed_by": None, "confirmed_at": None, "confirmed_hash": None, "codex_generated": True}
        for k in ("note", "design_question", "kind"):
            if kd.get(k):
                p[k] = kd[k]
        if extra:
            p.update(extra)
        body = f"# {self.title_of(subject_id)} — {predicate}\n\n" + (self.quote_body(refs) if refs else "_No evidence: " + basis + "._")
        suffix = re.sub(r"\[(\d+)\]", lambda m: f" {int(m[1]) + 1}", rid.split("#", 1)[1]).replace("_", " ")
        title = f"{self.title_of(subject_id)} · {suffix}"
        return self.new_note(rid, "assertion", title, p, body)

    def section_ref(self, at: dict) -> str:
        return ev.Span(CHAPTER, self.ch_sha, at["line_start"], at["line_end"]).ref()

    # ---------- import ----------
    def run(self):
        R = self.reg
        cats = [("character", R["characters"]["characters"]), ("faction", R["factions"]["factions"]),
                ("location", R["locations"]["locations"]), ("object", R["objects"]["objects"])]
        # pass 1: titles for every entity so links can resolve
        for cat, items in cats:
            for it in items:
                nm = it.get("name")
                title = nm["v"] if isinstance(nm, dict) and isinstance(nm.get("v"), str) else it["id"].split(".")[-1]
                self.new_note(it["id"], cat, title, {})
        for e in R["events"]["events"]:
            self.new_note(e["id"], "event", e["id"].split(".")[-1], {})
        # pass 2: properties + assertions
        for cat, items in cats:
            for it in items:
                self.entity(cat, it)
        for i, sr in enumerate(R["locations"].get("spatial_relations", [])):
            self.assertion(f"proposed.loc.spatial_relations#{i}", sr["from"], sr["rel"], sr, value_ref=sr["to"])
        for e in R["events"]["events"]:
            self.event(e)
        self.connected()
        return self

    def entity(self, cat, it):
        n = self.notes[it["id"]]; p = n["props"]
        p.update({k: v for k, v in self.godex_defaults(cat).items() if k not in p})
        aliases = []
        for key, val in it.items():
            if key == "id":
                continue
            path = f"{it['id']}#{key}"
            if key == "name":
                if isinstance(val, dict):
                    p["title_basis"] = BASIS[val["k"]]; p["title_evidence"] = self.evid(val.get("src"))
                    if val.get("note"): p["title_note"] = val["note"]
                continue
            if isinstance(val, dict) and "k" in val:                       # single-valued fact
                v = val.get("v")
                p[key] = self.link(v) if isinstance(v, str) and v.startswith("proposed.") else v
                p[f"{key}_basis"] = BASIS[val["k"]]
                if val.get("src"): p[f"{key}_evidence"] = self.evid(val["src"])
                if val.get("note"): p[f"{key}_note"] = val["note"]
            elif isinstance(val, dict) and val and all(isinstance(x, dict) and "k" in x for x in val.values()):
                for sub, kd in val.items():                                 # stats / assets -> flat design slots
                    name = f"asset_{sub}" if key == "assets" else f"{key}_{sub}"
                    p[name] = kd.get("v"); p[f"{name}_basis"] = BASIS[kd["k"]]
                    if kd.get("src"): p[f"{name}_evidence"] = self.evid(kd["src"])
            elif isinstance(val, list) and all(isinstance(x, dict) for x in val):   # multi-valued facts
                for i, kd in enumerate(val):
                    rid = f"{path}[{i}]"
                    if key == "timeline":
                        ref = kd.get("location") or kd.get("holder")
                        value = "; ".join(f"{k}: {kd[k]}" for k in ("status", "location", "holder") if kd.get(k) and not str(kd[k]).startswith("proposed."))
                        value = kd.get("status") or (None if ref else value) or None
                        t = self.assertion(rid, it["id"], "state", kd, value=value, value_ref=ref,
                                           time=self.section_ref(kd["at"]))
                        self.timeline_note[(it["id"], kd["at"]["line_start"])] = t
                    elif "rel" in kd:
                        self.assertion(rid, it["id"], kd["rel"], kd, value_ref=kd["target"])
                    elif "k" in kd:
                        v = kd.get("v")
                        if key == "inventory" and self.held_by(v) == it["id"]:
                            self.log.append(f"{rid}: inventory item {v} already stored as its held_by; kept once (object side)")
                            continue
                        is_ref = isinstance(v, str) and v.startswith("proposed.")
                        self.assertion(rid, it["id"], key, kd, value_ref=v if is_ref else None)
                        if key == "aliases" and isinstance(v, str):
                            aliases.append(v)
                    else:
                        raise SystemExit(f"unrecognised list item shape at {rid}: {kd}")
            elif val is None or isinstance(val, (str, bool, int, float)) or (isinstance(val, list) and all(isinstance(x, str) for x in val)):
                lv = [self.link(x) for x in val] if isinstance(val, list) else self.link(val)
                p[key] = lv
                if (isinstance(val, str) and val.startswith("proposed.")) or (isinstance(val, list) and any(x.startswith("proposed.") for x in val)):
                    p[f"{key}_basis"] = "registry_structure"
            else:
                raise SystemExit(f"unrecognised field shape {path}: {type(val).__name__}")
        if aliases:
            p["aliases"] = aliases
        n["body"] = f"# {n['title']}\n\n![[Codex.base#Facts linked to this note]]\n"

    def held_by(self, obj_id):
        for o in self.reg["objects"]["objects"]:
            if o["id"] == obj_id and isinstance(o.get("held_by"), dict):
                return o["held_by"].get("v")
        return None

    def event(self, e):
        n = self.notes[e["id"]]; p = n["props"]
        p.update(self.godex_defaults("event"))
        sections = [self.section_ref(s) for s in e.get("chapter_sections", [])]
        participants = list(e.get("participants", []))
        locations = [e["location"]] if e.get("location") else []
        rejected = []
        for v in self.verif:
            if v["event"] != e["id"]:
                continue
            if v["verdict"] == "verified":
                (participants if v["field"] == "participants" else locations).append(v["ref"])
                kd = {"k": "book", "src": [f"P:{l}" for l in v["lines"]], "note": v["reason"]}
                pred = "participates_in" if v["field"] == "participants" else "occurs_at"
                self.assertion(f"{e['id']}#verified_{v['field']}.{v['ref'].split('.')[-1]}", v["ref"] if pred == "participates_in" else e["id"],
                               pred, kd, value_ref=e["id"] if pred == "participates_in" else v["ref"],
                               extra={"origin": "link-verification-2026-12-01"})
            else:
                rejected.append(f"{v['ref']}: {v['reason']}")
        # locations visited during the event, from timeline states inside the event's sections (stored once, linked)
        spans = [(s["line_start"], s["line_end"]) for s in e.get("chapter_sections", [])]
        derived = []
        for (ent, start), title in self.timeline_note.items():
            if any(a <= start <= b for a, b in spans):
                ref = self.notes_by_title(title)["props"].get("value_ref")
                rid = self.id_by_link(ref)
                if rid and self.notes[rid]["cat"] == "location" and rid not in locations and rid not in derived:
                    derived.append(rid)
        locations += derived
        envs = [self.environment(l) for l in locations]
        p.update({
            "participants": [self.link(x) for x in dict.fromkeys(participants)],
            "participants_rejected": rejected,
            "locations": [self.link(x) for x in dict.fromkeys(locations)],
            "locations_from_timeline": [self.link(x) for x in derived],
            "environments": [f"[[{t}]]" for t in dict.fromkeys(envs)],
            "objects_involved": [self.link(x) for x in e.get("objects_involved", [])],
            "prerequisites": [self.link(x) for x in e.get("prerequisites", [])],
            "consequences": [self.link(x) for x in e.get("consequences", [])],
            "chapter_sections": sections,
            "state_changes": [],
        })
        nar = e.get("narrative")
        if nar:
            p["summary"] = nar["v"]; p["summary_basis"] = BASIS[nar["k"]]; p["summary_evidence"] = self.evid(nar.get("src"))
        for sc in e.get("state_changes", []):
            t = self.timeline_note.get((sc["entity"], sc["at"]["line_start"]))
            if not t:
                raise SystemExit(f"{e['id']}: state change without timeline assertion: {sc}")
            p["state_changes"].append(f"[[{t}]]")
        if e.get("world_rule_demonstrated"):
            self.assertion(f"{e['id']}#world_rule_demonstrated", e["id"], "world_rule", e["world_rule_demonstrated"])
        bible = (e.get("gameplay_direction") or {}).get("bible")
        if bible:
            refs = self.evid(bible.get("src"))
            self.new_note(f"{e['id']}#gameplay_direction.bible", "game_blueprint", f"Game Blueprint · {n['title']}", {
                "presents": f"[[{n['title']}]]", "environments": p["environments"],
                "presentation": bible.get("v"), "presentation_decision": e.get("presentation_decision", "undecided"),
                "mode": None, "camera": None, "render_target": None,
                "basis": "design", "canon_status": "design_decision", "design_evidence": refs,
                "record_origin": ORIGIN, "tags": ["codex/game_blueprint"]},
                body="# Game blueprint (design, not world truth)\n\n" + self.quote_body(refs))
        n["body"] = f"# {n['title']}\n\n" + (self.quote_body(p.get("summary_evidence", [])) if p.get("summary_evidence") else "")

    def notes_by_title(self, title):
        return next(n for n in self.notes.values() if n["title"] == title)

    def id_by_link(self, link):
        if not isinstance(link, str) or not link.startswith("[["):
            return None
        t = link[2:-2]
        return next((rid for rid, n in self.notes.items() if n["title"] == t), None)

    def environment(self, loc_id) -> str:
        rid = f"{loc_id}#environment"
        if rid in self.notes:
            return self.notes[rid]["title"]
        return self.new_note(rid, "environment", f"Env · {self.title_of(loc_id)}", {
            "location": self.link(loc_id), "extent": None, "structures": [], "entrances": [], "connects_to": [],
            "asset_scene": None, "asset_scene_basis": "design",
            "basis": "design", "canon_status": "design_decision", "record_origin": ORIGIN, "tags": ["codex/environment"],
            "segmentation_note": "Prototype default: one environmental scene per location an event uses. A location may "
                                 "hold many environmental scenes; splitting space into presentable areas is a design decision."},
            body=f"# Environmental scene in {self.title_of(loc_id)}\n\nPhysical area only. What happens here lives in events; "
                 "how it is shown lives in blueprints.")

    def connected(self):
        title_to_id = {n["title"]: rid for rid, n in self.notes.items()}
        for rid, n in self.notes.items():
            if n["cat"] in ("assertion",):
                continue
            want = collections.defaultdict(set)
            def add(v):
                for x in (v if isinstance(v, list) else [v]):
                    if isinstance(x, str) and x.startswith("[[") and x[2:-2] in title_to_id:
                        t = title_to_id[x[2:-2]]
                        if self.notes[t]["cat"] in CONNECTED and t != rid:
                            want[CONNECTED[self.notes[t]["cat"]]].add(x)
            for k, v in n["props"].items():
                if not k.startswith("connected_"):
                    add(v)
            for a in self.notes.values():
                if a["cat"] == "assertion" and a["props"]["subject"] == f"[[{n['title']}]]":
                    add(a["props"].get("value_ref"))
            for field in CONNECTED.values():
                n["props"][field] = sorted(want[field])

    # ---------- write ----------
    def write(self, vault: str):
        for rid, n in sorted(self.notes.items()):
            d = os.path.join(vault, FOLDER[n["cat"]])
            os.makedirs(d, exist_ok=True)
            fm = yaml.safe_dump(n["props"], sort_keys=False, allow_unicode=True, width=10000)
            with open(os.path.join(d, n["title"] + ".md"), "x", encoding="utf-8") as fh:
                fh.write(f"---\n{fm}---\n{n['body']}\n")


def guard_target(vault: str, replace: bool):
    if not os.path.exists(vault):
        return
    if not replace:
        raise SystemExit(f"{vault} exists; use --replace-generated to regenerate generated notes only")
    for folder in FOLDER.values():
        d = os.path.join(vault, folder)
        for r, _, fs in os.walk(d):
            for f in fs:
                txt = open(os.path.join(r, f), encoding="utf-8").read()
                if "\ncodex_generated: true\n" not in txt:
                    raise SystemExit(f"refusing: author-made note {os.path.join(r, f)}")
    for folder in FOLDER.values():
        shutil.rmtree(os.path.join(vault, folder), ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset"); ap.add_argument("vault")
    ap.add_argument("--manuscript-root"); ap.add_argument("--replace-generated", action="store_true")
    a = ap.parse_args()
    root, how = ev.resolve_manuscript_root(a.manuscript_root)
    guard_target(a.vault, a.replace_generated)
    imp = Importer(a.dataset, root).run()
    imp.write(a.vault)
    support = write_support(a.vault)
    print(json.dumps({"manuscript_root": root, "resolved_via": how, "support_files_written": support, "notes": dict(collections.Counter(n["cat"] for n in imp.notes.values())),
                      "log": imp.log}, indent=1))


if __name__ == "__main__":
    main()
