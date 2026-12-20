---
kind: experiment (comparative) · findings
chapter: the_ragnarok/highland_giants (036)
ids: temporary (unofficial Lexicon ledger)
reviewer: Claude (reading of the evidence; not owner-approved)
---

# Chapter 036: paragraph retrieval compared with discovery, description and inventory

## What was run

- **Paragraph retrieval** (`tools/experiments/word_passages.py`, the Mika/Mikas method):
  - It ran on 14 subjects taken from the chapter 036 location list and environment inventory.
  - It covers the owner's five containers (Echo Tower, Scorch, Crescent Mountains, Aetherhold, Akashic).
  - It also covers places Pass 1 or Pass 2 handled badly (Whispering Stone, Giant's Rock, the mountain), places with
    several names (Heartpeak, Needle Spire) and unnamed places (encampment, camp, cloud-bridge).
- **Join** (`tools/experiments/compare_retrieval.py`):
  - Every retrieved occurrence is joined to Pass 1 (discovery), Pass 2 (description) and the inventory by occurrence ID
    and line.
  - The join makes no judgements. Its output is `COMPARISON.md` and `comparison.json` in this folder, with every
    retrieved paragraph copied word for word.
- **These findings**: my reading of that evidence. Quotes are copied from the manuscript; each comes with its
  occurrence reference.
- **Mika/Mikas** (`experiments/mika_passages.md`): used as a reference for the identity questions.
- **Nothing existing was changed**: the original results, the ledger and the manuscript are untouched. No other
  chapter was processed. Novel-wide figures are counts of occurrences per chapter only.

## Totals

| Subject | Occurrences | Pass 1 model / text match only / missing | Pass 1 types | Pass 2 unread lines | Other chapters |
|---|---|---|---|---|---|
| Echo Tower | 6 | 4 / 2 / 0 | region, structure | 0 | 4 |
| Tower | 19 | 9 / 9 / 1 | region, structure | 2 | 18 |
| Scorch | 2 | 2 / 0 / 0 | region | 0 | 9 |
| Crescent Mountains | 1 | 1 / 0 / 0 | region | 0 | 4 |
| mountain | 15 | 8 / 3 / 4 | region, terrain | 5 | 49 |
| Aetherhold | 2 | 2 / 0 / 0 | region | 0 | 1 |
| Akashic | 17 | 3 / 4 / 10 | region, terrain | 13 | 16 |
| Heartpeak | 4 | 3 / 1 / 0 | structure, terrain | 1 | 1 |
| Whispering Stone | 4 | 3 / 1 / 0 | structure, terrain | 1 | 0 |
| Giant's Rock | 1 | 1 / 0 / 0 | terrain | 0 | 0 |
| cloud-bridge | 1 | 1 / 0 / 0 | structure | 0 | 0 |
| Needle Spire | 4 | 3 / 1 / 0 | structure | 1 | 4 |
| encampment | 1 | 1 / 0 / 0 | structure | 0 | 3 |
| camp | 1 | 1 / 0 / 0 | structure | 0 | 17 |

How to read the columns:

- **Model:** the discovery model cited that occurrence.
- **Text match only:** Pass 1 found the words only by surface match.
- **Missing:** the occurrence appears nowhere in Pass 1.
- **Pass 2 unread lines:** retrieved paragraph lines that the description pass never saw.

All 105 occurrences of the 14 subjects were found; none failed verification.

## Findings

### 1. Missing information: retrieval recovered descriptions that Pass 2 had

**The Whispering Stone.**
- Pass 2's status for it is *unresolved*, with zero details.
- The paragraph retrieved for it holds its description, apparently right next to the name:
  > As they approached a massive, weathered monolith etched with faint, swirling symbols – the Whispering Stone – Jorik
  > stopped. … The Stone hummed faintly
  > (`the_ragnarok/highland_giants#w12101occ2`, L58)
- The inventory already has "massive, weathered monolith" (`#w420occ2`) and "etched with faint, swirling symbols"
  (`#w4605occ3`), so nothing was lost.
- Pass 2, however, had given these words to "the peaks", "The mountain" and "the rocks", and nothing to the Stone.
- A second detail is at L76 (`#w12101occ4`): "the Whispering Stone's symbols, the Giants' own language of harmony".
- **What this shows:** the inventory (the owner's choice) kept the information. Retrieval puts the description back in
  the paragraph that names the place. The per-place pass got it wrong.

**Giant's Rock.**
- Pass 2 marked it *described*, with 9 details, all from L34 (rocky plateaus, hide tents, the glacial stream). Those
  belong to the Crescent Mountains approach two paragraphs later.
- The retrieved paragraph says something else entirely:
  > The sound alone once shattered Giant's Rock into brittle glass that powdered in the wind.
  > (`#w1399`, L32, spoken by Zaron)
- The text records the place as destroyed in the past, and the only description is of its destruction.
- **What this shows:** a Pass 2 description can be wrong, and retrieval catches it. Retrieval also brings in a fact the
  passes have no slot for: the place no longer exists.

**The Akashic Records.**
- The phrase occurs three times, but Pass 1 cited only L88. The L52 and L72 occurrences are missing, and L80 is only
  partly cited.
- At L52 it is spelled "the Akashic records", lower-case "records" (`#w259`).
- At L72 the Giant says (`#w259occ2`):
  > The Akashic Records are not mere data. They are *potential*. Unfiltered, they consume.
- This says what the Records are and what they do, which is the kind of information the description pass cannot see.

**Other lines Pass 2 never read** (it only reads the paragraphs next to the lines discovery cited), with the
retrieval result for each:

| Line | Subject | What retrieval found |
|---|---|---|
| L138 (`#w259occ15`) | Akashic | "Below that Akashic library lay the path…", a spatial relation |
| L38 (`#w717`) | mountain | "gleaming dully in the thin mountain light", an atmosphere detail |
| L94 (`#w12213occ4`) | Heartpeak | "the Heartpeak spire's deep configuration" |
| L66 (`#w3448occ7`) | Needle Spire | "knowledge of the Needle Spire you guard", which says who guards it |

### 2. Incorrect or inconsistent classification

**The same place is typed differently depending on capitalisation.**
- Pass 1 splits case variants into separate entries and types each on its own. "the Echo Tower" is *structure*
  (L10, L12) but "The Echo Tower" is *region* (L136).
- "the Whispering Stone" is typed both structure and terrain, while L58 calls it a monolith.
- Heartpeak gets three entries with two types: "The Heartpeak" (terrain), "the Heartpeak cavern" (terrain) and "the
  Heartpeak spire" (structure).

**Retrieval brings its own classification errors**, because it matches words:
- "mountain" at L62 is a simile: "Jorik moved like a mountain goat" (`#w717occ9`).
- At L84 it is a metaphor for a Giant: "Althurion watched, a silent mountain" (`#w717occ15`).
- 7 of the 10 Akashic occurrences missing from Pass 1 use the word as an adjective, not a place. Examples:
  - "Akashic substrate" (L100);
  - "Akashic pulse" (L106);
  - "Raw Akashic potential" (L96).
- Pass 1 was right to skip these. "Missing from Pass 1" therefore does not mean Pass 1 missed a place; a person or a
  classifier has to read each case.

**Classification bias in the inventory still holds:** inventory categories come from Pass 2's labels. The Whispering
Stone's "The Stone hummed faintly" is filed under atmosphere and light, its monolith under structures.

### 3. Identity ambiguities

**"Tower" is not the Echo Tower novel-wide.**
- "Echo Tower" occurs in 5 chapters; "Tower" in 19 (for example 10 in `the_vigil_of_the_anchor/not_like_this` and 7 in
  `the_discordant_pulse_south/garden_grove`).
- Inside chapter 036, L12 says "this Tower" and then "This is the Echo Tower" (`#w10880occ7`, `#w9131occ2`), so here the
  two are the same place.
- Elsewhere in the novel that equation is not safe. Retrieval by bare word would merge different towers.

**Heartpeak / Needle Spire / Spire.**
- At L78 the causeway leads down to "embedded like a splinter in the mountain's core … apex of the Needle Spire". At L80
  that becomes "the icy floor of the Heartpeak cavern" and at L86 "the Heartpeak spire".
- The paragraphs suggest that the Needle Spire and the Heartpeak spire may be the same structure, inside the Heartpeak
  cavern. The text never says so outright, so this stays open.
- "Spire" also refers to many things:
  - "The Needle Spires" (L52, plural, a network);
  - "the Star Needle Spire" (L56);
  - "an impossibly distant Spire" (L94);
  - "the newly anchored Spire node … within the Akashic pathway" (L102).

**The Akashic realm** goes by Records, records, pathway, pathways, flow, currents and library (L138). Whether these are
one place, parts of one place, or a medium rather than a place is a question for the owner's container decision. The
extraction should not decide it.

**The mountain.**
- "the mountain" and "The mountain" (7 lines) are kept apart from "the Crescent Mountains" (L34). The text never names
  which mountain the climb is on.
- Pass 2 has "the mountain" unresolved and "The mountain" described with 43 details: one place, split by capitalisation,
  with opposite results.

### 4. Identity reference: Mika / Mikas

**One spelling, two identities.**
- Mikas (`w14874`, 64 occurrences, plus `w15158` MIKAS, 1) is mostly the group "the Five Mikas":
  - 57 "Five Mikas" and 1 "FIVE Mikas", plus 1 more "Five Mikas" preceded by a quotation mark;
  - 8 "the Mikas", 6 "The Mikas" and 2 "other Mikas".
- At least once it is Mika's name without its apostrophe: "a hero's sacrifice, Mikas love"
  (`infernal_vigil/eyes_of_eternity#w14874`, L102).
- A vocabulary ID is a spelling, not an identity.

**A mention is not presence.**
- Mika is named in 4 of the subject paragraphs in the climb section (L56, L60, L66, L78), all in Geralt's thoughts:
  - "His thoughts drifted northward, beyond the peaks, to Mika." (`#w7362occ25`, L56);
  - "what does any of thos have to do with Mika? She was by the crashsite and not seen from since then..."
    (`#w7362occ26`, L60).
- She is not on the mountain. If paragraph sharing were treated as presence, she would be put in the wrong environment.
  The same caution applies to places named in dialogue (Giant's Rock, L32).

**A pronoun conflict, flagged and not resolved.**
- L136 (`#w7362occ42`): "Where Mika had marched his resurrected warriors." Mika is "she" at L60 and throughout the
  chapter.
- This is either a manuscript slip or a different referent. Only the owner can decide which.

### 5. Context that improves understanding

Retrieved paragraphs carry information that none of the three outputs has a slot for. For example:

| What the paragraph adds | Subject | Evidence |
|---|---|---|
| Former state | Giant's Rock | shattered to glass (L32) |
| Function | Akashic Records | "they consume" (L72) |
| Who guards it | Needle Spire | "you guard" (L66) |
| Who lives there | Echo Tower | "Zypher's domain" (L136) |
| Its own language | Whispering Stone | "the Giants' own language of harmony" (L76) |
| A rule of the place | cloud-bridge | "Anger? The bridge trembles. Doubt? It dissolves. Clarity? It holds." (L70) |

These are construction facts for whoever builds the environment, and they are found only by reading a whole paragraph
around a named subject.

### 6. Redundant or conflicting information

**Redundant.**
- Pass 2 had repeated details, as already reported. Across these subjects' paragraphs, the inventory holds 21–73 details
  per subject; most came from describing *other* places in the same paragraphs.
- Example: Whispering Stone, 34 details in its paragraphs, 0 from describing the Stone.
- The inventory removed the duplicate copies. Retrieval adds no new duplication, because each paragraph is stored once
  per subject.

**Conflicting.**
- Giant's Rock: described as a living landscape by Pass 2, destroyed in the text.
- The mountain: unresolved and described, as two entries for one place.
- Echo Tower: structure and region.
- Mika: she/his.

## Did the comparison prove useful?

**Yes, for checking and for identity. Not as a replacement for either pass.**

**It found things neither pass reported:**
- a wrong description (Giant's Rock);
- a missed description that the inventory held under other places (Whispering Stone);
- type conflicts caused by capitalisation;
- that the same words name several places across the novel (Tower, Spire, Akashic);
- that one spelling covers two identities (Mikas).

**Its limits:**
- Retrieval works on words. It returns figurative and adjectival uses ("mountain goat", "Akashic substrate").
- It cannot find a place that has no name or a different name: "this Tower" is found only because it shares the word.
- The "missing" and "from this subject" counts need a human reading before they mean anything.
- In this experiment, every judgement in sections 1–6 was mine.

**Joining on occurrence IDs worked:** all 105 subject occurrences lined up with Pass 1, Pass 2 and the inventory, with no
lookup by guesswork.

## Before Stage 2 (not started)

Owner decisions that change what a novel-wide run would produce:

1. **Choosing subjects across the novel.** Pass 1's named places? The owner's containers? Should case variants such as
   "The Echo Tower" and "the Echo Tower" be searched once?
2. **Figurative and adjectival hits.** Should they be kept, marked for review, or filtered? Filtering needs a classifier,
   which means a model.
3. **Novel-wide passages for common words** ("mountain" occurs in 50 chapters, "camp" in 18). Would they flood review?
   Start with named subjects only?
4. **Facts with no slot:** former state, function, guardian, inhabitant, rules. Should they be added to the inventory as
   categories (new categories were on hold), or kept only as retrieved context?
