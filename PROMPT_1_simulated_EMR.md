# Prompt for Claude Code #1: build a simulated legacy hospital EMR

Paste everything below the line into Claude Code, in a folder that contains `generate_patients.py` and the `patients/` folder.

---

## Goal

Build **SimEMR**: a local web application that imitates a *legacy, browser-based hospital record system* and serves the synthetic patients in `patients/`. It is a test bed: later, a browser-side extractor (a bookmarklet) will run inside it and try to gather a patient's context. SimEMR must make that **realistically hard**, and the difficulty must be adjustable.

All data is fictional. Do not imitate any real EMR vendor, hospital, logo or product name. Use the fictional names that are already in the data (for example "גליל-ים (סימולציה)").

## Input data

- `patients/<PID>/patient.json` contains:
  - `patient`: name, fake ID, sex, birth date
  - `documents[]`: `doc_id`, `date`, `department`, `doc_type` (nephrology_visit, lab_report, discharge_letter, clinic_note, imaging_report, family_doctor_note, ed_note), `text`, `spans`
  - `ground_truth`: labs, medications, diagnoses, events
- `patients/index.csv`: one row per patient.
- `generate_patients.py --n N --seed S --out DIR` can produce more patients. Support any patient folder.

**The UI must never show or send `ground_truth` or `spans`.** Expose them only through a separate endpoint, `/__eval/<PID>`, which is enabled only with the flag `--eval`. The extractor will be scored against it.

## Tech constraints

- No build step and no external CDNs or fonts. Use Python standard library (or plain Node) for the server, and plain HTML/CSS/JS for the pages.
- Run with one command: `python3 simemr/server.py --patients patients --skin A --level 2 --seed 1 [--eval]`.
- Be deterministic for a given seed: the same layout, pagination and latencies.
- Display Hebrew correctly (RTL, mixed with English and numbers).

## Three "vendor skins" (different legacy systems)

The extractor must not overfit to one layout, so build three distinct systems that share the same data:

- **Skin A, "circa 2005":** a `<frameset>` or iframes with a left navigation frame, a top patient banner and a content frame. Table-based layout, `<font>` tags and inline styles. Navigation uses `?pid=...&doc=...` query URLs. Some documents open with `window.open` in popups.
- **Skin B, "circa 2012 portal":** tabs (Summary / Visits / Labs / Imaging / Letters / Meds). Content loads by XHR on tab click. Lists are paginated (10 per page) and newest first. Long letters are collapsed behind "הצג עוד".
- **Skin C, "hybrid":** an accordion timeline, a cumulative lab grid (tests × dates, scrolled horizontally, with some values only in tooltips), and a modal viewer for documents. Opaque session tokens appear in the URLs instead of the PID.

All skins need:

- A patient search page (by name / fake ID)
- A patient banner
- A **cumulative lab view** that uses each vendor's own test names and units. Do not normalize them: "Creatinine", "קריאטינין" and "CREAT" in µmol/L stay separate rows.
- A medication list
- A diagnosis list

## Difficulty levels (`--level 0..4`, cumulative)

0. Everything for the patient on one long page (sanity baseline).
1. Separate pages or tabs per document type.
2. Pagination, collapsed sections, and a default date filter of "last 3 months" that must be changed to see older data.
3. Frames or iframes, popups, lazy loading on scroll, random latency of 200–1500 ms per request, and a session timeout after 10 idle minutes with a fake re-login (test user `demo` / `demo`).
4. About 15% of documents are shown only as images (render the text to PNG on the server, like scanned letters). DOM ids are unstable between sessions. Some lab values appear only in tooltips or `title` attributes. Text in some documents has random extra whitespace or line breaks.

## Instrumentation

- Log every page or XHR request per session to `logs/`, so we can measure how many requests or clicks a "manual" review of a patient takes.
- Add `/__debug/stats` (enabled only with `--eval`), which shows the number of documents, labs and requests per patient.

## Deliverables

- `simemr/` with the server, skins and README.
- `tests/`: a Playwright smoke test per skin and level. It opens a patient, reaches the oldest document and the lab grid, and checks that `ground_truth` never appears in any HTML or XHR response.
- A short `DESIGN.md` describing how each level makes extraction harder.

Work in small steps: get skin B at level 0–1 working end to end first, then add levels, then skins A and C.
