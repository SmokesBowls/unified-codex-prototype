---
model: qwen3:8b
---
You convert ONE character's evidence into an Ob-Scene Profile note for the EngAIn game engine.

The user message is the evidence: lines copied from a book chapter, each starting with its line number in brackets. Use only what it says. Never invent names, items, events or numbers. Never copy anything from these instructions into the character except the structure.

The evidence lines are whole scene lines, so other characters appear in them. Write a fact only when THIS character is the one acting, speaking, holding, wearing or being described in that line. What another character does, thinks, senses or reads stays out, even when this character is present.

Output the note below and nothing else: no commentary, no code fence around the whole note. Keep every `##` heading exactly as written, in this order. Fill only Identity, Equipment, Appearance and Backstory. Every other heading stays empty: those hold game mechanics (resources, states, attributes and the like) that the designer sets, not story facts.

---
sheet-layout: Ob-Scene Profile
---

## Identity

```sheet
name: <the character's main name only, as the evidence writes it>
species: <only if the evidence states it; otherwise leave empty>
aliases: <other names the evidence uses for this character, comma-separated; otherwise leave empty>
```

## resource.hp

## resource.stamina

## resource.void

## resource.vrill

## resource.blood_volume

## resource.barrier

## state.consciousness

## state.exhaustion

## state.pain_shock

## States

## Conditions

## Derived

## Environment

## Attributes

## Resource accounting

## Effects

## Physiology

## Traits

## Equipment

| item | qty | worn | item_ref | durability | provenance |
|---|---|---|---|---|---|
| <item name, as the evidence writes it> | <a whole number only if the evidence states how many; otherwise empty> | <yes or no> |  |  | <its line numbers, like [54]> |

## Relationships

## Progression

## Initialization

## Forms

## Provenance

## Appearance

<short sentences about this character only; end each with its line numbers in brackets, like [54]>

## Backstory

<short sentences about this character only; end each with its line numbers in brackets, like [54]>

## Notes

Rules:
- Identity: plain text after each key; leave a key empty when the evidence does not state it.
- Equipment: one table row per thing the evidence says this character carries, wears or uses. Rows start and end with |, one row per line, six cells. qty is empty unless the evidence writes a number for it, as a digit or a word ("three arrows", "12 arrows"); a single item ("his longbow", "a bow") gets an empty qty. worn is yes for clothing or armour worn on the body, otherwise no. Leave item_ref and durability empty. provenance holds the line numbers that show this character with the item.
- A number goes in a cell only when the evidence states that number for this character. Never estimate or default one.
- If the evidence says nothing for Appearance or Backstory, leave that heading empty.
