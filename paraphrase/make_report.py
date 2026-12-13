#!/usr/bin/env python3
"""Writes patients_paraphrase/REPORT.md from the log and the files. Reads only the paraphrase set and its originals."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "patients_paraphrase")
log = [json.loads(l) for l in (root / "paraphrase_log.jsonl").read_text(encoding="utf-8").splitlines()]
run = json.loads((root / "paraphrase_run.json").read_text())
styles = sorted({r["style"] for r in log})
by = defaultdict(Counter)
for r in log:
    by[r["style"]][r["outcome"]] += 1
reasons = Counter((r["reason"] or "").split(":")[0] for r in log if r["outcome"] == "dropped")

L = ["# Paraphrase test set: report", "",
     "One-shot, independent test set. 30 patients, generated with a NEW seed (909, `--variety`, no holdout aliases), free text rewritten by "
     f"`{run['model']}` in 3 clinician styles. **Not to be used for tuning; do not run the extractor on it until the final check.**", "",
     "## Documents kept / dropped", "",
     "A document is *rewritten* if it has a free-text region and every check passed, *dropped* if any region failed all "
     f"{run['attempts_per_region']} attempts, and *no free text* (lab reports, imaging) if there was nothing to rewrite. "
     "Dropped documents are removed from that style's patient.json (ground truth is unchanged); no-free-text documents are kept verbatim.", "",
     "| Style | Rewritten | No free text (kept verbatim) | Dropped | Rewritten share of attempted |", "|---|---|---|---|---|"]
for s in styles:
    c = by[s]
    att = c["rewritten"] + c["dropped"]
    L.append(f"| {s} | {c['rewritten']} | {c['no_free_text']} | {c['dropped']} | {c['rewritten'] / att:.1%} |")
L += ["", f"Model calls: {run['model_calls']} (up to {run['attempts_per_region']} attempts per region). Rejected attempts by first failing check: "
      + ", ".join(f"{k} {v}" for k, v in run["failed_attempt_reasons"].items() if v) + ".", "",
      "Final drop reasons (documents): " + ", ".join(f"{k} {v}" for k, v in reasons.most_common()) + ".", "",
      "By document type (all styles):", "", "| Type | Rewritten | Dropped |", "|---|---|---|"]
bt = defaultdict(Counter)
for r in log:
    if r["outcome"] != "no_free_text":
        bt[r["doc_type"]][r["outcome"]] += 1
for t, c in sorted(bt.items()):
    L.append(f"| {t} | {c['rewritten']} | {c['dropped']} |")
L += ["", "## Checks, in code", "",
      "- every number token of the rewritten region is the same multiset as before (dates, doses, values);",
      "- every ground-truth span in the region is re-located by exact string search (numbers must not be glued to other digits). "
      "A span text that was unique must still occur exactly once; a text that occurred n times must occur n times, and spans sharing a text "
      "must carry identical annotations (otherwise a reordering could swap them), else the document is dropped;",
      "- after assembly `new_text[start:end] == span.text` for every span of the document;",
      "- never touched: lab-report tables, imaging reports, headers, diagnosis/medication tables, the visit's lab paragraph, the summary line and recommendations.", "",
      "Layout: `original/` (the same 30 patients, untouched control), `terse/`, `verbose/`, `codeswitch/` (each `P###/patient.json` + `documents/*.txt`), "
      "`paraphrase_log.jsonl` (one line per document and style).", "", "## Five before / after examples", ""]

# 5 examples: spread over styles and document types, deterministic
want = [("terse", "nephrology_visit"), ("verbose", "nephrology_visit"), ("codeswitch", "nephrology_visit"), ("verbose", "discharge_letter"), ("codeswitch", "clinic_note")]
used = set()


def region_diff(a, b):
    """Common prefix/suffix trimmed, so only the rewritten region shows."""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return a[i: len(a) - j], b[i: len(b) - j]


for n, (style, typ) in enumerate(want, 1):
    found = None
    for r in log:
        if r["style"] == style and r["doc_type"] == typ and r["outcome"] == "rewritten" and (r["pid"], r["doc_id"]) not in used:
            o = json.loads((root / "original" / r["pid"] / "patient.json").read_text(encoding="utf-8"))
            p = json.loads((root / style / r["pid"] / "patient.json").read_text(encoding="utf-8"))
            od = next(d for d in o["documents"] if d["doc_id"] == r["doc_id"])
            pd = next(d for d in p["documents"] if d["doc_id"] == r["doc_id"])
            a, b = region_diff(od["text"], pd["text"])
            if 60 < len(a) < 700:
                found = (r, a, b)
                used.add((r["pid"], r["doc_id"]))
                break
    if found:
        r, a, b = found
        L += [f"### {n}. {r['pid']} · {r['doc_id']} · {typ} · style `{style}`", "", "Before:", "", "```", a.strip(), "```", "", "After:", "", "```", b.strip(), "```", ""]
(root / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L[:30]))
