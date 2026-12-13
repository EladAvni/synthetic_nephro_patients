"""Which unnamed items does the classical model get wrong, and how does a trivial unit heuristic do?"""
import re
import sys

import numpy as np

import role_lib as R
import train_role_classical as T

UNIT = re.compile(r"^\s*(?:mg|g|mmol|mmol/l|meq|u|iu|µ|μ|ml|ng|pg|%|x10|k/|10\^|/)", re.I)

train = [r for s in R.TRAIN_SETS for r in R.load(s)]
m = T.fit(train)
for s in ["test202", "lf6161_test"]:
    rows = R.load(s)
    p = T.predict(m, rows)
    un = [i for i, r in enumerate(rows) if not r["named"]]
    heur_wrong = sum(1 for i in un if rows[i]["role"] in R.NONLAB and UNIT.match(rows[i]["right"]))
    heur_prom = sum(1 for i in un if UNIT.match(rows[i]["right"]))
    print(s, "unit-heuristic promotes", heur_prom, "of", len(un), "wrong", heur_wrong,
          "| non-lab with a unit after the number:", sum(1 for i in un if rows[i]["role"] in R.NONLAB and UNIT.match(rows[i]["right"])), "of", sum(1 for i in un if rows[i]["role"] in R.NONLAB))
    for i in un:
        r = rows[i]
        pl = p[i, [0, 1]].sum()
        if (r["role"] in R.NONLAB and pl >= 0.9) or (r["role"] not in R.NONLAB and pl < 0.9):
            print("  ", r["role"], round(float(pl), 3), repr(r["left"][-60:]), "|", r["num"], "|", repr(r["right"][:30]))
