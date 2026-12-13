// Content script. Runs in the top page and in every frame of an armed EMR origin (and is injected once by the toolbar button).
//  - every frame: reads what its own document shows and the URLs it requested, and hands them to the top page (only while a reading is active)
//  - top page: owns the reading of one patient: active crawl (seeded by the saved path, if any) + passive capture, merged into one document set,
//    drawn incrementally in the panel. Memory only: patient data never touches storage. The only thing saved is the recipe (URL shapes, no patient data).
import { crawl, docStore, discover, scopeOf } from './extractor/crawler.mjs';
import { assemble, applyTerm } from './extractor/librarian.mjs';
import { cleanTerms } from './extractor/terms.mjs';
import { mountPanel } from './extractor/panel.mjs';
import { pageIdentity } from './extractor/identity.mjs';
import { templateOf, labelFor, makeRecipe, validRecipe, plan, fill, stepStates } from './extractor/recipe.mjs';

const TEST = !!globalThis.__LIBRARIAN_TEST;
const IS_TOP = window === window.top;
const MSG = '__lib', ACTIVE = 'data-librarian-active';
const CREDS = TEST ? { credentials: { user: 'demo', pass: 'demo' } } : {};
const send = (m) => { try { chrome.runtime.sendMessage({ [MSG]: 1, ...m }).catch(() => {}); } catch {} };

// ---------------------------------------------------------------- storage: the recipe, the site's terms and two switches, nothing else (no patient data)
const kRecipe = (origin) => 'recipe:' + origin;
async function getRecipe(origin) { try { const r = (await chrome.storage.local.get(kRecipe(origin)))[kRecipe(origin)]; return validRecipe(r) ? r : null; } catch { return null; } }
const saveRecipe = (r) => chrome.storage.local.set({ [kRecipe(r.origin)]: r });
const dropRecipe = (origin) => chrome.storage.local.remove(kRecipe(origin));
// the site's own terms: names only (a lab name, a unit name), checked by terms.mjs on the way in and on the way out
const kTerms = (origin) => 'terms:' + origin;
async function getTerms(origin) { try { return cleanTerms((await chrome.storage.local.get(kTerms(origin)))[kTerms(origin)]); } catch { return cleanTerms(null); } }
const saveTerms = (origin, t) => chrome.storage.local.set({ [kTerms(origin)]: t });
async function getSettings() { try { return { activeCrawl: true, autoNext: true, ...((await chrome.storage.local.get('settings')).settings || {}) }; } catch { return { activeCrawl: true, autoNext: true }; } }

// ---------------------------------------------------------------- what this frame shows (passive capture)
function frameCapture(deliver) {
  const ctx = { templates: new Set() }, sent = new Map();
  const active = () => { try { return window.top.document.documentElement.hasAttribute(ACTIVE); } catch { return false; } };
  let timer = null;
  function scan(fresh) {
    if (fresh) sent.clear();
    if (!active()) return;
    const urls = new Set([location.href, ...performance.getEntriesByType('resource').filter((e) => /^(fetch|xmlhttprequest|iframe|frame|navigation)$/.test(e.initiatorType)).map((e) => e.name)]);
    const nav = performance.getEntriesByType('navigation')[0]; if (nav) urls.add(nav.name);
    deliver({ t: 'reqs', urls: [...urls] });
    const { blocks, scans } = discover(document, location.href, scopeOf(location.href), ctx);
    const texts = [];
    for (const b of blocks) { const k = b.text.replace(/\s+/g, ' ').trim().slice(0, 200); if ((sent.get(k) || 0) < b.text.length) { sent.set(k, b.text.length); texts.push(b.text); } }
    if (texts.length || scans.length) deliver({ t: 'dom', url: location.href, texts, scans });
  }
  const soon = () => { clearTimeout(timer); timer = setTimeout(() => scan(false), 450); };   // a burst of changes is read once, after it settles (no polling: only on change)
  new MutationObserver(soon).observe(document, { subtree: true, childList: true, characterData: true });
  window.addEventListener('load', soon);
  document.addEventListener('click', (e) => {   // the words the doctor clicked name the step ("מעבדה"); anything with digits (a date, an id) is never used
    if (!active()) return;
    const el = e.target.closest?.('a,button,[role=tab],[role=button],summary,li,h2,h3'); const label = (el?.textContent || '').replace(/\s+/g, ' ').trim();
    if (label && label.length <= 24 && !/\d/.test(label)) deliver({ t: 'click', label });
  }, true);
  try { chrome.runtime.onMessage.addListener((m) => { if (m && m[MSG] && m.t === 'rescan') scan(true); }); } catch {}
  return { scan, soon };
}

// ---------------------------------------------------------------- the reading of one patient (top page only)
let S = null, seq = 0, prevKey = null, cap = null;

function closeSession() { if (!S) return; S.ctl.abort(); clearTimeout(S.timer); document.documentElement.removeAttribute(ACTIVE); prevKey = S.key; S = null; }

function writeTest(obj, id = '__librarian_test') {   // test builds only: let the harness read the result from the DOM (the production build never writes patient data to the page)
  if (!TEST) return;
  document.getElementById(id)?.remove();
  const e = document.createElement('script'); e.type = 'application/json'; e.id = id; e.textContent = JSON.stringify(obj);
  document.documentElement.append(e);
}

function onMsg(m) {
  const s = S; if (!s || !m) return;
  if (m.t === 'dom') {
    let changed = false;
    for (const t of m.texts || []) { s.store.add(t, m.url); changed = true; }
    for (const u of m.scans || []) if (!s.passiveScans.has(u)) { s.passiveScans.set(u, { url: u, from: m.url, label: '' }); changed = true; }
    if (changed) refresh();
  } else if (m.t === 'reqs') for (const u of m.urls || []) noteReq(u);
  else if (m.t === 'click') s.click = { label: m.label, t: Date.now() };
}

function noteReq(url) {
  const s = S; if (!s || s.reqs.has(url)) return; s.reqs.add(url);
  const t = s.teach; if (!t || t.busy) return;
  const tpl = templateOf(url, s.key, location.origin); if (!tpl || t.seen.has(tpl)) return;
  t.seen.add(tpl);
  const clicked = s.click && Date.now() - s.click.t < 2500 ? s.click.label : '';
  if (clicked) s.click = null;
  t.steps.push({ tpl, label: labelFor(tpl, clicked) });
  refresh();
}

function view() {
  const s = S, scans = new Map(); for (const x of s.crawlScans || []) scans.set(x.url, x); for (const [u, x] of s.passiveScans) if (!scans.has(u)) scans.set(u, x);
  const r = assemble({ docs: s.store.docs, scans: [...scans.values()], stats: s.stats || { requests: 0, retries: 0, failed: 0, stale: 0 } }, pageIdentity(), {}, { terms: s.terms });
  s.last = r;
  return { r, ui: { running: s.running, steps: s.recipe ? stepStates(s.recipe, s.stepStats) : null, hasRecipe: !!s.recipe, note: s.note, recording: s.teach ? { steps: s.teach.steps, busy: s.teach.busy } : null } };
}
function refresh(now) {   // leading + trailing throttle: the first change draws at once, a burst is drawn once more at the end
  const s = S; if (!s) return;
  if (!now && s.timer) { s.dirty = true; return; }
  const go = () => { s.timer = null; if (S !== s) return; if (s.dirty) { s.dirty = false; refresh(true); } };
  const { r, ui } = view(); s.panel.update(r, ui);
  if (TEST) writeTest({ docs: r.docs.map((d) => ({ id: d.id, text: d.text })), labs: r.pred.labs.map(({ test, date, precision, lo, hi, value, userTerm }) => ({ test, date, precision, lo, hi, value, userTerm: !!userTerm })), unknown: r.pred.unknown.length }, '__librarian_live');
  clearTimeout(s.timer); s.timer = setTimeout(go, 350);
}

async function start({ auto = false } = {}) {
  if (!IS_TOP) return;
  if (S && S.running && !auto) return;                       // a click while reading does nothing
  closeSession();
  const origin = location.origin, key = scopeOf(location.href).key;
  const [recipe, settings, terms] = await Promise.all([getRecipe(origin), getSettings(), getTerms(origin)]);
  if (auto && (!recipe || !key || !settings.autoNext)) return;
  const s = S = { id: ++seq, key, origin, ctl: new AbortController(), store: docStore(), passiveScans: new Map(), crawlScans: [], reqs: new Set(), stats: null, stepStats: null,
    recipe: recipe && key ? recipe : null, terms, running: true, note: null, teach: null, click: null, timer: null, dirty: false, last: null, panel: null };
  document.documentElement.setAttribute(ACTIVE, '');
  const { r, ui } = view();
  s.panel = mountPanel(r, { ui, reread: () => start({ auto: false }), onClose: () => { if (S === s) closeSession(); }, onPatientChange: () => onPatientChange(), onTeach: (a) => teach(a), onTerms: (req) => onTerms(s, req) });
  send({ t: 'rescan-all' }); cap?.scan(true);
  try {
    if (settings.activeCrawl) {
      const c = await crawl({ start: location.href, store: s.store, signal: s.ctl.signal, seeds: s.recipe ? plan(s.recipe, key) : [], ...CREDS,
        onProgress: (st, sc) => { if (S !== s) return; s.stats = st; s.stepStats = st.steps; s.crawlScans = sc; refresh(); } });
      if (S !== s) return;
      s.stats = c.stats; s.stepStats = c.stats.steps; s.crawlScans = c.scans;
      if (s.recipe) { const st = stepStates(s.recipe, s.stepStats); if (st.filter((x) => x.state !== 'done').length > st.length / 2) s.note = 'רוב שלבי המסלול השמור לא החזירו מסמכים: ייתכן שהמערכת השתנתה. התיק נקרא גם בסריקה רגילה. אפשר ללמוד מחדש.'; }
    } else s.note = 'קריאה פסיבית בלבד: מוצג מה שנפתח במסך.';
    s.running = false; refresh(true);
    writeTest({ status: 'done', result: s.last });
  } catch (err) {
    if (S !== s) return;
    s.running = false; s.note = `הקריאה נכשלה: ${String(err?.message || err).slice(0, 120)}`; refresh(true);
    writeTest({ status: 'error', error: String(err?.message || err) });
  }
}

/** a term added or removed in the panel: checked, saved for this site, and the documents already read are organized again (no re-reading) */
async function onTerms(s, req) {
  if (S !== s) return { error: 'הקריאה הסתיימה' };
  const r = applyTerm(s.terms, req); if (r.error) return r;
  s.terms = cleanTerms(r.terms);
  try { await saveTerms(s.origin, s.terms); } catch { return { error: 'השמירה נכשלה' }; }
  refresh(true);
  return {};
}

function onPatientChange() {   // the page now shows another patient: if a path was taught and the address changed too, read the new one by the same path
  const was = prevKey; closeSession();
  if (scopeOf(location.href).key && scopeOf(location.href).key !== was) start({ auto: true });
}

// ---------------------------------------------------------------- teach: record the path, validate it by reading it once, save the shapes
async function teach(action) {
  const s = S; if (!s) return;
  if (action === 'start') {
    if (s.running) { s.note = 'המתן לסיום הקריאה ואז לחץ "למד אותי".'; refresh(true); return; }
    s.note = null; s.teach = { steps: [], seen: new Set(), busy: false };
    for (const u of [...s.reqs]) { s.reqs.delete(u); noteReq(u); }   // what the open screen already loaded counts as the first steps
    refresh(true);
  } else if (action === 'cancel') { s.teach = null; refresh(true); }
  else if (action === 'forget') { await dropRecipe(s.origin); s.recipe = null; s.stepStats = null; s.note = 'המסלול נמחק. המטופל הבא ייקרא בסריקה רגילה.'; refresh(true); }
  else if (action === 'finish') {
    const t = s.teach; if (!t || t.busy) return;
    t.busy = true; refresh(true);
    const cands = t.steps.map((x, i) => ({ id: 't' + i, label: x.label, tpl: x.tpl, url: fill(x.tpl, s.key, s.origin) }));
    try {
      const fresh = docStore();   // counted on its own: documents the first reading already holds must still count for the step that reaches them
      const c = await crawl({ start: location.href, store: fresh, signal: s.ctl.signal, seeds: cands, maxRequests: 800, ...CREDS });
      if (S !== s) return;
      for (const d of fresh.docs) s.store.add(d.text, d.url);
      const good = cands.filter((x) => (c.stats.steps[x.id]?.docs || 0) > 0);       // a step is kept only if reading it really produced documents
      s.teach = null;
      if (!good.length) { s.note = 'לא נקלט אף שלב שמחזיר מסמכים. נסה לעבור על המסכים (מעבדה, ביקורים, תרופות) ולהקליט שוב.'; }
      else {
        const recipe = makeRecipe(s.origin, good); await saveRecipe(recipe); s.recipe = recipe;
        s.stepStats = Object.fromEntries(recipe.steps.map((rs) => { const cd = cands.find((x) => x.tpl === rs.tpl); return [rs.id, { ...c.stats.steps[cd.id], done: true }]; }));
        s.note = `המסלול נשמר (${recipe.steps.length} שלבים). המטופל הבא ייקרא אוטומטית.`;
      }
      refresh(true);
    } catch (err) { if (S === s) { s.teach = null; s.note = `הלימוד נכשל: ${String(err?.message || err).slice(0, 100)}`; refresh(true); } }
  }
}

// ---------------------------------------------------------------- start-up
if (!globalThis.__libApi) {
  globalThis.__libApi = { click: () => start({ auto: false }) };
  cap = frameCapture(IS_TOP ? onMsg : send);
  if (IS_TOP) {
    try { chrome.runtime.onMessage.addListener((m) => { if (m && m[MSG] && m.t !== 'rescan') onMsg(m); }); } catch {}
    if (scopeOf(location.href).key) start({ auto: true });     // a chart page of an armed origin with a saved path: read it without a click
  }
}
