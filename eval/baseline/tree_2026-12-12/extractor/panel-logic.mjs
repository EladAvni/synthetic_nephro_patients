// Pure display logic for the panel (no DOM), so it can be unit-tested in Node.

import { UNIT_SPELLINGS } from './lexicon.mjs';
const UNIT_KEY = new Map(UNIT_SPELLINGS.map(([sp, k]) => [sp.toLowerCase(), k]));

const same = (a, b) => Math.abs(a - b) <= 0.005 * Math.max(Math.abs(a), Math.abs(b), 1e-9);
const norm = (u) => String(u || '').toLowerCase().trim().replace('μ', 'µ');
// "mg/dl", "MG/DL" and the Hebrew spelling are one unit: compare through the extractor's own spelling table
const unitKey = (u) => UNIT_KEY.get(norm(u)) || norm(u).replace(/\s+/g, '').replace('umol', 'µmol');
const dayOf = (r) => (r.precision === 'day' ? r.date : r.precision === 'month' ? (r.hi || r.date + '-28') : r.hi || '');
export const sortKey = dayOf;

/** The source to show first: the lab report that supplied the value, else the first mention. Its as-written text is what gets highlighted. */
export function orderedSources(row) {
  const s = row.sources || [];
  return [...s.filter((x) => x.docType === 'lab_report'), ...s.filter((x) => x.docType !== 'lab_report')];
}

/** {value, unit} as written in the primary source when it differs from what the panel shows (unit conversion or a guessed unit); else null. */
export function asWritten(row, textOf) {
  const s = orderedSources(row)[0];
  if (!s || s.written == null) return null;
  const sameNumber = same(Number(s.written), row.value);
  const sameUnit = !s.writtenUnit || unitKey(s.writtenUnit) === unitKey(row.unit);
  // the exact characters of the document ("20.0", "1,5"), when the caller can supply the text
  const exact = textOf ? String(textOf(s.doc) ?? '').slice(s.start, s.end).trim() : '';
  return sameNumber && sameUnit ? null : { value: exact && !Number.isNaN(Number(exact.replace(',', '.'))) ? exact : s.written, unit: s.writtenUnit || null };
}

/** A-stage from the latest UACR value in ANY document (mg/g; the extractor has already converted mg/mmol). The note's stage only when there is no value. */
export function albuminuria(labs, ckd) {
  const rows = (labs || []).filter((r) => r.test === 'uacr');
  const dated = rows.filter((r) => r.precision !== 'window').sort((a, b) => (dayOf(a) < dayOf(b) ? -1 : 1));
  const win = rows.filter((r) => r.precision === 'window').sort((a, b) => ((a.hi || '') < (b.hi || '') ? -1 : 1));
  const row = dated[dated.length - 1] || win[win.length - 1];
  if (row) {
    const v = row.value;
    return { stage: v < 30 ? 'A1' : v <= 300 ? 'A2' : 'A3', from: 'uacr', row };
  }
  if (ckd?.alb) return { stage: ckd.alb, from: 'note' };
  return null;
}

/** change vs the previous measurement, with the date it is compared to */
export function change(last, prev) {
  if (!last || !prev) return null;
  return { delta: last.value - prev.value, since: prev };
}

export function rangeSide(v, ref) {
  if (!ref) return null;
  if (ref[0] != null && v < ref[0]) return 'low';
  if (ref[1] != null && v > ref[1]) return 'high';
  return null;
}
