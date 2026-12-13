// The organizer panel (Hebrew, RTL), drawn over the EMR page in a shadow root. Memory only: nothing is stored, nothing leaves the page.
// Every item is a button that opens its source: the document text with the matched span highlighted, plus a link back to the EMR page.
// A navigation aid, not clinical decision support.
import { LAB_ORDER, LAB_HE, REF, CLASS_HE, EVENT_HE, ACUTE, DOC_TYPE_HE } from './panel-data.mjs';
import { newestFirst, locateDrug, locateDx, locateEvent, locateCkd, locateDialysis, locateTransplant, primaryDiagnosis } from './locate.mjs';
import { MONTHS_HE } from './lexicon.mjs';
import { DRUGS, classifyDoc } from './clinical.mjs';
import { toDays, fromDays } from './dates.mjs';
import { pageDocs, pageIdentity } from './identity.mjs';
import { findDates, iso } from './dates.mjs';
import { asWritten, orderedSources, albuminuria, change, rangeSide } from './panel-logic.mjs';
import { labNames, emptyTerms, termProblem, TESTS } from './terms.mjs';
import { NEPHRO_UNIT_CUES } from './clinical.mjs';

const CSS = `
:host{all:initial}
.p{position:fixed;top:0;right:0;bottom:0;width:460px;z-index:2147483000;background:#fff;color:#1c2733;font:14px/1.45 Arial,sans-serif;direction:rtl;text-align:right;
 border-left:3px solid #2c4f7c;box-shadow:-4px 0 18px rgba(0,0,0,.25);display:flex;flex-direction:column}
.p.min{bottom:auto}.p.min .body{display:none}
.p.l{right:auto;left:0;border-left:0;border-right:3px solid #2c4f7c;box-shadow:4px 0 18px rgba(0,0,0,.25)}
.top{background:#2c4f7c;color:#fff;padding:8px 12px;display:flex;align-items:center;gap:8px}.top b{flex:1;font-size:15px}
.top button{background:none;border:1px solid #9bb;color:#fff;border-radius:3px;cursor:pointer;padding:0 7px}
.body{overflow:auto;padding:10px 12px;flex:1}
h3{margin:14px 0 6px;font-size:14px;border-bottom:1px solid #d5dde6;padding-bottom:3px;color:#2c4f7c}
.kv{display:grid;grid-template-columns:auto 1fr;gap:3px 10px}.kv span:nth-child(odd){color:#667}
button.src{all:unset;cursor:pointer;color:#17407a;text-decoration:underline dotted}button.src:hover{background:#eef4fc}button.src:focus-visible{outline:2px solid #17407a}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:3px 5px;border-bottom:1px solid #eef1f4;vertical-align:middle}th{text-align:right;color:#667;font-weight:normal}
tr.lab>td:first-child{font-weight:bold}.abn{color:#b00020;font-weight:bold}.delta{color:#667;font-size:12px}.orig{color:#556;font-size:12px;white-space:nowrap}td.lt .orig{display:block}button.src{white-space:nowrap}.since{white-space:nowrap;font-size:11px}.arrow{font-weight:bold}.old{color:#889}
.chip{display:inline-block;font-size:11px;padding:0 6px;border-radius:9px;background:#eef1f4;margin-inline-start:4px}.chip.warn{background:#fde7e9;color:#b00020}.chip.renal{background:#e3efe6}.chip.related{background:#fff3d6}
details{margin:4px 0}summary{cursor:pointer;color:#445}ul{margin:2px 0;padding-inline-start:18px}li{margin:2px 0}.muted{color:#778;font-size:12px}
.ctl{display:flex;gap:12px;flex-wrap:wrap;align-items:center;background:#f5f8fb;padding:6px 8px;margin:8px 0;font-size:12px}.ctl input{width:44px}
.warnbox{background:#fff3d6;border:1px solid #e0b43c;padding:6px 8px;margin:6px 0;font-size:13px}.warnbox b{color:#8a5a00}.okline{font-size:12px;color:#445;margin:4px 0}
.who{font-size:15px;font-weight:bold;margin:2px 0 4px}.who span{font-weight:normal;color:#445}
.msg{padding:18px 14px}.msg button{margin-top:10px}
.foot{font-size:11px;color:#667;margin-top:14px;border-top:1px solid #d5dde6;padding-top:6px}
.ov{position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:2147483001;display:flex;align-items:center;justify-content:center}
.sv{background:#fff;width:min(760px,92vw);max-height:86vh;display:flex;flex-direction:column;border:2px solid #2c4f7c;direction:rtl}
.sv header{background:#2c4f7c;color:#fff;padding:8px 12px;display:flex;gap:10px;align-items:center}.sv header b{flex:1}
.sv header a,.sv header button{color:#fff;background:none;border:1px solid #9bb;border-radius:3px;padding:1px 8px;cursor:pointer;text-decoration:none;font-size:13px}
.sv pre{margin:0;padding:12px;overflow:auto;white-space:pre-wrap;font:13px/1.55 Consolas,'Courier New',monospace;direction:auto;unicode-bidi:plaintext}
mark{background:#ffd54a;padding:0 1px}
svg.sp{vertical-align:middle}
.rec{background:#fde7e9;border:1px solid #b00020;padding:6px 8px;margin:6px 0;font-size:13px}.rec b{color:#b00020}
.steps{list-style:none;padding:0;margin:4px 0}.steps li{margin:3px 0}.steps label,.chk label{cursor:pointer}.ic{display:inline-block;width:1.3em;text-align:center}
li[data-state=done] .ic{color:#1b7a3a}li[data-state=empty] .ic,li[data-state=fail] .ic{color:#b00020}
.btn{background:#fff;border:1px solid #2c4f7c;color:#2c4f7c;border-radius:3px;cursor:pointer;padding:2px 8px;margin-inline-end:6px;font-size:12px}.btn:disabled{opacity:.5;cursor:default}
.chk{list-style:none;padding:0;margin:4px 0}.chk li{margin:3px 0}.chk input:checked+span{color:#778;text-decoration:line-through}
.chip.mine{background:#e6e1f7;color:#3d2a86}.rules h4{margin:10px 0 4px;font-size:13px;color:#2c4f7c}.rules .row{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:4px 0}.rules input[type=text]{width:130px}.rules select,.teach select{font-size:12px}.err{color:#b00020;font-size:12px}.okmsg{color:#1b7a3a;font-size:12px}.names{font-size:12px;color:#445}.names b{color:#3d2a86}.x{all:unset;cursor:pointer;color:#b00020;padding:0 4px}.why{font-size:11px;color:#778}
`;

// ---------------------------------------------------------------- small helpers
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v != null && v !== false) e.setAttribute(k, v === true ? '' : v);
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) e.append(k.nodeType ? k : document.createTextNode(String(k)));
  return e;
}
const dmy = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
const monthName = (iso) => `${MONTHS_HE[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;

/** A date the way it is known: a day only when the day is known; a month stays a month; a window stays a window. Never an invented day. */
export function fmtDate(precision, date, lo, hi) {
  if (precision === 'day') return dmy(date);
  if (precision === 'month') return monthName(date);                      // date is YYYY-MM
  if (precision === 'year') return String(date);
  if (precision === 'window') return lo && hi ? `בין ${dmy(lo)} ל-${dmy(hi)}` : 'טווח לא ידוע';
  return 'תאריך לא ידוע';
}
import { sortKey } from './panel-logic.mjs';
const fmtNum = (v) => { const s = Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2); return s.includes('.') ? s.replace(/\.?0+$/, '') : s; };
export function isAbnormal(test, v) {
  const r = REF[test]; if (!r) return false;
  return (r[0] != null && v < r[0]) || (r[1] != null && v > r[1]);
}

function sparkline(points, abn, pick) {
  const W = 68, H = 22, ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg'); svg.setAttribute('class', 'sp'); svg.setAttribute('width', W); svg.setAttribute('height', H); svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  if (points.length < 2) return svg;
  const t0 = points[0].t, t1 = points[points.length - 1].t || 1, vs = points.map((p) => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
  const xy = points.map((p) => [3 + (W - 6) * (t1 === t0 ? 1 : (p.t - t0) / (t1 - t0)), H - 3 - (H - 6) * (hi === lo ? 0.5 : (p.v - lo) / (hi - lo))]);
  const line = document.createElementNS(ns, 'polyline');
  line.setAttribute('points', xy.map((q) => q.join(',')).join(' ')); line.setAttribute('fill', 'none'); line.setAttribute('stroke', '#2c4f7c'); line.setAttribute('stroke-width', '1.5');
  svg.append(line);
  xy.forEach((q, i) => {                       // every point is a result: click it to see where it was written
    const isLast = i === xy.length - 1, g = document.createElementNS(ns, 'g');
    const dot = document.createElementNS(ns, 'circle'); dot.setAttribute('cx', q[0]); dot.setAttribute('cy', q[1]); dot.setAttribute('r', isLast ? 2.8 : 2.2); dot.setAttribute('fill', isLast && abn ? '#b00020' : '#2c4f7c');
    const hit = document.createElementNS(ns, 'circle'); hit.setAttribute('cx', q[0]); hit.setAttribute('cy', q[1]); hit.setAttribute('r', 5); hit.setAttribute('fill', 'transparent');
    g.setAttribute('data-pt', String(i)); g.setAttribute('role', 'button'); g.setAttribute('tabindex', '0'); g.setAttribute('style', 'cursor:pointer'); g.setAttribute('aria-label', `${points[i].label}: ${fmtNum(points[i].v)}. פתח את המקור`);
    g.__srcs = points[i].srcs; g.__pick = pick;
    g.append(hit, dot); svg.append(g);
  });
  const title = document.createElementNS(ns, 'title'); title.textContent = points.map((p) => `${p.label}: ${fmtNum(p.v)}`).join('\n') + '\nלחץ על נקודה כדי לראות היכן נכתב הערך'; svg.append(title);
  return svg;
}

// the page's own margin, kept while the panel is docked (one panel at a time, so one slot)
let saved = null;
function undock() { if (saved) { const de = document.documentElement; if (saved.val) de.style.setProperty(saved.prop, saved.val, saved.pri); else de.style.removeProperty(saved.prop); saved = null; } }

/** a small panel with only a message and a re-read button (after a reset or a patient change) */
export function mountEmpty(message, opts = {}) {
  undock();
  document.getElementById('librarian-host')?.remove();
  const host = h('div', { id: 'librarian-host' }), root = host.attachShadow({ mode: 'open' });
  const panel = h('div', { class: 'p min', dir: 'rtl', lang: 'he', role: 'complementary', 'aria-label': 'ספרן' });
  const again = opts.reread ? h('button', { type: 'button', 'data-reread': true }, '↻ קרא מחדש') : null;
  const x = h('button', { type: 'button', 'data-x': true, title: 'סגור' }, '×');
  panel.append(h('div', { class: 'top' }, h('b', {}, 'ספרן'), x), h('div', { class: 'msg', 'data-empty': true, role: 'status' }, h('div', {}, message), again));
  panel.style.cssText = 'bottom:auto';
  root.append(h('style', {}, CSS), panel);
  panel.addEventListener('click', (e) => { if (e.target.closest('[data-reread]')) opts.reread(); else if (e.target.closest('[data-x]')) host.remove(); });
  document.documentElement.append(host);
}

// ---------------------------------------------------------------- the panel
export function mountPanel(result, opts = {}) {
  // Everything is drawn from the last result: update() swaps it and redraws, so the panel fills in while documents arrive.
  let pred, scans, docs, byId, dateOf, asOf, labsBy, idn, cs, newestScan, egfr, terms;
  const st = { labMonths: opts.labMonths ?? 12, acuteYears: opts.acuteYears ?? 2 };
  // what the doctor sees about the reading itself: progress, the saved path and how each step went, the recording, and the check-offs (memory only)
  const ui = { running: false, steps: null, recording: null, note: null, hasRecipe: false, checks: new Map(), lists: { path: [], att: [] }, ...(opts.ui || {}) };
  const latestOf = (t) => { const d = (labsBy[t] || []).filter((r) => r.precision !== 'window').sort((a, b) => (sortKey(a) < sortKey(b) ? -1 : 1)); return d[d.length - 1]; };
  function load(r) {
    result = r; pred = r.pred; scans = r.scans || []; terms = r.terms || emptyTerms();
    docs = newestFirst(r.docs.map((d) => ({ id: d.id, text: d.text, url: d.url })));
    byId = new Map(r.docs.map((d) => [d.id, d])); dateOf = new Map(docs.map((d) => [d.id, d.date]));
    asOf = docs.find((d) => d.date)?.date || pred.firstDocDate;               // "now" = the newest document, so the panel does not depend on today's date
    labsBy = {}; for (const x of pred.labs) (labsBy[x.test] ||= []).push(x);
    idn = r.identity || {}; cs = r.crawl || {};
    newestScan = scans.map((x) => { const d = findDates(x.label || '').find((y) => y.spec.kind === 'day'); return d ? iso(d.spec.y, d.spec.m, d.spec.d) : null; }).filter(Boolean).sort().pop();
    egfr = latestOf('egfr')?.value;
  }
  load(result);

  const host = h('div', { id: 'librarian-host' });
  const root = host.attachShadow({ mode: 'open' });
  const panel = h('div', { class: 'p', dir: 'rtl', lang: 'he', role: 'complementary', 'aria-label': 'ספרן: סיכום מטופל' });
  root.append(h('style', {}, CSS), panel);
  let viewer = null;

  // ---- source viewer
  function closeViewer() { viewer?.remove(); viewer = null; }
  function openSource(srcs, i = 0) {
    closeViewer();
    const s = srcs[i], d = byId.get(s.doc);
    const body = h('pre', { dir: 'auto' }, d ? [d.text.slice(0, s.start), h('mark', { 'data-hit': true }, d.text.slice(s.start, s.end)), d.text.slice(s.end)] : 'המסמך אינו זמין');
    const type = d ? DOC_TYPE_HE[classifyDoc(d.text, terms)] || 'מסמך' : 'מסמך';
    viewer = h('div', { class: 'ov', 'data-viewer': true, role: 'dialog', 'aria-modal': 'true' }, h('div', { class: 'sv' },
      h('header', {}, h('b', {}, `${type}${dateOf.get(s.doc) ? ' · ' + dmy(dateOf.get(s.doc)) : ''}${srcs.length > 1 ? ` · אותו ערך כתוב ב-${srcs.length} מסמכים (${i + 1} מתוך ${srcs.length})` : ''}`),
        srcs.length > 1 && h('button', { type: 'button', 'data-prev': true, onclick: null }, '‹'), srcs.length > 1 && h('button', { type: 'button', 'data-next': true }, '›'),
        d && h('a', { href: d.url, target: '_blank', rel: 'noopener', 'data-open': true }, 'פתח במערכת'), h('button', { type: 'button', 'data-close': true }, '×')), body));
    viewer.addEventListener('click', (e) => {
      if (e.target === viewer || e.target.closest('[data-close]')) closeViewer();
      else if (e.target.closest('[data-prev]')) openSource(srcs, (i + srcs.length - 1) % srcs.length);
      else if (e.target.closest('[data-next]')) openSource(srcs, (i + 1) % srcs.length);
    });
    root.append(viewer);
    viewer.querySelector('mark')?.scrollIntoView({ block: 'center' });
  }

  /** an item that opens its source; without a source it is shown as plain text and marked, so tests can prove there are none */
  const src = (label, sources, extra = {}) => sources?.length
    ? h('button', { type: 'button', class: 'src', 'data-src': true, onclick: null, ...extra }, label)
    : h('span', { 'data-nosrc': true, ...extra }, label);
  panel.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-src], [data-pt]'); if (!b?.__srcs) return;
    openSource(b.__srcs, 0);
  });
  panel.addEventListener('keydown', (e) => { const b = e.target.closest?.('[data-pt]'); if (b && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); openSource(b.__srcs, 0); } });
  const withSrc = (btn, sources) => { btn.__srcs = sources; return btn; };
  const item = (label, sources, extra) => withSrc(src(label, sources, extra), sources);

  // ---- data
  const monthsAgo = (key) => (toDays(asOf) - toDays(key.length === 7 ? key + '-28' : key)) / 30.4;
  const origNote = (row) => { const w = asWritten(row, (id) => byId.get(id)?.text); return w ? h('span', { class: 'orig', 'data-orig': true }, ' (במקור: ', h('bdi', { dir: 'ltr' }, `${w.value}${w.unit ? ' ' + w.unit : ''}`), ')') : null; };
  /** value (clickable, opens the as-written text), an optional range arrow with its own label, and the as-written value when it was converted */
  const valueNodes = (row, side, extra = {}) => {
    const arrow = side ? h('span', { class: 'arrow', role: 'img', title: side === 'low' ? 'מתחת לטווח' : 'מעל לטווח', 'aria-label': side === 'low' ? 'מתחת לטווח' : 'מעל לטווח', 'data-range': side }, side === 'low' ? ' ↓' : ' ↑') : null;
    return [item([`${fmtNum(row.value)} ${row.unit || ''}`, arrow], orderedSources(row), { dir: 'ltr', ...extra }), origNote(row)];
  };

  // ---- patient identity and coverage: what was read, what was not, and which patient it is
  const incomplete = () => !!(cs.failed || cs.stale || cs.error || (newestScan && asOf && newestScan > asOf));
  function warnList() {
    const w = [];
    if (cs.failed) w.push({ k: 'failed', t: `${cs.failed} בקשות לדפים או מסמכים נכשלו` });
    if (cs.stale) w.push({ k: 'stale', t: `${cs.stale} קישורים פגי תוקף לא נקראו` });
    if (cs.error) w.push({ k: 'error', t: /session|login/i.test(cs.error) ? 'ההתחברות למערכת פגה בזמן הקריאה: התחבר מחדש ולחץ "קרא מחדש"' : `הקריאה נעצרה באמצע (${cs.error})` });
    if (scans.length) w.push({ k: 'scans', t: `${scans.length} מסמכים סרוקים לא נקראו${newestScan && asOf && newestScan > asOf ? `, ובהם סריקה מ-${dmy(newestScan)}, חדשה מהמסמך האחרון שנקרא` : ''}` });
    if (idn.dropped?.length) w.push({ k: 'dropped', t: `${idn.dropped.length} מסמכים של מטופל אחר הוסרו ולא נכללו` });
    if (idn.pageMismatch) w.push({ k: 'mismatch', t: 'המטופל המוצג בדף שונה מזה שבמסמכים: ודא שאתה בתיק הנכון' });
    if (idn.source === 'none') w.push({ k: 'noid', t: 'לא נמצאה זהות מטופל במסמכים: לא ניתן לוודא שהכול שייך לאותו מטופל' });
    else if (idn.unverified > docs.length / 2) w.push({ k: 'unverified', t: `${idn.unverified} מתוך ${docs.length} מסמכים ללא זהות מטופל: לא ניתן לוודא שייכות` });   // a few (portal notices, the problem-list page) are normal and only noted below
    return w;
  }
  function coverage() {
    const warn = warnList().map((x) => x.t), inc = incomplete();
    return h('section', { 'data-section': 'coverage', role: 'status' },
      idn.expected ? h('div', { class: 'who', 'data-who': true }, 'מטופל: ', idn.name || '', ' ', h('span', { dir: 'ltr' }, `ת.ז. ${idn.expected}`)) : null,
      h('div', { class: 'okline', 'data-read': true }, `נקראו ${docs.length} מסמכים · ${cs.requests ?? '?'} בקשות${cs.retries ? ` · ${cs.retries} ניסיונות חוזרים` : ''}${idn.unverified && idn.source !== 'none' ? ` · ${idn.unverified} ללא זהות מטופל בכותרת` : ''}`),
      warn.length ? h('div', { class: 'warnbox', 'data-warn': true }, h('b', {}, 'שים לב: '), h('ul', {}, warn.map((x) => h('li', {}, x))),
        inc ? h('div', { 'data-stale': true }, `ייתכן שחסרים מסמכים, ולכן ערכים שמסומנים "אחרון" אולי אינם העדכניים ביותר. המסמך האחרון שנקרא: ${asOf ? dmy(asOf) : '?'}.`) : null) : null);
  }

  // ---- the reading itself: progress, the saved path, the recording, and what the doctor wants to check off
  const check = (key, text, extra = {}) => h('label', {}, h('input', { type: 'checkbox', 'data-check': key, checked: ui.checks.has(key) }), ' ', h('span', {}, text), extra.after);
  function progress() {
    if (!ui.running && !ui.note) return null;
    return h('section', { 'data-section': 'progress', role: 'status' },
      ui.running ? h('div', { class: 'warnbox', 'data-partial': true }, h('b', {}, 'הקריאה בעיצומה: '), `נקראו ${docs.length} מסמכים עד כה. הנתונים חלקיים, וערכים שמסומנים "אחרון" עשויים להתעדכן.`) : null,
      ui.note ? h('div', { class: 'okline', 'data-note': true }, ui.note) : null);
  }
  const STATE_HE = { wait: 'ממתין', run: 'נקרא…', done: 'נקרא', empty: 'ריק', fail: 'נכשל' }, ICON = { wait: '○', run: '…', done: '✔', empty: '∅', fail: '✖' };
  const pathCount = () => { const st2 = ui.steps || [], seen = st2.filter((x) => ui.checks.has('step:' + x.id)).length; return `${st2.filter((x) => x.state === 'done').length} מתוך ${st2.length} נקראו · ${seen} סומנו`; };
  function pathSection() {
    const rec = ui.recording, steps = ui.steps;
    ui.lists.path = steps ? steps.map((x) => 'step:' + x.id) : [];
    return h('section', { 'data-section': 'path' }, h('h3', {}, 'מסלול הקריאה', steps ? h('span', { class: 'chip', 'data-count': 'path' }, pathCount()) : null),
      rec ? h('div', { class: 'rec', 'data-recording': true, role: 'status' },
        h('b', {}, '● מקליט מסלול'), ' עבור בין המסכים כרגיל (מעבדה, ביקורים, תרופות…) ולחץ "סיים". נקלטו ', h('b', { 'data-rec-count': true }, String(rec.steps.length)), ' שלבים.',
        h('ul', {}, rec.steps.map((x) => h('li', { 'data-rec-step': true }, x.label))),
        h('div', {}, h('button', { type: 'button', class: 'btn', 'data-teach-finish': true, disabled: rec.busy }, rec.busy ? 'בודק את השלבים…' : 'סיים ושמור'), h('button', { type: 'button', class: 'btn', 'data-teach-cancel': true, disabled: rec.busy }, 'בטל')),
        h('div', { class: 'muted' }, 'נשמרת רק צורת הכתובות (בלי שם, ת.ז., תאריכים או ערכים).')) : null,
      steps ? [h('div', { class: 'muted' }, 'סמן מה שעיינת בו. הסימונים נשמרים בזיכרון הדף בלבד.'),
        h('ul', { class: 'steps' }, steps.map((x) => h('li', { 'data-step': x.id, 'data-state': x.state },
          check('step:' + x.id, [h('span', { class: 'ic', 'aria-hidden': 'true' }, ICON[x.state]), ' ', x.label, ' ',
            h('span', { class: 'muted' }, x.state === 'done' ? `${x.docs} מסמכים` : x.state === 'empty' ? 'ריק: לא נמצאו מסמכים (ייתכן שאין, ייתכן שהמסך השתנה)' : x.state === 'fail' ? 'הדף לא נטען' : STATE_HE[x.state])])))),
        !rec ? h('div', {}, h('button', { type: 'button', class: 'btn', 'data-teach': true }, '● למד מחדש'), h('button', { type: 'button', class: 'btn', 'data-forget': true }, 'שכח את המסלול')) : null]
        : !rec ? [h('div', { class: 'muted' }, 'עוד לא נלמד מסלול. לחץ "למד אותי" ועבור על המסכים כרגיל: המטופל הבא ייקרא אוטומטית באותו מסלול.'),
          opts.onTeach ? h('div', {}, h('button', { type: 'button', class: 'btn', 'data-teach': true }, '● למד אותי')) : null] : null);
  }
  /** what needs a human eye: every warning, every scan, every step that came back empty, and what the panel itself flagged */
  function attention() {
    const out = warnList().filter((x) => x.k !== 'scans').map((x) => ({ k: 'w:' + x.k, t: x.t }));
    for (const x of ui.steps || []) if (x.state === 'empty' || x.state === 'fail') out.push({ k: 's:' + x.id, t: `שלב "${x.label}": ${x.state === 'fail' ? 'לא נטען' : 'לא החזיר מסמכים'}` });
    for (const x of scans) out.push({ k: 'scan:' + x.url, t: `מסמך סרוק שלא נקרא: ${x.label || 'ללא כותרת'}`, href: x.url });
    const act = pred.meds.filter((m) => m.activeAtEnd);
    if (act.some((m) => m.kidneyClass === 'metformin') && egfr != null && egfr < 30) out.push({ k: 'flag:metformin', t: `מטפורמין פעיל ו-eGFR ${fmtNum(egfr)}` });
    if (act.some((m) => m.kidneyClass === 'nsaid')) out.push({ k: 'flag:nsaid', t: 'NSAID ברשימת התרופות הפעילות' });
    if ((pred.unknown || []).length) out.push({ k: 'unknown', t: `${pred.unknown.length} ערכים עם שם בדיקה לא מוכר (ראה "לא זוהו"${opts.onTerms ? ': אפשר לסמן לאיזו בדיקה הם שייכים' : ''})` });
    if ((pred.notUsed || []).length) out.push({ k: 'notused', t: `${pred.notUsed.length} ערכים שנמצאו ולא הוצגו (ראה "נמצא אך לא הוצג")` });
    if (pred.ckd && (albuminuria(pred.labs, pred.ckd)?.from === 'note')) out.push({ k: 'alb-note', t: 'שלב האלבומינוריה לפי ההערה בלבד, ללא UACR' });
    return out;
  }
  function checklist() {
    const items = attention(); ui.lists.att = items.map((x) => x.k);
    const n = items.filter((x) => ui.checks.has(x.k)).length;
    return h('section', { 'data-section': 'checklist' }, h('h3', {}, 'לבדיקה ידנית', h('span', { class: 'chip', 'data-count': 'att' }, `${n} מתוך ${items.length} סומנו`)),
      items.length ? h('ul', { class: 'chk' }, items.map((x) => h('li', { 'data-att': x.k }, check(x.k, x.t, { after: x.href ? [' ', h('a', { href: x.href, target: '_blank', rel: 'noopener' }, 'פתח')] : null }))))
        : h('div', { class: 'muted' }, ui.running ? 'ייבדק בסוף הקריאה.' : 'אין פריטים שדורשים בדיקה ידנית.'));
  }
  function counts() {
    const a = body.querySelector('[data-count="att"]'), p = body.querySelector('[data-count="path"]');
    if (a) a.textContent = `${ui.lists.att.filter((x) => ui.checks.has(x)).length} מתוך ${ui.lists.att.length} סומנו`;
    if (p) p.textContent = pathCount();
  }

  // ---- sections
  function albNodes(ck, ckSrc) {
    const a = albuminuria(pred.labs, ck);
    if (!a) return 'לא צוין';
    if (a.from === 'uacr') return [item([`${a.stage} (`, h('bdi', { dir: 'ltr' }, `UACR ${fmtNum(a.row.value)} ${a.row.unit || 'mg/g'}, ${fmtDate(a.row.precision, a.row.date, a.row.lo, a.row.hi)}`), ')'], orderedSources(a.row), { 'data-alb-src': 'uacr' }), origNote(a.row)];
    return ckSrc.length ? [item(`${a.stage} (לפי ההערה)`, ckSrc, { 'data-alb-src': 'note' })] : `${a.stage} (לפי ההערה)`;
  }
  function header() {
    const pd = primaryDiagnosis(docs), ck = pred.ckd, ckSrc = locateCkd(docs);
    const status = pred.dialysis ? ['בהמודיאליזה', locateDialysis(docs)] : pred.transplant ? ['מושתל/ת כליה', locateTransplant(docs)] : ['ללא דיאליזה או השתלה ברשומה', []];
    return h('section', { 'data-section': 'header' }, h('h3', {}, 'סיכום'), h('div', { class: 'kv' },
      h('span', {}, 'אבחנה כלייתית:'), h('span', {}, pd ? item(pd.text, pd.src) : 'לא נמצאה'),
      h('span', {}, 'שלב CKD:'), h('span', {}, ck ? item(`G${ck.stage}`, ckSrc) : 'לא צוין'),
      h('span', {}, 'אלבומינוריה:'), h('span', { 'data-alb': true }, albNodes(ck, ckSrc)),
      h('span', {}, 'סטטוס:'), h('span', {}, status[1].length ? item(status[0], status[1]) : status[0])));
  }

  function labs() {
    const rows = [], old = [];
    for (const test of [...LAB_ORDER, ...Object.keys(labsBy).filter((t) => !LAB_ORDER.includes(t))]) {
      const all = labsBy[test]; if (!all) continue;
      const dated = all.filter((r) => r.precision !== 'window').sort((a, b) => (sortKey(a) < sortKey(b) ? -1 : 1));
      const undated = all.filter((r) => r.precision === 'window');
      const last = dated[dated.length - 1], prev = dated[dated.length - 2];
      const row = { test, dated, undated, last, prev };
      (last && monthsAgo(sortKey(last)) > st.labMonths && !isAbnormal(test, last.value) ? old : rows).push(row);
    }
    const render = (r) => {
      const { test, dated, undated, last, prev } = r;
      const ref = test, name = LAB_HE[test] || test;
      const side = last ? rangeSide(last.value, REF[test]) : null, abn = !!side;
      const ch = change(last, prev);
      const tr = h('tr', { class: 'lab', 'data-test': test },
        h('td', {}, name, (labsBy[test] || []).some((x) => x.userTerm) ? h('span', { class: 'chip mine', 'data-mine': test, title: `נקרא גם לפי שם שהוספת: ${labNames(terms)[test]?.user.join(', ')}` }, 'מונח שלך') : null),
        h('td', { class: 'lt' + (abn ? ' abn' : '') }, last ? [valueNodes(last, side, { 'data-latest': true }), h('div', { class: 'muted' }, fmtDate(last.precision, last.date, last.lo, last.hi))] : '–'),
        h('td', {}, last && dated.length > 1 ? sparkline(dated.map((p) => ({ t: toDays(sortKey(p).length === 7 ? sortKey(p) + '-28' : sortKey(p)), v: p.value, label: fmtDate(p.precision, p.date, p.lo, p.hi), srcs: orderedSources(p) })), abn, (srcs) => openSource(srcs, 0)) : ''),
        h('td', { class: 'delta', 'data-delta': true }, ch ? [h('span', { dir: 'ltr', title: 'שינוי לעומת הבדיקה הקודמת' }, `${ch.delta > 0 ? '+' : ''}${fmtNum(ch.delta)}`), h('div', { class: 'muted since', 'data-since': true }, `מאז ${fmtDate(ch.since.precision, ch.since.date, ch.since.lo, ch.since.hi)}`)] : ''));
      const hist = dated.length > 1 || undated.length ? h('details', {}, h('summary', {}, `היסטוריה (${dated.length + undated.length})`),
        h('ul', {}, [...dated].reverse().map((p) => h('li', {}, fmtDate(p.precision, p.date, p.lo, p.hi), ': ', valueNodes(p, null))),
          undated.map((p) => h('li', { class: 'old' }, fmtDate(p.precision, p.date, p.lo, p.hi), ': ', valueNodes(p, null))))) : null;
      return [tr, hist && h('tr', {}, h('td', { colspan: 4 }, hist))];
    };
    return h('section', { 'data-section': 'labs' }, h('h3', {}, 'מעבדה'),
      h('table', {}, h('tr', {}, h('th', {}, 'בדיקה'), h('th', {}, 'אחרון'), h('th', {}, 'מגמה'), h('th', {}, 'שינוי')), rows.map(render)),
      old.length ? h('details', { 'data-old-labs': true }, h('summary', {}, `בדיקות ישנות מ-${st.labMonths} חודשים (${old.length})`), h('table', {}, old.map(render))) : null);
  }

  function meds() {
    const active = pred.meds.filter((m) => m.activeAtEnd), cutoff = fromDays(toDays(asOf) - 183);
    const flags = (m) => {
      const out = [];
      if (m.kidneyClass) out.push(h('span', { class: 'chip' + (m.kidneyClass === 'nsaid' || (m.kidneyClass === 'metformin' && egfr != null && egfr < 30) ? ' warn' : '') }, CLASS_HE[m.kidneyClass] || m.kidneyClass));
      if (m.kidneyClass === 'metformin' && egfr != null && egfr < 30) out.push(h('span', { class: 'chip warn', 'data-flag': 'metformin-low-egfr' }, `eGFR ${fmtNum(egfr)}`));
      return out;
    };
    const line = (m) => h('li', { 'data-med': m.key }, item(m.generic, locateDrug(docs, m.key)), ' ', DRUGS[m.key]?.indication ? h('span', { class: 'muted' }, `(${DRUGS[m.key].indication})`) : '', ' ', flags(m));
    const recent = pred.meds.flatMap((m) => ['start', 'stop'].map((a) => m[a] && { m, a, w: m[a] })).filter(Boolean)
      .filter(({ w }) => w.hi >= cutoff && w.lo <= asOf && toDays(w.hi) - toDays(w.lo) <= 180).sort((x, y) => (x.w.hi < y.w.hi ? 1 : -1));
    return h('section', { 'data-section': 'meds' }, h('h3', {}, 'תרופות'),
      h('div', { class: 'muted' }, `פעילות לפי הביקור האחרון (${active.length})`), h('ul', {}, active.map(line)),
      h('div', { class: 'muted' }, 'שינויים ב-6 החודשים האחרונים (הערכה לפי חלון תאריכים)'),
      recent.length ? h('ul', {}, recent.map(({ m, a, w }) => h('li', { 'data-change': a }, item(m.generic, locateDrug(docs, m.key)), a === 'start' ? ' · התחלה ' : ' · הפסקה ', h('span', { class: 'muted' }, fmtDate('window', null, w.lo, w.hi)), ' ', flags(m)))) : h('div', { class: 'muted' }, 'אין'));
  }

  function timeline() {
    const evs = [...pred.events].sort((a, b) => (String(a.date) < String(b.date) ? 1 : -1));
    const cutoffYear = +asOf.slice(0, 4) - st.acuteYears + (+asOf.slice(5, 7) - 1) / 12;
    const when = (e) => (e.precision === 'year' ? +e.date : +String(e.date).slice(0, 4) + (+String(e.date).slice(5, 7) - 1 || 0) / 12);
    const isOldAcute = (e) => ACUTE.has(e.type) && when(e) < cutoffYear;
    const shown = evs.filter((e) => e.relevance !== 'unrelated' && !isOldAcute(e)), general = evs.filter((e) => e.relevance === 'unrelated' || isOldAcute(e));
    const li = (e) => h('li', { 'data-event': e.type }, h('span', { class: 'muted' }, fmtEventDate(e), ' '), item(EVENT_HE[e.type] || e.type, locateEvent(docs, e.type, e.sources)), h('span', { class: `chip ${e.relevance}` }, { renal: 'כלייתי', related: 'קשור', unrelated: 'לא קשור' }[e.relevance]));
    return h('section', { 'data-section': 'timeline' }, h('h3', {}, 'ציר זמן'), h('ul', {}, shown.map(li)),
      general.length ? h('details', { 'data-general': true }, h('summary', {}, `היסטוריה כללית (${general.length})`), h('ul', {}, general.map(li))) : null);
  }
  function fmtEventDate(e) {
    if (e.precision === 'day') return dmy(e.date) + ' (לפי תאריך המסמך)';
    if (e.precision === 'window') return e.windowStart ? `בין ${dmy(e.windowStart)} ל-${dmy(e.date)}` : `עד ${dmy(e.date)}`;
    return fmtDate(e.precision, e.date);
  }

  function diagnoses() {
    return h('details', { 'data-section': 'diagnoses' }, h('summary', {}, `אבחנות (${pred.diagnoses.length})`), h('ul', {}, pred.diagnoses.map((d) => h('li', {}, item(d.name, locateDx(docs, d)), ` ${d.icd} `, h('span', { class: `chip ${d.relevance}` }, { renal: 'כלייתי', related: 'קשור', unrelated: 'לא קשור' }[d.relevance])))));
  }

  function unknown() {
    const rows = pred.unknown || [];
    const groups = new Map(); for (const u of rows) { const k = (u.name || '').toLowerCase(); (groups.get(k) || groups.set(k, { name: u.name, rows: [] }).get(k)).rows.push(u); }   // one line per name: teaching it once covers every value
    return h('section', { 'data-section': 'unknown' }, h('h3', {}, `לא זוהו (${rows.length})`),
      h('div', { class: 'muted' }, opts.onTerms ? 'ערכים עם שם בדיקה שאינו מוכר: לא נכנסו לטבלת המעבדה. אם השם הוא בדיקה מוכרת, בחר אותה ושמור: השם יילמד לאתר הזה.' : 'ערכים עם שם בדיקה שאינו מוכר: לא נכנסו לטבלת המעבדה ודורשים עין אנושית.'),
      rows.length ? h('ul', {}, [...groups.values()].map((g) => h('li', { 'data-unknown': true },
        h('bdi', { dir: 'auto' }, h('b', {}, g.name)), ': ',
        g.rows.map((u, i) => [i ? ', ' : '', item(h('bdi', { dir: 'ltr' }, `${fmtNum(u.value)}${u.unit ? ' ' + u.unit : ''}`), u.sources), h('span', { class: 'muted' }, ` (${fmtDate(u.precision, u.date, u.lo, u.hi)})`)]),
        opts.onTerms && !termProblem(g.name) ? h('div', { class: 'teach' }, testSelect({ 'data-term-for': g.name, 'aria-label': `לאיזו בדיקה שייך ${g.name}` }, 'זו בדיקת…'), ' ', h('button', { type: 'button', class: 'btn', 'data-term-from': g.name }, 'שמור')) : null))) : h('div', { class: 'muted' }, 'אין'),
      ui.termMsg?.where === 'unknown' ? h('div', { class: ui.termMsg.error ? 'err' : 'okmsg', role: 'status' }, ui.termMsg.text) : null);
  }

  const testSelect = (attrs, first) => h('select', attrs, h('option', { value: '' }, first), TESTS.map((t) => h('option', { value: t }, LAB_HE[t] || t)));

  const REASON_HE = { no_date: 'ערך בתוך סיפור, בלי תאריך', approx: 'ערך משוער ("~"), לא ערך שנמדד', undated: 'ערך בביקור בלי תאריך משלו, ואין דוח מעבדה תואם',
    glued: 'שם ומספר צמודים: לא ברור היכן מתחיל הערך', impossible: 'ערך שאינו אפשרי לבדיקה הזו' };
  /** values the extractor saw but did not put in the table, with the reason: nothing is dropped silently */
  function notUsed() {
    const rows = pred.notUsed || []; if (!rows.length) return null;
    const label = (x) => `${x.test && !x.test.startsWith('?') ? LAB_HE[x.test] || x.test : x.name || x.test?.slice(1) || ''}${x.value != null ? ' ' + fmtNum(x.value) : ''}`;
    return h('details', { 'data-section': 'notused' }, h('summary', {}, `נמצא אך לא הוצג (${rows.length})`),
      h('div', { class: 'muted' }, 'ערכים שזוהו בטקסט ולא נכנסו לטבלה, כי לא ניתן לקבוע בוודאות את ערכם או את תאריכם. לחיצה פותחת את המקור.'),
      h('ul', {}, rows.map((x) => h('li', { 'data-notused': x.reason }, item(label(x), [{ doc: x.doc, start: x.start, end: x.end }]), ' ', h('span', { class: 'why' }, REASON_HE[x.reason] || x.reason), ' ', h('span', { class: 'muted' }, dateOf.get(x.doc) ? dmy(dateOf.get(x.doc)) : '')))));
  }

  /** the rules screen: the names looked for (built-in and the user's), the units that mean a nephrology visit, how each document was typed */
  function rules() {
    const names = labNames(terms), mine = Object.entries(terms.labs || {}), units = terms.nephroUnits || [];
    const msg = (where) => ui.termMsg?.where === where ? h('div', { class: ui.termMsg.error ? 'err' : 'okmsg', role: 'status' }, ui.termMsg.text) : null;
    const byType = {}; for (const d of pred.docTypes || []) (byType[d.type] ||= new Map()).set(d.why, ((byType[d.type] || new Map()).get(d.why) || 0) + 1);
    const editable = !!opts.onTerms;
    return h('details', { 'data-section': 'rules', class: 'rules' }, h('summary', {}, `מונחים וכללים${mine.length + units.length ? ` (${mine.length + units.length} שהוספת)` : ''}`),
      h('div', { class: 'muted' }, editable ? 'המונחים שתוסיף נשמרים בדפדפן הזה בלבד, לאתר הזה בלבד. הם שמות בלבד, בלי מידע על מטופלים. ערך שנקרא לפי מונח שלך מסומן "מונח שלך", ובדיקות הטווח והיחידות חלות עליו כרגיל.'
        : 'תצוגה בלבד: הוספת מונחים זמינה בתוסף.'),
      h('h4', {}, 'שמות בדיקה שהוספת'),
      mine.length ? h('ul', { 'data-terms': true }, mine.map(([a, t]) => h('li', {}, h('bdi', { dir: 'auto' }, a), ' ← ', LAB_HE[t] || t, editable ? h('button', { type: 'button', class: 'x', 'data-term-remove': a, title: 'הסר' }, '×') : null))) : h('div', { class: 'muted' }, 'אין עדיין.'),
      editable ? h('div', { class: 'row' }, h('input', { type: 'text', 'data-keep': 'alias', placeholder: 'שם כפי שמופיע במערכת', 'aria-label': 'שם הבדיקה כפי שמופיע במערכת' }), ' ← ', testSelect({ 'data-keep': 'test', 'aria-label': 'הבדיקה' }, 'בחר בדיקה'), h('button', { type: 'button', class: 'btn', 'data-term-add': true }, 'הוסף')) : null,
      msg('rules'),
      h('h4', {}, 'יחידות שנחשבות ביקור נפרולוגי'),
      h('div', { class: 'names' }, NEPHRO_UNIT_CUES.join(' · '), units.length ? [' · ', units.map((u, i) => [i ? ' · ' : '', h('b', {}, u), editable ? h('button', { type: 'button', class: 'x', 'data-unit-remove': u, title: 'הסר' }, '×') : null])] : null),
      h('div', { class: 'muted' }, 'מסמך שיחידתו מכילה אחד מהשמות נקרא כביקור נפרולוגי: לערכים בו בלי תאריך משלהם לא ניתן תאריך הביקור.'),
      editable ? h('div', { class: 'row' }, h('input', { type: 'text', 'data-keep': 'unit', placeholder: 'למשל: מרפאת כליות', 'aria-label': 'שם יחידה' }), h('button', { type: 'button', class: 'btn', 'data-unit-add': true }, 'הוסף')) : null,
      msg('units'),
      h('h4', {}, 'איך זוהו המסמכים בתיק'),
      h('ul', { 'data-doctypes': true }, Object.entries(byType).map(([t, whys]) => h('li', {}, `${DOC_TYPE_HE[t] || t}: ${[...whys.values()].reduce((a, b) => a + b, 0)}`, h('div', { class: 'why' }, [...whys.keys()].slice(0, 3).join(' · '))))),
      h('details', { 'data-names': true }, h('summary', {}, 'כל שמות הבדיקות שמחפשים'),
        h('ul', {}, TESTS.map((t) => h('li', { class: 'names' }, h('span', {}, `${LAB_HE[t] || t}: `), h('bdi', { dir: 'auto' }, names[t].builtin.join(', ')), names[t].user.length ? [', ', h('b', {}, names[t].user.join(', '))] : null)))));
  }

  function unreadable() {
    if (!scans.length) return null;
    return h('section', { 'data-section': 'unreadable' }, h('h3', {}, `מסמכים סרוקים שלא נקראו (${scans.length})`),
      h('div', { class: 'muted' }, 'תמונה בלבד, ללא טקסט: התוכן אינו בסיכום. הקישור פותח את הסריקה.'),
      h('ul', {}, scans.map((s) => h('li', { 'data-scan': true }, h('a', { href: s.url, target: '_blank', rel: 'noopener' }, s.label || 'מסמך סרוק')))));
  }

  function controls() {
    const num = (key, label, min) => h('label', {}, label, ' ', h('input', { type: 'number', min, value: st[key], 'data-ctl': key, oninput: null }));
    const c = h('div', { class: 'ctl' }, num('labMonths', 'בדיקות ישנות מ- (חודשים):', 1), num('acuteYears', 'אירועים חריפים ישנים מ- (שנים):', 1), h('span', { class: 'muted' }, 'אינו נשמר'));
    c.addEventListener('input', (e) => { const k = e.target.dataset.ctl; const v = +e.target.value; if (k && v > 0) { st[k] = v; draw(); } });
    return c;
  }

  const body = h('div', { class: 'body' });
  function draw() {
    const focus = root.activeElement?.dataset?.ctl, scroll = body.scrollTop;
    const open = [...body.querySelectorAll('details')].map((d) => d.open), had = open.length;
    const has = docs.length > 0 && !!asOf;                                   // nothing to organize yet: only the reading itself is shown
    const kept = Object.fromEntries([...body.querySelectorAll('[data-keep]')].map((e) => [e.dataset.keep, e.value]));   // what the user is typing survives a redraw
    const parts = [coverage(), progress(), pathSection(), ...(has ? [header(), checklist(), controls(), labs(), meds(), timeline(), diagnoses(), unknown(), notUsed(), rules(), unreadable(),
      h('div', { class: 'foot' }, `נקראו ${docs.filter((d) => d.date).length} מסמכים${scans.length ? `, ${scans.length} סרוקים` : ''} · נכון ל-${asOf ? dmy(asOf) : '?'} (המסמך האחרון). כלי עזר לניווט בלבד, אינו תומך החלטה קלינית. הנתונים נשמרים בזיכרון הדף בלבד.`)] : [])];
    body.replaceChildren(...parts.filter(Boolean));   // a null part would be drawn as the text "null"
    const now = [...body.querySelectorAll('details')];                      // a redraw while documents arrive must not fold what the doctor opened
    if (now.length === had) now.forEach((d, i) => { d.open = open[i]; });
    for (const [k, v] of Object.entries(kept)) { const e = body.querySelector(`[data-keep="${k}"]`); if (e) e.value = v; }
    body.scrollTop = scroll;
    if (focus) body.querySelector(`[data-ctl="${focus}"]`)?.focus();
  }
  const top = h('div', { class: 'top' }, h('b', {}, 'ספרן'), opts.reread && h('button', { type: 'button', 'data-reread': true, title: 'קרא את התיק מחדש' }, '↻ קרא מחדש'), h('button', { type: 'button', 'data-reset': true, title: 'מחק את הנתונים מהזיכרון' }, 'איפוס'), h('button', { type: 'button', 'data-side': true, title: 'העבר לצד השני של המסך' }, '⇄'), h('button', { type: 'button', 'data-min': true, title: 'מזער' }, '–'), h('button', { type: 'button', 'data-x': true, title: 'סגור' }, '×'));
  // The panel makes room instead of covering the EMR: the page is narrowed by the panel's width (and restored on minimize, move and close).
  let side = 'right';
  function dock() {
    undock();
    if (panel.classList.contains('min') || !host.isConnected) return;
    const de = document.documentElement, prop = side === 'right' ? 'margin-right' : 'margin-left';
    saved = { prop, val: de.style.getPropertyValue(prop), pri: de.style.getPropertyPriority(prop) };
    de.style.setProperty(prop, '460px', 'important');
  }
  let watcher = null, tick = null;
  const stop = () => { watcher?.disconnect(); watcher = null; clearTimeout(tick); };
  const close = () => { stop(); undock(); opts.onClose?.(); };
  /** drop everything held for this patient and leave only a small notice (so no patient data stays in memory) */
  function wipe(message) { close(); host.remove(); mountEmpty(message, opts); }
  top.addEventListener('click', (e) => { if (e.target.closest('[data-reset]')) wipe('הנתונים נמחקו מהזיכרון.'); else if (e.target.closest('[data-reread]')) { close(); opts.reread?.(); } else if (e.target.closest('[data-x]')) { close(); host.remove(); } else if (e.target.closest('[data-min]')) { panel.classList.toggle('min'); dock(); } else if (e.target.closest('[data-side]')) { side = side === 'right' ? 'left' : 'right'; panel.classList.toggle('l', side === 'left'); dock(); } });
  body.addEventListener('click', (e) => {
    if (e.target.closest('[data-teach]')) opts.onTeach?.('start');
    else if (e.target.closest('[data-teach-finish]')) opts.onTeach?.('finish');
    else if (e.target.closest('[data-teach-cancel]')) opts.onTeach?.('cancel');
    else if (e.target.closest('[data-forget]')) opts.onTeach?.('forget');
    else termAction(e.target);
  });
  // terms: the panel asks, the owner (extension or bookmarklet) checks, stores and re-reads; the answer is shown where it was asked
  async function termAction(t) {
    if (!opts.onTerms) return;
    const val = (k) => body.querySelector(`[data-keep="${k}"]`)?.value || '';
    let req = null, where = 'rules';
    const from = t.closest('[data-term-from]'), rm = t.closest('[data-term-remove]'), urm = t.closest('[data-unit-remove]');
    if (from) { where = 'unknown'; const alias = from.dataset.termFrom; req = { op: 'addLab', alias, test: from.closest('li')?.querySelector('select')?.value || '' }; if (!req.test) { ui.termMsg = { where, error: true, text: 'בחר לאיזו בדיקה השם שייך.' }; draw(); return; } }
    else if (t.closest('[data-term-add]')) { req = { op: 'addLab', alias: val('alias'), test: val('test') }; if (!req.test) { ui.termMsg = { where, error: true, text: 'בחר בדיקה.' }; draw(); return; } }
    else if (rm) req = { op: 'removeLab', alias: rm.dataset.termRemove };
    else if (t.closest('[data-unit-add]')) { where = 'units'; req = { op: 'addUnit', unit: val('unit') }; }
    else if (urm) { where = 'units'; req = { op: 'removeUnit', unit: urm.dataset.unitRemove }; }
    if (!req) return;
    const r = (await opts.onTerms(req)) || {};
    ui.termMsg = { where, error: !!r.error, text: r.error || (req.op.startsWith('add') ? 'נשמר. התיק נקרא מחדש לפי המונח.' : 'הוסר.') };
    if (!r.error) for (const k of req.op === 'addUnit' ? ['unit'] : ['alias', 'test']) { const e = body.querySelector(`[data-keep="${k}"]`); if (e) e.value = ''; }
    draw();
  }
  body.addEventListener('change', (e) => {      // a check-off: kept in this panel's memory only, counted without a redraw (no flicker, no lost scroll)
    const c = e.target.closest?.('input[data-check]'); if (!c) return;
    if (c.checked) ui.checks.set(c.dataset.check, true); else ui.checks.delete(c.dataset.check);
    counts();
  });
  panel.append(top, body);
  draw();
  document.getElementById('librarian-host')?.remove();
  document.documentElement.append(host);
  dock();
  // the page switched to another patient (single-page EMRs change the header without reloading): clear at once, never show the old patient's data
  function armWatcher() {
    if (watcher || !idn.expected || typeof MutationObserver === 'undefined') return;
    const check = () => { const now = pageIdentity(); if (now?.id && now.id !== idn.expected) { wipe('המטופל בדף השתנה, והנתונים של המטופל הקודם נמחקו מהזיכרון. לחץ "קרא מחדש".'); opts.onPatientChange?.(); } };
    const arm = () => { clearTimeout(tick); tick = setTimeout(check, 250); };
    watcher = new MutationObserver(arm);
    for (const d of pageDocs()) watcher.observe(d.documentElement || d, { subtree: true, childList: true, characterData: true, attributes: false });
  }
  armWatcher();
  /** new data (and/or new reading state): swap and redraw in place */
  function update(r, patch = {}) { Object.assign(ui, patch); if (r) load(r); draw(); armWatcher(); }
  return { host, root, draw, update, ui, state: st, openSource, wipe };
}
