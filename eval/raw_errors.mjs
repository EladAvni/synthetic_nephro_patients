// Raw-text mode, error classification per predicted lab (same classes as score_e2e): node eval/raw_errors.mjs <dir> [PID,...]
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { labErrors } from './score_e2e.mjs';
const dir = process.argv[2], only = process.argv[3]?.split(',');
const tot = { ok: 0, wrong_value: 0, wrong_date: 0, spurious: 0 };
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
  if (only && !only.includes(pid)) continue;
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
  const e = labErrors(pred, f.ground_truth);
  tot.ok += e.ok;
  for (const k of ['wrong_value', 'wrong_date', 'spurious']) { tot[k] += e[k].length; for (const p of e[k]) console.log(pid, k, p.test, p.value, p.date ?? `${p.lo}..${p.hi}`, p.precision, p.sources.map((s) => `${s.doc}:${s.docType}`).join(',')); }
}
console.log(JSON.stringify(tot));
