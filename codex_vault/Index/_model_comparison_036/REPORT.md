---
index_kind: model comparison
chapter: the_ragnarok/highland_giants
tags:
- codex/index
---

# Chapter 036 model comparison (2026-12-18)

Same prompts (locations `prompt_sha` in each run's settings; spatial 6cc85df27f62), chunks, batches, candidates and
labels; thinking off; only model, temperature and presence_penalty differ. Raw replies: `<run>/raw_responses.jsonl`;
model digest, options and wall time: `<run>/run.json`; all metrics: `comparison.json`
(`tools/chapter-index/model_eval_compare.py`). Answer keys (`answer_key_*.json`) are Claude's reference readings, not
owner-reviewed. Buzz (CPU transcription) ran during the qwen3:8b, qwen3.5:9b and the start of the deepseek-r1 run.

| | qwen3:8b T0.7 pp1.5 (run 2) | qwen3:8b T0 pp0 | qwen3.5:9b T0 pp0 | deepseek-r1 T0 pp0 |
|---|---|---|---|---|
| Spatial regressions passed | 1/4 | 0/4 | 2/4 | 2/4 |
| Spatial key: labels / contexts | 30/46 · 24/41 | 30/46 · 25/41 | **36/46 · 33/41** | 24/46 · 24/41 |
| Unclassified | 44 | 17 | **2** | 50 |
| Unparsed reply lines | 44 | 17 | **2** | 10 |
| Unauthorized spatial labels/contexts | 69 | 20 | **2** | 10 |
| Location entries scored / wrong | 144 / 25 | 116 / 31 | **114 / 8** | 75 / 12 |
| Location unverified evidence | 46 | 218 | **18** | 122 |
| Truncated calls (loc / spatial) | 1 / 0 | 1 / 0 | 1 / 0 | 5 / 1 |
| Incomplete location lines | 140 | 142 | 54 | 34–52, 54–60, 70–78, 96–113, 146 |
| Model seconds (loc / spatial) | 202 / 106 | 236 / 167 | 196 / 99 | 587 / 540 |
| Hidden thinking (chars) | 0 | 0 | 0 | 147,561 (ignores think=false) |
