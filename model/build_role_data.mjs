// Builds model-A examples: one row per item the rules emitted, with the context window and the TRUE role (from spans).
// usage: node model/build_role_data.mjs <name> <patients_dir> [--pids file.json:train|test]  -> model/data/role_<name>.jsonl
// Read-only on the extractor. The label comes from patient.json spans; the model never sees spans at inference time.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { classifyItems } from './baseline.mjs';

const [name, dir] = process.argv.slice(2);
const pi = process.argv.indexOf('--pids');
let only = null;
if (pi > 0) { const [file, part] = process.argv[pi + 1].split(':'); only = new Set(JSON.parse(readFileSync(file, 'utf8'))[part]); }
const rows = [];
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
  if (only && !only.has(pid)) continue;
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
  const res = classifyItems(f, pred);
  const texts = new Map(f.documents.map((d) => [d.doc_id, d]));
  for (const o of res.out) {
    const d = texts.get(o.doc), t = d.text;
    const m = /^\d+(?:[.,]\d+)?/.exec(t.slice(o.start));
    const end = o.start + (m ? m[0].length : 1);
    const clean = (s) => s.replace(/\s*\n\s*/g, ' ¶ ');
    rows.push({ set: name, pid, doc: o.doc, doc_type: d.doc_type, start: o.start, end, num: t.slice(o.start, end),
      left: clean(t.slice(Math.max(0, o.start - 110), o.start)), right: clean(t.slice(end, end + 50)),
      named: !String(o.test).startsWith('?'), hist: !!o.hist, test: o.test, role: o.role === 'NO_SPAN' ? 'OTHER' : o.role, outcome: o.outcome });
  }
}
writeFileSync(`model/data/role_${name}.jsonl`, rows.map((r) => JSON.stringify(r)).join('\n') + '\n');
const c = {}; for (const r of rows) c[r.role] = (c[r.role] || 0) + 1;
console.log(name, rows.length, JSON.stringify(c));
