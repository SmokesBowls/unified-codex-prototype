# BURDENS OF A FORGOTTEN PAST: MATHEMATICAL GAME SYSTEM SPECIFICATION

This document defines a scalable, mathematically consistent default role-playing game (RPG) system for the _Burdens of a Forgotten Past_ universe. Synthesizing canonical evidence from historical narrative chapters, character registries, object ledgers, and scene indexes, this specification translates narrative feats and physical constraints into hard numerical frameworks. The mechanics defined herein provide a deterministic baseline suitable for engine implementation, balance testing, and system expansion across both real-time tick systems and turn-based initiative structures.

## 1. Core Mathematical Architecture & Primary Attribute Framework

The core architecture anchors every entity within the universe—ranging from ordinary human civilians to massive elemental Giants, transformed Reptilian clans, and cosmic Anunnaki—onto a unified, continuous numerical scale. Primary attributes represent immutable physiological, physical, and metaphysical capacities. By establishing standard civilian human baselines as the central benchmark, scaling modifiers accommodate vast cosmic power differentials without breaking underlying systemic rules or relying on disconnected, arbitrary narrative abstractions.

### 1.1 The Seven Primary Attributes & Ordinary Human Baselines

Every entity in the simulation possesses seven primary attributes. An ordinary human adult civilian serves as the absolute baseline value of 10.0 across all seven primary attributes. These attributes govern both physical performance and esoteric field interactions:

1. **Strength (STR)**: Measures physical force output, muscular leverage, melee damage scaling, maximum carrying mass, and the capacity to wield heavy weaponry or handle restrictive armor burdens.
2. **Agility (AGI)**: Determines reflex speed, turn initiative, movement velocity, fine motor evasion, projectile avoidance, and ranged precision.
3. **Constitution (CON)**: Measures structural tissue resilience, cellular density, raw hit point capacity, toxin and disease mitigation, and the physical shock buffer against trauma.
4. **Perception (PER)**: Governs environmental spatial awareness, target acquisition accuracy, critical hit opportunity recognition, and the detection of stealthed or phased threats.
5. **Intelligence (INT)**: Governs computational processing speed, technological network interfacing, complex spell math, cryptographic decoding, and memory data index capacity.
6. **Willpower (WIL)**: Measures psyche durability, magic resistance, Void corruption suppression, channel stabilization, and resistance to direct telekinetic or mental interference.
7. **Endurance (END)**: Governs sustained physical exertion, stamina pool scaling, environmental exposure thresholds (thermal/atmospheric), and long-term fatigue resistance.

|   |   |   |   |
|---|---|---|---|
|Attribute|Human Baseline|Primary Derived Stat|Functional Domain|
|Strength (STR)|10|Max Carry / Melee Power|Physical force, cleaver strikes, heavy burden|
|Agility (AGI)|10|Evasion / Speed / Turn Rate|Movement speed, reflex dodge, precision aiming|
|Constitution (CON)|10|Max HP / Tissue Hardness|Health pool, structural integrity, shock buffer|
|Perception (PER)|10|Accuracy / Crit Chance|Threat detection, weak-point focus, range tracking|
|Intelligence (INT)|10|Computation / Tech Power|Network interfacing, spell math, data slate use|
|Willpower (WIL)|10|Magic Res / Void Shield|Corruption suppression, psyche lock, channel stability|
|Endurance (END)|10|Max Stamina / Fatigue Rate|Prolonged combat, environmental pressure survival|

### 1.2 Mathematical Derivation Equations for Derived Statistics

Primary attributes directly derive an entity's secondary combat and survivability variables through standardized algebraic equations. For standard baseline entities, derived statistics are calculated using the following linear and non-linear mathematical relations:

- **Base Hit Points (****\text{HP}_{\text{base}}****)**: \text{HP}_{\text{base}} = (\text{CON} \times 10) + (\text{STR} \times 5) _Baseline Human (__10.0_ _CON,_ _10.0_ _STR)_: (10 \times 10) + (10 \times 5) = 150 \text{ HP}.
- **Base Stamina (****\text{STA}_{\text{base}}****)**: \text{STA}_{\text{base}} = (\text{END} \times 10) + (\text{CON} \times 2) _Baseline Human (__10.0_ _END,_ _10.0_ _CON)_: (10 \times 10) + (10 \times 2) = 120 \text{ Stamina}.
- **Base Carrying Capacity (****\text{CC}_{\text{kg}}****)**: \text{CC}_{\text{kg}} = \text{STR} \times 8.5 _Baseline Human (__10.0_ _STR)_: 10 \times 8.5 = 85.0 \text{ kg}.
- **Base Reaction Time (****\text{RT}_{\text{ms}}****)**: \text{RT}_{\text{ms}} = \max\left(50, 500 - (\text{AGI} \times 15) - (\text{PER} \times 10)\right) _Baseline Human (__10.0_ _AGI,_ _10.0_ _PER)_: 500 - (150) - (100) = 250 \text{ ms}.

_Operational Implementation Note_: These derived formulas supply baseline operational defaults for mechanics testing and simulation verification; all specific numerical constants remain fully adjustable parameters within the balance engine.

## 2. Resource Pool Dynamics & State Mechanics

Resource eligibility is strictly determined by an entity's taxonomy, biological origin, cybernetic integration, or metaphysical alignment. While baseline human units rely entirely on biological energy pools, advanced entities access esoteric external and internal fields.

### 2.1 Resource Taxonomy & Operational Parameters

The simulation tracks eight independent resource pools:

1. **Hit Points (HP)**: Physical structural life force. Reaching 0 results in unconsciousness, biological collapse, structural destruction, or death.
2. **Mana**: Ambient or internal magical energy drawn from atmospheric Ley lines or planetary matrices, consumed by spellcasters, spirit walkers, and lunar magic channels.
3. **Stamina**: Biological energy consumed by physical melee maneuvers, heavy exertion, sprinting, and manual labor.
4. **Vrill**: High-density planetary matrix energy circulated through Needle structures, crystal networks, and specialized biological or crystalline conduits.
5. **Void**: Anti-light and entropy energy utilized in reality-bending, shadow-walking, temporal distortion, and matter dissolution.
6. **Blood**: Sanguine and metabolic essence utilized in mate-bond feedback loops, genetic transformation triggers, and blood-curse rituals.
7. **Barrier**: Shield energy fields generated by high-tech defense modules (e.g., Igigi energy shields) or crystal structures that absorb incoming kinetic and energy damage prior to HP deduction.
8. **Turn Points (TP)**: The discrete action currency used to execute combat actions during turn-based play or real-time tick cycles.

### 2.2 Eligibility, Capacity, Consumption, Recovery, and Depletion Matrix

Resource capacities, passive recovery mechanics, and depletion threshold penalties are governed by explicit state conditions:

- **Hit Point Passive Recovery (****\text{HP}_{\text{rec}}****)**: \text{HP}_{\text{rec}} = (\text{CON} \times 0.1) + (\text{END} \times 0.05) \text{ per minute out of combat}
- **Stamina Exhaustion State**: Consuming 100% of Stamina inflicts the _Exhaustion_ debuff, applying a flat -30\% penalty to effective AGI and PER, while doubling turn-action costs until Stamina recovers above 25%.
- **Vrill Circulation Threshold**: Vrill capacity requires proximity to active Needle structures or Ley conduits. In unlinked zones, stored Vrill decays passively at a rate of 5\% per minute.
- **Void Corruption Threshold**: Storing Void energy exceeding a safety threshold of \text{WIL} \times 5 inflicts continuous tissue disintegration damage to the host entity: \text{Damage}_{\text{Void}} = \text{Current Void} - (\text{WIL} \times 5) \text{ per engine tick}
- **Barrier Depletion & Shatter**: Barrier shields absorb incoming raw damage prior to HP reduction. If Barrier hits 0, it _Shatters_, disabling shield regeneration for a fixed cooldown of 12 seconds (120 engine ticks).

|   |   |   |   |
|---|---|---|---|
|Entity Class / Faction|Primary Pools|Esoteric Pools|Excluded Pools|
|Human Civilian / Soldier|HP, Stamina, TP|None (or low Mana)|Vrill, Void, Barrier, Blood|
|Reptilian Warrior / Hatchling|HP, Stamina, TP|Blood (Mate-Bond)|Vrill, Void|
|Crystalline / Solantri / Aeon|HP, Barrier, TP|Vrill, Mana|Stamina, Blood|
|Anunnaki Overseer / Cosmic|HP, Barrier, TP|Void, Vrill, Mana|Stamina, Blood|

## 3. Universal Combat, Action, & Progression Formulas

Combat resolution, movement mechanics, spatial traversal, resistance mitigation, and level progression are governed by unified mathematical formulas, establishing complete equity across ordinary soldiers and cosmic entities alike.

### 3.1 Offense, Defense, Accuracy, Evasion, and Critical Hit Equations

Offensive hit probabilities, defensive mitigations, and damage outputs use bounded percentile formulas based on defender primary stats and equipment metrics:

- **Hit Probability (****\text{P}_{\text{hit}}****)**: \text{P}_{\text{hit}} = \text{Clamp}\left( 75\% + (\text{PER}_{\text{attacker}} - \text{AGI}_{\text{defender}}) \times 2\%, 5\%, 95\% \right)
- **Evasion Chance (****\text{E}_{\text{chance}}****)**: \text{E}_{\text{chance}} = \text{Clamp}\left( (\text{AGI}_{\text{defender}} \times 1.5\%) + (\text{PER}_{\text{defender}} \times 0.5\%) - \text{Encumbrance}_{\text{penalty}}, 0\%, 80\% \right)
- **Critical Hit Rate (****\text{C}_{\text{rate}}****)**: \text{C}_{\text{rate}} = \text{Clamp}\left( (\text{PER}_{\text{attacker}} \times 0.8\%) + (\text{AGI}_{\text{attacker}} \times 0.2\%), 1\%, 50\% \right)
- **Critical Hit Damage Multiplier (****\text{C}_{\text{mult}}****)**: \text{C}_{\text{mult}} = 1.5 + (\text{STR}_{\text{attacker}} \times 0.02)
- **Net Physical Damage Received (****\text{D}_{\text{net}}****)**: \text{D}_{\text{net}} = \max\left( 1, (\text{D}_{\text{raw}} - \text{Armor}_{\text{flat}}) \times \left(1 - \frac{\text{CON}_{\text{defender}}}{\text{CON}_{\text{defender}} + 100}\right) \right)

### 3.2 Movement, Fatigue, Healing, Resistance, and Level Progression Mechanics

- **Movement Velocity (****v_{\text{m/s}}****) & Tactical Grid Step (****S_{\text{turn}}****)**: v_{\text{m/s}} = 3.0 + (\text{AGI} \times 0.2) + (\text{STR} \times 0.05) - \text{ArmorWeight}_{\text{penalty}} S_{\text{turn}} = \lfloor v_{\text{m/s}} \times 2 \rfloor \text{ grid squares per turn}
- **Fatigue Accumulation Rate (****\text{Fatigue}_{\text{rate}}****)**: \text{Fatigue}_{\text{rate}} = \frac{\text{Actions Per Minute}}{\text{END} \times 0.5}
- **Biological Healing Efficiency (****\text{HP}_{\text{bio}}****)**: \text{HP}_{\text{bio}} = \text{BaseHeal} \times (1 + \text{CON} \times 0.03)
- **Spirit / Vrill Healing Efficiency (****\text{HP}_{\text{spirit}}****)**: \text{HP}_{\text{spirit}} = \text{BaseHeal} \times (1 + \text{INT} \times 0.04 + \text{WIL} \times 0.02)
- **Magical & Esoteric Resistance Formulas**: Willpower (\text{WIL}) directly governs mitigation against elemental, mind-disruption, and anti-light entropy damage: \text{Resistance}_{\text{Magic}}(\%) = \text{Clamp}\left( \frac{\text{WIL} \times 1.2}{\text{WIL} + 40} \times 100\%, 0\%, 75\% \right) \text{Resistance}_{\text{Void}}(\%) = \text{Clamp}\left( \frac{\text{WIL} \times 1.5}{\text{WIL} + 50} \times (1 - D_{\text{Void}}) \times 100\%, 0\%, 80\% \right) _Function_: High Willpower creates a mental and energetic buffer, suppressing Void corruption ticks and mitigating incoming spell intensity.
- **Level Progression Experience Threshold (****\text{XP}_{\text{req}}****)**: For entity character level N: \text{XP}_{\text{req}}(N) = 1000 \times (N - 1)^{1.5} + 500 \times (N - 1)

### 3.3 Dual Gameplay Bridge: Turn-Based vs. Real-Time Math Integration

To allow real-time exploration and tick-based simulation to seamlessly transition into grid-based tactical turn encounters, the engine standardizes temporal cycles:

- **Temporal Bridge Standard**: 1.0 \text{ Combat Round} = 6.0 \text{ Real-Time Seconds} = 600 \text{ Engine Ticks} (1 \text{ tick} = 10 \text{ ms}).
- **Turn Point Allocation per Round (****\text{TP}_{\text{round}}****)**: \text{TP}_{\text{round}} = 10 + \lfloor \text{AGI} \times 0.5 \rfloor
- **Real-Time Ability Cooldown Conversion**: Ability costs in Turn Points translate directly into real-time cooldown seconds via: \text{Cooldown}_{\text{sec}} = \text{TP}_{\text{cost}} \times 0.6

## 4. Species Archetypes, Genetics, & Physiological Baselines

Species archetypes establish multiplicative scaling factors applied directly to baseline human stats (10.0 = 1.0\times), encapsulating physiological scale, anatomical density, and innate evolutionary traits without invalidating core mechanics.

### 4.1 Species Multipliers and Biological Baselines

- **Humans (Standard Baseline / Highland / Desert Tribes)**: _Multipliers_: STR 1.0, AGI 1.0, CON 1.0, PER 1.0, INT 1.0, WIL 1.0, END 1.0. _Traits_: Maximum skill progression flexibility, high tactical adaptability, standard environmental tolerance.
- **Reptilians (e.g., Sythara, Serpentor-Prime, Vorrik)**: _Anatomy_: Average height 2.03\text{m}, high muscle tissue density, scar clusters from combat. _Multipliers_: STR 1.6, AGI 1.2, CON 1.5, PER 1.1, INT 0.9, WIL 1.2, END 1.4. _Traits_: Natural scale hide (+5 flat kinetic defense), innate telekinetic disruption potential, mate-bond feedback loops.
- **Ash Giants**: _Anatomy_: Massive stone-flesh anatomy, burnt-red epidermal plates, high thermal mass. _Multipliers_: STR 3.5, AGI 0.6, CON 3.0, PER 0.8, INT 0.7, WIL 1.1, END 2.8. _Traits_: High thermal and molten resistance (+50%), heavy physical impact load, reduced movement velocity.
- **Forest / Grove Giants**: _Anatomy_: Crystal-veined wooden skin, high height scale, integrated foliage roots. _Multipliers_: STR 2.8, AGI 0.9, CON 2.5, PER 1.4, INT 1.1, WIL 1.3, END 2.2. _Traits_: Thermal signature detection, camouflage in dense canopy, high ambient environmental awareness.
- **Mountain / Swamp Giants**: _Anatomy_: Dense, boulder-like stone hide, thick joints, cold-adapted blood circulation. _Multipliers_: STR 3.8, AGI 0.5, CON 3.5, PER 0.7, INT 0.6, WIL 1.0, END 3.2. _Traits_: Exceptional cold/impact resistance (+60%), low agility, prone to joint stiffening in extreme cold conditions unless active.
- **Proto-Dracos & Dragons**: _Anatomy_: Massive winged serpentine/avian forms, fusion thermal organs, dragon-spirit core. _Multipliers_: STR 4.5, AGI 1.4, CON 4.0, PER 1.5, INT 1.2, WIL 1.8, END 3.5. _Traits_: High flight velocity, Dragon-Spirit energy pool, stellar breath attacks, vulnerable to specialized Chroniton Weave and Dragon Mail interfaces.
- **Anunnaki (Cosmic Overseers)**: _Anatomy_: High-density bio-cosmic construct, advanced cerebral interface, elevated stature. _Multipliers_: STR 2.5, AGI 1.5, CON 2.0, PER 2.0, INT 2.5, WIL 3.0, END 2.0. _Traits_: Reality-bending fields, Void Spire integration, high intellectual computation, severe vulnerability to focused telekinetic disruption.
- **Igigi**: _Anatomy_: Mechanical and biological hybrid constructs, cybernetic limb joints, harvester interfaces. _Multipliers_: STR 2.0, AGI 1.1, CON 1.8, PER 1.2, INT 1.3, WIL 0.8, END 1.6. _Traits_: Built-in energy shields, high harvester weapon handling, high susceptibility to network corruption signals.
- **Aeon Keepers / Solantri / Ethereal Beings**: _Anatomy_: Faceted crystalline form, bioluminescent energy channels (Nephoretti network synergy), light-matter bodies linked to Needle structures. _Multipliers_: STR 1.2, AGI 1.8, CON 1.5, PER 2.5, INT 2.8, WIL 3.0, END 2.0. _Traits_: Vrill circulation mastery, temporal bubble generation, vulnerability to acoustic resonance frequency breakdown.

### 4.2 Genetics, Cultural Adaptations, Archetypes, and Profession Templates

Individual entities within a species deviate from baseline multipliers via Gaussian stat generation:

\text{Stat}_{\text{individual}} = \text{Stat}_{\text{base}} \times \text{SpeciesMultiplier} \times \left(1 + \text{GaussianRandom}(-0.15, +0.15)\right)

Cultural and regional adaptations alter derived parameters:

- _Highland Adaptation_: Grants +10\% Cold Resistance and +1.0 bonus to base END.
- _Desert Adaptation_: Grants +15\% Heat/Thermal Resistance and +1.0 bonus to base CON.
- _Subterranean Excavated Adaptation_: Grants +2.0 PER bonus in low-light environments, but applies -1.0 PER in direct double sunlight.

#### Profession & Archetypal Role Framework

Professions provide additive stat offsets and specialized resource access across factions:

- **Master-at-Arms** (e.g., Geralt): +2 \text{ STR}, +1 \text{ AGI}, +1 \text{ END}. Unlocks advanced melee stance maneuvers and shield bash counters; consumes Stamina.
- **Spirit Walker** (e.g., Lyra, Marithel): +2 \text{ WIL}, +2 \text{ INT}. Unlocks Shadow-Walking and phase traversal through solid structures; consumes Mana and Void.
- **Field Healer / Scholar** (e.g., Mika): +2 \text{ INT}, +1 \text{ PER}. Unlocks targeted biological restoration and Luminaire focus calibration; consumes Mana.
- **Harvester / Cybernetic Legionnaire** (e.g., Igigi constructs): +2 \text{ CON}, +1 \text{ STR}. Unlocks active Barrier shield cycling and heavy energy staff handling; consumes Barrier energy and power cells.

|   |   |   |   |
|---|---|---|---|
|Species Archetype|STR Multiplier|CON Multiplier|Primary Adaptive Trait|
|Human (Standard)|1.0|1.0|Universal skill compatibility, flexible progression|
|Reptilian (Warrior/Female)|1.6|1.5|High muscle density, scale hide (+5 armor), mate-bond|
|Ash / Mountain Giant|3.5 - 3.8|3.0 - 3.5|Stone-flesh hide, high thermal/impact armor, low speed|
|Anunnaki Overseer|2.5|2.0|Reality-bending powers, Void control, high WIL/INT|

## 5. Environmental, Vrill, and Void Field Mechanics

Combat performance is dynamically modified by local planetographical, atmospheric, energy-field, and acoustic pressures.

### 5.1 Gravitational, Atmospheric, Thermal, Terrain, and Acoustic Factors

- **Heavy Gravitational Anomalies (****g > 1.0****)**: Under heavy gravity, movement velocity and Stamina consumption scale dynamically: \text{AGI}_{\text{effective}} = \text{AGI} \times \frac{1.0}{g} \text{Stamina Consumption} = \text{BaseStamina} \times g^{1.5}
- **Atmospheric Pressure Differentials**: Thin atmospheric pressure reduces effective END capacity by 20\% due to low oxygen/gas exchange, unless the unit possesses Highland adaptation or artificial breathing apparatus.
- **Thermal Extremes (Extreme Heat / Deep Cold)**: When environmental ambient temperature exceeds an entity's thermal tolerance threshold, it inflicts direct thermal environmental damage: \text{Damage}_{\text{thermal}} = (\text{Temp}_{\text{ambient}} - \text{Temp}_{\text{threshold}}) \times 0.5 \text{ HP/second}
- **Terrain Penalties (Swamps / Deep Ash Sand)**: Reduces base movement speed by 50\% and doubles movement Stamina costs, unless the entity possesses specific terrain movement traits (e.g., Swamp Giants).
- **Acoustic Tuning Resonance Exposure (****F_{\text{sound}}****)**: High-frequency acoustic vibrations from tuning fork arrays disrupt atmospheric channels. Spells suffer a -30\% accuracy penalty, and active phased entities (e.g., Spirit Walkers) are forcibly materialized into physical reality, taking 40 flat kinetic shock damage upon collision with matter.

### 5.2 Vrill Circulation Networks, Void Exposure, and Zaryonic Fields

- **Vrill Field Intensity (****F_{\text{Vrill}}****)**: Calculated based on distance d (in meters) from an active Needle structure or Ley line conduit: F_{\text{Vrill}}(d) = \frac{F_0}{(1 + 0.1 \times d)^2} _Effect_: Active Vrill fields grant compatible entities (Aeon Keepers, Nephoretti bioluminescent networks) passive resource recovery equal to +0.2 \times F_{\text{Vrill}} Mana/Vrill per second.
- **Void Exposure & Anti-Light Density (****D_{\text{Void}}****)**: Proximity to active Void Spires or Dark Sun radiation degrades organic recovery and temporal stability: \text{Healing}_{\text{effective}} = \text{Healing}_{\text{raw}} \times (1 - D_{\text{Void}}) When anti-light density reaches D_{\text{Void}} \ge 0.8, entities lacking a Willpower score of \text{WIL} \ge 25 suffer _Temporal Instability_, causing a 20\% chance per turn to skip action phases or experience frame-tick lag.
- **Zaryonic Energy Field Exposure**: Zaryonic fields severely destabilize internal energy circulation networks. Exposed Solantri and Aeon entities drain 15 \text{ Mana/Vrill per second} unless protected by specialized Chroniton Weave shielding.

## 6. Classification of Abilities, Magic, Technology, and Equipment

Indexed abilities, gear, materials, and technological artifacts are categorized with standardized activation costs, target ranges, durational limits, and mitigation rules.

### 6.1 Magic, Exotic Abilities, and Tech Phenomena Mechanics

- **Telekinetic Disruption**:
    - _Primary Users_: Enslaved Reptilians / High-tier Telekinetics.
    - _Activation Cost_: 100\% Current Stamina + 50 \text{ HP} (triggers self-sacrifice stasis).
    - _Mechanical Effect_: Deals 500 flat disintegration damage, completely bypassing target Barrier shields. Instantly paralyzes an Anunnaki Overseer's reality-bending field for 60\text{ seconds}.
    - _Range & Duration_: Touch / 2\text{m} range; instantaneous impact followed by target field paralysis.
- **Shadow-Walking / Spirit Walking**:
    - _Primary Users_: Moon Kingdom Spirit Walkers (e.g., Lyra, Marithel).
    - _Activation Cost_: 25 \text{ Mana} + 5 \text{ Void/second}.
    - _Mechanical Effect_: Grants total optical invisibility and complete phasing through physical barriers and stonecrete.
    - _Vulnerability_: Nullified and forced into material reality if struck by acoustic tuning fork frequencies or Zaryonic energy fields.
- **Reality-Bending Field**:
    - _Primary Users_: Anunnaki Overseers.
    - _Activation Cost_: 10 \text{ Void/second}.
    - _Mechanical Effect_: Distorts local physical laws, altering incoming projectile trajectories (inflicting a flat -50\% penalty to attacker \text{P}_{\text{hit}}) and disintegrating physical stonecrete walls on contact.
- **Smokeless Fire / Stellar Fusion Breath**:
    - _Primary Users_: Proto-Dracos, Fire/Dragon-Spirit Manifestations.
    - _Activation Cost_: 40 \text{ Mana} / 20 \text{ Stamina}.
    - _Mechanical Effect_: Emits a 15\text{m} frontal cone blast dealing 120 Thermal damage. Targets hit are ignited for 10\text{ seconds}, taking 10 \text{ Thermal DPS}.

### 6.2 Equipment, Armors, Materials, and Artifact Systems

- **Obsidian Cleaver / Spear / Spike**:
    - _Item Type_: Melee Weapon (Slashing/Piercing).
    - _Stats_: +28 Base Physical Damage; 15\% innate armor penetration.
    - _Special Effect_: Highly durable against organic tissue, but brittle when striking dense stone-flesh hide (10\% chance per hit to chip against Mountain Giants).
- **Blaster Turret / Energy Staff**:
    - _Item Type_: Technological Ranged Weapon.
    - _Stats_: +45 Base Energy Damage; Range 50\text{m}.
    - _Special Effect_: Consumes heavy power cells; energy output is fully absorbable by active Barrier shields.
- **Dragon Mail / Scale Armor**:
    - _Item Type_: Heavy Exotic Armor (Mass: 18\text{kg}).
    - _Stats_: +35 Flat Armor Defense Class.
    - _Special Effect_: Grants 100\% Thermal/Fire Immunity; fully compatible with Chroniton Weave interfaces (+15\% temporal slow resistance).
- **Chroniton Weave Armor**:
    - _Item Type_: Medium Artifact Armor (Mass: 12\text{kg}).
    - _Stats_: +20 Flat Armor Class.
    - _Special Effect_: Mitigates temporal dilation effects; enables the wearer to move and act at normal speed inside active temporal bubbles.
- **Crystal Spheres / Tuning Forks**:
    - _Item Type_: Catalytic Sound/Resonance Artifacts.
    - _Stats_: +30\% Range and Power scaling for sound/acoustic abilities.
    - _Special Effect_: Emits targeted harmonic frequencies that disrupt shadow-light energy cages and force phased spirit-walkers into physical collision.

|   |   |   |   |
|---|---|---|---|
|Gear / Item Name|Item Type|Base Primary Stat|Special Mechanical Effect|
|Obsidian Cleaver|Weapon (Melee)|+28 Phys Damage|15% Armor Penetration, brittle vs stone|
|Dragon Mail|Armor (Heavy)|+35 Armor Class|100% Thermal Immunity, Chroniton compatible|
|Blaster Turret|Tech Weapon|+45 Energy Damage|Range 50m, consumes power grid charges|
|Chroniton Weave|Armor (Medium)|+20 Armor Class|Grants immunity to temporal bubble slowdown|

## 7. Entity Application, Character Profiles, and Worked Numerical Benchmarks

This section applies the complete mathematical framework to primary indexed entities, detailing worked combat calculations and an empirical grounding ledger.

### 7.1 Indexed Character Attribute & Resource Allocation Profiles

- **Geralt / The Nameless One (Rebellion Era, Year 17,503)**
    - _Attributes_: STR 18, AGI 14, CON 16, PER 15, INT 12, WIL 18, END 17.
    - _Derived Stats_: HP 250, Stamina 202, TP 17, Reaction Time 140ms, Carrying Capacity 153kg.
    - _Resource Pools_: HP, Stamina, TP (Barrier: 0, Mana: 0, Void: 0).
    - _Equipment & Profession_: Master-at-Arms experience, Obsidian Cleaver, Improvised Shield.
- **Sythara (Female Reptilian, Bureaucratic Debt / Eastern Claim)**
    - _Physiology_: Height 2.03\text{m}, high muscle density, scar clusters on right flank and left forearm, defensive stance.
    - _Attributes_: STR 22, AGI 15, CON 20, PER 14, INT 10, WIL 14, END 18.
    - _Derived Stats_: HP 310, Stamina 220, Blood Pool 100, TP 17, Flat Scale Armor +5.
    - _Resource Pools_: HP, Stamina, Blood, TP.
    - _Traits_: Probable mate-bond to primary target (Oreck). Moderate-High threat rating.
- **Solitary Anunnaki Overseer (Year 17,503 Uprising)**
    - _Attributes_: STR 25, AGI 18, CON 22, PER 22, INT 28, WIL 30, END 20.
    - _Derived Stats_: HP 345, Mana 300, Void 200, Barrier 250, TP 19.
    - _Resource Pools_: HP, Mana, Void, Barrier, TP.
    - _Abilities & Gear_: Reality-bending field, disintegrator light beam, Anunnaki control device.
- **Enslaved Reptilian Hero (Ragnarok Uprising, Year 17,503)**
    - _Attributes_: STR 24, AGI 16, CON 22, PER 13, INT 11, WIL 20, END 20.
    - _Derived Stats_: HP 340, Stamina 244, TP 18, Barrier 0.
    - _Resource Pools_: HP, Stamina, TP.
    - _Abilities_: Telekinetic Disruption (Sacrifice ability), Stasis trigger.
- **Mika (Rebellion / Badlands Era)**
    - _Attributes_: STR 11, AGI 13, CON 12, PER 16, INT 17, WIL 15, END 13.
    - _Derived Stats_: HP 175, Mana 150, Stamina 154, TP 16.
    - _Resource Pools_: HP, Mana, Stamina, TP.
    - _Equipment & Profession_: Field Healer / Scholar, Data-slate, Healer's robes, Luminaire focus.
- **Kaelen (The Redo / Canyon Battle)**
    - _Attributes_: STR 16, AGI 17, CON 15, PER 18, INT 14, WIL 16, END 15.
    - _Derived Stats_: HP 230, Stamina 180, TP 18, Barrier 50.
    - _Resource Pools_: HP, Stamina, Barrier, TP.
    - _Equipment & Abilities_: Chroniton Weave Armor, Dragon-spirit link.
- **Tharn (Badlands Giant)**
    - _Attributes_: STR 36, AGI 7, CON 32, PER 10, INT 8, WIL 12, END 30.
    - _Derived Stats_: HP 500, Stamina 364, TP 13.
    - _Resource Pools_: HP, Stamina, TP.
    - _Traits_: Burnt-red stone-flesh hide (+25 flat armor defense).

### 7.2 Worked Combat Scenarios & Numerical Verification Examples

#### Scenario A: Geralt & Freed Slaves vs. Solitary Anunnaki Overseer (Year 17,503 Uprising)

- **Step 1: Geralt Melee Strike with Obsidian Cleaver**
    - _Attacker Stats_: Geralt (\text{PER } 15, \text{STR } 18). Weapon: Obsidian Cleaver (+28 Phys Damage).
    - _Defender Stats_: Anunnaki Overseer (\text{AGI } 18, \text{CON } 22, Barrier Pool 250).
    - _Accuracy Resolution_: \text{P}_{\text{hit}} = \text{Clamp}\left(75\% + (15 - 18) \times 2\%, 5\%, 95\%\right) = 75\% - 6\% = 69\%
    - _Damage Calculation_: \text{D}_{\text{raw}} = \text{STR}_{\text{Geralt}} (18) + \text{Weapon} (28) = 46 \text{ Physical Damage}
    - _Mitigation & Barrier Shield Deduction_: Overseer's active Barrier shield absorbs 100\% of incoming raw kinetic damage before HP contact. \text{Barrier}_{\text{new}} = 250 - 46 = 204 \text{ Barrier remaining} _Result_: Anunnaki HP remains untouched at 345/345.
- **Step 2: Enslaved Reptilian Hero Executes Telekinetic Disruption**
    - _Action_: Reptilian tackles Overseer and activates Telekinetic Disruption.
    - _Mechanics Rule_: Telekinetic Disruption costs 100\% Stamina + 50 \text{ HP} (forcing self-stasis), but deals 500 flat disintegration damage that **bypasses Barrier entirely**.
    - _Damage Application to Anunnaki Overseer_: \text{D}_{\text{applied}} = 500 \text{ Flat Disintegration Damage directly to Overseer HP} \text{HP}_{\text{Overseer}} = 345 - 500 = -155 \text{ HP}
    - _Outcome_: The Anunnaki Overseer is instantly killed. The reality-bending field collapses. The Enslaved Reptilian drops to 0 \text{ Stamina} and enters biological stasis.

#### Scenario B: Sythara Defensive Engagement vs. Heavy Infantry

- **Step 1: Infantry Rifle Fire directed at Sythara**
    - _Attacker_: Heavy Infantry unit (\text{PER } 12, Rifle Raw Energy Damage 40).
    - _Defender_: Sythara (\text{AGI } 15, \text{CON } 20, \text{STR } 22, Scale Hide Armor +5).
    - _Evasion Calculation_: \text{E}_{\text{chance}} = (\text{AGI } 15 \times 1.5\%) + (\text{PER } 14 \times 0.5\%) = 22.5\% + 7\% = 29.5\%
    - _Net Damage Received (__\text{D}_{\text{net}}__)_ (Assuming Hit): \text{D}_{\text{net}} = (\text{D}_{\text{raw}} - \text{Armor}_{\text{flat}}) \times \left(1 - \frac{\text{CON}}{\text{CON} + 100}\right) \text{D}_{\text{net}} = (40 - 5) \times \left(1 - \frac{20}{120}\right) = 35 \times 0.8333 = 29.17 \text{ Net Energy Damage}
    - _Result_: Sythara takes 29.17 damage to her 310 \text{ HP} pool (9.4\% total health), demonstrating how high muscle density and natural scales absorb small-arms fire during defensive guarding maneuvers.

### 7.3 Empirical Grounding Ledger: Facts, Deductions, Defaults, and Unknowns

To maintain empirical integrity, all system parameters are categorized according to their explicit source grounding, mechanical deduction status, or operational default classification.

|   |   |   |   |
|---|---|---|---|
|System Parameter / Entity|Documented Fact & Source Citation|Mechanical Deduction|Proposed Default / Unknown|
|Sythara Anatomy|Female Reptilian, 2.03m, high muscle density (`bureaucratic_debt/the_eastern_claim`)|High STR (22) and CON (20), scale armor (+5)|Default Mana pool: 0 (No magic documented)|
|Solitary Anunnaki Overseer|Reality-bending powers, platform, killed Yr 17,503 (`book_03_the_reckoning/010_shadow_returns_second_coming.md`, `the_nameless_one/confined_freedom`)|High Void/Barrier pools, high INT/WIL stats|Exact Void point recharge rate per second (Proposed: 5/s)|
|Enslaved Reptilian Hero|Telekinetic disruption sacrifice kills Anunnaki (`the_nameless_one/confined_freedom`)|High-cost sacrifice skill bypassing barrier|Specific origin faction/name (Unknown in ledger)|
|Chroniton Weave Armor|Resists temporal disintegrator light/vortex (`the_ragnarok/the_redo`)|Grants temporal bubble immunity, AGI offset|Mass in kg (Proposed default: 12kg)|
|Shadow-Walking / Phasing|Spirit Walkers phase through stone, weak to sound (`090 objects.md`, `inquisition_of_yourself/chains_of_light`)|Mana + Void cost/sec, optical invisibility|Max phasing duration without rest (Proposed: 60s)|
|Aeon / Nephoretti Networks|Bioluminescent energy channels linked to Needles (`010 objects.md`)|+0.2 \times F_{\text{Vrill}} regeneration per second|Exact ambient Vrill decay rate outside Needles (Proposed: 5%/min)|