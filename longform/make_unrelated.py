#!/usr/bin/env python3
"""Adds NON-nephrology letters (other specialties, 3-25 years back) to every patient of a long-form set.

Qwen writes the clinical prose of each letter; this script adds the diagnosis block, the repeated header strip and
the page footers (same layout as the nephrology letters), then records the document with relevance "unrelated".
Rules enforced by code: no laboratory names or values, no kidney/renal words, no drug doses (so nothing in the
text can contradict the patient's lab / medication ground truth), and letter dates only where the patient was
already an adult. The listed diagnoses become DIAGNOSIS spans with relevance "unrelated" and are added to
ground_truth.diagnoses (source "unrelated_letter"); ground_truth.unrelated_documents lists the doc ids.

    python3 longform/make_unrelated.py --root patients_longform_llm --url http://127.0.0.1:8080/v1
"""
import argparse
import datetime as dt
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from lf_common import FOREIGN_SCRIPT, G, TB
from proofread import judge
from lf_layout import paginate
from lf_llm import ask

YEARS_BACK = [3, 5, 7, 10, 12, 15, 20, 25]
TOPICS = [  # specialty, doc_type, department, scenarios
    ("אורתופדיה", "discharge_letter", "מחלקה אורתופדית", ["distal radius fracture after a fall, closed reduction and cast",
     "meniscus tear, knee arthroscopy", "rotator cuff tear, conservative management then physiotherapy"]),
    ("עיניים", "clinic_note", "מרפאת עיניים", ["cataract evaluation before surgery", "retinal tear treated with laser",
     "dry eye syndrome follow-up"]),
    ("עור", "clinic_note", "מרפאת עור", ["basal cell carcinoma excision from the face", "eczema flare on the hands",
     "actinic keratosis treated with cryotherapy"]),
    ("קרדיולוגיה", "clinic_note", "מרפאת לב", ["atypical chest pain with a normal stress test",
     "palpitations, 24h Holter showing rare ectopic beats", "mild mitral regurgitation on echocardiography"]),
    ("גסטרואנטרולוגיה", "clinic_note", "מכון גסטרו", ["screening colonoscopy with polypectomy", "GERD, upper endoscopy",
     "irritable bowel syndrome, dietary advice"]),
    ("אא\"ג", "clinic_note", "מרפאת אף אוזן גרון", ["hearing loss, audiogram and hearing aid fitting",
     "chronic sinusitis, CT sinuses", "BPPV vertigo, Epley manoeuvre"]),
    ("נוירולוגיה", "clinic_note", "מרפאה נוירולוגית", ["migraine without aura", "carpal tunnel syndrome, EMG",
     "tension-type headache"]),
    ("כירורגיה", "discharge_letter", "מחלקה כירורגית", ["inguinal hernia repair, uneventful", "laparoscopic cholecystectomy",
     "excision of a lipoma from the back"]),
    ("חדר מיון", "ed_note", "חדר מיון", ["ankle sprain, X-ray without fracture", "laceration of the hand, sutured",
     "asthma exacerbation treated with nebulisers", "acute low back pain, discharged with advice"]),
    ("רופא משפחה", "family_doctor_note", "מרפאת משפחה", ["viral upper respiratory infection", "low back pain, physiotherapy referral",
     "annual check-up and influenza vaccination"]),
    ("שיניים", "clinic_note", "מרפאת פה ולסת", ["wisdom tooth extraction", "dental implant placement"]),
    ("כלי דם", "clinic_note", "מרפאת כלי דם", ["varicose veins, duplex scan and sclerotherapy"]),
    ("אנדוקרינולוגיה", "clinic_note", "מרפאה אנדוקרינית", ["thyroid nodule, benign on ultrasound and fine-needle aspiration"]),
    ("פסיכיאטריה", "clinic_note", "מרפאה לבריאות הנפש", ["adjustment disorder with insomnia, supportive therapy"]),
    ("גינקולוגיה", "clinic_note", "מרפאה גינקולוגית", ["routine gynaecological examination and mammography referral",
     "uterine fibroid, expectant management"]),
]
FEMALE_ONLY = {"גינקולוגיה"}
LAB_WORDS = sorted({n for v in G.LABS.values() for n in v["he"] + v["en"] if len(n) > 2}, key=len, reverse=True)
FORBIDDEN = re.compile(
    r"(?i)(?<![A-Za-z])(?:" + "|".join(re.escape(w) for w in LAB_WORDS) + r")(?![A-Za-z])|כליה|כליות|כלייתי|נפרו|nephro|renal|"
    r"kidney|דיאליזה|dialysis|GFR|CKD|hemoglobin|haemoglobin|HbA1c|PSA|creatinine|שתן|urine")
DOSE = re.compile(r"(?i)\d\s*(?:mg(?!\s*/\s*d?l\b)|mcg|µg|ml|IU|g\b(?!\s*/\s*d?l\b)|mEq|mmol|U/|יחידות|מ\"ג|מ\"ל)")


def forbidden_for(tests):
    """FORBIDDEN, minus the lab names of the incidental tests this letter is allowed to mention."""
    ok = {n.lower() for t in tests for n in G.LABS[t]["he"] + G.LABS[t]["en"]}
    words = [w for w in LAB_WORDS if w.lower() not in ok]
    return re.compile(
        r"(?i)(?<![A-Za-z])(?:" + "|".join(re.escape(w) for w in words) + r")(?![A-Za-z])|כליה|כליות|כלייתי|נפרו|nephro|renal|"
        r"kidney|דיאליזה|dialysis|GFR|CKD|HbA1c|PSA|creatinine|שתן|urine".replace("HbA1c|", "" if "hba1c" in ok else "HbA1c|")
        .replace("creatinine|", "" if "creatinine" in ok else "creatinine|"))
OUT_RE = re.compile(r"DX:\s*(.+?)\s*BODY:\s*(.+)", re.S)


def prompt(topic, scenario, age, female, vdate):
    system = ("You write short FICTIONAL clinical letters for a software test, in the style of Israeli hospital and clinic "
              "letters: Hebrew with English medical terms mixed in. Output exactly the requested format and nothing else.")
    user = (f"Specialty: {topic}\nScenario: {scenario}\nPatient: {age}-year-old {'woman' if female else 'man'} (do not give a name)\n"
            f"Letter date: {vdate:%d/%m/%Y}\n\nWrite the letter body: reason for the visit, relevant history, examination / "
            "findings, course or procedure, plan and follow-up. 140-230 words, a few short paragraphs separated by blank lines. "
            "You may mention past years (e.g. 'ב-2011') and the follow-up interval.\n"
            "LANGUAGE: use plain, common Hebrew. For any specialised term you are not sure exists in Hebrew, write the English term "
            "instead (as Israeli doctors do) - never invent a Hebrew word.\n"
            "FORBIDDEN: any laboratory test or result, any kidney/renal/urine topic, any drug dose or strength (name drug "
            "classes at most, never mg/ml/units), any other patient identifiers.\n\n"
            "FORMAT:\nDX: <one to three diagnoses in English, separated by ' | '>\nBODY:\n<the letter text>")
    return system, user


def raw_all(dx, body):
    return " ".join(dx) + " " + body


def parse(raw):
    m = OUT_RE.search(raw.replace("**", ""))
    if not m:
        return None
    dx = [d.strip() for d in m.group(1).split("|") if 2 < len(d.strip()) < 70 and "\n" not in d.strip()]
    body = re.sub(r"\n{3,}", "\n\n", m.group(2).strip())
    if not dx or not 150 < len(body) < 2200 or not re.search(r"[א-ת]", body):
        return None
    if FOREIGN_SCRIPT.search(raw_all(dx, body)) or FORBIDDEN.search(body) or DOSE.search(body) or any(FORBIDDEN.search(d) or DOSE.search(d) for d in dx):
        return None
    return dx[:3], body


def pick_dates(R, birth, existing, end):
    out = []
    for yb in R.sample(YEARS_BACK, R.randint(2, 4)):
        d = end - dt.timedelta(days=int(yb * 365.25) + R.randint(-150, 150))
        if d >= birth.replace(year=birth.year + 18) and d not in existing and d not in out:
            out.append(d)
    return sorted(out)


def build_doc(R, pat, seq, vdate, args):
    info = pat["patient"]
    female = info["sex"] == "F"
    birth = dt.date.fromisoformat(info["birth_date"])
    age = vdate.year - birth.year - ((vdate.month, vdate.day) < (birth.month, birth.day))
    topics = [t for t in TOPICS if female or t[0] not in FEMALE_ONLY]
    topic, dtype, dept, scenarios = R.choice(topics)
    scenario = R.choice(scenarios)
    parsed, reason = None, "never answered"
    for attempt in range(args.attempts):
        system, user = prompt(topic, scenario, age, female, vdate)
        try:
            raw = ask(args.url, args.model, system, user, 0.7 + 0.1 * attempt, 1200)
        except Exception as e:
            reason = f"error:{str(e)[:50]}"
            continue
        parsed = parse(raw)
        reason = "ok" if parsed else "rejected"
        if parsed and args.proofread:
            errs = judge(args.url, args.model, "\n".join(parsed[0]) + "\n" + parsed[1])
            if errs:                                      # one repair round: fix only the flagged expressions
                bad = "\n".join("- " + e["quote"] for e in errs)
                try:
                    fixed = parse(ask(args.url, args.model,
                                      "You correct Hebrew medical text. Output exactly the same format and nothing else.",
                                      "Below is a letter. These expressions are wrong (invented or meaningless Hebrew):\n" + bad +
                                      "\nRewrite ONLY those expressions with correct plain Hebrew or the English term; keep every other "
                                      "word, number and the format unchanged.\n\nDX: " + " | ".join(parsed[0]) + "\nBODY:\n" + parsed[1],
                                      0.2, 1200))
                except Exception:
                    fixed = None
                if fixed and not judge(args.url, args.model, "\n".join(fixed[0]) + "\n" + fixed[1]):
                    parsed = fixed
                else:
                    parsed, reason = None, "garbled:" + errs[0]["quote"][:30]
        if parsed:
            break
    if not parsed:
        return None, reason
    dx, body = parsed
    tb = TB()
    tb.add({"discharge_letter": "מכתב שחרור", "ed_note": "סיכום ביקור במיון", "clinic_note": "סיכום ביקור במרפאה",
            "family_doctor_note": "סיכום ביקור אצל רופא משפחה"}[dtype]).nl()
    tb.add("אבחנות:").nl()
    for name in dx:
        tb.add(name, "DIAGNOSIS", icd=None, relevance="unrelated", gt_ref=f"dx-unrelated:{name.lower()}").nl()
    tb.nl().add(body).nl(2)
    author = R.choice(G.DOCTORS)
    tb.add(f"נרשם ע\"י: {author}, {dept}")
    shim = SimpleNamespace(visit_no=R.randint(40000000, 49999999), first=info["first_name"], last=info["last_name"],
                           fake_id=info["fake_id"], female=female, age_at=lambda d: age)
    text, spans, npages = paginate(R, shim, tb, vdate, dept)
    for s in spans:
        assert text[s["start"]:s["end"]] == s["text"]
    doc = dict(doc_id=f"{info['pid']}-U{seq:03d}", date=vdate.isoformat(), department=dept, doc_type=dtype,
               relevance="unrelated", author=author, layout="longform", pages=npages, specialty=topic,
               scenario=scenario, generated_by=args.model, text=text, spans=spans)
    return doc, dx


def drop_bad(pat, pdir, ids=frozenset()):
    """Remove unrelated letters that contain foreign-script characters (files, entries, their diagnoses)."""
    gt = pat["ground_truth"]
    bad = {d["doc_id"] for d in pat["documents"] if d["doc_id"] in set(gt.get("unrelated_documents", []))
           and (FOREIGN_SCRIPT.search(d["text"]) or d["doc_id"] in ids)}
    for d in [d for d in pat["documents"] if d["doc_id"] in bad]:
        (pdir / "documents" / f"{d['date']}_{d['doc_type']}_{d['doc_id']}.txt").unlink(missing_ok=True)
        gt["diagnoses"] = [x for x in gt["diagnoses"] if not (x.get("source") == "unrelated_letter" and x["since"] == d["date"])]
    pat["documents"] = [d for d in pat["documents"] if d["doc_id"] not in bad]
    gt["unrelated_documents"] = [x for x in gt.get("unrelated_documents", []) if x not in bad]
    return len(bad)


def add_to_patient(pdir, args):
    pj = pdir / "patient.json"
    pat = json.loads(pj.read_text(encoding="utf-8"))
    n_bad = drop_bad(pat, pdir, args.ids) if args.replace_bad else 0
    if pat["ground_truth"].get("unrelated_documents") and not n_bad and not args.top_up:
        return dict(pid=pat["patient"]["pid"], added=0, failed=0, skipped="has unrelated letters")
    R = random.Random(f"{args.seed}|{pat['patient']['pid']}|{n_bad}|{len(pat['ground_truth'].get('unrelated_documents', []))}")
    birth = dt.date.fromisoformat(pat["patient"]["birth_date"])
    existing = {dt.date.fromisoformat(d["date"]) for d in pat["documents"]}
    stats = dict(pid=pat["patient"]["pid"], added=0, failed=0)
    gt = pat["ground_truth"]
    gt.setdefault("unrelated_documents", [])
    first = 1 + max([int(x.split("-U")[1]) for x in gt["unrelated_documents"]] or [0])
    dates = pick_dates(R, birth, existing, G.END)
    have = len(gt["unrelated_documents"])
    todo = dates[:n_bad] if n_bad else (dates[:max(0, len(dates) - have)] if args.top_up else dates)
    for seq, vdate in enumerate(todo, first):
        doc, dx = build_doc(R, pat, seq, vdate, args)
        if doc is None:
            stats["failed"] += 1
            continue
        pat["documents"].append(doc)
        gt["unrelated_documents"].append(doc["doc_id"])
        gt["diagnoses"] += [dict(name=n, icd=None, relevance="unrelated", since=vdate.isoformat(),
                                 source="unrelated_letter") for n in dx]
        (pdir / "documents" / f"{doc['date']}_{doc['doc_type']}_{doc['doc_id']}.txt").write_text(doc["text"], encoding="utf-8")
        stats["added"] += 1
    pat["documents"].sort(key=lambda d: (d["date"], d["doc_id"]))
    pj.write_text(json.dumps(pat, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="patients_longform_llm")
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", default="mlx-community/Qwen4-35B-A3B-6bit-text")
    ap.add_argument("--seed", type=int, default=77)
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--only", help="comma-separated patient ids, e.g. P004,P018")
    ap.add_argument("--replace-bad", action="store_true", help="replace unrelated letters that contain foreign-script characters")
    ap.add_argument("--drop-ids", help="file with doc ids (one per line) to treat as bad, e.g. flagged by proofread.py")
    ap.add_argument("--top-up", action="store_true", help="add letters until each patient has the usual number again")
    ap.add_argument("--no-proofread", action="store_true")
    a = ap.parse_args()
    a.proofread = not a.no_proofread
    a.ids = frozenset(Path(a.drop_ids).read_text().split()) if a.drop_ids else frozenset()
    dirs = sorted(p.parent for p in Path(a.root).glob("P*/patient.json"))
    dirs = [d for d in dirs if not a.only or d.name in a.only.split(",")]
    with ThreadPoolExecutor(a.threads) as ex:
        res = list(ex.map(lambda d: add_to_patient(d, a), dirs))
    print(f"added {sum(r['added'] for r in res)} unrelated letters to {len(res)} patients, "
          f"{sum(r['failed'] for r in res)} failed", file=sys.stderr)
    if not a.only and not a.replace_bad:
        Path(a.root, "unrelated_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
