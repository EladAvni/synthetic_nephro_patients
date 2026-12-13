"""Dense narrative course (feature 3) and the labs-with-comparisons paragraph (feature 4)."""
from lf_common import (G, D, INFUSIONS, DRUG_HE, MONTHS_HE, add_date, around_day, cmp_date, coarse_date, lab_approx,
                       lab_exact, lab_range, month_end, window_phrase)
from lf_tables import admin_dates


def treatment_link(tb, P, lf, R, peak_date, vdate):
    """'(לאחר מנת ריטוקסימאב הראשונה בסוף אפריל)' - tied to a real administration / drug start."""
    cands = []
    for k in INFUSIONS:
        if k in P.meds:
            cands += [("admin", k, d) for d in admin_dates(P, lf, k, vdate) if -10 <= (d - peak_date).days <= 60]
    for m in P.med_log:
        if m["action"] == "start" and m["med"] not in INFUSIONS:
            d = D.fromisoformat(m["date"])
            if -10 <= (d - peak_date).days <= 60 and d <= vdate:
                cands.append(("start", m["med"], d))
    if not cands:
        return
    kind, k, d = R.choice(cands)
    tb.add(" (")
    if kind == "admin":
        first = d == (lf.admin[k][0] if k == "ferinject" else P.meds[k]["start"])     # the drug's real first dose
        tb.add("לאחר מנת " + DRUG_HE[k] + (" הראשונה " if first else " "))
        late = d.day >= 21
        extra = dict(window_lo=D(d.year, d.month, 21).isoformat(), window_hi=month_end(d).isoformat()) if late \
            else dict(window_lo=D(d.year, d.month, 1).isoformat(), window_hi=month_end(d).isoformat())
        tb.add("ב")
        tb.add(("סוף " if late else "") + MONTHS_HE[d.month - 1], "DOSE_EVENT", drug=k, kind="administration",
               date=d.isoformat(), precision="window" if late else "month_no_year",
               gt_ref=f"dose:{k}@{d.isoformat()}", ordinal="first" if first else None, **extra)
    else:
        tb.add("לאחר התחלת ")
        tb.add(G.MEDS[k][1], "DRUG", drug=k)
        tb.add(" ")
        coarse_date(R, tb, d, "med_start")
    tb.add(")")


def narrative(tb, P, lf, R, vdate, cur):
    """One long sentence: base -> peak (approx value, approx day, treatment link) -> range -> now."""
    cr = lambda d: d["values"]["creatinine"]  # noqa: E731
    series = sorted([d for d in P.draws if "creatinine" in d["values"] and d["date"] < cur["date"]
                     and (cur["date"] - d["date"]).days <= 520], key=lambda d: d["date"])
    base = series[0] if series else None
    mid = series[1:]
    peak = None
    if base and mid:
        cand = max(mid, key=cr)
        peak = cand if cr(cand) >= 1.15 * cr(base) else None
    after = [d for d in mid if peak is None or d["date"] > peak["date"]][-3:]
    tb.add("מהלך: ה")
    tb.add(R.choice(["קריאטינין", "קראטינין", "creatinine"]), "LAB_NAME", group=f"n{len(tb.spans)}",
           test="creatinine", narrative_scope=True)
    if base:
        tb.add(" היה ")
        lab_exact(tb, P, R, base, "creatinine")
        tb.add(" ")
        coarse_date(R, tb, base["date"], "historical_lab_date")
    if peak:
        tb.add(", עלה ל-")
        lab_approx(tb, P, R, peak, "creatinine")
        tb.add(" ")
        around_day(R, tb, peak["date"], "historical_lab_date")
        treatment_link(tb, P, lf, R, peak["date"], vdate)
    if after:
        tb.add(R.choice([", ואז ירד בהדרגה ל-", ", ובהמשך ירד ל-", ", ובהמשך נע סביב "]) if peak
               else R.choice([", ובהמשך ", ", ואז נמדד "]))
        lab_range(tb, P, R, after, "creatinine") if len(after) >= 2 else lab_approx(tb, P, R, after[0], "creatinine")
        tb.add(" ")
        window_phrase(tb, [d["date"] for d in after], vdate, "historical_lab_date")
    ref = cr(after[-1]) if after else (cr(base) if base else None)
    now = cr(cur)
    word = "" if ref is None else ("עולה שוב ל-" if now > ref * 1.05 else
                                   ("ממשיך לרדת ל-" if now < ref * 0.95 else "יציב ב-"))
    tb.add(", וכעת " + word)
    lab_exact(tb, P, R, cur, "creatinine")
    if "egfr" in cur["values"] and R.random() < 0.6:
        tb.add(" (")
        G.add_lab_mention(tb, R, P, cur, "egfr", "en")
        tb.add(")")
    tb.add(".").nl(2)


def labs_with_comparisons(tb, P, lf, R, vdate, draw, prev_draws):
    """'Hb 11.9 (12.9 בתחילת החודש, 12.4 באוגוסט, baseline ~9 לפני כן)'. Returns the set of tests written."""
    vals = draw["values"]
    dp, dprec = G.date_phrase(R, draw["date"], vdate, prefix=False)
    tb.add(R.choice(["מעבדה אחרונה ", "בדיקות מ-", "Labs "]))
    add_date(tb, dp, draw["date"], dprec, "lab_date")
    tb.add(": ")
    order = [t for t in ["hemoglobin", "uacr", "potassium", "egfr", "albumin", "pth", "ferritin", "tsat", "calcium",
                         "phosphorus", "sodium", "bicarbonate", "ldl", "hba1c"] if t in vals]
    chosen = (order[:2] + R.sample(order[2:], min(len(order) - 2, R.randint(2, 4)))) if len(order) > 2 else order
    for i, test in enumerate(chosen):
        if i:
            tb.add(R.choice(["; ", ", "]))
        G.add_lab_mention(tb, R, P, draw, test, R.choice(["he", "en"]), show_unit=True if test == "uacr" else None)
        prevs = [pd for pd in prev_draws if test in pd["values"] and pd["date"] < draw["date"]]
        if test not in ("hemoglobin", "uacr", "potassium", "egfr") or not prevs:
            continue
        tb.add(" (")
        for j, pd in enumerate(reversed(prevs[-R.randint(1, 3):])):
            if j:
                tb.add(", ")
            mid = lab_exact(tb, P, R, pd, test, historical=True)
            tb.add(" ")
            cmp_date(R, tb, pd["date"], draw["date"], vdate, "historical_lab_date", group=mid)
        if test in ("hemoglobin", "uacr") and len(prevs) >= 2 and R.random() < 0.5:
            old = prevs[0]["values"][test]
            bv = round(old) if old < 100 else int(round(old, -1))
            tb.add(", baseline ~")
            tb.add(str(bv), "LAB_VALUE", test=test, approx=True, undated_baseline=True,
                   unit=G.LABS[test]["unit"], value_as_written=float(bv))
            lf.undated.append(dict(test=test, value=bv, doc_date=vdate.isoformat()))
            tb.add(" לפני כן")
        tb.add(")")
    tb.add(".").nl(2)
    return set(chosen)
