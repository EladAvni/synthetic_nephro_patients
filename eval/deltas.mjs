// Prints before/after tables for the two result sets. usage: node eval/deltas.mjs  (baseline = eval/baseline/*.json)
import { readFile } from 'node:fs/promises';
const load = async (p) => JSON.parse(await readFile(new URL(p, import.meta.url), 'utf8'));
const f = (v) => (typeof v === 'number' ? (Number.isInteger(v) ? String(v) : v.toFixed(3)) : v ?? '–');
const d = (a, b) => (typeof a === 'number' && typeof b === 'number' ? (b - a >= 0 ? '+' : '') + (b - a).toFixed(3) : '');
for (const set of ['dev', 'test']) {
  const [b, n] = [await load(`baseline/results_${set}.json`), await load(`results_${set}.json`)];
  const rows = [
    ['Lab precision', b.labs.p, n.labs.p], ['Lab recall', b.labs.r, n.labs.r], ['Lab F1', b.labs.f1, n.labs.f1],
    ['Lab precision, day-precision rows only', null, n.labs.byPrecision.day.precision],
    ['Lab precision, month rows', null, n.labs.byPrecision.month.precision], ['Lab precision, window rows', null, n.labs.byPrecision.window.precision],
    ['Share of GT labs found as day / month / window', null, [n.labs.byPrecision.day, n.labs.byPrecision.month, n.labs.byPrecision.window].map((x) => (100 * x.recallShare).toFixed(1) + '%').join(' / ')],
    ['Mention found, nephrology visit (main)', b.mentions.nephrology_visit.found, n.mentions.nephrology_visit.found],
    ['Mention found, lab report', b.mentions.lab_report.found, n.mentions.lab_report.found],
    ['Mention found, discharge letter', b.mentions.discharge_letter.found, n.mentions.discharge_letter.found],
    ['Date right, visit main (precision-aware)', b.mentions.nephrology_visit.date, n.mentions.nephrology_visit.date],
    ['Date right, visit main (exact day only)', b.mentions.nephrology_visit.date, n.mentions.nephrology_visit.dateDayExact],
    ['Date right, discharge letter (precision-aware)', b.mentions.discharge_letter.date, n.mentions.discharge_letter.date],
    ['Date right, discharge letter (exact day only)', b.mentions.discharge_letter.date, n.mentions.discharge_letter.dateDayExact],
    ...Object.keys(n.historicalByDatePhrase).flatMap((k) => [[`Hist. "${k}" (precision-aware)`, b.historicalByDatePhrase[k]?.date, n.historicalByDatePhrase[k].date], [`Hist. "${k}" (exact day only)`, b.historicalByDatePhrase[k]?.date, n.historicalByDatePhrase[k].dateDayExact]]),
    ['UNKNOWN items surfaced', null, n.unknown.items], ['  of which real lab values', null, n.unknown.real], ['Missed mentions surfaced as UNKNOWN', null, n.unknown.surfacedShareOfMissed],
    ['Events GT (documentable)', b.events.tp + b.events.fn, n.events.tp + n.events.fn], ['Event recall', b.events.r, n.events.r], ['Event precision', b.events.p, n.events.p],
    ['Med start GT', b.medStart.gt, n.medStart.gt], ['Med start recall (window)', b.medStart.recallWindow, n.medStart.recallWindow], ['Med start recall (±30d point)', b.medStart.recallPoint30d, n.medStart.recallPoint30d],
    ['Med stop GT (documentable)', b.medStop.gt, n.medStop.gt], ['Med stop recall (window)', b.medStop.recallWindow, n.medStop.recallWindow], ['Med stop recall (±30d point)', b.medStop.recallPoint30d, n.medStop.recallPoint30d],
    ['Med stop precision (±30d point)', b.medStop.precisionPoint30d, n.medStop.precisionPoint30d],
    ['Active-at-end F1', b.meds.f1, n.meds.f1], ['Diagnosis recall', b.diagnoses.recall, n.diagnoses.recall], ['CKD stage accuracy', b.ckdStageAcc, n.ckdStageAcc],
  ];
  console.log(`\n### ${set}  (${n.patients} patients, excluded as undocumentable: ${JSON.stringify(n.excludedUndocumentable)})\n\n| Metric | Before | After | Δ |\n|---|---|---|---|`);
  for (const [k, x, y] of rows) console.log(`| ${k} | ${f(x)} | ${f(y)} | ${d(x, y)} |`);
}
