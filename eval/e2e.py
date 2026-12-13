#!/usr/bin/env python3
"""End-to-end runs: SimEMR (any skin / level / mess) + the bookmarklet in real Chrome, then dump what the extractor produced.

  .venv/bin/python eval/e2e.py --cells A:0:0,B:2:3 --n 20 --out eval/e2e_out
  .venv/bin/python eval/e2e.py --cells B:3:3 --latency-scale 1 --idle-first 610 --out eval/e2e_full

A cell is SKIN:LEVEL:MESS. For every patient a fresh browser context is used (fresh SimEMR session), the patient is opened the way a user
would (search, click), the bookmarklet is run, and the in-memory result is read out. Scoring is done by eval/score_e2e.mjs against /__eval/<PID>.
"""
import argparse
import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
EXT_PORT = 8099
sys.path.insert(0, str(ROOT / "extractor"))
from serve import BOOKMARKLET  # noqa: E402  (the exact text of the bookmark, so the test runs what a user would click)


def bookmarklet_js():
    return (BOOKMARKLET % EXT_PORT).replace("javascript:", "", 1)


def pick_patients(n, seed=7):
    pids = sorted(p.name for p in (ROOT / "patients").iterdir() if re.fullmatch(r"P\d+", p.name))
    return sorted(random.Random(seed).sample(pids, n))


def start_server(level, mess, port, scale, idle, logdir, seed, patients="patients"):
    cmd = [str(ROOT / ".venv/bin/python"), str(ROOT / "simemr/server.py"), "--patients", str(ROOT / patients), "--level", str(level),
           "--mess", str(mess), "--seed", str(seed), "--eval", "--port", str(port), "--latency-scale", str(scale),
           "--idle-timeout", str(idle), "--logdir", str(logdir)]
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/login", timeout=1).read()
            return p
        except Exception:
            time.sleep(0.1)
    p.kill()
    raise RuntimeError(f"server on {port} did not start")


def gt_file(base, pid):
    """Ground truth from /__eval/<PID>; document metadata (date, type) comes from the patients folder because /__eval does not carry it."""
    ev = json.load(urllib.request.urlopen(f"{base}/__eval/{pid}"))
    local = json.load(open(ROOT / "patients" / pid / "patient.json"))
    docs = [{"doc_id": d["doc_id"], "date": d["date"], "doc_type": d["doc_type"], "text": d["text"], "spans": ev["spans"].get(d["doc_id"], [])}
            for d in local["documents"]]
    return {"ground_truth": ev["ground_truth"], "documents": docs, "patient": ev["patient"]}


async def open_patient(page, base, skin, info, level):
    await page.goto(f"{base}/{skin.lower()}/?q={urllib.parse.quote(info['fake_id'])}", wait_until="domcontentloaded")
    if "/login" in page.url:
        await page.fill("input[name=user]", "demo")
        await page.fill("input[name=pass]", "demo")
        await page.keyboard.press("Enter")
        await page.wait_for_load_state("domcontentloaded")
    await page.locator("a", has_text=f"{info['first_name']} {info['last_name']}").first.click()
    await page.wait_for_load_state("domcontentloaded")


async def run_patient(browser, base, ext, cell, pid, out, idle_first, timeout_s):
    skin, level, mess = cell
    info = json.load(urllib.request.urlopen(f"{base}/__eval/{pid}"))["patient"]
    ctx = await browser.new_context()
    page = await ctx.new_page()
    origins = {}
    page.on("request", lambda r: origins.__setitem__(urllib.parse.urlparse(r.url).netloc, origins.get(urllib.parse.urlparse(r.url).netloc, 0) + 1))
    rec = {"pid": pid, "cell": f"{skin}:{level}:{mess}"}
    try:
        await open_patient(page, base, skin, info, level)
        cookies_before = sorted(c["name"] for c in await ctx.cookies())
        if idle_first:
            await asyncio.sleep(idle_first)                                 # let the real idle timeout expire before the crawl starts
        await page.evaluate("window.__librarianOpts = {credentials: {user: 'demo', pass: 'demo'}}")
        t0 = time.time()
        await page.evaluate(bookmarklet_js())
        await page.wait_for_function("window.__librarian && window.__librarian.status !== 'running'", timeout=timeout_s * 1000, polling=250)
        rec["wall_s"] = round(time.time() - t0, 2)
        rec.update(await page.evaluate("""() => { const L = window.__librarian; if (L.status !== 'done') return {error: L.error};
          const r = L.result; return {pred: r.pred, crawl: r.crawl, timing: r.timing, scans: r.scans.length,
            docs: r.docs.map(d => ({id: d.id, url: d.url, text: d.text}))}; }"""))
        rec["storage"] = await page.evaluate("""async () => ({ls: localStorage.length, ss: sessionStorage.length,
          idb: (indexedDB.databases ? (await indexedDB.databases()).length : 0)})""")
        rec["cookies_added"] = sorted(set(c["name"] for c in await ctx.cookies()) - set(cookies_before))
        rec["origins"] = origins
        rec["gt"] = gt_file(base, pid)
        stats = json.load(urllib.request.urlopen(f"{base}/__debug/stats"))["patients"][pid]
        rec["server_requests"] = stats["requests"]
    except Exception as e:                                                  # keep going: a failed patient is data too
        rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        await ctx.close()
    cdir = Path(out) / rec["cell"].replace(":", "_")
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / f"{pid}.json").write_text(json.dumps(rec, ensure_ascii=False))
    return rec


async def run_cell(pw, cell, pids, port, args, parallel):
    skin, level, mess = cell
    logdir = Path(args.out) / "_logs" / f"{skin}_{level}_{mess}"
    srv = start_server(level, mess, port, args.latency_scale, args.idle_timeout, logdir, args.seed)
    base = f"http://127.0.0.1:{port}"
    browser = await pw.chromium.launch(channel="chrome", headless=True)
    sem = asyncio.Semaphore(parallel)
    results = []

    async def one(i, pid):
        async with sem:
            r = await run_patient(browser, base, f"127.0.0.1:{EXT_PORT}", cell, pid, args.out, args.idle_first if i == 0 else 0, args.timeout)
            results.append(r)
            print(f"  {skin}:{level}:{mess} {pid} {'ERR ' + r['error'] if 'error' in r else str(r.get('crawl', {}).get('requests')) + ' req ' + str(r['wall_s']) + 's'}", flush=True)
    try:
        await asyncio.gather(*(one(i, p) for i, p in enumerate(pids)))
    finally:
        await browser.close()
        srv.kill()
    return results


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", required=True, help="comma list of SKIN:LEVEL:MESS, or 'all'")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--out", default="eval/e2e_out")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--latency-scale", type=float, default=0.0)
    ap.add_argument("--idle-timeout", type=float, default=600)
    ap.add_argument("--idle-first", type=float, default=0, help="seconds to sit idle (after opening the patient, before the crawl) for the first patient")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per patient")
    ap.add_argument("--parallel", type=int, default=3, help="patients at once within a cell")
    ap.add_argument("--cells-parallel", type=int, default=4)
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--pids", help="override the patient list")
    args = ap.parse_args()
    cells = [(s, int(l), int(m)) for s in "ABC" for l in range(5) for m in (0, 3)] if args.cells == "all" else \
        [(c.split(":")[0].upper(), int(c.split(":")[1]), int(c.split(":")[2])) for c in args.cells.split(",")]
    pids = args.pids.split(",") if args.pids else pick_patients(args.n)
    args.out = str(ROOT / args.out) if not os.path.isabs(args.out) else args.out
    csem = asyncio.Semaphore(args.cells_parallel)
    t0 = time.time()
    async with async_playwright() as pw:
        async def go(i, cell):
            async with csem:
                print(f"cell {cell} start", flush=True)
                await run_cell(pw, cell, pids, args.port + i, args, args.parallel)
        await asyncio.gather(*(go(i, c) for i, c in enumerate(cells)))
    print(f"done in {time.time() - t0:.0f}s -> {args.out}")


if __name__ == "__main__":
    asyncio.run(main())
