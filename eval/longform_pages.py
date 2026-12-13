#!/usr/bin/env python3
"""Structure check on long-form letters (no scoring): for each raw document, did the crawler read every page of it?
A page is "read" if its distinctive text (the footer line 'Page k of n' / 'עמוד k מתוך n') appears in some crawled document.
   .venv/bin/python eval/longform_pages.py --cells B:2:3,A:2:3,C:2:3 --pids P001,P002 --patients patients_longform"""
import argparse, asyncio, json, re, sys, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402

FOOT = re.compile(r"[—-]\s*(?:Page (\d+) of (\d+)|עמוד (\d+) מתוך (\d+))\s*[—-]")

def chrome():
    import glob, os
    return sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium-*/chrome-mac-arm64/*.app/Contents/MacOS/*")), key=lambda p: int(re.search(r"chromium-(\d+)", p).group(1)))[-1]

async def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cells", default="B:2:3"); ap.add_argument("--pids", default="P001"); ap.add_argument("--patients", default="patients_longform"); ap.add_argument("--port", type=int, default=8780)
    a = ap.parse_args(); bad_total = 0
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=chrome())
        for i, c in enumerate(a.cells.split(",")):
            skin, level, mess = c.split(":"); skin = skin.upper(); port = a.port + i
            srv = e2e.start_server(int(level), int(mess), port, 0.0, 600, "/private/tmp/claude-501/s/583075905689/scratchpad/lf_logs", 1, a.patients)
            base = f"http://127.0.0.1:{port}"
            try:
                for pid in a.pids.split(","):
                    info = json.load(urllib.request.urlopen(f"{base}/__eval/{pid}"))["patient"]
                    raw = json.load(open(e2e.ROOT / a.patients / pid / "patient.json"))["documents"]
                    page = await b.new_page(); await e2e.open_patient(page, base, skin, info, int(level))
                    await page.evaluate("window.__librarianOpts = {credentials: {user: 'demo', pass: 'demo'}}")
                    await page.evaluate(e2e.bookmarklet_js())
                    await page.wait_for_function("window.__librarian && window.__librarian.status !== 'running'", timeout=600000, polling=200)
                    res = await page.evaluate("window.__librarian.result.docs.map(d => d.text)")
                    err = await page.evaluate("window.__librarian.error")
                    blob = "\n".join(res)
                    multi = [d for d in raw if "\f" in d["text"]]
                    miss = []; total_pages = 0
                    for d in multi:
                        pages = d["text"].split("\f"); total_pages += len(pages)
                        for k, pg in enumerate(pages):
                            probe = re.sub(r"\s+", " ", pg).strip()
                            probe = probe[-60:] if len(probe) > 60 else probe        # the end of the page: footer and the last words
                            if probe not in re.sub(r"\s+", " ", blob): miss.append((d["doc_id"], k + 1, len(pages)))
                    bad_total += len(miss)
                    print(f"{skin}:{level}:{mess} {pid}: raw docs {len(raw)} ({len(multi)} multi-page, {total_pages} pages) | crawled docs {len(res)} | pages missing {len(miss)}{' ERR ' + err if err else ''}  {miss[:6]}", flush=True)
                    await page.close()
            finally: srv.kill()
        await b.close()
    sys.exit(1 if bad_total else 0)
asyncio.run(main())
