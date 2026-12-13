// Crawler: runs inside the EMR tab, reads the patient's pages with fetch() on the SAME origin only, and returns the document texts.
// Nothing is written anywhere: no localStorage / IndexedDB / cookies, no network calls except to the page's own origin.
// It does not trust the UI: it follows every URL it can find (links, frames, data-* attributes, onclick strings, forms, lazy-list
// sentinels), recognises document text by its shape instead of by class names, and prefers the "whole period" filter.

const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE']);
const INLINE = new Set(['SPAN', 'B', 'I', 'U', 'EM', 'STRONG', 'FONT', 'SMALL', 'CODE', 'SUB', 'SUP', 'MARK', 'BIG']);
const VOLATILE = new Set(['back']);                       // params that only remember where the user came from
const ALL_LABEL = /(^|\s)(הכל|הכול|כל התקופה|all)(\s|$)/i;
const PATHLIKE = /^\/[^\s'"<>]+$/;
const TOKENLIKE = /^[A-Za-z0-9_-]{8,}$/;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export class SessionExpired extends Error {}

/** Where does this patient live? prefix = first path segment (skin), key = the patient id or opaque token in the URL. */
export function scopeOf(startUrl) {
  const u = new URL(startUrl);
  const key = u.searchParams.get('pid') || (u.pathname.match(/\/(?:patient|p)\/([^/]+)/) || [])[1] || null;
  return { origin: u.origin, prefix: '/' + (u.pathname.split('/')[1] || ''), key };
}

const norm = (u) => { // dedupe key: no hash, no "back" params, params sorted
  const x = new URL(u); x.hash = '';
  for (const k of VOLATILE) x.searchParams.delete(k);
  x.searchParams.sort();
  return x.href;
};

// ---------------------------------------------------------------- document text recognition
function inlineText(el) {
  let s = '';
  for (const n of el.childNodes) {
    if (n.nodeType === 3) s += n.data;
    else if (n.nodeName === 'BR') s += '\n';
    else if (n.nodeType === 1 && INLINE.has(n.nodeName)) s += inlineText(n);   // includes collapsed/hidden tails
  }
  return s;
}
/** A document body is an element whose own text (inline children included) is long and has several lines. */
export function isDocText(s) {
  const t = s.trim();
  return t.length >= 60 && ((t.match(/\n/g) || []).length >= 2 || t.length >= 200);
}

// ---------------------------------------------------------------- URL discovery
function urlsInAttr(name, v) {
  if (name === 'onclick' || (name === 'href' && /^javascript:/i.test(v))) return [...v.matchAll(/['"](\/[^'"\s]+)['"]/g)].map((m) => m[1]);
  if (['style', 'class', 'id', 'data-next', 'data-lazy', 'data-xs'].includes(name)) return [];   // cursors, lazy bases and filter bases are handled elsewhere
  if (/^https?:\/\/\S+$/.test(v) || PATHLIKE.test(v)) return [v];
  return [];
}

/** One parsed response -> { blocks: [{text, el}], cands: [{url,label,owner,guess}], scans: [src] } */
export function discover(doc, baseUrl, scope, ctx = {}) {
  const blocks = [], cands = [], scans = [];
  const root = (() => { // .../<patient key>: used to guess URLs for opaque tokens (data-doc="abc" -> <root>/doc/abc)
    const p = new URL(baseUrl).pathname; const i = scope.key ? p.indexOf(scope.key) : -1;
    return i < 0 ? null : p.slice(0, i + scope.key.length);
  })();
  // URL templates built by the page's own script around the patient key:  var TOK='<key>'; ... sx('/c/x/'+TOK+'/doc/'+token)  ->  /c/x/<key>/doc/
  const templates = ctx.templates || (ctx.templates = new Set());
  for (const sc of doc.querySelectorAll('script:not([src])')) {
    const code = sc.textContent;
    for (const v of code.matchAll(/(?:var|let|const)\s+(\w+)\s*=\s*['"]([^'"]+)['"]/g)) if (v[2] === scope.key)
      for (const m of code.matchAll(new RegExp(`['"](\\/[^'"]*)['"]\\s*\\+\\s*${v[1]}\\s*\\+\\s*['"](\\/[^'"]*)['"]`, 'g'))) templates.add(m[1] + scope.key + m[2]);
  }
  let rowText = '';    // text of the row / list item the current element sits in (a hint about what a link leads to: date, type)
  const add = (url, label, owner, extra = {}) => { try { cands.push({ url: new URL(url, baseUrl).href, label: (label || '').replace(/\s+/g, ' ').trim().slice(0, 60), row: rowText, owner, ...extra }); } catch {} };
  const els = doc.querySelectorAll('*');
  for (const el of els) {
    if (SKIP.has(el.nodeName)) continue;
    const owner = blocks.length - 1;                              // the document block just before this element (a "show more" link belongs to it)
    const text = inlineText(el);
    const inner = INLINE.has(el.nodeName) && el.parentElement && isDocText(inlineText(el.parentElement));   // e.g. the hidden tail <span> of a letter: part of its parent block
    if (isDocText(text) && !inner) blocks.push({ text, el });
    const label = el.nodeName === 'OPTION' ? el.textContent : el.textContent.length < 80 ? el.textContent : '';
    const rowEl = el.closest('tr, li, p, div.r'); rowText = rowEl && rowEl.textContent.length < 200 ? rowEl.textContent.replace(/\s+/g, ' ').trim() : '';
    for (const a of el.attributes) {
      for (const u of urlsInAttr(a.name, a.value)) if (!(el.nodeName === 'IMG' && a.name === 'src')) add(u, label, owner);
      if (a.name.startsWith('data-') && a.name !== 'data-next' && a.name !== 'data-lazy' && TOKENLIKE.test(a.value)) { // opaque token: <template from the page's script>/<token>, else <root>/<name>/<token>
        const name = a.name.slice(5), tpl = [...templates].find((t) => t.endsWith(`/${name}/`));
        if (tpl) add(tpl + a.value, label, owner, { guess: true }); else if (root) add(`${root}/${name}/${a.value}`, label, owner, { guess: true });
      }
    }
    if (el.nodeName === 'IMG' && /\/img\//.test(el.getAttribute('src') || '')) scans.push(new URL(el.getAttribute('src'), baseUrl).href);
    if (el.nodeName === 'SELECT' && el.hasAttribute('data-xs'))           // filter select: base ends with "param="
      for (const o of el.options) add(el.getAttribute('data-xs') + encodeURIComponent(o.value), o.textContent, owner);
    if (el.nodeName === 'FORM' && (el.getAttribute('method') || 'get').toLowerCase() === 'get') formUrls(el, baseUrl).forEach((f) => add(f.url, f.label, owner));
    if (el.hasAttribute('data-next')) {                                  // lazy-list sentinel: same list, next cursor
      const lz = el.closest('[data-lazy]');
      const u = new URL(lz ? lz.getAttribute('data-lazy') : baseUrl, baseUrl);
      u.searchParams.set('after', el.getAttribute('data-next'));
      add(u.href, 'next', owner);
    }
  }
  return { blocks, cands: preferAll(inScope(cands, scope)), scans };
}

function formUrls(form, baseUrl) {
  const base = new URL(form.getAttribute('action') || baseUrl, baseUrl);
  const fixed = []; const selects = [];
  for (const i of form.querySelectorAll('input[name]')) if (i.type === 'hidden' || (i.value && !['submit', 'button'].includes(i.type))) fixed.push([i.name, i.value]);
  for (const s of form.querySelectorAll('select[name]')) selects.push(s);
  if (!selects.length) return [];                                        // text-only forms (search, free date): nothing to guess
  const out = [];
  for (const s of selects) for (const o of s.options) {
    const u = new URL(base.href); for (const [k, v] of fixed) u.searchParams.set(k, v); u.searchParams.set(s.name, o.value);
    out.push({ url: u.href, label: o.textContent });
  }
  return out;
}

function inScope(cands, sc) {
  return cands.filter((c) => {
    const u = new URL(c.url);
    if (u.origin !== sc.origin || !(u.pathname + '/').startsWith(sc.prefix + '/') || /^\/login/.test(u.pathname)) return false;
    return !sc.key || decodeURIComponent(u.pathname + u.search).includes(sc.key);
  });
}

/** Several URLs that differ only in one parameter (a period filter): keep the one labelled "all" if exactly one is. */
function preferAll(cands) {
  const groups = new Map();
  for (const c of cands) {
    const u = new URL(c.url);
    for (const k of u.searchParams.keys()) {
      const v = new URL(c.url); v.searchParams.delete(k); v.searchParams.sort();
      const g = `${k}|${v.pathname}${v.search}`; (groups.get(g) || groups.set(g, []).get(g)).push(c);
    }
  }
  const drop = new Set(), front = new Set();
  for (const g of groups.values()) {
    const all = g.filter((c) => ALL_LABEL.test(c.label));
    if (g.length > 1 && all.length === 1) { all.forEach((c) => front.add(c)); g.forEach((c) => c !== all[0] && drop.add(c)); }
  }
  return cands.filter((c) => !drop.has(c)).map((c) => (front.has(c) ? { ...c, first: true } : c));
}

/** Documents of one patient, de-duplicated by their first 200 characters (the longer text wins: a collapsed letter and its full text are one document).
 *  Shared by the active crawl and passive capture, so whatever the doctor opened and whatever the crawler fetched merge into one set. */
export function docStore() {
  const docs = [], byKey = new Map();
  return {
    docs,
    add(text, url, nth) {
      const key = text.replace(/\s+/g, ' ').trim().slice(0, 200);
      const old = byKey.get(key);
      if (old) { if (text.length > old.text.length) old.text = text; return { rec: old, isNew: false }; }
      const rec = { id: 'd' + docs.length, url, nth, text }; docs.push(rec); byKey.set(key, rec); return { rec, isNew: true };
    },
  };
}

// ---------------------------------------------------------------- the crawl
/**
 * crawl({ start, seeds, store, onProgress, signal, credentials, concurrency, retries, maxRequests, fetchFn })
 * -> { docs: [{id, url, text}], scans: [{url, from}], stats }
 * credentials = {user, pass} is only used to log in again when the EMR drops the session; without it a SessionExpired is thrown.
 * seeds = [{id, label, url}]: a saved path. They are read first, in order, and each page and document reached from one is counted under it (stats.steps).
 * store = a docStore() shared with passive capture. onProgress(stats) runs after every page. signal (AbortSignal) stops the crawl: nothing more is requested.
 */
export async function crawl(opts = {}) {
  const o = { concurrency: 2, retries: 3, maxRequests: 1500, timeoutMs: 30000, backoffMs: 250, fetchFn: (...a) => fetch(...a), ...opts };
  const start = o.start || location.href, scope = scopeOf(start);
  const st = { requests: 0, retries: 0, relogins: 0, failed: 0, stale: 0, pages: 0, byStatus: {}, startedAt: Date.now() };
  const store = o.store || docStore(), docs = store.docs;
  const seen = new Set(), queue = [], scans = [], scanSeen = new Set(), shared = { templates: new Set() };
  st.steps = {};
  const aborted = () => !!(o.signal && o.signal.aborted);
  const tick = () => { try { o.onProgress?.(st, scans); } catch {} };
  let active = 0, loginLock = null;

  const enqueue = (c, from) => { const k = norm(c.url); if (seen.has(k)) return; seen.add(k); if (c.step && st.steps[c.step]) st.steps[c.step].pend++; (c.first ? queue.unshift.bind(queue) : queue.push.bind(queue))({ ...c, from }); };

  async function request(url, init = {}) {
    if (aborted()) throw new Error('crawl aborted');
    if (st.requests >= o.maxRequests) throw new Error('request budget exhausted');
    st.requests++;
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), o.timeoutMs);
    try {
      const r = await o.fetchFn(url, { credentials: 'same-origin', cache: 'no-store', redirect: 'follow', signal: ctl.signal, ...init });
      st.byStatus[r.status] = (st.byStatus[r.status] || 0) + 1;
      return { status: r.status, url: r.url, ctype: r.headers.get('content-type') || '', text: await r.text() };
    } finally { clearTimeout(t); }
  }
  const isLogin = (r) => r.status === 401 || /^\/login/.test(new URL(r.url).pathname) || /type=["']?password/i.test(r.text.slice(0, 20000));

  async function relogin(loginUrl) {
    if (!o.credentials) throw new SessionExpired('session expired and no credentials were given');
    if (!loginLock) loginLock = (async () => {
      const page = await request(new URL('/login', loginUrl).href);
      const form = new DOMParser().parseFromString(page.text, 'text/html').querySelector('form');
      if (!form) throw new SessionExpired('login form not found');
      const body = new URLSearchParams();
      for (const i of form.querySelectorAll('input[name]')) body.set(i.name, i.type === 'password' ? o.credentials.pass : i.type === 'hidden' ? i.value : o.credentials.user);
      const r = await request(new URL(form.getAttribute('action') || '/login', page.url).href, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body });
      if (isLogin(r)) throw new SessionExpired('login was rejected');
      st.relogins++;
    })().finally(() => { loginLock = null; });
    await loginLock;
  }

  /** GET with retries, backoff, and re-login. */
  async function get(url) {
    for (let attempt = 0, logins = 0; ; attempt++) {
      try {
        const r = await request(url);
        if (isLogin(r)) { if (logins++ >= 2) throw new SessionExpired('still logged out after login'); await relogin(r.url); attempt--; continue; }
        if (r.status === 410) { st.stale++; return null; }                  // token of another session
        if (r.status >= 500) throw new Error('HTTP ' + r.status);
        return r.status === 200 ? r : null;
      } catch (e) {
        if (e instanceof SessionExpired || /budget|aborted/.test(e.message)) throw e;
        if (attempt >= o.retries) { st.failed++; return null; }
        st.retries++; await sleep(o.backoffMs * 2 ** attempt);
      }
    }
  }

  async function visit(item) {
    const sx = item.step && st.steps[item.step];
    const r = await get(item.url);
    if (!r) { if (sx && item.seed) sx.failed = true; return; }
    st.pages++; if (sx) sx.pages++;
    if (/^text\/plain/i.test(r.ctype)) { if (item.ownerRec) item.ownerRec.text += r.text; return; }   // the rest of a collapsed letter
    if (!/html|xml/i.test(r.ctype) && r.ctype) return;
    const html = /^\s*<t[rd]/i.test(r.text) ? `<table><tbody>${r.text}</tbody></table>` : r.text;
    const dom = new DOMParser().parseFromString(html, 'text/html');
    const { blocks, cands, scans: sc } = discover(dom, r.url, scope, shared);
    const added = blocks.map((b, i) => store.add(b.text, r.url, i)), recs = added.map((a) => a.rec);
    if (sx) sx.docs += added.length;   // reached under this step (a document another path already holds still counts for the step)
    for (const s of sc) if (!scanSeen.has(s)) { scanSeen.add(s); scans.push({ url: s, from: r.url, label: item.row || item.label || '' }); }   // the list row that led here: a hint (date, type), never trusted for content
    for (const c of cands) enqueue({ ...c, label: c.label || item.label, row: c.row || item.row, step: item.step, ownerRec: c.owner >= 0 ? recs[c.owner] : null }, r.url);   // hints are inherited through frames and modals
  }

  async function worker() {
    for (;;) {
      if (aborted()) { queue.length = 0; return; }
      const item = queue.shift();
      if (!item) { if (!active) return; await sleep(15); continue; }
      active++;
      try { await visit(item); } catch (e) { if (/aborted/.test(e.message)) queue.length = 0; else if (e instanceof SessionExpired || /budget/.test(e.message)) { queue.length = 0; st.error = e.message; } else st.failed++; } finally { active--; const x = item.step && st.steps[item.step]; if (x && --x.pend === 0) x.done = true; tick(); }
    }
  }

  for (const s of o.seeds || []) { st.steps[s.id] = { label: s.label, pages: 0, docs: 0, failed: false, done: false, pend: 0 }; enqueue({ url: s.url, label: s.label, step: s.id, seed: true }, null); }
  enqueue({ url: start, label: 'start' }, null);
  tick();
  await Promise.all(Array.from({ length: o.concurrency }, worker));
  for (const x of Object.values(st.steps)) x.done = true;
  st.ms = Date.now() - st.startedAt; st.docs = docs.length; st.scans = scans.length; st.unique = seen.size;
  return { docs, scans, stats: st };
}
