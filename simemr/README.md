# SimEMR: simulated legacy hospital EMR (fictional data only)

A local test bed that imitates a legacy browser-based record system and serves the synthetic patients in `patients/`.
No real vendor, hospital or product is imitated.

## Run

    python3 simemr/server.py --patients patients --skin A --level 2 --seed 1 [--eval] [--port 8080]

Open http://127.0.0.1:8080/ (redirects to the chosen skin; `/a/`, `/b/`, `/c/` are all always mounted).
Search by name or fake ID. At level >= 3 log in as `demo` / `demo`.

| flag | meaning |
|---|---|
| `--skin A/B/C` | default skin for `/` |
| `--level 0..4` | difficulty, cumulative (see DESIGN.md) |
| `--seed N` | layout, pagination, latencies, which docs are scans/noisy: all deterministic per seed |
| `--mess 0..3` | the mess layer (default 0): 1 free text, 2 messy markup, 3 hostile widgets (cumulative; see DESIGN.md) |
| `--eval` | enables `/__eval/<PID>` (ground_truth + spans) and `/__debug/stats` |
| `--latency-scale X` | multiplier on the level-3 200-1500 ms latency (0 = off, used by the tests) |
| `--idle-timeout S` | idle seconds before the fake session timeout (default 600) |
| `--logdir DIR` | per-session request logs, `DIR/<session>.jsonl` (default `logs/`) |

Any patient folder works (`generate_patients.py --n N --seed S --out DIR`, then `--patients DIR`).

## Corpus (free text and decor)

`simemr/corpus/*.json` is filler text written **offline** by a local LLM (`python3 simemr/gen_corpus.py --url http://127.0.0.1:8080/v1 --model <id>`,
any OpenAI-compatible server; thinking off, temperature 0.7-0.95 with `min_p`; output is filtered to Hebrew/English only, no URLs/IDs, no markup in free
text). The server only reads the saved files, so runs stay deterministic per seed. Prompts forbid labs, drugs, diagnoses, injuries and surgeries so the
filler never contradicts `ground_truth`. Without the corpus, `--mess 1+` still works but has no free text.

## Design notes

- Standard library only for the server. **Pillow is optional**: needed only for level-4 scanned (image-only) documents.
- The UI never reads `ground_truth` or `spans`. The lab grid, medication list and diagnosis list are *parsed from the
  documents' own text* (three lab vendor formats; latest nephrology visit for meds/diagnoses). Lab names and units
  stay as each vendor wrote them (no normalization). `relevance` is not shown either.
- Pagination is keyset (opaque cursor, `after=`), never offsets. Lists are newest first.
- "Last 3 months" (level >= 2) is measured back from the patient's newest document, so results do not depend on today's date.
- Logs: one JSON line per request (`kind` = page / xhr / img; static assets are not logged). `/__debug/stats` aggregates
  documents, displayed lab rows and request counts per patient, to measure the cost of a manual review.

## Tests

    python3 -m venv .venv && .venv/bin/pip install pillow playwright pytest
    .venv/bin/pytest tests -q          # uses the installed Chrome (channel="chrome")

`SIMEMR_ONLY=B:1,C:2` runs a subset; `SIMEMR_PID=P005` picks the patient. Each skin x level case searches the patient,
reaches the oldest document and the cumulative lab grid, and asserts that no response contains `ground_truth`, `spans`,
`relevance` and similar markers.
