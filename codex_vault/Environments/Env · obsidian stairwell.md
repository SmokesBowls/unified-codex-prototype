---
id: proposed.loc.obsidian_stairwell#environment
category: environment
title: Env · obsidian stairwell
location: '[[obsidian stairwell]]'
extent: [10, 20]
structures:
- {id: ground, kind: ground, asset: 'temp:environment/terrain/6bc3034e-4d79-4446-8e60-25d98846c9a8.png', region: [16, 208, 16, 16], at: [0, 0], size: [10, 20], tile: 1.5}
- {id: stair_wall_north, kind: wall, asset: 'temp:environment/structures/stone-wall.png', at: [0, -9.5], size: [10, 1.8]}
- {id: chroniton_light_west, kind: prop, asset: 'temp:environment/props/Light.png', region: [0, 0, 16, 16], at: [-3, -4], size: [0.8, 0.8], solid: false}
- {id: chroniton_light_east, kind: prop, asset: 'temp:environment/props/Light.png', region: [0, 0, 16, 16], at: [3, 2], size: [0.8, 0.8], solid: false}
entrances:
- {id: fold_return, at: [0, 9], size: [1.6, 1], to: 'proposed.loc.heartpeak#environment', arrive: [0, 7]}
layout_status: placeholder
layout_note: 'PLACEHOLDER layout (2026-12-15, Claude, to get ch036 playable): sizes, positions and every asset are stand-ins from the temporary pack, not design. Replace freely.'
connects_to:
- '[[Env · Heartpeak]]'
asset_scene: null
asset_scene_basis: design
basis: design
canon_status: design_decision
record_origin: ch036-downloads-reading
tags:
- codex/environment
segmentation_note: 'One environmental scene for this location. Layout (extent, structures, entrances) is a design decision; the current one is a PLACEHOLDER (see layout_note).'
codex_generated: false
connected_characters: []
connected_locations:
- '[[obsidian stairwell]]'
connected_artifacts: []
connected_factions: []
spatial:
  contract: codex.environment_spatial.v1
  status: proposed
  conventions: {units: m, up: +y, north: -z, rotation: 'compass degrees about +y: 0 north (-z), 90 east (+x), 180 south, 270 west', origin: centre of the environment at its reference walking level (y =
      0), numbers: every number is a proposed design value unless an item's 'says' quotes it, surface_at: 'centre of the start edge, on the walking face; the surface runs depth along rotation_y_deg; rise_m
      is the height change along that run', volume_at: centre of the box, entrance_at: bottom centre of the opening; facing_deg is the walking-in direction}
  measurement_basis: {basis_id: worldfield_fixture_4m, basis_status: provisional, source: 'proposed design value (Claude, 2026-12-20); owner accepts or replaces'}
  bounds_m: {width: 50, depth: 60, height: 40}
  construction: open_void
  construction_limits: {wall_thickness_m: 0.5, max_walk_slope_deg: 30, max_riser_m: 0.35, min_tread_m: 0.25, joint_tolerance_m: 0.01}
  materials:
    obsidian: {recipe: cave.dark_descent, fit: substitute, note: 'the text wants smooth obsidian, later polished black stone veined with pulsing chroniton light [88, 136]'}
  surfaces:
  - id: arrival_landing
    kind: platform
    surface: obsidian
    at: [0, 0, 25]
    rotation_y_deg: 0
    size_m: {width: 6, depth: 4, thickness: 1}
    support: floating
    basis: world_fact
    says: they stood upon an obsidian stairwell descending into infinite darkness
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L86]
  - id: flight_upper
    kind: stairs
    surface: obsidian
    at: [0, 0, 21]
    rotation_y_deg: 0
    size_m: {width: 3, depth: 18, thickness: 0.6}
    support: floating
    rise_m: -9
    steps: 30
    from: arrival_landing
    to: turn_landing
    basis: world_fact
    says: they descended; the stairs were impossibly smooth, cold beneath their boots, each step echoing into the abyss
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L88]
  - id: turn_landing
    kind: platform
    surface: obsidian
    at: [0, -9, 3]
    rotation_y_deg: 0
    size_m: {width: 6, depth: 6, thickness: 1}
    support: floating
    basis: world_fact
    says: Geralt shoves Jorik onto a solidified step-platform
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L100]
  - id: flight_lower
    kind: stairs
    surface: obsidian
    at: [-3, -9, 0]
    rotation_y_deg: 270
    size_m: {width: 3, depth: 14, thickness: 0.6}
    support: floating
    rise_m: -7
    steps: 23
    from: turn_landing
    to: lower_landing
    note: the turn is the 'twist'; its direction and length are design
    basis: world_fact
    says: 'the stairs twisted, branched, reformed: not carved, but willed into being'
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L90]
  - id: branch_flight
    kind: stairs
    surface: obsidian
    at: [3, -9, 0]
    rotation_y_deg: 90
    size_m: {width: 2, depth: 9, thickness: 0.6}
    support: floating
    rise_m: -4.5
    steps: 15
    from: turn_landing
    to: null
    note: a branch that leads nowhere; length is design
    basis: world_fact
    says: the stairs twisted, branched, reformed
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L90]
  - id: lower_landing
    kind: platform
    surface: obsidian
    at: [-17, -16, 0]
    rotation_y_deg: 270
    size_m: {width: 6, depth: 6, thickness: 1}
    support: floating
    basis: world_fact
    says: obsidian smoothed into polished black stone, veined with faint, pulsing chroniton light; an archway materialised ahead
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L136]
  volumes:
  - id: starscape
    kind: void
    at: [0, -10, 0]
    size_m: {width: 50, depth: 60, height: 40}
    basis: world_fact
    says: infinite darkness; around them the Akashic Records unfold as living starscapes
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L86, book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L88]
  objects:
  - id: chroniton_light_west
    kit_structure: chroniton_light_west
    dimensions_m: {width: 0.8, height: 0.8, depth: 0.8}
    anchor: bottom_center
    position_xz: [-20, -2.5]
    placement: {mode: fixed, 'on': lower_landing, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 5, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
    note: 'kit stand-in: the chapter''s light is in the stone''s veins [136], not in lamps'
  - id: chroniton_light_east
    kit_structure: chroniton_light_east
    dimensions_m: {width: 0.8, height: 0.8, depth: 0.8}
    anchor: bottom_center
    position_xz: [-20, 2.5]
    placement: {mode: fixed, 'on': lower_landing, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 5, clearance_m: 0}
    presentation: {type: billboard, axis: y}
    collision: {shape: none}
    basis: design
    note: 'kit stand-in: the chapter''s light is in the stone''s veins [136], not in lamps'
  entrances:
  - id: echo_tower_archway
    kind: archway
    at: [-23, -16, 0]
    facing_deg: 270
    width_m: 3
    height_m: 4.5
    to: null
    to_note: 'the Echo Tower''s entrance hall: torchlight on rough-hewn stone [136, 138]; no environment record yet'
    kit_entrance: null
    basis: world_fact
    says: 'an archway framing a shadowed corridor; the stairs lead towards it: the entrance hall of the Echo Tower'
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L136, book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L138]
  - id: fold_return
    kind: fold
    at: [0, 0, 25]
    facing_deg: 180
    width_m: 1.6
    height_m: 2.5
    to: proposed.loc.heartpeak#environment
    kit_entrance: fold_return
    basis: design
    note: the chapter gives no way back (the spire's resonance fades like a closing door [86]); the return fold is a game decision
  relations:
  - subject: arrival_landing
    relation: above
    object: lower_landing
    basis: world_fact
    says: a stairwell descending; the way down
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L86, book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L138]
  - subject: lower_landing
    relation: connected
    object: echo_tower_archway
    basis: world_fact
    says: the stairs solidified, leading towards the archway
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L138]
  - subject: flight_upper
    relation: NTPP
    object: starscape
    basis: world_fact
    says: around them the Akashic Records unfolded
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L88]
  construction_gaps:
  - {consumer: codex, missing: compiler from this block to Topologist / Cartographer / Trixel inputs}
  - {consumer: trixel, missing: 'no stairs builder: ramp_geometry_v1 solves a run and angle for a smooth ramp, lane A steps a heightfield; neither builds a floating flight of steps'}
  - {consumer: trixel, missing: obsidian / chroniton-veined stone recipe (substitute named in materials)}
  - {consumer: assets, missing: 'starscape backdrop for the void (presentation, external asset)'}
  - {consumer: godotsim, missing: floating surfaces need their own colliders; ground_field is one heightfield}
---
# Environmental scene in obsidian stairwell

Physical area only. What the chapter describes (line numbers in brackets):
- smooth, cold obsidian stairs descending into darkness, echoing [86, 88]
- surrounded by Akashic starscapes: constellations, nebulae, phantom waves [88]
- the stairs branch and reform [90]
- later: polished black stone veined with chroniton light, ending in an archway to the Echo Tower's torch-lit entrance hall [136, 138]
