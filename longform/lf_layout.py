"""Print layout: wrap long paragraphs, split into pages, repeat the header strip, add page footers."""
import bisect

from lf_common import G


def wrap_body(body, spans, width):
    """Replace spaces by newlines in over-long lines, never inside a span (length is preserved)."""
    n = len(body)
    inside = bytearray(n + 1)
    for s in spans:
        inside[s["start"]:s["end"]] = b"\x01" * (s["end"] - s["start"])
    chars = list(body)
    a = 0
    while a < n:
        b = body.find("\n", a)
        b = n if b < 0 else b
        cur = a
        while b - cur > width:
            order = list(range(cur + width, cur + width // 2, -1)) + list(range(cur + width + 1, b))
            p = next((q for q in order if chars[q] == " " and not inside[q]), -1)
            if p < 0:
                break
            chars[p] = "\n"
            cur = p + 1
        a = b + 1
    return "".join(chars)


def paginate(R, P, tb, vdate, dept, width=96):
    """Returns (final text, spans with `page`, number of pages). Page breaks fall at any line, i.e. also
    mid-paragraph and mid-table."""
    spans = [dict(s) for s in tb.spans]
    lines = wrap_body(tb.text(), spans, width).split("\n")
    old_starts, pos = [], 0
    for ln in lines:
        old_starts.append(pos)
        pos += len(ln) + 1
    per = R.randint(26, 36)
    chunks = [lines[i:i + per] for i in range(0, len(lines), per)]
    npages = len(chunks)
    english = R.random() < 0.4
    P.visit_no += R.randint(1000, 90000)
    head = [G.HOSPITAL, f"שם יחידה: {dept}",
            f"שם: {P.first} {P.last} | ת.ז.: {P.fake_id} (פיקטיבי) | גיל: {P.age_at(vdate)} | מין: "
            f"{'נקבה' if P.female else 'זכר'}"]
    date_text = vdate.strftime("%d/%m/%Y")
    tail = f" שעה: {R.randint(8, 16):02d}:{R.randint(0, 59):02d} | מספר ביקור: {P.visit_no}"
    out, new_starts, strip_spans, bounds, cursor = [], [], [], [], 0
    for pi, chunk in enumerate(chunks):
        strip = "\n".join(head) + "\nתאריך: "
        d0 = cursor + len(strip)
        strip_spans.append(dict(start=d0, end=d0 + len(date_text), label="DATE", text=date_text,
                                date=vdate.isoformat(), precision="day", role="document_date",
                                repeated_header=pi > 0, page=pi + 1))
        strip += date_text + tail + "\n" + "-" * 60 + "\n"
        out.append(strip)
        cursor += len(strip)
        for ln in chunk:
            new_starts.append(cursor)
            out.append(ln + "\n")
            cursor += len(ln) + 1
        footer = f"— Page {pi + 1} of {npages} —" if english else f"— עמוד {pi + 1} מתוך {npages} —"
        last = pi == npages - 1
        out.append(footer + ("" if last else "\n\f"))
        cursor += len(footer) + (0 if last else 2)
        bounds.append(cursor)
    for s in spans:
        i = bisect.bisect_right(old_starts, s["start"]) - 1
        delta = new_starts[i] - old_starts[i]
        s["start"] += delta
        s["end"] += delta
        s["page"] = next(k + 1 for k, b in enumerate(bounds) if s["start"] < b)
    return "".join(out), sorted(spans + strip_spans, key=lambda s: (s["start"], s["end"])), npages
