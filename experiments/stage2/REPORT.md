---
kind: experiment (Stage 2 overall report)
ids: temporary (unofficial Lexicon ledger)
basis: mechanical joins plus model readings (qwen3.5:9b), unreviewed
---

# Stage 2 · overall report

Discovery, description, inventory and context reading per chapter; novel-wide retrieval of every discovered subject. Model readings are evidence to review, not decisions. Detail per chapter: `index/<chapter>/<NNN> context.md`; additional semantic information: `SEMANTIC_FINDINGS.md`.

## Chapters processed

103 ledger chapters (excluded by the ledger: book_10_infernal_vigil/058_paradox_engine.md, book_15_legends_and_gods/079_factions_and_friction.md, book_15_legends_and_gods/079_mages_awakening.md).

| Step | Done or reused | Failed | Not run |
|---|---|---|---|
| discovery | 103 | 0 | 0 |
| description | 103 | 0 | 0 |
| inventory | 103 | 0 | 0 |
| reading | 103 | 0 | 0 |

## Subjects discovered

7947 discovery entries (1725 named) grouped into 7093 chapter subjects (5066 place subjects read by the model); 4620 distinct subject keys novel-wide, 1883 of them occurring in more than one chapter. Types: {'region': 1106, 'material': 1337, 'terrain': 2112, 'structure': 2526, 'not_place': 819, 'ambiguous': 42, 'none': 5}. Discovery lines left incomplete (cut-off replies): 3.

## Occurrences retrieved

In their own chapters: 27036 (Pass 1 cited 10156, text match only 10687, missing 6193). Novel-wide: 109177, of which 82141 are in chapters whose discovery did not find that subject.

## Agreements and discrepancies

- Usage of own-chapter occurrences (model): place 13037, figurative 1561, adjective 215, other 512, unclear 2, not labelled 0.
- Pass 2 details judged against the subject's own text: yes 7926, no 13214, unclear 1, not judged 187.

## Missed descriptions

4435 descriptive phrases (appearance, surroundings, spatial) the reading found in a subject's own paragraphs that Pass 2 did not give that subject. Examples:

- book_of_genesis/the_ethereal_vigil · dimensional strata: “vrill currents flowing between dimensional strata” (book_of_genesis/the_ethereal_vigil#w92)
- book_of_genesis/the_ethereal_vigil · dimensional strata: “picking up complexity as it went” (book_of_genesis/the_ethereal_vigil#w1005)
- book_of_genesis/the_ethereal_vigil · continental masses: “Water coverage approximately seventy-two percent” (book_of_genesis/the_ethereal_vigil#w208)
- book_of_genesis/the_ethereal_vigil · continental masses: “Two major continental masses emerging at opposing poles” (book_of_genesis/the_ethereal_vigil#w215)
- book_of_genesis/the_ethereal_vigil · continental masses: “Volcanic activity decreasing” (book_of_genesis/the_ethereal_vigil#w223)
- book_of_genesis/the_ethereal_vigil · continental masses: “Biological precursors detected in thermal vents and tidal pools” (book_of_genesis/the_ethereal_vigil#w226)
- book_of_genesis/the_ethereal_vigil · continental masses: “One thousand Nephoretti” (book_of_genesis/the_ethereal_vigil#w621occ2)
- book_of_genesis/the_ethereal_vigil · continental masses: “Enough to establish presence across both continental masses” (book_of_genesis/the_ethereal_vigil#w862)

## Incorrect attributions

13214 Pass 2 details the reading judged not stated about the subject. Examples:

- book_of_genesis/the_ethereal_vigil · ethereal realm: “throughout the library” (book_of_genesis/the_ethereal_vigil#w946)
- book_of_genesis/the_ethereal_vigil · ethereal realm: “where the Veil grew thin enough for thought to pass through and become form” (book_of_genesis/the_ethereal_vigil#w29occ10)
- book_of_genesis/the_ethereal_vigil · dimensional strata: “quantum foam” (book_of_genesis/the_ethereal_vigil#w150occ2)
- book_of_genesis/the_ethereal_vigil · dimensional strata: “fundamental magical energy” (book_of_genesis/the_ethereal_vigil#w755occ3)
- book_of_genesis/the_ethereal_vigil · dimensional strata: “connected all realms” (book_of_genesis/the_ethereal_vigil#w1007)
- book_of_genesis/the_ethereal_vigil · veil: “like cosmic gears” (book_of_genesis/the_ethereal_vigil#w32occ2)
- book_of_genesis/the_ethereal_vigil · veil: “friction was immediate and violent” (book_of_genesis/the_ethereal_vigil#w188occ4)
- book_of_genesis/the_ethereal_vigil · veil: “Higher frequency consciousness grinding against lower frequency reality” (book_of_genesis/the_ethereal_vigil#w1014)

## Classification conflicts

- Within a chapter, variants of one key typed differently: 216 (e.g. book_of_genesis/the_ethereal_vigil tiamat's oceans: “Tiamat's oceans” material/terrain; book_of_genesis/the_convergence earth: “the earth” material, “Earth” region; book_of_genesis/the_convergence island: “the island” region/terrain).
- Across chapters, one key typed differently: 298 (e.g. abyssal grotto: ['region', 'structure']; aeon keepers: ['not_place', 'region']; aetherhold: ['region', 'structure']; aetheric coil: ['not_place', 'structure']; air: ['material', 'not_place', 'terrain']).

## Identity ambiguities

- 1883 subject keys occur in several chapters; a shared key is not a shared entity.
- 82141 novel-wide occurrences sit in chapters whose discovery did not find the subject (another place of the same name, a non-place use, or a discovery miss).
- 219 alias statements (another name the text uses for a subject), kept as evidence only. Examples:

- book_of_genesis/the_convergence · falling stars: “falling stars” (book_of_genesis/the_convergence#w1134occ2)
- age_of_servitude/the_first_coming · genesis chambers: “primary manufacturing complex” (None)
- age_of_servitude/the_first_coming · genesis chambers: “breeding facilities” (None)
- age_of_servitude/the_first_coming · genesis chambers: “command centers” (None)
- age_of_servitude/the_needle_construction · ocean: “ocean Giants” (age_of_servitude/the_needle_construction#w1255occ3)
- age_of_servitude/the_needle_construction · massive crystalline tower: “the "Needle” (age_of_servitude/the_needle_construction#w20occ114)
- age_of_servitude/queens_assessment · forest: “forest-integrators” (age_of_servitude/queens_assessment#w1413)
- the_reckoning/stalemate_departure_the_first_coming · structure: “Underlying structure” (the_reckoning/stalemate_departure_the_first_coming#w4209)

## Additional semantic information

2137 statements: former_state 427, function 1234, guardian 79, inhabitant 192, rule 205. All in `SEMANTIC_FINDINGS.md`.

## Processing failures and unresolved findings

- Step failures: 95
  - book_of_genesis/first_contact reading: earth coastline landing beach: retrieval found no occurrence of the key in its own chapter
  - book_of_genesis/first_contact reading: treeline boundary: retrieval found no occurrence of the key in its own chapter
  - book_of_genesis/first_contact reading: treeline: retrieval found no occurrence of the key in its own chapter
  - book_of_genesis/first_contact reading: earth coastline shallows: retrieval found no occurrence of the key in its own chapter
  - book_of_genesis/first_contact reading: earth coastline shallows and beach: retrieval found no occurrence of the key in its own chapter
  - book_of_genesis/first_contact reading: earth coastline beach and shallows: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: first pyramid collapse: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: pyramid site: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: first 50ft sandstone step-pyramid: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: mountain obelisks: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: island mountain peak: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: first 30ft singing granite obelisk: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: coastal cliff face: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: garden basin: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: valley pyramid site: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: tidecaller mountain interior: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: mountain core: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: central valley: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_garden_blooms reading: garden monuments: retrieval found no occurrence of the key in its own chapter
  - age_of_servitude/the_first_coming reading: high orbital position: retrieval found no occurrence of the key in its own chapter
- Reading: unverified phrases 5136, unparseable reply lines 336, cut-off replies 21; lines over the size cap not read 13805; occurrences not listed (cap) 1402; Pass 2 details not judged (cap) 187.

## Processing duration

| Step | Time |
|---|---|
| discovery | 0h 55m |
| description | 2h 26m |
| inventory | 0h 0m |
| reading | 3h 42m |
| retrieval | 0h 0m |
| total | 7h 5m |

