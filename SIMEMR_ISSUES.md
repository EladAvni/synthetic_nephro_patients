# SimEMR issues found while building the crawler / end-to-end runs

SimEMR was **not modified**. Everything below is a finding to be fixed in SimEMR (or consciously kept as realism).

## 1. Skin B, levels >= 2: lab reports beyond the first page cannot be reached (real bug)

- **Where:** `simemr/skin_b.py`, `list_tab()` and `tab_html()` (the "דוחות בודדים" view of the lab tab).
- **What happens:** `/b/x/<PID>/tab/labs?range=all&view=reports` lists the first 10 lab reports. Its "הבא ›" link is built from `base = /b/x/<PID>/tab/labs` and
  `range` / `after` only, so it is `/b/x/<PID>/tab/labs?range=all&after=<cursor>`. Without `view=reports` the server returns the cumulative lab **grid**
  (with a row cursor) instead of page 2 of the reports. The same happens to the range `<select>` of that view (it resets to the grid) and, at level 3, to the lazy
  `data-lazy` base (`...&more=1` without `view=reports`).
- **Effect:** with more than 10 lab reports (e.g. P001 has 12), the oldest lab reports are not reachable through any link of skin B. Crawled document recall in
  B at levels 2-3 is 0.986 (5 of 367 documents in the 20-patient sample), lab recall 0.991 instead of 0.999. Skins A and C do not have the problem.
- **Fix:** carry `view=reports` into the pager links, the select base and the lazy base.

## 2. `/__eval/<PID>` carries no document metadata

- `/__eval/<PID>` returns `patient`, `ground_truth` and `spans` keyed by document id, but not each document's `date` and `doc_type`. The scorer needs both
  (to decide whether a medication change or event is documentable), so the end-to-end harness reads them from `patients/<PID>/patient.json`.
- **Fix (optional):** add `documents: [{doc_id, date, doc_type}]` to the `/__eval` payload so a scorer needs only the endpoint.

## 3. Observations that are not bugs (kept for the record)

- The filter widget variant is chosen per skin **and seed** (`H(seed, "filter", skin) % 4`). With seed 1 skin A always gets the plain `<select>`, B and C the custom dropdown.
  Covering the "links" and "free-text date box" variants needs other seeds (2 and 3 do); the end-to-end report runs mess 3 with seeds 1-4.
- Level-4 whitespace noise changes single spaces into line breaks inside words' neighbourhood (`add_noise`), which is the intended hard case; it made the extractor's
  phrase patterns and name matching whitespace-tolerant. It is not a SimEMR defect.
- A list row's link text in skin A contains only the date; the document type is in the neighbouring cell. The crawler therefore reads the row text, not the link text.
