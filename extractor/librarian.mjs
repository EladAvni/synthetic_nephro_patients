// Entry point loaded by the bookmarklet. Crawls the current patient, runs the extractor, keeps everything in memory only.
// window.__librarian = { status: 'running'|'done'|'error', result, docs }  (cleared when the tab closes; nothing is persisted)
import { crawl } from './crawler.mjs';
import { buildPatient } from './patient.mjs';
import { findDates, iso } from './dates.mjs';
import { mountPanel } from './panel.mjs';
import { partition, pageIdentity } from './identity.mjs';
import { emptyTerms, addLabTerm, removeLabTerm, addUnitTerm, removeUnitTerm } from './terms.mjs';

/** crawl result (or a store being filled) -> what the panel draws. Pure: reads nothing from the network, and can run on partial data. */
/** opts.terms: the site's own names (terms.mjs), passed through to the extractor and back to the panel's rules screen */
export function assemble(c, page, timing = {}, opts = {}) {
  const who = partition(c.docs, page);
  const docs = who.kept;   // one patient only: documents of anyone else are dropped, never mixed in
  // scanned images cannot be read; their list label usually carries a date, which is enough to know a visit is missing from the text
  const mayBeVisit = (t) => /נפרולוגי|ביקור|visit/i.test(t) || !/מעבדה|הדמיה|דימות|מכתב|שחרור|מיון|משפחה|lab|imaging|discharge/i.test(t);   // a scanned lab report or letter is not a missing visit
  const unreadable = c.scans.filter((s) => mayBeVisit(s.label || '')).map((s) => { const d = findDates(s.label || '').find((x) => x.spec.kind === 'day'); return { date: d && iso(d.spec.y, d.spec.m, d.spec.d) }; });
  const t = performance.now();
  const pred = buildPatient(docs.map((d) => ({ id: d.id, text: d.text })), unreadable, { terms: opts.terms });
  return { pred, terms: opts.terms || emptyTerms(), docs, scans: c.scans, crawl: c.stats, identity: { ...who, kept: undefined, page }, timing: { ...timing, extractMs: Math.round(performance.now() - t) } };
}

export async function run(opts = {}) {
  const t0 = performance.now();
  const page = pageIdentity();
  const c = await crawl({ start: location.href, ...opts });
  const t1 = performance.now();
  return Object.assign(assemble(c, page, { crawlMs: Math.round(t1 - t0) }, { terms: opts.terms }), { __crawl: c });
}

/** terms in the bookmarklet live in this page's memory only (gone when the tab closes); the extension stores them per site */
export function applyTerm(terms, req) {
  const r = req.op === 'addLab' ? addLabTerm(terms, req.alias, req.test) : req.op === 'removeLab' ? removeLabTerm(terms, req.alias)
    : req.op === 'addUnit' ? addUnitTerm(terms, req.unit) : req.op === 'removeUnit' ? removeUnitTerm(terms, req.unit) : { error: 'פעולה לא מוכרת' };
  return r;
}

if (!globalThis.__LIBRARIAN_EXT) {   // the extension imports assemble() and does its own mounting
const L = (window.__librarian = { status: 'running', result: null, docs: [], error: null, terms: emptyTerms() });
run(window.__librarianOpts || {}).then(
  (r) => {
    const c = r.__crawl; delete r.__crawl;
    L.result = r; L.docs = r.docs; L.status = 'done';
    if ((window.__librarianOpts || {}).noPanel) return;
    const onTerms = async (req) => {
      const x = applyTerm(L.terms, req); if (x.error) return x;
      L.terms = x.terms; L.result = assemble(c, r.identity.page, {}, { terms: L.terms }); L.panel.update(L.result); return {};
    };
    L.panel = mountPanel(r, { onTerms });
  },
  (e) => { L.error = String(e && e.message || e); L.status = 'error'; },
);
}
