// Which patient is this? Read the ID/name from each document header and from the page, and refuse to mix patients.
const ID_RE = /ת\.?\s?ז\.?\s*[:：]?\s*(\d{5,10})/;
const NAME_RE = /(?:^|\n|\|)\s*(?:שם(?: המטופל)?|נבדק\/ת|נבדק|מטופל\/ת)\s*:\s*([^|\n]{2,60}?)\s*(?:\||\n|$)/;
const HEAD = 22;
/** a name as written, without the fields that follow it when the separators are lost ("שם: רות חורי ת.ז.: 000…") */
const cleanName = (n) => n.replace(/\s+/g, ' ').replace(/\s*(?:ת\.?\s?ז\.?|גיל|מין|תאריך)\s*[:：].*$/, '').trim();

/** {id, name} from the first lines of a document (either may be null), or null when neither is there */
export function idOf(text) {
  const head = String(text || '').split('\n').slice(0, HEAD).join('\n');
  const m = ID_RE.exec(head), n = NAME_RE.exec(head);
  if (!m && !n) return null;
  return { id: m ? m[1] : null, name: n ? cleanName(n[1]) : null };
}

/**
 * Keep only the documents of ONE patient. The expected ID is the page's (what the doctor is looking at) when some document confirms it;
 * otherwise the most common ID among the documents. Documents without any ID are kept but counted as unverified.
 */
export function partition(docs, page) {
  const info = docs.map((d) => ({ d, who: idOf(d.text) }));
  const count = new Map();
  for (const { who } of info) if (who?.id) count.set(who.id, (count.get(who.id) || 0) + 1);
  const majority = [...count.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] || null;
  const confirmed = page?.id && count.has(page.id);
  const expected = confirmed ? page.id : majority;
  const name = info.find((x) => x.who?.id === expected && x.who.name)?.who.name || page?.name || null;
  const kept = [], dropped = [];
  let unverified = 0, byName = 0;
  for (const { d, who } of info) {
    if (who?.id) { if (who.id === expected) kept.push(d); else dropped.push({ doc: d.id, id: who.id }); }
    else if (who?.name && name) { if (who.name === name) { kept.push(d); byName++; } else dropped.push({ doc: d.id, name: who.name }); }   // no ID in this header (lab reports): compare names
    else { kept.push(d); unverified++; }
  }
  return { expected, name, kept, dropped, unverified, byName, ids: [...count.keys()],
    pageMismatch: !!(page?.id && expected && page.id !== expected), source: expected ? (confirmed ? 'page' : 'documents') : 'none' };
}

/** every same-origin document reachable from the page: the top one and its (nested) frames */
export function pageDocs(root = document) {
  const out = [root];
  for (const f of root.querySelectorAll('iframe,frame')) { try { if (f.contentDocument) out.push(...pageDocs(f.contentDocument)); } catch { /* cross-origin */ } }
  return out;
}

/** {id, name} as shown on the page right now (header text), or null */
export function pageIdentity(root = document) {
  for (const doc of pageDocs(root)) {
    const t = doc.body?.innerText || doc.body?.textContent || '';
    const m = ID_RE.exec(t);
    if (m) { const n = NAME_RE.exec(t.slice(Math.max(0, m.index - 120), m.index + 60)); return { id: m[1], name: n ? n[1].trim() : null }; }
  }
  return null;
}
