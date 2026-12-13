// Model-B items: short free-text diagnoses and events taken from the annotated spans, with the rules' own decision on the same text.
// usage: node model/build_b_items.mjs <name> <patients_dir> [--pids file.json:part]   -> model/data/b_<name>.jsonl
// Candidate boundaries are the GT span texts (oracle): B is judged on grouping and relevance, not on finding the phrase.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { extractDiagnoses, icdRelevance } from '../extractor/clinical.mjs';
import { EVENTS } from '../extractor/lexicon.mjs';

const [name, dir] = process.argv.slice(2);
const pi = process.argv.indexOf('--pids');
let only = null;
if (pi > 0) { const [file, part] = process.argv[pi + 1].split(':'); only = new Set(JSON.parse(readFileSync(file, 'utf8'))[part]); }
const evRules = Object.entries(EVENTS).map(([type, e]) => ({ type, rel: e.rel, he: e.he && new RegExp(e.he, 'i'), en: e.en }));
const rows = [], seen = new Set();
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
  if (only && !only.has(pid)) continue;
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  for (const d of f.documents) for (const s of d.spans) {
    if (s.label !== 'DIAGNOSIS' && s.label !== 'EVENT') continue;
    const k = `${pid}|${s.label}|${s.text}`;
    if (seen.has(k)) continue; seen.add(k);
    const r = { set: name, pid, doc: d.doc_id, doc_type: d.doc_type, kind: s.label === 'DIAGNOSIS' ? 'dx' : 'event', text: s.text, rel: s.relevance,
      group: s.label === 'DIAGNOSIS' ? 'icd:' + s.icd : 'ev:' + s.event, icd: s.icd || null };
    if (r.kind === 'dx') {
      const t = extractDiagnoses(s.text);                                  // lexicon on the phrase alone
      r.rules_text = t.length ? t[0].relevance : null; r.rules_text_group = t.length ? 'icd:' + t[0].icd : null;
      const row = extractDiagnoses(`${s.icd}    | ${s.text}`);               // as a table row with its code: the real extractor path (lexicon, else ICD prefix group)
      r.rules_row = row.length ? row[0].relevance : icdRelevance(s.icd);
      r.rules_icd = icdRelevance(s.icd);                                   // lexicon-free proxy: only the code prefix
    } else {
      const hit = evRules.find((e) => (e.he && e.he.test(s.text)) || (e.en && e.en.test(s.text)));
      r.rules_text = hit ? hit.rel : null; r.rules_text_group = hit ? 'ev:' + hit.type : null; r.rules_row = r.rules_text;
    }
    rows.push(r);
  }
}
writeFileSync(`model/data/b_${name}.jsonl`, rows.map((r) => JSON.stringify(r)).join('\n') + '\n');
const c = {}; for (const r of rows) c[r.kind + ':' + r.rel] = (c[r.kind + ':' + r.rel] || 0) + 1;
console.log(name, rows.length, JSON.stringify(c));
