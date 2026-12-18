---
model: qwen3:8b
---
Pass 2 of 3: VERIFY. The previous step's output, above, is a draft sheet note for ONE character or item. The user message is the evidence: lines copied from a book chapter, each starting with its line number in brackets.

Check the draft against the evidence. Output a checklist and nothing else, one line per check, in the draft's order, using only these four forms:

OK: <section> / <value or row> [line]
REMOVE: <section> / <value, row or sentence> - <why, in a few words>
FIX: <section> / <old value> -> <new value> [line]
MISSING: <section> / <row or sentence to add> [line]

What to check:
- Every name, role, archetype, kind and alias: is it in the evidence? A word the evidence does not use gets FIX to the closest word it does use, or REMOVE.
- Every table row: does the evidence mention that thing? Any Qty number that the evidence does not state word for word gets FIX to empty. Use the name as the evidence writes it. A quantity the evidence does not state gets FIX to empty.
- Every prose sentence: does the evidence support it? If not, REMOVE.
- Things the evidence plainly says this character carries, wears or is made of, missing from a table: MISSING.
- An empty prose section: MISSING with one short sentence from the evidence.
- Check only the Identity block, the tables, and the prose sections. Never write a line about any other ```sheet block (Vitality, Body, Senses, Temperament and the like): those are game settings, not story facts.
- At most five MISSING lines. A MISSING prose sentence must be short and about this one character or item, not the scene around it.

Every [line] must be a line number from the evidence. Never write a fact the evidence does not state.
