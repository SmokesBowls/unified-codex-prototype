---
id: proposed.loc.book_one_island_coast#environment
category: environment
basis: design
title: Env · Book One island coast
location: Book One island coast
spatial:
  bounds_m: {depth: 240, height: 48, width: 240}
  construction: terrain_field
  construction_gaps:
  - {consumer: worldfield, missing: 'Only flat and mound regions compile; shoreline contour, shallows, caves, crevices, ridges, and forest-density geometry need additional terrain capability.'}
  - consumer: trixel
    evidence: [book_01_book_of_genesis/004_the_convergence.md@421829830d13cf031477540bab03b0b200eb101507a88e8d23510775c13864d5#L34]
    missing: The forest and tree line are established but lack a supported terrain/vegetation placement lane; temporal landing craters, steam, mist, quiet water, and temporary territorial changes also lack a state system.
    says: Giants emerged from the forest and stopped at the tree line.
  - {consumer: trixel, missing: 'No supported dynamic implementation for vrill water patterns, consciousness-shaped sand, accelerated plant spirals, bioluminescence, or harmonic communication.'}
  - {consumer: assets, missing: 'No temp asset is bound; registered temp terrain, vegetation, and water images need an owner-approved visual-binding decision and compatible placement support.'}
  - {consumer: cartographer, missing: 'Shoreline course, shallow-water extent, cave locations, mountain dimensions, forest depth, and actor placements are proposed design questions rather than manuscript measurements.'}
  contract: codex.environment_spatial.v1
  conventions: {axes: y up; north = -z, entrance_at: bottom centre of opening, origin: environment centre at walking level, rotation: 'compass degrees about +y; 0 north, 90 east, 180 south, 270 west', surface_at: centre of start edge on top face, units: metres, volume_at: centre of box}
  entrances:
  - id: beach_arrival
    kind: opening
    at: [0, 3.3333, -2]
    facing_deg: 0
    width_m: 4
    height_m: 3
    to: null
    to_note: 'the open shoreline to the south; no environment record yet'
    kit_entrance: null
    basis: design
    note: Position and size are proposed design values. The text gives a landing on the beaches, not a doorway.
    says: Giants converged on the beaches where the Nephoretti had landed nine days ago.
    evidence: [book_01_book_of_genesis/004_the_convergence.md@421829830d13cf031477540bab03b0b200eb101507a88e8d23510775c13864d5#L32]
  materials:
    rock: {fit: exact, recipe: mountain.rocky_ridge}
    sand: {fit: exact, recipe: beach.tidal_flats}
  measurement_basis: {basis_id: pyroclast_10m, basis_status: provisional}
  status: proposed
  terrain:
    profile: coastal_beach
    regions:
    - basis: design
      center: [0, -38]
      evidence: [book_01_book_of_genesis/004_the_convergence.md@421829830d13cf031477540bab03b0b200eb101507a88e8d23510775c13864d5#L8]
      form: mound
      height_m: 10
      id: central_mountain
      note: Footprint, elevation, and roughness are proposed design values.
      radius_m: 54
      roughness: 0.55
      says: A mountain rises from the beaches toward the island's center.
      surface: rock
status: proposed
---
