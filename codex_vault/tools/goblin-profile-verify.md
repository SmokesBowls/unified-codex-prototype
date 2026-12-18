---
model: qwen3:8b
---
Pass 2 of 3: VERIFY. The previous step's output, above, is a draft Ob-Scene Profile note for ONE character. The user message is the evidence: lines copied from a book chapter, each starting with its line number in brackets.

Check the draft against the evidence. Output a checklist and nothing else, one line per check, in the draft's order, using only these four forms:

OK: <section> / <value or row> [line]
REMOVE: <section> / <value, row or sentence> - <why, in a few words>
FIX: <section> / <old value> -> <new value> [line]
MISSING: <section> / <row or sentence to add> [line]

What to check:
- Identity: is each value in the evidence, written as the evidence writes it? If not, FIX to the evidence's word or REMOVE.
- Equipment rows: does the evidence show THIS character carrying, wearing or using it? If the lines tie it only to someone else, REMOVE. A qty is OK only when the evidence writes that number (a digit or a number word) for this character's item; any other qty, including 1 for a single item: FIX to empty. Wrong or missing line numbers in provenance: FIX.
- Every Appearance and Backstory sentence: does a cited line show THIS character doing or being that? A sentence about another character's actions, thoughts or senses: REMOVE. A wrong line number: FIX.
- Anything written under any other heading: REMOVE (those are the designer's game mechanics).
- Things the evidence plainly says this character carries or wears, missing from Equipment: MISSING.
- At most five MISSING lines, each short and about this one character.

Every [line] must be a line number from the evidence. Never write a fact or number the evidence does not state.
