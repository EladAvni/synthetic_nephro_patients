#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Synthetic nephrology patient generator (Hebrew / English mixed clinical text).

EVERYTHING HERE IS FICTIONAL: patients, ID numbers, doctors, the hospital and the
clinical courses. Values are only roughly plausible. For engineering and testing of
extraction tools only - never for clinical use.

Usage:
    python3 generate_patients.py --n 50 --seed 7 --out patients

Output per patient (<out>/P001/ ...):
    documents/*.txt   - one file per document, as it would appear in the EMR
    patient.json      - profile, documents (text + metadata + annotated spans)
                        and ground truth (labs, diagnoses, medications, events)
"""
import argparse
import csv
import json
import math
import random
import datetime as dt
from pathlib import Path

D = dt.date
END = D(2026, 11, 30)
EMR_START = D(2015, 1, 1)

HOSPITAL = 'המרכז הרפואי "גליל-ים" (סימולציה)'
KUPA_LAB = 'מעבדה אזורית "שירותי בריאות דמיון" (סימולציה)'
EXT_LAB = "MEDILAB-SIM External Laboratory (fictional)"

MONTHS_HE = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי",
             "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

FIRST_M = ["משה", "יוסף", "אברהם", "דוד", "יעקב", "שלמה", "חיים", "מרדכי", "אליהו", "יצחק",
           "שמעון", "ראובן", "בנימין", "מאיר", "זאב", "עזרא", "נסים", "יהודה", "אהרון",
           "גבריאל", "ולדימיר", "בוריס", "סלים", "פואד", "רפאל", "צבי"]
FIRST_F = ["שרה", "רחל", "לאה", "מרים", "אסתר", "חנה", "רבקה", "זהבה", "פנינה", "יפה", "מזל",
           "שושנה", "רות", "נעמי", "אורה", "ציפורה", "גאולה", "לודמילה", "גלינה", "סמירה",
           "פטמה", "ברכה", "דבורה", "תמר", "אילנה", "סוניה"]
LAST = ["כהן", "לוי", "מזרחי", "פרץ", "ביטון", "אברהמי", "פרידמן", "גולדברג", "אזולאי", "דהן",
        "אוחיון", "חדד", "שפירא", "רוזנברג", "קפלן", "בן-דוד", "גבאי", "עמר", "סויסה", "מלכה",
        "זילברמן", "נחום", "חורי", "עבאס", "ברגר", "וקנין", "טל", "שרעבי", "ליבוביץ", "אלמוג"]
CITIES = ["עיר-חוף (סימולציה)", "קריית-דמיון (סימולציה)", "מושב שקד-סים (סימולציה)",
          "גבעת-ניסוי (סימולציה)"]
DOCTORS = ['ד"ר א. ברק', 'ד"ר נ. שגיא', 'ד"ר מ. אלון', 'ד"ר ר. חסון', 'ד"ר י. פלג',
           'ד"ר ס. נאסר', 'ד"ר ט. וייס', 'ד"ר ל. אורן', 'ד"ר ע. דגן', 'ד"ר ח. סלאמה']

# --------------------------------------------------------------------------- labs
LABS = {
    # key: names (he / en), canonical unit, decimals, reference range, alternative units (unit, factor, dec)
    "creatinine": dict(he=["קריאטינין", "קראטינין"], en=["Creatinine", "Cr", "creat", "CREAT"],
                       unit="mg/dL", dec=2, ref=(0.5, 1.1), alt=[("µmol/L", 88.4, 0), ("umol/l", 88.4, 0)]),
    "egfr": dict(he=["eGFR", "קצב סינון"], en=["eGFR", "GFR (CKD-EPI)"], unit="mL/min/1.73m2", dec=0, ref=(60, 200), alt=[]),
    "urea": dict(he=["אוריאה"], en=["Urea", "UREA"], unit="mg/dL", dec=0, ref=(15, 45), alt=[("mmol/L", 0.357, 1)]),
    "sodium": dict(he=["נתרן"], en=["Na", "Sodium"], unit="mmol/L", dec=0, ref=(135, 145), alt=[("mEq/L", 1, 0)]),
    "potassium": dict(he=["אשלגן"], en=["K", "Potassium", "K+"], unit="mmol/L", dec=1, ref=(3.5, 5.1), alt=[("mEq/L", 1, 1)]),
    "bicarbonate": dict(he=["ביקרבונט"], en=["HCO3", "Bicarb", "tCO2"], unit="mmol/L", dec=0, ref=(22, 29), alt=[]),
    "calcium": dict(he=["סידן"], en=["Ca", "Calcium"], unit="mg/dL", dec=1, ref=(8.6, 10.3), alt=[("mmol/L", 0.2495, 2)]),
    "phosphorus": dict(he=["זרחן"], en=["P", "Phos", "Phosphorus"], unit="mg/dL", dec=1, ref=(2.5, 4.5), alt=[("mmol/L", 0.3229, 2)]),
    "albumin": dict(he=["אלבומין"], en=["Albumin", "ALB"], unit="g/dL", dec=1, ref=(3.5, 5.0), alt=[("g/L", 10, 0)]),
    "pth": dict(he=["PTH", "פראטהורמון"], en=["PTH", "pthi", "iPTH"], unit="pg/mL", dec=0, ref=(15, 65), alt=[("pmol/L", 0.106, 1)]),
    "hemoglobin": dict(he=["המוגלובין"], en=["Hb", "HGB", "Hemoglobin", "hgb"], unit="g/dL", dec=1, ref=(12, 16), alt=[("g/L", 10, 0)]),
    "wbc": dict(he=["לויקוציטים"], en=["WBC"], unit="K/µL", dec=1, ref=(4, 11), alt=[]),
    "platelets": dict(he=["טסיות"], en=["PLT", "Platelets"], unit="K/µL", dec=0, ref=(150, 450), alt=[]),
    "hba1c": dict(he=["המוגלובין מסוכרר", "HbA1c"], en=["HbA1c", "A1C", "hba1c"], unit="%", dec=1, ref=(4.0, 5.7), alt=[]),
    "glucose": dict(he=["גלוקוז בצום", "סוכר בצום"], en=["Glucose", "GLU"], unit="mg/dL", dec=0, ref=(70, 100), alt=[("mmol/L", 0.0555, 1)]),
    "uacr": dict(he=["יחס אלבומין/קריאטינין"], en=["UACR", "ACR", "Alb/Cr ratio"], unit="mg/g", dec=0, ref=(0, 30), alt=[("mg/mmol", 0.113, 1)]),
    "uric_acid": dict(he=["חומצה אורית"], en=["Uric acid", "UA"], unit="mg/dL", dec=1, ref=(2.5, 7.0), alt=[]),
    "ldl": dict(he=["כולסטרול LDL", "LDL"], en=["LDL", "ldl"], unit="mg/dL", dec=0, ref=(0, 100), alt=[]),
    "ferritin": dict(he=["פריטין"], en=["Ferritin"], unit="ng/mL", dec=0, ref=(30, 300), alt=[]),
    "tsat": dict(he=["סטורציית טרנספרין"], en=["TSAT", "Transferrin sat."], unit="%", dec=0, ref=(20, 50), alt=[]),
    "crp": dict(he=["CRP"], en=["CRP"], unit="mg/L", dec=1, ref=(0, 5), alt=[("mg/dL", 0.1, 2)]),
    "tacrolimus": dict(he=["רמת טקרולימוס"], en=["Tacrolimus level", "FK level"], unit="ng/mL", dec=1, ref=(5, 8), alt=[]),
}
UNIT_HE = {"mg/dL": 'מ"ג/ד"ל', "g/dL": 'גר\'/ד"ל', "mg/g": 'מ"ג/גרם', "mmol/L": "mmol/L", "%": "%"}

# --------------------------------------------------------------------------- variety / template holdout
# Off by default (the original corpus is reproduced bit-for-bit). `--variety` adds more phrasings,
# typos, separators and date formats. `--holdout` additionally turns on phrasings that appear ONLY in
# the held-out test set, so that we measure generalisation rather than memorisation.
VARIETY = {"on": False, "hold": False}
ALIASES_DEV = {
    "creatinine": dict(he=["קריאטינין בסרום"], en=["CRE", "S-Creat"]),
    "egfr": dict(he=["GFR"], en=["GFR", "eGFR (CKD-EPI)"]),
    "urea": dict(he=["אוריאה בדם"], en=["Urea (serum)"]),
    "sodium": dict(he=["נתרן בסרום"], en=["Na+"]),
    "hemoglobin": dict(he=["המוגלובין בדם"], en=["Hb."]),
    "ldl": dict(he=["כולסטרול LDL"], en=["LDL-C"]),
    "uric_acid": dict(he=["חומצת שתן"], en=["Uric Acid"]),
    "hba1c": dict(he=["A1C"], en=["HbA1C"]),
    "calcium": dict(he=["סידן כללי"], en=["Ca total"]),
    "ferritin": dict(he=["פריטין בסרום"], en=["Ferr"]),
}
ALIASES_HOLD = {
    "creatinine": dict(he=["קראטינין סרום", "קריאטנין"], en=["Crea", "S.Cr"]),
    "egfr": dict(he=["סינון גלומרולרי"], en=["CKD-EPI eGFR"]),
    "urea": dict(he=["אוראה"], en=["Urea nitrogen"]),
    "sodium": dict(he=["נתרן סרום"], en=["Natrium"]),
    "potassium": dict(he=["אשלגן בסרום"], en=["Kalium"]),
    "hemoglobin": dict(he=["המוגלובין (Hb)"], en=["Haemoglobin"]),
    "albumin": dict(he=["אלבומין בסרום"], en=["Alb"]),
    "phosphorus": dict(he=["פוספט"], en=["PO4"]),
    "uacr": dict(he=["אלבומין/קריאטינין בשתן"], en=["Urine ACR"]),
    "ldl": dict(he=["LDL כולסטרול"], en=["LDL chol"]),
    "wbc": dict(he=["כדוריות לבנות"], en=["White cells"]),
}
SEPS_DEV = [" ", " ", ": ", ":", "-", ""]          # "" only used for latin names, see add_lab_mention
SEPS_HOLD = [" = ", " – ", " הוא ", " => "]
EXTRA_DATE_DEV = ["%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y"]
EXTRA_DATE_HOLD = ["%d בMONTH %Y", "MON %d, %Y", "%d %b %Y"]


def apply_variety(on, hold):
    VARIETY["on"], VARIETY["hold"] = on, hold
    if not on:
        return
    for table in (ALIASES_DEV, ALIASES_HOLD) if hold else (ALIASES_DEV,):
        for k, v in table.items():
            for lang in ("he", "en"):
                for a in v.get(lang, []):
                    if a not in LABS[k][lang]:
                        LABS[k][lang].append(a)
    # the held-out aliases must NOT leak into the dev corpus: LABS lists are only extended when hold is True


def typo(R, name):
    """Occasional typo. Held-out set uses different typo kinds than the dev set."""
    if not VARIETY["on"] or len(name) < 5:
        return name
    if VARIETY["hold"]:
        if R.random() < 0.10:
            k = R.randint(1, len(name) - 2)
            return name[:k] + name[k] + name[k:]               # doubled letter
        return name
    if R.random() < 0.06:
        k = R.randint(1, len(name) - 2)
        return name[:k] + name[k + 1:]                          # dropped letter
    return name


def sep_for(R, name, default):
    if not VARIETY["on"] or default != " ":
        return default
    pool = SEPS_DEV + (SEPS_HOLD * 2 if VARIETY["hold"] else [])
    sp = R.choice(pool)
    if sp == "" and not name.isascii():
        sp = " "
    return sp


def extra_date(R, d):
    """Extra absolute-date formats. Returns (text, precision) or None."""
    if not VARIETY["on"] or R.random() > 0.35:
        return None
    fmts = EXTRA_DATE_DEV + (EXTRA_DATE_HOLD if VARIETY["hold"] else [])
    f = R.choice(fmts)
    if "MONTH" in f:
        return f.replace("MONTH", MONTHS_HE[d.month - 1]).replace("%d", str(d.day)).replace("%Y", str(d.year)), "day"
    if "MON" in f:
        return f.replace("MON", MONTHS_EN[d.month - 1]).replace("%d", str(d.day)).replace("%Y", str(d.year)), "day"
    f = f.replace("%b", MONTHS_EN[d.month - 1])
    return d.strftime(f), "day"


# --------------------------------------------------------------------------- medications
# key: (brand display, generic, dose, frequency, indication)
MEDS = {
    "amlodipine": ("NORVASC TAB 5 mg", "amlodipine", "5 mg", "1X1 ביום", "יתר לחץ דם"),
    "ramipril": ("TRITACE TAB 2.5 mg", "ramipril", "2.5 mg", "1X1 ביום", "יתר לחץ דם / אלבומינוריה"),
    "losartan": ("OCSAAR TAB 50 mg", "losartan", "50 mg", "1X1 ביום", "יתר לחץ דם / אלבומינוריה"),
    "furosemide": ("FUSID TAB 40 mg", "furosemide", "40 mg", "1X1 בבוקר", "בצקות"),
    "metformin": ("GLUCOPHAGE TAB 850 mg", "metformin", "850 mg", "2X1 ביום", "סוכרת"),
    "empagliflozin": ("JARDIANCE TAB 10 mg", "empagliflozin", "10 mg", "1X1 ביום", "סוכרת / CKD"),
    "dapagliflozin": ("FORXIGA TAB 10 mg", "dapagliflozin", "10 mg", "1X1 ביום", "CKD"),
    "glargine": ("LANTUS SOLOSTAR", "insulin glargine", "18 יח'", "1X1 בערב", "סוכרת"),
    "sitagliptin": ("JANUVIA TAB 25 mg", "sitagliptin", "25 mg", "1X1 ביום", "סוכרת"),
    "finerenone": ("KERENDIA TAB 10 mg", "finerenone", "10 mg", "1X1 ביום", "DKD"),
    "atorvastatin": ("LIPITOR TAB 20 mg", "atorvastatin", "20 mg", "1X1 בערב", "דיסליפידמיה"),
    "rosuvastatin": ("CRESTOR TAB 10 mg", "rosuvastatin", "10 mg", "1X1 בערב", "דיסליפידמיה"),
    "aspirin": ("MICROPIRIN TAB 75 mg", "aspirin", "75 mg", "1X1 ביום", "מניעה שניונית"),
    "apixaban": ("ELIQUIS TAB 5 mg", "apixaban", "5 mg", "2X1 ביום", "פרפור פרוזדורים"),
    "bisoprolol": ("CARDILOC TAB 5 mg", "bisoprolol", "5 mg", "1X1 ביום", "פרפור פרוזדורים / אי ספיקת לב"),
    "allopurinol": ("ZYLOL TAB 100 mg", "allopurinol", "100 mg", "1X1 ביום", "גאוט"),
    "febuxostat": ("ADENURIC TAB 80 mg", "febuxostat", "80 mg", "1X1 ביום", "גאוט"),
    "levothyroxine": ("EUTHYROX TAB 75 mcg", "levothyroxine", "75 mcg", "1X1 בבוקר", "תת פעילות בלוטת התריס"),
    "esomeprazole": ("NEXIUM TAB 20 mg", "esomeprazole", "20 mg", "1X1 ביום", "GERD"),
    "calcium_d": ("CALCIUM 600 mg - VITAMIN D3 400IU TAB", "calcium/vitamin D", "1 tab", "1X1 ביום", "אוסטאופורוזיס"),
    "tiotropium": ("SPIRIVA RESPIMAT", "tiotropium", "2 שאיפות", "1X1 ביום", "COPD"),
    "escitalopram": ("CIPRALEX TAB 10 mg", "escitalopram", "10 mg", "1X1 ביום", "דיכאון"),
    "latanoprost": ("XALATAN EYE DROPS", "latanoprost", "טיפה", "1X1 בערב", "גלאוקומה"),
    "tamsulosin": ("OMNIC OCAS 0.4 mg", "tamsulosin", "0.4 mg", "1X1 בערב", "BPH"),
    "nahco3": ("SODIUM BICARBONATE TAB 650 mg", "sodium bicarbonate", "1300 mg", "3X1 ביום", "חמצת מטבולית"),
    "sevelamer": ("RENVELA TAB 800 mg", "sevelamer", "800 mg", "3X1 עם הארוחות", "היפרפוספטמיה"),
    "alfacalcidol": ("ONE-ALPHA CAP 0.25 mcg", "alfacalcidol", "0.25 mcg", "1X1 ביום", "היפרפראתירואידיזם שניוני"),
    "darbepoetin": ("ARANESP 40 mcg", "darbepoetin alfa", "40 mcg", "פעם בשבועיים SC", "אנמיה של CKD"),
    "ferinject": ("FERINJECT 500 mg IV", "ferric carboxymaltose", "500 mg", "חד פעמי", "חוסר ברזל"),
    "patiromer": ("VELTASSA 8.4 g", "patiromer", "8.4 g", "1X1 ביום", "היפרקלמיה"),
    "prednisone": ("PREDNISONE TAB 5 mg P.O", "prednisone", "7.5 mg", "1X1 ביום", "דיכוי חיסוני"),
    "rituximab": ("RITUXIMAB I.V", "rituximab", "500 mg", "לפי פרוטוקול", "ANCA vasculitis"),
    "avacopan": ("AVACOPAN CAP 10 mg", "avacopan", "30 mg", "2X1 ביום", "ANCA vasculitis"),
    "tmp_smx": ("RESPRIM FORTE TAB 160/800 mg", "trimethoprim-sulfamethoxazole", "1 tab", "3 פעמים בשבוע", "מניעת PJP"),
    "hcq": ("PLAQUENIL TAB 200 mg", "hydroxychloroquine", "200 mg", "1X1 ביום", "SLE"),
    "mmf": ("CELLCEPT TAB 500 mg", "mycophenolate mofetil", "1000 mg", "2X1 ביום", "דיכוי חיסוני"),
    "tacrolimus": ("ADVAGRAF CAP 3 mg", "tacrolimus", "3 mg", "1X1 בבוקר", "השתלת כליה"),
    "budesonide": ("KINPEYGO CAP 4 mg", "budesonide (targeted release)", "16 mg", "1X1 ביום", "IgA nephropathy"),
    "tolvaptan": ("JINARC 45/15 mg", "tolvaptan", "45/15 mg", "2 מנות ביום", "ADPKD"),
    "sacubitril": ("ENTRESTO TAB 49/51 mg", "sacubitril/valsartan", "49/51 mg", "2X1 ביום", "אי ספיקת לב"),
    "spironolactone": ("ALDACTONE TAB 25 mg", "spironolactone", "25 mg", "1X1 ביום", "אי ספיקת לב"),
    "dexamethasone": ("DEXAMETHASONE TAB 4 mg", "dexamethasone", "20 mg", "פעם בשבוע", "מיאלומה"),
    "bortezomib": ("VELCADE SC", "bortezomib", "1.3 mg/m2", "לפי פרוטוקול", "מיאלומה"),
    "k_citrate": ("UROCIT-K TAB 10 mEq", "potassium citrate", "10 mEq", "2X1 ביום", "אבנים / היפראוקסלוריה"),
    "ca_citrate": ("CALCIUM CITRATE 500 mg", "calcium citrate", "500 mg", "3X1 עם הארוחות", "קשירת אוקסלט"),
    "b12": ("VITAMIN B12 1000 mcg", "cyanocobalamin", "1000 mcg", "1X1 ביום", "לאחר ניתוח בריאטרי"),
    "etoricoxib": ("ARCOXIA TAB 90 mg", "etoricoxib", "90 mg", "1X1 ביום", "כאבים"),
    "naproxen": ("NAXYN TAB 500 mg", "naproxen", "500 mg", "2X1 ביום", "כאבים"),
    "valacyclovir": ("VALTREX TAB 500 mg", "valacyclovir", "500 mg", "2X1 ביום (מותאם לתפקוד כליות)", "הרפס זוסטר"),
    "enoxaparin": ("CLEXANE 40 mg SC", "enoxaparin", "40 mg", "1X1 ביום", "מניעת DVT"),
    "oxycodone": ("OXYCOD SYRUP", "oxycodone", "5 mg", "לפי הצורך", "כאבים"),
    "ceftriaxone": ("ROCEPHIN 1 g IV", "ceftriaxone", "1 g", "1X1 ביום", "זיהום"),
    "amoxicillin": ("MOXYPEN 500 mg", "amoxicillin", "500 mg", "3X1 ביום", "טיפול שיניים"),
    "colchicine": ("COLCHICINE TAB 0.5 mg", "colchicine", "0.5 mg", "1X1 ביום", "התקף גאוט"),
}
NSAIDS = {"etoricoxib", "naproxen"}

# --------------------------------------------------------------------------- etiologies
ETIO = {
    "diabetic": dict(w=24, he=["מחלת כליות סוכרתית", "נפרופתיה סוכרתית"],
                     dx=[("DM2 WITH RENAL MANIFESTATIONS", "250.40")], e0=(25, 55), slope=(-5, -1.5),
                     uacr=(150, 2200), diabetic=True, meds=["metformin", "glargine", "ramipril", "atorvastatin"]),
    "hypertensive": dict(w=15, he=["נפרוסקלרוזיס על רקע יתר לחץ דם", "מחלת כליות יתר-לחצית"],
                         dx=[("HYPERTENSIVE CHRONIC KIDNEY DISEASE", "403.90")], e0=(25, 55), slope=(-2.5, -0.5),
                         uacr=(20, 400), meds=["amlodipine", "losartan", "atorvastatin"]),
    "anca": dict(w=7, he=["ANCA vasculitis (anti-MPO) עם מעורבות כלייתית", "וסקוליטיס ANCA עם גלומרולונפריטיס"],
                 dx=[("ANCA-ASSOCIATED VASCULITIS", "447.6")], e0=(18, 45), slope=(-3, 0),
                 uacr=(100, 1000), meds=["prednisone", "rituximab", "avacopan", "tmp_smx", "ramipril", "esomeprazole"]),
    "iga": dict(w=6, he=["נפרופתיה מסוג IgA (אובחנה בביופסיה)"], dx=[("IGA NEPHROPATHY", "583.9")],
                e0=(30, 58), slope=(-4, -1), uacr=(300, 2200), meds=["losartan", "budesonide", "dapagliflozin"]),
    "adpkd": dict(w=7, he=["כליה פוליציסטית (ADPKD)"], dx=[("POLYCYSTIC KIDNEY, AUTOSOMAL DOMINANT", "753.13")],
                  e0=(25, 55), slope=(-4.5, -2.5), uacr=(10, 150), meds=["ramipril", "amlodipine"]),
    "lupus": dict(w=4, he=["נפריטיס זאבתית (SLE, class IV בביופסיה)"],
                  dx=[("SYSTEMIC LUPUS ERYTHEMATOSUS", "710.0")], e0=(30, 58), slope=(-2, 0),
                  uacr=(300, 2500), meds=["hcq", "mmf", "prednisone", "ramipril"]),
    "transplant": dict(w=8, he=["מצב לאחר השתלת כליה"], dx=[("KIDNEY TRANSPLANT STATUS", "V42.0")],
                       e0=(35, 60), slope=(-1.5, 0), uacr=(20, 400), meds=["tacrolimus", "mmf", "prednisone", "amlodipine"]),
    "cardiorenal": dict(w=8, he=["מחלת כליות על רקע תסמונת קרדיו-רנלית"], dx=[("CONGESTIVE HEART FAILURE", "428.0")],
                        e0=(25, 50), slope=(-3, -0.5), uacr=(30, 300),
                        meds=["sacubitril", "bisoprolol", "furosemide", "spironolactone", "dapagliflozin"]),
    "obstructive": dict(w=5, he=["נפרופתיה חסימתית על רקע הגדלת ערמונית"],
                        dx=[("BPH WITH URINARY OBSTRUCTION", "600.01")], e0=(30, 55), slope=(-1.5, 0),
                        uacr=(10, 100), meds=["tamsulosin", "amlodipine"]),
    "myeloma": dict(w=3, he=["כליית מיאלומה (cast nephropathy)"], dx=[("MULTIPLE MYELOMA", "203.00")],
                    e0=(15, 40), slope=(-2, 1), uacr=(30, 300), meds=["dexamethasone", "bortezomib", "allopurinol"]),
    "oxalate": dict(w=4, he=["נפרופתיה אוקסלטית לאחר ניתוח מעקף קיבה"], dx=[("HYPEROXALURIA", "271.8")],
                    e0=(25, 50), slope=(-4, -1.5), uacr=(10, 150), meds=["k_citrate", "ca_citrate", "b12"]),
}

# comorbidity: name, icd, meds, relevance to nephrology
COMORB = {
    "htn": ("ESSENTIAL HYPERTENSION", "401.9", ["amlodipine"], "related"),
    "dm2": ("DIABETES MELLITUS TYPE 2", "250.00", ["metformin"], "related"),
    "af": ("ATRIAL FIBRILLATION", "427.31", ["apixaban", "bisoprolol"], "related"),
    "lipid": ("HYPERLIPIDEMIA", "272.4", ["atorvastatin"], "unrelated"),
    "gout": ("GOUT", "274.9", ["allopurinol"], "related"),
    "hypothyroid": ("HYPOTHYROIDISM", "244.9", ["levothyroxine"], "unrelated"),
    "gerd": ("GASTRO ESOPHAGEAL REFLUX DISEASE (GERD)", "530.81", ["esomeprazole"], "unrelated"),
    "osteoporosis": ("OSTEOPOROSIS", "733.00", ["calcium_d"], "unrelated"),
    "copd": ("CHRONIC OBSTRUCTIVE PULMONARY DISEASE", "496", ["tiotropium"], "unrelated"),
    "cva": ("ACUTE ISCHEMIC STROKE (CVA) - S/P", "434.91", ["aspirin"], "unrelated"),
    "depression": ("DEPRESSION", "311", ["escitalopram"], "unrelated"),
    "osa": ("OBSTRUCTIVE SLEEP APNEA", "327.23", [], "unrelated"),
    "glaucoma": ("GLAUCOMA", "365.9", ["latanoprost"], "unrelated"),
    "ihd": ("CORONARY ARTERY DISEASE, S/P PCI", "414.01", ["aspirin", "rosuvastatin"], "related"),
    "hearing": ("HEARING LOSS", "389.9", [], "unrelated"),
    "bph": ("BENIGN PROSTATIC HYPERPLASIA", "600.00", ["tamsulosin"], "unrelated"),
}


# --------------------------------------------------------------------------- helpers
class TB:
    """Text builder that records annotated spans."""

    def __init__(self):
        self.parts, self.n, self.spans = [], 0, []

    def add(self, text, label=None, **meta):
        text = str(text)
        if label:
            span = {"start": self.n, "end": self.n + len(text), "label": label, "text": text}
            span.update(meta)
            self.spans.append(span)
        self.parts.append(text)
        self.n += len(text)
        return self

    def nl(self, k=1):
        return self.add("\n" * k)

    def text(self):
        return "".join(self.parts)


def rdate(R, a, b):
    return a + dt.timedelta(days=R.randint(0, max(0, (b - a).days)))


def fmtv(v, dec):
    if dec == 0:
        return str(int(round(v)))
    return f"{v:.{dec}f}"


def ckd_epi(scr, age, female):
    k = 0.7 if female else 0.9
    a = -0.241 if female else -0.302
    e = 142 * min(scr / k, 1) ** a * max(scr / k, 1) ** -1.2 * 0.9938 ** age
    return e * 1.012 if female else e


def scr_from_egfr(egfr, age, female):
    lo, hi = 0.2, 25.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ckd_epi(mid, age, female) > egfr:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def months_between(a, b):
    return (b.year - a.year) * 12 + b.month - a.month


def ckd_stage(e, dialysis=False):
    if dialysis:
        return "5D"
    if e >= 60:
        return "2"
    if e >= 45:
        return "3a"
    if e >= 30:
        return "3b"
    if e >= 15:
        return "4"
    return "5"


def alb_stage(u):
    return "A1" if u < 30 else ("A2" if u <= 300 else "A3")


# --------------------------------------------------------------------------- patient model
class Patient:
    def __init__(self, idx, R):
        self.R = R
        self.pid = f"P{idx:03d}"
        keys = list(ETIO)
        self.etio = R.choices(keys, weights=[ETIO[k]["w"] for k in keys])[0]
        E = ETIO[self.etio]
        if self.etio == "lupus":
            self.female = R.random() < 0.85
        elif self.etio == "obstructive":
            self.female = False
        else:
            self.female = R.random() < 0.45
        age_end = R.randint(60, 91)
        self.birth = D(END.year - age_end, R.randint(1, 12), R.randint(1, 28))
        self.first = R.choice(FIRST_F if self.female else FIRST_M)
        self.last = R.choice(LAST)
        self.fake_id = "000" + "".join(str(R.randint(0, 9)) for _ in range(6))
        self.city = R.choice(CITIES)
        self.diabetic = E.get("diabetic", False)
        # follow-up window
        self.fu_start = rdate(R, D(2019, 6, 1), D(2025, 3, 1))
        self.e0 = R.uniform(*E["e0"])
        self.slope = R.uniform(*E["slope"])
        self.uacr0 = math.exp(R.uniform(math.log(E["uacr"][0]), math.log(E["uacr"][1])))
        self.etio_onset = self.fu_start.year - R.randint(0, 12)
        self.etio_he = R.choice(E["he"])
        # personal baselines
        self.hb_base = (12.9 if self.female else 14.0) + R.uniform(-0.6, 0.6)
        self.a1c_base = R.uniform(6.4, 8.6) if self.diabetic else R.uniform(5.2, 5.9)
        self.ldl_base = R.uniform(60, 135)
        self.ua_base = R.uniform(5.0, 8.5)
        self.ferr_base = math.exp(R.uniform(math.log(40), math.log(450)))
        self.alb_base = (3.2 if self.etio in ("lupus", "iga", "anca") else 4.0) + R.uniform(-0.3, 0.3)
        self.na_base = R.uniform(136, 142)
        self.aki = []          # list of (date, depth, permanent_loss)
        self.dialysis_start = None
        self.events = []
        self.comorb = []
        self.meds = {}         # key -> dict(start, stop, dose override)
        self.med_log = []
        self.dx = []           # (name, icd, relevance, since)
        self.visits = []
        self.docs = []
        self.draws = []
        self.mentioned = set()
        self.doc_counter = 0
        self.visit_no = R.randint(40000000, 49999999)

    # --- trajectory
    def age_at(self, d):
        return d.year - self.birth.year - ((d.month, d.day) < (self.birth.month, self.birth.day))

    def egfr_true(self, d):
        if self.dialysis_start and d >= self.dialysis_start:
            return None
        yrs = (d - self.fu_start).days / 365.25
        e = self.e0 + self.slope * yrs
        for (ad, depth, perm) in self.aki:
            k = (d - ad).days
            if k >= 0:
                e *= (1 - perm)
                if k <= 40:
                    e *= 1 - depth * (1 - k / 40)
        return max(e, 5.0)

    def has_med(self, key, d):
        m = self.meds.get(key)
        return bool(m) and m["start"] <= d and (m["stop"] is None or m["stop"] > d)

    def start_med(self, key, d, reason=None):
        if key in self.meds and self.meds[key]["stop"] is None:
            return False
        self.meds[key] = dict(start=d, stop=None)
        self.med_log.append(dict(med=key, action="start", date=d.isoformat(), reason=reason))
        return True

    def stop_med(self, key, d, reason=None):
        m = self.meds.get(key)
        if m and m["stop"] is None:
            m["stop"] = d
            self.med_log.append(dict(med=key, action="stop", date=d.isoformat(), reason=reason))
            return True
        return False

    def lab_values(self, d, tests, ctx="routine"):
        R = self.R
        e = self.egfr_true(d)
        dial = e is None
        age = self.age_at(d)
        out = {}
        if dial:
            cr = R.uniform(5.5, 8.8)
            eff = 8.0
        else:
            ee = e * R.uniform(0.95, 1.05)
            cr = scr_from_egfr(ee, age, self.female)
            eff = e
        for t in tests:
            if t == "creatinine":
                v = cr
            elif t == "egfr":
                if dial:
                    continue
                v = ckd_epi(cr, age, self.female)
            elif t == "urea":
                v = cr * R.uniform(25, 38) + 12
            elif t == "sodium":
                v = self.na_base + R.uniform(-2.5, 2.5)
            elif t == "potassium":
                v = 4.2 + max(0, 45 - eff) * 0.025 + (0.25 if (self.has_med("ramipril", d) or self.has_med("losartan", d)) else 0) + R.uniform(-0.35, 0.35)
                if dial:
                    v = R.uniform(4.4, 5.9)
            elif t == "bicarbonate":
                v = max(15, 26 - max(0, 45 - eff) * 0.13 + R.uniform(-1.5, 1.5) + (2 if self.has_med("nahco3", d) else 0))
            elif t == "calcium":
                v = 9.3 - max(0, 30 - eff) * 0.02 + R.uniform(-0.35, 0.35)
            elif t == "phosphorus":
                v = (R.uniform(4.5, 6.8) if dial else 3.4 + max(0, 30 - eff) * 0.07 + R.uniform(-0.35, 0.35))
            elif t == "albumin":
                v = self.alb_base + R.uniform(-0.2, 0.2)
            elif t == "pth":
                v = (45 + max(0, 60 - eff) ** 1.5 * 0.9) * R.uniform(0.85, 1.15)
            elif t == "hemoglobin":
                v = self.hb_base - max(0, 60 - eff) * 0.055 + R.uniform(-0.4, 0.4)
                if self.has_med("darbepoetin", d):
                    v = max(v, R.uniform(10.0, 11.4))
                if ctx in ("aki", "trauma", "surgery"):
                    v -= R.uniform(0.5, 1.8)
            elif t == "wbc":
                v = R.uniform(5, 9.5) if ctx not in ("aki", "infection") else R.uniform(11, 18)
            elif t == "platelets":
                v = R.uniform(160, 320)
            elif t == "hba1c":
                v = self.a1c_base + R.uniform(-0.3, 0.3)
            elif t == "glucose":
                v = (R.uniform(120, 195) if self.diabetic else R.uniform(84, 104))
            elif t == "uacr":
                factor = 0.6 if (self.has_med("ramipril", d) or self.has_med("losartan", d)) else 1.0
                if self.has_med("dapagliflozin", d) or self.has_med("empagliflozin", d):
                    factor *= 0.75
                v = self.uacr0 * factor * R.uniform(0.75, 1.3)
            elif t == "uric_acid":
                v = self.ua_base - (2 if (self.has_med("allopurinol", d) or self.has_med("febuxostat", d)) else 0) + R.uniform(-0.4, 0.4)
            elif t == "ldl":
                v = self.ldl_base - (25 if (self.has_med("atorvastatin", d) or self.has_med("rosuvastatin", d)) else 0) + R.uniform(-8, 8)
            elif t == "ferritin":
                v = self.ferr_base * R.uniform(0.8, 1.2)
            elif t == "tsat":
                v = R.uniform(14, 38)
            elif t == "crp":
                v = R.uniform(40, 220) if ctx in ("aki", "infection") else R.uniform(0.5, 8)
            elif t == "tacrolimus":
                v = R.uniform(4.5, 8.5)
            else:
                continue
            out[t] = round(v, LABS[t]["dec"] if LABS[t]["dec"] > 0 else 0)
            if LABS[t]["dec"] == 0:
                out[t] = int(round(v))
        return out

    def new_draw(self, d, tests, ctx, vendor):
        vals = self.lab_values(d, tests, ctx)
        draw = dict(idx=len(self.draws), date=d, values=vals, ctx=ctx, vendor=vendor)
        self.draws.append(draw)
        return draw

    def doc_id(self):
        self.doc_counter += 1
        return f"{self.pid}-D{self.doc_counter:03d}"


# --------------------------------------------------------------------------- text helpers
def date_phrase(R, d, ref, prev_visit=None, prefix=True):
    """Return (text, precision) describing date d as written on date ref."""
    opts = [(d.strftime("%d/%m/%Y"), "day"), (d.strftime("%d.%m.%y"), "day")]
    if 0 <= (ref - d).days < 300:
        opts.append((d.strftime("%d/%m"), "day_no_year"))
        opts.append((MONTHS_HE[d.month - 1], "month_no_year"))
    opts.append((f"{MONTHS_HE[d.month - 1]} {d.year}", "month"))
    opts.append((f"{MONTHS_EN[d.month - 1]} {d.year}", "month"))
    days = (ref - d).days
    if 150 < days < 220:
        opts.append(("לפני כחצי שנה", "approx"))
    if 330 < days < 410:
        opts.append(("לפני כשנה", "approx"))
    if prev_visit is not None and 0 <= (prev_visit - d).days < 30:
        opts.append(("בבדיקה הקודמת", "relative_prev"))
    if VARIETY["on"]:
        ex = extra_date(R, d)
        if ex:
            opts.append(ex)
        if VARIETY["hold"] and 60 < days < 150:
            opts.append((f"לפני כ-{round(days / 30)} חודשים", "approx"))
    text, prec = R.choice(opts)
    if prefix and prec not in ("approx", "relative_prev"):
        text = R.choice(["ב-", "ב", "ב "]) + text
    return text, prec


def lab_name(R, test, lang):
    L = LABS[test]
    pool = L["he"] if lang == "he" else L["en"]
    if lang == "he" and R.random() < 0.25:
        pool = L["en"]
    name = R.choice(pool)
    if R.random() < 0.15:
        name = name.lower()
    return typo(R, name)


def add_lab_mention(tb, R, P, draw, test, lang="he", allow_alt=False, show_unit=None, sep=" "):
    """Write 'name value [unit]' and register a mention group linked to ground truth."""
    L = LABS[test]
    val = draw["values"][test]
    unit, factor, dec = L["unit"], 1.0, L["dec"]
    if allow_alt and L["alt"] and R.random() < 0.25:
        unit, factor, dec = R.choice(L["alt"])
    mid = f"m{len(tb.spans)}_{R.randint(1000, 9999)}"
    gt = f"{test}@{draw['date'].isoformat()}"
    nm = lab_name(R, test, lang)
    tb.add(nm, "LAB_NAME", group=mid, test=test, gt_ref=gt)
    tb.add(sep_for(R, nm, sep))
    shown = fmtv(val * factor, dec)
    tb.add(shown, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=unit,
           value_canonical=val, value_as_written=float(shown))
    if show_unit is None:
        show_unit = R.random() < 0.35 or unit != L["unit"]
    if show_unit:
        tb.add(" ")
        u = UNIT_HE.get(unit, unit) if (lang == "he" and R.random() < 0.5) else unit
        tb.add(u, "LAB_UNIT", group=mid, test=test, unit=unit)
    P.mentioned.add((draw["idx"], test))
    return mid


def add_drug(tb, R, key, style="brand", with_dose=True):
    brand, generic, dose, freq, ind = MEDS[key]
    name = brand if style == "brand" else generic
    tb.add(name, "DRUG", drug=key)
    if with_dose and style != "brand":
        tb.add(" ")
        tb.add(dose, "DOSE", drug=key)


def add_dx(tb, name, icd, relevance):
    tb.add(name, "DIAGNOSIS", icd=icd, relevance=relevance)


def header(tb, R, P, d, unit_name, title, doc_type):
    tb.add(HOSPITAL).nl()
    tb.add(title).nl()
    tb.add(f"שם יחידה: {unit_name}").nl()
    tb.add(f"שם: {P.first} {P.last} | ת.ז.: {P.fake_id} (פיקטיבי) | גיל: {P.age_at(d)} | מין: {'נקבה' if P.female else 'זכר'}").nl()
    t = f"{R.randint(8, 16):02d}:{R.randint(0, 59):02d}"
    P.visit_no += R.randint(1000, 90000)
    tb.add("תאריך: ")
    tb.add(d.strftime("%d/%m/%Y"), "DATE", date=d.isoformat(), precision="day", role="document_date")
    tb.add(f" שעה: {t} | מספר ביקור: {P.visit_no}").nl()
    tb.add("-" * 60).nl()


def save_doc(P, d, dept, doc_type, tb, relevance, author=None):
    doc = dict(doc_id=P.doc_id(), date=d.isoformat(), department=dept, doc_type=doc_type,
               relevance=relevance, author=author, text=tb.text(), spans=tb.spans)
    P.docs.append(doc)
    return doc


# --------------------------------------------------------------------------- events
def plan_events(P):
    R = P.R
    pool_old = ["mva", "sleeve", "cataract", "knee", "hip_fracture", "appendectomy", "cholecystectomy",
                "covid", "bcc", "colonoscopy", "dental", "hernia"]
    pool_fu = ["pneumonia_aki", "urosepsis", "zoster", "new_af", "gout_nsaid", "contrast_ct", "cataract",
               "knee", "bcc", "colonoscopy", "dental", "covid", "hip_fracture", "hernia"]
    evs = []
    n_old = R.randint(1, 4)
    for t in R.sample(pool_old, n_old):
        lo_year = {"covid": 2020, "appendectomy": 1965, "sleeve": 2008}.get(t, 1995)
        hi_year = {"covid": 2023, "appendectomy": 2000}.get(t, P.fu_start.year)
        hi_year = min(hi_year, P.fu_start.year)
        if lo_year > hi_year:
            continue
        y = R.randint(lo_year, hi_year)
        dd = rdate(R, D(y, 1, 1), min(D(y, 12, 28), P.fu_start - dt.timedelta(days=20)))
        evs.append(dict(type=t, date=dd))
    if P.etio == "oxalate":
        evs = [e for e in evs if e["type"] != "sleeve"]
        evs.append(dict(type="rygb", date=rdate(R, D(2006, 1, 1), D(2014, 12, 1))))
    n_fu = R.randint(1, 3)
    used = {e["type"] for e in evs}
    for t in R.sample([x for x in pool_fu if x not in used], n_fu):
        if t in used:
            continue
        used.add(t)
        dd = rdate(R, P.fu_start + dt.timedelta(days=40), END - dt.timedelta(days=25))
        evs.append(dict(type=t, date=dd))
    evs.sort(key=lambda e: e["date"])
    for e in evs:
        if e["type"] in ("pneumonia_aki", "urosepsis"):
            P.aki.append((e["date"], R.uniform(0.3, 0.55), R.uniform(0.02, 0.10)))
        elif e["type"] in ("gout_nsaid", "contrast_ct"):
            P.aki.append((e["date"], R.uniform(0.15, 0.35), R.uniform(0.0, 0.05)))
    P.events = evs


EVENT_INFO = {
    # type: (hebrew title, relevance, history line template)
    "mva": ("תאונת דרכים עם שבר", "unrelated", "תאונת דרכים ב-{y} עם {inj}, טופל בקיבוע ניתוחי"),
    "sleeve": ("ניתוח שרוול (קיצור קיבה)", "unrelated", "ניתוח קיצור קיבה (שרוול) ב-{y}, ירידה של כ-{kg} ק\"ג"),
    "rygb": ("ניתוח מעקף קיבה (RYGB)", "renal", "ניתוח מעקף קיבה (Roux-en-Y) ב-{y}"),
    "cataract": ("ניתוח קטרקט", "unrelated", "ניתוח קטרקט עין {side} ב-{y}"),
    "knee": ("החלפת מפרק ברך", "unrelated", "החלפת מפרק ברך {side} ב-{y}"),
    "hip_fracture": ("שבר צוואר ירך לאחר נפילה", "unrelated", "שבר צוואר ירך {side} לאחר נפילה ב-{y}"),
    "appendectomy": ("כריתת תוספתן", "unrelated", "כריתת תוספתן בצעירותו/ה ({y})"),
    "cholecystectomy": ("כריתת כיס מרה", "unrelated", "כריתת כיס מרה לפרוסקופית ב-{y}"),
    "covid": ("COVID-19", "unrelated", "COVID-19 קל ב-{y}"),
    "bcc": ("כריתת BCC", "unrelated", "כריתת BCC מהאף ב-{y}"),
    "colonoscopy": ("קולונוסקופיה עם כריתת פוליפים", "unrelated", "קולונוסקופיה ב-{y} עם כריתת פוליפים"),
    "dental": ("טיפול שיניים / שתל", "unrelated", "שתלים דנטליים ב-{y}"),
    "hernia": ("תיקון בקע מפשעתי", "unrelated", "תיקון בקע מפשעתי ב-{y}"),
    "pneumonia_aki": ("דלקת ריאות עם פגיעה כלייתית חריפה", "renal", "אשפוז ב-{y} בשל דלקת ריאות עם AKI"),
    "urosepsis": ("אורוספסיס", "renal", "אשפוז ב-{y} בשל אורוספסיס עם AKI"),
    "zoster": ("הרפס זוסטר", "related", "שלבקת חוגרת ב-{y}"),
    "new_af": ("פרפור פרוזדורים חדש", "related", "פרפור פרוזדורים שאובחן ב-{y}"),
    "gout_nsaid": ("התקף גאוט שטופל ב-NSAIDs", "renal", "התקף גאוט ב-{y} שטופל ב-NSAIDs עם עליית קריאטינין"),
    "contrast_ct": ("CT עם חומר ניגוד", "renal", "CT בטן עם חומר ניגוד ב-{y}"),
    "dialysis_start": ("התחלת המודיאליזה", "renal", "בהמודיאליזה מאז {y}"),
}


def event_history_line(P, e):
    R = P.R
    t = EVENT_INFO[e["type"]][2]
    return t.format(y=e["date"].year,
                    inj=e.get("inj", "שבר בירך ימין"),
                    kg=e.get("kg", 30),
                    side=e.get("side", "ימין"))


def write_event_docs(P, e):
    """Create the documents of one event (if inside EMR era). Also starts/stops meds and lab draws."""
    R = P.R
    t, d = e["type"], e["date"]
    e.setdefault("side", R.choice(["ימין", "שמאל"]))
    e.setdefault("inj", R.choice(["שבר בעצם הירך הימנית", "שבר באגן ושברי צלעות", "שבר בשוק שמאל", "שבר בעצם הזרוע"]))
    e.setdefault("kg", R.randint(20, 45))
    title, relevance, _ = EVENT_INFO[t]
    e["relevance"] = relevance
    e["title_he"] = title
    author = R.choice(DOCTORS)

    # meds attached to events (happen even before EMR era)
    if t == "sleeve":
        P.start_med("b12", d + dt.timedelta(days=30), "post-bariatric")
    if t == "rygb":
        P.start_med("b12", d + dt.timedelta(days=30), "post-bariatric")
    if t == "new_af":
        P.dx.append(("ATRIAL FIBRILLATION", "427.31", "related", d))
        P.start_med("apixaban", d, "new AF")
        P.start_med("bisoprolol", d, "new AF")
    if t == "knee" and d >= P.fu_start:
        P.start_med("etoricoxib", d + dt.timedelta(days=5), "post-op pain")
        e["nsaid_stop"] = d + dt.timedelta(days=R.randint(20, 60))
        P.stop_med("etoricoxib", e["nsaid_stop"], "stopped")
    if t == "gout_nsaid":
        P.start_med("naproxen", d - dt.timedelta(days=6), "gout flare (community)")
        P.stop_med("naproxen", d + dt.timedelta(days=2), "AKI")
    if t == "zoster":
        P.start_med("valacyclovir", d, "zoster")
        P.stop_med("valacyclovir", d + dt.timedelta(days=7), "course completed")

    if d < EMR_START:
        return  # only appears as history text in later documents

    tb = TB()
    if t in ("pneumonia_aki", "urosepsis"):
        dept = R.choice(["מחלקה פנימית א'", "מחלקה פנימית ג'", "מחלקה פנימית ה'"])
        header(tb, R, P, d + dt.timedelta(days=R.randint(4, 8)), dept, "מכתב שחרור", "discharge")
        adm = P.new_draw(d, ["creatinine", "urea", "sodium", "potassium", "hemoglobin", "wbc", "crp"], "aki", "hospital")
        dis = P.new_draw(d + dt.timedelta(days=R.randint(4, 7)), ["creatinine", "potassium", "hemoglobin"], "routine", "hospital")
        tb.add("סיבת אשפוז: ")
        if t == "pneumonia_aki":
            tb.add(R.choice(["חום ושיעול מזה 3 ימים", "קוצר נשימה וחום", "Fever, productive cough"])).nl()
            tb.add("אבחנות: ")
            add_dx(tb, "PNEUMONIA", "486", "related")
        else:
            tb.add(R.choice(["חום, צמרמורות ובלבול", "חום וכאבי מותן"])).nl()
            tb.add("אבחנות: ")
            add_dx(tb, "UROSEPSIS", "599.0", "related")
        tb.add(", ")
        add_dx(tb, "ACUTE KIDNEY INJURY", "584.9", "renal")
        tb.nl(2)
        tb.add("מהלך: ").add(R.choice([
            "בקבלה מצב כללי ירוד, ל\"ד נמוך שהגיב לנוזלים. ",
            "התקבל/ה עם סימני התייבשות. ",
            "On admission hypotensive, responded to fluids. "]))
        tb.add("במעבדה בקבלה: ")
        add_lab_mention(tb, R, P, adm, "creatinine", "he", allow_alt=True)
        tb.add(", ")
        add_lab_mention(tb, R, P, adm, "potassium", "he")
        tb.add(", ")
        add_lab_mention(tb, R, P, adm, "wbc", "en")
        tb.add(", ")
        add_lab_mention(tb, R, P, adm, "crp", "en", show_unit=True)
        tb.add(". ")
        tb.add("טופל/ה ב-")
        add_drug(tb, R, "ceftriaxone", "generic")
        tb.add(" ונוזלים. ")
        stopped = []
        for k in ("ramipril", "losartan", "metformin", "furosemide", "empagliflozin", "dapagliflozin", "sacubitril"):
            if P.has_med(k, d):
                stopped.append(k)
        if stopped:
            tb.add("הופסקו זמנית: ")
            for i, k in enumerate(stopped):
                if i:
                    tb.add(", ")
                add_drug(tb, R, k, "generic", with_dose=False)
            tb.add(". ")
        tb.add("בהמשך שיפור הדרגתי, ")
        add_lab_mention(tb, R, P, dis, "creatinine", "he")
        tb.add(R.choice([" ביום השחרור.", " בשחרור.", " at discharge."])).nl(2)
        tb.add("המלצות: ").add("מעקב תפקודי כליות תוך שבוע. ")
        if stopped:
            tb.add("חידוש הטיפול שהופסק לאחר בדיקת תפקודי כליות במרפאה.")
        tb.nl()
        tb.add(f"חתימה: {author}, {dept}").nl()
        save_doc(P, d, dept, "discharge_letter", tb, relevance, author)
        e["restart_after"] = stopped
        return

    if t == "gout_nsaid":
        dept = "רופא/ת משפחה - קופת חולים (סימולציה)"
        header(tb, R, P, d, dept, "סיכום ביקור", "family")
        dr = P.new_draw(d, ["creatinine", "potassium", "uric_acid"], "routine", "kupa")
        tb.add("תלונות: כאב ונפיחות בבוהן רגל " + R.choice(["ימין", "שמאל"]) + " מזה שבוע. ")
        tb.add("נטל/ה ")
        add_drug(tb, R, "naproxen", "brand")
        tb.add(" שקיבל/ה במוקד לפני כשבוע.").nl()
        tb.add("בדיקה: מפרק MTP1 אדום וחם.").nl()
        tb.add("מעבדה: ")
        add_lab_mention(tb, R, P, dr, "creatinine", "he", allow_alt=True)
        tb.add(" ")
        tb.add(R.choice(["(עלייה לעומת קודם)", "- עלייה!", "(גבוה מהבסיס)"]))
        tb.add(", ")
        add_lab_mention(tb, R, P, dr, "uric_acid", "en")
        tb.nl()
        tb.add("סיכום: התקף גאוט. ")
        add_dx(tb, "GOUT FLARE", "274.01", "related")
        tb.add(". הופסק NSAIDs, ")
        tb.add("ניתן ")
        add_drug(tb, R, "colchicine", "generic")
        tb.add(" במינון מותאם. נא לחזור על תפקודי כליות בעוד 5 ימים.").nl()
        tb.add(f"חתימה: {author}").nl()
        save_doc(P, d, dept, "family_doctor_note", tb, relevance, author)
        return

    if t == "contrast_ct":
        dept = "מכון דימות"
        header(tb, R, P, d, dept, "פענוח בדיקת דימות", "imaging")
        tb.add("בדיקה: CT בטן ואגן עם חומר ניגוד לוורידי").nl()
        tb.add("הפניה: כאבי בטן, שלילת דיברטיקוליטיס").nl()
        tb.add("ממצאים: " + R.choice([
            "דיברטיקולוזיס של הסיגמה ללא סימני דלקת. כבד ללא נגעים מוקדיים. ",
            "ללא עדות לתהליך דלקתי חריף. אבן בכיס מרה. "]))
        tb.add(R.choice(["כליות קטנות בגודלן עם קליפה דקה. ", "ציסטה פשוטה בכליה שמאל 2 ס\"מ. ", "ללא הידרונפרוזיס. "]))
        tb.nl()
        tb.add("סיכום: ללא ממצא חריף.").nl()
        save_doc(P, d, dept, "imaging_report", tb, "related", author)
        tb2 = TB()
        d2 = d + dt.timedelta(days=R.randint(3, 6))
        header(tb2, R, P, d2, "רופא/ת משפחה - קופת חולים (סימולציה)", "סיכום ביקור", "family")
        dr = P.new_draw(d2, ["creatinine", "potassium"], "routine", "kupa")
        tb2.add("ביקור מעקב לאחר CT עם חומר ניגוד. ")
        add_lab_mention(tb2, R, P, dr, "creatinine", "he", allow_alt=True)
        tb2.add(" - עלייה קלה, יש לחזור על הבדיקה. ").nl()
        tb2.add(f"חתימה: {author}").nl()
        save_doc(P, d2, "רופא/ת משפחה - קופת חולים (סימולציה)", "family_doctor_note", tb2, "renal", author)
        return

    if t == "mva":
        dept = "חדר מיון - טראומה"
        header(tb, R, P, d, dept, "סיכום ביקור במיון", "ed")
        tb.add("נהג/ת ברכב, תאונה חזיתית, חגורה. ").add("GCS 15.").nl()
        tb.add("ממצאים: ").add(e["inj"] + ". ")
        tb.add("CT טראומה עם חומר ניגוד: ללא פגיעה באיברים פנימיים, כליות תקינות.").nl()
        if d >= P.fu_start or R.random() < 0.6:
            dr = P.new_draw(d, ["hemoglobin", "creatinine", "potassium"], "trauma", "hospital")
            tb.add("מעבדה: ")
            add_lab_mention(tb, R, P, dr, "hemoglobin", "en")
            tb.add(", ")
            add_lab_mention(tb, R, P, dr, "creatinine", "en")
            tb.nl()
        tb.add("הועבר/ה למחלקה אורתופדית לקיבוע ניתוחי.").nl()
        save_doc(P, d, dept, "ed_note", tb, "unrelated", author)
        tb2 = TB()
        d2 = d + dt.timedelta(days=R.randint(5, 10))
        header(tb2, R, P, d2, "מחלקה אורתופדית", "מכתב שחרור", "discharge")
        tb2.add("אבחנה: ")
        add_dx(tb2, "FRACTURE (MOTOR VEHICLE ACCIDENT)", "821.00", "unrelated")
        tb2.nl()
        tb2.add("ניתוח: קיבוע פנימי (ORIF). מהלך ללא סיבוכים.").nl()
        tb2.add("טיפול בשחרור: ")
        add_drug(tb2, R, "enoxaparin", "brand")
        tb2.add(" למשך 4 שבועות, ")
        add_drug(tb2, R, "oxycodone", "generic")
        tb2.add(" לפי הצורך. פיזיותרפיה.").nl()
        tb2.add(f"חתימה: {author}").nl()
        save_doc(P, d2, "מחלקה אורתופדית", "discharge_letter", tb2, "unrelated", author)
        return

    simple = {
        "sleeve": ("כירורגיה כללית - בריאטריה", "מכתב שחרור",
                   ["לאחר ניתוח שרוול לפרוסקופי. BMI לפני ניתוח 41. מהלך תקין.",
                    "Laparoscopic sleeve gastrectomy, uneventful course."],
                   ("MORBID OBESITY - S/P SLEEVE GASTRECTOMY", "278.01"), ["b12"]),
        "rygb": ("כירורגיה כללית - בריאטריה", "מכתב שחרור",
                 ["לאחר ניתוח מעקף קיבה Roux-en-Y. מהלך תקין. המלצה לתוספי ויטמינים לכל החיים."],
                 ("MORBID OBESITY - S/P GASTRIC BYPASS", "V45.86"), ["b12"]),
        "cataract": ("מרפאת עיניים", "סיכום ביקור",
                     ["לאחר ניתוח פאקו + IOL עין {side}. חדות ראיה 6/9. לחץ תוך עיני תקין.",
                      "S/P phaco + IOL {side} eye, VA 6/9, IOP normal."],
                     ("CATARACT", "366.9"), []),
        "knee": ("מחלקה אורתופדית", "מכתב שחרור",
                 ["לאחר החלפת מפרק ברך {side} (TKR). מהלך תקין. פיזיותרפיה."],
                 ("OSTEOARTHRITIS KNEE - S/P TKR", "715.36"), ["etoricoxib"]),
        "hip_fracture": ("מחלקה אורתופדית", "מכתב שחרור",
                         ["נפילה בבית, שבר צוואר ירך {side}. בוצעה החלפת מפרק חלקית. הומלץ טיפול לאוסטאופורוזיס."],
                         ("FRACTURE NECK OF FEMUR", "820.8"), ["enoxaparin"]),
        "cholecystectomy": ("כירורגיה כללית", "מכתב שחרור",
                            ["כולציסטיטיס חריפה, בוצעה כריתת כיס מרה לפרוסקופית. מהלך תקין."],
                            ("CHOLECYSTITIS - S/P CHOLECYSTECTOMY", "574.00"), []),
        "covid": ("מרפאת קורונה - קופה", "סיכום ביקור",
                  ["חיובי ל-COVID-19, מחלה קלה, ללא צורך בחמצן. בידוד ביתי."],
                  ("COVID-19", "U07.1"), []),
        "bcc": ("מרפאת עור", "סיכום ביקור",
                ["נגע פנינתי באף. ביופסיה: BCC. בוצעה כריתה בשוליים נקיים."],
                ("BASAL CELL CARCINOMA", "173.31"), []),
        "colonoscopy": ("מכון גסטרו", "דו\"ח קולונוסקופיה",
                        ["הכנה טובה. 2 פוליפים קטנים בסיגמה נכרתו. פתולוגיה: אדנומה טובולרית. חזרה בעוד 5 שנים."],
                        ("COLON POLYPS", "211.3"), []),
        "dental": ("מרפאת שיניים", "סיכום טיפול",
                   ["הושתלו 2 שתלים בלסת תחתונה. אנטיביוטיקה מונעת."],
                   ("DENTAL IMPLANT", "V45.89"), ["amoxicillin"]),
        "hernia": ("כירורגיה כללית", "מכתב שחרור",
                   ["תיקון בקע מפשעתי {side} עם רשת. מהלך תקין, שחרור ביום הניתוח."],
                   ("INGUINAL HERNIA - S/P REPAIR", "550.90"), []),
        "zoster": ("רופא/ת משפחה - קופת חולים (סימולציה)", "סיכום ביקור",
                   ["פריחה שלפוחיתית דרמטומלית בבית החזה {side}. הרפס זוסטר. מינון מותאם לתפקוד הכליות."],
                   ("HERPES ZOSTER", "053.9"), ["valacyclovir"]),
        "new_af": ("מחלקה קרדיולוגית", "מכתב שחרור",
                   ["דפיקות לב, באק\"ג פרפור פרוזדורים חדש, קצב מהיר. הוחל טיפול להאטת קצב ונוגד קרישה. CHA2DS2-VASc 4."],
                   ("ATRIAL FIBRILLATION", "427.31"), ["apixaban", "bisoprolol"]),
    }
    if t in simple:
        dept, title, texts, dxp, meds = simple[t]
        header(tb, R, P, d, dept, title, "other")
        tb.add("אבחנה: ")
        add_dx(tb, dxp[0], dxp[1], relevance)
        tb.nl()
        tb.add(R.choice(texts).format(side=e["side"])).nl()
        if t in ("knee", "hip_fracture") and R.random() < 0.6:
            dr = P.new_draw(d, ["hemoglobin", "creatinine"], "surgery", "hospital")
            tb.add("מעבדה לאחר ניתוח: ")
            add_lab_mention(tb, R, P, dr, "hemoglobin", "he")
            tb.add(", ")
            add_lab_mention(tb, R, P, dr, "creatinine", "he")
            tb.nl()
        if meds:
            tb.add("טיפול: ")
            for i, k in enumerate(meds):
                if i:
                    tb.add(", ")
                add_drug(tb, R, k, R.choice(["brand", "generic"]))
            tb.nl()
        tb.add(f"חתימה: {author}").nl()
        save_doc(P, d, dept, "clinic_note" if "מרפאת" in dept or "רופא" in dept else "discharge_letter",
                 tb, relevance, author)


# --------------------------------------------------------------------------- lab reports
def write_lab_report(P, draw):
    R = P.R
    tb = TB()
    d = draw["date"]
    vendor = draw["vendor"]
    if vendor == "hospital":
        tb.add(HOSPITAL).nl().add("מעבדה מרכזית - תוצאות בדיקות").nl()
        tb.add(f"שם: {P.first} {P.last}  ת.ז.: {P.fake_id}").nl()
        tb.add("תאריך לקיחה: ")
        tb.add(d.strftime("%d/%m/%Y"), "DATE", date=d.isoformat(), precision="day", role="specimen_date")
        tb.add(f" {R.randint(7, 11):02d}:{R.randint(0, 59):02d}").nl()
        tb.add(f"{'בדיקה':<24}{'ערך':<10}{'יחידות':<16}טווח תקין").nl()
        for test in draw["values"]:
            L = LABS[test]
            v = draw["values"][test]
            mid = f"r{len(tb.spans)}"
            gt = f"{test}@{d.isoformat()}"
            nm = R.choice(L["en"])
            tb.add(nm, "LAB_NAME", group=mid, test=test, gt_ref=gt)
            tb.add(" " * max(1, 24 - len(nm)))
            s = fmtv(v, L["dec"])
            tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=L["unit"], value_canonical=v, value_as_written=float(s))
            flag = " H" if v > L["ref"][1] else (" L" if v < L["ref"][0] else "")
            tb.add(flag + " " * max(1, 10 - len(s) - len(flag)))
            tb.add(L["unit"], "LAB_UNIT", group=mid, test=test, unit=L["unit"])
            tb.add(" " * max(1, 16 - len(L["unit"])))
            tb.add(f"{L['ref'][0]}-{L['ref'][1]}").nl()
            P.mentioned.add((draw["idx"], test))
        dept = "מעבדה מרכזית"
    elif vendor == "kupa":
        tb.add(KUPA_LAB).nl()
        tb.add(f"נבדק/ת: {P.first} {P.last}").nl()
        tb.add("נלקח: ")
        tb.add(d.strftime("%d.%m.%y"), "DATE", date=d.isoformat(), precision="day", role="specimen_date")
        tb.nl()
        for test in draw["values"]:
            L = LABS[test]
            v = draw["values"][test]
            unit, factor, dec = L["unit"], 1, L["dec"]
            if L["alt"] and test in ("creatinine", "urea", "hemoglobin", "albumin", "glucose") and R.random() < 0.6:
                unit, factor, dec = L["alt"][0]
            mid = f"k{len(tb.spans)}"
            gt = f"{test}@{d.isoformat()}"
            tb.add(R.choice(L["he"]), "LAB_NAME", group=mid, test=test, gt_ref=gt)
            tb.add(" ......... ")
            s = fmtv(v * factor, dec)
            tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=unit, value_canonical=v, value_as_written=float(s))
            tb.add(" ")
            tb.add(unit, "LAB_UNIT", group=mid, test=test, unit=unit)
            lo, hi = L["ref"][0] * factor, L["ref"][1] * factor
            tb.add(f"   [{fmtv(lo, dec)}-{fmtv(hi, dec)}]")
            tb.add("  ↑" if v > L["ref"][1] else ("  ↓" if v < L["ref"][0] else "")).nl()
            P.mentioned.add((draw["idx"], test))
        dept = "מעבדה קהילתית"
    else:
        tb.add(EXT_LAB).nl()
        tb.add(f"PATIENT: {P.pid} (fictional)").nl()
        tb.add("SPECIMEN DATE: ")
        tb.add(d.isoformat(), "DATE", date=d.isoformat(), precision="day", role="specimen_date")
        tb.nl()
        for test in draw["values"]:
            L = LABS[test]
            v = draw["values"][test]
            mid = f"x{len(tb.spans)}"
            gt = f"{test}@{d.isoformat()}"
            tb.add(R.choice(L["en"]).upper(), "LAB_NAME", group=mid, test=test, gt_ref=gt)
            tb.add(" | ")
            s = fmtv(v, L["dec"])
            tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=L["unit"], value_canonical=v, value_as_written=float(s))
            tb.add(" ")
            tb.add(L["unit"].lower(), "LAB_UNIT", group=mid, test=test, unit=L["unit"])
            tb.add(f" (ref {L['ref'][0]}-{L['ref'][1]})")
            tb.add(" HIGH" if v > L["ref"][1] else (" LOW" if v < L["ref"][0] else "")).nl()
            P.mentioned.add((draw["idx"], test))
        dept = "מעבדה חיצונית"
    save_doc(P, d, dept, "lab_report", tb, "renal" if "creatinine" in draw["values"] else "related")


# --------------------------------------------------------------------------- nephrology visits
COMPLAINTS = [
    "מרגיש/ה טוב, ללא תלונות מיוחדות.",
    "מתאר/ת עייפות וחולשה מזה מספר חודשים.",
    "מתלונן/ת על בצקות ברגליים בערבים.",
    "ירידה בתיאבון וקושי בשינה.",
    "גרד בעור לסירוגין.",
    "Feels well, no complaints.",
    "מתאר/ת השתנה מרובה בלילה.",
    "קוצר נשימה במאמץ בינוני, ללא כאבים בחזה.",
    "התכווצויות שרירים בלילה.",
]


def nephro_visit(P, vi, vdate, prev_vdate, draw, prev_draws, events_since, first):
    R = P.R
    tb = TB()
    author = R.choice(DOCTORS[:6])
    dept = "מרפאה נפרולוגית"
    header(tb, R, P, vdate, dept, "סיכום ביקור רפואי", "nephro")
    e_now = P.egfr_true(vdate)
    dial = e_now is None
    vals = draw["values"]

    # ---- diagnoses table
    tb.add("אבחנות:").nl()
    tb.add("קוד      | אבחנה").nl()
    dx_rows = []
    for (n, c) in ETIO[P.etio]["dx"]:
        dx_rows.append((n, c, "renal"))
    if dial:
        dx_rows.append(("END STAGE RENAL DISEASE", "585.6", "renal"))
    else:
        st = ckd_stage(e_now)
        code = {"3a": "585.3", "3b": "585.3", "4": "585.4", "5": "585.5", "2": "585.2"}[st]
        if R.random() < 0.3:
            code = "585.9"
        dx_rows.append(("CHRONIC KIDNEY DISEASE (CKD)", code, "renal"))
    for c in P.comorb:
        n, icd, _, rel = COMORB[c]
        dx_rows.append((n, icd, rel))
    for (n, icd, rel, since) in P.dx:
        if since <= vdate and (n, icd, rel) not in dx_rows:
            dx_rows.append((n, icd, rel))
    for e in P.events:
        if e["date"] <= vdate and e["type"] in ("mva", "sleeve", "rygb", "hip_fracture") and R.random() < 0.7:
            nm = {"mva": "S/P MOTOR VEHICLE ACCIDENT", "sleeve": "S/P SLEEVE GASTRECTOMY",
                  "rygb": "S/P GASTRIC BYPASS", "hip_fracture": "S/P HIP FRACTURE"}[e["type"]]
            dx_rows.append((nm, "V15.89", EVENT_INFO[e["type"]][1]))
    R.shuffle(dx_rows)
    for (n, c, rel) in dx_rows:
        tb.add(c, "ICD", icd=c)
        tb.add(" " * max(1, 9 - len(c)) + "| ")
        add_dx(tb, n, c, rel)
        tb.nl()
    tb.nl()

    # ---- medication list (state before this visit's changes)
    tb.add("תרופות קבועות:").nl()
    for k in sorted(P.meds):
        if P.has_med(k, vdate):
            brand, generic, dose, freq, ind = MEDS[k]
            tb.add("  ")
            tb.add(brand, "DRUG", drug=k)
            tb.add("   ")
            tb.add(dose, "DOSE", drug=k)
            tb.add(f"   {freq}").nl()
    tb.nl()
    sbp = R.randint(112, 168)
    tb.add("מדדים: לחץ דם ")
    tb.add(f"{sbp}/{R.randint(62, 92)}", "VITAL", vital="bp")
    tb.add(f", דופק {R.randint(58, 92)}, משקל {R.randint(52, 104)} ק\"ג").nl(2)

    # ---- discussion
    tb.add("דיון:").nl()
    tb.add(R.choice(["רקע: ", "ברקע: ", "רקע כולל "]))
    if P.etio == "transplant":
        tb.add(f"השתלת כליה מתורם {R.choice(['חי', 'מת'])} ב-{P.etio_onset} על רקע ")
        tb.add(R.choice(["נפרופתיה סוכרתית", "גלומרולונפריטיס", "ADPKD", "מחלה לא ידועה"]))
        tb.add(". ")
    else:
        add_dx(tb, P.etio_he, ETIO[P.etio]["dx"][0][1], "renal")
        tb.add(f" שאובחנה לפני כ-{max(1, vdate.year - P.etio_onset)} שנים. ")
    if P.comorb:
        tb.add("בנוסף ")
        names = R.sample(P.comorb, min(len(P.comorb), R.randint(1, 3)))
        for i, c in enumerate(names):
            if i:
                tb.add(", ")
            add_dx(tb, COMORB[c][0].lower(), COMORB[c][1], COMORB[c][3])
        tb.add(". ")
    hist = [e for e in P.events if e["date"] < vdate and (first or R.random() < 0.35)]
    if hist:
        tb.add(R.choice(["עבר: ", "ברקע גם ", "היסטוריה: "]))
        for i, e in enumerate(hist):
            if i:
                tb.add("; ")
            tb.add(event_history_line(P, e), "EVENT", event=e["type"], relevance=EVENT_INFO[e["type"]][1],
                   date=e["date"].isoformat(), precision="year")
        tb.add(". ")
    if dial:
        tb.add(f"בהמודיאליזה 3 פעמים בשבוע מאז {P.dialysis_start.strftime('%m/%Y')}. ")
    tb.nl(2)

    if first:
        tb.add(R.choice(["הופנה/תה למעקב נפרולוגי לאור ", "Referred for nephrology follow-up due to "]))
        tb.add(R.choice(["ירידה בתפקודי כליות.", "עליית קריאטינין.", "אלבומינוריה.", "rising creatinine."])).nl(2)
    else:
        tb.add("ביקור מעקב. ")
        for e in events_since:
            if e["type"] in ("pneumonia_aki", "urosepsis"):
                tb.add(f"מאז הביקור הקודם אושפז/ה ב{e['date'].strftime('%m/%Y')} בשל ")
                tb.add("דלקת ריאות" if e["type"] == "pneumonia_aki" else "אורוספסיס", "EVENT",
                       event=e["type"], relevance="renal", date=e["date"].isoformat(), precision="month")
                tb.add(" עם פגיעה כלייתית חריפה. ")
            elif e["type"] == "gout_nsaid":
                tb.add("בתקופה האחרונה התקף גאוט שטופל ב-")
                add_drug(tb, R, "naproxen", "generic", with_dose=False)
                tb.add(" עם עליית קריאטינין. ")
            elif e["type"] == "knee":
                tb.add(f"עבר/ה החלפת ברך {e['side']}; קיבל/ה ")
                add_drug(tb, R, "etoricoxib", "brand")
                tb.add(" לאחר הניתוח. ")
            elif e["type"] == "contrast_ct":
                tb.add("ביצע/ה CT עם חומר ניגוד עם עלייה קלה בקריאטינין. ")
            elif e["type"] == "new_af":
                tb.add("אובחן/ה עם פרפור פרוזדורים, הוחל ")
                add_drug(tb, R, "apixaban", "generic")
                tb.add(". ")
            elif R.random() < 0.5:
                tb.add(f"ברקע מאז הביקור הקודם: {EVENT_INFO[e['type']][0]}", "EVENT", event=e["type"],
                       relevance=EVENT_INFO[e["type"]][1], date=e["date"].isoformat(), precision="none")
                tb.add(". ")
        tb.nl(2)
    tb.add(R.choice(["כעת ", "Currently: ", ""]) + R.choice(COMPLAINTS)).nl(2)

    # ---- labs paragraph
    style = R.choice(["prose", "lines", "en"])
    lang = "en" if style == "en" else "he"
    dp, _ = date_phrase(R, draw["date"], vdate, prefix=False)
    tb.add(R.choice(["מעבדה אחרונה ", "בדיקות מ-", "Labs "]))
    tb.add(dp, "DATE", date=draw["date"].isoformat(), role="lab_date")
    tb.add(":" + ("\n" if style == "lines" else " "))
    order = ["hemoglobin", "creatinine", "egfr", "urea", "sodium", "potassium", "bicarbonate", "calcium",
             "phosphorus", "albumin", "pth", "hba1c", "glucose", "uacr", "ldl", "uric_acid", "ferritin", "tsat",
             "tacrolimus", "wbc", "platelets"]
    tests = [t for t in order if t in vals and (t in ("creatinine", "hemoglobin", "potassium") or R.random() < 0.75)]
    hist_tests = {"creatinine"} | set(R.sample(["hemoglobin", "uacr", "potassium", "egfr"], R.randint(0, 2)))
    for i, test in enumerate(tests):
        if i:
            tb.add("\n" if style == "lines" else R.choice([", ", ", ", " ,", "; "]))
        add_lab_mention(tb, R, P, draw, test, lang, allow_alt=(R.random() < 0.3))
        if test in hist_tests:
            prevs = [pd for pd in prev_draws if test in pd["values"]][-R.randint(1, 3):]
            prevs = list(reversed(prevs))
            if prevs:
                tb.add(" (")
                tb.add(R.choice(["היה ", "קודם ", "was ", ""]))
                for j, pd in enumerate(prevs):
                    if j:
                        tb.add(", ")
                    # value then date, or date then value
                    txt, prec = date_phrase(R, pd["date"], vdate, prev_vdate)
                    if R.random() < 0.5:
                        v = pd["values"][test]
                        gt = f"{test}@{pd['date'].isoformat()}"
                        mid = f"h{len(tb.spans)}"
                        s = fmtv(v, LABS[test]["dec"])
                        tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=LABS[test]["unit"],
                               value_canonical=v, value_as_written=float(s), historical=True)
                        tb.add(" ")
                        tb.add(txt, "DATE", group=mid, date=pd["date"].isoformat(), precision=prec, role="historical_lab_date")
                    else:
                        mid = f"h{len(tb.spans)}"
                        tb.add(txt, "DATE", group=mid, date=pd["date"].isoformat(), precision=prec, role="historical_lab_date")
                        tb.add(R.choice([" היה ", " ", ": "]))
                        v = pd["values"][test]
                        gt = f"{test}@{pd['date'].isoformat()}"
                        s = fmtv(v, LABS[test]["dec"])
                        tb.add(s, "LAB_VALUE", group=mid, test=test, gt_ref=gt, unit=LABS[test]["unit"],
                               value_canonical=v, value_as_written=float(s), historical=True)
                    P.mentioned.add((pd["idx"], test))
                tb.add(")")
    tb.add("." if style != "lines" else "").nl(2)

    # ---- summary + changes
    changes = []
    if not dial:
        st = ckd_stage(e_now)
        ua = vals.get("uacr", P.uacr0)
        tb.add("לסיכום, ")
        tb.add(R.choice([f"CKD שלב {st}", f"ckd-{st}-{alb_stage(ua).lower()}", f"מחלת כליות כרונית שלב {st} {alb_stage(ua)}"]),
               "CKD_STAGE", stage=st, albuminuria=alb_stage(ua))
        tb.add(" על רקע ")
        tb.add(P.etio_he)
        if prev_draws:
            pc = [pd for pd in prev_draws if "creatinine" in pd["values"]]
            if pc:
                ratio = vals["creatinine"] / pc[-1]["values"]["creatinine"]
                tb.add(". " + ("יציבות בתפקודי הכליות" if 0.9 < ratio < 1.1 else ("מגמת החמרה" if ratio >= 1.1 else "שיפור לעומת קודם")))
        tb.add(".").nl(2)
        # rules that change medications
        k = vals.get("potassium", 4.5)
        if e_now < 30 and P.stop_med("metformin", vdate, "eGFR<30"):
            changes.append(("stop", "metformin", "בשל ירידה בתפקודי הכליות"))
        if e_now >= 20 and P.etio in ("diabetic", "hypertensive", "iga", "cardiorenal") and vdate.year >= 2021 \
                and not P.has_med("dapagliflozin", vdate) and not P.has_med("empagliflozin", vdate) and R.random() < 0.6:
            key = "empagliflozin" if P.diabetic else "dapagliflozin"
            if P.start_med(key, vdate, "CKD"):
                changes.append(("start", key, "להאטת התקדמות המחלה"))
        if vals.get("hemoglobin", 12) < 10 and not P.has_med("darbepoetin", vdate):
            if P.start_med("darbepoetin", vdate, "Hb<10"):
                changes.append(("start", "darbepoetin", "אנמיה של מחלת כליות"))
        if vals.get("bicarbonate", 24) < 20 and P.start_med("nahco3", vdate, "HCO3<20"):
            changes.append(("start", "nahco3", "חמצת מטבולית"))
        if vals.get("phosphorus", 4) > 5.2 and P.start_med("sevelamer", vdate, "P>5.2"):
            changes.append(("start", "sevelamer", "היפרפוספטמיה"))
        if vals.get("pth", 50) > 250 and P.start_med("alfacalcidol", vdate, "PTH>250"):
            changes.append(("start", "alfacalcidol", "היפרפראתירואידיזם שניוני"))
        if k > 5.6 and P.start_med("patiromer", vdate, "K>5.6"):
            changes.append(("start", "patiromer", "היפרקלמיה"))
    else:
        tb.add("לסיכום, מטופל/ת בהמודיאליזה, יציב/ה.").nl(2)

    # ---- recommendations
    tb.add("המלצות:").nl()
    recs = []
    for (a, key, why) in changes:
        recs.append(("start" if a == "start" else "stop", key, why))
    for kind, key, why in recs:
        tb.add("** ")
        tb.add("להתחיל " if kind == "start" else "להפסיק ")
        add_drug(tb, R, key, R.choice(["brand", "generic"]), with_dose=(kind == "start"))
        tb.add(f" - {why}").nl()
    for e in events_since:
        for key in e.get("restart_after", []):
            tb.add("** לחדש ")
            add_drug(tb, R, key, "generic", with_dose=False)
            tb.add(" שהופסק באשפוז").nl()
    pool = ["** יש להימנע מטיפול ב-NSAIDs", "** מעבדה לפני הביקור הבא: תפקודי כליות, אלקטרוליטים, ספירה",
            "** ייעוץ דיאטנית מומחית לאי ספיקת כליות", "** אולטרסאונד כליות", "** איזון לחץ דם, יעד מתחת ל-130/80",
            "** ביקור חוזר בעוד 3 חודשים"]
    if not dial and e_now < 20:
        pool.append("** הדרכה לטיפול חליפי כליות (דיאליזה / השתלה)")
    if vals.get("potassium", 4) > 5.2:
        pool.append("** דיאטה דלת אשלגן")
    for r in R.sample(pool, R.randint(2, 4)):
        tb.add(r).nl()
    tb.nl().add(f"נרשם ע\"י: {author}, {dept}").nl()
    save_doc(P, vdate, dept, "nephrology_visit", tb, "renal", author)


def kidney_us(P, d):
    R = P.R
    tb = TB()
    header(tb, R, P, d, "מכון דימות", "פענוח אולטרסאונד כליות", "imaging")
    if P.etio == "adpkd":
        txt = f"שתי הכליות מוגדלות (ימין {R.uniform(15, 21):.1f} ס\"מ, שמאל {R.uniform(15, 22):.1f} ס\"מ) עם ציסטות מרובות בגדלים שונים."
    elif P.etio == "obstructive":
        txt = f"הידרונפרוזיס דו-צדדי קל. ערמונית מוגדלת, נפח {R.randint(60, 120)} סמ\"ק. שארית שתן {R.randint(80, 300)} סמ\"ק."
    elif P.etio == "transplant":
        txt = "שתל כליה בפוסה איליאקית ימין, ללא הרחבת מערכת מאספת. RI 0.7."
    else:
        txt = (f"כליה ימין {R.uniform(8.6, 10.8):.1f} ס\"מ, כליה שמאל {R.uniform(8.6, 11):.1f} ס\"מ. "
               + R.choice(["אקוגניות מוגברת, קליפה דקה.", "ללא הידרונפרוזיס. ציסטה פשוטה בקוטב עליון.", "ללא ממצא מוקדי."]))
    tb.add("ממצאים: " + txt).nl()
    tb.add("סיכום: " + R.choice(["ממצאים מתאימים למחלת כליות כרונית.", "ללא שינוי משמעותי לעומת קודם.", "ראו לעיל."])).nl()
    save_doc(P, d, "מכון דימות", "imaging_report", tb, "renal")


# --------------------------------------------------------------------------- build a patient
def build_patient(idx, seed):
    R = random.Random(seed * 1000 + idx)
    P = Patient(idx, R)
    E = ETIO[P.etio]
    # comorbidities
    cands = [c for c in COMORB if not (c == "bph" and P.female)]
    if P.etio in ("hypertensive",):
        cands.remove("htn")
    if P.diabetic:
        cands.remove("dm2")
    P.comorb = R.sample(cands, R.randint(2, 6))
    if "htn" not in P.comorb and P.etio not in ("hypertensive",) and R.random() < 0.7:
        P.comorb.append("htn")
    if P.diabetic:
        P.comorb.append("dm2")
    pre = P.fu_start - dt.timedelta(days=R.randint(200, 3000))
    for k in E["meds"]:
        P.start_med(k, pre if k not in ("rituximab", "avacopan", "budesonide") else P.fu_start, "baseline")
    for c in P.comorb:
        for k in COMORB[c][2]:
            P.start_med(k, pre - dt.timedelta(days=R.randint(0, 2000)), "baseline")
    plan_events(P)
    # visits
    d = P.fu_start
    while d <= END:
        P.visits.append(d)
        d = d + dt.timedelta(days=R.randint(65, 185))
    cap = R.randint(3, 10)
    if len(P.visits) > cap:
        P.visits = P.visits[:1] + sorted(R.sample(P.visits[1:-1], cap - 2)) + P.visits[-1:]
    if P.visits[-1] < D(2026, 7, 1):
        P.visits.append(rdate(R, D(2026, 8, 1), D(2026, 11, 25)))
    # dialysis start
    for v in P.visits:
        e = P.egfr_true(v)
        if e is not None and e < 11:
            P.dialysis_start = v + dt.timedelta(days=R.randint(14, 45))
            if P.dialysis_start > END - dt.timedelta(days=20):
                P.dialysis_start = None
                break
            P.events.append(dict(type="dialysis_start", date=P.dialysis_start))
            break
    P.events.sort(key=lambda e: e["date"])

    # chronological walk
    items = [("event", e["date"], e) for e in P.events if e["type"] != "dialysis_start"]
    items += [("visit", v, i) for i, v in enumerate(P.visits)]
    items.sort(key=lambda x: (x[1], 0 if x[0] == "event" else 1))
    prev_v = None
    last_event_check = D(1900, 1, 1)
    for kind, d, obj in items:
        if kind == "event":
            write_event_docs(P, obj)
            continue
        vi = obj
        ddate = d - dt.timedelta(days=R.randint(3, 21))
        tests = ["creatinine", "egfr", "urea", "sodium", "potassium", "hemoglobin"]
        for t in ["bicarbonate", "calcium", "phosphorus", "albumin", "pth", "uacr", "uric_acid", "ldl",
                  "ferritin", "tsat", "wbc", "platelets"]:
            if R.random() < 0.55:
                tests.append(t)
        if P.diabetic:
            tests += ["hba1c", "glucose"]
        if P.etio == "transplant":
            tests.append("tacrolimus")
        vendor = R.choices(["hospital", "kupa", "external"], weights=[5, 4, 1])[0]
        draw = P.new_draw(ddate, tests, "routine", vendor)
        if R.random() < 0.65:
            write_lab_report(P, draw)
        prev_draws = [x for x in P.draws if x["date"] < ddate and "creatinine" in x["values"]]
        since = [e for e in P.events if (prev_v or D(1900, 1, 1)) < e["date"] <= d and e["date"] >= P.fu_start]
        nephro_visit(P, vi, d, prev_v, draw, prev_draws, since, first=(vi == 0))
        if R.random() < 0.25 or vi == 0:
            kidney_us(P, d + dt.timedelta(days=R.randint(7, 40)))
        # extra community draw between visits
        if R.random() < 0.4:
            cd = d + dt.timedelta(days=R.randint(25, 60))
            if cd < END:
                cdraw = P.new_draw(cd, ["creatinine", "potassium", "hemoglobin", "glucose"], "routine", "kupa")
                write_lab_report(P, cdraw)
        prev_v = d
    for e in P.events:
        e.setdefault("relevance", EVENT_INFO[e["type"]][1])
        e.setdefault("title_he", EVENT_INFO[e["type"]][0])
    return P


def ground_truth(P):
    labs = []
    for dr in P.draws:
        for t, v in dr["values"].items():
            if (dr["idx"], t) in P.mentioned:
                labs.append(dict(test=t, date=dr["date"].isoformat(), value=v, unit=LABS[t]["unit"],
                                 vendor=dr["vendor"], context=dr["ctx"]))
    labs.sort(key=lambda x: (x["date"], x["test"]))
    meds = []
    for k, m in sorted(P.meds.items()):
        brand, generic, dose, freq, ind = MEDS[k]
        meds.append(dict(key=k, brand=brand, generic=generic, dose=dose, frequency=freq, indication=ind,
                         start=m["start"].isoformat(), stop=m["stop"].isoformat() if m["stop"] else None,
                         active_at_end=m["stop"] is None, nsaid=k in NSAIDS))
    dx = [dict(name=n, icd=c, relevance="renal") for (n, c) in ETIO[P.etio]["dx"]]
    dx += [dict(name=COMORB[c][0], icd=COMORB[c][1], relevance=COMORB[c][3]) for c in P.comorb]
    dx += [dict(name=n, icd=i, relevance=r, since=s.isoformat()) for (n, i, r, s) in P.dx]
    last = P.visits[-1]
    e_last = P.egfr_true(last)
    return dict(
        primary_renal_diagnosis=dict(key=P.etio, he=P.etio_he, onset_year=P.etio_onset),
        ckd_stage_at_last_visit=ckd_stage(e_last, dialysis=e_last is None),
        dialysis_start=P.dialysis_start.isoformat() if P.dialysis_start else None,
        diagnoses=dx,
        medications=meds,
        medication_changes=P.med_log,
        events=[dict(type=e["type"], date=e["date"].isoformat(), title_he=e["title_he"],
                     relevance=e["relevance"], documented_in_emr=e["date"] >= EMR_START) for e in P.events],
        labs=labs,
        nephrology_visits=[v.isoformat() for v in P.visits],
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="patients")
    ap.add_argument("--variety", action="store_true", help="more phrasings, typos, separators, date formats")
    ap.add_argument("--holdout", action="store_true", help="(with --variety) add phrasings used ONLY in the test set")
    a = ap.parse_args()
    apply_variety(a.variety, a.variety and a.holdout)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(1, a.n + 1):
        P = build_patient(i, a.seed)
        P.docs.sort(key=lambda d: d["date"])
        pdir = out / P.pid
        (pdir / "documents").mkdir(parents=True, exist_ok=True)
        for doc in P.docs:
            fn = f"{doc['date']}_{doc['doc_type']}_{doc['doc_id']}.txt"
            (pdir / "documents" / fn).write_text(doc["text"], encoding="utf-8")
        gt = ground_truth(P)
        data = dict(
            synthetic=True,
            notice="FICTIONAL DATA - generated for software testing only. Not medical information.",
            patient=dict(pid=P.pid, first_name=P.first, last_name=P.last, fake_id=P.fake_id,
                         sex="F" if P.female else "M", birth_date=P.birth.isoformat(), city=P.city),
            documents=P.docs,
            ground_truth=gt,
        )
        (pdir / "patient.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        rows.append(dict(pid=P.pid, sex="F" if P.female else "M", age=P.age_at(END), etiology=P.etio,
                         ckd_stage=gt["ckd_stage_at_last_visit"], n_docs=len(P.docs), n_labs=len(gt["labs"]),
                         n_visits=len(P.visits), events=";".join(e["type"] for e in P.events)))
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} patients to {out}")


if __name__ == "__main__":
    main()
