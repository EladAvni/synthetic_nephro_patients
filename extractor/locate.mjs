// Source positions for panel items whose extractor output carries only dates or document ids (medications, diagnoses, events, CKD stage,
// dialysis/transplant, primary diagnosis): find the mention again in the crawled document text, newest document first.
// Every function returns [{doc, start, end}] over the SAME text the extractor read, so the panel can highlight it.
import { documentDate } from './dates.mjs';
import { DRUGS } from './clinical.mjs';
import { EVENTS, ws } from './lexicon.mjs';

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');

/** docs: [{id, text}]. Returns the same docs, newest first, each with its date. */
export function newestFirst(docs) {
  return docs.map((d) => ({ ...d, date: documentDate(d.text) || '' })).sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
}

function findIn(docs, re, max = 3) {
  const out = [];
  for (const d of docs) {
    const m = re.exec(d.text); re.lastIndex = 0;
    if (m) { out.push({ doc: d.id, start: m.index, end: m.index + m[0].length }); if (out.length >= max) break; }
  }
  return out;
}

export function locateDrug(docs, key) {
  const names = (DRUGS[key]?.names || [key]).map((n) => ws(esc(n)));
  return findIn(docs, new RegExp(`(?<![A-Za-z])(?:${names.join('|')})(?![A-Za-z])`, 'i'));
}
export function locateDx(docs, dx) {
  return findIn(docs, new RegExp(`(?:${esc(dx.icd)}\\s*\\|\\s*)?${ws(esc(dx.name))}`, 'i'));
}
export function locateEvent(docs, type, ids) {
  const e = EVENTS[type] || {};
  const parts = [e.he && ws(e.he), e.en && ws(e.en.source)].filter(Boolean);
  if (!parts.length) return [];
  const pool = ids?.length ? docs.filter((d) => ids.includes(d.id)) : docs;
  return findIn(pool.length ? pool : docs, new RegExp(parts.join('|'), 'i'));
}
export const locateCkd = (docs) => findIn(docs, /(?:CKD|מחלת\s+כליות\s+כרונית)\s*שלב\s*\d[ab]?(?:\s+A\d)?/i, 2);
export const locateDialysis = (docs) => findIn(docs, /בהמודיאליזה/, 2);
export const locateTransplant = (docs) => findIn(docs, /השתלת\s+כליה|שתל\s+כליה|KIDNEY\s+TRANSPLANT/i, 2);

/** "…, ckd-3a-a3 על רקע מחלת כליות סוכרתית." in the newest nephrology note -> {text, src} */
export function primaryDiagnosis(docs) {
  for (const d of docs) {
    const m = /על\s+רקע\s+([^.\n]{3,60})/.exec(d.text);
    if (m && /סיכום|לסיכום/.test(d.text.slice(Math.max(0, m.index - 140), m.index))) return { text: m[1].trim(), src: [{ doc: d.id, start: m.index + m[0].length - m[1].length, end: m.index + m[0].length }] };
  }
  return null;
}
