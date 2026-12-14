# Librarian (ספרן): one click from a cluttered EMR chart to a sourced summary

[![tests](https://github.com/EladAvni/synthetic_nephro_patients/actions/workflows/tests.yml/badge.svg)](https://github.com/EladAvni/synthetic_nephro_patients/actions/workflows/tests.yml)

A Chrome extension for nephrologists using a Hebrew, RTL, legacy hospital record system. It reads the whole patient chart in the
background: visits, lab reports in several vendor formats, letters, scans. It then shows a side panel with the kidney summary,
lab trends, medications and a renal timeline. **Every value links back to the exact text it came from.**

To build and test it without real patient data, the repo also contains **SimEMR**, a simulated legacy EMR with three different
"skins", deliberate mess (pagination, filters, frames, lazy loading, flaky responses), and generated patients annotated to
character-level ground truth.

![Librarian demo](demo/out/librarian_demo.gif)

*([mp4 version](demo/out/librarian_demo.mp4), 100 s.) All patients, names and ID numbers shown are synthetic.*

> **No real patient data was used anywhere in this project.** Every rule was developed, and every model trained and evaluated,
> on synthetic patients generated here. The model experiments start from a public pretrained text model (multilingual e5);
> all fine-tuning used synthetic data only.

---

## Results

The rule I held throughout: **a wrong value is worse than a missing one.** A value whose date can't be established is listed
as "found but not shown", with the reason. It is never given a guessed date.

Lab extraction, scored against character-level ground truth (`eval/score.mjs`):

| Set | Patients | Precision | Recall | Wrong-value rows | Wrong-date rows |
|---|---:|---:|---:|---:|---:|
| dev (developed on) | 200 | 1.000 | 0.999 | 0 | 0 |
| test (held out) | 100 | 1.000 | 0.945 | 0 | 0 |
| long-form, test split (held out) | 12 | 1.000 | 0.948 | 0 | 0 |
| long-form, LLM-written (held out) | 40 | 1.000 | 0.850 | 0 | 0 |
| long-form, new seed (held out) | 120 | 1.000 | 0.939 | 0 | 0 |

Long-form clinical items (held out): active medications F1 0.95, medication stop recall 1.00, renal events F1 0.97–1.00.

The long-form sets are multi-page letters with page furniture, narrative courses ("rose to 2.1 around 18/07"), copied-forward
history and relative dates. Before/after numbers and every change are in [`eval/LONGFORM_DELTAS.md`](eval/LONGFORM_DELTAS.md).

**Evaluation discipline:**
- Development used only the dev and train splits. Held-out sets were looked at only to diagnose a new wrong value.
- A one-shot paraphrase set is kept and has never been run.
- The previous extractor is kept in `eval/baseline/` and reproduces the old numbers exactly, so every delta can be regenerated.

## How it works

```mermaid
flowchart LR
  subgraph Chrome tab
    EMR[EMR pages] -->|crawler: follows the chart's own links, frames, paging| Docs[(documents, in memory)]
    Docs --> Ex[rules extractor]
    Ex --> P[patient model: labs, meds, events, diagnoses]
    P --> UI[side panel, shadow DOM, RTL]
    UI -->|click a value| Src[source viewer, text highlighted]
  end
  Recipe[(per-site recipe: URL shapes only)] -.-> EMR
  Terms[(per-site terms: names only)] -.-> Ex
```

- **Crawler** (`extractor/crawler.mjs`, `recipe.mjs`):
  - Reads the chart the way a doctor would: tabs, filters set to "all", pagination, frames.
  - The doctor can teach the way through an EMR once ("teach me"). After that, the next patient is read automatically, with no click. The saved recipe holds URL patterns only and is checked against live pages before it's saved.
  - It watches the page with a MutationObserver, never polling.
- **Extractor** (`extractor/labs.mjs`, `dates.mjs`, `patient.mjs`, `clinical.mjs`). Pure JS and deterministic: no model in the critical path.
  - **Number-first lab reading:** Hebrew and English names, one-letter Hebrew prefixes and unit conversion. Plausibility ranges are checked for every test.
  - **Dates by precision:** each date is a day, a month or a window. A day is never invented.
  - **Resolution across the chart:** each value's date is settled using the whole patient record. A value mentioned in a visit note is matched to the lab report it came from.
  - **Document types:** classified from several signals, each with a recorded reason. "Unknown" is a safe type.
- **Panel** (`extractor/panel.mjs`):
  - Summary (diagnosis, CKD stage, albuminuria), labs with sparklines and change, medications with kidney-relevant flags, and a timeline.
  - A checklist of what needs a human eye.
  - The rules screen: see every name it looks for, teach it a local lab name, and see how each document was classified.
- **Extension** (`extension/`). Manifest V3, with only `activeTab` and `scripting` permissions and no network calls of its own.
  - Storage holds only the recipe, the site's terms and two settings.
  - A test checks that no patient data ever reaches storage.
- **Model track** (`model/`): an experiment in whether a small in-browser model helps decide if an item is renal-relevant. ONNX/WASM benchmarks under CPU throttling, memory budgets and pruned-vocabulary e5. See [`model/M3_REPORT.md`](model/M3_REPORT.md) for the trade-offs. It is kept out of the extraction path on purpose.

## Repository map

| Path | What |
|---|---|
| `extractor/` | crawler, extractor, patient model, panel (shared by the extension and a bookmarklet) |
| `extension/` | Chrome MV3 extension: build script, content script, service worker |
| `simemr/` | the simulated legacy EMR: server, three skins, the mess layer, scanned documents |
| `generate_patients.py`, `longform/`, `paraphrase/` | synthetic patient generators: template, long-form and LLM-written letters, paraphrase test set |
| `patients*/`, `data/` | generated patients with ground truth ([format](docs/DATASET.md)) |
| `eval/` | scorer, unit tests, browser checks, before/after tools, baseline tree |
| `model/` | relevance model experiments and the in-browser benchmark |
| `demo/` | the scripted demo recording (`record_demo.py`) |
| `docs/` | design notes, the original build prompts, review pack, known SimEMR issues |

## Run it

```bash
# tests (Node 22+): extractor, scorer, panel, terms, regressions
node --test eval/*.test.mjs

# score the extractor on a set
node eval/run_raw.mjs data/dev

# SimEMR + the extension in a real browser
python3 -m venv .venv && .venv/bin/pip install playwright && .venv/bin/python -m playwright install chromium
cd extension && node build.mjs && cd ..        # needs bun; then chrome://extensions -> Load unpacked -> extension/dist
.venv/bin/python simemr/server.py --patients patients --level 2 --port 8090   # open http://127.0.0.1:8090/b/

# browser checks of the panel through the extension (all three skins)
cd extension && node build.mjs --test && cd ..
.venv/bin/python eval/panel_check.py --cells A:3:3,B:3:3,C:3:3 --ext extension/dist-test
```

## Scope

This is a navigation aid that helps a doctor find what is written in a chart faster. It is not a medical device and makes no
clinical decisions. All data in this repository is synthetic.
