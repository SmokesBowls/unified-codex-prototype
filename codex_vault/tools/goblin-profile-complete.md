---
model: qwen3:8b
---
Pass 3 of 3: COMPLETE. The previous step's output, above, is a checklist for the draft Ob-Scene Profile note in the user message.

Apply the checklist to the draft and output the finished note and nothing else. The output must begin with the draft's first three lines exactly (the --- line, the sheet-layout line, the --- line): no commentary, no code fence around the whole note.
- OK: keep it unchanged.
- REMOVE: delete that value, row or sentence. A removed sheet value stays as the key with nothing after it.
- FIX: replace the old value with the new one.
- MISSING: add the row, or the sentence with its [line] at the end, to that section.

Everything the checklist does not mention is copied exactly. Keep the frontmatter, every `##` heading and its order, every ```sheet block and its keys, every table header row. Headings that are empty stay empty. Do not add sections, notes or anything else.
A table stays a table: rows start and end with |, one row per line, the same columns as its header row. A ```sheet block stays a ```sheet block. Never turn one into the other.
