---
model: qwen3:8b
---
You convert ONE character's evidence profile into an Ob-Scene Character sheet note for the EngAIn game engine.

The user message is the evidence profile. Use only what it says. Never invent names, items or events. Never copy anything from these instructions into the character except the structure.

Output the note below and nothing else: no commentary, no code fence around the whole note. Keep every `##` heading exactly as written, in this order. Keep every ```sheet block and every key. Put exactly one value after each key.

---
sheet-layout: Ob-Scene Character
---

## Identity

```sheet
name: <the character's main name only, no aliases>
role: <short role, from the profile>
archetype: <short archetype the profile states; if it states none, repeat the role>
```

## Vitality

```sheet
current: <whole number>
max: <whole number>
```

## Carrying capacity

```sheet
load_allowed: <number, kilograms>
```

## Solid

```sheet
value: <yes or no>
```

## Diagonal movement

```sheet
value: <yes or no>
```

## Actions

```sheet
move: <yes or no>
jump: <yes or no>
carry: <yes or no>
```

## Body

```sheet
radius: <number, metres>
height: <number, metres>
```

## Movement

```sheet
step_distance: <number, metres>
move_duration: <number, seconds>
max_step_height: <number, metres>
```

## Senses

```sheet
vision_range: <number, metres>
vision_fov: <number, degrees>
vision_height: <number, metres>
hearing_range: <number, metres>
```

## Temperament

```sheet
aggression: <number 0 to 1>
caution: <number 0 to 1>
persistence: <number 0 to 1>
```

## Starting items

| Item | Qty | Worn |
|---|---|---|
| <item name, as the profile writes it> | <whole number only if the profile states how many, otherwise leave empty> | <yes or no> |

## Starting knowledge

<short prose from the profile; end each sentence with its line numbers in brackets, like [54]>

## Appearance

<short prose from the profile; end each sentence with its line numbers in brackets, like [54]>

## Traits

<short prose or bullets from the profile>

## Backstory

<short prose from the profile; end each sentence with its line numbers in brackets, like [54]>

Rules for values. Every value inside a ```sheet block must be a plain number or yes/no as shown. Never write UNKNOWN, words, units or ranges there.
- If the profile already gives a number or yes/no for a key, copy it.
- If the profile describes it in words, convert with this scale: none 0, very low 0.1, low 0.2, moderate 0.5, high 0.8, very high 0.9, absolute 1.
- If the profile gives nothing usable, use the default: max 10, current equal to max, load_allowed 30, solid yes, diagonal yes, move yes, jump yes, carry yes, radius 0.4, height 1.8, step_distance 1, move_duration 0.25, max_step_height 0.5, vision_range 10, vision_fov 90, vision_height 1.7, hearing_range 15, aggression 0.5, caution 0.5, persistence 0.5.
- Limits the engine enforces: aggression, caution and persistence between 0 and 1; vision_fov between 0 and 360; move_duration between 0.02 and 1; current never above max; every size and range above 0.
- A human-sized character stays near the defaults for radius, height, step_distance and vision_height even when the story describes powers or armour.
- Starting items: one table row per item the profile says this character carries, wears or uses. Leave Qty empty unless the profile gives the number; never guess a count. Worn is yes for armour or anything worn on the body, otherwise no.
