// Which lab-name strings were missed (mention level)? usage: node eval/missed_names.mjs data/test
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
const dir = process.argv[2], miss = {}, tot = {};
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x))) {
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const got = new Set(buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))).items.map((i) => `${i.doc}:${i.start}`));
  for (const doc of f.documents) {
    const names = new Map(doc.spans.filter((s) => s.label === 'LAB_NAME').map((s) => [s.group, s.text]));
    for (const s of doc.spans) if (s.label === 'LAB_VALUE' && !s.historical) {
      const n = names.get(s.group); tot[n] = (tot[n] || 0) + 1;
      if (!got.has(`${doc.doc_id}:${s.start}`)) miss[n] = (miss[n] || 0) + 1;
    }
  }
}
const rows = Object.entries(miss).sort((a, b) => b[1] - a[1]);
console.log('missed mentions:', rows.reduce((a, r) => a + r[1], 0), 'of', Object.values(tot).reduce((a, b) => a + b, 0));
for (const [n, c] of rows.slice(0, 25)) console.log(String(c).padStart(5), '/', String(tot[n]).padStart(5), JSON.stringify(n));
