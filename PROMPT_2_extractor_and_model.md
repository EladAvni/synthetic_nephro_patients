# Prompt for Claude Code #2: the "librarian" (extraction + organization + small local model)

Paste everything below the line into Claude Code, in the same project as SimEMR (prompt #1) and `patients/`.

---

## Goal

Build a tool that runs **entirely inside the browser**, on top of a legacy hospital EMR (here: SimEMR), and does two things:

1. Gathers one patient's context from all screens.
2. Organizes it as a librarian would: a timeline, labs grouped across vendors with trends, grouping by condition, and old or unrelated history collapsed.

Hard constraints:

- **No data leaves the machine.** Make no network calls except to the EMR's own origin and to a local or intranet file server that holds the model files.
- **No persistence of patient data.** Do not use localStorage, IndexedDB, cookies or files for patient data. Everything lives in memory and disappears when the tab or panel is closed.
- Must run on old hospital PCs (assume 4 GB RAM and a slow CPU, no GPU) in a modern-ish Chrome or Edge.
- Keep the code small and readable, so a hospital IT or security team can review it.
- Use only open licenses, and list them.
- This is a navigation aid, not clinical decision support: every displayed item must link back to its source document and position.

## Data you have

`patients/<PID>/patient.json` contains `documents[].text` with `spans` (character offsets labeled LAB_NAME, LAB_VALUE, LAB_UNIT, DATE, DRUG, DOSE, DIAGNOSIS, ICD, EVENT, CKD_STAGE, VITAL). Spans of one lab mention share a `group`, and `gt_ref` links to `ground_truth.labs` (`test@date`). `ground_truth` also contains medications with start and stop dates, diagnoses with relevance, and events with relevance (`renal` / `related` / `unrelated`). Use `generate_patients.py` to make more data, and **edit it to add variety** (more phrasings, typos, missing spaces such as `ldl-142`, other date formats).

## Phase 0: evaluation harness (build it first)

- Write a scorer that compares extractor output with `ground_truth`:
  - **Labs:** precision and recall on (canonical test, date, value). A value matches within rounding after unit conversion.
  - **Historical values:** accuracy of resolving relative dates ("באוגוסט", "ב01/11", "לפני כחצי שנה", "בבדיקה הקודמת") against the document date.
  - **Medications:** whether the active-at-end list and the start/stop events match.
  - **Events and diagnoses:** recall, and accuracy of the relevance label.
- Run the scorer in two modes:
  - On the raw document texts.
  - End to end in SimEMR with Playwright: load the bookmarklet, let it crawl, then score against `/__eval/<PID>`. Do this for every skin and level.
- Split by patient. Also keep a **template holdout**: some phrasing variants from the generator appear only in the test set, so we measure generalization, not memorization.

## Phase 1: rules baseline (plain JavaScript, no model)

- **Lexicons:**
  - Lab synonyms in Hebrew and English, mapped to canonical tests, with unit conversion (µmol/L↔mg/dL creatinine, g/L↔g/dL Hb, mmol/L↔mg/dL glucose and calcium, and so on).
  - Drug names, brand↔generic, mapped to an indication.
  - An ICD prefix → condition group map.
- **Patterns:** name + value + optional unit; the "(היה X ב...)" history pattern; Hebrew month names; date formats.
- **Crawler:** for each skin, discover the patient's pages (tabs, pagination, frames, popups, lazy lists) by following the EMR's own links and XHRs within the same origin. Respect latency: add retries and a concurrency limit of 2.
- **Dedup:** the same value can appear in a lab report and in a visit note. Merge it, and keep all source links.
- Record the baseline scores before going further.

## Phase 2: the organizer UI (the part she actually sees)

An overlay panel injected by the bookmarklet, in Hebrew RTL, with:

- **Header:** primary renal diagnosis, CKD stage and albuminuria stage, dialysis or transplant status.
- **Labs:** one row per canonical test across all vendors, with the latest value, a sparkline trend and the delta from the previous value. Abnormal values are highlighted. Clicking a value opens the source.
- **Medications:** an active list, plus recent changes (started or stopped in the last 6 months). Flag drugs that matter for kidney function (NSAIDs, metformin with low eGFR, ACEi/ARB, SGLT2i, dose-adjusted antivirals).
- **Timeline:** events grouped by relevance. Renal and related events are shown; unrelated ones (cataract, dental, an old car accident) are collapsed under "היסטוריה כללית".
- **Recency rules** with editable thresholds in the panel (not saved): for example, labs older than 12 months are collapsed unless abnormal, and acute events older than 2 years are collapsed.

## Phase 3: a small model, only where the rules fail

Do this only after the error analysis from Phase 1 shows where the rules break (expected: historical values in free text, unusual phrasing, mixed Hebrew/English).

- **Task:** token classification (BIO tags from the `spans` labels). Add simple mention linking (name↔value↔date in the same `group`): a light pairwise classifier, or rules over the model's tags.
- **Base model:** a small Hebrew or multilingual encoder. Check the current options and licenses before choosing, for example the DictaBERT family, AlephBERT, or a small multilingual model. Prefer the smallest one that reaches the target scores.
- **Training data:** generated patients (thousands), with augmentation such as typos, spacing, code-switching and unit variants. Keep the template holdout for evaluation.
- **Export:** ONNX with int8 quantization. Run in the browser with transformers.js or onnxruntime-web (WASM, CPU only). Target under 150 MB on disk, and under 2 s per typical document on a CPU throttled 4× in Chrome DevTools. Measure peak memory.
- **Hybrid inference:** run rules everywhere, and call the model only on free-text segments where the rules found unresolved numbers or dates.
- **Report:** compare rules-only and hybrid for each metric, skin and level. Include latency and memory, and give a short error analysis.

## Deliverables

- `extractor/`: the rules engine, crawler, organizer UI and bookmarklet loader (the bookmarklet only loads a script from the local or intranet server).
- `model/`: training scripts, the exported ONNX files and the browser inference wrapper.
- `eval/`: the scorer, the Playwright runs and `REPORT.md` with the tables.
- `SECURITY.md`: one page for hospital IT. It covers what the tool reads, that nothing is stored or sent, which files are served from where, and the licenses.

Work in order, Phase 0 → 1 → 2 → 3, and show me the Phase 1 scores before starting Phase 3.
