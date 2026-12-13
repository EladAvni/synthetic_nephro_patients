// Paraphrase set, raw-text mode, ONE run: original / terse / verbose / codeswitch side by side, with miss causes.
// usage: node eval/run_paraphrase.mjs patients_paraphrase [--json out.json]
// Nothing here changes the extractor. Labs and medications are the headline numbers; events and diagnoses are indicative only
// (a rewrite can add clinical words that the ground truth does not contain).
import { readFileSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { matchName } from '../extractor/labs.mjs';
import { newCounts, scorePatient, summarize, dateOk } from './score.mjs';
import { labErrors } from './score_e2e.mjs';

const root = process.argv[2];
const STYLES = ['original', 'terse', 'verbose', 'codeswitch'].filter((s) => existsSync(`${root}/${s}`));
const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;
const clip = (s, n = 28) => s.replace(/\s+/g, ' ').trim().slice(0, n);
const PURE_SEP = /^[\s:=\-–.>()|…,;]*$/;

/** Why was this ground-truth lab mention not recovered correctly? One short key per miss. */
function labCause(doc, s, it, test, date) {
  const nameSpan = doc.spans.find((x) => x.label === 'LAB_NAME' && x.group === s.group);
  const name = nameSpan ? nameSpan.text : '?';
  if (it && it.test === test) { // found, but not right
    if (!close(it.value, s.value_canonical)) return `wrong value (unit/format): ${clip(s.text, 14)}`;
    if (!dateOk(it, date)) { const ds = doc.spans.find((x) => x.label === 'DATE' && x.group === s.group); return `date not resolved: ${ds ? ds.precision : 'no date span'}`; }
    return 'other';
  }
  if (it && it.test.startsWith('?')) return `name not in lexicon (surfaced as UNKNOWN): ${clip(it.test.slice(1), 22)}`;
  if (it) return `read as another test: ${test} -> ${it.test}`;
  if (!nameSpan) return 'no name span';
  const gap = doc.text.slice(nameSpan.end, s.start);
  const known = !!matchName(name.toLowerCase());
  if (!known) return `name not in lexicon: ${clip(name.toLowerCase(), 22)}`;
  if (!PURE_SEP.test(gap)) return `words between name and value: "${clip(gap, 24)}"`;
  return `known name, not extracted (gap "${clip(gap, 10)}")`;
}

function run(style) {
  const dir = `${root}/${style}`;
  const C = newCounts(), causes = {}, errs = { ok: 0, wrong_value: 0, wrong_date: 0, spurious: 0 };
  const medCauses = {};
  let unknown = 0, docs = 0, t0 = Date.now(), patients = 0;
  const wrongList = [];
  for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
    const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
    const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))); // text only
    scorePatient(C, pred, f); patients++; docs += f.documents.length;
    const e = labErrors(pred, f.ground_truth);
    errs.ok += e.ok;
    for (const k of ['wrong_value', 'wrong_date', 'spurious']) { errs[k] += e[k].length; if (k === 'wrong_value') for (const p of e[k]) wrongList.push({ pid, test: p.test, value: p.value, date: p.date ?? `${p.lo}..${p.hi}`, src: p.sources[0].text }); }
    unknown += pred.items.filter((i) => i.test.startsWith('?')).length;
    // lab mention misses
    const byDoc = new Map(pred.items.map((it) => [`${it.doc}:${it.start}`, it]));
    for (const doc of f.documents) for (const s of doc.spans) {
      if (s.label !== 'LAB_VALUE') continue;
      const [test, date] = s.gt_ref.split('@');
      const it = byDoc.get(`${doc.doc_id}:${s.start}`);
      if (it && it.test === test && close(it.value, s.value_canonical) && dateOk(it, date)) continue;
      const key = labCause(doc, s, it, test, date);
      (causes[key] ||= { n: 0, ex: `${pid} ${doc.doc_id}: …${clip(doc.text.slice(Math.max(0, s.start - 40), s.end + 12), 60)}` }).n++;
    }
    // medication misses (active at end)
    const pAct = new Set(pred.meds.filter((m) => m.activeAtEnd).map((m) => m.key));
    for (const m of f.ground_truth.medications.filter((x) => x.active_at_end)) if (!pAct.has(m.key)) {
      const sp = f.documents.flatMap((d) => d.spans.filter((x) => x.label === 'DRUG' && x.drug === m.key)).pop();
      const k = `active med missed: ${m.key}${sp ? ` (written "${clip(sp.text, 20)}")` : ' (never written)'}`;
      (medCauses[k] ||= { n: 0, ex: pid }).n++;
    }
    for (const k of pAct) if (!f.ground_truth.medications.some((m) => m.active_at_end && m.key === k)) (medCauses[`active med invented: ${k}`] ||= { n: 0, ex: pid }).n++;
  }
  const S = summarize(C);
  const top = (o) => Object.entries(o).sort((a, b) => b[1].n - a[1].n).slice(0, 10).map(([cause, v]) => ({ cause, n: v.n, example: v.ex }));
  const missTotal = Object.values(causes).reduce((a, v) => a + v.n, 0);
  return { style, patients, documents: docs, seconds: (Date.now() - t0) / 1000,
    labs: { p: S.labs.p, r: S.labs.r, f1: S.labs.f1, gt: S.labs.gt, pred: S.labs.pred, tp: S.labs.tp },
    mention: S.mentions, valueWhenFound: undefined,
    wrongValue: errs.wrong_value, wrongDate: errs.wrong_date, spurious: errs.spurious, wrongValueList: wrongList.slice(0, 20),
    unknownItems: unknown,
    meds: { p: S.meds.p, r: S.meds.r, f1: S.meds.f1 }, medStart: S.medStart, medStop: S.medStop,
    events: { r: S.events.r, p: S.events.p, relevanceAcc: S.events.relevanceAcc }, diagnoses: S.diagnoses, ckd: S.ckdStageAcc,
    labMentionMisses: missTotal, topLabMissCauses: top(causes), topMedMissCauses: top(medCauses) };
}

const R = Object.fromEntries(STYLES.map((s) => [s, run(s)]));
const j = process.argv.indexOf('--json'); if (j > 0) writeFileSync(process.argv[j + 1], JSON.stringify(R, null, 1));
const f3 = (x) => (typeof x === 'number' ? x.toFixed(3) : String(x));
console.log('style        patients docs  labP    labR    wrongVal wrongDate UNK  medsP  medsR  medsF1 startWin stopWin  evR(ind) dxR(ind)');
for (const s of STYLES) { const r = R[s]; console.log(`${s.padEnd(12)} ${String(r.patients).padStart(5)} ${String(r.documents).padStart(5)} ${f3(r.labs.p)}  ${f3(r.labs.r)}  ${String(r.wrongValue).padStart(7)} ${String(r.wrongDate).padStart(8)} ${String(r.unknownItems).padStart(4)}  ${f3(r.meds.p)}  ${f3(r.meds.r)}  ${f3(r.meds.f1)}  ${f3(r.medStart.recallWindow)}   ${f3(r.medStop.recallWindow)}   ${f3(r.events.r)}    ${f3(r.diagnoses.recall)}`); }
for (const s of STYLES) { console.log(`\n== ${s}: top lab miss causes (of ${R[s].labMentionMisses} missed mentions)`); for (const c of R[s].topLabMissCauses) console.log(`  ${String(c.n).padStart(4)}  ${c.cause}`); console.log(`  -- medication`); for (const c of R[s].topMedMissCauses.slice(0, 5)) console.log(`  ${String(c.n).padStart(4)}  ${c.cause}`); }
