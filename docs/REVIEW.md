# Review pack: Phase 0 + Phase 1 (rules baseline, raw-text mode)

Everything below was run; nothing is projected. Synthetic data only.

## 1. What was and was not done

| Item | Status |
|---|---|
| Phase 0: scorer (labs, historical dates, meds, events, dx) | Done, raw-text mode |
| Phase 0: Playwright / SimEMR end-to-end scoring | **Not done** (SimEMR not available, by instruction) |
| Phase 0: patient split + template holdout | Done (`data/dev` vs `data/test`) |
| Phase 1: lexicons, patterns, dedup, merge with source links | Done |
| Phase 1: crawler | **Not done** (by instruction) |
| Phase 2 (organizer UI), Phase 3 (model), `SECURITY.md` | **Not started** |

## 2. Files to review

| File | Lines | What it is |
|---|---|---|
| `extractor/lexicon.mjs` | 85 | Lab aliases, units and conversions, month names, event types and relevance, ICD groups |
| `extractor/dates.mjs` | 57 | Date expressions to structured specs; document header date |
| `extractor/labs.mjs` | 133 | Number-centric lab extraction, fuzzy names, history blocks `(was X on <date>)` |
| `extractor/clinical.mjs` | 162 | Document type, medications, diagnoses, events, CKD stage |
| `extractor/patient.mjs` | 181 | Date resolution against the record, dedup/merge with all sources, medication timeline, event merge |
| `extractor/data/drugs.json`, `dx.json` | n/a | Drug lexicon (from generator catalogue), diagnosis lexicon (from **dev** ground truth) |
| `eval/score.mjs`, `run_raw.mjs`, `errors.mjs`, `missed_names.mjs` | 106 / 20 / 27 / 18 | Scorer, runner, error dumps |
| `eval/results_dev.json`, `results_test.json` | n/a | Raw metric output behind every number here |
| `eval/REPORT.md` | n/a | Full report with caveats |
| `generate_patients.py` | n/a | Edited: `--variety`, `--holdout` (default output unchanged, checked with `diff`) |

Reproduce:
```
node eval/run_raw.mjs data/dev  --json eval/results_dev.json
node eval/run_raw.mjs data/test --json eval/results_test.json
node eval/missed_names.mjs data/test
```

## 3. Data

| Set | Patients | Documents | Generator flags | Use |
|---|---|---|---|---|
| `data/dev` | 200 | about 3,000 | `--variety --seed 101` | All rule development; dx lexicon source |
| `data/test` | 100 | about 1,500 | `--variety --holdout --seed 202` | Scored once, no tuning. Contains phrasings that exist only here |

## 4. Results

| Metric | Dev | Test |
|---|---|---|
| Labs P / R / F1 | 0.850 / 0.875 / 0.862 | 0.828 / 0.771 / 0.798 |
| Lab values in ground truth (n) | 18,179 | 8,634 |
| Mention recall: lab reports | 1.000 | 0.847 |
| Mention recall: visit notes, main | 1.000 | 0.852 |
| Mention recall: visit notes, historical | 0.998 | 0.872 |
| Value correct when found | 1.000 | 1.000 |
| Date exact: lab reports | 1.000 | 0.847 |
| Date exact: visit notes, main / historical | 0.852 / 0.895 | 0.688 / 0.766 |
| Date exact: discharge letters | 0.337 | 0.281 |
| Meds active at end P / R | 0.999 / 1.000 | 0.998 / 1.000 |
| Med starts (n): window / point ≤30 d | 290: 0.928 / 1.000 | 138: 0.913 / 1.000 |
| Med stops (n): window / point ≤30 d | 132: 1.000 / 0.871 | 68: 0.985 / 0.868 |
| Median window width, start / stop (days) | 14 / 61 | 14 / 75 |
| Events recall / relevance acc. | 0.993 / 1.000 | 0.996 / 1.000 |
| Diagnoses (ICD) recall / relevance acc. | 1.000 / 1.000 | 1.000 / 1.000 |
| CKD stage at last visit | 0.99 | 1.00 |
| Runtime | 1.3 s | 0.7 s |

Historical values, exact date (within-month in brackets):

| Phrase | Dev n | Dev | Test n | Test |
|---|---|---|---|---|
| Full day | 1325 | 1.000 | 716 | 0.853 |
| Day without year | 269 | 1.000 | 104 | 0.913 |
| Month + year | 1186 | 0.806 (0.994) | 587 | 0.678 (0.884) |
| Month without year | 274 | 0.799 (1.000) | 107 | 0.636 (0.850) |
| "בבדיקה הקודמת" | 225 | 0.822 (0.973) | 105 | 0.790 (0.886) |
| Approximate | 111 | 0.730 (0.802) | 103 | 0.621 (0.680) |

## 5. Findings

1. **Holdout loss is lexicon coverage.** Test missed mentions were all held-out lab names, each missed every time (for example `אשלגן בסרום` 355/355, `המוגלובין (Hb)` 219/219, `Kalium`, `Natrium`, `PO4`, `White cells`, `Urea nitrogen`). Known names were always read correctly.
2. **Month-only dates cannot always be resolved to a day**, because the draw may not appear in any lab report. The extractor now reports the month only (`YYYY-MM`, precision `month`) and never a made-up day. This is a limit of the record, not a parsing bug. **Superseded numbers: see `eval/DELTAS.md` for the current scores.**
3. **Discharge-letter labs** use the discharge date from the header; the admission date is not in the text.
4. **Diagnosis precision is deliberately not reported:** the ground truth omits CKD stage codes and S/P event codes that the notes list.

## 6. Caveats that affect trust

- Drug and diagnosis lexicons are built from the generator catalogue and dev ground truth, so medication, event and diagnosis scores are optimistic about unseen terms.
- One author wrote the generator, the holdout variants and the rules. No tuning on test, but the date rules are generic because I knew which formats exist. Real hospital text will be harder.
- Ground truth start dates before the first document, and all baseline starts, are excluded from medication-event scoring.
- Medication point estimates use heuristics (7-day acute course, midpoint between visit lists). Window recall looks better when windows are wide.
- Transient hospital drugs (ceftriaxone, enoxaparin, amoxicillin, colchicine, oxycodone) are excluded from the chronic list because the ground truth excludes them.
- Event matching is by type and year (or within 60 days).
- A sub-agent was used briefly. It only applied the number-regex fix and a `labs.mjs` edit for names ending in a digit (`tCO2`, `HCO3`) plus an `admission` flag that the patient step does not yet use. Everything else, including all scoring and this pack, I ran and checked myself. Worth a quick read of `labs.mjs` lines 85–107.

## 7. Questions for you

1. Month-only dates are now emitted as `YYYY-MM` (and ranges as `lo..hi`): is "Nov 2025" / "about 2 weeks before 18 Nov" the display you want in the UI?
2. Is the first Phase 3 target the lab-name misses (a tagger) or a larger lexicon? The error analysis points mostly at coverage.
3. Do you want diagnoses scored against ICD only, or against names too?

## 8. Deep-dive pack (`docs/review_pack/`, generated by `node eval/make_review_pack.mjs`)

| File | What you will see |
|---|---|
| `01_correct_historical_examples_dev.md` | Real note text with the "(was X on <date>)" part, the parsed result, ground truth. At most 2 per date-phrase type |
| `02_wrong_dates_dev.md` | Value right, date wrong, with the text, GT date, extractor date and how the extractor got it. Now shows only the remaining wrong dates under the precision-aware rule |
| `03_missed_mentions_test_holdout.md` | The held-out lab names that were not extracted, with context |
| `04_patient_walkthrough_P001.md`, `05_..._P002.md` | One whole patient: every narrative lab mention with resolved date and GT match, medications (pred vs GT with windows and source), events, diagnoses, CKD stage |
| `06_medication_events_dev.md` | 60 start and 60 stop events: GT date, predicted point and window, source, in-window and within-30-day flags |
| `07_event_misses.md` | Every missed or wrongly dated event, dev and test |
| `per_patient_scores.csv` | Lab precision and recall for each of the 300 patients, to find outliers |

New finding from file 07: **`dialysis_start` is the only event type the rules miss** (8 patients: 6 dev, 2 test). One case (P067) is dated 2026-07-20 against a true 2025-06-18; the other seven are missing entirely. I have not yet looked at why, so the cause is unconfirmed. It matters before Phase 2, since the header must show dialysis status.
