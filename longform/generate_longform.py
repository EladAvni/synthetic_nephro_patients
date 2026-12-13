#!/usr/bin/env python3
"""Long-form clinic letters modelled on real Israeli hospital letters -> patients_longform/ (40 patients).

Re-uses the simulator in generate_patients.py (patients, lab draws, medications, events, the other document
types) but writes every nephrology visit as a multi-page long-form letter. generate_patients.py, patients/ and
patients_paraphrase/ are not modified.

    python3 longform/generate_longform.py --n 40 --seed 6161 --out patients_longform
"""
import argparse
import csv
import datetime as dt
import json
import random
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lf_common import G, D, LF, LADDERS
from lf_content import make_sero
from lf_letter import lf_visit
from lf_llm import Rewriter

GT_LABELS = {"QUALITATIVE": "qualitative_findings", "NEGATED_FINDING": "negated_findings",
             "ORDERED_TEST": "ordered_tests", "TITER": "titers", "DOSE_EVENT": "dose_events"}
KEEP = ("concept", "result", "polarity", "test", "analyte", "kind", "value", "unit", "drug", "dose", "from_dose",
        "date", "numeric_mentioned", "not_a_lab")


def setup_patient(idx, seed):
    R = random.Random(seed * 1000 + idx)
    P = G.Patient(idx, R)
    lf = LF()
    cands = [c for c in G.COMORB if not (c == "bph" and P.female)]
    if P.etio == "hypertensive":
        cands.remove("htn")
    if P.diabetic:
        cands.remove("dm2")
    P.comorb = R.sample(cands, R.randint(2, 6))
    if "htn" not in P.comorb and P.etio != "hypertensive" and R.random() < 0.7:
        P.comorb.append("htn")
    if P.diabetic:
        P.comorb.append("dm2")
    pre = P.fu_start - dt.timedelta(days=R.randint(200, 3000))
    for k in G.ETIO[P.etio]["meds"]:
        P.start_med(k, pre if k not in ("rituximab", "avacopan", "budesonide") else P.fu_start, "baseline")
    for c in P.comorb:
        for k in G.COMORB[c][2]:
            P.start_med(k, pre - dt.timedelta(days=R.randint(0, 2000)), "baseline")
    for key, p in (("vit_d", 0.45), ("gabapentin", 0.2)):
        if R.random() < p:
            P.start_med(key, pre, "baseline")
    for k, ladder in LADDERS.items():
        if k in P.meds:
            d0 = G.MEDS[k][2]
            lf.dose_sched[k] = [(D(1900, 1, 1), d0 if d0 in ladder else ladder[1])]
    lf.sero = make_sero(P, R)
    return P, lf


def plan_visits(P):
    R = P.R
    G.plan_events(P)
    d = P.fu_start
    while d <= G.END:
        P.visits.append(d)
        d = d + dt.timedelta(days=R.randint(65, 185))
    cap = R.randint(4, 10)
    if len(P.visits) > cap:
        P.visits = P.visits[:1] + sorted(R.sample(P.visits[1:-1], cap - 2)) + P.visits[-1:]
    if P.visits[-1] < D(2026, 7, 1):
        P.visits.append(G.rdate(R, D(2026, 8, 1), D(2026, 11, 25)))
    for v in P.visits:
        e = P.egfr_true(v)
        if e is not None and e < 11:
            P.dialysis_start = v + dt.timedelta(days=R.randint(14, 45))
            if P.dialysis_start > G.END - dt.timedelta(days=20):
                P.dialysis_start = None
                break
            P.events.append(dict(type="dialysis_start", date=P.dialysis_start))
            break
    P.events.sort(key=lambda e: e["date"])


def visit_draw(P, lf, prev_v, d):
    """The routine draw before a visit, extra draws between visits, an optional iron infusion."""
    R = P.R
    ddate = d - dt.timedelta(days=R.randint(3, 21))
    tests = ["creatinine", "egfr", "urea", "sodium", "potassium", "hemoglobin"]
    tests += [t for t in ["bicarbonate", "calcium", "phosphorus", "albumin", "pth", "uacr", "uric_acid", "ldl",
                          "ferritin", "tsat", "wbc", "platelets"] if R.random() < 0.6]
    tests += (["hba1c", "glucose"] if P.diabetic else []) + (["tacrolimus"] if P.etio == "transplant" else [])
    if prev_v is not None:
        for _ in range(R.randint(0, 2)):
            xd = prev_v + dt.timedelta(days=R.randint(10, max(11, (ddate - prev_v).days - 5)))
            if prev_v < xd < ddate:
                P.new_draw(xd, ["creatinine", "egfr", "potassium", "hemoglobin", "uacr"], "routine", "kupa")
    draw = P.new_draw(ddate, tests, "routine", R.choices(["hospital", "kupa", "external"], weights=[5, 4, 1])[0])
    if R.random() < 0.65:
        G.write_lab_report(P, draw)
    if prev_v is not None and "ferinject" not in P.meds and R.random() < 0.6:
        x = prev_v + dt.timedelta(days=R.randint(5, max(6, (d - prev_v).days - 8)))
        if P.start_med("ferinject", x, "iron deficiency"):
            P.stop_med("ferinject", x + dt.timedelta(days=1), "single dose")
            lf.admin.setdefault("ferinject", []).append(x)
    return draw


def build_longform_patient(idx, seed, rewriter=None):
    P, lf = setup_patient(idx, seed)
    lf.rewrite = rewriter
    R = P.R
    plan_visits(P)
    items = [("event", e["date"], e) for e in P.events if e["type"] != "dialysis_start"]
    items += [("visit", v, i) for i, v in enumerate(P.visits)]
    items.sort(key=lambda x: (x[1], 0 if x[0] == "event" else 1))
    prev_v = None
    for kind, d, obj in items:
        if kind == "event":
            G.write_event_docs(P, obj)
            continue
        draw = visit_draw(P, lf, prev_v, d)
        prev_draws = [x for x in P.draws if x["date"] < draw["date"] and "creatinine" in x["values"]]
        since = [e for e in P.events if (prev_v or D(1900, 1, 1)) < e["date"] <= d and e["date"] >= P.fu_start]
        lf_visit(P, lf, obj, d, prev_v, draw, prev_draws, since, first=(obj == 0))
        if R.random() < 0.25 or obj == 0:
            G.kidney_us(P, d + dt.timedelta(days=R.randint(7, 40)))
        if R.random() < 0.4:
            cd = d + dt.timedelta(days=R.randint(25, 60))
            if cd < G.END:
                G.write_lab_report(P, P.new_draw(cd, ["creatinine", "potassium", "hemoglobin", "glucose"],
                                                 "routine", "kupa"))
        prev_v = d
    for e in P.events:
        e.setdefault("relevance", G.EVENT_INFO[e["type"]][1])
        e.setdefault("title_he", G.EVENT_INFO[e["type"]][0])
    return P, lf


def new_ground_truth(P, lf):
    gt = G.ground_truth(P)
    for m in gt["medications"]:
        sched = lf.dose_sched.get(m["key"])
        if sched:
            m["dose"] = sched[-1][1]
            m["dose_history"] = [dict(date=d.isoformat(), dose=x) for d, x in sched if d.year > 1900]
    reg = {k: {} for k in GT_LABELS}
    for doc in P.docs:
        for i, s in enumerate(doc["spans"]):
            if s["label"] in reg and s.get("gt_ref"):
                e = reg[s["label"]].setdefault(s["gt_ref"], dict(gt_ref=s["gt_ref"], mentions=[]))
                for k in KEEP:
                    if s.get(k) is not None:
                        e.setdefault(k, s[k])
                e["mentions"].append(dict(doc_id=doc["doc_id"], span_index=i,
                                          is_copy_forward=bool(s.get("is_copy_forward"))))
    for label, key in GT_LABELS.items():
        gt[key] = sorted(reg[label].values(), key=lambda x: x["gt_ref"])
    gt["undated_baselines"] = lf.undated
    return gt


def write_patient(out, P, lf):
    P.docs.sort(key=lambda d: (d["date"], d["doc_id"]))
    pdir = out / P.pid
    shutil.rmtree(pdir, ignore_errors=True)
    (pdir / "documents").mkdir(parents=True, exist_ok=True)
    for doc in P.docs:
        (pdir / "documents" / f"{doc['date']}_{doc['doc_type']}_{doc['doc_id']}.txt").write_text(
            doc["text"], encoding="utf-8")
    gt = new_ground_truth(P, lf)
    data = dict(synthetic=True, notice="FICTIONAL DATA - generated for software testing only. Not medical information.",
                patient=dict(pid=P.pid, first_name=P.first, last_name=P.last, fake_id=P.fake_id,
                             sex="F" if P.female else "M", birth_date=P.birth.isoformat(), city=P.city),
                documents=P.docs, ground_truth=gt)
    (pdir / "patient.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    lfd = [d for d in P.docs if d.get("layout") == "longform"]
    return dict(pid=P.pid, etiology=P.etio, n_docs=len(P.docs), n_longform=len(lfd),
                pages=sum(d["pages"] for d in lfd), n_labs=len(gt["labs"]))


def write_rewrite_log(out):
    """One line per letter: style and per-region outcome (read back from the saved patient.json files)."""
    with open(out / "rewrite_log.jsonl", "w", encoding="utf-8") as f:
        for pj in sorted(out.glob("P*/patient.json")):
            p = json.loads(pj.read_text(encoding="utf-8"))
            for d in p["documents"]:
                if d.get("llm"):
                    f.write(json.dumps(dict(pid=p["patient"]["pid"], doc_id=d["doc_id"], date=d["date"], **d["llm"]),
                                       ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=6161)
    ap.add_argument("--out", default="patients_longform")
    ap.add_argument("--llm-url", help="OpenAI-compatible base url (e.g. http://127.0.0.1:8080/v1): rewrite the prose")
    ap.add_argument("--llm-model", default="mlx-community/Qwen4-35B-A3B-6bit-text")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--only", help="comma-separated patient numbers to (re)generate, e.g. 4,18,27")
    a = ap.parse_args()
    G.apply_variety(True, False)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rw = Rewriter(a.llm_url, a.llm_model, a.attempts, a.seed) if a.llm_url else None

    def one(i):
        return write_patient(out, *build_longform_patient(i, a.seed, rw))

    with ThreadPoolExecutor(a.threads if rw else 1) as ex:
        rows = list(ex.map(one, [int(x) for x in a.only.split(",")] if a.only else range(1, a.n + 1)))
    if rw:
        write_rewrite_log(out)
    if not a.only:
        with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote {len(rows)} patients to {out}")


if __name__ == "__main__":
    main()
