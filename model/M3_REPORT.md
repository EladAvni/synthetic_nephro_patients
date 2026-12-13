# M3 report: browser bench (Chrome, WASM) and gold-phrase scorer

Scope (per your note): (a) classical role model, demote-only; (b) e5-small + LR relevance, full vs vocabulary-pruned. No promote mode. Stopped before M4/M5.

## How it was measured
- `bench-extension/`: MV3 extension, offscreen document, onnxruntime-web 1.31.1 (WASM, 1 thread, no workers), synthetic text only, no network, nothing persisted.
- `bench_driver.mjs`: fresh Chromium (Chrome for Testing 151, headless=new) per run; CPU throttle by CDP `Emulation.setCPUThrottlingRate` on the offscreen document's own target (a tab cross-check at 4x matches within 3%). RSS = `ps` of the extension renderer, sampled every 100 ms. Baseline renderer is 128 MB before any model.
- Raw lines: `results_m3_bench.jsonl`. Re-run: `./run_bench_matrix.sh`.
- Per-patient sizes come from the synthetic sets: dx+event phrases per patient p50 19, p95 27, max 32; unnamed numbers per patient p50 13, p95 24, max 31.
- Parity: JS tokenizer = Python ids on 758/758 texts (full and pruned). JS featurizer vs sklearn: max |dp| 0.00014, 0 argmax flips. JS e5 embedding vs Python ONNX: min cosine 0.994.

## Results (this Mac, throttled; ms unless noted)

| model | size | load 1x / 4x / 6x | per item 1x / 4x / 6x (median) | per patient p95 → max, 1x / 4x / 6x | extension RSS delta (peak abs) |
|---|---|---|---|---|---|
| A classical, demote-only | 1.2 MB | 6 / 24 / 37 | 0.0 / 0.1 / 0.1 | 0.8→1.1 / 3.9→4.9 / 6→7 | +23 MB (151) |
| B e5 int8, **pruned** vocab | 56 MB | 229 / 973 / 1426 | 16 / 70 / 106 | 0.45→0.55 s / 1.9→2.3 s / 2.9→3.4 s | +437..444 MB (565..572) |
| B e5 int8, full vocab | 119 MB | 391 / 1473 / 2399 | 17 / 70 / 109 | 0.46→0.54 s / 1.9→2.3 s / 2.9→3.4 s | +571..590 MB (700..718) |

Targets: model ≤60 MB preferred (hard 150), ≤10 s per patient at 4x, peak ≤500 MB.
- A: passes everything with a wide margin.
- B pruned: size 56 MB OK, time OK (3.4 s worst at 6x), **memory is borderline**: +440 MB over the idle renderer, 570 MB absolute. It passes if the 500 MB is counted as added memory, fails if absolute. On a 4 GB PC with other tabs I would not call it safe.
- B full vocab: 119 MB fits the hard size cap, **fails memory** (+590 MB). Pruning is required.
- Where B's memory goes (stage probe): session creation +170 MB for a 22 MB graph, tokenizer/JS heap ~75 MB, growth during inference ~90 MB. Low-memory session options (`basic` optimization, no arena) did not change it.
- Design change that mattered: the first all-in-one int8 graph took +520 MB because onnxruntime dequantizes the quantized embedding table to fp32 at load. I split it: transformer core (22 MB int8 ONNX, takes `inputs_embeds`) + int8 per-row embedding table (34 MB pruned) looked up in JS. That is the variant benched above.
- Caveats: M-series single-thread speed is well above an old hospital PC, so 4x/6x throttle is a stand-in, not a measurement of that PC. Branded Chrome ignores `--load-extension`, so the bench used Chrome for Testing (same engine). RSS includes shared pages.

## Does pruning (or int8) change the relevance results? (test202, val505, lf6161_test; same protocol as M1; tau tuned on train sets)

| variant | cos vs fp32 | relevant hidden (renal+related) | unrelated collapsed |
|---|---|---|---|
| fp32 (ONNX) | 1.000 | 0 of 832 / 1305 / 100 | 55.7% / 56.4% / 57.0% |
| int8, full vocab | 0.989 | 0 / 0 / 0 | 50.9% / 52.2% / 52.3% |
| int8, pruned vocab | 0.989 | 0 / 0 / 0 | 50.9% / 52.2% / 52.3% |
| int8 core + external table, pruned (benched) | 0.989 | 0 / 0 / 0 | 51.1% / 52.5% / 53.3% |

- Pruning changes nothing: identical results to full vocab, and 0 of 758 data texts get a new `<unk>`. The pruning rule is script-based (Hebrew, ASCII, a few punctuation marks), not fitted to data.
- int8 costs about 5 points of collapse and no relevant item. Files: `results_m3_relevance_*.json`.
- Rules-with-lexicon still collapse 99.1–100% of unrelated items on these sets with 0 relevant hidden, so on in-lexicon data B adds nothing. Its value is only on out-of-lexicon phrases (see gold below).

## gold_phrases/ (task 2)
- `gold_phrases/score_gold.py`, `rules_decisions.mjs`, `README.md`, `template.tsv` (header only). Input TSV: `phrase, label ∈ renal|related|unrelated, [kind], [icd]`.
- Reports per method: relevant-hidden count (renal/related split), % relevant hidden, % unrelated collapsed, for `rules_lexicon`, `rules_row` (lexicon, else ICD prefix; the real extractor path), `rules_icd_only`, `e5_lr`. `--list` prints the hidden relevant phrases.
- No labels were created. Smoke-tested on a throwaway file built from synthetic generator truth, in the scratchpad only. The scorer writes no embedding cache and no phrases to disk.
- Choose the icd column wisely: without codes the ICD columns are skipped, so ask the labeler to include codes where the source shows them.

## Decision inputs
- A demote-only: KEEP, ready for M4 (1.2 MB, <10 ms per patient at 6x, +23 MB).
- B pruned: do not integrate until the gold file shows a real gain (it is the only fair test). Memory must also be reduced or accepted.
- Not mine: the thrash-detector reported edits to `extractor/labs.mjs` and `patient.mjs`. I did not touch `extractor/`; another session is working there, so my M1/M2 numbers may drift if the rules change. Re-run `model/baseline.mjs` after it settles.
