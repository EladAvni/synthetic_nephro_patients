"""Export the classical role classifier (trained on TRAIN_SETS only, same fit as train_role_classical.py) to JSON for a JS featurizer.
Also writes parity vectors: probabilities computed by sklearn for 300 rows, to be compared with the JS output.
usage: .venv/bin/python model/export_role_classical.py"""
import json
import numpy as np
import role_lib as R
import train_role_classical as T

train = [r for s in R.TRAIN_SETS for r in R.load(s)]
vl, vr, vs, clf = T.fit(train)
W = clf.coef_.astype(np.float32); b = clf.intercept_.astype(np.float32)
classes = [R.LABELS[c] for c in clf.classes_]
def pack(v, off):
    voc = {k: [int(i)] for k, i in v.vocabulary_.items()}
    return {k: [round(float(x), 4) for x in W[:, off + i]] for k, (i,) in voc.items()}
o1, o2 = len(vl.vocabulary_), len(vl.vocabulary_) + len(vr.vocabulary_)
model = {"labels": classes, "intercept": [round(float(x), 4) for x in b], "tau_demote": 0.5, "window": {"left": 70, "right": 35},
         "left": {"n": [2, 5], "w": pack(vl, 0)}, "right": {"n": [1, 4], "w": pack(vr, o1)}, "shape": {"w": pack(vs, o2)}}
out = R.ROOT / "export" / "role_classical.json"
out.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")))
print("features", o2 + len(vs.vocabulary_), "bytes", out.stat().st_size)
# parity set: rows from test202 + lf6161_test unnamed; probabilities from the ORIGINAL (unrounded) sklearn model and from rounded weights
rows = [r for s in ("test202", "lf6161_test", "val505") for r in R.load(s) if not r["named"]][:200] + [r for r in R.load("lf6161_test")][:100]
p = T.predict((vl, vr, vs, clf), rows)
par = [{"left": r["left"], "right": r["right"], "num": r["num"], "named": r["named"], "hist": r["hist"], "p": [round(float(x), 5) for x in p[i]]} for i, r in enumerate(rows)]
(R.ROOT / "export" / "role_parity.json").write_text(json.dumps({"classes": classes, "rows": par}, ensure_ascii=False))
print("parity rows", len(par), "classes", classes)
