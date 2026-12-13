# How each level makes extraction harder

Levels are cumulative. "All skins" means the same mechanism in A, B and C; the markup differs per skin.

| Level | Added difficulty |
|---|---|
| 0 | Baseline. One long page per patient: banner, diagnoses, meds, cumulative lab grid, every document. Skin chrome and markup still differ (A: tables + `<font>`; B: divs; C: cards, `<br>` text). |
| 1 | Content is split by document type: A uses a frameset (banner / nav / main); B uses tabs whose content arrives by XHR; C uses accordion panels (content already in the DOM but collapsed). The page no longer contains the whole record. |
| 2 | Keyset pagination (10 per page), long letters (> 900 chars) collapsed behind "הצג עוד" (tail hidden in the DOM), and a default date filter of the last 3 months that must be widened to see older data. Skin A/B grids also page 10 date columns at a time. Skin C loads panel content only when expanded. |
| 3 | Frames/iframes (B and C show documents in an iframe; A puts the lab grid in an iframe), popups (A: about half the documents open with `window.open`, no usable `href`), lazy loading on scroll (lists and lab-grid rows via IntersectionObserver instead of pager links; collapsed letter tails fetched on click), deterministic 200-1500 ms latency per request, login wall and a 10-minute idle timeout (XHR gets 401, pages redirect to `/login`; test user `demo`/`demo`). |
| 4 | About 15% of documents are PNG scans (no text in the DOM or in any response). DOM ids are per-session random. About 25% of lab cells show only a dot, with the value in a `title` attribute. About 35% of text documents get random extra spaces and line breaks (which also breaks table alignment in lab reports). |

## The mess layer (`--mess`, independent of `--level`)

The point: the extractor must not trust the UI for anything (labels, widgets, markup, structure). Cumulative.

| Mess | What changes |
|---|---|
| 1 | Free text outside the documents: a system banner on every page, a sanitized sidebar/footer snippet, and nurse / secretary / patient-quote comments (about 25% of list rows are followed by one; about 40% of document views have 1-2 below the body). Half have a label ("הערת אחות"), half none. Mixed Hebrew/English, typos, odd dates. |
| 2 | Per-record markup variants (chosen by seed + record, so no single selector fits): meds and diagnoses as `<div>`, one-row nested tables, unclosed `<p>`/`<font>`, `<span>` runs with `&nbsp;`, names split across spans; document list rows in 5 layouts; lab row headers as `<th>`, `<td><b>`, split spans; lab cells with `&nbsp;`, `<div>` pairs, or the flag in its own span. |
| 3 | Hostile widgets: the date filter is not always a `<select>` (4 variants per skin and seed: select, plain links, a custom div dropdown, a free-text "from date" box accepting dd/mm/yyyy, d.m.yy and yyyy-mm-dd). About a third of links become `<span>`s with `data-x` / `onclick` and no href. Stray unclosed tags are left in some rows. |

Corpus text is filler: it never states labs, drugs or diagnoses, so it cannot contradict `ground_truth`.

## Always on, per skin ("vendor" traits)

- **A (2005):** frameset, `?pid=&doc=` URLs, tables, `<font>`. Popups from level 3.
- **B (2012):** tabs and XHR fragments, newest-first lists, "show more".
- **C (hybrid):** opaque per-session tokens instead of PID and document ids in URLs (a token from another session returns 410),
  accordion timeline by year, modal viewer, a horizontally scrolled lab grid where about 15% of cells hold the value only in a tooltip, rows with the reference range in `title`.

## Realism notes

- Three lab vendors with their own test names (Hebrew, English, abbreviations) and units, so "Creatinine", "קריאטינין", "CREAT" and
  "Cr" in mg/dL or µmol/L stay separate rows. Rows are keyed by (lab, name as written, unit).
- Meds/diagnoses show the latest nephrology visit's lists; the rest of the history is in free text.
- Latency is deterministic: the same seed and URL give the same delay. Which documents are scans, noisy or popups depends on the seed and document id.
