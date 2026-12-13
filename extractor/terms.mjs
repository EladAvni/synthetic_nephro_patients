// Site terms: names a user taught the extractor for this EMR (a local lab name -> one of our tests; a unit name that means a nephrology
// clinic). Stored per origin in the extension (chrome.storage), in memory only for the bookmarklet. No patient data: a term is a name,
// checked here before it is kept (short, has letters, no long digit runs, no dates).
import { LAB_ALIASES } from './lexicon.mjs';

export const TERMS_VERSION = 1;
export const emptyTerms = () => ({ v: TERMS_VERSION, labs: {}, nephroUnits: [] });
export const TESTS = Object.keys(LAB_ALIASES);
const BUILTIN = new Map(Object.entries(LAB_ALIASES).flatMap(([t, list]) => list.map((a) => [a.toLowerCase(), t])));
const norm = (s) => String(s ?? '').replace(/\s+/g, ' ').trim();

/** why a name cannot be a term (Hebrew, for the panel), or null when it can */
export function termProblem(name) {
  const s = norm(name);
  if (s.length < 2) return 'שם קצר מדי';
  if (s.length > 40 || s.split(' ').length > 4) return 'שם ארוך מדי (עד 4 מילים)';
  if (!/[A-Za-zא-ת]/.test(s)) return 'השם חייב להכיל אותיות';
  if (/\d{4,}/.test(s) || /\d{1,2}[./-]\d{1,2}/.test(s)) return 'השם נראה כמו מספר או תאריך';
  if (/[:|;=<>{}]/.test(s)) return 'השם מכיל סימן לא חוקי';
  return null;
}

/** add "alias means test"; returns {terms} or {error} (never mutates the input) */
export function addLabTerm(terms, alias, test) {
  const a = norm(alias), p = termProblem(a);
  if (p) return { error: p };
  if (!TESTS.includes(test)) return { error: 'בדיקה לא מוכרת' };
  const b = BUILTIN.get(a.toLowerCase());
  if (b) return { error: b === test ? 'השם הזה כבר מוכר לבדיקה הזו' : `השם הזה כבר משמש לבדיקה אחרת (${b})` };
  return { terms: { ...terms, labs: { ...terms.labs, [a]: test } } };
}
export function removeLabTerm(terms, alias) { const labs = { ...terms.labs }; delete labs[alias]; return { terms: { ...terms, labs } }; }
export function addUnitTerm(terms, unit) {
  const u = norm(unit), p = termProblem(u);
  if (p) return { error: p };
  if (terms.nephroUnits.some((x) => x.toLowerCase() === u.toLowerCase())) return { error: 'כבר ברשימה' };
  return { terms: { ...terms, nephroUnits: [...terms.nephroUnits, u] } };
}
export function removeUnitTerm(terms, unit) { return { terms: { ...terms, nephroUnits: terms.nephroUnits.filter((x) => x !== unit) } }; }

/** whatever was stored, keep only what is still a valid term (storage is never trusted blindly) */
export function cleanTerms(t) {
  const out = emptyTerms();
  if (!t || typeof t !== 'object' || t.v !== TERMS_VERSION) return out;
  for (const [a, test] of Object.entries(t.labs || {})) { const r = addLabTerm(out, a, test); if (r.terms) out.labs = r.terms.labs; }
  for (const u of Array.isArray(t.nephroUnits) ? t.nephroUnits : []) { const r = addUnitTerm(out, u); if (r.terms) out.nephroUnits = r.terms.nephroUnits; }
  return out;
}

/** every name the extractor looks for, per test: built-in and the site's own */
export function labNames(terms = emptyTerms()) {
  const out = Object.fromEntries(TESTS.map((t) => [t, { builtin: [...new Set(LAB_ALIASES[t])], user: [] }]));
  for (const [a, t] of Object.entries(terms.labs || {})) out[t]?.user.push(a);
  return out;
}
