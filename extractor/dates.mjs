// Date expressions -> structured "specs". Resolution against the rest of the patient's record is in patient.mjs.
import { MONTHS_HE, MONTHS_EN, W } from './lexicon.mjs';

const HE = MONTHS_HE.join('|');
const EN = '(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)';
const PRE = '(?:ב[-\\s]?)?';
const NB = '(?<![\\dא-תA-Za-z])(?<!\\d[.,])'; // not inside a word / number

const heMonth = (s) => MONTHS_HE.indexOf(s) + 1;
const enMonth = (s) => MONTHS_EN.indexOf(s.toLowerCase().slice(0, 3)) + 1;
const monthOf = (s) => (MONTHS_HE.includes(s) ? heMonth(s) : enMonth(s));
const year4 = (y) => (y.length === 2 ? 2000 + Number(y) : Number(y));
const okDM = (d, m) => d >= 1 && d <= 31 && m >= 1 && m <= 12;

// [priority order] each: regex, builder(match) -> spec | null
const RULES = [
  [new RegExp(`${NB}${PRE}(\\d{4})-(\\d{2})-(\\d{2})(?!\\d)`, 'g'), (m) => okDM(+m[3], +m[2]) && { kind: 'day', y: +m[1], m: +m[2], d: +m[3] }],
  [new RegExp(`${NB}${PRE}(\\d{1,2})[./-](\\d{1,2})[./-](\\d{4}|\\d{2})(?![\\d])`, 'g'), (m) => okDM(+m[1], +m[2]) && { kind: 'day', y: year4(m[3]), m: +m[2], d: +m[1] }],
  [new RegExp(`${NB}${PRE}(\\d{1,2})\\s*(?:ב|-)?(${HE})\\s+(\\d{4})`, 'g'), (m) => ({ kind: 'day', y: +m[3], m: heMonth(m[2]), d: +m[1] })],
  [new RegExp(`${NB}${PRE}(\\d{1,2})\\s+(${EN})\\.?,?\\s+(\\d{4})`, 'gi'), (m) => ({ kind: 'day', y: +m[3], m: enMonth(m[2]), d: +m[1] })],
  [new RegExp(`${NB}${PRE}(${EN})\\.?\\s+(\\d{1,2}),?\\s+(\\d{4})`, 'gi'), (m) => ({ kind: 'day', y: +m[3], m: enMonth(m[1]), d: +m[2] })],
  [new RegExp(`${NB}${PRE}(${HE}|${EN})\\s*(\\d{4})(?!\\d)`, 'gi'), (m) => ({ kind: 'month', y: +m[2], m: monthOf(m[1]) })],
  [new RegExp(`(?<![\\d/.])${PRE}(\\d{1,2})/(\\d{4})(?![\\d/])`, 'g'), (m) => +m[1] >= 1 && +m[1] <= 12 && { kind: 'month', y: +m[2], m: +m[1] }],
  [new RegExp(`${NB}${PRE}(\\d{1,2})/(\\d{1,2})(?![\\d./])`, 'g'), (m) => okDM(+m[1], +m[2]) && { kind: 'day_no_year', m: +m[2], d: +m[1] }],
  [new RegExp(`(?<![א-תA-Za-z])(?:ב[-\\s]?)?(${HE})(?![א-ת])`, 'g'), (m) => ({ kind: 'month_no_year', m: heMonth(m[1]) })],
  [W(/לפני כחצי שנה/g), () => ({ kind: 'approx', days: 182, tol: 45 })],
  [W(/לפני כחודשיים/g), () => ({ kind: 'approx', days: 61, tol: 25 })],
  [W(/לפני כחודש(?![א-ת])/g), () => ({ kind: 'approx', days: 30, tol: 20 })],
  [W(/לפני כשבועיים/g), () => ({ kind: 'approx', days: 14, tol: 7 })],
  [W(/לפני כשנה/g), () => ({ kind: 'approx', days: 365, tol: 45 })],
  [W(/לפני כ-?(\d+) חודשים/g), (m) => ({ kind: 'approx', days: Math.round(+m[1] * 30.4), tol: 30 })],
  [W(/בבדיקה הקודמת/g), () => ({ kind: 'rel_prev' })],
];

export function findDates(text) {
  const found = [];
  for (const [re, build] of RULES) {
    re.lastIndex = 0;
    for (const m of text.matchAll(re)) {
      const spec = build(m);
      if (!spec) continue;
      const start = m.index, end = m.index + m[0].length;
      if (found.some((f) => start < f.end && end > f.start)) continue; // higher-priority match already covers it
      found.push({ start, end, text: m[0], spec });
    }
  }
  return found.sort((a, b) => a.start - b.start);
}

export const iso = (y, m, d) => `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
export const toDays = (isoDate) => Math.round(Date.parse(isoDate + 'T00:00:00Z') / 86400000);
export const fromDays = (n) => new Date(n * 86400000).toISOString().slice(0, 10);

// Document header date: "תאריך: 17/09/2020", "נלקח: 15.08.22", "תאריך לקיחה: ...", "SPECIMEN DATE: 2024-06-03"
export function documentDate(text) {
  const head = text.split('\n').slice(0, 14).join('\n');   // noise adds line breaks, so look a little further down
  const m = head.match(W(/(?:תאריך(?: לקיחה)?|נלקח|SPECIMEN DATE|DATE)\s*:\s*([^\n]+)/i));
  if (!m) return null;
  const d = findDates(m[1]).find((x) => x.spec.kind === 'day');
  return d ? iso(d.spec.y, d.spec.m, d.spec.d) : null;
}
