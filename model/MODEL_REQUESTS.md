# Requests from the model session to other sessions

Nothing in `extractor/`, `eval/` or `simemr/` was modified. Numbers behind each request are in `BUDGET.md`.

## To the extractor / eval session

1. **Ambiguity hook (needed for M4).** Export, per document, the candidate list the model should look at, each with a stable id and its context:
   `{id: "<doc>:<start>", doc, start, end, text, sentence, lineStart, lineEnd, unknown: bool, fuzzy: bool, weak: bool, test, value}`.
   Today the `unknown` items and `fuzzy` flags exist, but there is no exported "ambiguous" flag, and the sentence is not returned. Suggested rule: ambiguous = `unknown || fuzzyName || weak`. A pure function `candidates(rawText)` next to `extractLabs` is enough.
2. **`eval/score.mjs` crashes on `patients_longform`** (`s.gt_ref.split` of undefined, `score.mjs:64`). Some LAB_VALUE spans there have no `gt_ref` (range values carry `gt_refs`/`values_canonical`; undated baselines carry `undated_baseline`). Until it is fixed, the model session uses its own scorer in `model/` for long-form. It does not replace the official one.
3. **Rule errors that no model that only labels found items can fix** (information, not a request to change anything unless you decide to):
   - 607 long-form GT lab values never emitted. 509 are creatinine in the narrative "הקריאטינין היה 1.21 באפריל 2020, …", 45 eGFR "(GFR 47)".
   - 177 long-form wrong dates, 154 of them eGFR in "…וכעת יציב ב-1.72 (GFR 45)".

## To the data / generator owner

4. **NOT_DONE has no labels in any set.** To train or score it, I need spans (or `ground_truth` entries) for phrases like "לא בוצע", "not done", "לא נבדק", "בדיקה לא נלקחה", with the test name and the date. Until then NOT_DONE is dropped from model A's label set and reported as "no data".
5. Optional: a role label per number-token (RESULT / HISTORICAL_RESULT / NOT_DONE / ...) directly in `patient.json`. I derive it myself with `model/baseline.mjs::trueRole`, so this is only a convenience.

## Decisions I took and need no answer for

- Long-form (`patients_longform`, seed 6161) will be split by patient once, recorded in `model/splits/longform_split.json`, before any training.
- I may generate extra non-LLM long-form data with a new seed into `model/data/` only.

## Added after M1/M2 (extractor phantoms that make "promote" unsafe)

6. Number glued to a lab name: "…,PO43.1" is read as an unnamed value 43.1 (the 4 is part of "PO4"). Seen in `data/test` and new-seed holdout data. The rules already special-case `tCO2`/`HCO3`; `PO4` (and similar names ending in a digit) is missing for the unnamed path.
7. Durations read as unnamed values: "אובחנה ~9 שנים קודם" gives an unnamed item 9 (4 cases in `patients_paraphrase/terse`; the original text "לפני כ-9 שנים" is not picked up, so this is a new phrasing). A number followed by שנים/שנה/חודשים/ימים/years/months should never become a candidate.
