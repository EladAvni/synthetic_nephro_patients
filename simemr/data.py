"""Patient loading + parsing of the *displayed* structures (labs, meds, diagnoses).

Everything the UI shows is parsed from the documents' own text, exactly as a
real EMR would hold it. ground_truth and spans are kept only in Patient.gt /
Patient.spans and are reachable solely through the --eval endpoint.
"""
import csv
import datetime as dt
import json
import re
from pathlib import Path

TYPE_HE = {
    "nephrology_visit": "ביקור נפרולוגי",
    "lab_report": "בדיקות מעבדה",
    "discharge_letter": "מכתב שחרור",
    "clinic_note": "סיכום מרפאה",
    "imaging_report": "דוח הדמיה",
    "family_doctor_note": "רופא משפחה",
    "ed_note": "חדר מיון",
}
# section key -> (Hebrew title, doc types)
SECTIONS = {
    "visits": ("ביקורים", ["nephrology_visit", "clinic_note", "family_doctor_note", "ed_note"]),
    "labs": ("דוחות מעבדה", ["lab_report"]),
    "imaging": ("הדמיה", ["imaging_report"]),
    "letters": ("מכתבי שחרור", ["discharge_letter"]),
}
SECTION_ORDER = ["visits", "labs", "imaging", "letters"]


def fmt_date(iso):
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


LAB_KUPA = re.compile(r"^(.+?) \.{3,} (-?[\d.]+) (\S+)\s+\[([^\]]*)\](?:\s+([↑↓]))?\s*$")
LAB_HOSP = re.compile(r"^(.+?)\s+(-?[\d.]+)(?: ([HL]))?\s+(\S+)\s+([\d.]+-[\d.]+)\s*$")
LAB_EXT = re.compile(r"^(.+?) \| (-?[\d.]+) (\S+) \(ref ([^)]*)\)(?: (HIGH|LOW))?\s*$")


def parse_labs(doc):
    out = []
    dept = doc["department"]
    for line in doc["text"].split("\n")[3:]:
        row = None
        if dept == "מעבדה קהילתית":
            m = LAB_KUPA.match(line)
            if m:
                row = dict(name=m[1], value=m[2], unit=m[3], ref=m[4], flag={"↑": "H", "↓": "L"}.get(m[5], ""))
        elif dept == "מעבדה מרכזית":
            m = LAB_HOSP.match(line)
            if m:
                row = dict(name=m[1], value=m[2], unit=m[4], ref=m[5], flag=m[3] or "")
        elif dept == "מעבדה חיצונית":
            m = LAB_EXT.match(line)
            if m:
                row = dict(name=m[1], value=m[2], unit=m[3], ref=m[4], flag={"HIGH": "H", "LOW": "L"}.get(m[5], ""))
        if row:
            row.update(date=doc["date"], doc_id=doc["doc_id"], lab=dept)
            out.append(row)
    return out


def unpage(text):
    """Long-form letters: drop the page footers and the repeated header strips so tables that straddle a
    page break parse as one block (no-op for ordinary one-page documents)."""
    if "\f" not in text:
        return text
    pages = text.split("\f")
    out = []
    for i, pg in enumerate(pages):
        lines = pg.strip("\n").split("\n")
        lines = lines[5:] if i else lines              # repeated header strip: hospital, unit, name, date, rule
        out += lines[:-1]                               # page footer
    return "\n".join(out)


def _block(text, header):
    lines = text.split("\n")
    if header not in lines:
        return []
    i = lines.index(header) + 1
    res = []
    while i < len(lines) and lines[i].strip():
        res.append(lines[i])
        i += 1
    return res


def parse_meds(text):
    meds = []
    lines = _block(text, "תרופות קבועות:") or _block(text, "תרופות ומתן תרופות:")[1:]   # 2nd: long-form letter
    for ln in lines:
        if ln.strip().startswith("!!"):          # free-text warning under a drug
            continue
        parts = [x for x in re.split(r"\s{2,}", ln.strip()) if x]
        if parts:
            meds.append(dict(name=parts[0], dose=parts[1] if len(parts) > 1 else "",
                             freq=parts[2] if len(parts) > 2 else ""))
    return meds


def parse_dx(text):
    dx = []
    for ln in _block(text, "אבחנות:")[1:]:
        if "|" in ln:
            c, n = ln.split("|", 1)
            dx.append(dict(code=c.strip(), name=n.strip()))
    return dx


class Patient:
    def __init__(self, folder):
        raw = json.loads((folder / "patient.json").read_text(encoding="utf-8"))
        self.info = raw["patient"]
        self.pid = self.info["pid"]
        self.gt = raw.get("ground_truth")
        self.spans = {d["doc_id"]: d.get("spans", []) for d in raw["documents"]}
        # public documents: no relevance, no spans
        self.docs = sorted(
            ({k: d.get(k) for k in ("doc_id", "date", "department", "doc_type", "author", "text")}
             for d in raw["documents"]),
            key=lambda d: (d["date"], d["doc_id"]), reverse=True)
        self.by_id = {d["doc_id"]: d for d in self.docs}
        self.anchor = self.docs[0]["date"] if self.docs else "2026-01-01"
        self.labs = []
        for d in self.docs:
            if d["doc_type"] == "lab_report":
                self.labs += parse_labs(d)
        visits = [d for d in self.docs if d["doc_type"] == "nephrology_visit"]
        self.meds_doc = visits[0] if visits else None
        self.meds = parse_meds(unpage(visits[0]["text"])) if visits else []
        self.dx = parse_dx(unpage(visits[0]["text"])) if visits else []
        by = dt.date.fromisoformat(self.info["birth_date"])
        a = dt.date.fromisoformat(self.anchor)
        self.age = a.year - by.year - ((a.month, a.day) < (by.month, by.day))

    @property
    def full_name(self):
        return f"{self.info['first_name']} {self.info['last_name']}"


def load_patients(root):
    root = Path(root)
    pats = {}
    for f in sorted(root.iterdir()):
        if (f / "patient.json").exists():
            p = Patient(f)
            pats[p.pid] = p
    return pats
