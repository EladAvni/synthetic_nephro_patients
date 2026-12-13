"""Diagnoses, medication table (with administration dates), vitals table."""
import datetime as dt

from lf_common import G, D, INFUSIONS, WARNINGS, add_date


def dx_rows_for(P, R, vdate, e_now, dial):
    rows = [(n, c, "renal") for (n, c) in G.ETIO[P.etio]["dx"]]
    if dial:
        rows.append(("END STAGE RENAL DISEASE", "585.6", "renal"))
    else:
        code = {"2": "585.2", "3a": "585.3", "3b": "585.3", "4": "585.4", "5": "585.5"}[G.ckd_stage(e_now)]
        rows.append(("CHRONIC KIDNEY DISEASE (CKD)", "585.9" if R.random() < 0.3 else code, "renal"))
    for c in P.comorb:
        n, icd, _, rel = G.COMORB[c]
        rows.append((n, icd, rel))
    for (n, icd, rel, since) in P.dx:
        if since <= vdate and (n, icd, rel) not in rows:
            rows.append((n, icd, rel))
    R.shuffle(rows)
    return rows


def dx_table(tb, P, R, vdate, e_now, dial):
    tb.add("אבחנות:").nl()
    tb.add("קוד      | אבחנה").nl()
    for (n, c, rel) in dx_rows_for(P, R, vdate, e_now, dial):
        tb.add(c, "ICD", icd=c)
        tb.add(" " * max(1, 9 - len(c)) + "| ")
        G.add_dx(tb, n, c, rel)
        tb.nl()
    tb.nl()


def admin_dates(P, lf, key, vdate):
    """Administration dates (last 4 up to vdate) of an infusion-type drug."""
    if key == "rituximab":
        s = P.meds[key]["start"]
        ds = []
        for k in range(12):
            ds += [s + dt.timedelta(days=183 * k), s + dt.timedelta(days=183 * k + 14)]
    elif key == "darbepoetin":
        s, stop = P.meds[key]["start"], P.meds[key]["stop"]
        ds = [s + dt.timedelta(days=14 * k) for k in range(40)]
        ds = [d for d in ds if stop is None or d < stop]
    else:
        ds = list(lf.admin.get(key, []))
    return sorted(d for d in ds if d <= vdate)[-4:]


def med_table(tb, P, lf, R, vdate):
    tb.add("תרופות ומתן תרופות:").nl()
    tb.add("  תרופה | מינון | תדירות | תאריכי מתן").nl()
    keys = [k for k in sorted(P.meds) if P.has_med(k, vdate)]
    for k in INFUSIONS:
        ads = admin_dates(P, lf, k, vdate) if k in P.meds else []
        if k not in keys and ads and (vdate - ads[-1]).days < 330:
            keys.append(k)
    for k in keys:
        brand, _, _, freq, _ = G.MEDS[k]
        dose = lf.dose_at(k, vdate)
        tb.add("  ")
        tb.add(brand, "DRUG", drug=k)
        tb.add("   ")
        roll = R.random()
        if roll < 0.12:
            tb.add("mg" if "mg" in dose else "")          # partial dose: unit only
        elif roll >= 0.2:
            tb.add(dose, "DOSE", drug=k, asof=vdate.isoformat())    # (0.12-0.2: blank)
        tb.add(f"   {freq}")
        ads = admin_dates(P, lf, k, vdate) if k in INFUSIONS else []
        if ads:
            R.shuffle(ads)
            pad = R.choice(["nopad", "pad"])
            tb.add("   ")
            for i, d in enumerate(ads):
                if i:
                    tb.add(R.choice([", ", " "]))
                txt = f"{d.day}.{d.month}.{d:%y}" if pad == "nopad" else d.strftime("%d.%m.%y")
                tb.add(txt, "DOSE_EVENT", drug=k, kind="administration", date=d.isoformat(), precision="day",
                       dose=None if k == "rituximab" else dose, gt_ref=f"dose:{k}@{d.isoformat()}")
        tb.nl()
        if k in WARNINGS and R.random() < 0.8:
            tb.add("      !! " + R.choice(WARNINGS[k])).nl()
    tb.nl()


def vitals_table(tb, R, vdate):
    tb.add("הוראות ומדדים").nl()
    tb.add("תאריך ושעה        | קטגוריה       | ערך").nl()
    t0 = f"{R.randint(8, 15):02d}:{R.randint(0, 59):02d}"
    rows = [(vdate, t0, "לחץ דם", f"{R.randint(110, 168)}/{R.randint(62, 92)}", "bp"),
            (vdate, t0, "דופק", f"{R.randint(56, 94)}", "pulse"),
            (vdate, t0, "משקל", f"{R.randint(52, 104)}", "weight")]
    if R.random() < 0.6:
        rows.append((vdate, t0, "סטורציה", f"{R.randint(93, 99)}%", "spo2"))
    for _ in range(R.randint(0, 2)):
        rows.append((vdate - dt.timedelta(days=R.randint(2, 20)), f"{R.randint(7, 21):02d}:{R.randint(0, 59):02d}",
                     "לחץ דם (בית)", f"{R.randint(110, 170)}/{R.randint(60, 95)}", "bp_home"))
    for (d, t, cat, val, kind) in rows:
        add_date(tb, d.strftime("%d/%m/%Y"), d, "day", "vitals_datetime")
        tb.add(f" {t} | {cat:<13} | ")
        tb.add(val, "VITAL", vital=kind)
        tb.nl()
    tb.nl()
