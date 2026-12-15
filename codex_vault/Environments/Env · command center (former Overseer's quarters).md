---
id: proposed.loc.compound_1_command_center#environment
category: environment
title: Env · command center (former Overseer's quarters)
location: '[[command center (former Overseer''s quarters)]]'
extent: [16, 12]
structures:
- {id: floor, kind: ground, asset: 'temp:environment/terrain/6bc3034e-4d79-4446-8e60-25d98846c9a8.png', region: [128, 256, 16, 16], at: [0, 0], size: [16, 12], tile: 1}
- {id: wall_back, kind: wall, asset: 'temp:environment/structures/stone-wall.png', at: [0, -6], size: [16, 2.4]}
- {id: pillar_nw, kind: prop, asset: 'temp:environment/structures/pillars.png', region: [0, 0, 73, 187], at: [-7, -5], size: [1.2, 3.2]}
- {id: pillar_ne, kind: prop, asset: 'temp:environment/structures/pillars.png', region: [292, 0, 73, 187], at: [7, -5], size: [1.2, 3.2]}
- {id: coordination_crystal, kind: prop, asset: 'temp:environment/structures/centerpiece.png', region: [125, 0, 115, 241], at: [0, -3], size: [1.6, 3.4]}
- {id: exit_arch, kind: prop, asset: 'temp:environment/structures/pillars.png', region: [365, 0, 73, 187], at: [0, 5.8], size: [1.6, 4]}
- {id: salvaged_maps, kind: prop, asset: 'temp:environment/props/Scroll.png', region: [0, 0, 16, 16], at: [-2.5, -1], size: [0.7, 0.7]}
- {id: compound_logs, kind: prop, asset: 'temp:environment/props/Book.png', region: [0, 0, 16, 16], at: [2.5, -1], size: [0.7, 0.7]}
- {id: lamp, kind: prop, asset: 'temp:environment/props/Light.png', region: [0, 0, 16, 16], at: [-4.5, 1], size: [0.6, 0.6], solid: false}
- {id: rations, kind: prop, asset: 'temp:environment/props/Food.png', region: [0, 0, 16, 16], at: [4.5, 1.5], size: [0.6, 0.6], solid: false}
- {id: planter, kind: prop, asset: 'temp:environment/vegetation/Plant1.png', region: [0, 0, 16, 16], at: [-6, 3], size: [0.9, 0.9]}
entrances:
- {id: door_compound_yard, at: [0, 4.6], size: [1.6, 1], to: 'proposed.loc.compound_1#environment', arrive: [0, 2.8]}
connects_to:
- '[[Env · compound_1]]'
asset_scene: null
asset_scene_basis: design
basis: design
canon_status: design_decision
record_origin: ch030-downloads-registry
tags:
- codex/environment
segmentation_note: 'Prototype default: one environmental scene per location an event uses. A location may hold many environmental scenes; splitting space into presentable areas is a design decision.'
codex_generated: true
connected_characters: []
connected_locations:
- '[[command center (former Overseer''s quarters)]]'
connected_artifacts: []
connected_factions: []
---
# Environmental scene in command center (former Overseer's quarters)

Physical area only. What happens here lives in events; how it is shown lives in display notes.
