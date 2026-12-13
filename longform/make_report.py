#!/usr/bin/env python3
"""Writes patients_longform/REPORT.md: counts per new label, feature coverage, 3 full example letters.

    python3 longform/make_report.py patients_longform
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

PARTIAL_DOSE = re.compile(r"^  [A-Z][^\n]*?(?: {6}|   mg   )\S", re.M)   # blank or unit-only dose cell
NEW = ["QUALITATIVE", "NEGATED_FINDING", "ORDERED_TEST", "TITER", "DOSE_EVENT"]
GT_KEY = dict(QUALITATIVE="qualitative_findings", NEGATED_FINDING="negated_findings", ORDERED_TEST="ordered_tests",
              TITER="titers", DOSE_EVENT="dose_events")
BLURB = dict(
    QUALITATIVE="'phosphorus normal', 'magnesium normal 2.4' (never a numeric lab; the 2.4 is kept as `numeric_mentioned`)",
    NEGATED_FINDING="'no monoclonal peak detected', 'no recent urine dipstick', 'no iron deficiency', ...",
    ORDERED_TEST="lab names inside 'labs before next visit: ...' (never LAB_NAME / lab ground truth)",
    TITER="serology titers '1:80' and the protein/creatinine ratio, each with its date",
    DOSE_EVENT="administration dates in the medication table / narrative, and dose changes in the recommendations")


def load(root):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(root).glob("P*/patient.json"))]


def letters(pats):
    for p in pats:
        for d in p["documents"]:
            if d.get("layout") == "longform":
                yield p, d


def label_counts(pats):
    spans, refs, copies, per_doc = Counter(), {k: set() for k in NEW}, Counter(), Counter()
    for p, d in letters(pats):
        seen = set()
        for s in d["spans"]:
            if s["label"] in NEW:
                spans[s["label"]] += 1
                refs[s["label"]].add((p["patient"]["pid"], s.get("gt_ref")))
                copies[s["label"]] += bool(s.get("is_copy_forward"))
                seen.add(s["label"])
        for k in seen:
            per_doc[k] += 1
    return spans, refs, copies, per_doc


def feature_rows(pats):
    L = list(letters(pats))
    n = len(L)

    def cnt(f):
        return sum(1 for p, d in L if f(d))

    def spans(d, lab, **kw):
        return [s for s in d["spans"] if s["label"] == lab and all(s.get(k) == v for k, v in kw.items())]

    rows = [
        ("1 paged layout, header strip on every page", cnt(lambda d: d["pages"] >= 2),
         f"pages per letter: {dict(sorted(Counter(d['pages'] for _, d in L).items()))}"),
        ("2 copy-forward background", cnt(lambda d: any(s.get("is_copy_forward") for s in d["spans"])),
         f"copied twice in one letter: {cnt(lambda d: 'כמצוין בתקציר' in d['text'])}; with a stale dose: "
         f"{cnt(lambda d: d.get('n_stale_doses', 0) > 0)}"),
        ("3 dense narrative with ~values / ranges", cnt(lambda d: 'מהלך:' in d['text']),
         f"~value spans {sum(len([s for s in d['spans'] if s['label'] == 'LAB_VALUE' and s.get('approx') and 'range_lo' not in s and not s.get('undated_baseline')]) for _, d in L)}, "
         f"range spans {sum(len([s for s in d['spans'] if s.get('range_lo') is not None]) for _, d in L)}, "
         f"treatment-linked {cnt(lambda d: 'לאחר מנת' in d['text'] or 'לאחר התחלת' in d['text'])} letters"),
        ("4 labs with comparisons", cnt(lambda d: any(s.get('historical') for s in d['spans'] if s['label'] == 'LAB_VALUE')),
         f"undated 'baseline ~N' values {sum(len([s for s in d['spans'] if s.get('undated_baseline')]) for _, d in L)}"),
        ("5 qualitative / negated", cnt(lambda d: bool(spans(d, 'QUALITATIVE') or spans(d, 'NEGATED_FINDING'))), ""),
        ("6 ORDERED_TEST lists", cnt(lambda d: bool(spans(d, 'ORDERED_TEST'))), ""),
        ("7 medication table with administration dates", cnt(lambda d: any(s.get('kind') == 'administration' for s in d['spans'])),
         f"warning lines {sum(d['text'].count('!!') for _, d in L)}, partial/blank dose rows "
         f"{sum(len(PARTIAL_DOSE.findall(d['text'])) for _, d in L)}"),
        ("8 titers and ratios", cnt(lambda d: bool(spans(d, 'TITER'))), ""),
        ("9 mixed Hebrew/English and lowercase codes", cnt(lambda d: bool(re.search(r'ckd-|anti-mpo|ace i', d['text']))),
         f"'ckd-<stage>-aN' {sum(len(re.findall('ckd-', d['text'])) for _, d in L)}, 'anti-mpo' "
         f"{sum(len(re.findall('anti-mpo', d['text'])) for _, d in L)}, 'ace i' {sum(len(re.findall('ace i', d['text'])) for _, d in L)}"),
        ("10 'הוראות ומדדים' vitals table", cnt(lambda d: 'הוראות ומדדים' in d['text']), ""),
    ]
    return n, rows


def score(d):
    t = d["text"]
    return (d["pages"] >= 3) + ('לאחר מנת' in t) * 2 + (d.get("n_stale_doses", 0) > 0) + ('כמצוין בתקציר' in t) \
        + ('ckd-' in t) + ('anti-mpo' in t) + len(re.findall(r'\d+\.\d+\.\d\d', t)) // 2 + ('baseline ~' in t) \
        + (re.search(r'magnesium|מגנזיום', t) is not None)


def pick(pats, k=3):
    best, used = [], set()
    for p, d in sorted(letters(pats), key=lambda x: -score(x[1])):
        if p["patient"]["pid"] not in used and d["pages"] >= 3:
            best.append((p, d))
            used.add(p["patient"]["pid"])
        if len(best) == k:
            break
    return best


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "patients_longform"
    pats = load(root)
    spans, refs, copies, per_doc = label_counts(pats)
    n, rows = feature_rows(pats)
    out = ["# Long-form letters: report", "",
           f"New set `patients_longform/`: {len(pats)} patients, seed 6161, {n} long-form letters (one per nephrology "
           "visit; lab reports, imaging, discharge letters and clinic notes of the same patients are the standard ones). "
           "`patients/` and `patients_paraphrase/` are unchanged. Same `patient.json` schema; `ground_truth` gains "
           "`qualitative_findings`, `negated_findings`, `ordered_tests`, `titers`, `dose_events`, `undated_baselines`; "
           "medications gain `dose_history`.", "", "## Counts per new label", "",
           "| Label | Spans | Distinct gt_ref (per patient) | Letters containing it | Copy-forward spans | What |",
           "|---|---|---|---|---|---|"]
    for k in NEW:
        out.append(f"| {k} | {spans[k]} | {len(refs[k])} | {per_doc[k]} / {n} | {copies[k]} | {BLURB[k]} |")
    allc = sum(1 for p, d in letters(pats) for s in d["spans"] if s.get("is_copy_forward"))
    gts = Counter()
    for p in pats:
        for k, v in GT_KEY.items():
            gts[k] += len(p["ground_truth"][v])
    out += ["", f"All copy-forward spans (every label, e.g. DIAGNOSIS, EVENT, DOSE, TITER): {allc}. A copy carries the "
            "same `gt_ref` as the original mention and `is_copy_forward: true`; a DOSE span whose text differs from "
            "the current dose also has `stale: true`. Ground-truth entries (one per gt_ref, listing all mentions): "
            + ", ".join(f"{GT_KEY[k]} {gts[k]}" for k in NEW) + ".", "",
            "## Feature coverage (letters that contain it)", "", "| Feature | Letters | Detail |", "|---|---|---|"]
    out += [f"| {a} | {b} / {n} | {c} |" for a, b, c in rows]
    out += ["", "## Three full example letters", "",
            "Raw text as stored (a form feed between pages is shown as `<FF>`). The annotation of each letter is in "
            "`patient.json` (`spans`)."]
    for i, (p, d) in enumerate(pick(pats), 1):
        out += ["", f"### Example {i}: {p['patient']['pid']} · {d['doc_id']} · {d['date']} · {d['pages']} pages · "
                f"{p['ground_truth']['primary_renal_diagnosis']['key']}", "", "```",
                d["text"].replace("\f", "<FF>"), "```"]
    Path(root, "REPORT.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {root}/REPORT.md")


if __name__ == "__main__":
    main()
