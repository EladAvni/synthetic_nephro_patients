// M0/M1 helper: rules-only baseline for diagnoses and events (recall, relevance accuracy, recall of renal/related), read-only on ../extractor.
// usage: node model/baseline_ed.mjs <patients_dir> [--json out.json]
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { buildPatient } from '../extractor/patient.mjs';

export function scoreEd(dir, pids) {
  const C = { dx: { gt: 0, found: 0, relOk: 0, byRel: {} }, ev: { gt: 0, found: 0, relOk: 0, byRel: {} }, dxExtra: 0, evExtra: 0, patients: 0 };
  const bump = (o, rel, found, ok) => { const b = (o.byRel[rel] ||= { gt: 0, found: 0, relOk: 0 }); b.gt++; if (found) b.found++; if (ok) b.relOk++; };
  for (const pid of pids || readdirSync(dir).filter((x) => /^P\d+$/.test(x)).sort()) {
    const f = JSON.parse(readFileSync(`${dir}/${pid}/patient.json`, 'utf8'));
    const pred = buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text })));
    const G = f.ground_truth;
    C.patients++;
    const pdx = new Map(pred.diagnoses.map((d) => [d.icd, d]));
    for (const g of G.diagnoses) {
      const p = pdx.get(g.icd);
      C.dx.gt++; if (p) C.dx.found++; const ok = !!p && p.relevance === g.relevance; if (ok) C.dx.relOk++;
      bump(C.dx, g.relevance, !!p, ok);
    }
    const pev = new Map(pred.events.map((e) => [e.type, e]));
    for (const g of G.events) {
      const p = pev.get(g.type);
      C.ev.gt++; if (p) C.ev.found++; const ok = !!p && p.relevance === g.relevance; if (ok) C.ev.relOk++;
      bump(C.ev, g.relevance, !!p, ok);
    }
    const gev = new Set(G.events.map((e) => e.type));
    C.evExtra += pred.events.filter((e) => !gev.has(e.type)).length;
  }
  return C;
}

if (process.argv[1].endsWith('baseline_ed.mjs')) {
  const dir = process.argv[2];
  const C = scoreEd(dir);
  const ji = process.argv.indexOf('--json');
  if (ji > 0) writeFileSync(process.argv[ji + 1], JSON.stringify(C, null, 1));
  console.log(dir, JSON.stringify(C));
}
