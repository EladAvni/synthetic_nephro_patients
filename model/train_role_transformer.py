"""M2b: transformer role classifier (dictabert-tiny, 4 layers, 45M params, CC-BY-4.0) vs the classical model, SAME protocol:
  train on 80% of the training patients, tune the two thresholds on the other 20% (patient-grouped), then score the test sets.
  usage: model/.venv312/bin/python model/train_role_transformer.py [--final]
Input text for the transformer: <left context> [[ <number> ]] <right context>, digits kept (the model must see the number shape)."""
import json
import random
import sys
import time

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

import role_lib as R
import train_role_classical as T

REV = "2034285c0ae100faf8ccc4beb7314bc273f3cb05"
SNAP = next((R.ROOT / "hf_cache" / "models--dicta-il--dictabert-tiny" / "snapshots").glob(REV))
dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
torch.manual_seed(0); random.seed(0); np.random.seed(0)


def text(r):
    return f'{r["left"][-110:]} [[ {r["num"]} ]] {r["right"][:50]}'


def predict_tf(model, tok, rows, bs=64):
    model.eval(); out = []
    with torch.no_grad():
        for i in range(0, len(rows), bs):
            b = tok([text(r) for r in rows[i:i + bs]], truncation=True, max_length=96, padding=True, return_tensors="pt").to(dev)
            out.append(torch.softmax(model(**b).logits, -1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, len(R.LABELS)))


def tune(rows, p):
    tp = next((t for t in [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999] if R.metrics_unnamed(rows, p, t, 2)["wrong_promotion"] == 0), 1.01)
    td = next((t for t in [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99] if (lambda m: m["demoted"] and m["wrong_demotion"] / m["demoted"] <= 0.02)(R.metrics_unnamed(rows, p, 2, t))), 1.01)
    return tp, td


def main():
    final = "--final" in sys.argv
    train = [r for s in R.TRAIN_SETS for r in R.load(s)]
    pids = sorted({r["set"] + r["pid"] for r in train}); random.Random(1).shuffle(pids)
    hold = set(pids[: len(pids) // 5])
    fit_rows = [r for r in train if r["set"] + r["pid"] not in hold]; tune_rows = [r for r in train if r["set"] + r["pid"] in hold]
    # all unnamed (the ambiguous ones) + a sample of named, so that the batch is not 98% RESULT
    un = [r for r in fit_rows if not r["named"]]; nm = [r for r in fit_rows if r["named"]]
    random.Random(2).shuffle(nm); sample = un + nm[:8000]; random.Random(3).shuffle(sample)
    print("fit rows", len(sample), "unnamed", len(un), "tune rows", len(tune_rows), "tune unnamed", sum(not r["named"] for r in tune_rows))
    tok = AutoTokenizer.from_pretrained(SNAP)
    model = AutoModelForSequenceClassification.from_pretrained(SNAP, num_labels=len(R.LABELS)).to(dev)
    y = torch.tensor([R.LABELS.index(r["role"]) for r in sample])
    cnt = np.bincount(y.numpy(), minlength=len(R.LABELS)); w = torch.tensor(len(y) / (len(R.LABELS) * np.maximum(cnt, 1)), dtype=torch.float32).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4, weight_decay=0.01)
    EPOCHS, BS = 3, 32; steps = EPOCHS * ((len(sample) + BS - 1) // BS); sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-4, total_steps=steps, pct_start=0.1)
    t0 = time.time()
    for ep in range(EPOCHS):
        model.train(); perm = np.random.permutation(len(sample)); tot = 0
        for i in range(0, len(perm), BS):
            idx = perm[i:i + BS]
            b = tok([text(sample[j]) for j in idx], truncation=True, max_length=96, padding=True, return_tensors="pt").to(dev)
            loss = torch.nn.functional.cross_entropy(model(**b).logits, y[idx].to(dev), weight=w)
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step(); opt.zero_grad(); tot += float(loss)
        print(f"epoch {ep} loss {tot / (len(perm) / BS):.4f}  {time.time() - t0:.0f}s")
    tune_un = [r for r in tune_rows if not r["named"]]
    p_tf = predict_tf(model, tok, tune_un); tp_tf, td_tf = tune(tune_un, p_tf)
    mc = T.fit(fit_rows); p_c = T.predict(mc, tune_un); tp_c, td_c = tune(tune_un, p_c)
    print("thresholds  transformer", tp_tf, td_tf, " classical", tp_c, td_c)
    res = {"transformer": {"tau": [tp_tf, td_tf]}, "classical": {"tau": [tp_c, td_c]}}
    print("tune-fold unnamed: transformer", R.fmt(R.metrics_unnamed(tune_un, p_tf, tp_tf, td_tf))); print("                   classical  ", R.fmt(R.metrics_unnamed(tune_un, p_c, tp_c, td_c)))
    sets = ["test202", "val505", "lf6161_test"] + (["para_original", "para_terse", "para_verbose", "para_codeswitch"] if final else [])
    for s in sets:
        try: rows = [r for r in R.load(s) if not r["named"]]
        except FileNotFoundError: continue
        if not rows:
            print(s, "no unnamed items"); res["transformer"][s] = res["classical"][s] = {"n": 0}; continue
        a = R.metrics_unnamed(rows, predict_tf(model, tok, rows), tp_tf, td_tf); b = R.metrics_unnamed(rows, T.predict(mc, rows), tp_c, td_c)
        print(f"{s}\n  transformer: {R.fmt(a)} (vetoed {a.get('vetoed', 0)})\n  classical:   {R.fmt(b)} (vetoed {b.get('vetoed', 0)})")
        res["transformer"][s] = a; res["classical"][s] = b
    # cost proxy: CPU, 1 thread, batch 1
    torch.set_num_threads(1); model.cpu().eval(); x = tok([text(sample[0])], return_tensors="pt", truncation=True, max_length=96)
    with torch.no_grad():
        for _ in range(3): model(**x)
        t = time.time(); [model(**x) for _ in range(30)]
    res["cost"] = {"transformer_ms_per_item_cpu1": round((time.time() - t) / 30 * 1000, 1), "params": sum(p.numel() for p in model.parameters()),
                   "params_without_embeddings": sum(p.numel() for n, p in model.named_parameters() if "word_embeddings" not in n)}
    print(res["cost"])
    json.dump(res, open(R.ROOT / ("results_role_transformer_final.json" if final else "results_role_transformer.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
