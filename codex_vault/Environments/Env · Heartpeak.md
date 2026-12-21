---
id: proposed.loc.heartpeak#environment
category: environment
title: Env · Heartpeak
location: '[[Heartpeak]]'
extent: [20, 16]
structures:
- {id: ground, kind: ground, asset: 'temp:environment/terrain/6bc3034e-4d79-4446-8e60-25d98846c9a8.png', region: [16, 64, 16, 16], at: [0, 0], size: [20, 16], tile: 1.5}
- {id: cavern_wall_north, kind: wall, asset: 'temp:environment/structures/stone-wall.png', at: [0, -7.5], size: [20, 1.8]}
- {id: heartpeak_spire, kind: prop, asset: 'temp:environment/structures/centerpiece.png', region: [125, 0, 101, 241], at: [0, -3], size: [2.2, 5]}
- {id: glacial_arch, kind: prop, asset: 'temp:environment/structures/pillars.png', region: [365, 0, 73, 187], at: [-7, 6.5], size: [1.6, 4]}
entrances:
- {id: spire_fold, at: [0, -1], size: [1.6, 1], to: 'proposed.loc.obsidian_stairwell#environment', arrive: [0, 2]}
layout_status: placeholder
layout_note: 'PLACEHOLDER layout (2026-12-15, Claude, to get ch036 playable): sizes, positions and every asset are stand-ins from the temporary pack, not design. Replace freely.'
connects_to:
- '[[Env · obsidian stairwell]]'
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
- '[[Heartpeak]]'
connected_artifacts: []
connected_factions: []
spatial:
  contract: codex.environment_spatial.v1
  status: proposed
  conventions: {units: m, up: +y, north: -z, rotation: 'compass degrees about +y: 0 north (-z), 90 east (+x), 180 south, 270 west', origin: centre of the environment at its reference walking level (y =
      0), numbers: every number is a proposed design value unless an item's 'says' quotes it, surface_at: 'centre of the start edge, on the walking face; the surface runs depth along rotation_y_deg; rise_m
      is the height change along that run', volume_at: centre of the box, entrance_at: bottom centre of the opening; facing_deg is the walking-in direction}
  measurement_basis: {basis_id: worldfield_fixture_4m, basis_status: provisional, source: 'proposed design value (Claude, 2026-12-20); owner accepts or replaces'}
  bounds_m: {width: 60, depth: 90, height: 60}
  construction: enclosed
  construction_limits: {wall_thickness_m: 0.5, max_walk_slope_deg: 30, max_riser_m: 0.35, min_tread_m: 0.25, joint_tolerance_m: 0.01}
  materials:
    ice: {recipe: tundra.frozen_plain, fit: substitute, note: 'frozen-ground texture; the text wants glacial and transparent ice [76, 78]'}
    metal: {recipe: cave.dark_descent, fit: substitute, note: 'dark rock texture standing in for dark Annunaki metal [78]'}
  surfaces:
  - id: arch_landing
    kind: platform
    surface: ice
    at: [0, 0, 42]
    rotation_y_deg: 0
    size_m: {width: 12, depth: 6, thickness: 2}
    support: ground
    basis: design
    note: standing room at the causeway's edge, where Althurion stops [78]
  - id: causeway
    kind: causeway
    surface: ice
    at: [0, 0, 36]
    rotation_y_deg: 0
    size_m: {width: 2.5, depth: 40, thickness: 1}
    support: span
    rise_m: -20
    from: arch_landing
    to: cavern_floor
    basis: world_fact
    says: a narrow causeway of pure, transparent ice spanning a fathomless chasm
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78]
  - id: cavern_floor
    kind: floor
    surface: ice
    at: [0, -20, -4]
    rotation_y_deg: 0
    size_m: {width: 50, depth: 40, thickness: 3}
    support: ground
    basis: world_fact
    says: the apex is embedded in the icy floor of the Heartpeak cavern
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L80]
  volumes:
  - id: cavern
    kind: enclosure
    surface: ice
    at: [0, -10, 0]
    size_m: {width: 60, depth: 90, height: 60}
    note: wall and ceiling material is design; only the floor is stated as icy
    basis: world_fact
    says: the Heartpeak cavern
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L80]
  - id: chasm
    kind: void
    at: [0, -45, 16]
    size_m: {width: 40, depth: 40, height: 48}
    basis: world_fact
    says: a fathomless chasm under the causeway; the spire's apex lies far below
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78]
  - id: glacial_arch
    kind: wall
    surface: ice
    at: [0, 7, 40.5]
    size_m: {width: 10, depth: 3, height: 14}
    note: the archway is built as a wall with glacial_archway cut through it (8 x 12 m), so it can be walked through; it stands on arch_landing's south edge
    basis: world_fact
    says: a towering archway carved from glacial ice
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L76]
  objects:
  - id: heartpeak_spire
    kit_structure: heartpeak_spire
    dimensions_m: {width: 3, height: 1.5, depth: 3}
    anchor: bottom_center
    position_xz: [0, -24]
    placement: {mode: embedded, 'on': cavern_floor, rotation_y_deg: 0, ground_snap: true, max_slope_deg: 15, clearance_m: 2}
    presentation: {type: mesh}
    collision: {shape: cylinder}
    surface: metal
    note: only the apex shows; the rest of the spike runs down into the mountain's core (not built)
    basis: world_fact
    says: the apex of the Needle Spire, a colossal spike of dark Annunaki metal, embedded in the icy floor; Geralt kneels before it and lays his palms on it
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78, book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L80]
  entrances:
  - id: glacial_archway
    kind: archway
    at: [0, 0, 42]
    facing_deg: 0
    width_m: 8
    height_m: 12
    to: null
    to_note: 'the Giants'' cloud plaza in the Aetherhold [72, 74, 76]: no environment record yet'
    kit_entrance: null
    basis: world_fact
    says: 'Althurion leads them towards a towering archway carved from glacial ice: ''The Heartpeak awaits.'''
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L76]
  - id: spire_fold
    kind: fold
    at: [0, -20, -21]
    facing_deg: 0
    width_m: 1.6
    height_m: 2.5
    to: proposed.loc.obsidian_stairwell#environment
    kit_entrance: spire_fold
    basis: world_fact
    says: 'the air folds: one heartbeat they stand before the Heartpeak spire, the next upon an obsidian stairwell'
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L86]
  relations:
  - subject: causeway
    relation: above
    object: chasm
    basis: world_fact
    says: the causeway spans the chasm
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78]
  - subject: heartpeak_spire
    relation: below
    object: causeway
    basis: world_fact
    says: far below, embedded in the mountain's core, pulsed the apex
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78]
  - subject: heartpeak_spire
    relation: PO
    object: cavern_floor
    basis: world_fact
    says: embedded in the icy floor
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L80]
  - subject: causeway
    relation: connected
    object: cavern_floor
    basis: world_fact
    says: he steps onto the ice bridge to reach the apex, and afterwards turns back towards the causeway
    evidence: [book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L78, book_06_the_ragnarok/036_highland_giants.md@b6a73f83204c0984f8b9ec0eff466477aef296d425cc01adafc4478033c8c634#L84]
  - {subject: glacial_archway, relation: connected, object: arch_landing, basis: design, note: the arch opens onto the causeway's edge}
  construction_gaps:
  - {consumer: codex, missing: compiler from this block to WorldField / Topologist / Cartographer / Trixel inputs}
  - {consumer: trixel, missing: 'no builder for a span surface (causeway) or an enclosure (cavern walls, ceiling); pixel_geometry has the primitives (footprint, rigid_transform, declared_angle_ramp_fold,
      cylindrical_closed_wrap) but nothing turns a surface or volume into a footprint request'}
  - {consumer: trixel, missing: recipes for glacial/transparent ice and dark Annunaki metal (substitutes named in materials)}
  - {consumer: godotsim, missing: ground_field is one heightfield per scene; a causeway over a void needs surface colliders}
  - {consumer: worldfield, missing: 'no ice/glacial profile (not needed while the cavern is built as surfaces, not terrain)'}
---
# Environmental scene in Heartpeak

Physical area only. What the chapter describes (line numbers in brackets):
- glacial-ice archway in; transparent ice causeway over a fathomless chasm [76, 78]
- icy cavern floor with the spire's dark metal apex embedded in it [80]
- after configuration the spire glows with a deep, contained inner light [84]
- the way on is the spire's fold to the obsidian stairwell [86]
