"""Shared constants, per-patient state and low-level text helpers for the long-form generator."""
import datetime as dt
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import generate_patients as G  # noqa: E402

D = G.D
# Qwen occasionally leaks CJK / Cyrillic / Arabic / Hangul characters into Hebrew text: such output is rejected
FOREIGN_SCRIPT = re.compile(r"[\u0400-\u04ff\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
TB = G.TB
MONTHS_HE = G.MONTHS_HE

# drugs that exist only in this set (added to the simulator's drug table, in this process only)
EXTRA_MEDS = {
    "vit_d": ("VITAMIN D3 TAB 50,000 IU", "cholecalciferol", "50,000 IU", "פעם בשבוע", "מחסור בוויטמין D"),
    "gabapentin": ("NEURONTIN CAP 100 mg", "gabapentin", "100 mg", "1X1 בערב", "כאב נוירופתי"),
}
G.MEDS.update(EXTRA_MEDS)

LADDERS = {
    "prednisone": ["20 mg", "15 mg", "10 mg", "9.5 mg", "7.5 mg", "5 mg"],
    "losartan": ["25 mg", "50 mg", "100 mg"],
    "ramipril": ["1.25 mg", "2.5 mg", "5 mg", "10 mg"],
    "furosemide": ["20 mg", "40 mg", "80 mg"],
    "darbepoetin": ["30 mcg", "40 mcg", "60 mcg", "80 mcg"],
    "allopurinol": ["100 mg", "200 mg", "300 mg"],
    "mmf": ["500 mg", "750 mg", "1000 mg"],
    "amlodipine": ["2.5 mg", "5 mg", "10 mg"],
    "atorvastatin": ["10 mg", "20 mg", "40 mg"],
    "tacrolimus": ["2.5 mg", "3 mg", "3.5 mg"],
}
WARNINGS = {
    "rituximab": ["dose by renal function!"],
    "allopurinol": ["dose by renal function!"],
    "apixaban": ["high fall risk", "מינון לפי תפקוד כליות!"],
    "tamsulosin": ["high fall risk"],
    "gabapentin": ["high fall risk", "dose by renal function!"],
    "metformin": ["להפסיק אם eGFR<30"],
    "valacyclovir": ["מינון לפי תפקוד כליות!"],
}
INFUSIONS = ("rituximab", "darbepoetin", "ferinject")
DRUG_HE = {"rituximab": "ריטוקסימאב", "darbepoetin": "דרבפואטין", "ferinject": "פרינג'קט"}
ROMAN = {"2": "ii", "3a": "iiia", "3b": "iiib", "4": "iv", "5": "v"}


@dataclass
class LF:
    """Per-patient long-form state (replaces module-level globals)."""
    dose_sched: dict = field(default_factory=dict)   # drug -> [(date, dose text)]
    admin: dict = field(default_factory=dict)        # drug -> [dates of administration]
    sero: dict = field(default_factory=dict)         # analyte -> [(date, titer text, qualifier)]
    units: dict = field(default_factory=dict)        # previous letter's background units
    undated: list = field(default_factory=list)      # baselines written without a date
    rewrite: object = None                           # optional Rewriter (Qwen) for the prose regions

    def dose_at(self, key, d):
        sched = self.dose_sched.get(key)
        if not sched:
            return G.MEDS[key][2]
        cur = sched[0][1]
        for (dd, dose) in sched:
            if dd <= d:
                cur = dose
        return cur


def add_date(tb, text, d, precision, role, **meta):
    return tb.add(text, "DATE", date=d.isoformat(), precision=precision, role=role, **meta)


def mention(P, draw, test):
    P.mentioned.add((draw["idx"], test))


def month_end(d):
    nxt = D(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - dt.timedelta(days=1)


def auto_ref(s, asof):
    """A stable gt_ref for background spans, so copies of them can be merged with the original mention."""
    lab = s["label"]
    if s.get("gt_ref"):
        return s["gt_ref"]
    if lab == "DIAGNOSIS":
        return f"dx:{s.get('icd')}"
    if lab == "EVENT":
        return f"event:{s.get('event')}@{s.get('date')}"
    if lab == "DRUG":
        return f"med:{s.get('drug')}"
    if lab == "DOSE":
        return f"dosestate:{s.get('drug')}@{asof.isoformat()}"
    return None


def unit_text(tb, start_n, start_spans, asof):
    """Snapshot of what was written since (start_n, start_spans): text + relative spans."""
    full = tb.text()[start_n:tb.n]
    spans = []
    for s in tb.spans[start_spans:]:
        meta = {k: v for k, v in s.items() if k not in ("start", "end", "label", "text")}
        ref = auto_ref(s, asof)
        if ref:
            meta["gt_ref"] = ref
        spans.append(dict(rs=s["start"] - start_n, re=s["end"] - start_n, label=s["label"], meta=meta))
    return dict(text=full, spans=spans)


def replay(tb, unit, suffix, flag_copy=True, stale_fn=None):
    """Write a stored unit verbatim (copy-forward); every span keeps its gt_ref and gets is_copy_forward."""
    pos = 0
    for s in sorted(unit["spans"], key=lambda x: x["rs"]):
        if s["rs"] > pos:
            tb.add(unit["text"][pos:s["rs"]])
        meta = dict(s["meta"])
        if "group" in meta:
            meta["group"] = f"{meta['group']}{suffix}"
        if flag_copy:
            meta["is_copy_forward"] = True
        if stale_fn is not None:
            st = stale_fn(s, unit["text"][s["rs"]:s["re"]])
            if st is not None:
                meta["stale"] = st
        tb.add(unit["text"][s["rs"]:s["re"]], s["label"], **meta)
        pos = s["re"]
    if pos < len(unit["text"]):
        tb.add(unit["text"][pos:])


# --------------------------------------------------------------------------- imprecise date phrases
def window_phrase(tb, dates, ref, role):
    """Month window ('מאי–יוני') covering the given draw dates."""
    lo, hi = min(dates), max(dates)
    same_year = lo.year == ref.year and hi.year == ref.year
    tb.add("ב")
    iso = [x.isoformat() for x in dates]
    if (lo.year, lo.month) == (hi.year, hi.month):
        txt = MONTHS_HE[lo.month - 1] + ("" if same_year else f" {lo.year}")
        add_date(tb, txt, lo, "month_no_year" if same_year else "month", role,
                 window_lo=D(lo.year, lo.month, 1).isoformat(), window_hi=month_end(lo).isoformat(), dates=iso)
    else:
        txt = f"{MONTHS_HE[lo.month - 1]}–{MONTHS_HE[hi.month - 1]}" + ("" if same_year else f" {hi.year}")
        add_date(tb, txt, lo, "window", role, window_lo=D(lo.year, lo.month, 1).isoformat(),
                 window_hi=month_end(hi).isoformat(), dates=iso)


def coarse_date(R, tb, d, role, **meta):
    """A deliberately imprecise date: end/start of year, month+year, or a plain day."""
    opts = ["month", "day"] + (["end_year"] if d.month >= 10 else []) + (["start_year"] if d.month <= 3 else [])
    k = R.choice(opts)
    if k == "end_year":
        tb.add("בסוף ")
        add_date(tb, str(d.year), d, "window", role, window_lo=D(d.year, 10, 1).isoformat(),
                 window_hi=D(d.year, 12, 31).isoformat(), **meta)
    elif k == "start_year":
        tb.add("בתחילת ")
        add_date(tb, str(d.year), d, "window", role, window_lo=D(d.year, 1, 1).isoformat(),
                 window_hi=D(d.year, 3, 31).isoformat(), **meta)
    elif k == "month":
        tb.add("ב")
        add_date(tb, f"{MONTHS_HE[d.month - 1]} {d.year}", d, "month", role, **meta)
    else:
        tb.add("ב-")
        add_date(tb, d.strftime("%d/%m/%Y"), d, "day", role, **meta)


def around_day(R, tb, d, role, **meta):
    """'בסביבות 18/04' - the written day is up to 2 days off the true draw date."""
    w = d + dt.timedelta(days=R.randint(-2, 2))
    tb.add("בסביבות ")
    add_date(tb, w.strftime("%d/%m"), d, "approx", role, tol=4, written_as="day_no_year", **meta)


def cmp_date(R, tb, d, cur_d, ref, role, **meta):
    """Date of an earlier value in a parenthetical comparison."""
    days = (cur_d - d).days
    if (d.year, d.month) == (cur_d.year, cur_d.month) and d.day <= 10 and days > 3:
        add_date(tb, "בתחילת החודש", d, "window", role, window_lo=D(d.year, d.month, 1).isoformat(),
                 window_hi=D(d.year, d.month, 10).isoformat(), **meta)
    elif 24 <= days <= 40 and R.random() < 0.5:
        add_date(tb, "לפני כחודש", d, "approx", role, tol=10, **meta)
    elif days < 300 and R.random() < 0.6:
        tb.add("ב")
        add_date(tb, MONTHS_HE[d.month - 1], d, "month_no_year", role, **meta)
    else:
        txt, prec = G.date_phrase(R, d, ref, None, prefix=True)
        add_date(tb, txt, d, prec, role, **meta)


# --------------------------------------------------------------------------- lab value variants
def lab_exact(tb, P, R, draw, test, historical=False, with_unit=False, **meta):
    L = G.LABS[test]
    v = draw["values"][test]
    s = G.fmtv(v, L["dec"])
    mid = f"v{len(tb.spans)}_{R.randint(1000, 9999)}"
    tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=f"{test}@{draw['date'].isoformat()}", unit=L["unit"],
           value_canonical=v, value_as_written=float(s), historical=historical, **meta)
    if with_unit:
        tb.add(" ")
        tb.add(L["unit"], "LAB_UNIT", group=mid, test=test, unit=L["unit"])
    mention(P, draw, test)
    return mid


def lab_approx(tb, P, R, draw, test):
    """'~3.3' - one decimal; the tilde sits outside the span, the span carries approx=True."""
    v = draw["values"][test]
    s = f"{v:.1f}"
    mid = f"a{len(tb.spans)}_{R.randint(1000, 9999)}"
    tb.add("~")
    tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=f"{test}@{draw['date'].isoformat()}",
           unit=G.LABS[test]["unit"], value_canonical=v, value_as_written=float(s), approx=True)
    mention(P, draw, test)
    return mid


def lab_range(tb, P, R, draws, test):
    """'~1.8-2' covering several draws: one span, gt_refs for each draw."""
    vs = [d["values"][test] for d in draws]
    lo, hi = round(min(vs), 1), round(max(vs), 1)
    if hi <= lo:
        hi = round(lo + 0.1, 1)
    mid = f"r{len(tb.spans)}_{R.randint(1000, 9999)}"
    tb.add("~")
    tb.add(f"{lo:g}-{hi:g}", "LAB_VALUE", group=mid, test=test, unit=G.LABS[test]["unit"], approx=True,
           range_lo=lo, range_hi=hi, gt_refs=[f"{test}@{d['date'].isoformat()}" for d in draws],
           values_canonical=[round(x, 3) for x in vs])
    for d in draws:
        mention(P, d, test)
    return mid
