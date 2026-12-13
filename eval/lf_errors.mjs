// Long-form error breakdown, mention level (raw-text mode). Pure reporting, no scoring change.
// usage: node eval/lf_errors.mjs <dir> [train|test|all] [--examples N] [--split model/splits/longform_split.json]
//  - every annotated LAB_VALUE span (with a single gt_ref) the extractor did not read as that test: classified by cause
//  - every emitted item whose date is wrong at the precision it claims, and every emitted item at no annotated span
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { dateOk } from './score.mjs';

const dir = process.argv[2];
const which = process.argv[3] || 'all';
const arg = (k, d) => (process.argv.includes(k) ? process.argv[process.argv.indexOf(k) + 1] : d);
const N = Number(arg('--examples', 3));
const split = which === 'all' ? null : JSON.parse(readFileSync(arg('--split', 'model/splits/longform_split.json'), 'utf8'))[which];
const ctx = (t, a, b, w = 60) => (t.slice(Math.max(0, a - w), a) + '⟦' + t.slice(a, b) + '⟧' + t.slice(b, b + 25)).replace(/\s+/g, ' ');

// cause of a missed mention, from the text around it (first match wins; order = most specific first)
function cause(text, s, it, f) {
  const pre = text.slice(Math.max(0, s.start - 70), s.start), post = text.slice(s.end, s.end + 30);
  const line = text.slice(text.lastIndexOf('\n', s.start) + 1, s.start);
  if (it && it.test.startsWith('?')) return 'unknown name (surfaced as UNKNOWN)';
  if (it) return 'read as another test';
  if (/\f/.test(text.slice(Math.max(0, s.start - 200), s.start)) && !/[A-Za-z֐-׿]/.test(line)) return 'layout / page break';
  if (/~|כ-|בסביבות|about|approx/i.test(text.slice(Math.max(0, s.start - 6), s.start))) return 'approximate ("~", "כ-")';
  if (/\(\s*(?:e?GFR)\s*$/i.test(pre)) return '"(GFR N)" in prose';
  if (/(?:היה|הייתה|היו|עמד|עמדה|יציב|ירד|עלה|was|stable at)[^.\n]{0,25}$/i.test(pre)) return 'narrative prose ("X היה N")';
  if (/לא\s|ללא|no\s|not\s/i.test(pre.slice(-25))) return 'negation nearby';
  if (/נשלח|הוזמן|ordered|pending/i.test(pre.slice(-40) + post)) return 'ordered / pending test nearby';
  return 'other';
}

const miss = new Map(), wrongDate = new Map(), spurious = [];
const add = (m, k, ex) => { const e = m.get(k) || m.set(k, { n: 0, ex: [] }).get(k); e.n++; if (e.ex.length < N) e.ex.push(ex); };
let spans = 0;
for (const pid of readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
  if (split && !split.includes(pid)) continue;
  const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
  const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
  const at = new Map(pred.items.map((it) => [`${it.doc}:${it.start}`, it]));
  const gtStarts = new Set();
  for (const d of f.documents) for (const s of d.spans) {
    if (s.label !== 'LAB_VALUE') continue;
    gtStarts.add(`${d.doc_id}:${s.start}`);
    if (!s.gt_ref) continue;
    spans++;
    const [test, date] = s.gt_ref.split('@');
    const it = at.get(`${d.doc_id}:${s.start}`);
    const where = `${pid}/${d.doc_id} (${d.doc_type})`;
    if (!(it && it.test === test)) { add(miss, cause(d.text, s, it, f), `${where} ${test}@${date}: ${ctx(d.text, s.start, s.end)}`); continue; }
    if (!dateOk(it, date)) {
      const got = it.date ?? `${it.lo}..${it.hi}`;
      add(wrongDate, `${test} / ${it.spec}`, `${where} true ${date}, read ${got} (${it.precision}): ${ctx(d.text, s.start, s.end)}`);
    }
  }
  for (const it of pred.items) if (!it.test.startsWith('?') && !gtStarts.has(`${it.doc}:${it.start}`)) {
    const d = f.documents.find((x) => x.doc_id === it.doc);
    spurious.push(`${pid}/${it.doc} (${d.doc_type}) ${it.test}=${it.value}: ${ctx(d.text, it.start, it.start + String(it.value).length)}`);
  }
}
const show = (title, m) => {
  const tot = [...m.values()].reduce((a, e) => a + e.n, 0);
  console.log(`\n## ${title}: ${tot}\n`);
  for (const [k, e] of [...m].sort((a, b) => b[1].n - a[1].n)) { console.log(`- ${k}: ${e.n}`); for (const x of e.ex) console.log(`    ${x}`); }
};
console.log(`${dir} [${which}]  annotated single-date lab spans: ${spans}`);
show('Missed mentions', miss);
show('Read, wrong date', wrongDate);
console.log(`\n## Emitted at no annotated lab span: ${spurious.length}\n`);
for (const x of spurious.slice(0, 3 * N)) console.log(`    ${x}`);
