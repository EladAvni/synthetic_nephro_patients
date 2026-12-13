# M0: error budget. How much could a model gain, at most?

Rules-only baseline, computed read-only by `model/baseline.mjs` and `model/baseline_ed.mjs` (no `BASELINE.md` exists; the extractor code is called as-is, text only, no spans).
Sets used: `data/dev` (200, seed 101), `data/test` (100, seed 202, template holdout), `patients_longform` (40, seed 6161, all 40 here; split not yet made).
**`patients_paraphrase/` has deliberately not been run.** It is reserved for the single final comparison (M1/M5).

## 1. What the rules emit, by true role (role taken from the span at the item's offset)

| Set | emitted | correct | **wrong value / wrong test** | phantom (non-lab read as a named lab) | wrong date | unnamed ("unknown") items | of which real labs | of which not labs | GT lab values never emitted |
|---|---|---|---|---|---|---|---|---|---|
| dev | 30 374 | 30 310 | **0** | 0 | 46 | 18 | 17 | 1 | 7 |
| test | 14 453 | 13 088 | **0** | 0 | 25 | 1 340 | 1 339 | 1 | 31 |
| long-form | 6 113 | 5 566 | **0** | 2 (no span) | 177 | 368 | 85 | 283 | 607 |

"Wrong value" is a lab emitted under a test name whose value or test does not match the span's `gt_ref`. The rules produce none in any set. The hard gate, "zero new wrong values", is therefore a gate against the model *introducing* them, and it is easy to hold because the model never touches a value.

## 2. Error classes and the most a model can gain

| Class | Where (n) | Could a role classifier (A) fix it? | Could a grouping/relevance model (B) fix it? | Ceiling |
|---|---|---|---|---|
| **Wrong values** | 0 everywhere | n/a | n/a | **0** |
| **Non-lab read as an unnamed lab** (vitals 178 "סטורציה", qualitative "magnesium normal 2.0" 51, UPCR ratio 33, titers 21) | long-form 283 of 6 113 items (4.6%); dev/test ≈ 1 each | **Yes**: this is exactly QUALITATIVE / OTHER vs RESULT. Gain: 283 fewer wrongly-labelled "unknown labs" in the panel. They are already shown as unnamed, never as wrong values | no | ≤ 283 (long-form) |
| **Real lab, name not in lexicon** (held-out aliases) | test 1 339, long-form 85, dev 17 | **Partly**: A can mark them RESULT with confidence, so the panel can promote them. A cannot name the test (the 8 labels have no test name), so no trend row. Naming needs an alias/embedding step (B-like, but on lab names) | partly | ≤ 1 339 promoted, 0 named |
| **Wrong date** (eGFR in "…יציב ב-1.72 (GFR 45)" gets the wrong date: 154 of 177; Hb/K narrative 23) | long-form 177, dev 46, test 25 | **No**: the date is not a label. Needs an extractor fix | no | 0 |
| **Missed mention** ("הקריאטינין היה 1.21 באפריל 2020, ובהמשך ~1.3-1.4…": creatinine 509 of 607, eGFR 45) | long-form 607 (10% of GT lab values); test 31 | **No**: the model only labels items the rules already found | no | 0 (extractor/lexicon work) |
| **Historical vs current** (HISTORICAL_RESULT vs RESULT) | no confusion measurable: rules get `hist` from the "(היה X ב…)" syntax; every emitted item has the right role in the three sets | A has nothing to fix on this data | no | 0 |
| **ORDERED_TEST** ("labs before next visit: סידן, UACR") | the rules emit no number for them; 0 phantoms | nothing to fix; A would only be a safety net if lexicon grows | no | 0 |
| **NOT_DONE** | **no labels exist in any data set** (searched all 40 long-form patients for "לא בוצע/not done/לא נבדק": 0 hits) | cannot train or score | no | unknown (see MODEL_REQUESTS.md) |
| **Diagnosis relevance (renal/related/unrelated)** | dx: recall 1.000, relevance 1.000 on dev (1 166), test (564), long-form (234) | no | **0 headroom on synthetic data**: the dx lexicon was built from dev ground truth | 0 measurable |
| **Event recall / relevance** | dev 901/906, test 444/446 (rest undocumentable); long-form documented 117/120 (3 missed: `dialysis_start`, renal); relevance of found events 1.000 | no | the only measurable headroom is 3 renal events in long-form | ≤ 3 |

## 3. What this means

1. **There is almost nothing a model can win on wrong values: there are none to remove.** The measurable wins are (a) classifying non-lab numbers among unnamed items (long-form, 283) and (b) promoting real unnamed labs with a confidence (test, 1 339), without naming them.
2. **The biggest rule errors (607 missed mentions, 177 wrong dates) are outside the contract** of a model that only labels what rules found. They are extractor work. The details are in `MODEL_REQUESTS.md`.
3. **Model B has no measurable headroom on in-lexicon synthetic items.** Its value would be on diagnoses and events whose wording is not in the lexicon (a real hospital). The synthetic sets only allow a weak proxy: the paraphrase styles and code-switch text (final check), and held-out phrasings. The M1 numbers will probably say "equal to the rules" on dev/test. Do not read that as proof of benefit on real data, and do not read a lower number as harm to real data.
4. The data for A is thin outside long-form: only the long-form generator labels QUALITATIVE / NEGATED_FINDING / ORDERED_TEST / DOSE. On `dev`/`test`, A would see almost only RESULT / HISTORICAL_RESULT. A new long-form generator seed (non-LLM, e.g. `--seed 7001`) gives more training data, which is allowed.

## 4. Recommendation

- **Pursue A first, in its classical form** (char n-gram + logistic regression on a ±window). It targets the one class with real, countable gain (non-lab vs lab among unnamed items) and costs about nothing in size/time. Take the transformer only if it clearly beats it (M2).
- **Run B as a zero-training experiment (M1) but expect no gain on in-lexicon data.** Report recall for renal/related separately, as required. Keep the decision to M1's numbers on the paraphrase / code-switch / long-form test sets.
- A realistic expected outcome, stated now so it cannot be tuned after the fact: A reduces non-lab clutter among unnamed items and promotes real unnamed labs; B is neutral on this data; neither fixes dates or missed mentions.

## 5. Caveats

- Role truth comes from span offsets: an item whose offset is inside a non-LAB_VALUE span counts as that class. A few items fall on no span (5 in long-form).
- Long-form is one generator, one seed (6161); its templates are the only source of QUALITATIVE/TITER/DOSE_EVENT.
- Splits for training/test are not yet created. They will be written to `model/splits/` before any training (M2).
