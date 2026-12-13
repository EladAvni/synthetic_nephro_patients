// Scores e2e runs (eval/e2e.py output) against /__eval ground truth with the same precision-aware scorer as raw-text mode.
// usage: node eval/score_e2e.mjs eval/e2e_out [--json out.json] [--wrong]     (one folder per cell, one json per patient)
// Mention-level numbers are not meaningful here (the crawler's document ids and offsets differ from the ground truth's), so only
// the set-level metrics are reported: labs P/R, medications, events, diagnoses, plus crawl/capture numbers.
import { readFileSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { newCounts, scorePatient, summarize, dateOk } from './score.mjs';

const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;
const key = (t) => t.replace(/\s+/g, ' ').trim();
const head = (t) => key(t).slice(0, 200);

/** Classify every predicted lab: ok / wrong_value (right test + date, other value) / wrong_date (value matches a lab of that test, date does not) / spurious. */
export function labErrors(pred, G) {
  const out = { ok: 0, wrong_value: [], wrong_date: [], spurious: [] };
  for (const p of pred.labs) {
    const sameTest = G.labs.filter((g) => g.test === p.test);
    if (sameTest.some((g) => dateOk(p, g.date) && close(p.value, g.value))) out.ok++;
    else if (sameTest.some((g) => dateOk(p, g.date))) out.wrong_value.push(p);
    else if (sameTest.some((g) => close(p.value, g.value))) out.wrong_date.push(p);
    else out.spurious.push(p);
  }
  return out;
}

/** Which ground-truth documents did the crawl capture (by text), and which lab values live only in documents it did not capture? */
export function capture(rec) {
  const got = new Map(rec.docs.map((d) => [head(d.text), key(d.text)]));
  const docs = rec.gt.documents;
  const hit = docs.map((d) => got.has(head(d.text)));
  const full = docs.map((d, i) => hit[i] && got.get(head(d.text)) === key(d.text));
  const labDocs = new Map(); // lab (test@date) -> mentioned in docs
  for (const [i, d] of docs.entries()) for (const s of d.spans) if (s.label === 'LAB_VALUE' && s.gt_ref) { (labDocs.get(s.gt_ref) || labDocs.set(s.gt_ref, []).get(s.gt_ref)).push(i); }
  const lost = [...labDocs.values()].filter((ix) => ix.every((i) => !hit[i])).length;
  return { docs: docs.length, captured: hit.filter(Boolean).length, complete: full.filter(Boolean).length, labsOnlyInMissedDocs: lost, labsTotal: labDocs.size,
    missedTypes: docs.filter((_, i) => !hit[i]).map((d) => d.doc_type) };
}

function scoreCell(dir, verbose) {
  const C = newCounts(), cap = { docs: 0, captured: 0, complete: 0, labsOnlyInMissedDocs: 0, labsTotal: 0, missedTypes: {} };
  const err = { wrong_value: 0, wrong_date: 0, spurious: 0, ok: 0 }, ex = [];
  const t = { requests: [], serverRequests: [], crawlMs: [], wallS: [], extractMs: [] };
  let n = 0, failed = 0, unknown = 0, scans = 0, relogins = 0, retries = 0, stale = 0, storageBad = 0, cookiesAdded = 0, badOrigins = 0, short = 0;
  const failures = [];
  for (const f of readdirSync(dir).filter((x) => /^P\d+\.json$/.test(x)).sort()) {
    const rec = JSON.parse(readFileSync(`${dir}/${f}`, 'utf8'));
    if (rec.error || !rec.pred) { failed++; failures.push(`${rec.pid}: ${rec.error}`); continue; }
    n++;
    scorePatient(C, rec.pred, rec.gt);
    const e = labErrors(rec.pred, rec.gt.ground_truth);
    err.ok += e.ok; for (const k of ['wrong_value', 'wrong_date', 'spurious']) { err[k] += e[k].length; if (verbose) for (const p of e[k].slice(0, 5)) ex.push({ pid: rec.pid, kind: k, test: p.test, value: p.value, date: p.date, precision: p.precision }); }
    const c = capture(rec);
    cap.docs += c.docs; cap.captured += c.captured; cap.complete += c.complete; cap.labsOnlyInMissedDocs += c.labsOnlyInMissedDocs; cap.labsTotal += c.labsTotal;
    for (const ty of c.missedTypes) cap.missedTypes[ty] = (cap.missedTypes[ty] || 0) + 1;
    if (c.captured < c.docs - rec.scans) short++;                 // documents missing that are not explained by scanned images
    unknown += rec.pred.items.filter((i) => i.test.startsWith('?')).length;
    scans += rec.scans; relogins += rec.crawl.relogins; retries += rec.crawl.retries; stale += rec.crawl.stale;
    t.requests.push(rec.crawl.requests); t.serverRequests.push(rec.server_requests); t.crawlMs.push(rec.timing.crawlMs); t.extractMs.push(rec.timing.extractMs); t.wallS.push(rec.wall_s);
    if (rec.storage.ls || rec.storage.ss || rec.storage.idb) storageBad++;
    if (rec.cookies_added.length) cookiesAdded++;
    if (Object.keys(rec.origins).length > 2 || Object.keys(rec.origins).some((o) => !/^127\.0\.0\.1:\d+$/.test(o))) badOrigins++;   // the EMR and the local file server, nothing else
  }
  const S = summarize(C);
  const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
  return { patients: n, failedPatients: failed, failures: failures.slice(0, 5),
    labs: { recall: S.labs.r, precision: S.labs.p, f1: S.labs.f1, gt: S.labs.gt, pred: S.labs.pred, byPrecision: S.labs.byPrecision },
    wrongValue: err.wrong_value, wrongDate: err.wrong_date, spurious: err.spurious, unknown, unknownPerPatient: unknown / (n || 1),
    meds: { f1: S.meds.f1, p: S.meds.p, r: S.meds.r }, medStart: S.medStart.recallWindow, medStop: S.medStop.recallWindow,
    events: { recall: S.events.r, precision: S.events.p, relevanceAcc: S.events.relevanceAcc }, diagnoses: S.diagnoses.recall, ckd: S.ckdStageAcc,
    capture: { ...cap, docRecall: cap.captured / (cap.docs || 1), scans, patientsMissingNonScanDocs: short, labsOnlyInMissedDocsShare: cap.labsOnlyInMissedDocs / (cap.labsTotal || 1) },
    cost: { requestsPerPatient: avg(t.requests), serverRequestsPerPatient: avg(t.serverRequests), crawlSecPerPatient: avg(t.crawlMs) / 1000, extractSecPerPatient: avg(t.extractMs) / 1000, wallSecPerPatient: avg(t.wallS),
      maxWallSec: Math.max(0, ...t.wallS), relogins, retries, stale },
    hygiene: { patientsWithLocalOrIdbStorage: storageBad, patientsWithNewCookies: cookiesAdded, patientsWithForeignOrigin: badOrigins },
    examples: ex };
}

export function scoreAll(root, verbose = false) {
  const out = {};
  for (const d of readdirSync(root).filter((x) => /^[ABC]_\d_\d$/.test(x)).sort()) out[d] = scoreCell(`${root}/${d}`, verbose);
  return out;
}

if (process.argv[1] && process.argv[1].endsWith('score_e2e.mjs')) {
  const root = process.argv[2], verbose = process.argv.includes('--wrong');
  const R = scoreAll(root, verbose);
  const j = process.argv.indexOf('--json'); if (j > 0) writeFileSync(process.argv[j + 1], JSON.stringify(R, null, 1));
  const f = (x, d = 3) => (typeof x === 'number' ? x.toFixed(d) : x);
  console.log('cell   n  recall  prec  wrongVal wrongDate spur  UNK  docRecall scans  req/pt  srvReq  crawl_s wall_s  fail');
  for (const [k, r] of Object.entries(R)) console.log(`${k.padEnd(6)} ${String(r.patients).padStart(2)} ${f(r.labs.recall)} ${f(r.labs.precision)} ${String(r.wrongValue).padStart(7)} ${String(r.wrongDate).padStart(8)} ${String(r.spurious).padStart(5)} ${f(r.unknownPerPatient, 1).padStart(5)} ${f(r.capture.docRecall)}  ${String(r.capture.scans).padStart(5)} ${f(r.cost.requestsPerPatient, 1).padStart(7)} ${f(r.cost.serverRequestsPerPatient, 1).padStart(7)} ${f(r.cost.crawlSecPerPatient, 1).padStart(7)} ${f(r.cost.wallSecPerPatient, 1).padStart(6)}  ${r.failedPatients}`);
  if (verbose) for (const [k, r] of Object.entries(R)) for (const e of r.examples) console.log(k, JSON.stringify(e));
}
