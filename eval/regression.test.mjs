// Regression tests for the five fixes (run: node --test eval/). Pure, no I/O except reading the dev corpus for one property.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { matchName, stripModifiers, extractLabs, inAdmissionClause } from '../extractor/labs.mjs';
import { findDates } from '../extractor/dates.mjs';
import { dialysisSince } from '../extractor/clinical.mjs';
import { buildPatient } from '../extractor/patient.mjs';

test('(1) modifiers are stripped before matching', () => {
  for (const [s, t] of [['אשלגן בסרום ', 'potassium'], ['המוגלובין (Hb) ', 'hemoglobin'], ['Calcium, total ', 'calcium'], ['S. Potassium ', 'potassium'],
    ['Na (serum) ', 'sodium'], ['נתרן בדם ', 'sodium'], ['Potasium ', 'potassium'], ['קריאטנין ', 'creatinine']]) assert.equal(matchName(s)?.test, t, s);
  assert.equal(stripModifiers('calcium (total)'), 'calcium');
  assert.equal(matchName('Kalium '), null); // genuinely unknown names are not guessed
});

test('(2) unknown "name number unit" is surfaced, doses and fractions are not', () => {
  const r = extractLabs('Kalium: 4.2 mmol/L\nCALCIUM 600 mg - VITAMIN D3 400IU TAB\nאיזון לחץ דם, יעד מתחת ל-130/80\nמשקל: 80 kg', null);
  assert.deepEqual(r.unknown.map((u) => [u.unknownName, u.value]), [['Kalium', 4.2]]);
  assert.equal(r.labs.length, 0);
  const w = extractLabs('Potassium: 4.9, Natrium 143, Urea nitrogen – 74', null); // weak candidates next to known labs
  assert.deepEqual(w.unknown.map((u) => u.value), [143, 74]);
  assert.equal(extractLabs('Natrium 143', null).unknown.length, 0); // weak and alone: dropped
});

test('(3) "ב05 Jan 2020" and "מאז MM/YYYY"', () => {
  assert.deepEqual(findDates('נבדק ב05 Jan 2020 ')[0].spec, { kind: 'day', y: 2020, m: 1, d: 5 });
  assert.deepEqual(findDates('מאז 06/2025.')[0].spec, { kind: 'month', y: 2025, m: 6 });
  assert.equal(findDates('12/03/2020')[0].spec.kind, 'day'); // a full date is not read as month/year
  assert.deepEqual(dialysisSince('בהמודיאליזה מאז 2025. בהמודיאליזה 3 פעמים בשבוע מאז 06/2025.'), { year: 2025, month: 6 });
});

test('(3) the whole "בקבלה" clause is admission, decimals do not end it', () => {
  const t = 'במעבדה בקבלה: קריאטינין:3.73, אשלגן-5.3 mmol/L, WBC:13.1 K/µL, CRP:96.3 mg/L. טופל/ה ב-ceftriaxone 1 g. בהמשך קריאטינין 3.33 at discharge.';
  const adm = extractLabs(t, null).labs.map((l) => [l.test, l.admission]);
  assert.deepEqual(adm, [['creatinine', true], ['potassium', true], ['wbc', true], ['crp', true], ['creatinine', false]]);
  assert.equal(inAdmissionClause('בקבלה: a 1.5, b 2.5. אחר 3', 20), true);
});

test('(4) no invented day: month/window rows carry no day, and every coarse row stays inside its range', async () => {
  const dir = new URL('../data/dev/', import.meta.url);
  for (const pid of (await readdir(dir)).filter((x) => /^P\d+$/.test(x)).sort().slice(0, 30)) {
    const f = JSON.parse(await readFile(new URL(`${pid}/patient.json`, dir), 'utf8'));
    for (const r of buildPatient(f.documents.map((d) => ({ id: d.doc_id, text: d.text }))).labs) {
      if (r.precision === 'day') assert.match(r.date, /^\d{4}-\d{2}-\d{2}$/);
      else if (r.precision === 'month') assert.match(r.date, /^\d{4}-\d{2}$/);
      else { assert.equal(r.date, null); assert.ok(r.lo <= r.hi); }
    }
  }
});
