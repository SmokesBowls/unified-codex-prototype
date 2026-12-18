"""Write the Ob-Scene Sheetsmith layouts into the Codex vault.

Sources: Ob-Scene Profile Contract v1.0 (structure, field semantics), the Task 4 consolidated registry B (authoritative
element ids), and the v1.2 consistency corrections (Part 1 of "Task 4 — v1.1 consistency correction"): canonical
ids and aliases (§1.2), additive elements (§1.3), blood loss as a rate (§1.5), conditional Void/Vrill (§1.6),
element extraction overrides (§1.7), visibility defaults (§1.8); plus Task 4 A.1 decisions (env.radiation adopted as
conditional, companions as separate profiles, forms as profile refs) and A.2.3 (qualitative-only values).

Rules every layout follows:
- Sheetsmith structure only: no functions, triggers (rests), modifiers or derived formulas. The engine computes every
  effective, available, derived and runtime value and writes it into the note (contract §1.1, §10, §22.3).
- A note stores values under section headings and table row labels, so each value-holding heading or fixed row label
  is the canonical element id (immutable, §18). Aliases are never rows; they live on Element notes.
- Table column keys are contract field names (A.2.1/A.2.2), so a table reads straight to the §24 JSON shape.
- Profile main page = §1.8 player_visible families; the tabs = detail_expanded families; provenance stays in
  secondary columns and the Sources tab for authoring (hidden from players by the engine's projection).
Usage: python3 tools/sheetsmith/build_layouts.py [vault dir]   (default: this repo's codex_vault)
"""
import json
import os
import sys

DASH = "—"  # first level of every enum column: unset / inherit
VAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "codex_vault")


def pos(col, row, width, height):
    return {"col": col, "row": row, "width": width, "height": height}


def num(key, **kw):
    return {"key": key, "type": "number", **kw}


def text(key, secondary=False):
    return {"key": key, **({"secondary": True} if secondary else {})}


def toggle(key):
    return {"key": key, "type": "toggle"}


def enum(key, values):
    return {"key": key, "type": "level", "levels": [DASH, *values], "input": "select"}


PROV = text("provenance", secondary=True)
QUAL = text("qualitative_capability")  # A.2.3: capability without magnitude; numeric fields stay empty


def table(cid, label, at, columns, rows=(), header="element", open_rows=False):
    t = {"id": cid, "type": "table", "label": label, "rowHeader": header, "columns": columns, "position": at}
    if rows:
        t["rows"] = [{"label": r} for r in rows]
    if open_rows or not rows:
        t["openRows"] = True
    return t


def tabs(cid, label, at, pages):
    """pages: [(tab id, tab label, [children])]; tabs share the tab-set's frame."""
    return {"id": cid, "type": "tab-set", "label": label, "hideLabel": True, "position": at,
            "children": [{"id": i, "type": "group", "label": l, "position": pos(1, 1, at["width"], at["height"]),
                          "children": c} for i, l, c in pages]}


def rich(cid, label, at):
    return {"id": cid, "type": "rich-text", "label": label, "position": at}


def passport(fields, at):
    return {"id": "identity", "type": "passport", "label": "Identity", "hideLabel": True, "position": at,
            "fields": [{"key": k, "name": n} for k, n in fields]
            + [{"key": "schema_version", "name": "Schema"}, {"key": "aliases", "name": "Aliases", "list": True}]}


def provenance_table(at):  # contract §21.1, one row per provenance field
    return table("provenance", "Provenance", at, [text("value")], header="field", rows=[
        "source_document", "chapter_range", "evidence_class", "confidence", "extracted_date", "extractor",
        "supersedes", "notes"])


def layout(name, components):
    return {"name": name, "columns": 12, "functions": [], "triggers": [], "modifiers": [], "modifierGroups": [],
            "components": components}


ATTRS = ["attr.str", "attr.agi", "attr.con", "attr.per", "attr.int", "attr.wil", "attr.end"]  # attr.end conditional
# hp/stamina universal; void/vrill conditional (v1.2 §1.6); blood_volume/barrier conditional. A blank pool = absent.
RESOURCES = ["resource.hp", "resource.stamina", "resource.void", "resource.vrill", "resource.blood_volume",
             "resource.barrier"]
SHORT = {"resource.hp": "HP", "resource.stamina": "Stamina", "resource.void": "Void", "resource.vrill": "Vrill",
         "resource.blood_volume": "Blood", "resource.barrier": "Barrier"}
DERIVED = ["derived.vitality", "derived.effective_weight", "derived.encumbrance", "derived.total_armor",
           "derived.total_barrier", "derived.total_resistance", "derived.effective_stamina_recovery",
           "derived.effective_void_recovery", "derived.effective_vrill_recovery",
           "phys.mass", "phys.volume"]  # v1.2 §1.3: derived attributes in the phys namespace
# Harm/survival states first (§1.8). consciousness, exhaustion (alias state.fatigue) and pain_shock are tracks.
# state.blood_loss.current is a rate (v1.2 §1.5); the cumulative deficit is resource.blood_volume.current.
STATES = ["state.pain", "state.body_temperature", "state.hypoxia", "state.wetness", "state.blood_loss",
          "state.wound_severity", "state.stress", "state.panic", "state.fear", "state.focus", "state.coma",
          "state.dizziness", "state.hunger", "state.thirst", "state.caloric_balance", "state.neural_heat",
          "state.temporal_integrity", "state.anchor_strain", "state.corruption", "state.elemental_saturation",
          "state.memory_integrity", "state.perceptual_state", "state.consciousness_persistence",
          "state.consciousness_integration", "state.distributed_consciousness"]
CONDS = ["cond.bleeding", "cond.infection", "cond.necrosis", "cond.fever", "cond.swelling", "cond.hypothermia",
         "cond.hyperthermia", "cond.atmospheric_toxicity", "cond.magical_backlash", "cond.resonance_misalignment",
         "cond.temporal_displacement", "cond.dimensional_instability", "cond.structural_stress",
         "cond.structural_fracture", "cond.morale_shift"]
COND_CATEGORIES = ["physiological", "pathological", "environmental", "magical", "temporal", "structural",
                   "behavioral"]
# Registry B: hunger, thirst and caloric balance are state.* (contract §13 listed them as phys.*).
PHYS = ["phys.tissue_layers", "phys.motor_nerve_integrity", "phys.sensory_nerve_integrity",
        "phys.artery_rupture_risk", "phys.metabolic_rate"]
TRAITS = ["trait.oxygen_dependency", "trait.gravity_adaptation", "trait.atmospheric_compatibility",
          "trait.biome_compatibility", "trait.thermal_tolerance", "trait.pressure_tolerance",
          "trait.damage_channel_vulnerability", "trait.damage_channel_resistance", "trait.essence_affinity",
          "trait.essence_resistance", "trait.source_compatibility", "trait.bloodline_compatibility",
          "trait.mutation_susceptibility", "trait.psychic_sensitivity"]
ENV = ["env.time", "env.terrain_type", "env.climate", "env.weather", "env.temperature", "env.wind_direction",
       "env.wind_intensity", "env.pressure", "env.oxygen_availability", "env.atmospheric_toxicity", "env.radiation",
       "env.gravity_magnitude", "env.gravity_vector", "env.depth", "env.water_depth", "env.water_pressure",
       "env.fluid_flow", "env.friction", "env.traction", "env.terrain_stability", "env.vegetation_growth",
       "env.erosion"]
# rel.occupation_behavior and rel.collective_resistance are behavioral processes (v1.2 §1.1), not relationships.
REL_TYPES = ["rel.allegiance", "rel.faction_standing", "rel.authority_standing", "rel.command_capacity",
             "rel.intent_binding", "rel.anchor_connection", "rel.source_compatibility",
             "rel.resonance_compatibility", "rel.network_integrity", "rel.companion_bond", "rel.collective_morale",
             "rel.formation_cohesion", "rel.collective_synchronization", "rel.distributed_recognition"]
EFFECT_TYPES = ["effect.buff", "effect.debuff", "effect.persistent_wound"]
FORM_KINDS = ["form.alternate", "form.transformation", "form.corruption_state", "form.elemental_manifestation",
              "form.mechanical_conversion"]
MATERIAL = ["material.hardness", "material.elasticity", "material.density", "material.permeability",
            "material.flammability", "material.electrical_conductivity", "material.thermal_conductivity",
            "material.phase_state", "material.resonance_frequency", "material.resonance_amplitude",
            "material.structural_integrity", "material.structural_stress", "material.structural_strain"]
EQUIP = ["equip.armor", "equip.barrier_bonus", "equip.resistances", "equip.durability", "equip.degradation_rate"]
# struct.fracture is a threshold/event, declared on its Element note, not stored on an object.
STRUCT = ["struct.integrity", "struct.stress", "struct.strain", "struct.network_integrity", "struct.dependency"]
STACKING = ["add", "multiply", "max", "replace", "unique"]  # Task 4 E.2


def effects_table(at, label):  # contract §6 temporary modifiers; A.2.2 stacking/duration/source
    return table("effect", label, at, [enum("type", EFFECT_TYPES), text("target_id"), enum("stacking", STACKING),
                                       num("amount"), num("priority"), text("duration"), text("source"), PROV],
                 header="effect")


def env_table(at, scene_column):
    cols = [text("value"), text("units"), QUAL] + ([text("scene")] if scene_column else []) + [PROV]
    return table("env", "Environment", at, cols, rows=ENV, open_rows=True)


def profile():
    pools = [{"id": "resource_" + r.split(".")[1], "type": "pool", "label": r, "short": SHORT[r],
              "maxSource": "character", "position": pos(7 + 3 * (i % 2), 1 + i // 2, 3, 1)}
             for i, r in enumerate(RESOURCES)]
    return layout("Ob-Scene Profile", [
        # player_visible (v1.2 §1.8)
        passport([("entity_id", "Id"), ("species", "Species"), ("active_form_id", "Form"), ("level", "Level"),
                  ("progression_stage", "Stage")], pos(1, 1, 6, 2)),
        *pools,
        {"id": "state_consciousness", "type": "track", "label": "state.consciousness", "sense": "harm",
         "levels": ["alert", "impaired", "unconscious", "coma"], "position": pos(1, 3, 2, 1)},
        {"id": "state_exhaustion", "type": "track", "label": "state.exhaustion", "sense": "harm",
         "levels": ["none", "tier 1", "tier 2", "tier 3", "tier 4", "tier 5", "tier 6"], "position": pos(3, 3, 2, 1)},
        {"id": "state_pain_shock", "type": "track", "label": "state.pain_shock", "sense": "harm", "count": 1,
         "position": pos(5, 3, 2, 1)},
        table("state", "States", pos(1, 4, 12, 6),
              [num("current"), num("max"), text("stage"), text("threshold_warning"), QUAL, text("source"),
               text("onset"), text("duration"), text("modifiers", True), PROV], rows=STATES, open_rows=True),
        table("cond", "Conditions", pos(1, 10, 12, 5),
              [enum("category", COND_CATEGORIES), toggle("active"), text("severity"), text("source"),
               text("duration"), text("modifiers", True), PROV], rows=CONDS, open_rows=True),
        table("derived", "Derived", pos(1, 15, 6, 5),  # shown only when fresh: the engine sets stale
              [num("cached_value"), toggle("stale"), text("dependency_version"), PROV], rows=DERIVED),
        env_table(pos(7, 15, 6, 5), scene_column=True),
        # detail_expanded families
        tabs("details", "Details", pos(1, 20, 12, 8), [
            ("tab_attributes", "Attributes and resources", [
                table("attr", "Attributes", pos(1, 1, 6, 8),
                      [num("base"), num("effective"), num("max_capacity"), num("current"), QUAL, PROV], rows=ATTRS),
                table("resource", "Resource accounting", pos(7, 1, 6, 8),
                      [num("base_capacity"), num("reserved"), num("available"), num("expenditure_rate"),
                       num("recovery_rate"), QUAL, PROV], rows=RESOURCES),
            ]),
            ("tab_effects", "Active modifiers", [effects_table(pos(1, 1, 12, 8), "Effects")]),
            ("tab_body", "Physiology and traits", [
                table("phys", "Physiology", pos(1, 1, 6, 8), [text("value"), text("stage"), QUAL, PROV], rows=PHYS),
                table("trait", "Traits", pos(7, 1, 6, 8), [text("trait_value"), text("constraints"), QUAL, PROV],
                      rows=TRAITS, open_rows=True),
            ]),
            ("tab_equipment", "Gear", [
                table("equip", "Equipment", pos(1, 1, 12, 8), [num("qty", min=0), toggle("worn"), text("item_ref"),
                                                               num("durability"), PROV], header="item"),
            ]),
            ("tab_relationships", "Links", [
                # companions are separate profiles linked by rel.companion_bond (Task 4 A.1)
                table("rel", "Relationships", pos(1, 1, 12, 8),
                      [enum("type", REL_TYPES), text("target_id"), num("strength"), text("state"), PROV],
                      header="relation"),
            ]),
            ("tab_progression", "Progression and initialization", [
                table("prog", "Progression", pos(1, 1, 6, 8),
                      [enum("state", ["innate", "learned", "unlocked", "evolving"]), text("achieved_at"),
                       text("chapter"), PROV]),
                table("init", "Initialization", pos(7, 1, 6, 8),
                      [num("initial_base"), num("initial_max_capacity"), num("initial_current"),
                       num("initial_reserved"), text("initialization_source"), text("allowed_range"),
                       text("chapter_override")]),
            ]),
            ("tab_forms", "Alternate forms", [
                # forms are separate profile refs with stable form ids; the active one is Identity's active_form_id
                table("forms", "Forms", pos(1, 1, 12, 8),
                      [enum("kind", FORM_KINDS), text("profile_ref"), text("state"), PROV], header="form_id"),
            ]),
            ("tab_provenance", "Sources", [provenance_table(pos(1, 1, 12, 8))]),
            ("tab_narrative", "Narrative", [rich("appearance", "Appearance", pos(1, 1, 4, 8)),
                                            rich("backstory", "Backstory", pos(5, 1, 4, 8)),
                                            rich("notes", "Notes", pos(9, 1, 4, 8))]),
        ]),
    ])


def environment():
    return layout("Ob-Scene Environment", [
        passport([("scene_id", "Scene")], pos(1, 1, 12, 2)),
        env_table(pos(1, 3, 8, 8), scene_column=False),
        effects_table(pos(9, 3, 4, 8), "Environmental effects"),
        provenance_table(pos(1, 11, 6, 4)),
        rich("description", "Description", pos(7, 11, 6, 4)),
    ])


def item():
    prop_cols = [text("value"), text("units"), QUAL, PROV]
    return layout("Ob-Scene Item", [
        passport([("item_id", "Id"), ("kind", "Kind")], pos(1, 1, 12, 2)),
        table("material", "Material", pos(1, 3, 6, 8), prop_cols, rows=MATERIAL, open_rows=True),
        table("equip", "Equipment", pos(7, 3, 6, 4), prop_cols, rows=EQUIP, open_rows=True),
        table("struct", "Structure", pos(7, 7, 6, 4), prop_cols, rows=STRUCT, open_rows=True),
        effects_table(pos(1, 11, 12, 3), "Granted effects"),
        provenance_table(pos(1, 14, 6, 4)),
        rich("description", "Description", pos(7, 14, 6, 4)),
    ])


def element():
    dims = [enum("requirement", ["required", "candidate", "undetermined", "not_required"]),
            enum("activation", ["universal", "conditional"]), text("scope_tags"),
            enum("progression", ["innate", "learned", "unlocked", "evolving"]),
            enum("implementation_priority", ["immediate", "scheduled", "deferred"]),
            enum("simulation_depth", ["full", "simplified", "selective", "abstracted"]),
            enum("engine_capability", ["unaudited", "verified", "partial", "missing"]),
            enum("representation", ["simulated", "scripted", "narrative"]),
            enum("visibility", ["hidden", "simulation_only", "player_visible", "detail_expanded"]),
            num("priority")]
    return layout("Ob-Scene Element", [
        passport([("element_id", "Id"), ("type", "Type"), ("subtype", "Subtype"), ("deprecated", "Deprecated"),
                  ("superseded_by", "Superseded by")], pos(1, 1, 12, 2)),
        # Row "default" is the element's classification; added rows are §5.3 context overrides (— inherits).
        table("classification", "Classification", pos(1, 3, 12, 4), dims, rows=["default"], open_rows=True,
              header="context_id"),
        table("fields", "Type-specific fields", pos(1, 7, 6, 5), [text("value"), PROV], header="field"),
        # v1.2 §1.7: applies to this element only; confidence_floor may not go below the type default.
        table("extraction", "Extraction override", pos(7, 7, 6, 5), [text("value"), PROV], header="field",
              rows=["extraction_instruction", "evidence_criteria", "missing_evidence_behavior", "confidence_floor"]),
        provenance_table(pos(1, 12, 6, 4)),
        rich("notes", "Notes", pos(7, 12, 6, 4)),
    ])


# Gameplay Test Bench: test-only overrides for the AP rules (EngAIn tier1/engainos/aproom/gameplay_balance.py
# owns the parameter forms, scopes and validation). Never production values and never canon. One row per override;
# the row label is only a handle for compare/reset, the binding is in the columns. `original` is tool-written
# (integration/engain/testbench.py original): the approved production value, or — when none is approved.
TB_SCOPES = ["global", "encounter", "side", "character"]


def overrides_table(cid, label, at):
    return table(cid, label, at, [text("parameter"), enum("scope", TB_SCOPES), text("target"), num("value", min=0),
                                  text("original"), text("note", secondary=True)], header="override")


def test_bench():
    return layout("Ob-Scene Test Bench", [
        passport([("config_id", "Config"), ("purpose", "Purpose")], pos(1, 1, 12, 2)),
        # One tab per gameplay category; new categories (elemental reactions, biome, physiology, effects,
        # progression) are added here as the Gameplay Authoring Blueprint defines their parameters.
        tabs("categories", "Categories", pos(1, 3, 12, 8), [
            ("tab_tp", "TP", [overrides_table("tp", "Turn points", pos(1, 1, 12, 8))]),
            ("tab_actions", "Actions", [overrides_table("actions", "Action costs", pos(1, 1, 12, 8))]),
            ("tab_resources", "Resources", [overrides_table("resources", "Resource consumption and recovery",
                                                             pos(1, 1, 12, 8))]),
        ]),
        rich("notes", "Notes", pos(1, 11, 12, 3)),
    ])


def main(vault):
    for spec in (profile(), environment(), item(), element(), test_bench()):
        with open(os.path.join(vault, "Sheetsmith layouts", spec["name"] + ".sheetsmith"), "w", encoding="utf-8") as fh:
            json.dump(spec, fh, indent="\t", ensure_ascii=False)
            fh.write("\n")
        heads = []

        def walk(cs):
            for c in cs:
                if c["type"] not in ("tab-set", "group"):
                    heads.append(c["label"])
                walk(c.get("children", []))
        walk(spec["components"])
        with open(os.path.join(vault, "Templates", spec["name"] + ".md"), "w", encoding="utf-8") as fh:
            fh.write(f"---\nsheet-layout: {spec['name']}\n---\n\n" + "\n\n".join(f"## {h}" for h in heads) + "\n")
        print("wrote", spec["name"], f"(layout + template, {len(heads)} sections)")


if __name__ == "__main__":
    main(os.path.normpath(sys.argv[1] if len(sys.argv) > 1 else VAULT))
