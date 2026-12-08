"""Obsidian-side support files for the Codex vault: property types, templates, Bases views, home note.

Written only when missing: an author's later edits to these files are never overwritten.
Uses only core Obsidian features (Properties, Templates, Bases, Backlinks); no community plugins.
"""
from __future__ import annotations

import json
import os

CORE_PLUGINS = {p: True for p in ("file-explorer", "global-search", "switcher", "graph", "backlink", "outgoing-link",
                                  "tag-pane", "properties", "page-preview", "templates", "command-palette",
                                  "editor-status", "bookmarks", "outline", "file-recovery", "bases")}

LIST = "multitext"
TYPES = {
    "aliases": "aliases", "tags": "tags", "revision": "number", "codex_generated": "checkbox", "mobile": "checkbox",
    "evidence": LIST, "design_evidence": LIST, "title_evidence": LIST, "summary_evidence": LIST, "chapter_sections": LIST,
    "participants": LIST, "participants_rejected": LIST, "locations": LIST, "locations_from_timeline": LIST,
    "environments": LIST, "objects_involved": LIST, "prerequisites": LIST, "consequences": LIST, "state_changes": LIST,
    "connected_characters": LIST, "connected_locations": LIST, "connected_artifacts": LIST, "connected_factions": LIST,
    "dialogue_triggers": LIST, "structures": LIST, "entrances": LIST, "connects_to": LIST, "source_chapters": LIST,
    "levels_skipped": LIST, "cast": LIST, "props": LIST, "effects": LIST,
    "optional_asset_slots": LIST, "stats_max_hp": "number", "stats_max_mp": "number",
}

COMMON = """id:
category: {cat}
title: "{{{{title}}}}"
summary:
chapter:
tags:
  - codex/{cat}
status: proposed
revision: 1
era:
unlock_condition:
dialogue_triggers: []
record_origin: author
"""
ENTITY = "entity_id:\n"
TEMPLATES = {
    "Character": COMMON.format(cat="character") + ENTITY + """title_basis: world_fact
title_evidence: []
species:
species_basis: unknown
faction:
faction_basis: unknown
faction_evidence: []
stats_max_hp:
stats_max_hp_basis: design
stats_max_mp:
stats_max_mp_basis: design
spells:
spells_basis: design
asset_model:
asset_model_basis: design
asset_portrait:
asset_portrait_basis: design
asset_sprite_idle:
asset_sprite_idle_basis: design
asset_sprite_run:
asset_sprite_run_basis: design
asset_sprite_jump:
asset_sprite_jump_basis: design
asset_assignment_status:
aliases: []
connected_characters: []
connected_locations: []
connected_artifacts: []
connected_factions: []
""",
    "Location": COMMON.format(cat="location") + ENTITY + """title_basis: world_fact
title_evidence: []
type:
parent:
parent_basis: unknown
parent_evidence: []
mobile: false
levels_skipped: []
connected_locations: []
""",
    "Environmental scene": COMMON.format(cat="environment") + """location:
extent:
structures: []
entrances: []
connects_to: []
asset_scene:
asset_scene_basis: design
basis: design
canon_status: design_decision
""",
    "Event": COMMON.format(cat="event") + """summary_basis: world_fact
summary_evidence: []
participants: []
locations: []
environments: []
objects_involved: []
prerequisites: []
consequences: []
state_changes: []
chapter_sections: []
""",
    "Object": COMMON.format(cat="object") + ENTITY + """title_basis: world_fact
title_evidence: []
type:
held_by:
held_by_basis: unknown
held_by_evidence: []
located_at:
asset_model:
asset_model_basis: design
""",
    "Faction": COMMON.format(cat="faction") + ENTITY + """title_basis: world_fact
title_evidence: []
leader:
leader_basis: unknown
leader_evidence: []
""",
    "Game Blueprint": COMMON.format(cat="game_blueprint") + """presents:
environments: []
presentation:
presentation_decision: undecided
mode:
camera:
render_target:
basis: design
canon_status: design_decision
design_evidence: []
""",
    "Explore Blueprint": COMMON.format(cat="explore_blueprint") + """subject:
place:
environments: []
cast: []
props: []
effects: []
basis: design
canon_status: design_decision
design_evidence: []
""",
    "Assertion": COMMON.format(cat="assertion") + """subject:
predicate:
value:
value_ref:
basis: world_fact
canon_status: proposed
time_from:
time_to:
epistemic: unassessed
perspective: unassessed
branch: unassessed
evidence: []
origin: author
confirmed_by:
confirmed_at:
confirmed_hash:
""",
    "Ability (assertion)": COMMON.format(cat="assertion") + """subject:
predicate: abilities
value:
value_ref:
basis: world_fact
canon_status: proposed
time_from:
time_to:
epistemic: unassessed
perspective: unassessed
branch: unassessed
evidence: []
origin: author
design_question:
confirmed_by:
confirmed_at:
confirmed_hash:
""",
}

BASE = """views:
  - type: cards
    name: Characters
    filters:
      and:
        - note.category == "character"
    order:
      - file.name
      - species
      - faction
      - aliases
      - asset_portrait
  - type: table
    name: Location hierarchy
    filters:
      and:
        - note.category == "location"
    groupBy:
      property: parent
      direction: ASC
    order:
      - file.name
      - type
      - parent
      - parent_basis
      - mobile
  - type: table
    name: Environmental scenes
    filters:
      and:
        - note.category == "environment"
    groupBy:
      property: location
      direction: ASC
    order:
      - file.name
      - location
      - connects_to
      - asset_scene
  - type: table
    name: Inventory
    filters:
      and:
        - note.category == "object"
    groupBy:
      property: held_by
      direction: ASC
    order:
      - file.name
      - type
      - held_by
      - located_at
      - role_of
  - type: table
    name: Factions
    filters:
      and:
        - note.category == "faction"
    order:
      - file.name
      - leader
      - connected_characters
  - type: table
    name: Faction members
    filters:
      and:
        - note.category == "character"
    groupBy:
      property: faction
      direction: ASC
    order:
      - file.name
      - faction
      - faction_basis
  - type: table
    name: Events
    filters:
      and:
        - note.category == "event"
    order:
      - file.name
      - participants
      - locations
      - environments
      - objects_involved
      - state_changes
  - type: table
    name: World facts vs design
    filters:
      and:
        - note.category == "assertion"
    groupBy:
      property: basis
      direction: ASC
    order:
      - subject
      - predicate
      - value
      - value_ref
      - canon_status
      - time_from
  - type: table
    name: Evidence
    filters:
      and:
        - note.category == "assertion"
    order:
      - subject
      - predicate
      - evidence
  - type: table
    name: Game blueprints
    filters:
      and:
        - note.category == "game_blueprint"
    order:
      - file.name
      - presents
      - presentation
      - presentation_decision
  - type: table
    name: Explore blueprints
    filters:
      and:
        - note.category == "explore_blueprint"
    order:
      - file.name
      - subject
      - environments
      - cast
  - type: table
    name: Asset slots
    filters:
      or:
        - note.category == "character"
        - note.category == "object"
        - note.category == "environment"
    order:
      - file.name
      - category
      - asset_model
      - asset_portrait
      - asset_scene
  - type: table
    name: Facts linked to this note
    filters:
      and:
        - note.category == "assertion"
        - file.hasLink(this.file)
    order:
      - predicate
      - value
      - value_ref
      - basis
      - time_from
"""

HOME = """# Codex Home

Unified Codex prototype (Godex information model + Ob-Scene evidence/scope + Obsidian frontend).
Manuscript evidence comes only from EngAIn's active vault (Downloads testing copy).

- **World fact** (`basis: world_fact`): stated by the manuscript, with hash-bound evidence.
- **Design** (`basis: design`): Game Bible / author decisions. Never canon by itself.
- Environmental scene = physical area · Event = what happens.
- Game blueprint = game design and progression (Play Game). Explore blueprint = a choreographed, non-playable
  scene about one subject (Explore World). Both use the same assets.

## Characters
![[Codex.base#Characters]]

## Locations
![[Codex.base#Location hierarchy]]

## Environmental scenes
![[Codex.base#Environmental scenes]]

## Inventory
![[Codex.base#Inventory]]

## Factions
![[Codex.base#Faction members]]

## Events
![[Codex.base#Events]]

## World facts vs design
![[Codex.base#World facts vs design]]

## Game blueprints
![[Codex.base#Game blueprints]]

## Explore blueprints
![[Codex.base#Explore blueprints]]

## Asset slots
![[Codex.base#Asset slots]]
"""


def write_support(vault: str) -> list[str]:
    written = []

    def put(rel, text):
        path = os.path.join(vault, rel)
        if os.path.exists(path):
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(text)
        written.append(rel)

    put(".obsidian/core-plugins.json", json.dumps(CORE_PLUGINS, indent=2) + "\n")
    put(".obsidian/templates.json", json.dumps({"folder": "Templates"}, indent=2) + "\n")
    put(".obsidian/types.json", json.dumps({"types": TYPES}, indent=2) + "\n")
    put(".obsidian/app.json", json.dumps({"alwaysUpdateLinks": True}, indent=2) + "\n")
    for name, fm in TEMPLATES.items():
        put(f"Templates/{name}.md", f"---\n{fm}---\n# {{{{title}}}}\n\n## Evidence\n\n## Notes\n\n![[Codex.base#Facts linked to this note]]\n")
    put("Codex.base", BASE)
    put("Codex Home.md", HOME)
    return written
