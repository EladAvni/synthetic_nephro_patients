// Scorer: compares extractor output with ground_truth (patient.json). Pure functions, no I/O.
import { toDays } from '../extractor/dates.mjs';
import { EVENTS as EVENT_LEXICON } from '../extractor/lexicon.mjs';

const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;
const yearOf = (d) => Number(String(d).slice(0, 4));

/** Is a predicted date right *at the precision it claims*? day = exact day; month = same month; window = ground truth inside [lo, hi]. */
export function dateOk(p, gdate) {
  if (p.precision === 'day') return p.date === gdate;
  if (p.precision === 'month') return p.date === gdate.slice(0, 7);
  if (p.precision === 'window') return p.lo <= gdate && gdate <= p.hi;
  return false;
}
const PRECS = ['day', 'month', 'window'];
/** An event date is right at the precision it claims: year = same year, month = same month, window = inside the window,
 *  day (a document's own date, used for one-event documents) = within 60 days of the event. */
export const eventDateOk = (p, g) => p.precision === 'year' ? Number(p.date) === yearOf(g.date)
  : p.precision === 'month' ? p.date === g.date.slice(0, 7)
  : p.precision === 'window' ? (p.windowStart ? p.windowStart <= g.date && g.date <= p.date : Math.abs(toDays(p.date) - toDays(g.date)) <= 60)
  : Math.abs(toDays(p.date) - toDays(g.date)) <= 60;

// ---- ground truth that no document can support is excluded (and counted, so the exclusion is visible)
export function eventDocumentable(g, docs, EVENTS = EVENT_LEXICON) {
  if (docs.some((d) => d.spans.some((s) => s.label === 'EVENT' && s.event === g.type))) return true;
  const e = EVENTS[g.type]; if (!e) return false;
  const he = e.he && new RegExp(e.he, 'i');
  return docs.some((d) => (he && he.test(d.text)) || (e.en && e.en.test(d.text)));
}
function medChangeDocumentable(ch, docs) {
  const seen = (d) => d.spans.some((s) => s.label === 'DRUG' && s.drug === ch.med);
  if (ch.action === 'start') return docs.some((d) => d.date >= ch.date && seen(d));                // visible once it is being taken
  return docs.some((d) => d.date < ch.date && seen(d)) && docs.some((d) => d.date > ch.date && d.doc_type === 'nephrology_visit'); // seen, then a later visit to notice it gone
}
export const PRF = (tp, fp, fn) => ({ tp, fp, fn, p: tp / (tp + fp || 1), r: tp / (tp + fn || 1), f1: (2 * tp) / (2 * tp + fp + fn || 1) });

export function newCounts() {
  return { labs: { gt: 0, pred: 0, tp: 0, predOk: 0, byPrec: Object.fromEntries(PRECS.map((p) => [p, { pred: 0, ok: 0, tp: 0 }])) }, unk: { items: 0, real: 0, missedMentions: 0, surfaced: 0 }, excluded: { events: 0, starts: 0, stops: 0 }, unscored: {}, mention: {}, histDate: {}, meds: { tp: 0, fp: 0, fn: 0 },
    medEv: { start: { gt: 0, found: 0, win: 0, pt30: 0, pred: 0, predPt30: 0, widths: [] }, stop: { gt: 0, found: 0, win: 0, pt30: 0, pred: 0, predPt30: 0, widths: [] } },
    events: { gt: 0, pred: 0, tp: 0, relOk: 0 }, dx: { gt: 0, pred: 0, tp: 0, relOk: 0 }, ckd: { n: 0, ok: 0 }, patients: 0 };
}
const bump = (o, k, f) => { o[k] ||= { n: 0, found: 0, value: 0, date: 0, dayExact: 0, monthOk: 0 }; f(o[k]); };

export function scorePatient(C, pred, gtFile) {
  const G = gtFile.ground_truth, docs = gtFile.documents;
  C.patients++;
  // ---- labs: set level on (test, date, value)
  const used = new Set();
  C.labs.gt += G.labs.length; C.labs.pred += pred.labs.length;
  for (const g of G.labs) {
    const hit = pred.labs.findIndex((p, i) => !used.has(i) && p.test === g.test && dateOk(p, g.date) && close(p.value, g.value));
    if (hit >= 0) { used.add(hit); C.labs.tp++; C.labs.byPrec[pred.labs[hit].precision].tp++; }
  }
  for (const p of pred.labs) {
    const ok = G.labs.some((g) => g.test === p.test && dateOk(p, g.date) && close(p.value, g.value));
    const b = C.labs.byPrec[p.precision]; b.pred++; if (ok) { b.ok++; C.labs.predOk++; }
  }

  // ---- mention level: every annotated LAB_VALUE span, by doc type and main/historical
  const byDoc = new Map();
  for (const it of pred.items) { byDoc.set(`${it.doc}:${it.start}`, it); }
  for (const doc of docs) for (const s of doc.spans) {
    if (s.label !== 'LAB_VALUE') continue;
    // long-form only: a range ("1.7-1.8", gt_refs = several draws) or an undated baseline has no single (test, date) to match.
    // Not scored as a mention; counted, with whatever the extractor emitted at that spot, so a value read there stays visible.
    if (!s.gt_ref) {
      const k = s.undated_baseline ? 'undated' : 'range';
      C.unscored[k] ||= { n: 0, emitted: 0 };
      C.unscored[k].n++; if (byDoc.has(`${doc.doc_id}:${s.start}`)) C.unscored[k].emitted++;
      continue;
    }
    const [test, date] = s.gt_ref.split('@');
    const it = byDoc.get(`${doc.doc_id}:${s.start}`);
    const key = `${doc.doc_type}${s.historical ? ' (historical)' : ''}`;
    const tally = (m) => {
      m.n++;
      if (it && it.test === test) {
        m.found++; if (close(it.value, s.value_canonical)) m.value++;
        if (dateOk(it, date)) m.date++;
        if (it.precision === 'day' && it.date === date) m.dayExact++;
      }
    };
    bump(C.mention, key, tally);
    if (!(it && it.test === test)) { C.unk.missedMentions++; if (it && it.test.startsWith('?')) C.unk.surfaced++; }
    if (s.historical) {
      const ds = doc.spans.find((x) => x.label === 'DATE' && x.group === s.group);
      const pk = ds ? ds.precision : '?';
      bump(C.histDate, pk, tally);
      if (it && it.test === test && it.date && it.date.slice(0, 7) === date.slice(0, 7)) C.histDate[pk].monthOk++;
    }
  }

  const gtStarts = new Set(docs.flatMap((d) => d.spans.filter((s) => s.label === 'LAB_VALUE').map((s) => `${d.doc_id}:${s.start}`)));
  for (const it of pred.items) if (it.test.startsWith('?')) { C.unk.items++; if (gtStarts.has(`${it.doc}:${it.start}`)) C.unk.real++; }

  // ---- medications: active-at-end set + start/stop events
  const gAct = new Set(G.medications.filter((m) => m.active_at_end).map((m) => m.key));
  const pAct = new Set(pred.meds.filter((m) => m.activeAtEnd).map((m) => m.key));
  for (const k of pAct) gAct.has(k) ? C.meds.tp++ : C.meds.fp++;
  for (const k of gAct) if (!pAct.has(k)) C.meds.fn++;
  const first = pred.firstDocDate;
  const pm = new Map(pred.meds.map((m) => [m.key, m]));
  for (const ch of G.medication_changes) {
    if (ch.reason === 'baseline' || ch.date < first) continue; // history before the record starts cannot be known
    if (!medChangeDocumentable(ch, docs)) { C.excluded[ch.action + 's']++; continue; } // no document shows it happened
    const E = C.medEv[ch.action]; E.gt++;
    const ev = pm.get(ch.med)?.[ch.action];
    if (!ev) continue;
    E.found++;
    const inWin = ev.lo <= ch.date && ch.date <= ev.hi;
    if (inWin) E.win++;
    if (Math.abs(toDays(ev.point) - toDays(ch.date)) <= 30) E.pt30++;
    E.widths.push(toDays(ev.hi) - toDays(ev.lo));
  }
  const gtKeys = new Set(G.medication_changes.filter((c) => c.reason !== 'baseline' && c.date >= first && medChangeDocumentable(c, docs)).map((c) => c.action + ':' + c.med));
  for (const m of pred.meds) for (const a of ['start', 'stop']) {
    const ev = m[a]; if (!ev) continue;
    if (a === 'start' && ev.src === 'first_listed' && !gtKeys.has('start:' + m.key)) { // listed on first visit without evidence of a start: not a claim
      continue;
    }
    C.medEv[a].pred++;
    const ch = G.medication_changes.find((c) => c.action === a && c.med === m.key && c.reason !== 'baseline');
    if (ch && Math.abs(toDays(ev.point) - toDays(ch.date)) <= 30) C.medEv[a].predPt30++;
  }

  // ---- events: match on type and year (or within 60 days)
  const gEvents = G.events.filter((g) => eventDocumentable(g, docs));
  C.excluded.events += G.events.length - gEvents.length;
  C.events.gt += gEvents.length; C.events.pred += pred.events.length;
  const evUsed = new Set();
  for (const g of gEvents) {
    const i = pred.events.findIndex((p, k) => !evUsed.has(k) && p.type === g.type && eventDateOk(p, g));
    if (i >= 0) { evUsed.add(i); C.events.tp++; if (pred.events[i].relevance === g.relevance) C.events.relOk++; }
  }

  // ---- diagnoses by ICD
  const gd = new Map(G.diagnoses.map((d) => [d.icd, d]));
  const pd = new Map(pred.diagnoses.map((d) => [d.icd, d]));
  C.dx.gt += gd.size; C.dx.pred += pd.size;
  for (const [icd, d] of gd) if (pd.has(icd)) { C.dx.tp++; if (pd.get(icd).relevance === d.relevance) C.dx.relOk++; }

  C.ckd.n++; if (pred.ckd && pred.ckd.stage === String(G.ckd_stage_at_last_visit).toLowerCase()) C.ckd.ok++;
}

export function summarize(C) {
  const med = (a) => (a.length ? [...a].sort((x, y) => x - y)[a.length >> 1] : null);
  const ev = (E) => ({ gt: E.gt, found: E.found, recallWindow: E.win / (E.gt || 1), recallPoint30d: E.pt30 / (E.gt || 1), precisionPoint30d: E.predPt30 / (E.pred || 1), medianWindowDays: med(E.widths) });
  const rate = (o) => Object.fromEntries(Object.entries(o).map(([k, m]) => [k, { n: m.n, found: m.found / m.n, value: m.value / m.n, date: m.date / m.n, dateDayExact: m.dayExact / m.n, dateWithinMonth: m.monthOk ? m.monthOk / m.n : undefined }]));
  return {
    patients: C.patients,
    labs: { ...PRF(C.labs.tp, C.labs.pred - C.labs.predOk, C.labs.gt - C.labs.tp), gt: C.labs.gt, pred: C.labs.pred,
      byPrecision: Object.fromEntries(PRECS.map((p) => { const b = C.labs.byPrec[p]; return [p, { pred: b.pred, precision: b.ok / (b.pred || 1), recallShare: b.tp / C.labs.gt }]; })) },
    unknown: { ...C.unk, surfacedShareOfMissed: C.unk.surfaced / (C.unk.missedMentions || 1), realShare: C.unk.real / (C.unk.items || 1) },
    excludedUndocumentable: C.excluded,
    ...(Object.keys(C.unscored).length ? { unscoredLabSpans: C.unscored } : {}),
    mentions: rate(C.mention), historicalByDatePhrase: rate(C.histDate),
    meds: PRF(C.meds.tp, C.meds.fp, C.meds.fn), medStart: ev(C.medEv.start), medStop: ev(C.medEv.stop),
    events: { ...PRF(C.events.tp, C.events.pred - C.events.tp, C.events.gt - C.events.tp), relevanceAcc: C.events.relOk / (C.events.tp || 1) },
    // precision is not reported: ground truth omits stage-specific CKD codes and S/P event codes that the notes legitimately list
    diagnoses: { gt: C.dx.gt, tp: C.dx.tp, recall: C.dx.tp / (C.dx.gt || 1), relevanceAcc: C.dx.relOk / (C.dx.tp || 1) },
    ckdStageAcc: C.ckd.ok / C.ckd.n,
  };
}
