---
test_bench_kind: worked examples
source_note: "[[MATHEMATICAL GAME SYSTEM TEST NUMBERS]]"
status: experimental balance reference, not a gameplay contract
---

# MATH TEST NUMBERS: worked examples

Run: `python3 integration/engain/test_numbers.py` (repo root). Every result is one of three kinds:

- **calculation**: the formulas with the **spec** values must reproduce the numbers the spec states. A failure is wrong arithmetic (in the runner or in the spec's own text).
- **contract**: a rule the spec declares, checked against the locked gameplay decisions.
- **balance**: the formulas with the **test** values; the arithmetic is right but the play may be bad. Change a `test` value and run again.

All numbers are test-only. None is approved balance.

## Coefficients

| coefficient | spec | test | spec ref |
|---|---|---|---|
| hp_per_con | 10 | 10 | §1.2 HP_base |
| hp_per_str | 5 | 5 | §1.2 HP_base |
| stamina_per_end | 10 | 10 | §1.2 STA_base |
| stamina_per_con | 2 | 2 | §1.2 STA_base |
| carry_kg_per_str | 8.5 | 8.5 | §1.2 CC_kg |
| reaction_base_ms | 500 | 500 | §1.2 RT_ms |
| reaction_per_agi_ms | 15 | 15 | §1.2 RT_ms |
| reaction_per_per_ms | 10 | 10 | §1.2 RT_ms |
| reaction_min_ms | 50 | 50 | §1.2 RT_ms |
| tp_base | 10 | 10 | §3.3 TP_round |
| tp_per_agi | 0.5 | 0.5 | §3.3 TP_round |
| hit_base_pct | 75 | 75 | §3.1 P_hit |
| hit_per_point_pct | 2 | 2 | §3.1 P_hit |
| hit_min_pct | 5 | 5 | §3.1 P_hit |
| hit_max_pct | 95 | 95 | §3.1 P_hit |
| evasion_per_agi_pct | 1.5 | 1.5 | §3.1 E_chance |
| evasion_per_per_pct | 0.5 | 0.5 | §3.1 E_chance |
| evasion_max_pct | 80 | 80 | §3.1 E_chance |
| con_mitigation_k | 100 | 100 | §3.1 D_net |
| void_safe_per_wil | 5 | 5 | §2.2 Void corruption threshold |
| tick_ms | 10 | 10 | §3.3 temporal bridge |
| barrier_cooldown_s | 12 | 12 | §2.2 Barrier shatter |
| move_base_mps | 3.0 | 3.0 | §3.2 movement |
| move_per_agi_mps | 0.2 | 0.2 | §3.2 movement |
| move_per_str_mps | 0.05 | 0.05 | §3.2 movement |
| squares_per_mps | 2 | 2 | §3.2 S_turn |
| telekinetic_damage | 500 | 500 | §6.1 Telekinetic Disruption |
| cleaver_damage | 28 | 28 | §6.2 Obsidian Cleaver |
| rifle_damage | 40 | 40 | §7.2 Scenario B |
| crit_per_per_pct | 0.8 | 0.8 | §3.1 C_rate |
| crit_per_agi_pct | 0.2 | 0.2 | §3.1 C_rate |
| crit_min_pct | 1 | 1 | §3.1 C_rate |
| crit_max_pct | 50 | 50 | §3.1 C_rate |
| crit_mult_base | 1.5 | 1.5 | §3.1 C_mult |
| crit_mult_per_str | 0.02 | 0.02 | §3.1 C_mult |
| raw_per_str | 1 | 1 | §7.2 A (implied: raw = STR + weapon; the spec never defines raw damage) |
| wil_resist_mult | 1.2 | 1.2 | §3.2 Resistance_Magic |
| wil_resist_k | 40 | 40 | §3.2 Resistance_Magic |
| wil_resist_max_pct | 75 | 75 | §3.2 Resistance_Magic |
| min_damage | 1 | 1 | §3.1 D_net max(1, …) |

## Entities

| entity | STR | AGI | CON | PER | INT | WIL | END | void | barrier | armor | HP | stamina | TP | reaction_ms | carry_kg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Geralt | 18 | 14 | 16 | 15 | 12 | 18 | 17 | 0 | 0 | 0 | 250 | 202 | 17 | 140 | 153 |
| Sythara | 22 | 15 | 20 | 14 | 10 | 14 | 18 | 0 | 0 | 5 | 310 | 220 | 17 |  |  |
| Anunnaki Overseer | 25 | 18 | 22 | 22 | 28 | 30 | 20 | 200 | 250 | 0 | 345 |  | 19 |  |  |
| Enslaved Reptilian Hero | 24 | 16 | 22 | 13 | 11 | 20 | 20 | 0 | 0 | 0 | 340 | 244 | 18 |  |  |
| Mika | 11 | 13 | 12 | 16 | 17 | 15 | 13 | 0 | 0 | 0 | 175 | 154 | 16 |  |  |
| Kaelen | 16 | 17 | 15 | 18 | 14 | 16 | 15 | 0 | 50 | 0 | 230 | 180 | 18 |  |  |
| Tharn | 36 | 7 | 32 | 10 | 8 | 12 | 30 | 0 | 0 | 25 | 500 | 364 | 13 |  |  |
| Human baseline | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 0 | 0 | 0 | 150 | 120 | 15 | 250 | 85 |

The HP to carry_kg columns are the values the spec states (§7.1, §1.2); blank = the spec states none.

## Stated results

| check | expected | spec ref |
|---|---|---|
| scenario_a_hit_pct | 69 | §7.2 A step 1 |
| scenario_a_raw_damage | 46 | §7.2 A step 1 (raw = STR + weapon; the spec never defines raw damage) |
| scenario_a_barrier_after | 204 | §7.2 A step 1 |
| scenario_a_overseer_hp_after | -155 | §7.2 A step 2 |
| scenario_b_evasion_pct | 29.5 | §7.2 B |
| scenario_b_net_damage | 29.17 | §7.2 B |
| barrier_cooldown_ticks | 120 | §2.2 "12 seconds (120 engine ticks)" |

## Declared rules

| rule | spec says | spec ref |
|---|---|---|
| hp_zero | unconsciousness, biological collapse, structural destruction, or death | §2.1 |
| round_seconds | 6 | §3.3 temporal bridge |
| cooldown_seconds_per_tp | 0.6 | §3.3 cooldown conversion |
| real_time_bridge | yes | §3.3 |

## Arena settings

Experimental choices the owner has not settled; the arena match reads them. Not gameplay decisions.

| setting | value | options | note |
|---|---|---|---|
| initiative | agi_desc | agi_desc, listed | higher AGI acts first |
| initiative_tie | seeded_random | seeded_random, listed | equal AGI: seeded roll |
| resist_combination | sequential | sequential, additive, highest | element resist with WIL magic resistance; sequential is order-independent |
| evasion_roll | no | yes, no | the spec has both P_hit (vs AGI) and E_chance (AGI again); yes = roll both |
| crit_applies | raw | raw, net | critical multiplier before armor (raw) or on the final amount (net) |
| armor_applies_to | physical | physical, magic | comma list |
| con_mitigation_applies_to | physical | physical, magic | comma list (spec: "Net Physical Damage") |
| turn_cap | 50 | any whole number | match ends as a draw after this many turns |

