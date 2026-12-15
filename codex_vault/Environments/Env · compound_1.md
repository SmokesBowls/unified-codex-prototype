---
id: proposed.loc.compound_1#environment
category: environment
title: Env · compound_1
location: '[[compound_1]]'
extent: [24, 18]
structures:
- {id: ground, kind: ground, asset: 'temp:environment/terrain/6bc3034e-4d79-4446-8e60-25d98846c9a8.png', region: [16, 256, 16, 16], at: [0, 0], size: [24, 18], tile: 1.5}
- {id: pool, kind: water, asset: 'temp:environment/water/water.png', region: [0, 0, 64, 64], at: [-7, 4.5], size: [5, 4], tile: 2}
- {id: wall_west, kind: wall, asset: 'temp:environment/structures/stone-wall.png', at: [-7.5, -9], size: [9, 1.8]}
- {id: wall_east, kind: wall, asset: 'temp:environment/structures/stone-wall.png', at: [7.5, -9], size: [9, 1.8]}
- {id: gate_arch, kind: prop, asset: 'temp:environment/structures/pillars.png', region: [365, 0, 73, 187], at: [0, -8.6], size: [1.6, 4]}
- {id: obelisk, kind: prop, asset: 'temp:environment/structures/centerpiece.png', region: [0, 0, 122, 241], at: [-6.5, -4.5], size: [2, 4]}
- {id: brazier, kind: prop, asset: 'temp:environment/structures/centerpiece.png', region: [560, 0, 113, 241], at: [6, -5], size: [1.4, 3]}
- {id: forge_rack, kind: prop, asset: 'temp:environment/structures/tool.png', region: [0, 20, 100, 164], at: [8.5, 1], size: [2, 3.2]}
- {id: reeds, kind: prop, asset: 'temp:environment/vegetation/vera-plant.png', at: [-4, 6.5], size: [1.2, 0.8], solid: false}
- {id: supply_chest, kind: prop, asset: 'temp:environment/props/Chest1.png', region: [0, 0, 16, 16], at: [3, 2.5], size: [0.8, 0.8]}
- {id: weapons, kind: prop, asset: 'temp:environment/props/LongWep.png', region: [0, 0, 16, 16], at: [4.2, 2.5], size: [0.8, 0.8]}
entrances:
- {id: door_command_center, at: [0, -7.4], size: [1.6, 1], to: 'proposed.loc.compound_1_command_center#environment', arrive: [0, -5.5]}
connects_to:
- '[[Env · command center (former Overseer''s quarters)]]'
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
- '[[compound_1]]'
connected_artifacts: []
connected_factions: []
---
# Environmental scene in compound_1

Physical area only. What happens here lives in events; how it is shown lives in display notes.
