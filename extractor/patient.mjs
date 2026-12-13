// Patient level: run the per-document extractors, resolve partial/relative dates against the rest of the
// record, merge duplicates (keeping every source), and build the medication timeline.
// Input: [{id, text}] raw document texts only. No metadata, no ground truth.
import { documentDate, iso, toDays, fromDays } from './dates.mjs';
import { extractLabs } from './labs.mjs';
import { classifyDocWhy, extractMeds, extractDiagnoses, extractNarrativeEvents, extractDocEvents, extractCkd, hasDialysis, dialysisSince, hasTransplant, TRANSIENT, DRUGS } from './clinical.mjs';
import { EVENTS } from './lexicon.mjs';

// document types whose undated values are NOT from the document's own day: a nephrology visit reports earlier labs; a document of
// unknown type gets the same caution (a wrong type must not turn into a wrong date)
const NO_DOC_DATE = new Set(['nephrology_visit', 'unknown']);
const close = (a, b) => Math.abs(a - b) <= 0.03 * Math.abs(b) + 0.011;
const COURSE = (key) => DRUGS[key]?.kidney_class === 'nsaid' || key === 'valacyclovir';

/** rawDocs: [{id, text}]. unreadable: [{date}] documents that exist but could not be read (scanned images); they only stop the
 *  "previous visit" lookup from skipping over a visit that is really there. */
/** opts.terms: the site's own names (terms.mjs). */
export function buildPatient(rawDocs, unreadable = [], opts = {}) {
  const terms = opts.terms;
  // ---- 1. per-document extraction
  const docs = rawDocs.map((d, order) => {
    const { type, why } = classifyDocWhy(d.text, terms);
    const date = documentDate(d.text);
    const { labs, unknown, skipped } = extractLabs(d.text, date, { terms });
    return { id: d.id, order, type, why, skipped, date, text: d.text, labs, unknown, meds: extractMeds(d.text, type), dx: extractDiagnoses(d.text),
      narrative: type === 'nephrology_visit' ? extractNarrativeEvents(d.text) : [], docEvents: extractDocEvents(d.text, type), ckd: extractCkd(d.text) };
  }).filter((d) => d.date).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.order - b.order));
  const visits = docs.filter((d) => d.type === 'nephrology_visit');

  const headlineDate = new Map(); // visit doc id -> date of its main lab paragraph
  // ---- 2. known absolute lab dates (specimen dates of lab reports, doc dates of other documents)
  const known = {}; // test -> [{date, value}]
  for (const d of docs) for (const l of d.labs) {
    if (d.type === 'discharge_letter') continue; // letter date is not the draw date (admission / discharge labs)
    if (!l.hist && (d.type === 'lab_report' || (l.dateSpec.kind === 'doc' && !NO_DOC_DATE.has(d.type)))) (known[l.test] ||= []).push({ date: d.date, value: l.value }); // an undated value in a visit note is not known to be from the note's day
    else if (l.dateSpec.kind === 'day') (known[l.test] ||= []).push({ date: iso(l.dateSpec.y, l.dateSpec.m, l.dateSpec.d), value: l.value }); // explicit full dates in narrative
  }
  const knownIn = (test, lo, hi) => (known[test] || []).filter((k) => k.date >= lo && k.date <= hi);
  const pick = (cands, value) => cands.find((k) => close(value, k.value)) || null;

  // ---- 3. date resolution. Every resolved date carries its precision; nothing is ever given a made-up day.
  //   day    {date}             an exact date written in the text, or snapped to a documented draw whose VALUE matches
  //   month  {date:'YYYY-MM'}   only the month is known (no documented draw with that value in that month)
  //   window {date:null, lo, hi} only a range is known ("about half a year ago", admission labs of a discharge letter)
  const monthEnd = (y, m) => iso(y, m, new Date(Date.UTC(y, m, 0)).getUTCDate());
  const dayRes = (date, via) => ({ date, precision: 'day', via });
  const monthRes = (y, m) => ({ date: iso(y, m, 1).slice(0, 7), precision: 'month', lo: iso(y, m, 1), hi: monthEnd(y, m) });
  const windowRes = (lo, hi, via) => ({ date: null, precision: 'window', lo, hi, via });
  const ghosts = unreadable.filter((u) => u.date).map((u) => ({ id: 'unreadable', date: u.date, labs: [], unreadable: true }));
  const prevVisitOf = (d) => [...visits, ...ghosts].sort((a, b) => (a.date < b.date ? -1 : 1)).reverse().find((v) => v.date < d.date);

  function resolve(spec, l, d) {
    const dd = toDays(d.date), [Y, M] = d.date.split('-').map(Number);
    const claimed = l.block?.claims; // draws already taken by another value in the same parenthesis
    // a vague date becomes a day only through a documented draw that IS this value: written as is, it must round to what was
    // written ("10.3" is not the 10.6 draw of the same month); converted from another unit, the usual tolerance
    const dec = (String(l.written).split('.')[1] || '').length;
    const same = (v) => (l.value === l.written ? Math.abs(v - l.value) <= 0.5 * 10 ** -dec + 1e-9 : close(l.value, v));
    const snap = (cands) => { const hit = cands.find((k) => !claimed?.has(k.date) && same(k.value)); if (hit) claimed?.add(hit.date); return hit || null; };
    switch (spec.kind) {
      case 'doc': {
        if (NO_DOC_DATE.has(d.type)) {
          // a value in a visit note with no date of its own (no lab-paragraph header, no "(date)"): the note's own day is a guess that
          // is wrong more often than not when notes are written freely. A documented draw of exactly this value shortly before pins it;
          // otherwise it has no date and is not a lab row (null).
          const hit = snap(knownIn(l.test, fromDays(dd - 60), d.date).sort((a, b) => (a.date < b.date ? 1 : -1)));
          return hit ? dayRes(hit.date, 'visit->draw') : null;
        }
        if (d.type !== 'discharge_letter') return dayRes(d.date);
        if (!l.admission) return windowRes(fromDays(dd - 4), fromDays(dd + 3), 'discharge'); // "at discharge" is not a date: a few days around the letter (width read off the dev corpus)
        const hit = snap((known[l.test] || []).filter((k) => k.date <= d.date && dd - toDays(k.date) <= 14));
        return hit ? dayRes(hit.date, 'admission->day') : windowRes(fromDays(dd - 14), d.date, 'admission');
      }
      case 'day': return dayRes(iso(spec.y, spec.m, spec.d));
      // a date without a year in a story ("היה 2.79 ב-06/06/2024, עלה ל-~3.6 בסביבות 18/07") reads two ways: the first such date after the
      // story's last dated step, or the last one before the note. When the two disagree, only the range between them is known.
      case 'day_no_year': { let y = Y; if (iso(y, spec.m, spec.d) > d.date) y--;
        if (spec.after) {
          const a = iso(spec.after.y, spec.after.m, spec.after.d); let ys = spec.after.y; if (iso(ys, spec.m, spec.d) < a) ys++;
          if (ys !== y) return windowRes(iso(Math.min(ys, y), spec.m, spec.d), iso(Math.max(ys, y), spec.m, spec.d) > d.date ? d.date : iso(Math.max(ys, y), spec.m, spec.d), 'years');
        }
        return dayRes(iso(y, spec.m, spec.d)); }
      case 'month_no_year': case 'month': {
        let y = spec.y; if (!y) { y = Y; if (spec.m > M) y--; }
        if (!spec.y && spec.after) {
          let ys = spec.after.y; if (spec.m < spec.after.m) ys++;
          if (ys !== y) { const hi = monthEnd(Math.max(ys, y), spec.m); return windowRes(iso(Math.min(ys, y), spec.m, 1), hi > d.date ? d.date : hi, 'years'); }
        }
        if (l.block?.sameMonthTwice?.has(`${y}-${spec.m}`)) return monthRes(y, spec.m); // two entries of one month in one parenthesis: neither is pinned to a draw
        const hit = snap(knownIn(l.test, iso(y, spec.m, 1), iso(y, spec.m, 31)));
        return hit ? dayRes(hit.date, 'month->day') : monthRes(y, spec.m);
      }
      case 'rel_prev': { // "בבדיקה הקודמת": the labs of the previous visit note
        const prev = prevVisitOf(d);
        if (!prev) return windowRes(fromDays(dd - 60), d.date, 'rel_prev');
        if (prev.unreadable) return windowRes(docs[0].date, d.date, 'rel_prev_unreadable'); // the visit before this one is a scan: the previous test could be anywhere in the record before this note // the visit before this one is a scan: its date is known, its labs are not
        const same = prev.labs.find((x) => !x.hist && x.test === l.test && x.resolved);
        if (same && close(l.value, same.value) && same.resolved.precision === 'day') return dayRes(same.resolved.date, 'rel->prev_visit_lab');
        const head = headlineDate.get(prev.id);
        return head ? dayRes(head, 'rel->prev_visit_headline') : windowRes(fromDays(toDays(prev.date) - 35), prev.date, 'rel_prev');
      }
      case 'current': { // "וכעת N" before a dated lab paragraph: the draw of that paragraph's date if one with this value is documented,
        // else only a range: from that date (or its month) to the note
        const n = spec.next;
        const y = n.y || (n.m > M || (n.m === M && (n.d || 1) > Number(d.date.slice(8))) ? Y - 1 : Y);
        const lo = n.d ? iso(y, n.m, n.d) : iso(y, n.m, 1), hi = n.d ? lo : monthEnd(y, n.m);
        const hit = snap(knownIn(l.test, lo, hi));
        if (hit) return dayRes(hit.date, 'current->day');
        return lo <= d.date ? windowRes(lo, d.date, 'current') : dayRes(d.date);
      }
      case 'around': { // "בסביבות 14/10": a day, give or take a week; a documented draw of this very value pins it
        const r = resolve(spec.spec, l, d);
        if (r.precision === 'window' && r.via === 'years') return windowRes(fromDays(toDays(r.lo) - 7), fromDays(Math.min(dd, toDays(r.hi) + 7)), 'years');
        if (r.precision !== 'day' || r.via) return r;
        const c = toDays(r.date), hit = snap(knownIn(l.test, fromDays(c - 7), fromDays(c + 7)));
        return hit ? dayRes(hit.date, 'around->day') : windowRes(fromDays(c - 7), fromDays(Math.min(dd, c + 7)), 'around');
      }
      case 'approx': {
        // "about a month ago" in a dated lab paragraph may count back from that paragraph's date or from the note's: the window covers both
        const br = l.block && l.block.dateSpec.kind !== 'doc' ? l.block.resolved : null; // a month header ("יולי 2026") counts from its first day
        const head = br?.precision === 'day' ? Math.min(dd, toDays(br.date)) : br?.lo ? Math.min(dd, toDays(br.lo)) : dd;
        const lo = fromDays(head - spec.days - spec.tol), hi = fromDays(dd - spec.days + spec.tol);
        const hit = snap(knownIn(l.test, lo, hi)); // only a draw with the same value counts: a nearby date alone proves nothing
        return hit ? dayRes(hit.date, 'approx->day') : windowRes(lo, hi, 'approx');
      }
    }
    return windowRes(fromDays(dd - 60), d.date, 'unresolved');
  }
  for (const d of docs) { // in date order, so the previous visit's dates exist when "the previous check" is read
    const all = [...d.labs, ...d.unknown];
    for (const l of all) if (!l.hist) { l.resolved = resolve(l.dateSpec, l, d) || { date: null, precision: 'none', undated: true }; l.claims = new Set([l.resolved.date]); }
    const main = d.labs.find((l) => !l.hist);
    if (main && main.resolved.precision === 'day') headlineDate.set(d.id, main.resolved.date);
    // explicitly dated entries first: they claim their draw, so a vaguer entry in the same parenthesis cannot take it
    for (const l of all) if (!l.hist) { // months named twice in one parenthesis ("12.6 באוגוסט, 12.3 באוגוסט")
      const ms = all.filter((h) => h.hist && h.block === l && ['month', 'month_no_year'].includes(h.dateSpec.kind)).map((h) => `${h.dateSpec.y || ''}-${h.dateSpec.m}`);
      const twice = ms.filter((k, n) => ms.indexOf(k) !== n);
      if (twice.length) { const [Y0, M0] = d.date.split('-').map(Number); l.sameMonthTwice = new Set(twice.map((k) => { const [y, m] = k.split('-'); return `${y || (+m > M0 ? Y0 - 1 : Y0)}-${+m}`; })); }
    }
    const hist = all.filter((l) => l.hist).sort((x, y) => (['day', 'day_no_year'].includes(y.dateSpec.kind) ? 1 : 0) - (['day', 'day_no_year'].includes(x.dateSpec.kind) ? 1 : 0));
    for (const l of hist) { l.resolved = resolve(l.dateSpec, l, d); if (l.resolved.precision === 'day') l.block.claims.add(l.resolved.date); }
  }

  // ---- 4. lab merge: same (test, date, ~value) from several documents -> one row, all sources kept
  const keyOf = (l) => `${l.test}@${l.resolved.precision === 'day' ? l.resolved.date : l.resolved.precision + ':' + l.resolved.lo + '..' + l.resolved.hi}`;
  const mergeRows = (items) => {
    const rows = new Map();
    for (const { d, l } of items) {
      const key = keyOf(l), list = rows.get(key) || [];
      const row = list.find((r) => close(l.value, r.value));
      const src = { doc: d.id, docType: d.type, start: l.start, end: l.end, hist: l.hist, text: l.written + (l.writtenUnit ? ' ' + l.writtenUnit : ''), written: l.written, writtenUnit: l.writtenUnit || null };
      if (row) { row.sources.push(src); if (d.type === 'lab_report') row.value = l.value; }
      else list.push({ test: l.test, name: l.unknownName, date: l.resolved.date, precision: l.resolved.precision, lo: l.resolved.lo, hi: l.resolved.hi, via: l.resolved.via,
        value: l.value, unit: l.unit, sources: [src], fromLabReport: d.type === 'lab_report' });
      if (l.userTerm) { src.userTerm = true; (row || list[list.length - 1]).userTerm = true; } // read through a name the user added: the panel says so
      rows.set(key, list);
    }
    const out = [];
    for (const list of rows.values()) {
      const primary = list.filter((r) => r.fromLabReport);
      for (const r of (primary.length ? primary : list)) out.push(r);   // a lab-report value outranks a narrative one
    }
    // a month/window row is the same measurement as a day row of the same test and ~value inside its range
    const dayRows = out.filter((r) => r.precision === 'day');
    const kept = out.filter((r) => {
      if (r.precision === 'day') return true;
      const twin = dayRows.find((x) => x.test === r.test && x.date >= r.lo && x.date <= r.hi && close(r.value, x.value));
      if (twin) { twin.sources.push(...r.sources); return false; }
      return true;
    });
    const sortKey = (r) => r.date || r.hi;
    return kept.sort((a, b) => (sortKey(a) < sortKey(b) ? -1 : sortKey(a) > sortKey(b) ? 1 : a.test < b.test ? -1 : 1));
  };
  const dated = (l) => !l.resolved?.undated;
  const labs = mergeRows(docs.flatMap((d) => d.labs.filter(dated).map((l) => ({ d, l }))));
  const unknownRows = mergeRows(docs.flatMap((d) => d.unknown.filter(dated).map((l) => ({ d, l }))));
  const undatedCount = docs.reduce((n, d) => n + [...d.labs, ...d.unknown].filter((l) => !dated(l)).length, 0);

  // ---- 5. medications
  const firstDoc = docs[0]?.date;
  const lastVisit = visits[visits.length - 1];
  const med = {}; // key -> evidence
  const M = (k) => (med[k] ||= { key: k, listed: [], starts: [], stops: [], rx: [] });
  for (const d of docs) for (const m of d.meds) {
    if (!m.key && m.kind === 'nsaid_stopped') {
      for (const k of Object.keys(med)) if (DRUGS[k].nsaid && med[k].rx.some((r) => r.date === d.date)) med[k].stops.push({ date: d.date, lo: d.date, hi: fromDays(toDays(d.date) + 3), src: 'nsaid_stopped' });
      continue;
    }
    if (TRANSIENT.has(m.key)) continue;
    const e = M(m.key);
    if (m.kind === 'list') e.listed.push(d.date);
    else if (m.kind === 'start') e.starts.push({ date: d.date, lo: d.date, hi: d.date, src: 'rec_start' });
    else if (m.kind === 'stop') e.stops.push({ date: d.date, lo: d.date, hi: d.date, src: 'rec_stop' });
    else if (m.kind === 'once') { const g = m.given && m.given <= d.date ? m.given : null; // given once: started and finished that day
      if (g) { e.starts.push({ date: g, lo: g, hi: g, src: 'single_dose' }); e.stops.push({ date: fromDays(toDays(g) + 1), lo: g, hi: fromDays(toDays(g) + 1), src: 'single_dose' }); } }
    else if (m.kind === 'resume') e.resumed = d.date;
    else if (m.kind === 'rx') e.rx.push({ date: d.date, lo: d.date, hi: fromDays(toDays(d.date) + 14), src: 'rx' });
    else if (m.kind === 'taken') e.rx.push({ date: d.date, lo: fromDays(toDays(d.date) - 14), hi: d.date, point: fromDays(toDays(d.date) - (m.daysBefore || 7)), src: 'taken' });
  }
  // nsaid_stopped may precede the 'taken' line order within a doc; second pass
  for (const d of docs) if (d.meds.some((m) => m.kind === 'nsaid_stopped'))
    for (const k of Object.keys(med)) if (DRUGS[k].nsaid && med[k].rx.some((r) => r.date === d.date) && !med[k].stops.some((s) => s.date === d.date))
      med[k].stops.push({ date: d.date, lo: d.date, hi: fromDays(toDays(d.date) + 3), src: 'nsaid_stopped' });

  const vdates = visits.map((v) => v.date);
  const meds = Object.values(med).map((e) => {
    const out = { key: e.key, generic: DRUGS[e.key].generic, kidneyClass: DRUGS[e.key].kidney_class || null, start: null, stop: null };
    const firstList = e.listed[0];
    // start: explicit recommendation > prescription in another document > window from first appearance on a visit list
    const exact = e.starts[0] || e.rx[0];
    if (exact) out.start = { point: exact.point || exact.date, lo: exact.lo, hi: exact.hi, src: exact.src };
    else if (firstList && vdates.indexOf(firstList) > 0) { const prev = vdates[vdates.indexOf(firstList) - 1]; out.start = { point: firstList, lo: prev, hi: firstList, src: 'first_listed' }; }
    // stop
    const stopEv = e.stops[0];
    if (stopEv) out.stop = { point: stopEv.date, lo: stopEv.lo, hi: stopEv.hi, src: stopEv.src };
    else if (e.listed.length) {
      const lastListed = e.listed[e.listed.length - 1];
      const next = vdates.find((v) => v > lastListed);
      if (next) out.stop = { point: fromDays(Math.round((toDays(lastListed) + toDays(next)) / 2)), lo: lastListed, hi: next, src: 'dropped_from_list' };
    } else if (e.rx.length && COURSE(e.key)) {
      const r = e.rx[0], nextV = vdates.find((v) => v > r.date) || r.date;
      out.stop = { point: fromDays(toDays(r.date) + 7), lo: r.date, hi: nextV, src: 'course_end' };
    }
    // active at end of record
    const lastListed = lastVisit && e.listed.includes(lastVisit.date);
    const recStopAtLast = lastVisit && e.stops.some((s) => s.date === lastVisit.date && s.src === 'rec_stop');
    const recStartAtLast = lastVisit && e.starts.some((s) => s.date === lastVisit.date);
    out.activeAtEnd = !!((lastListed && !recStopAtLast) || recStartAtLast || (e.resumed && e.resumed === lastVisit?.date && !e.stops.some((s) => s.date > e.resumed))
      || (!lastListed && e.rx.length && !COURSE(e.key) && !e.stops.length && (!lastVisit || e.rx[0].date > lastVisit.date)));
    out.sources = [...new Set([...e.listed, ...e.rx.map((r) => r.date)])];
    return out;
  });

  // ---- 6. events: merge by type, keep the most precise date; relevance from the lexicon
  const prec = { day: 3, month: 2, year: 1, window: 0 };
  const events = new Map();
  const addEv = (type, date, precision, doc) => {
    const cur = events.get(type);
    if (!cur || prec[precision] > prec[cur.precision]) events.set(type, { type, date, precision, relevance: EVENTS[type].rel, sources: [doc] });
    else cur.sources.push(doc);
  };
  for (const d of docs) {
    for (const e of d.docEvents) addEv(e.type, d.date, 'day', d.id);
    d.narrative.forEach((e) => {
      if (e.date.month) addEv(e.type, iso(e.date.year, e.date.month, 1).slice(0, 7), 'month', d.id);
      else if (e.date.year) addEv(e.type, `${e.date.year}`, 'year', d.id);
      else { const pv = [...visits].reverse().find((v) => v.date < d.date); addEv(e.type, d.date, 'window', d.id); if (pv) events.get(e.type).windowStart = pv.date; }
    });
    if (d.type === 'nephrology_visit' && hasDialysis(d.text)) {
      const s = dialysisSince(d.text);
      if (s?.month) addEv('dialysis_start', iso(s.year, s.month, 1).slice(0, 7), 'month', d.id);
      else if (s) addEv('dialysis_start', `${s.year}`, 'year', d.id);
      else if (!events.has('dialysis_start')) addEv('dialysis_start', d.date, 'window', d.id);
    }
  }

  // ---- 7. diagnoses, CKD
  const dx = new Map();
  for (const d of docs) for (const x of d.dx) if (!dx.has(x.icd + '|' + x.name)) dx.set(x.icd + '|' + x.name, { ...x, firstSeen: d.date });
  const lastCkd = [...visits].reverse().find((v) => v.ckd);
  return {
    labs, unknown: unknownRows,
    items: docs.flatMap((d) => [...d.labs, ...d.unknown].filter(dated).map((l) => ({ doc: d.id, docType: d.type, test: l.test, value: l.value, start: l.start, hist: l.hist, date: l.resolved.date, lo: l.resolved.lo, hi: l.resolved.hi, precision: l.resolved.precision, spec: l.dateSpec.kind, fuzzy: !!l.fuzzyName }))),
    meds, events: [...events.values()], diagnoses: [...dx.values()],
    ckd: lastCkd ? lastCkd.ckd : null,
    dialysis: visits.some((v) => hasDialysis(v.text)), transplant: visits.some((v) => hasTransplant(v.text)),
    firstDocDate: firstDoc, nDocs: docs.length, undatedValues: undatedCount,
    // seen but left out, with the reason (the panel lists them so nothing is dropped silently)
    notUsed: docs.flatMap((d) => [...d.skipped.map((x) => ({ doc: d.id, docType: d.type, ...x })),
      ...[...d.labs, ...d.unknown].filter((l) => !dated(l)).map((l) => ({ doc: d.id, docType: d.type, test: l.test, name: l.unknownName, value: l.value, start: l.start, end: l.end, reason: 'undated' }))]),
    docTypes: docs.map((d) => ({ id: d.id, type: d.type, why: d.why })),
  };
}
