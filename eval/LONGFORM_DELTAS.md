# Long-form deltas (2026-12-12/13)

Regenerate: `node eval/lf_deltas.mjs eval/baseline/tree_2026-12-12` (the "before" extractor is kept there, byte-identical to the code before this change; it reproduces the old dev/test/long-form results exactly). Cause breakdown: `node eval/lf_errors.mjs <dir> [train|test|all]`. Developed on the long-form **train** split only (`model/splits/longform_split.json`); the long-form test split, the LLM-written set and seed 7001 were not looked at while changing code, except to diagnose new wrong values the change itself introduced. `patients_paraphrase/` was not run.

## What changed

Scorer (`eval/score.mjs`): long-form LAB_VALUE spans with no single `gt_ref` (a range "1.7-1.8" with `gt_refs`, or an undated baseline) are not scored as mentions; they are counted in `unscoredLabSpans` with how many the extractor emitted at them (0). No other scoring change; dev/test output is byte-identical.

Wrong values / wrong dates (hard gate):
1. Page footers ("— עמוד 2 מתוך 3 —", "Page 2 of 3") and the header strip repeated after a form feed are blanked (offset-preserving). The footer was read as hemoglobin = 2 / potassium = 2, and a page break inside "(was X on …)" broke the history block.
2. A number followed by a duration, age or weight unit (שנים/חודשים/ימים/years/kg/ק"ג…) is never a value.
3. A short capitals name glued to a multi-digit number ("PO43.1") gives no value. Word names glued to values ("Urea nitrogen52") still read. Lexicon names that end in a digit (tCO2, HCO3, CO2) split as before.
4. "…וכעת יציב ב-1.71 (eGFR 34). Labs 23.08.21: …": a current value before a dated lab paragraph takes that paragraph's date (the draw of that date if one with this value is documented, else a window from that date to the note). Was: the note's date (92 wrong eGFR dates on train).
5. A vague date (month, "about a month ago", "בסביבות <day>") is pinned to a documented draw only if that draw's value *is* the written value (rounds to it); was: within 3%, which pinned "10.3 באפריל" to the 10.6 draw. Two entries of one month in one parenthesis are never pinned.
6. A year-less date in a story ("היה 2.79 ב-06/06/2024, עלה ל-… בסביבות 18/07") reads two ways (after the last dated step, or last before the note); when they disagree the date is the window covering both.
7. "about a month ago" under a dated (or month) lab paragraph: the window covers counting from the paragraph and from the note.
8. A value in a nephrology visit note with no date of its own is no longer given the note's date: pinned to a documented draw of exactly that value in the 60 days before the note, else not a lab row (counted in `undatedValues`). On dev/test/template long-form this never happens; on the LLM-written set it happened 464 times and the note's date was right 0 times (median 15 days off, 107 over 45 days).
9. Document type: a visit note with no "סיכום ביקור רפואי" title line but "שם יחידה: מרפאה נפרולוגית" is a nephrology visit. Every long-form visit (285/285) was a "clinic note" before, which also disabled the medication list, events and CKD stage on long-form.

Recall:
10. Narrative values: a lab name with a Hebrew one-letter prefix ("הקריאטינין", "הcreatinine"); a linking word between name and value ("היה", "עלה ל-", "וכעת"); a bare number carried from the sentence's subject when every lab name in the sentence is that same test. Such a value needs the date written right after it (or "וכעת" + a following dated paragraph); without one it is dropped, never given the note's date. "~N" in a story is an approximation and is not a lab row.
11. "(eGFR 31)" after a value: a parenthesis with no date is not a history block, its numbers are read.
12. "לפני כחודש / כחודשיים / כשבועיים" are dates.
13. Medication list headed "תרופות ומתן תרופות:" (and similar headings); a list line marked "חד פעמי" with a date is a single dose (start that day, stop the next), not a standing drug.

Tests: `eval/longform.test.mjs` (9 tests, own texts; all 9 fail on the before tree, pass now). All 44 Node tests pass. Extension rebuilt; extension panel check B:3:3 passes (205 items).

## Labs, before → after

### dev  (200 patients, data/dev)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 1 | 1 |  |
| Lab recall | 0.9987 | 0.9986 | -0.0001 |
| Lab rows emitted | 18254 | 18253 | -1 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 0 | 0 |  |
| Rows matching no true lab | 0 | 0 |  |
| Annotated mentions | 30380 | 30380 |  |
| Mentions missed | 24 | 24 |  |
| Mentions read, date wrong | 46 | 17 | -29 |
| UNKNOWN items | 18 | 17 | -1 |
|   of which real lab values | 17 | 17 |  |

### test  (100 patients, data/test)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 1 | 1 |  |
| Lab recall | 0.9454 | 0.9453 | -0.0001 |
| Lab rows emitted | 8205 | 8204 | -1 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 0 | 0 |  |
| Rows matching no true lab | 0 | 0 |  |
| Annotated mentions | 14483 | 14483 |  |
| Mentions missed | 1370 | 1370 |  |
| Mentions read, date wrong | 25 | 9 | -16 |
| UNKNOWN items | 1340 | 1339 | -1 |
|   of which real lab values | 1339 | 1339 |  |

### long-form train (developed on)  (28 patients, patients_longform)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.9689 | 1 | +0.0311 |
| Lab recall | 0.8987 | 0.9389 | +0.0402 |
| Lab rows emitted | 3024 | 3088 | +64 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 93 | 0 | -93 |
| Rows matching no true lab | 1 | 0 | -1 |
| Annotated mentions | 4562 | 4562 |  |
| Mentions missed | 489 | 105 | -384 |
| Mentions read, date wrong | 116 | 4 | -112 |
| UNKNOWN items | 258 | 65 | -193 |
|   of which real lab values | 66 | 4 | -62 |

### long-form test (held out)  (12 patients, patients_longform)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.9570 | 1 | +0.0430 |
| Lab recall | 0.8964 | 0.9478 | +0.0514 |
| Lab rows emitted | 1262 | 1288 | +26 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 53 | 0 | -53 |
| Rows matching no true lab | 1 | 0 | -1 |
| Annotated mentions | 1873 | 1873 |  |
| Mentions missed | 203 | 36 | -167 |
| Mentions read, date wrong | 61 | 1 | -60 |
| UNKNOWN items | 110 | 34 | -76 |
|   of which real lab values | 19 | 1 | -18 |

### long-form LLM-written (held out)  (40 patients, patients_longform_llm)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.9409 | 1 | +0.0591 |
| Lab recall | 0.8335 | 0.8497 | +0.0161 |
| Lab rows emitted | 4236 | 4070 | -166 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 248 | 0 | -248 |
| Rows matching no true lab | 2 | 0 | -2 |
| Annotated mentions | 6612 | 6612 |  |
| Mentions missed | 1466 | 1414 | -52 |
| Mentions read, date wrong | 274 | 6 | -268 |
| UNKNOWN items | 615 | 135 | -480 |
|   of which real lab values | 321 | 52 | -269 |

### long-form seed 7001 (held out)  (120 patients, model/data/lf7001)

| | Before | After | Δ |
|---|---|---|---|
| Lab precision | 0.9667 | 1 | +0.0333 |
| Lab recall | 0.8994 | 0.9394 | +0.0400 |
| Lab rows emitted | 13006 | 13223 | +217 |
| Rows with a wrong value | 0 | 0 |  |
| Rows with a wrong date (value right) | 430 | 0 | -430 |
| Rows matching no true lab | 2 | 0 | -2 |
| Annotated mentions | 19564 | 19564 |  |
| Mentions missed | 2129 | 486 | -1643 |
| Mentions read, date wrong | 525 | 20 | -505 |
| UNKNOWN items | 1067 | 332 | -735 |
|   of which real lab values | 245 | 26 | -219 |

## Medications, events, CKD stage (long-form; dev/test unchanged)

| Set | Active-at-end F1 | Start recall (window) | Stop recall (window) | Stop precision (±30d) | Events F1 | CKD stage |
|---|---|---|---|---|---|---|
| long-form (all 40) | 0.107 → 0.946 | 0.560 → 0.923 | 0.269 → 1.000 | 0.743 → 0.868 | 0.762 → 0.997 | 0.000 → 0.825 |
| LLM-written | 0.107 → 0.946 | 0.548 → 0.903 | 0.269 → 1.000 | 0.743 → 0.868 | 0.741 → 0.969 | 0.000 → 0.825 |
| seed 7001 | 0.096 → 0.947 | 0.587 → 0.972 | 0.295 → 1.000 | 0.796 → 0.898 | 0.771 → 0.997 | 0.000 → 0.900 |

## What is left (long-form test split / seed 7001, mention level)
## Missed mentions: 36
- approximate ("~", "כ-"): 19
    P004/P004-D006 (nephrology_visit) creatinine@2020-10-11: כאבים בחזה. מהלך: הקריאטינין היה 1.64 ב-03/02/2020, עלה ל-~⟦2.1⟧ בסביבות 09/10, וכעת יציב
    P004/P004-D008 (nephrology_visit) creatinine@2020-10-11: עור לסירוגין. מהלך: הקראטינין היה 1.64 בתחילת 2020, עלה ל-~⟦2.1⟧ בסביבות 11/10, ואז ירד ב
    P004/P004-D011 (nephrology_visit) creatinine@2021-08-18: שי בשינה. מהלך: הcreatinine היה 1.70 ב-25/06/2021, ובהמשך ~⟦1.8⟧ באוגוסט 2021, וכעת יציב 
- narrative prose ("X היה N"): 11
    P004/P004-D008 (nephrology_visit) creatinine@2020-02-03:  מעקב. Currently: גרד בעור לסירוגין. מהלך: הקראטינין היה ⟦1.64⟧ בתחילת 2020, עלה ל-~2.1 
    P005/P005-D007 (nephrology_visit) creatinine@2020-02-17: . מרגיש/ה טוב, ללא תלונות מיוחדות. מהלך: הcreatinine היה ⟦3.51⟧ בתחילת 2020, ואז נמדד ~3
    P017/P017-D013 (nephrology_visit) creatinine@2023-01-29: ר מעקב. כעת התכווצויות שרירים בלילה. מהלך: הקראטינין היה ⟦1.49⟧ בתחילת 2023, ובהמשך ~1.5
- other: 6
    P017/P017-D005 (nephrology_visit) uacr@2021-06-29:  בספטמבר, 13.9 ב29/06/2021), יס אלבומין/קריאטינין: 20 mg/g (⟦20⟧ ביוני 2021), Albumin:3.8
    P017/P017-D013 (nephrology_visit) uacr@2023-01-29: 21/12/2023, baseline ~14 לפני כן), ACR: 22 mg/g (26 בדצמבר, ⟦22⟧ בינואר 2023), נתרן: 140;
    P019/P019-D004 (nephrology_visit) egfr@2022-12-11: 2 לפני כן), K4.5 mmol/L (4.2 בדצמבר, 4.6 ב 15/01); eGFR-33 (⟦34⟧ בדצמבר 2022), TSAT29 %. 
## Read, wrong date: 1
- hemoglobin / month_no_year: 1
    P019/P019-D009 (nephrology_visit) true 2023-05-18, read 2023-05-28 (day): , וכעת עולה שוב ל-2.15. Labs ספטמבר: Hemoglobin-12.0 g/dL (⟦12.1⟧ במאי, baseline ~12 לפני 
## Emitted at no annotated lab span: 0

Seed 7001:
## Missed mentions: 486
- approximate ("~", "כ-"): 226
- other: 140
- narrative prose ("X היה N"): 106
- unknown name (surfaced as UNKNOWN): 14
## Read, wrong date: 20
- potassium / month: 6
- potassium / month_no_year: 4
- hemoglobin / month_no_year: 4
- potassium / approx: 2
- creatinine / month: 1
- hemoglobin / month: 1
- creatinine / current: 1
- hemoglobin / approx: 1
## Emitted at no annotated lab span: 0

- The remaining mention-level wrong dates are ties: the same value written for a month that holds two draws of that value, only one of them documented. No lab row is wrong (the row matches a true draw of that value), but the source is attached to the wrong one of the two.
- "approximate" misses are "~N" story values, deliberately not emitted. "narrative" misses are values whose date is "בתחילת 2024" / "בסוף 2024" (no day or month): deliberately not emitted.
- Medication stops dated by "course_end" (a short course assumed to last a week) are the main remaining false stops.
