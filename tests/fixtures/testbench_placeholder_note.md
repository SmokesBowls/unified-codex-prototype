---
sheet-layout: Ob-Scene Test Bench
---

## Identity

```sheet
config_id: PLACEHOLDER mechanics check
purpose: PLACEHOLDER values only, to prove TP and costs work. Not balance; replace through playtesting.
schema_version: engain.gameplay_test_config.v1
aliases: 
```

## Turn points

| override | parameter | scope | target | value | original | note |
|---|---|---|---|---|---|---|
| everyone 1 TP | tp.capacity | 1 |  | 1 |  | PLACEHOLDER: early combat, one action |
| enemies 2 TP | tp.capacity | 3 | enemy | 2 |  | PLACEHOLDER: enemies may get more TP |

## Action costs

| override | parameter | scope | target | value | original | note |
|---|---|---|---|---|---|---|
| attack TP | action.basic_attack.tp_cost | 1 |  | 1 |  | PLACEHOLDER |
| heal TP | action.heal.tp_cost | 1 |  | 1 |  | PLACEHOLDER (no heal command in the runtime yet) |
| heal MP | action.heal.cost.resource.mp | 1 |  | 2 |  | PLACEHOLDER: resource.mp is a proposed id |

## Resource consumption and recovery

| override | parameter | scope | target | value | original | note |
|---|---|---|---|---|---|---|
| stamina back | resource.stamina.recovery_per_turn | 1 |  | 1 |  | PLACEHOLDER |

## Notes

Every value on this page is a test-only PLACEHOLDER that exercises the mechanics. None is approved balance.
