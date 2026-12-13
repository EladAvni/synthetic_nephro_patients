// Noise sensitivity: extract from the crawled (noisy) texts and from the original texts of the same documents, list what differs.
// usage: node eval/noise_diff.mjs eval/e2e_out/A_4_0 [PID,...]
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
const dir = process.argv[2], only = process.argv[3]?.split(',');
const k = (t) => t.replace(/\s+/g, ' ').trim();
const sig = (l) => `${l.test}|${l.value.toFixed(2)}|${l.precision}|${l.date ?? l.lo + '..' + l.hi}`;
let diffs = 0;
for (const f of readdirSync(dir).filter((x) => /^P\d+\.json$/.test(x)).sort()) {
  const rec = JSON.parse(readFileSync(`${dir}/${f}`, 'utf8'));
  if (only && !only.includes(rec.pid)) continue;
  const clean = rec.docs.map((d) => { const g = rec.gt.documents.find((x) => k(x.text) === k(d.text)); return g && { id: d.id, text: g.text }; }).filter(Boolean);
  const a = new Set(buildPatient(clean).labs.map(sig)), b = new Set(buildPatient(rec.docs.map((d) => ({ id: d.id, text: d.text }))).labs.map(sig));
  for (const x of b) if (!a.has(x)) { diffs++; console.log(rec.pid, 'NOISY-ONLY', x); }
  for (const x of a) if (!b.has(x)) { diffs++; console.log(rec.pid, 'CLEAN-ONLY', x); }
}
console.log('differences:', diffs);
