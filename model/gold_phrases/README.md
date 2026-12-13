# gold_phrases/: scorer for a hand-labeled phrase file

The labels come from a person. This folder contains no labels and nothing here creates them.

## File format (TSV, UTF-8, header required)

```
phrase<TAB>label<TAB>kind<TAB>icd
```

| column | required | values |
|---|---|---|
| phrase | yes | the diagnosis or event text exactly as written in the source |
| label | yes | `renal`, `related` or `unrelated` |
| kind | no | `dx` (default) or `event` |
| icd | no | ICD-9 code if known; needed for the ICD-prefix columns (without it those are skipped and counted) |

`template.tsv` has only the header row.

## Run

```
model/.venv312/bin/python model/gold_phrases/score_gold.py path/to/gold.tsv [--list]
```

`--list` also prints the relevant phrases each method would hide. The phrases stay on screen only. `last_scores.json` gets aggregate counts and no phrases. No embedding cache is written for this file.

## Columns of the report

- `rules_lexicon`: the lexicon on the phrase alone (a phrase it does not know stays shown).
- `rules_row`: the real extractor path (lexicon, else the ICD-prefix group). Needs `icd`.
- `rules_icd_only`: the ICD-prefix group only, no lexicon. Needs `icd`.
- `e5_lr`: multilingual-e5-small (int8, vocabulary-pruned) + logistic regression trained on dev-seed synthetic data; it hides only when p(unrelated) >= 0.98.

Two numbers per method: RELEVANT HIDDEN (renal or related items filed under general history, the costly error; target 0) and % of unrelated items collapsed (the benefit).
Keep the file out of git if it holds real hospital wording.
