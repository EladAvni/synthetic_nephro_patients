// Error dump for analysis: node eval/errors.mjs data/dev <kind> [limit]
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
const [dir, kind, lim = '15'] = process.argv.slice(2);
let n = 0;
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort().slice(0, 40)) {
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
  const G = f.ground_truth;
  if (kind === 'dxfp') {
    const g = new Set(G.diagnoses.map((d) => d.icd));
    for (const d of pred.diagnoses) if (!g.has(d.icd) && n++ < +lim) console.log(pid, d.icd, d.name, d.relevance, d.firstSeen);
  }
  if (kind === 'date' || kind === 'value') {
    const byDoc = new Map(pred.items.map((it) => [`${it.doc}:${it.start}`, it]));
    for (const doc of f.documents) for (const s of doc.spans) {
      if (s.label !== 'LAB_VALUE') continue;
      const [test, date] = s.gt_ref.split('@');
      const it = byDoc.get(`${doc.doc_id}:${s.start}`);
      const bad = kind === 'value' ? (!it || it.test !== test || Math.abs(it.value - s.value_canonical) > 0.03 * s.value_canonical + 0.011) : (it && it.test === test && it.date !== date);
      if (bad && n++ < +lim) {
        const ds = doc.spans.find((x) => x.label === 'DATE' && x.group === s.group);
        console.log(pid, doc.doc_type, doc.date, '|', JSON.stringify(doc.text.slice(Math.max(0, s.start - 45), s.end + 25)), '\n    gt', test, date, s.value_canonical, ds ? `[${ds.precision}] ${ds.text}` : '', '\n    pred', it ? `${it.test} ${it.date} ${it.value.toFixed(2)} ${it.precision}` : 'MISSING');
      }
    }
  }
}
