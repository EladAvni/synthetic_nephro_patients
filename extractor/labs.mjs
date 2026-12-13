// Lab extraction from one document's text. Number-centric: find every number, look left for a lab name
// (exact suffix match against the lexicon, then 1-edit fuzzy match), read an optional unit on the right,
// then read a "(was X on <date>, ...)" history block if one follows.
import { LAB_ALIASES, CANON_UNIT, UNIT_DIV, UNIT_SPELLINGS, PLAUSIBLE_RANGE, POSSIBLE_RANGE } from './lexicon.mjs';
const impossible = (test, v) => { const r = POSSIBLE_RANGE[test]; return !!r && (v < r[0] || v > r[1]); };
import { findDates } from './dates.mjs';

// The names looked for: the built-in lexicon plus the site's own terms (a user's "Kalium is potassium"), longest first.
// Built per set of terms and cached; the built-in one is the default, so every caller without terms behaves exactly as before.
function makeLex(userLabs = {}) {
  const aliases = [...Object.entries(LAB_ALIASES).flatMap(([test, list]) => list.map((a) => ({ test, alias: a.toLowerCase() }))),
    ...Object.entries(userLabs).map(([a, test]) => ({ test, alias: a.toLowerCase(), user: true }))].sort((a, b) => b.alias.length - a.alias.length);
  // names that end in digits ("tCO2", "HCO3"): written glued to their value ("tCO224"), the first digits belong to the name
  const digitNames = [...new Set(aliases.map((a) => a.alias).filter((a) => /^[a-z]+\d+$/.test(a)))].map((a) => ({ letters: a.match(/^[a-z]+/)[0], digits: a.match(/\d+$/)[0] }));
  return { aliases, digitNames };
}
const BASE = makeLex();
const lexCache = new Map();
export function lexFor(terms) {
  const labs = terms?.labs || {}; if (!Object.keys(labs).length) return BASE;
  const k = JSON.stringify(labs); if (!lexCache.has(k)) { if (lexCache.size > 20) lexCache.clear(); lexCache.set(k, makeLex(labs)); }
  return lexCache.get(k);
}

const UNITS = [...UNIT_SPELLINGS].sort((a, b) => b[0].length - a[0].length);
const UNIT_RE = new RegExp(
  '^\\s*(?:(?:H|L|HIGH|LOW|[↑↓])\\s+)?(' + UNITS.map(([s]) => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')).join('|') + ')(?![A-Za-z0-9])', 'i');
const UNIT_KEY = new Map(UNITS.map(([s, k]) => [s.toLowerCase(), k]));

const SEP_TAIL = /(?:[\s:=\-–|>.~]|הוא)*$/;
const isWordChar = (c) => c !== undefined && /[A-Za-z0-9֐-׿]/.test(c);
const SKIP_LINE = /(PATIENT|SPECIMEN|שם:|נבדק|נלקח|תאריך|ת\.ז|מספר ביקור|גיל:)/;

export function normalize(t) {
  return t.replace(/[״”“]/g, '"').replace(/[׳’‘]/g, "'").replace(/[‎‏]/g, ' ');
}

// Print layout inside a document: a page footer ("— עמוד 2 מתוך 3 —", "Page 2 of 3") and, after a form feed, the header strip
// the printout repeats on every page. A page break can fall inside a sentence or a "(was X on <date>, ...)" block, and the
// footer's numbers are not lab values. They are blanked with spaces, same length, so every offset stays valid; the newline
// before the footer is kept, so the text on both sides of the break joins as two lines of one paragraph.
const FOOTER = /^[ \t]*[—–-]*[ \t]*(?:עמוד|Page)[ \t]+\d+[ \t]+(?:מתוך|of)[ \t]+\d+[ \t]*[—–-]*[ \t]*$/i;
export function blankPageFurniture(t) {
  if (!/עמוד|page|\f/i.test(t)) return t;
  const lines = t.split('\n');
  const head = new Set(lines.slice(0, 12).map((l) => l.trim()).filter((l) => l.length >= 3));
  const blank = new Array(lines.length).fill(false);
  for (let k = 0; k < lines.length; k++) {
    if (FOOTER.test(lines[k])) blank[k] = true;
    if (!lines[k].startsWith('\f')) continue;
    for (let j = k; j < lines.length; j++) {     // the repeated header: lines identical to the first page's, and separator rules
      const s = lines[j].replace(/^\f/, '').trim();
      if (head.has(s) || /^[-=_—]{5,}$/.test(s)) blank[j] = true; else break;
    }
  }
  if (!blank.some(Boolean)) return t;
  let out = '';
  for (let k = 0; k < lines.length; k++) {
    const nl = k < lines.length - 1 ? '\n' : '';
    if (!blank[k]) { out += lines[k] + nl; continue; }
    out += ' '.repeat(lines[k].length + nl.length); // its own newline too: no blank line (= paragraph break) is left behind
  }
  return out;
}

function editDistance1(a, b, max) { // restricted Damerau-Levenshtein with early exit
  if (Math.abs(a.length - b.length) > max) return max + 1;
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
  }
  return d[a.length][b.length];
}

// Modifiers that qualify a lab name without changing which lab it is: "אשלגן בסרום", "Calcium, total", "S. Potassium",
// "המוגלובין (Hb)". They are removed from the END of the name (and a leading "S."/"S-" from its start) before matching.
const MODIFIER_TAIL = /(?:^|[\s,\-–])(?:בסרום|בדם|כללי|בפלזמה|serum|plasma|total|blood)$/;
const PAREN_TAIL = /\s*\([^()]*\)$/;
const SPREFIX = /(?:^|\s)s[.\-]\s*(?=[a-z])/;
export function stripModifiers(s) {
  let prev;
  do {
    prev = s;
    s = s.replace(SEP_TAIL, '').replace(PAREN_TAIL, '').replace(MODIFIER_TAIL, '').replace(/[,\s]+$/, '');
  } while (s !== prev);
  return s.replace(SPREFIX, ' ').trim();
}

/** Find the lab name that ends right before `pre`'s end. Returns {test, alias, fuzzy} | null */
export function matchName(pre, lex = BASE) {
  const s0 = pre.replace(SEP_TAIL, '').toLowerCase();
  if (!s0) return null;
  const exact = (s) => {
    for (const { test, alias, user } of lex.aliases) {
      if (!s.endsWith(alias)) continue;
      const b = s[s.length - alias.length - 1];
      if (!isWordChar(b) && b !== '/') return { test, alias, fuzzy: false, user }; // "X/creatinine" is a ratio
      // a Hebrew one-letter prefix glued to the name: "הקריאטינין", "הcreatinine" (not for short names: "בk" is no name)
      if (alias.length >= 4 && /[הוב]/.test(b) && !isWordChar(s[s.length - alias.length - 2])) return { test, alias, fuzzy: false, user };
    }
    return null;
  };
  const hit = exact(s0);
  if (hit) return hit;
  const s = stripModifiers(s0);
  if (!s) return null;
  if (s !== s0) { const h2 = exact(s); if (h2) return { ...h2, stripped: true }; }
  // fuzzy on the normalized name: last 1-3 words, aliases of length >= 5 only (short aliases are too ambiguous)
  const tail = s.match(/([A-Za-z֐-׿(][A-Za-z֐-׿0-9+.()\-/]*(?:\s+[A-Za-z֐-׿(][A-Za-z֐-׿0-9+.()\-/]*){0,2})$/);
  if (!tail) return null;
  const words = tail[1].split(/\s+/);
  let best = null;
  for (let k = 1; k <= words.length; k++) {
    const cand0 = words.slice(-k).join(' ');
    const cands = [cand0, ...(/^[הוב][א-תa-z]{4}/.test(cand0) ? [cand0.slice(1)] : [])]; // "הקראטינין": prefix, then a typo
    for (const { test, alias, user } of lex.aliases) for (const cand of cands) {
      if (alias.length < 5) continue;
      const max = alias.length >= 11 ? 2 : 1;
      const dist = editDistance1(cand, alias, max);
      if (dist <= max && (!best || dist < best.dist || (dist === best.dist && alias.length > best.alias.length))) best = { test, alias, dist, fuzzy: true, user };
    }
  }
  return best;
}

/** Can this written unit belong to this test at all? (the canonical unit, or one that UNIT_DIV knows how to convert) */
function unitFits(test, unitKey) {
  return unitKey === UNIT_KEY.get((CANON_UNIT[test] || '').toLowerCase()) || unitKey in (UNIT_DIV[test] || {});
}

export function toCanonical(test, value, unitKey) {
  const div = unitKey && UNIT_DIV[test]?.[unitKey];
  if (div) return { value: value / div, unit: CANON_UNIT[test], converted: true };
  if (!unitKey && PLAUSIBLE_RANGE[test]) { // no unit written: guess from magnitude
    const [lo, hi] = PLAUSIBLE_RANGE[test];
    const alt = Object.values(UNIT_DIV[test] || {})[0];
    if (alt && (value < lo || value > hi)) {
      const v = value / alt;
      return v < lo || v > hi ? { value, unit: CANON_UNIT[test], converted: false, implausible: true } : { value: v, unit: CANON_UNIT[test], converted: true, guessed: true };
    }
  }
  return { value, unit: CANON_UNIT[test], converted: false };
}

// ---- unrecognized "name + number (+unit)": surfaced as UNKNOWN instead of being dropped
const NAME_TAIL = /([A-Za-z֐-׿][A-Za-z֐-׿0-9+.()\-/%]*(?:\s+[A-Za-z֐-׿(][A-Za-z֐-׿0-9+.()\-/%]*){0,2})$/;
const DOSE_UNIT = /^\s*(?:mg|mcg|µg|iu|units?|מ"ג|גרם|יח'|טב'?|כדורים?)(?![A-Za-z\/])/i; // doses, not measurements ("CALCIUM 600 mg")
const NOT_A_LAB_NAME = /(?:ל"ד|לחץ דם|דופק|pulse|bp|hr|משקל|weight|bmi|גובה|height|טמפרטורה|temp|ביקור|visit|גיל|age|שלב|stage|ckd|type|gcs|פעמים|ימים|שבועות|חודשים|שנים|שעה|סעיף|מס'|no\.?|id|icd)$/i;
function unknownName(pre) {
  const s = pre.replace(SEP_TAIL, '');
  const m = s.match(NAME_TAIL);
  if (!m) return null;
  const name = m[1].replace(/^[(\-–]+/, '').trim();
  const bare = stripModifiers(name.toLowerCase());
  if (!bare || bare.length < 2 || NOT_A_LAB_NAME.test(bare) || /ckd|\d[ab]?-a\d?$/.test(bare)) return null;
  if (/\/\d*$/.test(bare)) return null; // the tail of a fraction ("130/80")
  if (/(?:^|\s)[א-ת]$/.test(bare)) return null; // "ב-2019", "ל-130/80": a one-letter Hebrew prefix, so the number is a date or a target
  // a name that opens a field of the line ("..., Natrium 143" / start of line) is credible even with only a space before the number
  const before = s.slice(0, m.index).replace(/\s+$/, '');
  return { name, key: bare, opensField: before === '' || /[,;|(]$/.test(before) };
}
// the clause a number belongs to, for "בקבלה: Cr 3.7, K 5.3, WBC 13" (decimal points do not end it, ". " does)
export function inAdmissionClause(text, i) {
  const blank = [...text.slice(0, i).matchAll(/\n[ \t]*\n/g)].pop();       // the paragraph: a soft line break must not cut the clause
  const prefix = text.slice(blank ? blank.index + blank[0].length : 0, i);
  const lastStop = prefix.search(/\.\s(?![\s\S]*\.\s)/); // the last ". " (a decimal point has no space after it)
  const seg = prefix.slice(lastStop < 0 ? 0 : lastStop + 2);
  const adm = [...seg.matchAll(/בקבלה|admission|התקבל/gi)].pop();
  if (!adm) return false;
  const dis = [...seg.matchAll(/בשחרור|השחרור|discharge/gi)].pop();
  return !dis || dis.index < adm.index;
}

const DURATION_AFTER = /^\s*(?:שנים|שנה|שנות|חודשים|חודש|שבועות|שבוע|ימים|יום|שעות|שעה|years?|yrs?|y|months?|mos?|weeks?|wks?|days?|hours?|hrs?|kg|ק"ג|קג|קילו)(?![A-Za-zא-ת])/i;
const LINK_WORDS = '(?:ו?כעת|ו?אז|ובהמשך|היה|הייתה|היו|נמדד|נמדדה|עמד\\s+על|יציב|עולה|יורד|עלה|ירד|בהדרגה|שוב|נע|סביב|ל-?|ב-?|was|is|stable\\s+at|rose\\s+to|fell\\s+to|then|now|currently|around)';
const LINK_TAIL = new RegExp(`[\\s,]+(?:${LINK_WORDS}[\\s~\\-]*)+$`);       // "הקריאטינין היה ", "הcreatinine, וכעת "
const LINK_BEFORE = new RegExp(`(?:^|[\\s,])${LINK_WORDS}[\\s~\\-]*$`);   // the word right before a carried number
const CURRENT = /(?:^|[\s,(])(?:וכעת|כעת|עכשיו|currently|now|at present)(?![A-Za-zא-ת])/i;
const HIST_RE = /^\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)/;
const NUM_RE = /(?:(?<![\d.,])|(?<=[A-Za-z]\.))\d+(?:[.,]\d+)?/g;

/** @returns {{labs: Array, headerDates: Array}} items have dateSpec (resolved later in patient.mjs) */
/** opts.terms: the site's own names (see terms.mjs). Returns also `skipped`: what looked like a value but was left out, and why. */
export function extractLabs(rawText, docDate, opts = {}) {
  const lex = lexFor(opts.terms);
  const text = blankPageFurniture(normalize(rawText));
  const dates = findDates(text);
  const inDate = (i) => dates.find((d) => i >= d.start && i < d.end);
  // lab-paragraph header dates: "מעבדה אחרונה <date>:", "בדיקות מ-<date>:", "Labs <date>:"
  const headers = dates.filter((d) => /(?:מעבדה\s+אחרונה|בדיקות\s+מ-?|בדיקות|Labs|מעבדה)\s*$/.test(text.slice(Math.max(0, d.start - 16), d.start)) && /^\s*:/.test(text.slice(d.end, d.end + 3)));
  const header = (i) => [...headers].reverse().find((h) => h.end <= i);
  const lineStarts = [0];
  for (let i = 0; i < text.length; i++) if (text[i] === '\n') lineStarts.push(i + 1);
  const lineOf = (i) => { let lo = 0, hi = lineStarts.length - 1; while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (lineStarts[mid] <= i) lo = mid; else hi = mid - 1; } return lineStarts[lo]; };

  const labs = [], unknown = [], skipped = [];
  // the sentence a position belongs to, up to it ("." + space, or a blank line, ends one; a decimal point does not). Whitespace collapsed:
  // a blanked page break is only spaces.
  const sentenceBefore = (i) => text.slice(Math.max(0, i - 600), i).split(/[.!?;]\s|\n[ \t]*\n/).pop().replace(/\s+/g, ' ');
  // "הקריאטינין היה 1.85 באוגוסט 2021, וכעת עולה שוב ל-2.06": an unnamed number linked into a sentence whose subject is one lab.
  // Only when every lab name in the sentence (outside parentheses) is that same test, no field opens (":") on the way, and a linking word
  // sits right before the number.
  function courseSubject(i) {
    const seg = sentenceBefore(i).slice(-300);
    if (!LINK_BEFORE.test(seg) || /\/\s*$/.test(seg)) return null;
    const flat = seg.replace(/\([^()]*\)/g, (x) => ' '.repeat(x.length));
    if (/\(/.test(flat)) return null;                                  // the number is inside an open parenthesis: not this sentence's value
    let subj = null;
    for (const w of flat.matchAll(/[A-Za-z֐-׿][A-Za-z֐-׿0-9+.\-]*/g)) {
      const hit = matchName(flat.slice(0, w.index + w[0].length) + ' ', lex);
      if (!hit) continue;
      if (subj && subj.hit.test !== hit.test) return null;              // two different labs: whose value it is would be a guess
      if (!subj) subj = { hit, at: w.index + w[0].length };
    }
    if (!subj || /:/.test(flat.slice(subj.at))) return null;
    return subj.hit;
  }
  let skipUntil = 0;

  // history block "(was 2.13 on 18/03, 2.00 in July ...)" after a main value: one entry per comma-separated clause
  // that holds a date and a number. Returns the offset just past the block, or 0 if there is none.
  function readHistory(target, item, mainEnd) {
    const hb = text.slice(mainEnd).match(HIST_RE);
    if (!hb) return 0;
    const bStart = mainEnd + hb[0].indexOf('(') + 1, bEnd = bStart + hb[1].length;
    const bd = dates.filter((d) => d.start >= bStart && d.end <= bEnd);
    if (!bd.length) return 0; // "(eGFR-25)", "(GFR 47)": no date inside, so it is not a history block; its numbers are read on their own
    const cuts = [bStart - 1];
    for (let p = bStart; p < bEnd; p++) if ((text[p] === ',' || text[p] === ';') && !bd.some((d) => p >= d.start && p < d.end)) cuts.push(p);
    cuts.push(bEnd);
    for (let k = 0; k + 1 < cuts.length; k++) {
      const a = cuts[k] + 1, b = cuts[k + 1];
      const ed = bd.filter((d) => d.start >= a && d.end <= b);
      if (!ed.length) continue;
      const seg = text.slice(a, b);
      const nums = [...seg.matchAll(NUM_RE)].filter((x) => !ed.some((d) => a + x.index >= d.start && a + x.index < d.end));
      if (!nums.length) continue;
      const hv = Number(nums[0][0].replace(',', '.'));
      if (!item.test.startsWith('?') && impossible(item.test, hv)) { skipped.push({ test: item.test, value: hv, start: a + nums[0].index, end: a + nums[0].index + nums[0][0].length, reason: 'impossible' }); continue; }
      target.push({ test: item.test, value: hv, written: hv, writtenUnit: null, unit: item.unit, dateSpec: ed[0].spec, hist: true, block: item,
        start: a + nums[0].index, end: a + nums[0].index + nums[0][0].length, nameAlias: item.nameAlias, unknownName: item.unknownName, ...(item.userTerm ? { userTerm: true } : {}) });
    }
    return mainEnd + hb[0].length;
  }
  for (const m of text.matchAll(NUM_RE)) {
    let i = m.index, tok = m[0]; const end = i + tok.length;
    if (i < skipUntil || inDate(i)) continue;
    // names that end in a digit run into their value ("tCO224", "HCO322"): the first digit belongs to the name
    const glued = (text.slice(Math.max(0, i - 12), i).match(/[A-Za-z]+$/) || [''])[0].toLowerCase();
    const dn = lex.digitNames.find((n) => glued.endsWith(n.letters) && tok.startsWith(n.digits) && !/[A-Za-z]/.test(text[i - 1 - n.letters.length] || ''));
    if (dn) { if (tok.length === dn.digits.length) continue; i += dn.digits.length; tok = tok.slice(dn.digits.length); }
    if (DURATION_AFTER.test(text.slice(end, end + 10))) continue;      // "~9 שנים", "3 months", "80 kg": an age, a duration or a weight, never a lab value
    if (/^0\d/.test(tok)) continue;                                   // ids like 000515373, P002
    if (tok.length === 1 && /[A-Za-z]/.test(text[end] || '') && /[A-Za-z]/.test(text[i - 1] || '')) continue; // "Hb1c6.9": the 1 belongs to the name
    if (/^[-–]\d/.test(text.slice(end, end + 2)) || /(?<![A-Za-z])\d[-–]$/.test(text.slice(Math.max(0, i - 3), i))) continue; // reference ranges
    let ls = lineOf(i);
    for (let hops = 0; hops < 2 && ls > 0 && !/[A-Za-z֐-׿]/.test(text.slice(ls, i)); hops++) ls = lineOf(ls - 1); // a line that starts with the value: the name is on the previous line (soft line break)
    if (SKIP_LINE.test(text.slice(ls, i))) continue;
    const pre = text.slice(ls, i).replace(/\s+/g, ' ');            // noise: "יחס  אלבומין/קריאטינין" must still read as one name
    let name = matchName(pre, lex);
    if (!name && ls > 0) {                                           // "Uric\nacid 2.9": a name broken in two by a soft line break
      const pls = lineOf(ls - 1), prev = text.slice(pls, ls).trim();
      if (prev && prev.length <= 30 && !/[.:;|]$/.test(prev)) name = matchName((prev + ' ' + pre).replace(/\s+/g, ' '), lex);
    }
    // narrative: "הקריאטינין היה 1.21 באפריל 2020", "הcreatinine, וכעת 1.71", "…, וכעת עולה שוב ל-2.06" (the name is the sentence's subject)
    let narrative = false;
    if (!name) { const lk = pre.match(LINK_TAIL); if (lk) { const n2 = matchName(pre.slice(0, lk.index).replace(/[,\s]+$/, '') + ' ', lex); if (n2) { name = n2; narrative = true; } } }
    if (!name) { const sub = courseSubject(i); if (sub) { name = sub; narrative = true; } }
    const num = Number(tok.replace(',', '.'));
    const um = text.slice(end, end + 24).match(UNIT_RE);
    const unitText = um ? um[1] : null;
    if (!unitText && DOSE_UNIT.test(text.slice(end, end + 8))) continue; // a dose ("CALCIUM 600 mg - VITAMIN D3"), not a lab value
    if (!name) {
      // "PO4 5.2": a digit glued to a letter and followed by another number is part of the name, not a value
      if (/[A-Za-z]$/.test(text.slice(ls, i)) && /^\s+\d/.test(text.slice(end, end + 3))) continue;
      if (!unitText && /^\d$/.test(tok) && /[A-Za-z]$/.test(text.slice(ls, i))) continue; // the "4" of "PO4 | 3.3 mg/dl"
      // "PO43.1": a short capitals name (a formula: PO4, NH3, CO2) glued to a multi-digit number. The name may end in a digit, so where
      // the value starts is a guess: no value. A word name glued to its value ("Urea nitrogen52", "Natrium142") is not ambiguous.
      if (/(?<![A-Za-z])[A-Z]{1,4}$/.test(text.slice(ls, i)) && /^\d{2}/.test(tok)) { const g0 = i - (text.slice(ls, i).match(/[A-Za-z]+$/) || [''])[0].length; skipped.push({ test: null, name: text.slice(g0, end), value: null, start: g0, end, reason: 'glued' }); continue; }
      const un = unknownName(pre);
      const sepOk = /[:=\-–>]\s*$|הוא\s*$/.test(text.slice(Math.max(ls, i - 4), i));
      if (!un || !(unitText || sepOk || un.opensField)) continue; // dose units were already rejected above
      if (/^[\/A-Za-zא-ת]/.test(text.slice(end, end + 1)) && !unitText) continue; // "130/80", "1c", "2x"
      const weak = !unitText && !/[:=]\s*$/.test(text.slice(Math.max(ls, i - 3), i)); // no unit and no ":" - needs company, see below
      const mainEnd = end + (um ? um[0].length : 0);
      skipUntil = mainEnd;
      const block = { test: '?' + un.key, name: un.name, value: num, written: num, writtenUnit: unitText, unit: unitText, dateSpec: header(i) ? header(i).spec : { kind: 'doc' },
        admission: inAdmissionClause(text, i), hist: false, start: i, end, unknownName: un.name, weak };
      unknown.push(block);
      const end2 = readHistory(unknown, block, mainEnd);
      if (end2) skipUntil = end2;
      continue;
    }
    const unitKey = unitText ? UNIT_KEY.get(unitText.toLowerCase()) : null;
    const cc = toCanonical(name.test, num, unitKey);
    if (narrative && (cc.implausible || impossible(name.test, cc.value) || (unitKey && !unitFits(name.test, unitKey)))) continue; // a story number linked to a lab it cannot be: not that lab's value, and no name of its own
    if ((unitKey && !unitFits(name.test, unitKey)) || cc.implausible || impossible(name.test, cc.value)) {   // the name was matched on a fragment of a longer one ("... אלבומין/קריאטינין 184 mg/g"): never emit a wrong value, surface it
      const mainEnd = end + (um ? um[0].length : 0); skipUntil = mainEnd;
      unknown.push({ test: '?' + name.alias, name: name.alias, value: num, written: num, writtenUnit: unitText, unit: unitText, dateSpec: header(i) ? header(i).spec : { kind: 'doc' },
        admission: inAdmissionClause(text, i), hist: false, start: i, end, unknownName: name.alias, weak: false });
      continue;
    }
    const c = cc;
    const mainEnd = end + (um ? um[0].length : 0);
    const hd = header(i);
    let dateSpec = hd ? hd.spec : { kind: 'doc' };
    if (narrative) {
      // a value told in a story carries the date written right after it ("1.21 באפריל 2020", "~2.6 בסביבות 09/07"), or is the current
      // one ("וכעת …", dated in the post-pass below). Without either its date is unknown: it is not emitted rather than given the note's date.
      if (c.guessed || /^\s*[\/%]/.test(text.slice(end, end + 2))) continue;
      // "ירד ל-19, במרץ היה 23": a date after a comma, or one that a verb follows, opens the next clause and is not this value's
      const after = dates.find((d) => d.start >= mainEnd && d.start - mainEnd <= 14 && /^\s*(?:בסביבות|באמצע|around|in|on)?\s*$/i.test(text.slice(mainEnd, d.start))
        && !/^\s*(?:היה|הייתה|היו|נמדד|נמדדה|was|it was)(?![א-תA-Za-z])/i.test(text.slice(d.end, d.end + 12)));
      let spec = after?.spec;
      if (spec && !spec.y) { // "…היה 2.79 ב-06/06/2024, עלה ל-~3.6 בסביבות 18/07": a story runs forward, the year follows the last dated step
        const from = i - sentenceBefore(i).length;
        const prior = dates.filter((d) => d.start >= from && d.end <= i && d.spec.y).pop();
        // a bare year counts as a step too: "בתחילת 2025" (from January), "באמצע 2025" (June), "בסוף 2024" (December)
        const yr = [...text.slice(from, i).matchAll(/(?:(בתחילת|תחילת|early|באמצע|אמצע|mid|בסוף|סוף|late)\s+)?(?<![\d./-])((?:19|20)\d{2})(?![\d./-])/gi)]
          .filter((x) => !dates.some((d) => from + x.index >= d.start && from + x.index < d.end)).pop();
        const yrAt = yr ? from + yr.index : -1;
        if (prior && prior.start > yrAt) spec = { ...spec, after: { y: prior.spec.y, m: prior.spec.m, d: prior.spec.d || 1 } };
        else if (yr) spec = { ...spec, after: { y: +yr[2], m: /סוף|late/i.test(yr[1] || '') ? 12 : /אמצע|mid/i.test(yr[1] || '') ? 6 : 1, d: 1 } };
      }
      if (after) dateSpec = /בסביבות|around/i.test(text.slice(mainEnd, after.start)) ? { kind: 'around', spec } : spec;
      else if (!CURRENT.test(sentenceBefore(i).slice(-40))) { skipped.push({ test: name.test, value: c.value, start: i, end, reason: 'no_date' }); continue; }
      else dateSpec = { kind: 'doc' };
    }
    // "~1.2 במרץ" (the draw was 1.25): an approximate value told in a story is not a measured value, so it is not a lab row
    if (narrative && /(?:~|כ-|בערך|about|approx\.?)\s*$/i.test(text.slice(Math.max(0, i - 8), i))) { skipped.push({ test: name.test, value: c.value, start: i, end, reason: 'approx' }); continue; }
    skipUntil = mainEnd;
    const item = { test: name.test, value: c.value, written: num, writtenUnit: unitText, unit: c.unit, fuzzyName: name.fuzzy,
      dateSpec, admission: inAdmissionClause(text, i), hist: false, start: i, end, nameAlias: name.alias, ...(narrative ? { narrative: true } : {}), ...(name.user ? { userTerm: true } : {}) };
    labs.push(item);

    const end2 = readHistory(labs, item, mainEnd);
    if (end2) skipUntil = end2;
  }
  // "…וכעת יציב ב-1.71 (eGFR 34). Labs 23.08.21: …": a "current" value in the course paragraph, before the dated lab paragraph, is
  // that latest lab, not a measurement on the note's own date. It takes the next header's date (resolved in patient.mjs).
  for (const l of [...labs, ...unknown]) {
    if (l.hist || l.dateSpec.kind !== 'doc') continue;
    if (!CURRENT.test(sentenceBefore(l.start).slice(-90))) continue;
    const next = headers.find((h) => h.start > l.start && h.start - l.start < 400 && !/\n\s*\n[\s\S]*\n\s*\n/.test(text.slice(l.end, h.start)));
    if (next) l.dateSpec = { kind: 'current', next: next.spec };
  }
  // a weak candidate ("Natrium – 143", "Urea nitrogen 74": no unit, no colon) only counts when recognised labs sit right next to it
  const anchors = labs.filter((l) => !l.hist).map((l) => l.start);
  const dropped = new Set(unknown.filter((u) => !u.hist && u.weak && !anchors.some((p) => Math.abs(p - u.start) <= 160)));
  const kept = unknown.filter((u) => !dropped.has(u.hist ? u.block : u));
  return { labs, unknown: kept, headerDates: headers, skipped };
}
