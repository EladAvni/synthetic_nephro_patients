#!/usr/bin/env python3
"""Writes REPORT.md for the Qwen-rewritten long-form set (+ unrelated letters).

    python3 longform/make_report_llm.py patients_longform_llm patients_longform
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from make_report import NEW, label_counts, load


def unpage(text):
    """Remove page footers and repeated header strips so paragraphs that straddle a page break are contiguous."""
    pages = text.split("\f")
    out = []
    for i, pg in enumerate(pages):
        lines = pg.strip("\n").split("\n")
        out += (lines[5:] if i else lines)[:-1]
    return "\n".join(out)


def paragraph(text, starts):
    t = unpage(text)
    for para in re.split(r"\n\s*\n", t):
        if para.startswith(starts):
            return para.replace("\n", " ")
    return None


MARK = dict(course=("מהלך:",), findings=("בנוסף:", "ממצאים נוספים:", "Also:"), serology=("סרולוגיה:",),
            labs=("מעבדה אחרונה", "בדיקות מ-", "Labs"))


def examples(pats, ref, log, k=5):
    docs = {(p["patient"]["pid"], d["doc_id"]): d for p in pats for d in p["documents"]}
    refd = {(p["patient"]["pid"], d["doc_id"]): d for p in ref for d in p["documents"]}
    want = [("course", "terse"), ("course", "codeswitch"), ("findings", "verbose"), ("course", "verbose"),
            ("serology", "codeswitch"), ("findings", "terse")]
    out, used = [], set()
    for region, style in want:
        for row in log:
            key = (row["pid"], row["doc_id"])
            if row["style"] != style or key in used or not any(r["name"] == region and r["ok"] for r in row["regions"]):
                continue
            a, b = paragraph(refd[key]["text"], MARK[region]), paragraph(docs[key]["text"], MARK[region])
            if a and b and a != b:
                used.add(key)
                out.append((row, region, a, b))
                break
        if len(out) == k:
            break
    return out


def main():
    root, ref_root = sys.argv[1], sys.argv[2]
    pats, ref = load(root), load(ref_root)
    log = [json.loads(x) for x in Path(root, "rewrite_log.jsonl").read_text(encoding="utf-8").splitlines()]
    reg = Counter()
    fails = Counter()
    by_style = Counter()
    for row in log:
        by_style[row["style"]] += 1
        for r in row["regions"]:
            reg[(r["name"], r["ok"])] += 1
            if not r["ok"]:
                fails[(r["name"], r["reason"].split(":")[0])] += 1
    n_ok = sum(v for (n, ok), v in reg.items() if ok)
    n_all = sum(reg.values())
    out = ["# Long-form letters, Qwen-written prose: report", "",
           f"`{root}/`: the same {len(pats)} patients and {len(log)} nephrology letters as `{ref_root}/` (same seed, same facts, "
           "tables, spans, copy-forward blocks and page layout). Qwen rewrote only the prose regions of each letter in one of 3 "
           "clinician styles (chosen per letter): the course narrative, the labs-with-comparisons paragraph, the extra-findings "
           "paragraph, the serology line. Every region is checked in code: same number tokens, every annotated span re-found by "
           "exact string search with the same count, '~' still attached to approximate values; repeated numeric values are accepted "
           "only if the whole sequence of numbers is unchanged. **A region that fails 3 attempts keeps its deterministic text** "
           "(no letter is dropped: that would break the copy-forward chain).", "",
           f"Letters per style: {dict(by_style)}.", "", "## Regions rewritten", "",
           "| Region | Rewritten | Kept deterministic | Main reasons for keeping |", "|---|---|---|---|"]
    for name in ("course", "labs", "findings", "serology"):
        ok, no = reg[(name, True)], reg[(name, False)]
        why = ", ".join(f"{r} {c}" for (n, r), c in fails.most_common() if n == name)
        out.append(f"| {name} | {ok} | {no} | {why} |")
    out += ["", f"Total: {n_ok} of {n_all} regions rewritten ({100 * n_ok / n_all:.0f}%). Letters with at least one rewritten region: "
            f"{sum(1 for r in log if any(x['ok'] for x in r['regions']))} / {len(log)}.", "",
            "Annotation is unchanged by design (`validate.py --compare` checks that every labelled span of every document equals "
            "the deterministic set's), so label counts equal those of `patients_longform/`:", "",
            "| Label | Spans |", "|---|---|"]
    spans = label_counts(pats)[0]
    out += [f"| {k} | {spans[k]} |" for k in NEW]
    out += ["", "## Before / after (deterministic vs Qwen)", ""]
    for i, (row, region, a, b) in enumerate(examples(pats, ref, log), 1):
        out += [f"### {i}. {row['pid']} · {row['doc_id']} · {row['date']} · region `{region}` · style `{row['style']}`", "",
                "Before:", "", "```", a, "```", "", "After:", "", "```", b, "```", ""]
    unrel = [(p, d) for p in pats for d in p["documents"] if d["doc_id"] in set(p["ground_truth"].get("unrelated_documents", []))]
    out += ["## Unrelated (non-nephrology) letters", "",
            "Written by Claude Sonnet sub agents (not Qwen) from a specialty + scenario + the patient's age and sex, placed 3-25 years before the end of the record. Same page layout as the nephrology letters; relevance `unrelated`; the case itself is unrelated (DIAGNOSIS spans with relevance `unrelated`, no ICD) but each letter carries 1-3 INCIDENTAL data points: numeric labs (LAB_VALUE, `incidental: true`, added to `ground_truth.labs` with `context: incidental`; creatinine is drawn from the patient's own baseline) or a qualitative result (QUALITATIVE, `incidental: true`, listed in `ground_truth.qualitative_findings`). No other lab, no kidney/urine words, no drug doses. Doc ids `P###-U###` are in `ground_truth.unrelated_documents`.", "",
            f"{len(unrel)} letters for {len({p['patient']['pid'] for p, _ in unrel})} patients; "
            f"by type {dict(Counter(d['doc_type'] for _, d in unrel))}.", "",
            f"By specialty: {dict(Counter(d['specialty'] for _, d in unrel))}.", ""]
    run = Path(root, "unrelated_run.json")
    if run.exists():
        r = json.loads(run.read_text(encoding="utf-8"))
        out += [f"Requests that failed all attempts (no letter added): {sum(x['failed'] for x in r)}.", ""]
    ages = Counter(round((2026.9 - int(d["date"][:4])) / 5) * 5 for _, d in unrel)
    out += [f"Years before the end of the record (rounded to 5): {dict(sorted(ages.items()))}.", ""]
    seen = set()
    for p, d in sorted(unrel, key=lambda x: x[1]["date"]):
        if d["doc_type"] not in seen and len(seen) < 2:
            seen.add(d["doc_type"])
            out += [f"### Example: {d['doc_id']} · {d['date']} · {d['specialty']} · {d['doc_type']} · {d['pages']} pages", "",
                    "```", d["text"].replace("\f", "<FF>"), "```", ""]
    Path(root, "REPORT.md").write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {root}/REPORT.md")


if __name__ == "__main__":
    main()
