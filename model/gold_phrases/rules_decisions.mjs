// Reads a JSON list [{phrase, kind, icd}] from the file given as argv[2]; prints the rules' relevance decision per phrase (read-only use of extractor/).
//  lexicon : the lexicon on the phrase alone (null = phrase not in the lexicon -> the item stays shown)
//  row     : the real extractor path on a table row "<icd> | <phrase>": lexicon if it knows the name, else the ICD-prefix group (needs icd)
//  icd_only: ICD-prefix group only, no lexicon (needs icd)
import { readFileSync } from 'node:fs';
import { extractDiagnoses, icdRelevance } from '../../extractor/clinical.mjs';
import { EVENTS } from '../../extractor/lexicon.mjs';
const ev = Object.values(EVENTS).map((e) => ({ rel: e.rel, he: e.he && new RegExp(e.he, 'i'), en: e.en }));
const out = JSON.parse(readFileSync(process.argv[2], 'utf8')).map((r) => {
  if (r.kind === 'event') { const h = ev.find((e) => (e.he && e.he.test(r.phrase)) || (e.en && e.en.test(r.phrase))); const x = h ? h.rel : null; return { lexicon: x, row: x, icd_only: null }; }
  const t = extractDiagnoses(r.phrase), lex = t.length ? t[0].relevance : null;
  if (!r.icd) return { lexicon: lex, row: lex, icd_only: null };
  const row = extractDiagnoses(`${r.icd}    | ${r.phrase}`);
  return { lexicon: lex, row: row.length ? row[0].relevance : icdRelevance(r.icd), icd_only: icdRelevance(r.icd) };
});
console.log(JSON.stringify(out));
