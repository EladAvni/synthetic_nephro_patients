// The recipe: the doctor's path through the chart, saved as URL templates so the next patient can be read the same way.
// A recipe holds STRUCTURE only: the patient's key is replaced by {PID}, and a URL that still carries anything patient- or
// document-specific (digits, tokens, dates, cursors) is not a step. No names, IDs, values, dates or counts are stored.
import { scopeOf } from './crawler.mjs';

const WORD0 = /^[A-Za-z][A-Za-z_-]{0,15}$/;
const WORD = { test: (w) => WORD0.test(w) && !/^[a-f]{8,}$/i.test(w) };   // a long run of hex letters is a token, not a word     // structure words: "tab", "labs", "sec", "summary". Digits mean an id, a date or a page number.
const VOLATILE = new Set(['back']);
export const RECIPE_VERSION = 1;

/** the patient key of a chart URL (pid param, or /patient|p/<key>), or null */
export const keyOf = (url) => { try { return scopeOf(url).key; } catch { return null; } };

/**
 * A chart URL as a template: /b/x/P001/tab/labs -> /b/x/{PID}/tab/labs.  null when the URL is not a replayable step:
 * another origin, no patient key, or any part that is not a plain structure word (a document id, a date, a cursor, a token).
 */
export function templateOf(url, key, origin) {
  let u; try { u = new URL(url); } catch { return null; }
  if (!key || u.origin !== origin) return null;
  const sub = (s) => (s === key ? '{PID}' : s);
  const segs = u.pathname.split('/').filter(Boolean).map((s) => sub(decodeURIComponent(s)));
  const ps = [];
  for (const [k, v] of u.searchParams) { if (VOLATILE.has(k)) continue; ps.push([k, sub(v)]); }
  const ok = (s) => s === '{PID}' || WORD.test(s);
  if (!segs.includes('{PID}') && !ps.some(([, v]) => v === '{PID}')) return null;   // must be about this patient
  if (!segs.every(ok) || !ps.every(([k, v]) => WORD.test(k) && (v === '' || ok(v)))) return null;
  return '/' + segs.join('/') + (ps.length ? '?' + ps.map(([k, v]) => `${k}=${v}`).join('&') : '');
}

/** the template for another patient */
export function fill(tpl, key, origin) {
  const k = /^[\w.~-]+$/.test(key) ? key : encodeURIComponent(key);
  return origin + tpl.replaceAll('{PID}', k);
}

const LABEL_HE = { summary: 'סיכום', visits: 'ביקורים', visit: 'ביקורים', labs: 'מעבדה', lab: 'מעבדה', reports: 'מעבדה', imaging: 'הדמיה', letters: 'מכתבים', meds: 'תרופות', medications: 'תרופות', drugs: 'תרופות', problems: 'בעיות', discharge: 'שחרור', er: 'מיון' };
/** a name for a step: the words the doctor clicked (when they carry no digits), else the last structure word of the URL */
export function labelFor(tpl, clicked) {
  const [path, query = ''] = tpl.split('?');
  const words = [...path.split('/'), ...query.split('&').map((x) => x.split('=')[1] || '')].filter((w) => w !== '{PID}' && WORD.test(w));   // path words and parameter values, never parameter names
  const known = [...words].reverse().find((w) => LABEL_HE[w.toLowerCase()]);
  if (known) return LABEL_HE[known.toLowerCase()];                       // a late request can pair with the wrong click: the URL's own word is the safer name
  const c = String(clicked || '').replace(/\s+/g, ' ').trim();
  if (c && c.length <= 24 && !/\d/.test(c)) return c;
  return words[words.length - 1] || 'step';
}

/** a recipe from validated steps [{tpl, label}] */
export function makeRecipe(origin, steps, now = new Date()) {
  const seen = new Set(), out = [];
  const names = new Set();
  for (const s of steps) {
    if (seen.has(s.tpl)) continue; seen.add(s.tpl);
    let label = s.label; const q = (s.tpl.split('?')[1] || '').split('&').map((x) => x.split('=')[1]).filter((v) => v && v !== '{PID}').pop();
    if (names.has(label) && q) label = `${label} (${q})`;      // the same screen with another filter: say which
    names.add(label);
    out.push({ id: 's' + (out.length + 1), label, tpl: s.tpl, method: 'GET', nonEmpty: true });
  }
  return { origin, v: RECIPE_VERSION, learnedAt: now.toISOString().slice(0, 10), keyFrom: 'url', steps: out };
}

/** structural check of a stored recipe (a hand-edited or old one must not crash a read) */
export function validRecipe(r) {
  return !!r && r.v === RECIPE_VERSION && typeof r.origin === 'string' && Array.isArray(r.steps) && r.steps.length > 0
    && r.steps.every((s) => s && typeof s.tpl === 'string' && s.tpl.startsWith('/') && s.tpl.includes('{PID}') && s.method === 'GET');
}

/** strings that must never appear in a saved recipe: returns those that do (empty = clean). Used by the tests with the patient's own data. */
export function leaks(recipe, forbidden) {
  const text = JSON.stringify(recipe);
  return forbidden.filter((f) => f && String(f).length >= 3 && text.includes(String(f)));
}

/** the steps to read for this patient: [{id, label, url}] */
export function plan(recipe, key) {
  return recipe.steps.map((s) => ({ id: s.id, label: s.label, url: fill(s.tpl, key, recipe.origin) }));
}

/** which steps came back empty or failed, for the checklist */
export function stepStates(recipe, stats) {
  return recipe.steps.map((s) => {
    const x = stats?.[s.id];
    const state = !x ? 'wait' : x.failed && !x.pages ? 'fail' : x.done ? (x.docs > 0 ? 'done' : 'empty') : 'run';
    return { id: s.id, label: s.label, state, docs: x?.docs || 0, pages: x?.pages || 0 };
  });
}
