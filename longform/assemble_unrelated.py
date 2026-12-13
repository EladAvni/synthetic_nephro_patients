"""Turn sub-agent drafts (work/drafts/Pxxx.json) + briefs (work/briefs/Pxxx.json) into unrelated-case letters
with incidental data points, and put them into patients_longform_llm (replacing the earlier Qwen-written ones).
    python3 longform/assemble_unrelated.py patients_longform_llm [--work longform/work] [--seed 515]
Rejected drafts are listed in <work>/rejects.json with the reason (to send back for rewriting)."""
import argparse
import datetime as dt
import json
import random
import re
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lf_common import FOREIGN_SCRIPT, G, TB  # noqa: E402
from lf_layout import paginate  # noqa: E402
from make_unrelated import DOSE, forbidden_for  # noqa: E402

TITLES = {"discharge_letter": "מכתב שחרור", "ed_note": "סיכום ביקור במיון", "clinic_note": "סיכום ביקור במרפאה",
          "family_doctor_note": "סיכום ביקור אצל רופא משפחה"}


def find_once(body, text, numeric):
    pat = re.compile(r"(?<![\d.,])" + re.escape(text) + r"(?![\d]|[.,]\d)") if numeric else re.compile(re.escape(text))
    ms = list(pat.finditer(body))
    return ms[0] if len(ms) == 1 else None


def check_draft(brief, draft):
    """-> (problem or None, [(start, end, point)])"""
    dx, body = draft.get("dx"), draft.get("body", "")
    if not isinstance(dx, list) or not dx or not all(isinstance(x, str) and 2 < len(x) < 80 for x in dx):
        return "bad dx", []
    if not 120 < len(body) < 2400 or not re.search(r"[א-ת]", body):
        return "bad length / not Hebrew", []
    if FOREIGN_SCRIPT.search(body + " ".join(dx)):
        return "foreign script", []
    tests = [p["test"] for p in brief["data_points"] if p["kind"] == "numeric"]
    m = forbidden_for(tests).search(body + " " + " ".join(dx))
    if m:
        return f"forbidden word {m.group(0)!r}", []
    if DOSE.search(body):
        return "drug dose", []
    found = []
    for p in brief["data_points"]:
        numeric = p["kind"] == "numeric"
        m = find_once(body, p["text"], numeric)
        if not m:
            return f"data point {p['text']!r} not exactly once", []
        if numeric and not any(n.lower() in body[max(0, m.start() - 45):m.start()].lower() for n in p["names"]):
            return f"no test name before value {p['text']!r}", []
        found.append((m.start(), m.end(), p))
    found.sort(key=lambda x: x[0])
    if any(found[i][1] > found[i + 1][0] for i in range(len(found) - 1)):
        return "overlapping data points", []
    return None, found


def build(R, pat, brief, dx, body, found):
    info = pat["patient"]
    female, vdate = info["sex"] == "F", dt.date.fromisoformat(brief["date"])
    tb = TB()
    tb.add(TITLES[brief["doc_type"]]).nl().add("אבחנות:").nl()
    for name in dx:
        tb.add(name, "DIAGNOSIS", icd=None, relevance="unrelated", gt_ref=f"dx-unrelated:{name.lower()}").nl()
    tb.nl()
    pos = 0
    for a, b, p in found:
        tb.add(body[pos:a])
        if p["kind"] == "numeric":
            L = G.LABS[p["test"]]
            tb.add(body[a:b], "LAB_VALUE", group=f"inc{a}", test=p["test"], gt_ref=f"{p['test']}@{brief['date']}",
                   unit=L["unit"], value_canonical=p["value"], value_as_written=p["value"], historical=False, incidental=True)
        else:
            tb.add(body[a:b], "QUALITATIVE", concept=p["concept"], result="normal", test=None,
                   gt_ref=f"qual:{p['concept']}@{brief['date']}", date=brief["date"], incidental=True)
        pos = b
    tb.add(body[pos:]).nl(2)
    author = R.choice(G.DOCTORS)
    tb.add(f"נרשם ע\"י: {author}, {brief['department']}")
    shim = SimpleNamespace(visit_no=R.randint(40000000, 49999999), first=info["first_name"], last=info["last_name"],
                           fake_id=info["fake_id"], female=female, age_at=lambda d: brief["age"])
    text, spans, npages = paginate(R, shim, tb, vdate, brief["department"])
    for s in spans:
        assert text[s["start"]:s["end"]] == s["text"]
    doc = dict(doc_id=brief["doc_id"], date=brief["date"], department=brief["department"], doc_type=brief["doc_type"],
               relevance="unrelated", author=author, layout="longform", pages=npages, specialty=brief["specialty"],
               scenario=brief["scenario"], generated_by="claude-sonnet (sub agent)", incidental=True, text=text, spans=spans)
    return doc


def clear_old(pat, pdir):
    gt = pat["ground_truth"]
    old = set(gt.get("unrelated_documents", []))
    for d in [d for d in pat["documents"] if d["doc_id"] in old]:
        (pdir / "documents" / f"{d['date']}_{d['doc_type']}_{d['doc_id']}.txt").unlink(missing_ok=True)
    pat["documents"] = [d for d in pat["documents"] if d["doc_id"] not in old]
    gt["diagnoses"] = [x for x in gt["diagnoses"] if x.get("source") != "unrelated_letter"]
    gt["labs"] = [x for x in gt["labs"] if x.get("context") != "incidental"]
    gt["qualitative_findings"] = [x for x in gt["qualitative_findings"] if not x["gt_ref"].endswith("#inc")
                                  and not any(m["doc_id"] in old for m in x["mentions"])]
    gt["unrelated_documents"] = []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--work", default="longform/work")
    ap.add_argument("--seed", type=int, default=515)
    a = ap.parse_args()
    work, rejects, ok = Path(a.work), [], 0
    fixes = {}
    if (work / "fixes.json").exists():              # rewrites of earlier rejected drafts win over the originals
        fixes = {d["doc_id"]: d for d in json.loads((work / "fixes.json").read_text(encoding="utf-8"))}
    for pdir in sorted(p.parent for p in Path(a.root).glob("P*/patient.json")):
        pid = pdir.name
        bf, df = work / "briefs" / f"{pid}.json", work / "drafts" / f"{pid}.json"
        if not bf.exists():
            continue
        briefs = json.loads(bf.read_text(encoding="utf-8"))
        try:
            drafts = {d["doc_id"]: d for d in json.loads(df.read_text(encoding="utf-8"))}
            drafts.update({k: v for k, v in fixes.items() if k.startswith(pid + "-")})
        except Exception as e:
            rejects += [dict(doc_id=b["doc_id"], reason=f"no usable drafts file: {e}") for b in briefs]
            continue
        pat = json.loads((pdir / "patient.json").read_text(encoding="utf-8"))
        clear_old(pat, pdir)
        gt, R = pat["ground_truth"], random.Random(f"{a.seed}|{pid}|asm")
        for b in briefs:
            d = drafts.get(b["doc_id"])
            problem, found = ("missing draft", []) if d is None else check_draft(b, d)
            if problem:
                rejects.append(dict(doc_id=b["doc_id"], reason=problem))
                continue
            doc = build(R, pat, b, d["dx"], d["body"], found)
            pat["documents"].append(doc)
            gt["unrelated_documents"].append(doc["doc_id"])
            gt["diagnoses"] += [dict(name=n, icd=None, relevance="unrelated", since=b["date"], source="unrelated_letter") for n in d["dx"]]
            for p in b["data_points"]:
                if p["kind"] == "numeric":
                    gt["labs"].append(dict(test=p["test"], date=b["date"], value=p["value"], unit=p["unit"], vendor="external",
                                           context="incidental", source="unrelated_letter", doc_id=doc["doc_id"]))
                else:
                    idx = next(i for i, s in enumerate(doc["spans"]) if s["label"] == "QUALITATIVE")
                    gt["qualitative_findings"].append(dict(gt_ref=f"qual:{p['concept']}@{b['date']}", concept=p["concept"],
                                                           result="normal", date=b["date"], incidental=True,
                                                           mentions=[dict(doc_id=doc["doc_id"], span_index=idx, is_copy_forward=False)]))
            (pdir / "documents" / f"{doc['date']}_{doc['doc_type']}_{doc['doc_id']}.txt").write_text(doc["text"], encoding="utf-8")
            ok += 1
        pat["documents"].sort(key=lambda d: (d["date"], d["doc_id"]))
        (pdir / "patient.json").write_text(json.dumps(pat, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (work / "rejects.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"assembled {ok} letters, {len(rejects)} rejected (see {work}/rejects.json)")


if __name__ == "__main__":
    main()
