// M0: rules-only baseline by error class. READ-ONLY use of ../extractor (buildPatient) and ../eval/score.mjs helpers.
// usage: node model/baseline.mjs <patients_dir> [--pids P001,P002,...] [--json out.json]
// For every item the rules emit (number token read as a lab value) it finds the annotated span at that offset and classifies:
//   true role (from spans)  x  outcome of the rules (correct / wrong_value / wrong_test / wrong_date / phantom / unnamed_surfaced)
// and counts GT lab values the rules never emitted (missed).
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { dateOk } from '../eval/score.mjs';

const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;

export function trueRole(s) {
  if (!s) return 'NO_SPAN';
  switch (s.label) {
    case 'LAB_VALUE': return s.historical || s.undated_baseline ? 'HISTORICAL_RESULT' : 'RESULT';
    case 'QUALITATIVE': return 'QUALITATIVE';
    case 'NEGATED_FINDING': return 'NEGATED_FINDING';
    case 'ORDERED_TEST': return 'ORDERED_TEST';
    case 'DOSE': case 'DOSE_EVENT': return 'DOSE_NOT_LAB';
    default: return 'OTHER'; // TITER, VITAL, DATE, ICD, CKD_STAGE, ...
  }
}

export function classifyItems(f, pred) {
  const out = [];
  const spansByDoc = new Map(f.documents.map((d) => [d.doc_id, d.spans]));
  const seen = new Set();
  for (const it of pred.items) {
    const spans = spansByDoc.get(it.doc) || [];
    const s = spans.find((x) => x.label === 'LAB_VALUE' && x.start === it.start) || spans.find((x) => x.start <= it.start && it.start < x.end);
    const role = trueRole(s);
    seen.add(`${it.doc}:${it.start}`);
    const named = !String(it.test).startsWith('?');
    let outcome;
    if (role === 'RESULT' || role === 'HISTORICAL_RESULT') {
      const gtrefs = s.gt_refs || (s.gt_ref ? [s.gt_ref] : []);
      if (!gtrefs.length) outcome = named ? 'phantom' : 'unnamed_surfaced'; // undated baseline: no dated GT entry to check
      else {
        const vals = s.values_canonical || [s.value_canonical];
        const ok = gtrefs.some((r, i) => { const [t, d] = r.split('@'); return it.test === t && close(it.value, vals[i] ?? vals[0]); });
        const testOk = gtrefs.some((r) => it.test === r.split('@')[0]);
        if (!named) outcome = 'unnamed_surfaced';
        else if (!testOk) outcome = 'wrong_test';
        else if (!ok) outcome = 'wrong_value';
        else { const d = gtrefs.find((r) => it.test === r.split('@')[0]).split('@')[1]; outcome = dateOk(it, d) ? 'correct' : 'wrong_date'; }
      }
    } else outcome = named ? 'phantom' : 'unnamed_surfaced'; // a non-lab thing read as a lab
    out.push({ doc: it.doc, start: it.start, role, outcome, test: it.test, value: it.value, hist: it.hist });
  }
  const missed = [];
  for (const d of f.documents) for (const s of d.spans) if (s.label === 'LAB_VALUE' && s.gt_ref && !seen.has(`${d.doc_id}:${s.start}`)) missed.push({ doc: d.doc_id, start: s.start, role: trueRole(s), test: s.test, doc_type: d.doc_type });
  return { out, missed };
}

if (process.argv[1].endsWith('baseline.mjs')) {
  const [dir] = process.argv.slice(2);
  const pi = process.argv.indexOf('--pids'); const only = pi > 0 ? new Set(process.argv[pi + 1].split(',')) : null;
  const ji = process.argv.indexOf('--json');
  const tab = {}; const miss = {}; let n = 0;
  for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
    if (only && !only.has(pid)) continue;
    const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
    const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))); // text only
    const { out, missed } = classifyItems(f, pred);
    n++;
    for (const o of out) { const k = `${o.role}|${o.outcome}`; tab[k] = (tab[k] || 0) + 1; }
    for (const m of missed) { const k = `${m.role}|${m.doc_type}`; miss[k] = (miss[k] || 0) + 1; }
  }
  const res = { dir, patients: n, emitted: tab, missed: miss };
  if (ji > 0) writeFileSync(process.argv[ji + 1], JSON.stringify(res, null, 1));
  console.log(JSON.stringify(res, null, 1));
}
