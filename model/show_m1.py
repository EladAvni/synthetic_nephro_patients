"""Compact table of results_m1_<embedder>[_final].json"""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
key, suffix = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
o = json.loads((root / f"results_m1_{key}{suffix}.json").read_text())
print(key, o["revision"][:8], "thr", o["group_threshold"], "zs-margin", o["zeroshot_margin"], "lr-tau", o["lr_tau"])
print("OOF unseen phrases:", {k: v for k, v in o["train_oof_unseen_phrases"].items() if k in ("recall_renal", "recall_related", "collapse_rate", "collapse_precision", "acc3")})
cols = ["recall_renal", "recall_related", "HIDDEN_renal", "HIDDEN_related", "collapse_rate", "collapse_precision"]
for s, r in o["sets"].items():
    g = r["grouping"]
    print(f"\n{s}: grouping pair-F1 model {g['model']['pair_f1']} (P {g['model']['pair_p']} R {g['model']['pair_r']}) | rules {g['rules']['pair_f1']}")
    for k in ("rules_lexicon_on_text", "rules_icd_prefix_only(dx)", "zeroshot", "lr_frozen"):
        m = r[k]
        print(f"  {k:28s} n={m['n']:5d} " + " ".join(f"{c}={m.get(c)}" for c in cols) + f" acc3={m.get('acc3')}")
    nv = r["NOVEL_phrases_not_in_train"]
    if nv["n"]:
        print(f"  novel phrases n={nv['n']}: " + " | ".join(f"{k}: collapse={nv[k]['collapse_rate']} hiddenRel={nv[k]['HIDDEN_renal'] + nv[k]['HIDDEN_related']}" for k in ("rules_lexicon_on_text", "zeroshot", "lr_frozen")))
