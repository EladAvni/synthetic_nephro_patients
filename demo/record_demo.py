"""Records the demo video: SimEMR (synthetic patients only) + the Librarian Chrome extension, driven by real clicks, with captions.

usage:  .venv/bin/python demo/record_demo.py            ->  demo/out/librarian_demo.mp4  and  demo/out/librarian_demo.gif
needs:  the TEST build (cd extension && node build.mjs --test), Playwright's Chromium, ffmpeg.

Everything on screen is synthetic (SimEMR's generated patients, fictional names and ids). Captions are drawn into the page's own
document, bottom-left, away from the panel; a red ring marks each click.
"""
import asyncio, json, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
import e2e                                                    # noqa: E402  (SimEMR server + login helper)
from panel_check import _chromium, doctor_walk, read_result   # noqa: E402
from playwright.async_api import async_playwright             # noqa: E402

OUT = ROOT / "demo" / "out"
EXT = ROOT / "extension" / "dist-test"
PORT, SKIN, LEVEL, MESS = 8790, "B", 2, 1
W, H = 1280, 800
SR = "#librarian-host >> "
PATIENTS = "data/test"                      # the held-out set: it has local lab names the lexicon does not know (for the terms part)
FIRST, NEXT = "P002", "P003"

CAPTION_JS = """(t) => {
  let c = document.getElementById('demo-cap');
  if (!c) { c = document.createElement('div'); c.id = 'demo-cap'; document.documentElement.append(c);
    c.style.cssText = 'position:fixed;left:22px;bottom:22px;max-width:740px;z-index:2147483646;background:rgba(18,28,44,.9);color:#fff;'
      + 'font:600 21px/1.4 -apple-system,Segoe UI,Arial,sans-serif;padding:12px 18px;border-radius:10px;direction:ltr;text-align:left;'
      + 'box-shadow:0 6px 24px rgba(0,0,0,.35);transition:opacity .25s;pointer-events:none'; }
  c.style.opacity = t ? '1' : '0'; if (t) c.innerHTML = t;
}"""
RING_JS = """([x, y]) => {
  const r = document.createElement('div');
  r.style.cssText = `position:fixed;left:${x - 22}px;top:${y - 22}px;width:44px;height:44px;border:4px solid #e53935;border-radius:50%;`
    + 'z-index:2147483647;pointer-events:none;transition:transform .55s ease-out,opacity .55s ease-out;transform:scale(.4);opacity:1';
  document.documentElement.append(r);
  requestAnimationFrame(() => { r.style.transform = 'scale(1.25)'; r.style.opacity = '0'; });
  setTimeout(() => r.remove(), 700);
}"""
TITLE = """<!doctype html><html><body style="margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#1d3557,#2c4f7c);
font-family:-apple-system,Segoe UI,Arial,sans-serif;color:#fff;text-align:center"><div>
<div style="font-size:54px;font-weight:700;letter-spacing:.5px">{title}</div>
<div style="font-size:26px;margin-top:18px;opacity:.95">{sub}</div>
<div style="display:inline-block;margin-top:30px;padding:10px 20px;border:2px solid #8fd19e;border-radius:999px;background:rgba(143,209,158,.14);font-size:21px;font-weight:600;color:#c9f2d2">{note}</div>
<div style="font-size:18px;margin-top:26px;opacity:.75">{foot}</div></div></body></html>"""
NOTE = "No real patient data anywhere: every rule was built and every model trained on synthetic patients only"


async def main():
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg is needed (brew install ffmpeg)")
    OUT.mkdir(parents=True, exist_ok=True)
    vids = Path(tempfile.mkdtemp(prefix="demo_vid_"))
    srv = e2e.start_server(LEVEL, MESS, PORT, 0.06, 900, str(vids / "logs"), 1, PATIENTS)
    base = f"http://127.0.0.1:{PORT}"
    info = {p: json.load(urllib.request.urlopen(f"{base}/__eval/{p}"))["patient"] for p in (FIRST, NEXT)}
    try:
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                tempfile.mkdtemp(prefix="demo_prof_"), headless=False, executable_path=_chromium(), viewport={"width": W, "height": H},
                record_video_dir=str(vids), record_video_size={"width": W, "height": H},
                args=["--headless=new", f"--disable-extensions-except={EXT}", f"--load-extension={EXT}", "--lang=he"])
            sw = ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event("serviceworker")
            await sw.evaluate("chrome.storage.local.clear()")
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            await run_story(page, sw, base, info)
            video = page.video
            await page.close()
            raw = Path(await video.path())
            await ctx.close()
    finally:
        srv.kill()
    mp4, gif = OUT / "librarian_demo.mp4", OUT / "librarian_demo.gif"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.6", "-i", str(raw), "-c:v", "libx264", "-preset", "slow", "-crf", "22",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                    "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    str(gif)], check=True)
    for f in (mp4, gif): print(f, f"{f.stat().st_size / 1e6:.1f} MB")


async def run_story(page, sw, base, info):
    cap = lambda t: page.evaluate(CAPTION_JS, t)
    hold = lambda s: page.wait_for_timeout(int(s * 1000))

    async def click(loc, real=True):
        await loc.scroll_into_view_if_needed()
        b = await loc.bounding_box()
        if b: await page.evaluate(RING_JS, [b["x"] + b["width"] / 2, b["y"] + b["height"] / 2])
        await hold(0.35)
        if real and b: await page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
        else: await loc.evaluate("e => e.dispatchEvent(new MouseEvent('click', { bubbles: true, composed: true }))")

    async def panel_scroll_to(sel, block="start"):
        await page.locator(SR + sel).first.evaluate(f"e => e.scrollIntoView({{behavior: 'smooth', block: '{block}'}})")
        await hold(0.9)

    async def press_toolbar():
        await page.evaluate(RING_JS, [W - 40, 14])
        await sw.evaluate("async (pat) => { const [t] = await chrome.tabs.query({ active: true, url: pat }); await globalThis.librarianClick(t.id); }", base + "/*")

    # 0. title
    await page.set_content(TITLE.format(title="Librarian · ספרן", sub="One click turns a cluttered nephrology EMR chart into an organized, sourced summary",
                                        note=NOTE, foot="Chrome extension · Hebrew RTL · runs entirely in the browser · demo on SimEMR, a simulated EMR"))
    await hold(5.5)

    # 1. the EMR as it is
    await e2e.open_patient(page, base, SKIN, info[FIRST], LEVEL)
    await hold(0.8)
    await cap("A simulated EMR with a synthetic patient: visits, lab reports, letters and scans spread over tabs, filters and pages.")
    await hold(2.5)
    await click(page.locator("a", has_text="מעבדה").first)
    await hold(2.2)

    # 2. one click
    await cap("One click on the toolbar button: the extension reads the whole chart in the background…")
    await press_toolbar()
    await page.wait_for_selector(SR + "[data-section]", timeout=60000)
    await hold(1.5)
    await cap("…the panel fills in as documents arrive, and the page moves aside instead of being covered.")
    await read_result(page, timeout=180000)
    await hold(1.5)

    # 3. summary and labs
    await panel_scroll_to("[data-section=header]")
    await cap("Summary first: kidney diagnosis, CKD stage, albuminuria (from the latest UACR), dialysis status.")
    await hold(3.5)
    await panel_scroll_to("[data-section=labs]")
    await cap("Labs: latest value, trend and change since the previous test, abnormal values in red.")
    await hold(3.5)

    # 4. sources
    await cap("Every value opens the document it came from, with the exact text highlighted.")
    await click(page.locator(SR + "[data-section=labs] [data-latest]").first)
    await page.wait_for_selector(SR + "[data-viewer] mark", timeout=10000)
    await hold(3.2)
    if await page.locator(SR + "[data-viewer] [data-next]").count():
        await cap("The same result written in several documents: step through all of them.")
        await click(page.locator(SR + "[data-viewer] [data-next]"))
        await hold(2.6)
    await click(page.locator(SR + "[data-viewer] [data-close]"))
    await hold(0.6)
    await cap("Each point on a trend line is a result too: click it to see where it was written.")
    await click(page.locator(SR + "[data-section=labs] [data-pt]").nth(2), real=False)
    await page.wait_for_selector(SR + "[data-viewer] mark", timeout=10000)
    await hold(2.8)
    await click(page.locator(SR + "[data-viewer] [data-close]"))

    # 5. meds, timeline, checklist
    await panel_scroll_to("[data-section=meds]")
    await cap("Active medications with kidney-relevant flags, recent starts and stops, and a timeline of renal events.")
    await hold(4)
    await panel_scroll_to("[data-section=checklist]")
    await cap("What needs a human eye becomes a checklist: unrecognised names, values not shown, safety flags.")
    await hold(1.5)
    if await page.locator(SR + "[data-section=checklist] input[data-check]").count():
        await click(page.locator(SR + "[data-section=checklist] input[data-check]").first)
    await hold(2.5)

    # 6. teach the path, next patient by itself
    await panel_scroll_to("[data-section=path]")
    await cap("Teach it the way through your EMR once: press “teach me” and open the screens you normally open…")
    await click(page.locator(SR + "[data-teach]"))
    await hold(1)
    await doctor_walk(page, SKIN)
    await panel_scroll_to("[data-section=path]")
    await cap("…every screen becomes a step. Finishing checks each step really returns documents, and saves only URL shapes (no patient data).")
    await hold(2.5)
    await click(page.locator(SR + "[data-teach-finish]"))
    await page.wait_for_selector(SR + "[data-recording]", state="detached", timeout=120000)
    await hold(2.5)
    await cap("Next patient: no click. The chart is read along the saved path, and the path's progress is shown step by step.")
    await e2e.open_patient(page, base, SKIN, info[NEXT], LEVEL)
    await page.evaluate(CAPTION_JS, "Next patient: no click. The chart is read along the saved path, and the path's progress is shown step by step.")
    await page.wait_for_selector(SR + "[data-section=path] [data-step]", timeout=60000)
    await hold(1.2)
    await panel_scroll_to("[data-section=path]")
    await read_result(page, timeout=180000)
    await hold(2.5)

    # 7. a local lab name: taught once, marked, still checked
    await panel_scroll_to("[data-section=unknown]")
    await page.evaluate(CAPTION_JS, "Lab names it does not know are listed, never guessed. Here “Kalium” is this site's word for potassium…")
    await hold(3.2)
    li = page.locator(SR + "[data-unknown]").filter(has=page.locator("[data-term-from='kalium' i]")).first
    if await li.count():
        await li.locator("select").scroll_into_view_if_needed()
        await li.locator("select").select_option("potassium")
        await hold(0.8)
        await cap("…say so once: the name is saved for this site (a name only), and the chart is re-organized at once.")
        await click(li.locator("[data-term-from]"))
        await hold(2)
        await panel_scroll_to("[data-mine]", block="center")
        await cap("Values read through your term are marked “your term”, and still pass the unit and plausibility checks.")
        await hold(3.8)

    # 8. the rules screen
    await page.locator(SR + "[data-section=rules] > summary").evaluate("e => e.scrollIntoView({behavior:'smooth', block:'start'})")
    await hold(0.6)
    await click(page.locator(SR + "[data-section=rules] > summary"))
    await hold(0.8)
    await cap("The rules screen: your terms, the clinic names that mean a nephrology visit, and how each document was classified.")
    await hold(4.5)
    await click(page.locator(SR + "[data-names] > summary"))
    await page.locator(SR + "[data-names]").evaluate("e => e.scrollIntoView({behavior:'smooth', block:'start'})")
    await cap("…and every lab name it searches for, built-in and yours.")
    await hold(3.5)

    # 9. end card
    await cap("")
    await page.set_content(TITLE.format(title="0 wrong values on every test set",
                                        sub="A value without a certain date is listed as “not shown”, never given a guessed one",
                                        note=NOTE, foot="All names and ID numbers shown are fictional · a navigation aid, not a medical device"))
    await hold(5.5)


if __name__ == "__main__":
    asyncio.run(main())
