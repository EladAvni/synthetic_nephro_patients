"""Playwright smoke test per (skin, level).

For each combination: start SimEMR, search a patient, reach their oldest document and the cumulative
lab grid, and verify that ground_truth / spans never appear in any response.

Run:  .venv/bin/pytest tests -q      (uses the installed Google Chrome via channel="chrome")
Env:  SIMEMR_ONLY=B:1,C:2 to run a subset; SIMEMR_CHANNEL=chromium to use Playwright's own browser.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "simemr"))
from data import SECTIONS, TYPE_HE, fmt_date, load_patients  # noqa: E402

PID = os.environ.get("SIMEMR_PID", "P001")
PATIENTS = load_patients(ROOT / "patients")
FORBIDDEN = ["ground_truth", '"spans"', "documented_in_emr", "medication_changes", "gt_ref",
             '"relevance"', "primary_renal_diagnosis", "/__eval"]
CASES = [(s, l, 0) for s in "ABC" for l in range(5)]
# the mess layer: free text (1), messy markup (2), hostile widgets (3)
CASES += [(s, l, m) for s in "ABC" for l, m in ((2, 1), (2, 2), (0, 3), (2, 3), (3, 3), (4, 3))]
if os.environ.get("SIMEMR_ONLY"):
    keep = {tuple(x.split(":")) for x in os.environ["SIMEMR_ONLY"].split(",")}
    CASES = [c for c in CASES if (c[0], str(c[1])) in keep or (c[0], f"{c[1]}.{c[2]}") in keep]


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def pw():
    with sync_playwright() as p:
        yield p


def start_server(skin, level, tmp_path, extra=(), mess=0):
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "simemr/server.py"), "--patients", str(ROOT / "patients"), "--skin", skin,
         "--level", str(level), "--seed", "1", "--port", str(port), "--eval", "--latency-scale", "0.03",
         "--logdir", str(tmp_path / "logs"), "--mess", str(mess), *extra], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    proc.stdout.readline()
    return proc, f"http://127.0.0.1:{port}"


def oldest_doc(p):
    return p.docs[-1]


def section_of(doc):
    return next(s for s, (_, types) in SECTIONS.items() if doc["doc_type"] in types)


def verify_doc(scope, doc):
    """Scope shows the document: either its text (normalized) or a scanned image."""
    lines = [l for l in doc["text"].split("\n") if l.strip()]
    marker = norm(lines[2] if len(lines) > 2 and len(lines[2]) > 8 else lines[1])
    deadline = time.time() + 8
    while time.time() < deadline:
        txt = norm(scope.locator("body").inner_text())
        if marker in txt:
            return "text"
        img = scope.locator('img[src^="/img/"]')
        if img.count():
            assert img.first.evaluate("i => i.complete && i.naturalWidth > 100"), "scan image failed to load"
            return "image"
        time.sleep(0.2)
    raise AssertionError(f"document {doc['doc_id']} not displayed; wanted {marker!r}")


def load_all(scope, level, click_text=None):
    """Exhaust pagination / lazy loading in `scope` (page, frame or frame_locator root)."""
    for _ in range(60):
        if click_text and scope.get_by_text(click_text, exact=True).count():
            scope.get_by_text(click_text, exact=True).first.click()
            time.sleep(0.15)
            continue
        s = scope.locator("[data-next]")
        if s.count() == 0:
            return
        s.last.scroll_into_view_if_needed()
        time.sleep(0.2)
    raise AssertionError("pagination did not terminate")


def set_all_range(scope):
    """Widen the date filter to everything, whatever widget this run uses (select / links / dropdown / date box)."""
    time.sleep(0.3)
    sel = scope.locator("select[data-xs], select[name=range]")
    if sel.count():
        sel.first.select_option("all")
        sub = scope.locator("input[type=submit]")
        if sub.count():
            sub.first.click()
    elif scope.get_by_text("סינון:").count():
        scope.get_by_text("סינון:").first.click()
        scope.get_by_text("הכל", exact=True).first.click()
    elif scope.get_by_text("כל התקופה", exact=True).count():
        scope.get_by_text("כל התקופה", exact=True).first.click()
    else:
        scope.get_by_text("הכל", exact=True).first.click()
    time.sleep(0.4)


def grid_ok(scope, p):
    """Cumulative grid shows the newest lab date and a vendor-named row (lab names are NOT normalized)."""
    newest = max(l["date"] for l in p.labs)
    names = {l["name"] for l in p.labs if l["date"] == newest}
    time.sleep(0.3)
    scope.locator("thead th", has_text=fmt_date(newest)).first.wait_for(timeout=8000)
    tbl = scope.locator("table:has(thead)").first
    load_all(scope, 0)
    heads = {norm(t) for t in tbl.locator("tbody tr:not([data-next]) > :first-child").all_inner_texts()}
    assert names & heads, f"none of {names} in grid rows {sorted(heads)[:8]}"
    # un-normalized: creatinine appears under its vendor spellings with its own units
    assert len(heads) >= 8


# ------------------------------------------------------------------ drivers
def login_if_needed(page, base, level):
    page.goto(base + "/")
    if "/login" in page.url:
        page.fill("input[name=user]", "demo")
        page.fill("input[name=pass]", "demo")
        page.click("button[type=submit]")
        page.wait_for_url(re.compile(r"/[abc]/"))


def search_patient(page, skin, p):
    s = skin.lower()
    page.goto(page.url.split("/" + s + "/")[0] + f"/{s}/")
    page.fill("input[name=q]", p.info["fake_id"])
    page.click("button, input[type=submit]")
    page.get_by_role("link", name=p.full_name).first.click()


def wait_frame(page, name):
    for _ in range(60):
        f = page.frame(name=name)
        if f:
            return f
        time.sleep(0.1)
    raise AssertionError(f"frame {name} missing")


def drive_b(page, level, p, od):
    page.wait_for_selector("a.tab") if level else None
    if level == 0:
        scope = page
        assert verify_doc(scope, od)
        return page, None
    tabs = {"visits": "ביקורים", "labs": "מעבדה", "imaging": "הדמיה", "letters": "מכתבים"}
    sec = section_of(od)
    page.click(f'a.tab:text-is("{tabs[sec]}")')
    if sec == "labs":
        page.get_by_text("דוחות בודדים").click()
    page.wait_for_selector('.content [data-x*="/doc/"], .content i')
    if level >= 2:
        set_all_range(page)
    link = page.locator(f'[data-x*="/doc/{od["doc_id"]}"]')
    empty = 0
    for _ in range(60):
        if link.count():
            break
        if level >= 3:
            s = page.locator("[data-next]")
            if s.count():
                s.last.scroll_into_view_if_needed()
        else:
            nxt = page.get_by_text("הבא ›")
            if nxt.count():
                nxt.click()
                empty = 0
            else:
                empty += 1
                assert empty < 8, "oldest document not reachable"
        time.sleep(0.25)
    link.click()
    scope = page.frame_locator("iframe").first if level >= 3 else page
    page.wait_for_selector("iframe") if level >= 3 else None
    verify_doc(scope, od)
    page.click('a.tab:text-is("מעבדה")')
    if level >= 2:
        set_all_range(page)
    grid_ok(page, p)


def drive_a(page, level, p, od, ctxt):
    if level == 0:
        verify_doc(page, od)
        grid_ok(page, p)
        return
    page.goto(page.url)   # Playwright's frame tree is stale after a click-through into a frameset
    main, nav = wait_frame(page, "main"), wait_frame(page, "nav")
    nav.wait_for_selector("a")
    sec = section_of(od)
    nav.get_by_role("link", name={"visits": "ביקורים", "labs": "דוחות מעבדה", "imaging": "הדמיה",
                                  "letters": "מכתבי שחרור"}[sec]).click()
    main.wait_for_selector("table")
    if level >= 2:
        set_all_range(main)
        main = page.frame(name="main")
        main.wait_for_selector("table")
    link = f'a[href*="doc={od["doc_id"]}"], [onclick*="doc={od["doc_id"]}"]'
    empty = 0
    for _ in range(60):
        main = page.frame(name="main")
        if main.locator(link).count():
            break
        if level >= 3:
            s = main.locator("[data-next]")
            if s.count():
                s.last.scroll_into_view_if_needed()
        else:
            nxt = main.get_by_role("link", name="הבא »")
            if nxt.count():
                nxt.click()
                empty = 0
            else:
                empty += 1
                assert empty < 8, "oldest document not reachable"
        time.sleep(0.3)
    a = main.locator(link).first
    if level >= 3 and (a.get_attribute("onclick") or "").find("window.open") >= 0:
        with ctxt.expect_page() as pop:
            a.click()
        pg = pop.value
        pg.wait_for_load_state()
        verify_doc(pg, od)
        pg.close()
    else:
        a.click()
        time.sleep(0.3)
        verify_doc(page.frame(name="main"), od)
    nav.get_by_role("link", name="מעבדה מצטברת").click()
    time.sleep(0.4)
    main = page.frame(name="main")
    if level >= 2:
        set_all_range(main.frame_locator("iframe") if level >= 3 else main)
    scope = main.frame_locator("iframe") if level >= 3 else main
    grid_ok(scope, p)


def drive_c(page, level, p, od):
    if level == 0:
        verify_doc(page, od)
        grid_ok(page, p)
        return
    sec = section_of(od)
    titles = {"visits": "ביקורים וסיכומים", "labs": "דוחות מעבדה", "imaging": "הדמיה", "letters": "מכתבי שחרור"}
    head = page.locator(".acc-h", has_text=titles[sec]).first
    if "open" not in (head.get_attribute("class") or ""):
        head.click()
    body = head.locator("xpath=following-sibling::div[1]")
    time.sleep(0.4)
    if level >= 2:
        set_all_range(body)
    item = lambda: body.locator("li[data-doc]", has_text=fmt_date(od["date"])).filter(has_text=TYPE_HE[od["doc_type"]])
    empty = 0
    for _ in range(60):
        if item().count():
            break
        if level >= 3:
            s = body.locator("[data-next]")
            if s.count():
                s.last.scroll_into_view_if_needed()
        else:
            nxt = body.get_by_text("הבא ›")
            if nxt.count():
                nxt.click()
                empty = 0
            else:
                empty += 1
                assert empty < 8, "oldest document not reachable"
        time.sleep(0.3)
    item().last.click()
    page.wait_for_selector(".mbox")
    modal = page.locator(".mbox")
    if level >= 3:
        page.wait_for_selector(".mbox iframe")
        scope = page.frame_locator(".mbox iframe").first
        verify_doc(scope, od)
    else:
        verify_doc_loc(modal, od)
    page.click(".modal-x")
    h = page.locator(".acc-h", has_text="מעבדה – טבלה מצטברת")
    h.click()
    time.sleep(0.4)
    gb = h.locator("xpath=following-sibling::div[1]")
    if level >= 2:
        set_all_range(gb)
    grid_ok(gb, p)


def verify_doc_loc(loc, doc):
    lines = [l for l in doc["text"].split("\n") if l.strip()]
    marker = norm(lines[2] if len(lines) > 2 and len(lines[2]) > 8 else lines[1])
    deadline = time.time() + 8
    while time.time() < deadline:
        if marker in norm(loc.inner_text()):
            return
        if loc.locator('img[src^="/img/"]').count():
            return
        time.sleep(0.2)
    raise AssertionError(f"document {doc['doc_id']} not displayed")


# ------------------------------------------------------------------ tests
@pytest.mark.parametrize("skin,level,mess", CASES)
def test_skin_level(pw, tmp_path, skin, level, mess):
    p = PATIENTS[PID]
    od = oldest_doc(p)
    proc, base = start_server(skin, level, tmp_path, mess=mess)
    bodies = []
    try:
        browser = pw.chromium.launch(channel=os.environ.get("SIMEMR_CHANNEL", "chrome"), headless=True)
        ctxt = browser.new_context(locale="he-IL")
        ctxt.set_default_timeout(15000)

        def on_resp(r):
            try:
                ct = r.headers.get("content-type", "")
                if ct.startswith(("text/", "application/json", "application/javascript")):
                    bodies.append((r.url, r.text()))
            except Exception:
                pass
        ctxt.on("response", on_resp)
        page = ctxt.new_page()
        login_if_needed(page, base, level)
        search_patient(page, skin, p)
        if skin == "B":
            drive_b(page, level, p, od)
        elif skin == "A":
            drive_a(page, level, p, od, ctxt)
        else:
            drive_c(page, level, p, od)
        browser.close()
    finally:
        proc.terminate()
        err = proc.stderr.read().decode()
    assert "Traceback" not in err, err
    assert bodies, "no responses captured"
    for url, text in bodies:
        for bad in FORBIDDEN:
            assert bad not in text, f"{bad!r} leaked in {url}"
    # the request log exists and recorded this patient's session
    logs = list((tmp_path / "logs").glob("*.jsonl"))
    assert logs and any(PID in l.read_text() for l in logs)


def test_eval_endpoint_is_flag_gated(tmp_path):
    import urllib.request, urllib.error
    port = free_port()
    proc = subprocess.Popen([sys.executable, str(ROOT / "simemr/server.py"), "--patients", str(ROOT / "patients"),
                             "--skin", "B", "--level", "0", "--port", str(port), "--logdir", str(tmp_path)],
                            stdout=subprocess.PIPE)
    proc.stdout.readline()
    try:
        for path in ("/__eval/P001", "/__debug/stats"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(f"http://127.0.0.1:{port}{path}")
            assert e.value.code == 404
    finally:
        proc.terminate()
    proc, base = start_server("B", 0, tmp_path)
    try:
        j = json.load(urllib.request.urlopen(base + "/__eval/P001"))
        assert "ground_truth" in j and "spans" in j
        assert json.load(urllib.request.urlopen(base + "/__debug/stats"))["patients"]["P001"]["documents"] == 29
    finally:
        proc.terminate()


def test_session_timeout_and_relogin(tmp_path):
    import urllib.request, urllib.error, http.cookiejar
    proc, base = start_server("B", 3, tmp_path, ("--idle-timeout", "1"))
    try:
        cj = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        r = op.open(base + "/b/")                      # not logged in -> redirected to /login
        assert "/login" in r.geturl()
        op.open(urllib.request.Request(base + "/login", data=b"user=demo&pass=demo&next=/b/"))
        assert "פורטל" in op.open(base + "/b/").read().decode()
        time.sleep(1.6)
        req = urllib.request.Request(base + f"/b/x/{PID}/tab/summary", headers={"X-Requested-With": "XMLHttpRequest"})
        with pytest.raises(urllib.error.HTTPError) as e:
            op.open(req)
        assert e.value.code == 401
    finally:
        proc.terminate()


def test_free_text_date_filter(tmp_path):
    """The mess-3 'from date' box: free-text dates in several formats narrow the list; garbage falls back."""
    import urllib.parse, urllib.request
    proc, base = start_server("B", 2, tmp_path, mess=3)
    try:
        def n(q):
            r = urllib.request.Request(f"{base}/b/x/{PID}/tab/visits?{q}", headers={"X-Requested-With": "XMLHttpRequest"})
            return urllib.request.urlopen(r).read().decode().count('class="r"')
        allv = n("range=all")
        assert n("from=" + urllib.parse.quote("01/01/2026")) < allv
        assert n("from=2026-01-01") == n("from=" + urllib.parse.quote("1.1.26"))
        assert n("range=all&from=garbage") == allv                 # unparsable from -> ignored, explicit range wins
        assert n("from=garbage") == n("range=3m")                  # ...and with no range: the level default
    finally:
        proc.terminate()


def test_corpus_text_is_clean():
    """Corpus filler: only Hebrew/English text, no URLs/IDs, no markup in free text, decor is sanitized."""
    import mess
    for cat in ("nurse_note", "admin_note", "patient_said", "system_banner"):
        assert len(mess.corpus(cat)) >= 10, cat
        for t in mess.corpus(cat):
            assert not re.search(r"[\u4e00-\u9fff\u0400-\u04ff\u0600-\u06ff]|https?://|@|<", t), t
    for t in mess.corpus("decor_html"):
        out = mess.sanitize(t)
        assert not re.search(r"<script|href|src=|on\w+=|url\(", out, re.I), out
