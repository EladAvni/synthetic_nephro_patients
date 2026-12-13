"""Assembles one long-form letter (all ten features) and saves it as a document of the patient."""
from lf_common import G, D, LADDERS, ROMAN
from lf_content import (NEG_POOL, ORDER_POOL, QUAL_POOL, QUAL_TEST, build_background, neg_span, qual_span,
                        ratio_span, titer_span, write_background)
from lf_layout import paginate
from lf_llm import mark_region
from lf_narrative import labs_with_comparisons, narrative
from lf_tables import dx_table, med_table, vitals_table


def stage_code(R, st, ua):
    a = G.alb_stage(ua)
    return R.choice([f"CKD שלב {st}", f"ckd-{ROMAN.get(st, st)}-{a.lower()}", f"מחלת כליות כרונית שלב {st} {a}"])


def med_changes(P, vdate, vals, e_now, R):
    """Same rules as the standard visit note; mutates P's medication state."""
    ch, k = [], vals.get("potassium", 4.5)
    if e_now < 30 and P.stop_med("metformin", vdate, "eGFR<30"):
        ch.append(("stop", "metformin", "בשל ירידה בתפקודי הכליות"))
    if e_now >= 20 and P.etio in ("diabetic", "hypertensive", "iga", "cardiorenal") and vdate.year >= 2021 \
            and not P.has_med("dapagliflozin", vdate) and not P.has_med("empagliflozin", vdate) and R.random() < 0.6:
        key = "empagliflozin" if P.diabetic else "dapagliflozin"
        if P.start_med(key, vdate, "CKD"):
            ch.append(("start", key, "להאטת התקדמות המחלה"))
    rules = [("darbepoetin", vals.get("hemoglobin", 12) < 10, "Hb<10", "אנמיה של מחלת כליות"),
             ("nahco3", vals.get("bicarbonate", 24) < 20, "HCO3<20", "חמצת מטבולית"),
             ("sevelamer", vals.get("phosphorus", 4) > 5.2, "P>5.2", "היפרפוספטמיה"),
             ("alfacalcidol", vals.get("pth", 50) > 250, "PTH>250", "היפרפראתירואידיזם שניוני"),
             ("patiromer", k > 5.6, "K>5.6", "היפרקלמיה")]
    for key, cond, why, text in rules:
        if cond and P.start_med(key, vdate, why):
            ch.append(("start", key, text))
    return ch


def dose_changes_for(P, lf, vdate, R, skip):
    out = []
    for k, ladder in LADDERS.items():
        if P.has_med(k, vdate) and k not in skip and R.random() < 0.22:
            cur = lf.dose_at(k, vdate)
            i = ladder.index(cur) if cur in ladder else 1
            j = i + (-1 if k == "prednisone" else R.choice([-1, 1]))
            if 0 <= j < len(ladder):
                out.append((k, cur, ladder[j]))
    return out


def extra_findings(tb, R, vdate, used_tests):
    pool = [c for c in QUAL_POOL if QUAL_TEST.get(c) not in used_tests]
    items = [("q", c) for c in R.sample(pool, min(len(pool), R.randint(1, 3)))]
    items += [("n", c) for c in R.sample(list(NEG_POOL), R.randint(2, 3))]
    R.shuffle(items)
    tb.add(R.choice(["בנוסף: ", "ממצאים נוספים: ", "Also: "]))
    for i, (kind, c) in enumerate(items):
        if i:
            tb.add(R.choice(["; ", ", ", ". "]))
        (qual_span if kind == "q" else neg_span)(tb, R, c, vdate)
    tb.add(".").nl(2)


def serology(tb, lf, R, vdate, draw):
    parts = [(an, sorted([x for x in ser if x[0] <= vdate], reverse=True)[:2]) for an, ser in lf.sero.items()]
    parts = [p for p in parts if p[1]]
    if parts:
        n0 = tb.n
        tb.add("סרולוגיה: ")
        for i, (an, ser) in enumerate(parts):
            if i:
                tb.add("; ")
            tb.add(f"{an} {ser[0][2]} ")
            titer_span(tb, an, ser[0][1], ser[0][0], vdate, R)
            for x in ser[1:]:
                tb.add(", ")
                titer_span(tb, an, x[1], x[0], vdate, R)
        tb.add(".")
        mark_region(tb, "serology", n0, r"סרולוגיה: ")
        tb.nl()
    if "uacr" in draw["values"]:
        ratio_span(tb, R, draw, draw["values"]["uacr"])
        tb.nl()
    tb.nl()


def recommendations(tb, P, lf, R, vdate, changes, dchanges, events_since):
    tb.add("המלצות:").nl()
    for (kind, key, why) in changes:
        tb.add("** " + ("להתחיל " if kind == "start" else "להפסיק "))
        G.add_drug(tb, R, key, R.choice(["brand", "generic"]), with_dose=(kind == "start"))
        tb.add(f" - {why}").nl()
    for (k, old, new) in dchanges:
        up = LADDERS[k].index(new) > LADDERS[k].index(old)
        tb.add("** " + ("להעלות " if up else "להפחית "))
        tb.add(G.MEDS[k][1], "DRUG", drug=k)
        tb.add(" ל-")
        tb.add(new, "DOSE_EVENT", drug=k, kind="dose_change", date=vdate.isoformat(), dose=new, from_dose=old,
               precision="day", gt_ref=f"dosechg:{k}@{vdate.isoformat()}")
        tb.nl()
        lf.dose_sched.setdefault(k, [(D(1900, 1, 1), G.MEDS[k][2] if G.MEDS[k][2] in LADDERS[k] else LADDERS[k][1])])
        lf.dose_sched[k].append((vdate, new))
    for e in events_since:
        for key in e.get("restart_after", []):
            tb.add("** לחדש ")
            G.add_drug(tb, R, key, "generic", with_dose=False)
            tb.add(" שהופסק באשפוז").nl()
    tb.add("** " + R.choice(["יש להימנע מטיפול ב-NSAIDs", "איזון לחץ דם, יעד מתחת ל-130/80",
                              "ייעוץ דיאטנית מומחית לאי ספיקת כליות"])).nl()
    seen, picks = set(), []
    for p in R.sample(ORDER_POOL, R.randint(4, 8)):
        if p[1] not in seen:
            seen.add(p[1])
            picks.append(p)
    tb.add("** " + R.choice(["מעבדה לפני הביקור הבא: ", "labs before next visit: ", "בדיקות לפני ביקור הבא: "]))
    for i, (nm, test) in enumerate(picks):
        if i:
            tb.add(", ")
        tb.add(nm, "ORDERED_TEST", test=test, gt_ref=f"order:{test}@{vdate.isoformat()}", date=vdate.isoformat())
    tb.nl()
    tb.add(f"** ביקור חוזר בעוד {R.choice([2, 3, 3, 4, 6])} חודשים").nl(2)


def lf_visit(P, lf, vi, vdate, prev_vdate, draw, prev_draws, events_since, first):
    R = P.R
    tb = G.TB()
    tb.regions = []
    author, dept = R.choice(G.DOCTORS[:6]), "מרפאה נפרולוגית"
    e_now = P.egfr_true(vdate)
    dial = e_now is None
    vals = draw["values"]

    units, fresh = build_background(P, lf, R, vdate)
    tb.add("[תקציר]").nl()
    stale = write_background(tb, lf, vdate, units, "_b1", fresh)
    tb.nl().add("[סוף תקציר]").nl(2)
    dx_table(tb, P, R, vdate, e_now, dial)
    med_table(tb, P, lf, R, vdate)
    vitals_table(tb, R, vdate)

    tb.add("דיון:").nl()
    if first:
        tb.add(R.choice(["הופנה/תה למעקב נפרולוגי לאור ", "Referred for nephrology follow-up due to "]))
        tb.add(R.choice(["ירידה בתפקודי כליות.", "עליית קריאטינין.", "אלבומינוריה.", "rising creatinine."])).nl(2)
    else:
        if R.random() < 0.5:      # the same background a second time, as in a real copy-forwarded letter
            tb.add("רקע (כמצוין בתקציר): ")
            stale += write_background(tb, lf, vdate, units, "_b2", set())
            tb.nl(2)
        tb.add("ביקור מעקב. ")
        for e in events_since:
            if e["type"] in ("pneumonia_aki", "urosepsis"):
                tb.add(f"מאז הביקור הקודם אושפז/ה ב{e['date'].strftime('%m/%Y')} בשל ")
                tb.add("דלקת ריאות" if e["type"] == "pneumonia_aki" else "אורוספסיס", "EVENT", event=e["type"],
                       relevance="renal", date=e["date"].isoformat(), precision="month")
                tb.add(" עם פגיעה כלייתית חריפה. ")
        tb.nl(2)
    tb.add(R.choice(["כעת ", "Currently: ", ""]) + R.choice(G.COMPLAINTS)).nl(2)
    if dial:
        tb.add(f"בהמודיאליזה 3 פעמים בשבוע מאז {P.dialysis_start.strftime('%m/%Y')}.").nl(2)
    n0 = tb.n
    narrative(tb, P, lf, R, vdate, draw)
    mark_region(tb, "course", n0, r"מהלך: ")
    n0 = tb.n
    used = labs_with_comparisons(tb, P, lf, R, vdate, draw, prev_draws)
    mark_region(tb, "labs", n0)
    n0 = tb.n
    extra_findings(tb, R, vdate, used)
    mark_region(tb, "findings", n0, r"(?:בנוסף: |ממצאים נוספים: |Also: )")
    serology(tb, lf, R, vdate, draw)

    changes = []
    if dial:
        tb.add("לסיכום, מטופל/ת בהמודיאליזה, יציב/ה.").nl(2)
    else:
        st, ua = G.ckd_stage(e_now), vals.get("uacr", P.uacr0)
        tb.add("לסיכום, ")
        tb.add(stage_code(R, st, ua), "CKD_STAGE", stage=st, albuminuria=G.alb_stage(ua))
        tb.add(f" על רקע {P.etio_he}. " + R.choice(["המשך ace i", "ללא שינוי בטיפול ב-ace i",
                                                    "המשך מעקב ב-Hb ובאלקטרוליטים"]) + ".").nl(2)
        changes = med_changes(P, vdate, vals, e_now, R)
    dch = dose_changes_for(P, lf, vdate, R, {c[1] for c in changes})
    recommendations(tb, P, lf, R, vdate, changes, dch, events_since)
    tb.add(f"נרשם ע\"י: {author}, {dept}")
    lf.units = units
    llm = None
    if lf.rewrite is not None:
        tb, llm = lf.rewrite(P.pid, vdate, tb)
    return save_letter(P, R, tb, vdate, dept, author, stale, llm)


def save_letter(P, R, tb, vdate, dept, author, stale, llm=None):
    text, spans, npages = paginate(R, P, tb, vdate, dept)
    for s in spans:
        assert text[s["start"]:s["end"]] == s["text"], (s, text[s["start"]:s["end"]])
    doc = dict(doc_id=P.doc_id(), date=vdate.isoformat(), department=dept, doc_type="nephrology_visit",
               relevance="renal", author=author, layout="longform", pages=npages,
               n_stale_doses=sum(1 for x in stale if x), text=text, spans=spans)
    if llm:
        doc["llm"] = llm
    P.docs.append(doc)
    return doc
