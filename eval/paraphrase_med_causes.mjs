// Analysis only (no extractor change): why do medication start/stop events fall in the paraphrased styles?
// A miss counts as "caused by the style" when the same event was found in original/ (same patients, untouched text).
// usage: node eval/paraphrase_med_causes.mjs patients_paraphrase
import { readFileSync, readdirSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';
import { toDays } from '../extractor/dates.mjs';

const root = process.argv[2];
const STYLES = ['terse', 'verbose', 'codeswitch'];
const clip = (s, n) => s.replace(/\s+/g, ' ').trim().slice(0, n);

function documentable(ch, docs) { // same rule as the scorer
  const seen = (d) => d.spans.some((s) => s.label === 'DRUG' && s.drug === ch.med);
  if (ch.action === 'start') return docs.some((d) => d.date >= ch.date && seen(d));
  return docs.some((d) => d.date < ch.date && seen(d)) && docs.some((d) => d.date > ch.date && d.doc_type === 'nephrology_visit');
}
function status(pred, ch) {
  const m = pred.meds.find((x) => x.key === ch.med);
  if (!m) return { ok: false, why: 'drug not extracted at all' };
  const ev = m[ch.action];
  if (!ev) return { ok: false, why: `no ${ch.action} detected` };
  if (!(ev.lo <= ch.date && ch.date <= ev.hi)) return { ok: false, why: `${ch.action} window misses the true date (src ${ev.src})` };
  return { ok: true };
}
function load(style, pid) {
  const f = JSON.parse(readFileSync(`${root}/${style}/${pid}/patient.json`, 'utf8'));
  return { f, pred: buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))) };
}

for (const style of STYLES) {
  const tot = { events: 0, okOrig: 0, okStyle: 0, lost: 0 }, causes = {}, hits = {};
  for (const pid of readdirSync(`${root}/original`).filter((x) => /^P\d+$/.test(x)).sort()) {
    const O = load('original', pid), S = load(style, pid);
    for (const ch of O.f.ground_truth.medication_changes) {
      if (ch.reason === 'baseline' || ch.date < O.pred.firstDocDate || !documentable(ch, O.f.documents)) continue;
      tot.events++;
      const o = status(O.pred, ch), s = status(S.pred, ch);
      if (o.ok) tot.okOrig++; if (s.ok) tot.okStyle++;
      if (o.ok && !s.ok) {
        tot.lost++;
        // the free text around the drug in the style's documents, after the true change date (what the extractor had to read)
        const sp = S.f.documents.filter((d) => d.date >= ch.date).flatMap((d) => d.spans.filter((x) => x.label === 'DRUG' && x.drug === ch.med).map((x) => ({ d, x })))[0];
        const key = `${ch.action} (${ch.reason}): ${s.why}`;
        const c = (causes[key] ||= { n: 0, ex: '' }); c.n++;
        if (!c.ex && sp) c.ex = `${pid} ${ch.med}: …${clip(sp.d.text.slice(Math.max(0, sp.x.start - 70), sp.x.end + 30), 100)}`;
      }
    }
  }
  console.log(`\n== ${style}: ${tot.events} documentable start/stop events; found in original ${tot.okOrig}, in ${style} ${tot.okStyle}; lost because of the style: ${tot.lost}`);
  for (const [k, v] of Object.entries(causes).sort((a, b) => b[1].n - a[1].n).slice(0, 10)) console.log(`  ${String(v.n).padStart(3)}  ${k}\n        e.g. ${v.ex}`);
}
