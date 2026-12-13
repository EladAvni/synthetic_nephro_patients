// Medications, diagnoses, events, CKD stage and document type: everything except labs.
import { EVENTS, ICD_GROUPS, W, ws } from './lexicon.mjs';
import { normalize } from './labs.mjs';
import { findDates, iso } from './dates.mjs';
const ONCE = /חד[- ]פעמי|single dose|one[- ]time|\bonce\b/i;

// the lexicons are plain JSON next to this file: read from disk under Node (tests), fetched from the file server in the browser
const isNode = typeof process !== 'undefined' && !!process.versions?.node;
const load = async (f) => {
  const url = new URL(`./data/${f}`, import.meta.url);
  return isNode ? JSON.parse((await import('node:fs')).readFileSync(url, 'utf8')) : (await fetch(url)).json();
};
export const DRUGS = await load('drugs.json');
const DX = await load('dx.json');

// short in-hospital / acute-course drugs: never part of the chronic list
export const TRANSIENT = new Set(['enoxaparin', 'ceftriaxone', 'amoxicillin', 'colchicine', 'oxycodone']);

const drugNames = Object.entries(DRUGS).flatMap(([key, d]) => d.names.map((n) => ({ key, name: n.toLowerCase() })))
  .sort((a, b) => b.name.length - a.name.length);
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');
const DRUG_RE = new RegExp(`(?<![A-Za-z])(${drugNames.map((d) => ws(esc(d.name))).join('|')})(?![A-Za-z])`, 'gi');
const nm = (s) => s.toLowerCase().replace(/\s+/g, ' ');   // a matched name with noisy blanks is looked up with single blanks
const DRUG_KEY = new Map(drugNames.map((d) => [d.name, d.key]));

// ------------------------------------------------------------------ document type
// Which unit names mean a nephrology clinic. A site can add its own (the rules screen); built-ins first.
export const NEPHRO_UNIT_CUES = ['נפרולוג', 'nephrolog', 'דיאליזה', 'dialysis', 'מרפאת כליות', 'kidney clinic', 'renal clinic'];
const unitOf = (head) => (head.match(/(?:שם יחידה|יחידה|מחלקה|מרפאה|unit|department|clinic)\s*:\s*([^\n|]+)/i) || [])[1]?.trim() || null;
// nephrology content, for a note that names no unit: a CKD stage, eGFR, creatinine trend, dialysis
const NEPHRO_CONTENT = /CKD|אי ספיקת כליות|מחלת כליות כרונית|eGFR|קריאטינין|creatinine|דיאליזה|dialysis|נפרולוג/gi;

/** The document's type and the reason, in words the rules screen can show. Types whose undated values may take the document's
 *  own date: lab_report, family_doctor_note, ed_note, clinic_note (another named clinic). nephrology_visit and unknown never do. */
export function classifyDocWhy(text, cues = {}) {
  const head = text.slice(0, 500);
  if (W(/MEDILAB|מעבדה מרכזית|מעבדה אזורית/).test(head)) return { type: 'lab_report', why: 'כותרת של דוח מעבדה' };
  if (W(/מכתב שחרור/).test(head)) return { type: 'discharge_letter', why: '"מכתב שחרור" בכותרת' };
  if (W(/פענוח|מכון דימות/).test(head)) return { type: 'imaging_report', why: 'כותרת של פענוח הדמיה' };
  if (W(/חדר מיון/).test(head)) return { type: 'ed_note', why: '"חדר מיון" בכותרת' };
  const unit = unitOf(head);
  const nephro = [...NEPHRO_UNIT_CUES, ...(cues.nephroUnits || [])].map((c) => c.toLowerCase());
  if (unit && nephro.some((c) => unit.toLowerCase().includes(c))) return { type: 'nephrology_visit', why: `יחידה: ${unit}` };
  if (W(/רופא\/ת משפחה|מרפאת משפחה|family (?:doctor|medicine)/i).test(head)) return { type: 'family_doctor_note', why: 'רופא/ת משפחה בכותרת' };
  if (unit) return { type: 'clinic_note', why: `יחידה אחרת: ${unit}` };
  // no unit line: the old title alone is not enough (other clinics use it too); it takes nephrology content as well
  const hits = (text.match(NEPHRO_CONTENT) || []).length;
  if (W(/סיכום ביקור רפואי/).test(head) && hits >= 3) return { type: 'nephrology_visit', why: '"סיכום ביקור רפואי" ותוכן נפרולוגי' };
  return { type: 'unknown', why: 'לא זוהה סוג המסמך' };
}
export const classifyDoc = (text, cues) => classifyDocWhy(text, cues).type;

// ------------------------------------------------------------------ medications
/** @returns [{key, kind: list|stop|start|resume|hold|rx|taken|nsaid_stopped, lineText}] */
export function extractMeds(rawText, docType) {
  const text = normalize(rawText);
  const out = [];
  const lines = text.split('\n');
  let inList = false;
  for (const line of lines) {
    // the standing medication list: "תרופות קבועות:", "תרופות ומתן תרופות:", "רשימת תרופות:", "Medications:" (a heading line of its own)
    if (/^\s*(?:תרופות קבועות|תרופות ומתן תרופות|רשימת תרופות|טיפול תרופתי(?: קבוע)?|תרופות|medications|current medications)\s*:?\s*$/i.test(line) || /^תרופות קבועות/.test(line)) { inList = true; continue; }
    if (inList && !line.trim()) inList = false;
    const keys = [...new Set([...line.matchAll(DRUG_RE)].map((m) => DRUG_KEY.get(nm(m[1]))))];
    let kind = null;
    if (inList && docType === 'nephrology_visit') kind = ONCE.test(line) ? 'once' : 'list';
    else if (/^\*\*\s*להפסיק/.test(line)) kind = 'stop';
    else if (/^\*\*\s*להתחיל/.test(line)) kind = 'start';
    else if (/^\*\*\s*לחדש/.test(line)) kind = 'resume';
    else if (/הופסקו זמנית:/.test(line)) kind = 'hold';
    else if (/^טיפול:/.test(line) || /ניתן\s/.test(line)) kind = 'rx';
    else if (/נטל\/ה/.test(line)) kind = 'taken';
    else if (/טופל\/ה ב-/.test(line) || /שטופל ב-/.test(line)) kind = 'treated';
    if (kind === 'hold') { // only the names after the colon, not the whole line
      const seg = line.split('הופסקו זמנית:')[1].split('.')[0];
      for (const m of seg.matchAll(DRUG_RE)) out.push({ key: DRUG_KEY.get(nm(m[1])), kind });
      continue;
    }
    if (kind === 'rx' && !/^טיפול:/.test(line)) { // "…הופסק NSAIDs, ניתן colchicine 0.5 mg": only the drug after "ניתן"
      const seg = line.split('ניתן')[1] || '';
      for (const m of seg.matchAll(DRUG_RE)) out.push({ key: DRUG_KEY.get(nm(m[1])), kind });
      continue;
    }
    if (kind === 'taken') { // "נטל/ה NAXYN … שקיבל/ה במוקד לפני כשבוע"
      const week = /לפני כשבוע/.test(line) ? 7 : 0;
      for (const k of keys) out.push({ key: k, kind, daysBefore: week });
      continue;
    }
    if (kind === 'once') { // "FERINJECT 500 mg IV   500 mg   חד פעמי   13.7.25": a single dose given on that date, not a standing drug
      const d = findDates(line).find((x) => x.spec.kind === 'day');
      for (const k of keys) out.push({ key: k, kind, given: d ? iso(d.spec.y, d.spec.m, d.spec.d) : null });
      continue;
    }
    if (kind === 'treated') { for (const k of keys) out.push({ key: k, kind }); continue; }
    if (kind) for (const k of keys) out.push({ key: k, kind });
    if (/הופסק NSAIDs/.test(line)) out.push({ key: null, kind: 'nsaid_stopped' });
  }
  return out;
}

// ------------------------------------------------------------------ diagnoses
const DX_BY_NAME = new Map();
for (const e of DX) DX_BY_NAME.set(e.name, e);
const DX_NAMES = [...DX_BY_NAME.keys()].filter((n) => n.length >= 6).sort((a, b) => b.length - a.length);
const DX_RE = new RegExp(`(?<![a-z])(${DX_NAMES.map((n) => ws(esc(n))).join('|')})(?![a-z])`, 'gi');

export function icdRelevance(icd) {
  for (const [re, rel] of ICD_GROUPS) if (re.test(icd)) return rel;
  return 'unrelated';
}

/** @returns [{icd, name, relevance}] unique by icd+name */
export function extractDiagnoses(rawText) {
  const text = normalize(rawText);
  const found = new Map();
  const add = (icd, name, relevance) => { const k = icd + '|' + name; if (!found.has(k)) found.set(k, { icd, name, relevance }); };
  // 1. ICD table rows: "585.3    | CHRONIC KIDNEY DISEASE (CKD)"
  for (const m of text.matchAll(/^(\d{3}(?:\.\d{1,2})?|V\d\d(?:\.\d{1,2})?)\s*\|\s*(.+)$/gm)) {
    const name = nm(m[2].trim());
    const e = DX_BY_NAME.get(name);
    add(m[1], name, e && e.icd === m[1] ? e.relevance : icdRelevance(m[1]));
  }
  // 2. names known from the lexicon anywhere in the text (prose "בנוסף chronic obstructive …", "אבחנה: …")
  for (const m of text.matchAll(DX_RE)) {
    const e = DX_BY_NAME.get(nm(m[1]));
    if (e) add(e.icd, e.name, e.relevance);
  }
  return [...found.values()];
}

// ------------------------------------------------------------------ events
const EV_HE = Object.entries(EVENTS).filter(([, e]) => e.he).map(([type, e]) => ({ type, re: new RegExp(ws(e.he), 'i') }));

/** History/narrative events from nephrology notes. date: {year}|{year,month}|{window:true} */
export function extractNarrativeEvents(rawText) {
  const text = normalize(rawText);
  const out = [];
  for (const clause of text.split(/[;\n]|\.\s/)) {
    for (const { type, re } of EV_HE) {
      if (!re.test(clause)) continue;
      if (type === 'contrast_ct' && !/CT/.test(clause)) continue;
      if (type === 'pneumonia_aki' && !/AKI|פגיעה כלייתית/.test(clause)) continue;
      if (type === 'gout_nsaid' && !/NSAID|naproxen|etoricoxib/i.test(clause)) continue;
      if (type === 'covid' && /חיובי/.test(clause)) continue;
      if (type === 'new_af' && !/שאובחן/.test(clause)) continue;
      let date = { window: true };
      const my = clause.match(/ב-?(\d{1,2})\/(\d{4})/);
      const y = clause.match(/(?:ב-?|\()(\d{4})\b/);
      if (my) date = { year: +my[2], month: +my[1] };
      else if (y) date = { year: +y[1] };
      out.push({ type, date });
    }
  }
  return out;
}

/** One-event documents (discharge letters, clinic notes, ED, imaging, family doctor). Date = document date. */
export function extractDocEvents(rawText, docType) {
  if (docType === 'nephrology_visit' || docType === 'lab_report') return [];
  const text = normalize(rawText);
  const body = text.split(/-{10,}\n/)[1] || text;
  const dxLines = body.split('\n').filter((l) => /^(אבחנה|אבחנות):/.test(l)).join('\n');
  const out = [];
  for (const [type, e] of Object.entries(EVENTS)) {
    if (!e.en) continue;
    if (type === 'contrast_ct') {
      if (docType === 'imaging_report' && /CT/.test(body) && /חומר ניגוד/.test(body)) out.push({ type, date: { doc: true } });
      continue;
    }
    if (type === 'mva') { if (docType === 'ed_note' || e.en.test(dxLines)) out.push({ type, date: { doc: true } }); continue; }
    if (type === 'pneumonia_aki' || type === 'urosepsis') { if (e.en.test(dxLines) && /ACUTE KIDNEY INJURY/.test(dxLines)) out.push({ type, date: { doc: true } }); continue; }
    if (type === 'new_af') { if (e.en.test(dxLines) && docType === 'discharge_letter') out.push({ type, date: { doc: true } }); continue; }
    if (type === 'rygb') { if (e.en.test(dxLines)) out.push({ type, date: { doc: true } }); continue; }
    if (type === 'gout_nsaid') { if (e.en.test(body)) out.push({ type, date: { doc: true } }); continue; }
    if (e.en.test(dxLines)) out.push({ type, date: { doc: true } });
  }
  return out;
}

// ------------------------------------------------------------------ CKD stage
export function extractCkd(rawText) {
  const t = normalize(rawText);
  let m = t.match(/ckd-(\d[ab]?)-(a\d)/i);
  if (m) return { stage: m[1].toLowerCase(), alb: m[2].toUpperCase() };
  m = t.match(/(?:CKD|מחלת כליות כרונית)\s*שלב\s*(\d[ab]?)(?:\s+(A\d))?/i);
  if (m) return { stage: m[1].toLowerCase(), alb: m[2] ? m[2].toUpperCase() : null };
  return null;
}

export const hasDialysis = (t) => /בהמודיאליזה/.test(t);
/** "בהמודיאליזה מאז 2025" / "בהמודיאליזה 3 פעמים בשבוע מאז 06/2025" -> {year, month?} (most precise wins) */
export function dialysisSince(rawText) {
  const text = normalize(rawText);
  let best = null;
  for (const m of text.matchAll(/בהמודיאליזה[^.\n]*?מאז\s*(?:(\d{1,2})\/)?(\d{4})/g)) {
    const cand = { year: +m[2], ...(m[1] ? { month: +m[1] } : {}) };
    if (!best || (cand.month && !best.month)) best = cand;
  }
  return best;
}
export const hasTransplant = (t) => /השתלת כליה|שתל כליה|KIDNEY TRANSPLANT/.test(t);
