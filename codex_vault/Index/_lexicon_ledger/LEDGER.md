---
index_kind: lexicon ledger
ids: temporary (unofficial Lexicon ledger)
token_stream_sha256: 809719777fc33caed68a43527f02055378d0d6535342a0e0dea51b178abd4b12
tags:
- codex/index
---

# Lexicon ledger (unofficial, temporary ids)

The ledger every note in `Index/` cites: an id such as `the_ragnarok/highland_giants#w6822occ3` resolves through
`chapters/<chapter key>/occurrences.tsv` to a line and character span of the source chapter.

- Source: `~/Downloads/obsidianburdenNov25` (`book_NN_*/NNN_*.md`, 103 chapters); each chapter's sha256 is in `manifest.json`.
- Built by EngAIn `tier3/lexicon` (tokenizer `lexicon-1`, contract `engain.lexicon.ledger.v1`), first built 2026-12-14.
- Copied byte for byte from the session scratchpad on 2026-12-18 so it survives cleanup. Not regenerated, not renumbered.
- The ids are temporary: stable only within this ledger build, not official identifiers.
- Do not rebuild over this folder. If a chapter's sha256 no longer matches the source, its ids are stale for that chapter;
  a rebuild in `--mode append` keeps existing word ids, but occurrence numbers follow the text.

Use it as `--ledger codex_vault/Index/_lexicon_ledger` with the chapter-index tools.
