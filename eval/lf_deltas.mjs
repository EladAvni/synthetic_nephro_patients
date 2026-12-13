// Before/after on the long-form sets (and dev/test as the regression check). Runs two extractor trees on the same patients.
// usage: node eval/lf_deltas.mjs <old tree root> [--md]
//   old tree root: a copy of the repo's extractor/ and eval/ as they were before the change (same layout)
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

const root = resolve(new URL('..', import.meta.url).pathname);
const oldRoot = resolve(process.argv[2]);
const split = JSON.parse(readFileSync(`${root}/model/splits/longform_split.json`, 'utf8'));
const SETS = [
  ['dev', 'data/dev', null], ['test', 'data/test', null],
  ['long-form train (developed on)', 'patients_longform', split.train],
  ['long-form test (held out)', 'patients_longform', split.test],
  ['long-form LLM-written (held out)', 'patients_longform_llm', null],
  ['long-form seed 7001 (held out)', 'model/data/lf7001', null],
];

async function tree(dir) {
  const imp = (p) => import(pathToFileURL(`${dir}/${p}`).href);
  const [{ buildPatient }, S, E] = await Promise.all([imp('extractor/patient.mjs'), imp('eval/score.mjs'), imp('eval/score_e2e.mjs')]);
  return { buildPatient, ...S, labErrors: E.labErrors };
}
const T = { before: await tree(oldRoot), after: await tree(root) };

function run(t, dir, only) {
  const C = t.newCounts(); const err = { wrong_value: 0, wrong_date: 0, spurious: 0 };
  for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
    if (only && !only.includes(pid)) continue;
    const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
    const pred = t.buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
    t.scorePatient(C, pred, f);
    const e = t.labErrors(pred, f.ground_truth); for (const k in err) err[k] += e[k].length;
  }
  const s = t.summarize(C);
  const m = Object.values(C.mention).reduce((a, x) => ({ n: a.n + x.n, found: a.found + x.found, date: a.date + x.date }), { n: 0, found: 0, date: 0 });
  return { patients: s.patients, p: s.labs.p, r: s.labs.r, pred: s.labs.pred, ...err, mentions: m.n, missed: m.n - m.found, mentionDateWrong: m.found - m.date,
    unk: s.unknown.items, unkReal: s.unknown.real };
}
const f3 = (x) => (typeof x === 'number' && !Number.isInteger(x) ? x.toFixed(4) : String(x));
const rows = [['Lab precision', 'p'], ['Lab recall', 'r'], ['Lab rows emitted', 'pred'], ['Rows with a wrong value', 'wrong_value'], ['Rows with a wrong date (value right)', 'wrong_date'],
  ['Rows matching no true lab', 'spurious'], ['Annotated mentions', 'mentions'], ['Mentions missed', 'missed'], ['Mentions read, date wrong', 'mentionDateWrong'],
  ['UNKNOWN items', 'unk'], ['  of which real lab values', 'unkReal']];
for (const [name, rel, only] of SETS) {
  const dir = `${root}/${rel}`;
  if (!existsSync(dir)) { console.log(`\n### ${name}: ${rel} not found`); continue; }
  const b = run(T.before, dir, only), a = run(T.after, dir, only);
  console.log(`\n### ${name}  (${a.patients} patients, ${rel})\n\n| | Before | After | Δ |\n|---|---|---|---|`);
  for (const [label, k] of rows) {
    const d = a[k] - b[k];
    console.log(`| ${label} | ${f3(b[k])} | ${f3(a[k])} | ${d === 0 ? '' : (d > 0 ? '+' : '') + f3(Number.isInteger(d) ? d : +d.toFixed(4))} |`);
  }
}
