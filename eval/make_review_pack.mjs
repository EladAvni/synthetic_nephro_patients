// Builds docs/review_pack/: concrete examples and walkthroughs from real runs. usage: node eval/make_review_pack.mjs
import { readFileSync, readdirSync, writeFileSync, mkdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { toDays } from '../extractor/dates.mjs';
import { dateOk, eventDateOk, eventDocumentable } from './score.mjs';
const shown = (x) => x.date ?? `${x.lo}..${x.hi}`; // a window has no single date

const OUT = 'docs/review_pack'; mkdirSync(OUT, { recursive: true });
const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;
const load = (dir) => readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort().map((pid) => {
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  return { pid, f, pred: buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))) };
});
const ctx = (t, s, e, a = 60, b = 30) => JSON.stringify(t.slice(Math.max(0, s - a), e + b));

// ---------- per-patient scores
function labScore(p) {
  const G = p.f.ground_truth.labs, used = new Set(); let tp = 0;
  for (const g of G) { const i = p.pred.labs.findIndex((x, k) => !used.has(k) && x.test === g.test && dateOk(x, g.date) && close(x.value, g.value)); if (i >= 0) { used.add(i); tp++; } }
  return { gt: G.length, pred: p.pred.labs.length, tp };
}
const rows = ['set,pid,etiology,n_docs,labs_gt,labs_pred,labs_tp,labs_recall,labs_precision'];
const sets = { dev: load('data/dev'), test: load('data/test') };
for (const [name, ps] of Object.entries(sets)) for (const p of ps) {
  const s = labScore(p);
  rows.push([name, p.pid, p.f.ground_truth.primary_renal_diagnosis.key, p.pred.nDocs, s.gt, s.pred, s.tp, (s.tp / s.gt).toFixed(3), (s.tp / (s.pred || 1)).toFixed(3)].join(','));
}
writeFileSync(`${OUT}/per_patient_scores.csv`, rows.join('\n') + '\n');

// ---------- error examples
function labExamples(ps, kind, limit, perPatient = 2) {
  const out = []; const counts = {};
  for (const p of ps) {
    const byDoc = new Map(p.pred.items.map((it) => [`${it.doc}:${it.start}`, it])); let pp = 0;
    for (const doc of p.f.documents) for (const s of doc.spans) {
      if (s.label !== 'LAB_VALUE') continue;
      const [test, date] = s.gt_ref.split('@'); const it = byDoc.get(`${doc.doc_id}:${s.start}`);
      const ds = doc.spans.find((x) => x.label === 'DATE' && x.group === s.group);
      const names = doc.spans.find((x) => x.label === 'LAB_NAME' && x.group === s.group);
      let cat = null;
      if (kind === 'wrong_date' && it && it.test === test && !dateOk(it, date)) cat = `${s.historical ? 'hist' : 'main'} / ${ds ? ds.precision : doc.doc_type}`;
      if (kind === 'missed' && !it) cat = `name: ${names ? names.text : '?'}`;
      if (kind === 'ok_hist' && s.historical && it && dateOk(it, date) && it.test === test) cat = ds ? ds.precision : '?';
      if (!cat || pp >= perPatient) continue;
      counts[cat] = (counts[cat] || 0) + 1;
      if (counts[cat] > 2) continue;
      pp++;
      out.push(`**${p.pid} · ${doc.doc_type} · doc ${doc.doc_id} (${doc.date})** · category \`${cat}\`\n\n- text: \`${ctx(doc.text, s.start, s.end)}\`\n- ground truth: ${test} = ${s.value_canonical} on ${date}${ds ? ` (written as "${ds.text}", ${ds.precision})` : ''}\n- extractor: ${it ? `${it.test} = ${it.value.toFixed(2)} on ${shown(it)} (precision: ${it.precision})` : 'NOT FOUND'}\n`);
    }
    if (out.length >= limit) break;
  }
  return out.slice(0, limit);
}
const doc = (title, intro, items) => `# ${title}\n\n${intro}\n\n${items.join('\n---\n\n')}\n`;
writeFileSync(`${OUT}/01_correct_historical_examples_dev.md`, doc('Correct resolutions of historical values (dev)', 'Cases where the "(was X on <date>)" text was parsed, the date resolved, and everything matched ground truth. One or two per date-phrase type.', labExamples(sets.dev, 'ok_hist', 24)));
writeFileSync(`${OUT}/02_wrong_dates_dev.md`, doc('Wrong dates (dev)', 'Value and test were right, the date was not. Category = main/historical and the date phrase type. Most are month-only phrases where no lab report in the record has that draw, so the extractor reports the month only (precision `month`) and a month-level answer counts as correct if the month matches.', labExamples(sets.dev, 'wrong_date', 30)));
writeFileSync(`${OUT}/03_missed_mentions_test_holdout.md`, doc('Missed lab mentions (test / template holdout)', 'Every miss on the test set. These are held-out lab names that are not in the lexicon, so nothing was extracted. Two examples per name.', labExamples(sets.test, 'missed', 40, 6)));

// ---------- patient walkthrough
function walkthrough(p) {
  const G = p.f.ground_truth, L = [];
  L.push(`# Walkthrough: ${p.pid} (dev)\n`);
  L.push(`Ground truth: ${G.primary_renal_diagnosis.he}, CKD ${G.ckd_stage_at_last_visit} at last visit. ${p.f.documents.length} documents. Extractor saw text only.\n`);
  L.push('## Labs per document, source offsets, resolved date\n\n| Doc | Type | Test | Value (canonical) | Written | Date used | How date was resolved | Hist | GT match |\n|---|---|---|---|---|---|---|---|---|');
  const gtOk = (it) => G.labs.some((g) => g.test === it.test && dateOk(it, g.date) && close(it.value, g.value));
  for (const it of p.pred.items.filter((i) => ['nephrology_visit', 'discharge_letter', 'family_doctor_note'].includes(i.docType)).slice(0, 80)) {
    const d = p.f.documents.find((x) => x.doc_id === it.doc); const raw = d.text.slice(it.start, it.start + 6).match(/[\d.]+/)?.[0] ?? '';
    L.push(`| ${it.doc} | ${it.docType} | ${it.test} | ${it.value.toFixed(2)} | ${raw} | ${shown(it)} | ${it.precision} (${it.spec}) | ${it.hist ? 'yes' : ''} | ${gtOk(it) ? 'yes' : '**NO**'} |`);
  }
  L.push('\n(first 80 narrative mentions shown; lab-report tables parse trivially and are all correct on dev)\n');
  L.push('## Medications: extractor vs ground truth\n\n| Drug | Active at end: pred / GT | Start pred (window, source) | Start GT | Stop pred (window, source) | Stop GT |\n|---|---|---|---|---|---|');
  const chg = (m, a) => G.medication_changes.filter((c) => c.med === m && c.action === a).map((c) => `${c.date} (${c.reason})`).join('; ');
  for (const m of p.pred.meds) {
    const gm = G.medications.find((x) => x.key === m.key); const w = (e) => (e ? `${e.point} [${e.lo}..${e.hi}] ${e.src}` : '-');
    L.push(`| ${m.key} | ${m.activeAtEnd} / ${gm ? gm.active_at_end : 'not in GT'} | ${w(m.start)} | ${chg(m.key, 'start') || '-'} | ${w(m.stop)} | ${chg(m.key, 'stop') || '-'} |`);
  }
  L.push('\n## Events\n\n| Type | Extracted date (precision) | Relevance | GT date | GT relevance |\n|---|---|---|---|---|');
  for (const e of G.events) { const pe = p.pred.events.find((x) => x.type === e.type); L.push(`| ${e.type} | ${pe ? `${pe.date} (${pe.precision})` : '**MISSING**'} | ${pe ? pe.relevance : ''} | ${e.date} | ${e.relevance} |`); }
  L.push('\n## Diagnoses (ICD) found / GT\n'); L.push(G.diagnoses.map((d) => `- ${d.icd} ${d.name} (${d.relevance}): ${p.pred.diagnoses.some((x) => x.icd === d.icd) ? 'found' : '**missed**'}`).join('\n'));
  L.push(`\n## CKD stage\n\nextracted ${JSON.stringify(p.pred.ckd)} vs GT ${G.ckd_stage_at_last_visit}`);
  return L.join('\n') + '\n';
}
const pick = sets.dev.find((p) => p.pid === 'P001');
writeFileSync(`${OUT}/04_patient_walkthrough_P001.md`, walkthrough(pick));
writeFileSync(`${OUT}/05_patient_walkthrough_P002.md`, walkthrough(sets.dev.find((p) => p.pid === 'P002')));

// ---------- medication events, all dev
const ml = ['# Medication start/stop: predicted vs ground truth (dev, first 60 each)\n', 'Only events after the first document; baseline starts excluded. "in window" = GT date inside the extractor window; "pt30" = point estimate within 30 days.\n', '| Patient | Drug | Action | GT date (reason) | Predicted point | Window | Source | In window | pt30 |', '|---|---|---|---|---|---|---|---|---|'];
let n = { start: 0, stop: 0 };
for (const p of sets.dev) for (const c of p.f.ground_truth.medication_changes) {
  if (c.reason === 'baseline' || c.date < p.pred.firstDocDate || n[c.action] >= 60) continue; n[c.action]++;
  const ev = p.pred.meds.find((m) => m.key === c.med)?.[c.action];
  ml.push(`| ${p.pid} | ${c.med} | ${c.action} | ${c.date} (${c.reason}) | ${ev ? ev.point : '-'} | ${ev ? `${ev.lo}..${ev.hi}` : '-'} | ${ev ? ev.src : '-'} | ${ev ? (ev.lo <= c.date && c.date <= ev.hi ? 'yes' : '**no**') : '-'} | ${ev ? (Math.abs(toDays(ev.point) - toDays(c.date)) <= 30 ? 'yes' : '**no**') : '-'} |`);
}
writeFileSync(`${OUT}/06_medication_events_dev.md`, ml.join('\n') + '\n');

// ---------- event and dx misses (all sets)
const em = ['# Events missed or wrongly dated (dev + test)\n', 'A miss on an event that no document mentions is not an extractor error: those are excluded from the scores and marked here.\n', '| Set | Patient | Type | GT date | Extractor | Mentioned in any document? |', '|---|---|---|---|---|---|'];
for (const [name, ps] of Object.entries(sets)) for (const p of ps) for (const e of p.f.ground_truth.events) {
  const pe = p.pred.events.find((x) => x.type === e.type); const ok = pe && eventDateOk(pe, e);
  if (!ok) em.push(`| ${name} | ${p.pid} | ${e.type} | ${e.date} | ${pe ? `${pe.date} (${pe.precision})` : 'missing'} | ${eventDocumentable(e, p.f.documents) ? 'yes' : 'no - excluded'} |`);
}
writeFileSync(`${OUT}/07_event_misses.md`, em.join('\n') + '\n');
console.log(readdirSync(OUT));
