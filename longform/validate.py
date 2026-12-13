#!/usr/bin/env python3
"""Invariants of patients_longform/. Exit code 1 and a list of problems if any check fails.

    python3 longform/validate.py patients_longform
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lf_common import FOREIGN_SCRIPT  # noqa: E402

NEW = ("QUALITATIVE", "NEGATED_FINDING", "ORDERED_TEST", "TITER", "DOSE_EVENT")


def load(root):
    for p in sorted(Path(root).glob("P*/patient.json")):
        yield json.loads(p.read_text(encoding="utf-8"))


def check_doc(pid, doc, bad):
    t, spans = doc["text"], doc["spans"]
    prev_end = -1
    for s in sorted(spans, key=lambda x: (x["start"], x["end"])):
        if t[s["start"]:s["end"]] != s["text"]:
            bad.append(f"{doc['doc_id']}: span text mismatch {s['label']} {s['text']!r}")
        if "\n" in s["text"] or "\f" in s["text"]:
            bad.append(f"{doc['doc_id']}: span crosses a line {s['label']}")
        if s["start"] < prev_end:
            bad.append(f"{doc['doc_id']}: overlapping spans at {s['start']} ({s['label']})")
        prev_end = max(prev_end, s["end"])
    if doc.get("layout") != "longform":
        return
    if FOREIGN_SCRIPT.search(t):
        bad.append(f"{doc['doc_id']}: foreign-script characters (Qwen leak)")
    pages = t.split("\f")
    if len(pages) != doc["pages"]:
        bad.append(f"{doc['doc_id']}: pages {len(pages)} != {doc['pages']}")
    head = pages[0].split("\n")[:5]
    for i, pg in enumerate(pages):
        if pg.split("\n")[:5] != head:
            bad.append(f"{doc['doc_id']}: header strip differs on page {i + 1}")
        if not re.search(r"(Page \d+ of \d+|עמוד \d+ מתוך \d+) —\s*$", pg.rstrip("\n")):
            bad.append(f"{doc['doc_id']}: page {i + 1} has no footer")
    lab_ranges = [(s["start"], s["end"]) for s in spans if s["label"] in ("LAB_NAME", "LAB_VALUE", "LAB_UNIT")]
    for s in spans:
        if s["label"] in ("ORDERED_TEST", "QUALITATIVE", "NEGATED_FINDING"):
            if any(a < s["end"] and s["start"] < b for a, b in lab_ranges):
                bad.append(f"{doc['doc_id']}: {s['label']} {s['text']!r} overlaps a lab span")
        if s["label"] in NEW and not s.get("gt_ref"):
            bad.append(f"{doc['doc_id']}: {s['label']} {s['text']!r} without gt_ref")


def check_patient(p, bad, stats):
    pid = p["patient"]["pid"]
    docs = p["documents"]
    first_seen = {}
    for doc in sorted(docs, key=lambda d: (d["date"], d["doc_id"])):
        check_doc(pid, doc, bad)
        copies = defaultdict(int)
        for s in doc["spans"]:
            stats["spans"][s["label"]] += 1
            if s.get("is_copy_forward"):
                stats["copy_spans"] += 1
                copies[s.get("gt_ref")] += 1
                if not s.get("gt_ref"):
                    bad.append(f"{doc['doc_id']}: copy-forward span without gt_ref: {s['label']} {s['text']!r}")
                elif s["gt_ref"] not in first_seen:
                    bad.append(f"{doc['doc_id']}: copy of {s['gt_ref']} but no earlier original")
                if s.get("stale"):
                    stats["stale"] += 1
            elif s.get("gt_ref"):
                first_seen.setdefault(s["gt_ref"], doc["doc_id"])
        for s in doc["spans"]:
            if s.get("is_copy_forward") and s.get("gt_ref"):
                first_seen.setdefault(s["gt_ref"], doc["doc_id"])
        if any(v >= 2 for v in copies.values()) and doc.get("layout") == "longform":
            stats["twice_in_letter"] += 1
        if doc.get("layout") == "longform":
            stats["letters"] += 1
            stats["pages"][doc["pages"]] += 1
    gt = p["ground_truth"]
    for key in ("qualitative_findings", "negated_findings", "ordered_tests", "titers", "dose_events"):
        for e in gt[key]:
            if not e["mentions"]:
                bad.append(f"{pid}: {key} {e['gt_ref']} has no mention")
    qual_tests = {e.get("test") for e in gt["qualitative_findings"]}
    for lab in gt["labs"]:
        if lab["test"] in qual_tests and lab["test"] in ("magnesium",):
            bad.append(f"{pid}: qualitative test {lab['test']} leaked into numeric labs")
    ordered = {e["gt_ref"].split("@")[0].split(":")[1] for e in gt["ordered_tests"]}
    stats["ordered_names"].update(ordered)


def span_key(s):
    return (s["label"], s["text"], json.dumps(s.get("gt_ref")), bool(s.get("is_copy_forward")))


def compare_sets(root, ref_root, bad):
    """A rewritten set must keep exactly the annotated spans of the deterministic set it was derived from."""
    ref = {p["patient"]["pid"]: {d["doc_id"]: d for d in p["documents"]} for p in load(ref_root)}
    n = 0
    for p in load(root):
        for d in p["documents"]:
            r = ref.get(p["patient"]["pid"], {}).get(d["doc_id"])
            if r is None:
                continue
            n += 1
            a = sorted(span_key(x) for x in d["spans"] if not x.get("repeated_header"))   # a longer letter has more pages
            b = sorted(span_key(x) for x in r["spans"] if not x.get("repeated_header"))
            if a != b:
                bad.append(f"{d['doc_id']}: spans differ from {ref_root} ({len(a)} vs {len(b)})")
            if d.get("layout") == "longform" and d["pages"] < 1:
                bad.append(f"{d['doc_id']}: no pages")
    print(f"compared {n} documents with {ref_root}")


def check_unrelated(p, bad, stats):
    from make_unrelated import DOSE, forbidden_for
    ids = set(p["ground_truth"].get("unrelated_documents", []))
    labs = {(x["test"], x["date"]) for x in p["ground_truth"]["labs"] if x.get("context") == "incidental"}
    for d in p["documents"]:
        if d["doc_id"] in ids:
            stats["unrelated"] += 1
            if d.get("relevance") != "unrelated" or not d["doc_id"].split("-")[1].startswith("U"):
                bad.append(f"{d['doc_id']}: bad unrelated record")
            tests = [s["test"] for s in d["spans"] if s["label"] == "LAB_VALUE"]
            for pat in (forbidden_for(tests), DOSE):
                m = pat.search(d["text"])
                if m:
                    bad.append(f"{d['doc_id']}: forbidden text {m.group(0)!r}")
            if {s["label"] for s in d["spans"]} - {"DATE", "DIAGNOSIS", "LAB_VALUE", "QUALITATIVE"}:
                bad.append(f"{d['doc_id']}: unexpected span labels")
            for s in d["spans"]:
                if s["label"] == "LAB_VALUE" and (s["test"], d["date"]) not in labs:
                    bad.append(f"{d['doc_id']}: incidental lab {s['test']} not in ground truth")
                if s["label"] in ("LAB_VALUE", "QUALITATIVE") and not s.get("incidental"):
                    bad.append(f"{d['doc_id']}: {s['label']} span not flagged incidental")


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "patients_longform"
    ref_root = sys.argv[sys.argv.index("--compare") + 1] if "--compare" in sys.argv else None
    bad = []
    stats = dict(spans=Counter(), copy_spans=0, stale=0, twice_in_letter=0, letters=0, pages=Counter(),
                 ordered_names=Counter(), unrelated=0)
    n = 0
    for p in load(root):
        n += 1
        check_patient(p, bad, stats)
        check_unrelated(p, bad, stats)
    print(f"{n} patients, {stats['letters']} long-form letters, pages per letter {dict(sorted(stats['pages'].items()))}")
    print("new labels:", {k: stats["spans"][k] for k in NEW})
    print(f"copy-forward spans {stats['copy_spans']} (stale doses {stats['stale']}), "
          f"letters with a block copied twice {stats['twice_in_letter']}")
    print(f"unrelated letters: {stats['unrelated']}")
    if ref_root:
        compare_sets(root, ref_root, bad)
    for b in bad[:40]:
        print("PROBLEM", b)
    print(f"{len(bad)} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
