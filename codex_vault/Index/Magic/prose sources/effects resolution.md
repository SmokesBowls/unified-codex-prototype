---
index_kind: magic prose
source: Magic Library Organized/07 Effects and Resources/effects resolution.txt
source_sha256: f1f21a2acfc33ca11d143ffc8f5813ef926c40fc424f5b87a663a9e35dea8bb5
index_basis: read by Claude (prose; no fields to parse)
ids: temporary (unofficial Lexicon ledger)
tags:
- codex/index
---

# effects resolution

**Kind:** engine design note (effect resolution contract)

'Most gameplay is effects, not damage.' Defines EffectInput → EffectResult; resolves which effects exist, not when they tick.

Reading notes, kept apart from the parsed [[magic index]]. Quotes are the source's words; numbers are placeholders. Not approved, owned or playable.

## Named in this source

- **scope** (L5): Status effects / Flags / Timers (described, not scheduled) / Stacks, refresh rules, exclusivity
- **EffectInput** (L12): effect_id, targets[], intensity, duration, context, state_snapshot
- **EffectResult** (L23): applied_effects[], rejected_effects[], conflicts[]
- **invariants** (L28): Order-independent • Side-effect free • No ticking • No scheduling

## Notes

- Design for the engine, not lore: belongs beside the Task 6 effect-lifecycle decision (effects persist by default, per-effect expiry).
