"""M2a: classical role classifier. char n-grams (binary) of left/right context + number shape -> logistic regression.
Tunes the two confidence thresholds by patient-grouped out-of-fold prediction on TRAIN sets only, then evaluates on test sets.
usage: .venv/bin/python model/train_role_classical.py [--final]   (--final also scores the paraphrase sets; run once)"""
import json
import sys
import time

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

import role_lib as R

def fit(rows, C=2.0):
    L, Rr, S = R.texts(rows)
    vl = CountVectorizer(analyzer="char", ngram_range=(2, 5), binary=True, min_df=4, lowercase=True)
    vr = CountVectorizer(analyzer="char", ngram_range=(1, 4), binary=True, min_df=4, lowercase=True)
    vs = CountVectorizer(analyzer="word", binary=True, token_pattern=r"\S+")
    X = hstack([vl.fit_transform(L), vr.fit_transform(Rr), vs.fit_transform(S)]).tocsr()
    y = np.array([R.LABELS.index(r["role"]) for r in rows])
    clf = LogisticRegression(C=C, max_iter=2000, class_weight="balanced").fit(X, y)
    return (vl, vr, vs, clf)


def predict(m, rows):
    vl, vr, vs, clf = m
    L, Rr, S = R.texts(rows)
    X = hstack([vl.transform(L), vr.transform(Rr), vs.transform(S)]).tocsr()
    p = np.zeros((len(rows), len(R.LABELS)))
    p[:, clf.classes_] = clf.predict_proba(X)
    return p


def main():
    final = "--final" in sys.argv
    train = [r for s in R.TRAIN_SETS for r in R.load(s)]
    print("train rows", len(train), {k: sum(1 for r in train if r["role"] == k) for k in R.LABELS},
          "unnamed", sum(1 for r in train if not r["named"]))
    groups = np.array([r["set"] + r["pid"] for r in train])
    oof = np.zeros((len(train), len(R.LABELS)))
    for tr, te in GroupKFold(n_splits=5).split(train, groups=groups):
        m = fit([train[i] for i in tr])
        oof[te] = predict(m, [train[i] for i in te])
    # thresholds: smallest tau_promote with ZERO wrong promotions out-of-fold; tau_demote for >=0.98 demotion precision
    best = None
    for tp in [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999]:
        mm = R.metrics_unnamed(train, oof, tp, 2)
        if mm["wrong_promotion"] == 0: best = tp; break
    tau_p = best if best is not None else 1.01
    tau_d = 1.01
    for td in [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99]:
        mm = R.metrics_unnamed(train, oof, 2, td)
        if mm["demoted"] and mm["wrong_demotion"] / mm["demoted"] <= 0.02: tau_d = td; break
    print("OOF (train patients, grouped 5-fold): tau_promote", tau_p, "tau_demote", tau_d)
    print("  ", R.fmt(R.metrics_unnamed(train, oof, tau_p, tau_d)))
    t0 = time.time(); m = fit(train); print("fit s", round(time.time() - t0, 1), "features", sum(len(v.vocabulary_) for v in m[:3]))
    sets = ["test202", "val505", "lf6161_test"] + (["para_original", "para_terse", "para_verbose", "para_codeswitch"] if final else [])
    res = {"tau_promote": tau_p, "tau_demote": tau_d}
    for s in sets:
        try: rows = R.load(s)
        except FileNotFoundError: continue
        p = predict(m, rows)
        mm = R.metrics_unnamed(rows, p, tau_p, tau_d)
        acc = float(np.mean([R.LABELS[i] == r["role"] for i, r in zip(p.argmax(1), rows)]))
        print(f"{s}: all-items 4-class acc {acc:.4f} | ", R.fmt(mm))
        res[s] = dict(mm, acc=acc)
    json.dump(res, open(R.ROOT / ("results_role_classical_final.json" if final else "results_role_classical.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
