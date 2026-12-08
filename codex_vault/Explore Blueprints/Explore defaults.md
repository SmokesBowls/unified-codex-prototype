---
id: author.explore.defaults
category: explore_defaults
title: Explore defaults
summary: How every Explore World scene behaves unless a blueprint states the same field itself.
tags:
  - codex/explore_defaults
status: proposed
revision: 1
record_origin: author
camera: follow_subject
player_control: none
interaction: 'off'
dialogue: no_choices
ending: return_to_page
optional_asset_slots: []
basis: design
canon_status: design_decision
design_evidence: []
---
# Explore defaults

One note, shared by every explore blueprint. Change a value here and every blueprint that does not set the field itself follows at the next compile. The compiler writes each blueprint's merged settings to the export (`views.explore_readiness.<id>.effective`), so the game never merges anything.

| Setting | Meaning |
|---|---|
| `camera: follow_subject` | The camera stays on the blueprint's subject |
| `player_control: none` | Nobody is controlled |
| `interaction: off` | No quests, pickups, doors or prompts |
| `dialogue: no_choices` | Lines play and advance on their own |
| `ending: return_to_page` | The scene plays once, then returns to the Ob-Dex page |
| `optional_asset_slots` | Asset slots a scene may play without (e.g. `asset_model`). Empty: every slot a linked record declares must be assigned |

Missing assets are never replaced: the Explore World action stays visible but disabled, with the reasons.
