# Librarian extension: design (draft, nothing built yet)

Goal: the organizer panel as a Chrome/Edge extension on the hospital EMR. Serverless, nothing leaves the browser, no patient data stored.
This replaces the dev setup (SimEMR + `extractor/serve.py` + a `127.0.0.1` bookmarklet). The extraction and panel code is reused as is.

## 1. Constraints
- No server, no network calls except to the EMR the doctor already has open.
- Patient data lives in page memory only, and is gone on reset, patient change or tab close.
- Only a learned *recipe* (section 6) may be stored, and it must contain no patient data.
- Works with the EMR's own session: no credentials stored, no auto-login on real SSO.
- Read-only: GET requests only, unless the doctor confirms otherwise.
- Hebrew RTL UI. A navigation aid, not clinical decision support (footer stays).

## 2. Architecture (Manifest V3)
| Part | Role |
|---|---|
| `manifest.json` | host permission for the EMR origin(s) only (no `<all_urls>`); `activeTab`, `storage` |
| content script | mounts the panel (existing `panel.mjs`, shadow DOM), runs crawl + extraction in the tab |
| page-world hook (injected) | wraps `fetch`/`XMLHttpRequest` to *observe* responses the doctor's own navigation triggers (passive capture) |
| service worker | toolbar button, badge, settings; holds no patient data |
| options page | thresholds defaults, recipe list (view / export / delete), "forget everything" |
| bundle | one file built from `extractor/*.mjs` + `drugs.json` + `dx.json` inlined (no runtime `fetch` of data files) |

Reuse: `crawler.mjs`, `patient.mjs`, `labs.mjs`, `dates.mjs`, `clinical.mjs`, `lexicon.mjs`, `locate.mjs`, `panel*.mjs`.
The one change in the bundle: `clinical.mjs` reads its JSON from the bundle instead of `fetch`/`fs`.

## 3. Capture: active + passive, merged
- **Active** (today's crawler): discover and fetch documents by URL, concurrency 2, retries, backoff.
- **Passive** (new): the page-world hook records every response that the shape detector (`isDocText`) recognises as document text, keyed by URL.
  Whatever the doctor opens is therefore always captured, even when the EMR can't be crawled (POST navigation, view-state tokens, single-page apps).
- **Merge**: documents are de-duplicated by URL and text. The panel redraws incrementally as documents arrive (first values in seconds, not after the whole crawl).
- Passive-only mode is the fallback when active discovery finds nothing.

## 4. Safety checks the panel must show (not built yet)
1. **Patient identity guard.** Read the patient ID/name from the page (selectors from the recipe, or heuristics). Show it in the panel header. If it changes mid-crawl: abort, clear memory, and say so. Never mix two patients.
2. **Coverage line.** "N documents read, M failed, K scans not read." Failed or skipped requests are listed, not hidden.
3. **Staleness warning.** If any request failed, or a list was not paged to its end, mark "latest" values as *possibly not the newest* and show the date of the newest document read.
4. **Session loss.** On login redirect or 401: if credentials aren't injectable (real SSO), stop and tell the doctor to log in again. Resume keeps what was already read.

## 5. Buttons
- **Reset view**: clears the panel and all in-memory data for this tab; re-reads on next click.
- **Forget what I learned**: deletes the saved recipe for this EMR.
- **Teach me**: starts recording (section 6). A visible red "recording" banner shows while it runs.

## 6. Teach mode and the recipe
Recording (only after the doctor presses the button, only on EMR pages):
- watch requests the page makes while the doctor opens labs, visits, medications, filters and "next page";
- keep only structure: method, URL path/query as a *template* (patient and document IDs, dates replaced by slots), which responses held document text, how lists are paged or filtered, where the patient ID/name appear;
- discard bodies and all values immediately; nothing patient-specific is written down.

Recipe (JSON, per EMR origin, versioned):
```
{ "origin": "...", "v": 1, "learnedAt": "...",
  "patientId": { "from": "url|dom", "selector|param": "..." },
  "list":  [ { "tpl": "/labs?pid={PID}&page={N}", "next": "N+1", "stopWhen": "empty" } ],
  "doc":   [ { "tpl": "/doc?pid={PID}&id={DOC}", "kind": "text" } ],
  "scans": [ { "tpl": "/img/{ID}" } ] }
```
- Stored in `chrome.storage.local`, exportable, readable by IT. No names, IDs, values or dates.
- Used by the crawler as a first choice; heuristics fill gaps.
- Each run checks coverage against the recipe's expectation; if it drops, warn and fall back.
- Replay is GET only. A POST step is shown to the doctor and replayed only after confirmation.
- Teach on a rich chart (long history, many pages). Later sessions merge into the recipe.

## 7. Permissions, privacy, security
- Host permission limited to the EMR origin(s) the IT team lists. No remote code: everything is bundled.
- No analytics, no logging of content. Console logs carry counts only.
- Panel runs in a shadow root; the page can't read it. The page-world hook only forwards text to the content script via a private channel and never modifies responses.
- This changes one earlier rule ("keep nothing in storage"): patient data still never touches storage; only the recipe does. Needs your OK.
- Expect IT review: provide the file list, the permission list and a data-flow statement.

## 8. Scans and an optional model
Scans are about 15% of documents in SimEMR level 4 and are not read today. Options, in order:
1. Leave as is: list them as "not read" (current behaviour).
2. Local OCR (WASM, e.g. Tesseract with Hebrew) in the extension. Large download (tens of MB), slow, and needs a new accuracy measurement: OCR text feeds the same extractor, so wrong-value risk rises. Must be re-measured against the hard gate.
3. A small model in the browser (WebGPU). Heavier still. Not recommended before real samples exist.
No model is part of the extractor today.

## 9. Testing plan
- Reuse the current harness: Playwright loads the extension (`--load-extension`) instead of injecting the bookmarklet. The matrix (skins A/B/C × levels × mess) and the scored end-to-end run stay the same.
- New tests: patient switch mid-crawl; request failures (coverage and staleness line appear); session expiry with and without injectable login; passive-only mode (crawler disabled, doctor-style navigation); teach then replay (recipe contains no patient data: scan it for IDs/values); reset buttons.
- New SimEMR-independent skin **D** built from real, de-identified pages once available. This is the first real evidence on wrong-value rate.

## 10. Milestones
1. Bundle + manifest + toolbar button; panel works on SimEMR (parity with today). **Done** (see `extension/README.md`).
2. Reset buttons, identity guard, coverage and staleness line.
3. Passive capture and incremental redraw.
4. Teach mode and recipe replay.
5. Real-EMR recon (de-identified HAR/pages) → skin D → measure → fix what it shows.
6. Optional OCR, only if section 8 numbers justify it.

## 11. Decisions and open items
Decided:
- **Recipe storage: approved**, on the condition that it contains no patient data (IDs, names, values, dates). A test scans every saved recipe for these.
- **Browser: Chrome** for now (managed-profile, Edge and IT-push are not assumed).
- **Real pages: the user will provide de-identified pages or a HAR later.** Until then, sections 3 and 6 stay untested against a real EMR.

Open items (not blocking):
- **Audit records / document handling.** Unknown whether opening documents creates audit records in the real EMR, or whether the active crawl is acceptable (about 50 requests per patient). Revisit when real pages arrive; if it matters, limit the crawl or ask the doctor to confirm. Passive-only mode (section 3) is the fallback.
- Real EMR address pattern(s), HTTPS, and SSO/MFA.
- Scans and OCR (section 8): work on it only if needed.
