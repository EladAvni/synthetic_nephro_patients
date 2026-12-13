// Entry point loaded by the bookmarklet. Crawls the current patient, runs the extractor, keeps everything in memory only.
// window.__librarian = { status: 'running'|'done'|'error', result, docs }  (cleared when the tab closes; nothing is persisted)
import { crawl } from './crawler.mjs';
import { buildPatient } from './patient.mjs';
import { findDates, iso } from './dates.mjs';
import { mountPanel } from './panel.mjs';
import { partition, pageIdentity } from './identity.mjs';

/** crawl result (or a store being filled) -> what the panel draws. Pure: reads nothing from the network, and can run on partial data. */
export function assemble(c, page, timing = {}) {
  const who = partition(c.docs, page);
  const docs = who.kept;   // one patient only: documents of anyone else are dropped, never mixed in
  // scanned images cannot be read; their list label usually carries a date, which is enough to know a visit is missing from the text
  const mayBeVisit = (t) => /נפרולוגי|ביקור|visit/i.test(t) || !/מעבדה|הדמיה|דימות|מכתב|שחרור|מיון|משפחה|lab|imaging|discharge/i.test(t);   // a scanned lab report or letter is not a missing visit
  const unreadable = c.scans.filter((s) => mayBeVisit(s.label || '')).map((s) => { const d = findDates(s.label || '').find((x) => x.spec.kind === 'day'); return { date: d && iso(d.spec.y, d.spec.m, d.spec.d) }; });
  const t = performance.now();
  const pred = buildPatient(docs.map((d) => ({ id: d.id, text: d.text })), unreadable);
  return { pred, docs, scans: c.scans, crawl: c.stats, identity: { ...who, kept: undefined, page }, timing: { ...timing, extractMs: Math.round(performance.now() - t) } };
}

export async function run(opts = {}) {
  const t0 = performance.now();
  const page = pageIdentity();
  const c = await crawl({ start: location.href, ...opts });
  const t1 = performance.now();
  return assemble(c, page, { crawlMs: Math.round(t1 - t0) });
}

if (!globalThis.__LIBRARIAN_EXT) {   // the extension imports run() and does its own mounting
const L = (window.__librarian = { status: 'running', result: null, docs: [], error: null });
run(window.__librarianOpts || {}).then(
  (r) => { L.result = r; L.docs = r.docs; L.status = 'done'; if (!(window.__librarianOpts || {}).noPanel) L.panel = mountPanel(r); },
  (e) => { L.error = String(e && e.message || e); L.status = 'error'; },
);
}
