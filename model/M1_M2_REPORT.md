# M1 + M2 report (model B experiment, model A classical vs transformer)

Reproduce: see "Files" at the end. Everything below was measured on this Mac (Python/torch, native CPU), **not in a browser**. Browser cost is M3.

## Data and discipline

| Role | Sets |
|---|---|
| Train / tune only | `dev101` (`data/dev`, seed 101), `dev303` (new seed, `--variety`), `lf7001` (new seed, long-form, no LLM), `lf6161_train` (28 of 40 long-form patients) |
| Test, never trained or tuned on | `test202` (`data/test`, seed 202, template holdout), `val505` (new seed, `--variety --holdout`), `lf6161_test` (12 patients, split recorded in `splits/longform_split.json`) |
| One-shot final | `patients_paraphrase/{original,terse,verbose,codeswitch}`, run once after the configs were frozen |

`gold/` was not provided and not used. The holdout phrasings were not trained on (`val505` is evaluation only).

**Disclosure.** After the first test run, one error on `test202` (a mis-tokenized "PO43.1") made me add a *guard* (below). That means `test202` is no longer a clean test for that guard. I created `val505` before the guard and did not look at its errors, to have a clean check. The guard held there (0 wrong promotions).

## Model A: role classifier for items the rules already found

Only 4 of the 8 requested labels occur among items the rules emit (RESULT, HISTORICAL_RESULT, QUALITATIVE, OTHER). ORDERED_TEST, NEGATED_FINDING, DOSE_NOT_LAB never reach the model, and NOT_DONE has no labels at all. The model is called on the **unnamed** items (the ones the rules could not name), because named items are already right (0 wrong values).

Decision rule (confidence thresholds tuned on training patients only; the model never touches a value):
- *promote*: an unnamed item labelled RESULT/HISTORICAL_RESULT with p ≥ τp, shown as "suggested lab". **A promoted non-lab is a new wrong value** and is the hard gate.
- *demote*: labelled QUALITATIVE/OTHER with p ≥ τd, shown as "suggested: not a lab", never hidden.
- otherwise: shown exactly as the rules show it.
- Guard: never promote when the number is glued directly to letters ("PO43.1": the rules' own number token may be wrong).

Classical: binary char n-grams (2–5 left window 70 chars, 1–4 right window 35 chars, digits→#, number shape) + logistic regression, 31k features. Transformer: `dicta-il/dictabert-tiny` (4 layers, 45M params, 4.8M outside the embedding table) fine-tuned 3 epochs. **Same protocol for both**: train on 80% of training patients, thresholds on the other 20%.

### Results (unnamed items only; wrong promotion = new wrong value)

| Set | unnamed (real / non-lab) | Classical: promoted ok · **WRONG** · demoted ok | Transformer: promoted ok · **WRONG** · demoted ok |
|---|---|---|---|
| test202 | 1 340 (1 339 / 1) | 1 313 · **0** · – (27 vetoed by the guard) | identical |
| val505 | 1 921 (1 914 / 7) | 1 882 · **0** · 3/7 (36 vetoed) | identical |
| lf6161_test | 110 (19 / 91) | 19 · **0** · **91/91** | identical |
| para_original | 0 | – | – |
| para_terse | 5 (1 / 4) | 1 · **4** · 0 | 1 · **3** · 1/4 |
| para_verbose | 15 (15 / 0) | 15 · 0 | 15 · 0 |
| para_codeswitch | 9 (9 / 0) | 9 · 0 | 9 · 0 |

Wrong demotions (a real lab marked "not a lab"): **0 in every set, both models.**
Rules-only on the same items: nothing promoted, nothing demoted, so no gain and no loss.

### What this says

1. **The transformer does not beat the classical model anywhere** (identical decisions on 5 of 7 sets, 1 fewer wrong promotion on `para_terse`, 3 vs 4, so still failing). By the rule you set, **it is dropped**. Cost proxy: 1.9 ms/item native single-thread CPU, 45 MB int8 at best.
2. **The hard gate fails on `para_terse` for both models, and a model that only promotes cannot be accepted as built.** The 4 items are durations: the terse rewrite wrote "אובחנה ~9 שנים קודם" ("diagnosed ~9 years ago"), the rules read the 9 as an unnamed value, and the classifier calls it a lab with p = 0.96–0.99, because no training item looks like "~N שנים". Promoting it would show "9" as a lab. I did **not** patch this and re-score on the paraphrase set (that would be tuning on it). A candidate guard (number followed by a duration/age/weight unit, never promote) is cheap, but it must be validated on data I have not seen.
3. **Demotion is safe and useful where non-labs exist**: on long-form, 91 of 91 non-lab items (vitals like "סטורציה 96%", "magnesium normal 2.0", the UPCR ratio) are marked "not a lab" with 0 wrong demotions. On the other sets there are almost no non-lab items, so there is almost nothing to demote.
4. **Promotion** (1 313 / 1 882 real unnamed labs on test) is real value but unnamed: no test name means no trend row. It is also where the risk is. The hard gate says no for now.
5. Caveat: the long-form non-labs are templated and the test patients share the generator with training, so the 91/91 is partly template memorization. It shows the mechanism works, not that it generalizes to a real hospital's wording.

## Model B: grouping and relevance of diagnoses and events

Items are the annotated diagnosis and event phrases (oracle boundaries: B is judged on grouping and relevance, not on finding the phrase). Embedders: `intfloat/multilingual-e5-small` (MIT, 118M params) and `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0, 118M). "Rules" = the extractor's own lexicon applied to the same phrase.

### Grouping (pair-F1 against ICD 3-digit root / event type, per patient)

| Set | Rules | e5-small, zero training | MiniLM, zero training |
|---|---|---|---|
| test202 | **0.970** | 0.735 | 0.718 |
| val505 | **0.969** | 0.717 | 0.720 |
| lf6161_test | **0.981** | 0.634 | 0.593 |
| paraphrase (all 4 styles) | **0.968** | 0.724–0.726 | 0.741 (terse) |

Embeddings do not beat the lexicon at grouping. Precision is fine (0.82–0.90) but recall is 0.45–0.66: they split synonyms the lexicon knows (and sometimes merge "diabetes type 2" with a different diabetes code). **Drop.**

### Relevance (show/collapse; recall of renal and related reported separately)

"Collapsed" = filed under "general history". Missing a relevant item = a renal/related item collapsed (HIDDEN). Thresholds were set so that out-of-fold recall of both relevant classes is ≥ 0.995 on training phrases.

| Set | Method | recall renal | recall related | relevant items hidden | unrelated collapsed |
|---|---|---|---|---|---|
| test202 | rules, lexicon on the phrase | 1.000 | 1.000 | 0 | 99.2% |
| | rules, ICD prefix only (dx; no lexicon) | 0.604 | 0.644 | **272** of 727 | 85.1% |
| | e5-small zero-shot (5 phrases per label) | 1.000 | 1.000 | 0 | 23% (acc3 0.60) |
| | e5-small + LR on frozen embeddings | 1.000 | 1.000 | 0 | 64% dx / 42% event |
| val505 | same four, same order | 1.00 / 0.66 / 1.00 / 1.00 | 1.00 / 0.66 / 1.00 / 1.00 | 0 / 392 / 0 / 0 | 99.1% / 84% / 25% / 41–64% |
| lf6161_test | same | 1.00 / 0.72 / 1.00 / 1.00 | 1.00 / 0.63 / 1.00 / 1.00 | 0 / 29 / 0 / 0 | 100% / 94% / 23% / 34–57% |
| paraphrase ×4 | same | 1.00 / 0.72 / 1.00 / 1.00 | 1.00 / 0.55 / 1.00 / 1.00 | 0 / 85 / 0 / 0 | 99.7% / 86% / 26% / 57% |

(MiniLM was weaker: LR collapses 37–46% instead of 64%, same zero hidden.)

- **On this synthetic data the lexicon rules are already at 100% relevance recall and collapse 99% of unrelated items, so B cannot improve them.** The generator draws every phrase from the same list that built the rules' lexicon (dx lexicon from dev ground truth). Only 42 / 47 / 6 items in test202 / val505 / lf6161_test are phrases unseen in training, and all were unrelated.
- **Paraphrase does not stress B at all**: the diagnosis and event phrases are in tables or narrative that the rewrite leaves intact (the items are identical across the 4 styles: 587–595 each). This set cannot say anything about B, in either direction.
- **The one real signal is lexicon-free.** If the lexicon does not know a diagnosis, the rules fall back on the ICD prefix, and that hides **27–40% of renal/related items** (272 of 727 on test202). The e5-small + LR model, trained on phrases it did not see (out-of-fold), hid **0** of 4 755 relevant items while collapsing **32%** of unrelated items. That is a safe but modest fallback, not a replacement. It cannot be shown on this data because the lexicon covers it.

## Cost (measured natively, not in a browser: proxies until M3)

| Model | Size | Native CPU, 1 thread | Verdict on constraints |
|---|---|---|---|
| A classical (n-gram + LR) | ~1 MB as JSON weights, JS featurizer, no ONNX/WASM needed | sub-millisecond | fits any budget |
| A transformer (dictabert-tiny) | 45M params: 45 MB int8; 4.8M without the embedding table | 1.9 ms/item | fits, but no gain |
| B e5-small / MiniLM | 118M params: ~118 MB int8 (≤ 150 MB hard max, > 60 MB preferred); vocab pruning to Hebrew/English tokens could bring it near 30 MB (not tested) | not measured | borderline; unmeasured in browser |

**How the browser limit is enforced:** nothing here proves it. The M3 bench extension runs the exported model in Chrome with onnxruntime-web (WASM, no GPU) at 1x, 4x and 6x CPU throttle, and reads time and memory there. A model that misses those numbers is dropped regardless of its accuracy.

## Recommendations (before any integration)

| | Decision | Why |
|---|---|---|
| A, transformer | **DROP** | Ties the classical model; no gain for 45 MB |
| A, classical, *demote-only* | **KEEP (candidate for M3/M4)** | 91/91 long-form non-labs marked, 0 wrong demotions everywhere, ~1 MB, no wrong-value path |
| A, classical, *promote* | **HOLD** | Fails the hard gate on `para_terse` (4 wrong). Needs a duration/unit guard validated on fresh data; real upside is only "unnamed lab promoted", no trend row |
| B, grouping | **DROP** | 0.72–0.74 vs 0.97 for the lexicon |
| B, zero-shot relevance | **DROP** | Collapses 23–26%, acc3 0.60 |
| B, LR on frozen e5-small | **HOLD, probably DROP for this data** | Equals the rules in-lexicon, benefit exists only for out-of-lexicon phrases the synthetic data cannot show, and it costs ~118 MB. Re-open if a real or hand-written out-of-lexicon test set appears |

## Open items and requests (details in `MODEL_REQUESTS.md`)

- Extractor phantoms that cause the promotion risk: number glued to a name ("PO43.1" read as 43.1) and durations read as values ("~9 שנים"). Fixing them in the extractor removes the risk at the source.
- The extractor session should export the ambiguity hook (needed for M4).
- NOT_DONE still has no labels.

## Files

`baseline.mjs`, `baseline_ed.mjs`, `build_role_data.mjs`, `build_b_items.mjs` (data builders, read-only on the extractor); `role_lib.py`, `train_role_classical.py`, `train_role_transformer.py`, `inspect_role.py`; `m1_experiment.py`, `show_m1.py`; results in `results_*.json`; `splits/longform_split.json`; `data/` (generated sets and caches).
