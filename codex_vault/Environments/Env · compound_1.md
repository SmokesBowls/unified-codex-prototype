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
spatial:
  contract: codex.environment_spatial.v1
  status: proposed
  conventions: {units: m, up: +y, north: -z, rotation: 'compass degrees about +y: 0 north (-z), 90 east (+x), 180 south, 270 west', origin: centre of the environment at its reference walking level (y =
      0), numbers: every number is a proposed design value unless an item's 'says' quotes it, surface_at: 'centre of the start edge, on the walking face; the surface runs depth along rotation_y_deg; rise_m
      is the height change along that run', volume_at: centre of the box, entrance_at: bottom centre of the opening; facing_deg is the walking-in direction}
  measurement_basis: {basis_id: pyroclast_10m, basis_status: provisional, source: 'proposed design value (Claude, 2026-12-20); owner accepts or replaces'}
  bounds_m: {width: 128, depth: 128, height: 40}
  construction: terrain_field
  construction_limits: {wall_thickness_m: 0.5, max_walk_slope_deg: 30, max_riser_m: 0.35, min_tread_m: 0.25, joint_tolerance_m: 0.01}
  materials:
    sand: {recipe: desert.arid_flats, fit: exact}
    rock: {recipe: mountain.rocky_ridge, fit: exact}
    stone: {recipe: mountain.rocky_ridge, fit: substitute, note: worked stone for walls and buildings}
  terrain:
    profile: arid_desert
    regions:
    - id: yard
      form: flat
      center: [0, 0]
      radius_m: 34
      height_m: 0
      roughness: 0.05
      surface: sand
      basis: world_fact
      says: from the mound, a hundred feet above the surrounding desert, the compound shows as a distant collection of structures
      evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L520]
    - id: dunes_east
      form: mound
      center: [48, 24]
      radius_m: 16
      height_m: 3
      roughness: 0.3
      surface: sand
      basis: design
    - id: dunes_south
      form: mound
      center: [-30, 48]
      radius_m: 14
      height_m: 2.5
      roughness: 0.3
      surface: sand
      basis: design
    - id: rising_ground_north
      form: mound
      center: [0, -58]
      radius_m: 22
      height_m: 8
      roughness: 0.5
      surface: rock
      note: the prominence itself (about a hundred feet, ~30 m [520]) is Env · rocky prominence, outside this field
      basis: world_fact
      says: terrain that rose gradually away from the compound; the mound emerged from the desert, a rocky prominence
      evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L514, book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L516]
  volumes:
  - id: wall_north
    kind: wall
    surface: stone
    at: [0, 1.5, -30]
    size_m: {width: 60, depth: 1, height: 3}
    basis: design
    note: perimeter walls read the compound's 'boundary' [372]
  - id: wall_west
    kind: wall
    surface: stone
    at: [-30, 1.5, 0]
    size_m: {width: 1, depth: 60, height: 3}
    basis: design
    note: perimeter walls read the compound's 'boundary' [372]
  - id: wall_east
    kind: wall
    surface: stone
    at: [30, 1.5, 0]
    size_m: {width: 1, depth: 60, height: 3}
    basis: design
    note: perimeter walls read the compound's 'boundary' [372]
  - id: wall_south_west
    kind: wall
    surface: stone
    at: [-17, 1.5, 30]
    size_m: {width: 26, depth: 1, height: 3}
    basis: design
    note: perimeter walls read the compound's 'boundary' [372]
  - id: wall_south_east
    kind: wall
    surface: stone
    at: [17, 1.5, 30]
    size_m: {width: 26, depth: 1, height: 3}
    basis: design
    note: perimeter walls read the compound's 'boundary' [372]
  objects:
  - id: command_center_building
    kit_structure: null
    dimensions_m: {width: 16, height: 5, depth: 12}
    anchor: bottom_center
    position_xz: [0, -18]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 5, clearance_m: 2}
    presentation: {type: mesh}
    collision: {shape: box}
    surface: stone
    basis: world_fact
    says: the command group meets in what had been the Overseer's quarters; Mika emerges from the command center through the gathering crowd
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L13, book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L382]
  - id: bunkhouse_west
    kit_structure: null
    dimensions_m: {width: 20, height: 4, depth: 8}
    anchor: bottom_center
    position_xz: [-18, 8]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 5, clearance_m: 2}
    presentation: {type: mesh}
    collision: {shape: box}
    surface: stone
    note: one bunkhouse stands in for the housing; count and size are design
    basis: world_fact
    says: home to five hundred people; 'no empty bunks'
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L368, book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L440]
  - id: obelisk
    kit_structure: obelisk
    dimensions_m: {width: 2, height: 4, depth: 2}
    anchor: bottom_center
    position_xz: [-12, -8]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: brazier
    kit_structure: brazier
    dimensions_m: {width: 1.4, height: 3, depth: 1.4}
    anchor: bottom_center
    position_xz: [10, -8]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: forge_rack
    kit_structure: forge_rack
    dimensions_m: {width: 2, height: 3.2, depth: 1}
    anchor: bottom_center
    position_xz: [18, 4]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.5}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: supply_chest
    kit_structure: supply_chest
    dimensions_m: {width: 0.8, height: 0.8, depth: 0.8}
    anchor: bottom_center
    position_xz: [6, 6]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.2}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
    note: equipment assignments and inventories exist [378, 450]; a chest is the design reading
  - id: weapons
    kit_structure: weapons
    dimensions_m: {width: 0.8, height: 0.8, depth: 0.8}
    anchor: bottom_center
    position_xz: [7.5, 6]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0.2}
    presentation: {type: billboard, axis: y}
    collision: {shape: box}
    basis: design
  - id: reeds
    kit_structure: reeds
    dimensions_m: {width: 1.2, height: 0.8, depth: 0.3}
    anchor: bottom_center
    position_xz: [-10, 15]
    placement: {mode: upright, 'on': yard, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 10, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
  entrances:
  - id: main_gate
    kind: gate
    at: [0, 0, 30]
    facing_deg: 0
    width_m: 8
    height_m: 4
    to: null
    to_note: the open desert outside the compound [368, 372]
    kit_entrance: null
    basis: world_fact
    says: as they approached the boundary, guards recognised their arrival
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L372]
  - id: command_center_door
    kind: door
    at: [0, 0, -12]
    facing_deg: 0
    width_m: 1.6
    height_m: 2.4
    to: proposed.loc.compound_1_command_center#environment
    kit_entrance: door_command_center
    basis: world_fact
    says: Mika emerged from the command center and crossed the gathering crowd
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L382]
  relations:
  - subject: command_center_building
    relation: NTPP
    object: yard
    basis: world_fact
    says: Mika emerged from the command center into the compound's crowd
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L382]
  - subject: rising_ground_north
    relation: near
    object: yard
    basis: world_fact
    says: terrain that rose gradually, away from the compound
    evidence: [book_06_the_ragnarok/030_ummade_army.md@89feff8f1868610ae49c1d76ec90b4f62601542dc5b8ac5dd6d9748f1d59fa40#L514]
  - {subject: main_gate, relation: connected, object: yard, basis: design}
  construction_gaps:
  - {consumer: codex, missing: compiler from this block to the WorldField authored field (regions -> strokes) and placement requests}
  - {consumer: worldfield, missing: 'arid_desert classifies surface by elevation band, so a region''s ''surface'' cannot force its recipe (rock shows where the ground is high, not where it is declared)'}
  - {consumer: trixel, missing: 'placement maths (anchor, ground snap, slope and clearance checks) is the next phase; walls and buildings need a builder or external assets'}
  - {consumer: assets, missing: 'building, bunkhouse and wall assets (external)'}
  - {consumer: codex, missing: the kit's 'pool' (water) has no evidence and no construction lane in arid_desert; it stays kit-only}
---
# Environmental scene in compound_1

Physical area only. What happens here lives in events; how it is shown lives in display notes.
