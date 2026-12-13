"""Model A, shared code: data loading, features, decision rule, metrics. Training/tuning sets only come from dev seeds
(dev101, dev303, lf7001) and the long-form TRAIN split. Test sets are loaded only by evaluate functions."""
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
LABELS = ["RESULT", "HISTORICAL_RESULT", "QUALITATIVE", "OTHER"]  # classes the rules can emit; others have no data (see BUDGET.md)
NONLAB = {"QUALITATIVE", "OTHER"}
TRAIN_SETS = ["dev101", "dev303", "lf7001", "lf6161_train"]


def load(name):
    p = ROOT / "data" / f"role_{name}.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def shape(num):
    return re.sub(r"\d", "#", num)


def texts(rows, lw=70, rw=35):
    """left window, right window (digits -> '#'), number shape: three strings per item."""
    d = lambda s: re.sub(r"\d", "#", s)
    L = [d(r["left"])[-lw:] for r in rows]
    R = [d(r["right"])[:rw] for r in rows]
    S = [("n" + shape(r["num"]) + (" named" if r["named"] else " unnamed") + (" hist" if r["hist"] else "")) for r in rows]
    return L, R, S


def metrics_unnamed(rows, proba, tau_promote, tau_demote):
    """Decision rule: for an UNNAMED item the model may
       - promote: label RESULT/HISTORICAL_RESULT with p >= tau_promote   (panel shows it as a lab, marked 'suggested')
       - demote:  label QUALITATIVE/OTHER with p >= tau_demote           (panel shows it as 'not a lab, suggested', never hidden)
       - else: undecided, shown exactly as the rules show it.
       wrong_promotion = a true non-lab promoted = a NEW WRONG VALUE (hard gate: must be 0)."""
    idx = [i for i, r in enumerate(rows) if not r["named"]]
    out = dict(n=len(idx), real=0, nonlab=0, promoted=0, promo_ok=0, wrong_promotion=0, demoted=0, demo_ok=0, wrong_demotion=0)
    for i in idx:
        r = rows[i]
        pl = proba[i, [LABELS.index("RESULT"), LABELS.index("HISTORICAL_RESULT")]].sum()
        pn = proba[i, [LABELS.index("QUALITATIVE"), LABELS.index("OTHER")]].sum()
        real = r["role"] in ("RESULT", "HISTORICAL_RESULT")
        out["real" if real else "nonlab"] += 1
        glued = bool(re.search(r"[A-Za-z]$", r["left"]))   # GUARD: a number glued to letters ("PO43.1") may be a mis-tokenized value: never promote
        if glued and pl >= tau_promote:
            out["vetoed"] = out.get("vetoed", 0) + 1
        elif pl >= tau_promote:
            out["promoted"] += 1
            if real: out["promo_ok"] += 1
            else: out["wrong_promotion"] += 1
        elif pn >= tau_demote:
            out["demoted"] += 1
            if not real: out["demo_ok"] += 1
            else: out["wrong_demotion"] += 1
    return out


def fmt(m):
    pr = f'{m["promo_ok"]}/{m["promoted"]}' if m["promoted"] else "0/0"
    dm = f'{m["demo_ok"]}/{m["demoted"]}' if m["demoted"] else "0/0"
    return (f'unnamed n={m["n"]} (real {m["real"]}, non-lab {m["nonlab"]}) | promoted ok {pr} of real {m["real"]} '
            f'| WRONG PROMOTIONS {m["wrong_promotion"]} | demoted ok {dm} of non-lab {m["nonlab"]} | wrong demotions {m["wrong_demotion"]}')
