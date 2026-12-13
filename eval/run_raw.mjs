// Phase 0 "raw text" mode: run the extractor on each patient's document texts and score against ground truth.
// usage: node eval/run_raw.mjs data/dev [--limit N] [--json out.json]
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { newCounts, scorePatient, summarize } from './score.mjs';

const dir = process.argv[2];
const lim = process.argv.includes('--limit') ? Number(process.argv[process.argv.indexOf('--limit') + 1]) : Infinity;
const outIdx = process.argv.indexOf('--json');
const C = newCounts();
const t0 = Date.now();
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort().slice(0, lim)) {
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))); // text only: no spans, no metadata
  scorePatient(C, pred, f);
}
const S = summarize(C);
S.seconds = (Date.now() - t0) / 1000;
if (outIdx > 0) writeFileSync(process.argv[outIdx + 1], JSON.stringify(S, null, 1));
console.log(JSON.stringify(S, null, 1));
