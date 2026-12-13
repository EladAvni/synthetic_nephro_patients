# Deltas: before vs after the five fixes (dev + holdout test)

"Before" = the first full run (eval/baseline/*.json). "After" = current code (eval/results_*.json). Regenerate with `node eval/deltas.mjs`.

## What changed

1. **Name matching.** Modifiers (בסרום/בדם/כללי/serum/total/`S.`/parenthetical aliases such as `(Hb)`) are stripped from the end of the name before matching, and the 1-edit fuzzy match runs on the stripped name.
2. **UNKNOWN.** A "name + number (+unit)" whose name is not in the lexicon is returned in `unknown` (never in `labs`, so precision is not diluted). Doses (`CALCIUM 600 mg`), fractions (`130/80`), one-letter prefixes (`ב-2019`) and vitals are rejected. A candidate with no unit and no colon needs a recognised lab within 160 characters.
3. **Dates.**
   - approx/relative dates snap to a documented draw only if the *value* matches, and not to a draw already claimed in the same parenthesis (explicitly dated entries claim first).
   - `בבדיקה הקודמת` is resolved through the previous visit note's own lab (same test), else that note's lab date.
   - The whole `בקבלה` clause is admission. The old regex stopped at the decimal point of the first value.
   - `ב05 Jan 2020` and `מאז MM/YYYY` now parse. This also fixes the one documentable `dialysis_start` miss (P067).
4. **Dates carry precision and never an invented day.** `day` = exact or snapped to a documented draw. `month` = `YYYY-MM` only. `window` = `date: null` plus `lo`/`hi` (discharge-letter labs, "about half a year ago" with no matching draw). Scoring: month precision is right if the month matches, window if the true date is inside it.
5. **Undocumentable ground truth is excluded and counted.** An event is excluded if no document carries an EVENT span of its type or matches its lexicon phrase. A medication start is excluded if the drug is never seen on or after the start. A stop is excluded if the drug was never seen before it, or no later visit exists.

## Read this before the tables

- **The jump in lab P/R is mostly a change of ruler, not of extractor.** The old scorer demanded an exact day and the old extractor printed the 15th for month-only dates. Compare like for like in the "exact day only" rows: dev exact-day recall went 0.875 → 0.867 (slightly down, because discharge-letter labs are now windows), test 0.771 → 0.806 (up, from the name fixes).
- **One real extractor bug, not on your list, explains about 360 of the dev false positives:** `CALCIUM 600 mg - VITAMIN D3` in a medication list was read as a calcium of 600. It is fixed (dose-unit guard), and it is why precision reaches 1.000 rather than about 0.97.
- **Window widths for discharge letters were read off the dev corpus** (discharge labs fall from 4 days before to 3 days after the letter date). Admission labs get 14 days before the letter. A different hospital would need these re-measured. Dev numbers are therefore partly fitted. Test is the check, but it comes from the same generator.
- **Test lab recall (0.945) is capped by held-out lab names** that are deliberately not in the lexicon. 97% of those missed mentions are now surfaced as UNKNOWN (99.9% of UNKNOWN items on test are real lab values). Resolving them is the Phase 3 job.
- Excluding undocumentable stops lowers the stop point-recall slightly (0.871 → 0.844 dev): the excluded ones were easy. Stop precision (0.78) and start window recall (0.93) are unchanged and still weak.
- Of the 8 `dialysis_start` misses, 7 are not in any document (dialysis begins after the last visit) and are now excluded. P067 was a parsing miss and is fixed.

### dev  (200 patients, excluded as undocumentable: {"events":5,"starts":0,"stops":23})

| Metric | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.850 | 1.000 | +0.150 |
| Lab recall | 0.875 | 0.999 | +0.123 |
| Lab F1 | 0.862 | 0.999 | +0.137 |
| Lab precision, day-precision rows only | – | 1.000 |  |
| Lab precision, month rows | – | 0.997 |  |
| Lab precision, window rows | – | 1 |  |
| Share of GT labs found as day / month / window | – | 86.7% / 11.6% / 1.6% |  |
| Mention found, nephrology visit (main) | 1.000 | 0.998 | -0.001 |
| Mention found, lab report | 1 | 1 | +0.000 |
| Mention found, discharge letter | 1 | 1 | +0.000 |
| Date right, visit main (precision-aware) | 0.852 | 0.997 | +0.145 |
| Date right, visit main (exact day only) | 0.852 | 0.847 | -0.006 |
| Date right, discharge letter (precision-aware) | 0.337 | 0.979 | +0.642 |
| Date right, discharge letter (exact day only) | 0.337 | 0.040 | -0.297 |
| Hist. "day" (precision-aware) | 1 | 1 | +0.000 |
| Hist. "day" (exact day only) | 1 | 1 | +0.000 |
| Hist. "month" (precision-aware) | 0.806 | 0.987 | +0.180 |
| Hist. "month" (exact day only) | 0.806 | 0.798 | -0.008 |
| Hist. "month_no_year" (precision-aware) | 0.799 | 0.993 | +0.193 |
| Hist. "month_no_year" (exact day only) | 0.799 | 0.792 | -0.007 |
| Hist. "relative_prev" (precision-aware) | 0.822 | 0.996 | +0.173 |
| Hist. "relative_prev" (exact day only) | 0.822 | 0.862 | +0.040 |
| Hist. "day_no_year" (precision-aware) | 1 | 1 | +0.000 |
| Hist. "day_no_year" (exact day only) | 1 | 1 | +0.000 |
| Hist. "approx" (precision-aware) | 0.730 | 0.919 | +0.189 |
| Hist. "approx" (exact day only) | 0.730 | 0.784 | +0.054 |
| UNKNOWN items surfaced | – | 18 |  |
|   of which real lab values | – | 17 |  |
| Missed mentions surfaced as UNKNOWN | – | 0.607 |  |
| Events GT (documentable) | 906 | 901 | -5.000 |
| Event recall | 0.993 | 1 | +0.007 |
| Event precision | 0.999 | 1 | +0.001 |
| Med start GT | 290 | 290 | +0.000 |
| Med start recall (window) | 0.928 | 0.928 | +0.000 |
| Med start recall (±30d point) | 1 | 1 | +0.000 |
| Med stop GT (documentable) | 132 | 109 | -23.000 |
| Med stop recall (window) | 1 | 1 | +0.000 |
| Med stop recall (±30d point) | 0.871 | 0.844 | -0.027 |
| Med stop precision (±30d point) | 0.782 | 0.782 | +0.000 |
| Active-at-end F1 | 1.000 | 1.000 | +0.000 |
| Diagnosis recall | 1 | 1 | +0.000 |
| CKD stage accuracy | 0.990 | 0.990 | +0.000 |

### test  (100 patients, excluded as undocumentable: {"events":2,"starts":0,"stops":12})

| Metric | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.828 | 0.999 | +0.172 |
| Lab recall | 0.771 | 0.945 | +0.174 |
| Lab F1 | 0.798 | 0.971 | +0.173 |
| Lab precision, day-precision rows only | – | 1.000 |  |
| Lab precision, month rows | – | 0.995 |  |
| Lab precision, window rows | – | 1 |  |
| Share of GT labs found as day / month / window | – | 80.6% / 12.7% / 1.2% |  |
| Mention found, nephrology visit (main) | 0.852 | 0.895 | +0.043 |
| Mention found, lab report | 0.847 | 0.909 | +0.062 |
| Mention found, discharge letter | 0.801 | 0.893 | +0.092 |
| Date right, visit main (precision-aware) | 0.688 | 0.894 | +0.205 |
| Date right, visit main (exact day only) | 0.688 | 0.730 | +0.042 |
| Date right, discharge letter (precision-aware) | 0.281 | 0.872 | +0.592 |
| Date right, discharge letter (exact day only) | 0.281 | 0.061 | -0.219 |
| Hist. "day" (precision-aware) | 0.853 | 0.919 | +0.066 |
| Hist. "day" (exact day only) | 0.853 | 0.919 | +0.066 |
| Hist. "month" (precision-aware) | 0.678 | 0.913 | +0.235 |
| Hist. "month" (exact day only) | 0.678 | 0.736 | +0.058 |
| Hist. "relative_prev" (precision-aware) | 0.790 | 0.943 | +0.152 |
| Hist. "relative_prev" (exact day only) | 0.790 | 0.867 | +0.076 |
| Hist. "month_no_year" (precision-aware) | 0.636 | 0.916 | +0.280 |
| Hist. "month_no_year" (exact day only) | 0.636 | 0.729 | +0.093 |
| Hist. "approx" (precision-aware) | 0.621 | 0.893 | +0.272 |
| Hist. "approx" (exact day only) | 0.621 | 0.718 | +0.097 |
| Hist. "day_no_year" (precision-aware) | 0.913 | 0.952 | +0.038 |
| Hist. "day_no_year" (exact day only) | 0.913 | 0.952 | +0.038 |
| UNKNOWN items surfaced | – | 1340 |  |
|   of which real lab values | – | 1339 |  |
| Missed mentions surfaced as UNKNOWN | – | 0.971 |  |
| Events GT (documentable) | 446 | 444 | -2.000 |
| Event recall | 0.996 | 1 | +0.004 |
| Event precision | 1 | 1 | +0.000 |
| Med start GT | 138 | 138 | +0.000 |
| Med start recall (window) | 0.913 | 0.913 | +0.000 |
| Med start recall (±30d point) | 1 | 1 | +0.000 |
| Med stop GT (documentable) | 68 | 56 | -12.000 |
| Med stop recall (window) | 0.985 | 1 | +0.015 |
| Med stop recall (±30d point) | 0.868 | 0.857 | -0.011 |
| Med stop precision (±30d point) | 0.843 | 0.843 | +0.000 |
| Active-at-end F1 | 0.999 | 0.999 | +0.000 |
| Diagnosis recall | 1 | 1 | +0.000 |
| CKD stage accuracy | 1 | 1 | +0.000 |
