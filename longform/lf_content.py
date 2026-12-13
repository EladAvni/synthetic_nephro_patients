"""Background units (copy-forward), qualitative / negated findings, ordered tests, titers."""
import datetime as dt

from lf_common import G, D, LADDERS, INFUSIONS, MONTHS_HE, add_date, replay, unit_text

QUAL_POOL = {
    "phosphorus": ["זרחן תקין", "phosphorus normal"],
    "magnesium": ["מגנזיום תקין {x}", "magnesium normal {x}"],
    "liver_enzymes": ["אנזימי כבד תקינים", "liver enzymes normal"],
    "calcium": ["סידן תקין", "calcium normal"],
    "tsh": ["TSH תקין", "TSH within normal limits"],
    "b12": ["B12 בטווח התקין", "b12 normal"],
}
QUAL_TEST = {"phosphorus": "phosphorus", "calcium": "calcium"}
NEG_POOL = {
    "iron_deficiency": ["אין חוסר ברזל", "no iron deficiency"],
    "monoclonal_peak": ["לא זוהה פיק מונוקלונלי", "no monoclonal peak detected"],
    "urine_dipstick": ["אין בדיקת שתן (דיפסטיק) עדכנית", "no recent urine dipstick"],
    "hematuria": ["ללא המטוריה", "no hematuria"],
    "hydronephrosis": ["ללא הידרונפרוזיס", "no hydronephrosis"],
    "edema": ["ללא בצקות", "no edema"],
}
ORDER_POOL = [("CBC", "cbc"), ("ספירה", "cbc"), ("ferritin", "ferritin"), ("TSAT", "tsat"), ("B12", "b12"),
              ("PTH", "pth"), ("ויטמין D", "vitamin_d"), ("vitamin D", "vitamin_d"), ("HbA1c", "hba1c"),
              ("ליפידים", "lipids"), ("lipids", "lipids"), ("תפקודי כליות", "renal_function"),
              ("אלקטרוליטים", "electrolytes"), ("UACR", "uacr"), ("אלבומין", "albumin"), ("CRP", "crp"),
              ("חומצה אורית", "uric_acid"), ("סידן", "calcium"), ("זרחן", "phosphorus"), ("TSH", "tsh")]
SERO_PLAN = {
    "anca": [("p-ANCA", "חיובי"), ("anti-mpo", "חיובי")],
    "lupus": [("ANA", "חיובי"), ("anti-dsDNA", "חיובי")],
}
UNIT_NAMES = ("dx", "history", "therapy", "finding")


# --------------------------------------------------------------------------- qualitative / negated / ordered / titers
def qual_span(tb, R, concept, vdate):
    txt = R.choice(QUAL_POOL[concept])
    extra = {}
    if "{x}" in txt:
        x = f"{R.uniform(1.9, 2.6):.1f}"
        txt = txt.replace("{x}", x)
        extra = dict(numeric_mentioned=float(x), not_a_lab=True)
    tb.add(txt, "QUALITATIVE", concept=concept, result="normal", test=QUAL_TEST.get(concept),
           gt_ref=f"qual:{concept}@{vdate.isoformat()}", date=vdate.isoformat(), **extra)


def neg_span(tb, R, concept, vdate):
    tb.add(R.choice(NEG_POOL[concept]), "NEGATED_FINDING", concept=concept, polarity="negated",
           gt_ref=f"neg:{concept}@{vdate.isoformat()}", date=vdate.isoformat())


def titer_span(tb, analyte, titer, d, ref, R):
    """'1:80 ב-18/08/2026' or '1:1280 בדצמבר 2025'."""
    mid = f"t{len(tb.spans)}_{R.randint(1000, 9999)}"
    gref = f"titer:{analyte}@{d.isoformat()}"
    tb.add(titer, "TITER", group=mid, analyte=analyte, kind="titer", value=titer, gt_ref=gref, date=d.isoformat())
    tb.add(" ")
    if R.random() < 0.5 or (ref - d).days < 90:
        tb.add("ב-")
        add_date(tb, d.strftime("%d/%m/%Y"), d, "day", "titer_date", group=mid, gt_ref=gref)
    else:
        tb.add("ב")
        add_date(tb, f"{MONTHS_HE[d.month - 1]} {d.year}", d, "month", "titer_date", group=mid, gt_ref=gref)


def ratio_span(tb, R, draw, uacr):
    v = round(uacr / 1000 * 1.5 + 0.05, 2)
    mid = f"u{len(tb.spans)}"
    tb.add(R.choice(["יחס חלבון/קריאטינין ", "protein/creatinine ratio "]))
    gref = f"ratio:upcr@{draw['date'].isoformat()}"
    tb.add(f"{v:g}", "TITER", group=mid, analyte="upcr", kind="ratio", value=v, unit="mg/mg", gt_ref=gref,
           date=draw["date"].isoformat())
    tb.add(" mg/mg (")
    add_date(tb, draw["date"].strftime("%d/%m/%Y"), draw["date"], "day", "titer_date", group=mid, gt_ref=gref)
    tb.add(")")


def make_sero(P, R):
    out = {}
    plan = SERO_PLAN.get(P.etio, [(R.choice(["ANA", "p-ANCA", "anti-dsDNA"]), "שלילי/גבולי")])
    steps = [20, 40, 80, 160, 320, 640, 1280]
    for an, qual in plan:
        d = P.fu_start + dt.timedelta(days=R.randint(10, 120))
        pos = qual == "חיובי"
        i = R.randint(3, 6) if pos else R.randint(0, 2)
        series = []
        for _ in range(R.randint(2, 4)):
            if d > G.END:
                break
            series.append((d, f"1:{steps[i]}", qual))
            d = d + dt.timedelta(days=R.randint(110, 260))
            i = max(0, min(6, i + R.choice([-2, -1, -1, 0, 1]))) if pos else max(0, min(2, i + R.choice([-1, 0, 1])))
        out[an] = series
    return out


def latest_sero(lf, vdate):
    best = None
    for an, series in lf.sero.items():
        for (d, titer, qual) in series:
            if d <= vdate and (best is None or d > best[0]):
                best = (d, an, titer, qual)
    return best


# --------------------------------------------------------------------------- background units
def unit_dx(tb, P, R, vdate):
    n0, s0 = tb.n, len(tb.spans)
    tb.add(R.choice(["רקע: ", "ברקע: ", "רקע כולל "]))
    if P.etio == "transplant":
        tb.add(f"השתלת כליה מתורם {R.choice(['חי', 'מת'])} ב-{P.etio_onset} על רקע ")
        tb.add(R.choice(["נפרופתיה סוכרתית", "גלומרולונפריטיס", "ADPKD", "מחלה לא ידועה"]))
        tb.add(". ")
    else:
        G.add_dx(tb, P.etio_he, G.ETIO[P.etio]["dx"][0][1], "renal")
        tb.add(f" שאובחנה לפני כ-{max(1, vdate.year - P.etio_onset)} שנים. ")
    if P.comorb:
        tb.add("בנוסף ")
        for i, c in enumerate(R.sample(P.comorb, min(len(P.comorb), R.randint(1, 3)))):
            if i:
                tb.add(", ")
            G.add_dx(tb, G.COMORB[c][0].lower(), G.COMORB[c][1], G.COMORB[c][3])
        tb.add(". ")
    return dict(unit_text(tb, n0, s0, vdate), asof=vdate)


def unit_history(tb, P, R, vdate):
    ev = [e for e in P.events if e["date"] < vdate][-4:]
    n0, s0 = tb.n, len(tb.spans)
    if ev:
        tb.add(R.choice(["עבר: ", "ברקע גם ", "היסטוריה: "]))
        for i, e in enumerate(ev):
            if i:
                tb.add("; ")
            tb.add(G.event_history_line(P, e), "EVENT", event=e["type"], relevance=G.EVENT_INFO[e["type"]][1],
                   date=e["date"].isoformat(), precision="year")
        tb.add(". ")
    return dict(unit_text(tb, n0, s0, vdate), asof=vdate, n_events=len(ev))


def key_drugs(P, vdate):
    act = [k for k in sorted(P.meds) if P.has_med(k, vdate) and k not in INFUSIONS]
    return ([k for k in act if k in LADDERS] + [k for k in act if k not in LADDERS])[:3]


def unit_therapy(tb, P, lf, R, vdate):
    n0, s0 = tb.n, len(tb.spans)
    ks = key_drugs(P, vdate)
    if ks:
        tb.add(R.choice(["טיפול נוכחי: ", "בטיפול: ", "מטופל/ת ב-"]))
        for i, k in enumerate(ks):
            if i:
                tb.add(", ")
            tb.add(G.MEDS[k][1], "DRUG", drug=k)
            tb.add(" ")
            tb.add(lf.dose_at(k, vdate), "DOSE", drug=k, asof=vdate.isoformat())
        tb.add(". ")
    return dict(unit_text(tb, n0, s0, vdate), asof=vdate)


def unit_finding(tb, P, lf, R, vdate):
    n0, s0 = tb.n, len(tb.spans)
    ls = latest_sero(lf, vdate)
    if ls:
        d, an, titer, qual = ls
        tb.add(R.choice(["סרולוגיה לאחרונה: ", "ממצא קודם: "]) + f"{an} {qual} ")
        titer_span(tb, an, titer, d, vdate, R)
    else:
        tb.add("בבירור קודם ")
        neg_span(tb, R, R.choice(["monoclonal_peak", "iron_deficiency"]), vdate)
    tb.add(". ")
    return dict(unit_text(tb, n0, s0, vdate), asof=vdate, sero_date=ls[0] if ls else None)


def build_background(P, lf, R, vdate):
    """Per unit: fresh, or a verbatim copy of the previous letter's. Returns (units, set of fresh names)."""
    from lf_common import TB
    scratch, prev, units, fresh = TB(), lf.units, {}, set()
    maker = dict(dx=unit_dx, history=unit_history, therapy=lambda t, p, r, v: unit_therapy(t, p, lf, r, v),
                 finding=lambda t, p, r, v: unit_finding(t, p, lf, r, v))
    for name in UNIT_NAMES:
        pu = prev.get(name)
        if pu is None:
            new = True
        elif name == "dx":
            new = False
        elif name == "history":
            new = len([e for e in P.events if e["date"] < vdate][-4:]) != pu.get("n_events", 0)
        elif name == "therapy":
            new = R.random() < 0.45
        else:
            ls = latest_sero(lf, vdate)
            new = bool(ls and (pu.get("sero_date") is None or ls[0] > pu["sero_date"])) or R.random() < 0.25
        units[name] = maker[name](scratch, P, R, vdate) if new else pu
        if new:
            fresh.add(name)
    return units, fresh


def write_background(tb, lf, vdate, units, suffix, fresh):
    """Render the paragraph. Copies carry is_copy_forward; units that are fresh in this letter do not
    (unless the paragraph is the letter's second rendering, where `fresh` is empty). DOSE spans whose text
    differs from the current dose are marked stale."""
    stale = []

    def stale_fn(s, txt):
        if s["label"] == "DOSE":
            stale.append(txt != lf.dose_at(s["meta"].get("drug"), vdate))
            return stale[-1]
        return None

    for name in UNIT_NAMES:
        replay(tb, units[name], f"{suffix}{name}", flag_copy=name not in fresh, stale_fn=stale_fn)
    return stale
