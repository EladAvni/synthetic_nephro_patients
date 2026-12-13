"""Briefs for unrelated-case letters that carry incidental data points (written by sub agents, not Qwen).

For every patient in the set: 2-4 letters 3-25 years before the end of the record, each with a specialty/scenario
and 1-3 incidental data points (numeric labs drawn consistently with the patient, or a qualitative result).
    python3 longform/make_briefs.py patients_longform_llm --out longform/work/briefs --seed 515
"""
import argparse
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lf_common import G  # noqa: E402
from make_unrelated import FEMALE_ONLY, TOPICS, pick_dates  # noqa: E402

NUMERIC = {  # test -> (lo, hi) of a plausible incidental draw
    "hba1c": (5.0, 7.8), "glucose": (78, 150), "ldl": (70, 165), "hemoglobin": (11.2, 15.4), "wbc": (5.0, 11.5),
    "platelets": (170, 380), "crp": (0.6, 14.0), "calcium": (8.8, 10.1), "uric_acid": (3.5, 8.0), "creatinine": None,
}
QUALITATIVE = [("liver_enzymes", ["אנזימי כבד תקינים", "תפקודי כבד תקינים", "LFT normal", "ALT ו-AST תקינים"]),
               ("thyroid", ["TSH תקין", "תפקודי בלוטת התריס תקינים"]),
               ("cbc", ["ספירת דם תקינה", "CBC תקין"])]


def baseline_creatinine(pat):
    cr = sorted((x["date"], x["value"]) for x in pat["ground_truth"]["labs"] if x["test"] == "creatinine")
    return cr[0][1] if cr else 0.9


def brief_for(R, pat, seq, vdate):
    info = pat["patient"]
    female = info["sex"] == "F"
    birth = dt.date.fromisoformat(info["birth_date"])
    age = vdate.year - birth.year - ((vdate.month, vdate.day) < (birth.month, birth.day))
    topic, dtype, dept, scenarios = R.choice([t for t in TOPICS if female or t[0] not in FEMALE_ONLY])
    points = []
    for test in R.sample(sorted(NUMERIC), R.randint(1, 2)):
        if test == "creatinine":
            v = max(0.6, baseline_creatinine(pat) * R.uniform(0.55, 0.95))
        else:
            lo, hi = NUMERIC[test]
            v = R.uniform(lo, hi) + (0.6 if test == "hemoglobin" and not female else 0)
        text = G.fmtv(v, G.LABS[test]["dec"])
        points.append(dict(kind="numeric", test=test, value=float(text), text=text, unit=G.LABS[test]["unit"],
                           names=G.LABS[test]["he"] + G.LABS[test]["en"]))
    if R.random() < 0.55:
        concept, phrases = R.choice(QUALITATIVE)
        points.append(dict(kind="qualitative", concept=concept, text=R.choice(phrases), alternatives=phrases))
    return dict(doc_id=f"{info['pid']}-U{seq:03d}", date=vdate.isoformat(), age=age, sex="woman" if female else "man",
                specialty=topic, doc_type=dtype, department=dept, scenario=R.choice(scenarios), data_points=points)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out", default="longform/work/briefs")
    ap.add_argument("--seed", type=int, default=515)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for pj in sorted(Path(a.root).glob("P*/patient.json")):
        pat = json.loads(pj.read_text(encoding="utf-8"))
        pid = pat["patient"]["pid"]
        R = random.Random(f"{a.seed}|{pid}")
        existing = {dt.date.fromisoformat(d["date"]) for d in pat["documents"] if d["relevance"] != "unrelated"}
        dates = pick_dates(R, dt.date.fromisoformat(pat["patient"]["birth_date"]), existing, G.END)
        briefs = [brief_for(R, pat, i, d) for i, d in enumerate(dates, 1)]
        (out / f"{pid}.json").write_text(json.dumps(briefs, ensure_ascii=False, indent=1), encoding="utf-8")
        total += len(briefs)
    print(f"{total} briefs for {len(list(out.glob('P*.json')))} patients in {out}")


if __name__ == "__main__":
    main()
