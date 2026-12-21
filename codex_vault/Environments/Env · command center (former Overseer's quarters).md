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
spatial:
  contract: codex.environment_spatial.v1
  status: proposed
  conventions: {units: m, up: +y, north: -z, rotation: 'compass degrees about +y: 0 north (-z), 90 east (+x), 180 south, 270 west', origin: centre of the environment at its reference walking level (y =
      0), numbers: every number is a proposed design value unless an item's 'says' quotes it, surface_at: 'centre of the start edge, on the walking face; the surface runs depth along rotation_y_deg; rise_m
      is the height change along that run', volume_at: centre of the box, entrance_at: bottom centre of the opening; facing_deg is the walking-in direction}
  measurement_basis: {basis_id: worldfield_fixture_4m, basis_status: provisional, source: 'proposed design value (Claude, 2026-12-20); owner accepts or replaces'}
  bounds_m: {width: 16, depth: 12, height: 5}
  construction: enclosed
  construction_limits: {wall_thickness_m: 0.5, max_walk_slope_deg: 30, max_riser_m: 0.35, min_tread_m: 0.25, joint_tolerance_m: 0.01}
  materials:
    stone: {recipe: mountain.rocky_ridge, fit: substitute, note: worked stone floor and walls}
  surfaces:
  - id: floor
    kind: floor
    surface: stone
    at: [0, 0, 6]
    rotation_y_deg: 0
    size_m: {width: 16, depth: 12, thickness: 0.3}
    support: ground
    basis: design
  volumes:
  - id: room
    kind: enclosure
    surface: stone
    at: [0, 2, 0]
    size_m: {width: 16, depth: 12, height: 4}
    note: the size is design, chosen to hold about thirty people round the map table
    basis: world_fact
    says: 'what had been the Overseer''s quarters, now a coordination center; it holds the command group: Mika, Oreck and twenty-five squad leaders'
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13, book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L672]
  objects:
  - id: map_table
    kit_structure: null
    dimensions_m: {width: 4, height: 1, depth: 2}
    anchor: bottom_center
    position_xz: [0, -1]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 2, clearance_m: 1.2}
    presentation: {type: mesh}
    collision: {shape: box}
    basis: world_fact
    says: maps salvaged from Anunnaki facilities spread across a table
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13]
  - id: salvaged_maps
    kit_structure: salvaged_maps
    dimensions_m: {width: 0.7, height: 0.05, depth: 0.7}
    anchor: bottom_center
    position_xz: [-0.8, -1]
    placement: {mode: fixed, 'on': null, rotation_y_deg: 0, ground_snap: false, max_slope_deg: 10, clearance_m: 0, on_object: map_table}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: world_fact
    says: maps spread across the table; Geralt gestures toward the maps
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13, book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L674]
  - id: compound_logs
    kit_structure: compound_logs
    dimensions_m: {width: 0.7, height: 0.7, depth: 0.7}
    anchor: bottom_center
    position_xz: [0.8, -1]
    placement: {mode: fixed, 'on': null, rotation_y_deg: 0, ground_snap: false, max_slope_deg: 10, clearance_m: 0, on_object: map_table}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
    note: compound logs exist [450]; keeping them on the table is design
  - id: coordination_crystal
    kit_structure: coordination_crystal
    dimensions_m: {width: 1.6, height: 3.4, depth: 0.6}
    anchor: bottom_center
    position_xz: [0, -4]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: pillar_nw
    kit_structure: pillar_nw
    dimensions_m: {width: 1.2, height: 3.2, depth: 1.2}
    anchor: bottom_center
    position_xz: [-6.8, -4.8]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: pillar_ne
    kit_structure: pillar_ne
    dimensions_m: {width: 1.2, height: 3.2, depth: 1.2}
    anchor: bottom_center
    position_xz: [6.8, -4.8]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: exit_arch
    kit_structure: exit_arch
    dimensions_m: {width: 1.6, height: 4, depth: 0.5}
    anchor: bottom_center
    position_xz: [0, 5.2]
    placement: {mode: fixed, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    note: marks the doorway cut in the south wall (door_compound_yard); no collider, so the doorway stays open
    basis: design
  - id: lamp
    kit_structure: lamp
    dimensions_m: {width: 0.6, height: 0.6, depth: 0.6}
    anchor: bottom_center
    position_xz: [-4.5, 1]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
  - id: rations
    kit_structure: rations
    dimensions_m: {width: 0.6, height: 0.6, depth: 0.6}
    anchor: bottom_center
    position_xz: [4.5, 1.5]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
  - id: planter
    kit_structure: planter
    dimensions_m: {width: 0.9, height: 0.9, depth: 0.9}
    anchor: bottom_center
    position_xz: [-6, 3]
    placement: {mode: upright, 'on': floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.2}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  entrances:
  - id: door_compound_yard
    kind: door
    at: [0, 0, 6]
    facing_deg: 180
    width_m: 1.6
    height_m: 2.4
    to: proposed.loc.compound_1#environment
    kit_entrance: door_compound_yard
    basis: world_fact
    says: Mika emerged from the command center into the compound
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L382]
  relations:
  - subject: salvaged_maps
    relation: 'on'
    object: map_table
    basis: world_fact
    says: maps spread across the table
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13]
  - subject: map_table
    relation: NTPP
    object: room
    basis: world_fact
    says: the planning session in the Overseer's former quarters, round the maps on the table
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13]
  construction_gaps:
  - {consumer: codex, missing: compiler from this block to Cartographer / Trixel inputs}
  - {consumer: trixel, missing: no room (enclosure) builder; stacking (an object on an object) is not in the placement maths yet}
  - {consumer: assets, missing: 'table, maps, crystal and furniture assets (external)'}
---
# Environmental scene in command center (former Overseer's quarters)

Physical area only. What happens here lives in events; how it is shown lives in display notes.
