#!/usr/bin/env python3
"""Phase 2 check, in real Chrome: open a patient in SimEMR, run the bookmarklet, then test the organizer panel:
 RTL/Hebrew, sections, the UNKNOWN section, month dates stay months (no invented day), every item opens its source with a highlight.
   .venv/bin/python eval/panel_check.py --cells B:2:3,C:3:3 --pids P001,P002 --shots eval/panel_shots
"""
import argparse, asyncio, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402

EXT = None
DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")
MONTHS = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר']


def _chromium():
    """newest Playwright-cached Chromium (the build this Playwright version asks for may not be downloaded)"""
    import glob, os
    c = sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium-*/chrome-mac-arm64/*.app/Contents/MacOS/*")), key=lambda p: int(re.search(r"chromium-(\d+)", p).group(1)))
    return c[-1]


class _PageCtx:
    """the extension needs one persistent browser context: give each patient its own tab in it"""
    def __init__(self, ctx): self.ctx, self.pages = ctx, []
    async def new_page(self): p = await self.ctx.new_page(); self.pages.append(p); return p
    async def close(self):
        for p in self.pages: await p.close()


async def check(browser, base, cell, pid, shots, m2=False, inject=False):
    skin, level, mess = cell
    info = json.load(urllib.request.urlopen(f"{base}/__eval/{pid}"))["patient"]
    ctx = await (EXT["ctx"] if EXT else browser).new_context(viewport={"width": 1500, "height": 950}) if not EXT else _PageCtx(EXT["ctx"])
    page = await ctx.new_page()
    hosts = set()
    page.on("request", lambda r: hosts.add(urllib.parse.urlparse(r.url).netloc))
    SR0 = SR = "#librarian-host >> "
    out = {"cell": ":".join(map(str, cell)), "pid": pid, "fail": []}
    F = out["fail"].append
    try:
        await e2e.open_patient(page, base, skin, info, level)
        if inject:   # every third document request fails for good: the panel must say so and mark "latest" as possibly stale
            await page.route(re.compile(r"doc=|/b/frame/|/c/f/"), lambda route: route.abort() if sum(map(ord, route.request.url)) % 3 == 0 else route.continue_())
        if EXT:   # the extension's toolbar action, fired from its service worker (the test build has host access to 127.0.0.1; the real one uses activeTab)
            sw = EXT["sw"]
            await sw.evaluate("async (pat) => { const [t] = await chrome.tabs.query({ active: true, url: pat }); await globalThis.librarianClick(t.id); }", base + "/*")
            await page.wait_for_selector("script#__librarian_test", state="attached", timeout=300000)
            res = json.loads(await page.evaluate("document.getElementById('__librarian_test').textContent"))
            if res["status"] != "done": raise RuntimeError("extension: " + res.get("error", "?"))
            pred = res["result"]["pred"]
        else:
            await page.evaluate("window.__librarianOpts = {credentials: {user: 'demo', pass: 'demo'}}")
            await page.evaluate(e2e.bookmarklet_js())
            await page.wait_for_function("window.__librarian && window.__librarian.status !== 'running'", timeout=300000, polling=200)
            await page.wait_for_selector("#librarian-host", state="attached", timeout=20000)
            pred = await page.evaluate("window.__librarian.result.pred")
        await page.wait_for_selector("#librarian-host >> [data-section=labs]", state="attached", timeout=20000)
        # ---- structure
        p = page.locator("#librarian-host >> .p")
        if (await p.get_attribute("dir")) != "rtl" or (await p.get_attribute("lang")) != "he": F("not rtl/he")
        for sec in ["header", "labs", "meds", "timeline", "unknown"]:
            if await page.locator(f"#librarian-host >> [data-section={sec}]").count() != 1: F(f"missing section {sec}")
        # ---- one row per canonical test (collapsed old ones included)
        n_rows = await page.locator("#librarian-host >> tr[data-test]").count()
        if n_rows != len({r["test"] for r in pred["labs"]}): F(f"lab rows {n_rows} != tests {len({r['test'] for r in pred['labs']})}")
        if "object" in await page.evaluate("document.querySelector('#librarian-host').shadowRoot.querySelector('.p').innerText"): F("rendering leak: [object ...]")
        # ---- UNKNOWN section lists every UNKNOWN row
        n_unk = await page.locator("#librarian-host >> [data-unknown]").count()
        if n_unk != len(pred["unknown"]): F(f"unknown rows {n_unk} != {len(pred['unknown'])}")
        # ---- dates: no day the extractor does not know
        # the scanned-documents list quotes the EMR's own row labels verbatim, so it is not a date the panel derived
        text = await page.evaluate("(() => { const p = document.querySelector('#librarian-host').shadowRoot.querySelector('.p').cloneNode(true); p.querySelectorAll('[data-section=unreadable]').forEach(e => e.remove()); return p.innerText; })()")
        known = set()
        def add_iso(s):
            if s and len(s) == 10: known.add(f"{s[8:10]}/{s[5:7]}/{s[0:4]}")
        for r in pred["labs"] + pred["unknown"]:
            if r["precision"] == "day": add_iso(r["date"])
            if r["precision"] == "window": add_iso(r["lo"]); add_iso(r["hi"])
        for e in pred["events"]:
            if e["precision"] in ("day", "window"): add_iso(e["date"]); add_iso(e.get("windowStart"))
        for m in pred["meds"]:
            for a in ("start", "stop"):
                if m[a]: add_iso(m[a]["lo"]); add_iso(m[a]["hi"])
        scans_all = res["result"]["scans"] if EXT else await page.evaluate("window.__librarian.result.scans")
        for sc in scans_all: known.update("/".join(d) for d in DATE_RE.findall(sc.get("label") or ""))   # dates the EMR itself printed on a scanned document's row
        m_asof = re.search(r"נכון ל-(\d{2}/\d{2}/\d{4})", text); known.add(m_asof.group(1) if m_asof else "")
        if m_asof:                                    # the window "last 6 months" is not shown as a date; asOf is a document date
            pass
        invented = [d for d in DATE_RE.findall(text) if "/".join(d) not in known]
        if invented: F(f"day not known to the extractor: {['/'.join(d) for d in invented[:5]]}")
        months = [r for r in pred["labs"] if r["precision"] == "month"]
        for r in months[:50]:
            y, mo = r["date"].split("-")
            if f"{MONTHS[int(mo) - 1]} {y}" not in text and not await page.locator("#librarian-host >> details[data-old-labs]").count(): F(f"month {r['date']} not shown as a month"); break
        out["month_rows"] = len(months)
        # ---- click through every item
        for d in await page.locator("#librarian-host >> details").all():           # open everything so every item is clickable
            await d.evaluate("e => e.open = true")
        btns = page.locator("#librarian-host >> button[data-src]")
        n = await btns.count(); out["items"] = n
        out["nosrc"] = await page.locator("#librarian-host >> [data-nosrc]").count()
        if out["nosrc"]: F(f"{out['nosrc']} items without a source")
        bad = 0; match = tot = 0
        for i in range(n):
            b = btns.nth(i)
            label = (await b.inner_text()).strip()
            await b.evaluate("e => e.scrollIntoView({block:'center'})")
            await b.click()
            mark = page.locator("#librarian-host >> mark[data-hit]")
            if await mark.count() != 1 or not (await mark.inner_text()).strip(): bad += 1; F(f"no highlight for '{label}'")
            else:
                num = re.search(r"\d+(?:\.\d+)?", label)
                if num and "mg" in label or "mmol" in label or "g/dL" in label or "%" in label:
                    tot += 1; match += int(num.group(0) in (await mark.inner_text()))
            href = await page.locator("#librarian-host >> a[data-open]").get_attribute("href")
            if not href or not href.startswith(base): bad += 1; F(f"bad open link for '{label}': {href}")
            await page.locator("#librarian-host >> [data-close]").click()
            if bad > 5: break
        out["lab_label_in_highlight"] = f"{match}/{tot}"
        pts = page.locator("#librarian-host >> [data-pt]"); npt = await pts.count(); out["graph_points"] = npt
        for i in range(min(npt, 12)):               # every graph point opens its own source, with the value highlighted
            await pts.nth(i).evaluate("e => e.dispatchEvent(new MouseEvent('click', {bubbles: true, composed: true}))")
            if await page.locator("#librarian-host >> mark[data-hit]").count() != 1: F(f"graph point {i} opened no source"); break
            await page.locator("#librarian-host >> [data-close]").click()
        # ---- identity and coverage
        who = (await page.locator(SR0 + "[data-who]").inner_text()) if await page.locator(SR0 + "[data-who]").count() else ""
        if info["fake_id"] not in who: F(f"identity line lacks the patient id: '{who}'")
        read = await page.locator(SR0 + "[data-read]").inner_text()
        out["coverage"] = read
        n_read = int(re.search(r"נקראו (\d+) מסמכים", read).group(1))
        if n_read != (len(res["result"]["docs"]) if EXT else await page.evaluate("window.__librarian.docs.length")): F(f"coverage says {n_read} docs")
        warn = await page.locator(SR0 + "[data-warn]").inner_text() if await page.locator(SR0 + "[data-warn]").count() else ""
        has_scans = bool(await page.evaluate("(window.__librarian ? window.__librarian.result : JSON.parse(document.getElementById('__librarian_test').textContent).result).scans.length"))
        if has_scans and "סרוקים" not in warn: F("scans not mentioned in the coverage warning")
        if not has_scans and not inject and warn: F(f"unexpected warning: {warn[:80]}")
        if inject:
            if "נכשלו" not in warn or await page.locator(SR0 + "[data-stale]").count() != 1: F(f"failed requests not reported: {warn[:80]}")
            out["inject_warn"] = warn[:90]
        # ---- fixes: as-written values, albuminuria from UACR, arrow labels, change with its comparison date
        conv = [r for r in pred["labs"] if r["test"] != "uacr" or True]
        want_orig = await page.evaluate("""() => {
          const un = k => String(k||'').toLowerCase().replace(/\\s+/g,'').replace('umol','µmol');
          const out = []; for (const r of (window.__librarian ? window.__librarian.result.pred : JSON.parse(document.getElementById('__librarian_test').textContent).result.pred).labs) {
            const s = (r.sources.find(x => x.docType==='lab_report') || r.sources[0]); if (!s || s.written == null) continue;
            const sameN = Math.abs(Number(s.written) - r.value) <= 0.005*Math.max(Math.abs(r.value), 1e-9), sameU = !s.writtenUnit || un(s.writtenUnit) === un(r.unit);
            if (!(sameN && (sameU || /[א-ת]/.test(s.writtenUnit || '')))) out.push([r.test, r.date, String(s.written)]); } return out; }""")
        out["converted_rows"] = len(want_orig)
        shown = await page.locator(SR + "[data-orig]").count()
        if want_orig and shown < len(want_orig) - 0: F(f"as-written shown {shown} < converted rows {len(want_orig)}")
        # click a converted value (latest or history) and require the highlight to be exactly the as-written number
        ok_click = 0
        for i in range(min(shown, 12)):
            li = page.locator(SR + "[data-orig]").nth(i)
            btn = li.locator("xpath=preceding-sibling::button[1]")
            await btn.evaluate("e => e.scrollIntoView({block:'center'})"); await btn.click()
            hit = (await page.locator(SR + "mark[data-hit]").inner_text()).strip()
            orig = (await li.inner_text()).replace("(במקור:", "").replace(")", "").strip().split()[0]
            if i == 0 and shots:
                Path(shots).mkdir(parents=True, exist_ok=True); await page.screenshot(path=f"{shots}/{skin}{level}{mess}_{pid}_viewer.png")
            await page.locator(SR + "[data-close]").click()
            if hit.replace(",", ".").split()[0] != orig: F(f"converted highlight '{hit}' != as-written '{orig}'")
            ok_click += 1
        out["converted_clicked"] = ok_click
        # every concentration test that has a mg/dL form is displayed in mg/dL, whatever unit the document used
        MGDL = {"creatinine", "urea", "glucose", "calcium", "phosphorus", "uric_acid", "ldl"}
        for r in pred["labs"]:
            if r["test"] in MGDL and r["unit"] != "mg/dL": F(f"{r['test']} not in mg/dL: {r['unit']}"); break
        for t in MGDL:
            for u in await page.locator(SR + f"tr[data-test={t}] button[data-latest]").all_inner_texts():
                if "mg/dL" not in u: F(f"{t} shown as '{u}'")
        alb = (await page.locator(SR + "[data-alb]").inner_text()).strip(); out["alb"] = alb
        u = [r for r in pred["labs"] if r["test"] == "uacr" and r["precision"] != "window"]
        if u:
            if "UACR" not in alb: F(f"albuminuria not from UACR: {alb}")
            if await page.locator(SR + "[data-alb-src=uacr]").count() != 1: F("albuminuria not clickable to the UACR source")
            else:
                await page.locator(SR + "[data-alb-src=uacr]").click()
                if not (await page.locator(SR + "mark[data-hit]").inner_text()).strip(): F("no highlight for albuminuria")
                await page.locator(SR + "[data-close]").click()
        elif pred["ckd"] and pred["ckd"].get("alb") and "לפי ההערה" not in alb: F(f"note-only albuminuria not labelled: {alb}")
        for a in await page.locator(SR + "span.arrow").all():
            lab, tip = await a.get_attribute("aria-label"), await a.get_attribute("title")
            if lab not in ("מתחת לטווח", "מעל לטווח") or lab != tip or (await a.get_attribute("role")) != "img": F(f"arrow label {lab}/{tip}")
        out["arrows"] = await page.locator(SR + "span.arrow").count()
        bad_delta = [t for t in await page.locator(SR + "td[data-delta]").all_inner_texts() if t.strip() and "מאז" not in t]
        if bad_delta: F(f"change without a comparison date: {bad_delta[:2]}")
        # ---- thresholds: editable, effective, not stored
        before = await page.locator("#librarian-host >> details[data-old-labs] > summary").all_inner_texts()
        await page.locator("#librarian-host >> input[data-ctl=labMonths]").fill("1")
        after = await page.locator("#librarian-host >> details[data-old-labs] > summary").all_inner_texts()
        out["old_labs_12m_vs_1m"] = [before[:1], after[:1]]
        if before == after and before: F("labMonths has no effect")
        stor = await page.evaluate("({ls: localStorage.length, ss: sessionStorage.length, ck: document.cookie})")
        if stor["ls"] or stor["ss"]: F("storage used")
        if len({h for h in hosts if not h.startswith('127.0.0.1')}): F("foreign host")
        await page.locator("#librarian-host >> input[data-ctl=labMonths]").fill("12")
        if shots:
            Path(shots).mkdir(parents=True, exist_ok=True)
            for k, frac in enumerate((0, 0.4, 0.8, 1)):
                await page.evaluate("f => { const b = document.querySelector('#librarian-host').shadowRoot.querySelector('.body'); b.scrollTop = (b.scrollHeight - b.clientHeight) * f; }", frac)
                await page.screenshot(path=f"{shots}/{skin}{level}{mess}_{pid}_{k}.png", clip={"x": 1030, "y": 0, "width": 470, "height": 950})
        if m2 and EXT:   # reset, re-read, then a patient change on the page
            await page.locator(SR + "[data-reset]").click()
            if await page.locator(SR + "[data-empty]").count() != 1 or await page.locator(SR + "[data-section]").count(): F("reset left data in the panel")
            if "קריאטינין" in await page.evaluate("document.getElementById('librarian-host').shadowRoot.textContent"): F("reset left lab text in memory view")
            await page.locator(SR + "[data-reread]").click()
            await page.wait_for_selector(SR + "[data-section=labs]", state="attached", timeout=300000)
            n = 0
            for fr in page.frames:
                n += await fr.evaluate("(a) => { let n = 0; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); const t = []; while (w.nextNode()) t.push(w.currentNode); for (const x of t) if (x.nodeValue.includes(a[0])) { x.nodeValue = x.nodeValue.replace(a[0], a[1]); n++; } return n; }", [info["fake_id"], "000999999"])
            out["id_nodes_changed"] = n
            if n:
                try:
                    await page.wait_for_selector(SR + "[data-empty]", state="attached", timeout=4000)
                    if await page.locator(SR + "[data-section]").count(): F("patient change left data in the panel")
                except Exception: F("patient change on the page did not clear the panel")
            else: out["id_nodes_changed"] = "none found (identity not in page text)"
        out["kinds"] = {"labs_rows": len(set(r["test"] for r in pred["labs"])), "unknown": len(pred["unknown"]), "events": len(pred["events"]), "meds": len(pred["meds"])}
    except Exception as e:
        F(f"{type(e).__name__}: {str(e)[:200]}")
    await ctx.close()
    return out


SHADOW = "document.querySelector('#librarian-host')?.shadowRoot"
SNAP = "() => { const r = " + SHADOW + "; if (!r) return null; const q = (x) => r.querySelector(x); return { read: q('[data-read]')?.textContent || '', partial: !!q('[data-partial]'), steps: [...r.querySelectorAll('[data-step]')].map(e => e.dataset.state), done: !!document.getElementById('__librarian_test'), rec: r.querySelectorAll('[data-rec-step]').length }; }"
WALK = {"A": ["ביקורים", "דוחות מעבדה", "מעבדה מצטברת", "הדמיה", "מכתבי שחרור", "תרופות"], "B": ["ביקורים", "מעבדה", "הדמיה", "מכתבים", "תרופות"], "C": ["ביקורים וסיכומים", "דוחות מעבדה", "הדמיה", "מכתבי שחרור", "תרופות ואבחנות"]}


async def open_screen(page, skin, t):
    """the panel covers the right side of the page, so the doctor's click is dispatched on the element itself"""
    if skin == "A":
        nav = next(f for f in page.frames if "/a/nav" in f.url)
        await nav.locator("a", has_text=t).first.evaluate("e => e.click()")
    elif skin == "B":
        await page.locator("a", has_text=t).first.evaluate("e => e.click()")
    else:
        await page.locator("section.acc", has_text=t).first.locator("xpath=./*[1]").evaluate("e => e.click()")


OPEN_DOC = "() => { const e = [...document.querySelectorAll('[data-x*=\"/doc/\"], a[href*=\"doc=\"], [data-doc]')].find(x => !x.__done); if (e) { e.__done = true; e.click(); return true; } return false; }"


ALL_FILTER = "() => { const e = [...document.querySelectorAll('a')].find(x => x.textContent.trim() === 'הכל' && !x.__done); if (e) { e.__done = true; e.click(); return true; } return false; }"


async def open_a_document(page):
    for fr in page.frames:        # a doctor widens the period to "all", then opens a document
        try:
            if await fr.evaluate(ALL_FILTER): await page.wait_for_timeout(900); break
        except Exception: pass
    for fr in page.frames:
        try:
            if await fr.evaluate(OPEN_DOC): return True
        except Exception: pass
    return False


async def doctor_walk(page, skin):
    """what a doctor does: open the chart's screens one after another"""
    for t in WALK[skin]:
        await open_screen(page, skin, t)
        await page.wait_for_timeout(900)
        await open_a_document(page)
        await page.wait_for_timeout(500)


async def read_result(page, timeout=300000):
    await page.wait_for_selector("script#__librarian_test", state="attached", timeout=timeout)
    return json.loads(await page.evaluate("document.getElementById('__librarian_test').textContent"))


def lab_set(res): return sorted((r["test"], r["date"], r["value"], r["unit"]) for r in res["result"]["pred"]["labs"])
def n_docs(txt): return int(re.search(r"נקראו (\d+) מסמכים", txt).group(1))


async def check_m3(base, cell, pids, shots):
    out = {"cell": ":".join(map(str, cell)), "m3": "", "fail": []}
    try: return await _check_m3(base, cell, pids, shots, out)
    except Exception as e: out["fail"].append(f"{type(e).__name__}: {str(e)[:120]}"); return out


async def _check_m3(base, cell, pids, shots, out):
    """milestone 3+4: passive capture, a taught path, the next patient filled in by itself, the checklist, forget"""
    skin, level, mess = cell
    ctx, sw = EXT["ctx"], EXT["sw"]
    pa, pb = pids[0], pids[1]
    infos = {x: json.load(urllib.request.urlopen(f"{base}/__eval/{x}"))["patient"] for x in (pa, pb)}
    out["m3"] = f"{pa}->{pb}"
    F = out["fail"].append
    SR = "#librarian-host >> "
    await sw.evaluate("async () => { await chrome.storage.local.clear(); const r = await chrome.scripting.getRegisteredContentScripts(); if (r.length) await chrome.scripting.unregisterContentScripts({ ids: r.map(x => x.id) }); }")

    async def press(page):
        await page.bring_to_front()
        await sw.evaluate("async (pat) => { const [t] = await chrome.tabs.query({ active: true, url: pat }); await globalThis.librarianClick(t.id); }", base + "/*")

    async def new_tab(pid):
        for old in list(ctx.pages):
            if old.url.startswith(base): await old.close()
        page = await ctx.new_page()
        await e2e.open_patient(page, base, skin, infos[pid], level)
        return page

    # 1. the patient we will compare against: read by a click, no path taught yet
    page = await new_tab(pb); await press(page)
    base_b = await read_result(page)
    out["docs_b_click"] = len(base_b["result"]["docs"]); out["requests_b_click"] = base_b["result"]["crawl"]["requests"]
    if await page.locator(SR + "[data-section=path] >> [data-teach]").count() != 1: F("no 'teach me' button before a path exists")
    if await page.locator(SR + "[data-step]").count(): F("steps shown before any path was taught")
    if await page.locator(SR + "[data-recording]").count(): F("recording banner without recording")

    # 2. teach on the first patient: the banner, live steps, a walk through the chart, finish
    page = await new_tab(pa); await press(page)
    await read_result(page)
    await page.locator(SR + "[data-teach]").click()
    if await page.locator(SR + "[data-recording]").count() != 1: F("no recording banner after 'teach me'")
    await doctor_walk(page, skin)
    snap = await page.evaluate(SNAP)
    out["recorded_steps"] = snap["rec"]
    if snap["rec"] < 3: F(f"only {snap['rec']} steps recorded during the walk")
    await page.locator(SR + "[data-teach-finish]").click()
    await page.wait_for_selector(SR + "[data-recording]", state="detached", timeout=120000)
    if not await page.locator(SR + "[data-step]").count(): F("no steps shown after saving the path")
    note = await page.locator(SR + "[data-note]").inner_text() if await page.locator(SR + "[data-note]").count() else ""
    if "נשמר" not in note: F(f"no 'saved' message: {note[:60]}")
    store = await sw.evaluate("chrome.storage.local.get(null)")
    rkeys = [k for k in store if k.startswith("recipe:")]
    if len(rkeys) != 1: F(f"recipe keys: {rkeys}")
    else:
        rec = store[rkeys[0]]
        out["recipe_steps"] = [(x["label"], x["tpl"]) for x in rec["steps"]]
        if len(rec["steps"]) < 3: F(f"recipe has {len(rec['steps'])} steps")
        if any("{PID}" not in x["tpl"] or x["method"] != "GET" for x in rec["steps"]): F("a recipe step has no {PID} slot or is not GET")
        body = json.dumps({"steps": rec["steps"], "keyFrom": rec["keyFrom"]}, ensure_ascii=False)
        if re.search(r"\d{3,}", body): F("a recipe step carries a number of 3+ digits")
        forbidden = [infos[x][k] for x in (pa, pb) for k in ("fake_id", "first_name", "last_name")] + [pa, pb, page.url.split("/")[-1].split("?")[0]]
        leak = [f for f in forbidden if f and len(str(f)) >= 3 and str(f) in body]
        if leak: F(f"the recipe contains patient data: {leak}")
        if set(store) - set(rkeys) - {"settings"}: F(f"unexpected storage keys: {set(store) - set(rkeys)}")
    if await page.evaluate("localStorage.length + sessionStorage.length"): F("page storage was written")
    await page.close()

    # 3. the next patient: no click, the panel fills in by itself, in steps, by the taught path
    page = await ctx.new_page()
    await e2e.open_patient(page, base, skin, infos[pb], level)
    seen = []; t0 = time.time()
    while time.time() - t0 < 240:
        sn = await page.evaluate(SNAP)
        if sn:
            m = re.search(r"נקראו (\d+) מסמכים", sn["read"])
            seen.append((int(m.group(1)) if m else -1, sn["partial"], tuple(sn["steps"]), sn["done"]))
            if sn["done"]: break
        await page.wait_for_timeout(60)
    else: F("auto-population never finished")
    if seen:
        out["auto_samples"] = len(seen)
        partial_counts = sorted({n for n, part, _, _ in seen if part and n > 0})
        out["partial_doc_counts"] = partial_counts[:8]
        if len(partial_counts) < 2: F(f"the panel did not fill in gradually: partial counts {partial_counts}")
        if not next((st for _, _, st, _ in seen if st), ()): F("steps were not shown while reading")
        states_seen = {x for _, _, st, _ in seen for x in st}
        if "run" not in states_seen and "wait" not in states_seen: F(f"steps never showed progress: {states_seen}")
    auto = await read_result(page)
    out["docs_b_auto"] = len(auto["result"]["docs"]); out["requests_b_auto"] = auto["result"]["crawl"]["requests"]
    if lab_set(auto) != lab_set(base_b): F("auto-populated labs differ from the clicked reading")
    if len(auto["result"]["docs"]) != len(base_b["result"]["docs"]): F(f"docs {len(auto['result']['docs'])} != {len(base_b['result']['docs'])}")
    who = await page.locator(SR + "[data-who]").inner_text()
    if infos[pb]["fake_id"] not in who: F(f"auto panel shows the wrong patient: {who}")
    states = await page.evaluate("(() => [...(" + SHADOW + ").querySelectorAll('[data-step]')].map(e => e.dataset.state))()")
    out["step_states"] = states
    if not states or states.count("done") < 3: F(f"steps not loaded: {states}")
    if await page.locator(SR + "[data-partial]").count(): F("'reading in progress' stays after the end")
    # 4. check-offs: boxes for every step and for what needs a look; counts update; nothing is stored
    nb = await page.locator(SR + "input[data-check]").count(); out["checkboxes"] = nb
    if nb < len(states): F(f"too few check-off boxes: {nb}")
    cnt_before = await page.locator(SR + "[data-count=att]").inner_text()
    att = page.locator(SR + "[data-section=checklist] input[data-check]")
    if await att.count():
        await att.first.check()
        cnt_after = await page.locator(SR + "[data-count=att]").inner_text()
        if cnt_after == cnt_before or not cnt_after.startswith("1 "): F(f"checklist count did not move: {cnt_before} -> {cnt_after}")
        await att.first.uncheck()
        if await page.locator(SR + "[data-count=att]").inner_text() != cnt_before: F("unchecking did not restore the count")
    await page.locator(SR + "[data-section=path] input[data-check]").first.check()
    if "1 סומנו" not in await page.locator(SR + "[data-count=path]").inner_text(): F("path check-off count did not update")
    if await page.evaluate("localStorage.length + sessionStorage.length"): F("page storage was written (check-offs?)")
    if shots:
        Path(shots).mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=f"{shots}/m3_{skin}_{pb}_path.png", clip={"x": 1030, "y": 0, "width": 470, "height": 950})
    # 5. reset clears the check-offs along with everything else
    await page.locator(SR + "[data-reset]").click()
    if await page.locator(SR + "input[data-check]").count(): F("reset left check-off boxes")
    await page.close()

    # 6. passive-only: no crawl, the doctor walks the chart, the panel grows from what the screens show; nothing it holds is missing from the full read
    await sw.evaluate("async () => { await chrome.storage.local.set({ settings: { activeCrawl: false, autoNext: false } }); }")
    page = await new_tab(pb); await press(page)
    await read_result(page)
    note = await page.locator(SR + "[data-note]").inner_text() if await page.locator(SR + "[data-note]").count() else ""
    if "פסיבית" not in note: F("no passive-only notice")
    opened = []; out["opened"] = opened
    counts = [n_docs(await page.locator(SR + "[data-read]").inner_text())]
    for t in WALK[skin]:
        await open_screen(page, skin, t)
        await page.wait_for_timeout(900)
        opened.append(await open_a_document(page))
        await page.wait_for_timeout(1200)
        counts.append(n_docs(await page.locator(SR + "[data-read]").inner_text()))
    out["passive_counts"] = counts
    if counts[-1] <= counts[0] or len(set(counts)) < 3: F(f"passive capture did not grow with navigation: {counts}")
    full_keys = {re.sub(r"\s+", " ", d["text"]).strip()[:200] for d in base_b["result"]["docs"]}
    live = json.loads(await page.evaluate("document.getElementById('__librarian_live').textContent"))
    got_keys = {re.sub(r"\s+", " ", d["text"]).strip()[:200] for d in live["docs"]}
    out["passive_docs"] = len(got_keys)
    if not got_keys <= full_keys: F(f"passive documents not found in the full read: {len(got_keys - full_keys)}")
    await page.close()
    await sw.evaluate("async () => { await chrome.storage.local.set({ settings: { activeCrawl: true, autoNext: true } }); }")

    # 7. forget: the path is deleted
    page = await new_tab(pa); await press(page); await read_result(page)
    await page.locator(SR + "[data-teach]").click(); await doctor_walk(page, skin)
    await page.locator(SR + "[data-teach-finish]").click(); await page.wait_for_selector(SR + "[data-forget]", state="attached", timeout=120000)
    await page.locator(SR + "[data-forget]").click()
    await page.wait_for_selector(SR + "[data-teach]", state="attached", timeout=10000)
    store = await sw.evaluate("chrome.storage.local.get(null)")
    if any(k.startswith("recipe:") for k in store): F("forget left the recipe in storage")
    await page.close()
    return out


async def check_terms(base, cell, pid, gt_dir, shots):
    out = {"cell": ":".join(map(str, cell)), "terms": pid, "fail": []}
    try: return await _check_terms(base, cell, pid, gt_dir, shots, out)
    except Exception as e: out["fail"].append(f"{type(e).__name__}: {str(e)[:160]}"); return out


async def _check_terms(base, cell, pid, gt_dir, shots, out):
    """the rules screen: teach a local lab name from the unrecognised list, see it read with the right values and marked, survive a
    reload (stored per site, names only), remove it; add and remove a unit term; the 'seen but not shown' list opens its sources"""
    skin, level, mess = cell
    ctx, sw = EXT["ctx"], EXT["sw"]
    F = out["fail"].append
    SR = "#librarian-host >> "
    info = json.load(urllib.request.urlopen(f"{base}/__eval/{pid}"))["patient"]
    gt = json.load(open(f"{gt_dir}/{pid}/patient.json"))["ground_truth"]["labs"]
    await sw.evaluate("async () => { await chrome.storage.local.clear(); }")

    async def fresh():
        for old in list(ctx.pages):
            if old.url.startswith(base): await old.close()
        page = await ctx.new_page()
        await e2e.open_patient(page, base, skin, info, level)
        await page.bring_to_front()
        await sw.evaluate("async (pat) => { const [t] = await chrome.tabs.query({ active: true, url: pat }); await globalThis.librarianClick(t.id); }", base + "/*")
        await read_result(page)
        return page
    live = lambda page: page.evaluate("JSON.parse(document.getElementById('__librarian_live').textContent)")
    async def settle(page, cond, what, t=15000):
        for _ in range(t // 250):
            if await page.evaluate(cond): return True
            await page.wait_for_timeout(250)
        F(f"timeout: {what}"); return False
    ok_value = lambda r: any(g["test"] == r["test"] and abs(g["value"] - r["value"]) <= 0.03 * abs(g["value"]) + 0.011 and (
        (r["precision"] == "day" and g["date"] == r["date"]) or (r["precision"] == "month" and g["date"][:7] == r["date"]) or (r["precision"] == "window" and r["lo"] <= g["date"] <= r["hi"])) for g in gt)

    page = await fresh()
    before = await live(page)
    n_unk = before["unknown"]; n_na = sum(1 for r in before["labs"] if r["test"] == "sodium")
    out["unknown_before"] = n_unk
    li = page.locator(SR + "[data-unknown]").filter(has=page.locator("[data-term-from='natrium' i]")).first
    if not await li.count(): F("no 'this is…' control on the unrecognised 'Natrium'"); return out
    alias = await li.locator("[data-term-from]").get_attribute("data-term-from")
    await li.locator("select").select_option("sodium")
    await li.locator("[data-term-from]").evaluate("e => e.click()")
    await settle(page, "(() => { const r = JSON.parse(document.getElementById('__librarian_live').textContent); return r.labs.some(x => x.userTerm); })()", "rows from the new term")
    after = await live(page)
    mine = [r for r in after["labs"] if r["userTerm"]]
    out["rows_from_term"] = len(mine); out["unknown_after"] = after["unknown"]
    if not mine: F("no lab rows read through the new term")
    if any(r["test"] != "sodium" for r in mine): F("a term row of another test")
    bad = [r for r in mine if not ok_value(r)]
    if bad: F(f"{len(bad)} wrong values read through the term: {bad[:2]}")
    if after["unknown"] >= n_unk: F("the unrecognised list did not shrink")
    if not await page.locator(SR + "[data-mine=sodium]").count(): F("no 'your term' mark on the sodium row")
    msg = await page.locator(SR + "[data-section=unknown] >> [role=status]").inner_text() if await page.locator(SR + "[data-section=unknown] >> [role=status]").count() else ""
    if "נשמר" not in msg: F(f"no saved message: {msg[:40]}")
    store = await sw.evaluate("chrome.storage.local.get(null)")
    tkeys = [k for k in store if k.startswith("terms:")]
    if len(tkeys) != 1: F(f"stored terms keys: {list(store)}")
    else:
        t = store[tkeys[0]]
        if t != {"v": 1, "labs": {alias: "sodium"}, "nephroUnits": []}: F(f"stored terms: {t}")
        flat = json.dumps(store, ensure_ascii=False)
        if info.get("fake_id", "@@") in flat or re.search(r"\d{5,}", flat): F("patient data in storage")
    if shots: await page.screenshot(path=f"{shots}/terms_1_added.png")

    # an invalid term is refused with a reason, nothing stored
    await page.locator(SR + "[data-section=rules] > summary").evaluate("e => e.click()")
    await page.locator(SR + "[data-keep=alias]").fill("בדיקה 12/03")
    await page.locator(SR + "[data-keep=test]").select_option("potassium")
    await page.locator(SR + "[data-term-add]").evaluate("e => e.click()")
    await page.wait_for_timeout(300)
    err = await page.locator(SR + "[data-section=rules] >> .err").inner_text() if await page.locator(SR + "[data-section=rules] >> .err").count() else ""
    if "תאריך" not in err: F(f"an invalid term was not refused: {err[:40]}")
    if len((await sw.evaluate("chrome.storage.local.get(null)"))[tkeys[0]]["labs"]) != 1: F("an invalid term was stored")

    # a unit term: add, shown, stored; remove
    await page.locator(SR + "[data-keep=unit]").fill("מרפאת כליות ולחץ דם")
    await page.locator(SR + "[data-unit-add]").evaluate("e => e.click()")
    await page.wait_for_timeout(400)
    if (await sw.evaluate("chrome.storage.local.get(null)"))[tkeys[0]]["nephroUnits"] != ["מרפאת כליות ולחץ דם"]: F("unit term not stored")
    if not await page.locator(SR + "[data-unit-remove]").count(): F("unit term not listed")
    if not await page.locator(SR + "[data-doctypes] >> li").count(): F("document types not listed")
    if shots: await page.screenshot(path=f"{shots}/terms_2_rules.png")
    await page.locator(SR + "[data-unit-remove]").first.evaluate("e => e.click()")
    await page.wait_for_timeout(400)
    if (await sw.evaluate("chrome.storage.local.get(null)"))[tkeys[0]]["nephroUnits"]: F("unit term not removed")

    # survives a reload: the next reading of this site uses it from the start
    page = await fresh()
    again = await live(page)
    if sum(1 for r in again["labs"] if r["userTerm"]) != len(mine): F("the term was not applied after a reload")

    # remove it: back to unrecognised
    await page.locator(SR + "[data-section=rules] > summary").evaluate("e => e.click()")
    await page.locator(SR + f"[data-term-remove='{alias}']").evaluate("e => e.click()")
    await settle(page, "(() => { const r = JSON.parse(document.getElementById('__librarian_live').textContent); return !r.labs.some(x => x.userTerm); })()", "term rows gone after removal")
    gone = await live(page)
    if gone["unknown"] != n_unk or sum(1 for r in gone["labs"] if r["test"] == "sodium") != n_na: F("removing the term did not restore the reading")

    # seen but not shown: each item opens its source
    nu = page.locator(SR + "[data-notused] button[data-src]")
    out["not_used"] = await nu.count()
    if out["not_used"]:
        await page.locator(SR + "[data-section=notused] > summary").evaluate("e => e.click()")
        await nu.first.evaluate("e => e.click()")
        if not await page.locator(SR + "[data-viewer] mark").count(): F("a 'not shown' item did not open its source")
        await page.locator(SR + "[data-viewer] [data-close]").evaluate("e => e.click()")
    await page.close()
    return out


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="B:2:3"); ap.add_argument("--pids", default="P001")
    ap.add_argument("--ext", default=None, help="path of an unpacked TEST build: run the panel through the extension instead of the bookmarklet")
    ap.add_argument("--patients", default="patients"); ap.add_argument("--shots", default=None); ap.add_argument("--port", type=int, default=8700)
    ap.add_argument("--m2", action="store_true", help="also test reset, re-read and patient change (extension only)")
    ap.add_argument("--inject-failures", action="store_true")
    ap.add_argument("--m3", action="store_true", help="path teaching, auto-population of the next patient, incremental fill, check-offs, passive-only, forget (extension only)")
    ap.add_argument("--terms", action="store_true", help="the rules screen: add / refuse / persist / remove terms (extension only; use --patients data/test, which has held-out lab names)")
    a = ap.parse_args()
    cells = [(c.split(":")[0].upper(), int(c.split(":")[1]), int(c.split(":")[2])) for c in a.cells.split(",")]
    results = []
    async with async_playwright() as pw:
        global EXT
        if a.ext:   # Chrome 137+ ignores --load-extension in branded builds: use Playwright's bundled Chromium, new headless mode
            import tempfile
            ctx = await pw.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="libext_"), headless=False, viewport={"width": 1500, "height": 950}, executable_path=_chromium(),
                args=["--headless=new", f"--disable-extensions-except={a.ext}", f"--load-extension={a.ext}"])
            sw = ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event("serviceworker")
            EXT = {"ctx": ctx, "sw": sw}; browser = ctx
        else:
            browser = await pw.chromium.launch(channel="chrome", headless=True)
        for i, cell in enumerate(cells):
            srv = e2e.start_server(cell[1], cell[2], a.port + i, 0.03, 600, f"/private/tmp/claude-501/s/583075905689/scratchpad/pc_logs{i}", 1, a.patients)
            try:
                if a.terms:
                    for pid in a.pids.split(","):
                        r = await check_terms(f"http://127.0.0.1:{a.port + i}", cell, pid, str(e2e.ROOT / a.patients), a.shots)
                        results.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
                    continue
                if a.m3:
                    r = await check_m3(f"http://127.0.0.1:{a.port + i}", cell, a.pids.split(","), a.shots)
                    results.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
                    continue
                for pid in a.pids.split(","):
                    r = await check(browser, f"http://127.0.0.1:{a.port + i}", cell, pid, a.shots, a.m2, a.inject_failures)
                    results.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
            finally:
                srv.kill()
        await browser.close()
    bad = [r for r in results if r["fail"]]
    print(f"\n{len(results) - len(bad)}/{len(results)} panels passed; items clicked: {sum(r.get('items', 0) for r in results)}")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":   # importable: the demo recorder reuses the helpers
    asyncio.run(main())
