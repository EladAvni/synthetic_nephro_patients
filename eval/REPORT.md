# Phase 0 + Phase 1 report (rules baseline, raw-text mode)

**Scope.** Raw document texts only. The extractor sees `{id, text}`: no spans, no metadata, no ground truth.
**Not done, by instruction:** the crawler and the Playwright / SimEMR end-to-end runs (SimEMR does not exist yet). Phase 2 (organizer UI) and Phase 3 (model) have not been started.
Reproduce: `node eval/run_raw.mjs data/dev --json eval/results_dev.json` and the same for `data/test`.

## Data

| Set | Patients | Generator | Notes |
|---|---|---|---|
| `data/dev` | 200 | `--variety --seed 101` | Used for all rule development and for the dx lexicon |
| `data/test` | 100 | `--variety --holdout --seed 202` | Different patients, **plus phrasings that exist only here** (extra lab aliases, separators such as ` = ` / ` הוא `, date formats such as `15 באוגוסט 2024`, `Aug 15, 2024`, "לפני כ-N חודשים", a different typo kind). Scored once, not tuned on. |

Without the flags the generator reproduces the original `patients/` corpus identically (checked with `diff`).

## Headline results

| Metric | Dev (200) | Test / template holdout (100) |
|---|---|---|
| Labs (test, date, value): precision / recall / F1 | 0.850 / 0.875 / 0.862 | 0.828 / 0.771 / 0.798 |
| Mention recall, lab reports | 1.000 | 0.847 |
| Mention recall, nephrology visits (main) | 1.000 | 0.852 |
| Mention recall, nephrology visits (historical values) | 0.998 | 0.872 |
| Value correct given found | 1.000 | 1.000 |
| Date exactly right, lab reports | 1.000 | 0.847 (all loss is missed mentions) |
| Date exactly right, visit notes (main / historical) | 0.852 / 0.895 | 0.688 / 0.766 |
| Date exactly right, discharge letters | 0.337 | 0.281 |
| Medications active at end: P / R | 0.999 / 1.000 | 0.998 / 1.000 |
| Medication start: recall (window) / (point within 30 d) | 0.928 / 1.000 | 0.913 / 1.000 |
| Medication stop: recall (window) / (point within 30 d) | 1.000 / 0.871 | 0.985 / 0.868 |
| Events: recall, relevance accuracy | 0.993, 1.000 | 0.996, 1.000 |
| Diagnoses (by ICD): recall, relevance accuracy | 1.000, 1.000 | 1.000, 1.000 |
| CKD stage at last visit | 0.99 | 1.00 |

Speed: about 1.3 s for 200 patients (about 3,000 documents) on one core, no model.

### Historical values: resolving partial and relative dates

Fraction of historical value mentions whose resolved date is exactly right (within-month in brackets).

| Date phrase | n dev | Dev | n test | Test |
|---|---|---|---|---|
| Full day (`14.12.23`, ISO, and on test also `15 Aug 2024`) | 1325 | 1.000 | 716 | 0.853 |
| Day without year (`ב18/03`) | 269 | 1.000 | 104 | 0.913 |
| Month with year (`ב-Jan 2025`) | 1186 | 0.806 (0.994) | 587 | 0.678 (0.884) |
| Month without year (`ב-יולי`) | 274 | 0.799 (1.000) | 107 | 0.636 (0.850) |
| "בבדיקה הקודמת" | 225 | 0.822 (0.973) | 105 | 0.790 (0.886) |
| Approximate ("לפני כחצי שנה", test also "לפני כ-N חודשים") | 111 | 0.730 (0.802) | 103 | 0.621 (0.680) |

## Error analysis

1. **Holdout loss is almost entirely lexicon coverage.** Of the test mentions that were missed, every one was a held-out lab alias, and each alias was missed 100% of the time (`אשלגן בסרום` 355/355, `המוגלובין (Hb)` 219/219, `כדוריות לבנות`, `פוספט`, `White cells`, `Urea nitrogen`, `Kalium`, `Natrium`, `PO4`, `LDL chol`, and others; see `eval/missed_names.mjs`). Whenever the name was known, the value was read correctly (value-correct 1.000). Rules handle the new separators and the new date formats; they do not invent unseen synonyms. This is the failure Phase 3 (a tagger) is meant to address, or a larger lexicon. The cheap fix for rules is a bigger lexicon.
2. **Month-only dates are often inherently ambiguous.** A reference like "Jan 2025" can only be resolved to a day if some lab report in the record has that test in that month. Otherwise the extractor reports the month only (`YYYY-MM`, precision `month`). Within-month accuracy is 99.4% on dev; day-exact is about 80%. These are not extractor bugs, since the draw date appears nowhere in the record.
3. **Discharge letters carry the discharge date in the text header**, while the labs were drawn at admission. The admission date is not stated, so day-exact accuracy is about 0.3. Values are always right.
4. **Approximate phrases ("לפני כחצי שנה")** snap to the nearest known draw of the same test, preferring a value match. This fails when the draw was never reported elsewhere.
5. **Labs precision (0.85 in the first run)** was depressed by placeholder 15th-of-month dates and by a drug dose read as a lab (`CALCIUM 600 mg`). Both are fixed; see `DELTAS.md` for current numbers. Mention-level found and value-correct are 1.000 on dev.
6. **Diagnosis precision is not reported.** The ground truth leaves out stage-specific CKD codes (585.x) and "S/P event" codes that the notes legitimately list, so precision against it is meaningless. Recall and relevance accuracy are reported instead.

## Caveats (please read before trusting the numbers)

- **Optimistic parts:** the drug lexicon comes from the generator's medication catalogue, and the diagnosis lexicon from dev ground truth. Medication, event and diagnosis scores therefore mostly measure the rules, not coverage of unseen drugs or diagnoses. A real hospital will have terms that are not in either lexicon.
- **The same person wrote the generator, the holdout variants and the rules.** I did not look at test errors to tune. The only test analysis is the post-hoc missed-alias count above. But I knew which kinds of variety exist, and the date rules are generic (for example `d Month yyyy` and `Month d, yyyy` are covered because they are natural formats). The holdout is a weaker generalization test than real, unseen hospital text would be.
- **Ground truth start/stop dates before the first document are excluded** from medication-event scoring (nothing in the record can show them). Baseline start dates are excluded for the same reason.
- **Medication start/stop windows:** "recall (point within 30 d)" uses a point estimate with a few documented heuristics: 7-day acute-course length, recommended-at-visit dates, midpoint of the gap between two visit lists. Window recall is easier to hit when windows are wide: median window is 14 days for starts and 61–75 days for stops.
- **Transient hospital drugs** (ceftriaxone, enoxaparin, amoxicillin, colchicine, oxycodone) are deliberately excluded from the chronic list because the ground truth does not list them.
- **Event matching** is on type plus year (or within 60 days), so it is coarse in time.
- Synthetic data only. This is a navigation aid, not clinical decision support.

## What to do next

Run the Phase 1 numbers above past you before starting Phase 3. Suggested order once SimEMR exists: crawler, Playwright runs per skin and level (re-score against `/__eval/<PID>`), then Phase 2.
