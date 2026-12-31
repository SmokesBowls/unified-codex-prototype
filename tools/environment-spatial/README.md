# Environment spatial block (`codex.environment_spatial.v1`)

**Codex describes the environment. Trixel constructs it.** The `spatial:` key on an environment record holds
what the construction programs need, so an environment can be built automatically from its record.
The kit fields `extent`, `structures` and `entrances` are unchanged and still drive `python3 -m codex scenes`.

Status (2026-12-21): four records carry a block: Heartpeak, obsidian stairwell (ch036), compound_1 and command
center (ch030). Each record lists what its consumers still lack under `construction_gaps`.

**Construction compiler** (`codex/construct.py`, `python3 -m codex construct`) covers `construction: terrain_field`
(regions of form `flat` at 0 m and `mound`):
- Regions become WorldField authored strokes, which WorldField's own `build_sample_field` builds and validates.
  Every region must come out at its declared height and material, or nothing is written.
- It writes a terrain scene document that declares the field as the scene's ground and as one Trixel lane B slot.
  `tier1/engainos/tools/terrain_scene_truth.py` (EngAIn) then derives its scene truth through the runtime's own
  activation path.
- Objects are handed to Trixel's placement maths (`trixel/placement/placement_v1.py`, trixel3.2d) on that field.
  The report lists support, slope, foundation, clearance and overlap. The scene document carries them as a
  `placements` block; EngAInOS applies it at runtime (signed 8765 `/trixel32d/placement/apply`, DRAFT only, approval
  in scene truth) and GodotSim holds them as static entities with the Codex kit ids, so asset assignments survive.
- Surfaces, volumes and entrances go to Trixel's architectural builders (`trixel/construction/builders_v1.py`) with
  the record's `construction_limits`: oriented solids, door openings cut in enclosure walls, joints, slope / riser /
  tread limits, overlaps, voids and (on terrain) ground support. Any violation fails the compile.
- The built architecture goes into the scene document as an `architecture` block (the builders' request plus one
  entity id per part). EngAInOS applies it at runtime (signed 8765 `/trixel32d/architecture/apply`, DRAFT only,
  approval in scene truth `architecture_sets`): Trixel builds, EngAInOS checks the answer, and GodotSim holds each part
  with its exact solids (`engain.collision_shapes.v1`: oriented boxes, never a radius). Godot builds its colliders from
  those same records. Objects `on` a built surface are placed on the solids GodotSim holds, so architecture applies
  before placements.
- `enclosed` and `open_void` records have no terrain: their scene documents carry no ground and no authored field.

All four records (compound_1, compound_1_command_center, heartpeak, obsidian_stairwell) are built this way, as
`scene.codex_<name>_constructed`; the kit scenes are unchanged.

## Facts and design values

- Every number is a **proposed design value** unless an item's `says` quotes it (e.g. "a hundred feet").
- Each item has `basis: world_fact` or `basis: design`. A `world_fact` states, in `says`, what the chapter says
  about that thing existing, its kind, material or relation. It also cites `evidence`: spans of the record's
  **own chapter**, hash-bound like every Codex evidence reference.
- A record cites one manuscript file only (one chapter at a time).

## Fields and who reads them

| Field | Holds | Consumer and its input |
|---|---|---|
| `measurement_basis` {basis_id, basis_status} | which metric basis | WorldField `measurement_bases.json` (cell size, height scale); Cartographer `solve_terrain_metrics` / `build_metric_layout` (`basis_status` must become `evidence` before production grants) |
| `bounds_m` {width, depth, height} | physical size | Cartographer `physical_width_m`, `physical_depth_m`, `vertical_extent_m` |
| `construction` | `terrain_field`, `enclosed` or `open_void` | picks the lane: WorldField + Trixel lane B for terrain; surfaces and volumes otherwise |
| `terrain` {profile, regions[]} | landform: form (flat, mound, depression, ridge, plateau, chasm), centre, radius, height, roughness, surface | WorldField authored field (`worldfield_authored_sample_field.v1`): the compiler turns regions into add/subtract/smooth strokes (`load_region_contract` in `trixel_world_adapter.py` already reads circle regions with form, elevation bias and roughness, but only for depressions, and writes the matrix directly) |
| `materials` {class: recipe, fit} | surface class → Trixel recipe; `fit` exact, substitute or missing | Trixel `recipes/terrain/*.json` (`cell_recipes`, `recipe_atlas`) |
| `surfaces[]` | walkable built geometry: floor, platform, terrace, stairs, ramp, causeway; start edge, heading, size, rise, steps, support | Trixel pixel_geometry: footprint + `rigid_transform` / `declared_angle_ramp_fold`; `ramp_geometry_v1` for run and angle; GodotSim colliders |
| `volumes[]` | enclosure, wall, void (chasm, starscape) | Trixel (enclosure walls: hinge folds, wraps); Topologist regions; GodotSim keep-out |
| `objects[]` | the placement record: dimensions, anchor, position_xz, placement {mode, on / on_object, rotation, ground_snap, max_slope, clearance}, presentation, collision | placement maths (next phase): Y = H(X,Z) + anchor offset, surface normal, footprint min/max, clearance; `presentation` is visual only (`type`; `fit` uniform (default, keeps the artwork's proportions) or stretch (explicit); `height_m` the drawn height, default the physical height; a Trixel `.obj` kit asset needs `type: mesh` and is described by `describe_asset`), `collision` is physical |
| `objects[].door` | {hinge left/right, swing front/back/both, frame_m, state closed/open} on an object fitted into an entrance: `placement` exactly {mode: fixed, in_opening: <entrance id>, clearance_m: 0}, no position_xz, collision box | GodotSim `tier2/godotsim/doors.py`, through the scene's `doors`. The record describes the door; nothing here runs it. Without `door` the part is fixed (a window) |
| `entrances[]` | opening kind, bottom-centre, facing, width, height, target environment | Topologist MOVELINK; scene exits (`kit_entrance` names the kit exit it matches) |
| `relations[]` | subject, relation, object | Topologist `PGT_ARTIFACT_v0.1`: RCC-8 QSLINK (DC…NTPPI), OLINK (above, below, near…), plus `connected` and `on` |
| `construction_limits` {wall_thickness_m, max_walk_slope_deg, max_riser_m, min_tread_m, joint_tolerance_m} | design limits; required when the block has surfaces or volumes | Trixel builders (`trixel.construction.v1`): enclosure wall thickness; the slope, riser and tread every ramp and stair is checked against; how far apart two joined parts may be |
| `construction_gaps[]` | {consumer, missing} | the owner: what still blocks automatic construction |

The coordinate frame and the meaning of each `at` are in every block's `conventions` key.

## Check

```
python3 tools/environment-spatial/check_spatial.py codex_vault \
  --manuscript-root /home/mytruelove/Downloads/obsidianburdenNov25 \
  --engain-root /home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn \
  --trixel-root /home/mytruelove/Desktop/burdens_of_a_forgotten_past/trixel3.2d
```

Run it from `unified-codex-prototype/`. It is read-only and prints a JSON report; it exits 1 if any block fails.

It checks:
- Every id resolves: surfaces' from and to, `on` and `on_object`, `kit_structure`, `kit_entrance`, entrance targets
  and relation ends.
- Positions are inside the bounds.
- Recipes are real Trixel terrain recipes.
- `basis_id` is in WorldField's `measurement_bases.json` and `profile` is a WorldField terrain profile.
- Every world_fact has `says` and live evidence from one chapter.

Tests: `tests/test_environment_spatial.py`.
