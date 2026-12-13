// Regression tests for the long-form fixes (run: node --test eval/). Texts are written here, not taken from any patient set.
import test from 'node:test';
import assert from 'node:assert/strict';
import { extractLabs, blankPageFurniture } from '../extractor/labs.mjs';
import { classifyDoc, extractMeds } from '../extractor/clinical.mjs';
import { buildPatient } from '../extractor/patient.mjs';

const vals = (t) => { const r = extractLabs(t, null); return [...r.labs, ...r.unknown].map((l) => [l.test, l.value]); };
const head = (date, unit = 'מרפאה נפרולוגית') => `המרכז הרפואי "בדיקה"\nשם יחידה: ${unit}\nשם: ישראל ישראלי | גיל: 70\nתאריך: ${date} שעה: 10:00 | מספר ביקור: 1\n------------------------------\n`;

test('a duration, an age or a weight is never a lab value', () => {
  for (const t of ['Kalium: 4.4. אובחן ~12 שנים קודם', 'Potassium 4.4, סוכרת מזה 7 years', 'אשלגן 4.4. ירד 6 ק"ג בחצי שנה', 'Sodium: 139; weight: 82 kg', 'K 4.4. בטיפול 3 חודשים', 'Creatinine 1.2 mg/dL, הופיע לפני 5 ימים'])
    assert.ok(!vals(t).some(([, v]) => [12, 7, 6, 82, 3, 5].includes(v)), t);
  assert.deepEqual(vals('Creatinine 1.2 mg/dL'), [['creatinine', 1.2]]);
});

test('a number glued to a short capitals name is not split by guess; word names glued to values still read', () => {
  const r = vals('Na 139, K 4.1, PO43.4, Ca 9.0');
  assert.ok(!r.some(([, v]) => v === 43.4), JSON.stringify(r));
  assert.ok(r.some(([t, v]) => t === 'calcium' && v === 9));
  assert.deepEqual(vals('Potassium: 4.0, Natrium141, Urea nitrogen38').filter(([t]) => t.startsWith('?')).map(([, v]) => v), [141, 38]);
  assert.deepEqual(vals('tCO224, HCO321').map(([t, v]) => [t, v]), [['bicarbonate', 24], ['bicarbonate', 21]]);
});

test('page footers and the repeated header are blanked, offsets unchanged, and a history block across a break still reads', () => {
  const t = head('01/03/2025') + 'מעבדה אחרונה 20/02/2025: Potassium 4.6 (4.4 ב-10/01/2025,\n— עמוד 1 מתוך 2 —\n\f' + head('01/03/2025') + '4.9 ב-05/12/2024); Sodium 140';
  const b = blankPageFurniture(t);
  assert.equal(b.length, t.length);
  assert.ok(!/עמוד|\f/.test(b));
  const r = extractLabs(t, null).labs.map((l) => [l.test, l.value]);
  assert.deepEqual(r, [['potassium', 4.6], ['potassium', 4.4], ['potassium', 4.9], ['sodium', 140]]);
  assert.equal(extractLabs('Hb 12.1\n— Page 2 of 3 —\n', null).labs.length, 1);
});

test('a lab name in a story: Hebrew prefix, linking verb, date written after the value; no date means no row', () => {
  const r = extractLabs('מהלך: הקריאטינין היה 1.64 ב-02/02/2024, ובהמשך עלה ל-1.88 במאי 2024. האשלגן היה 4.1 בתחילת השנה.', null).labs;
  assert.deepEqual(r.map((l) => [l.test, l.value, l.dateSpec.kind]), [['creatinine', 1.64, 'day'], ['creatinine', 1.88, 'month']]);
  // two different labs in one sentence: whose value a bare number is would be a guess
  assert.equal(extractLabs('מהלך: הקריאטינין 1.6 והאשלגן 4.2, ואז עלה ל-1.9 ב-03/03/2024.', null).labs.filter((l) => l.value === 1.9).length, 0);
  // "ירד ל-19, במרץ היה 23": the date after a comma belongs to the next clause
  assert.equal(extractLabs('eGFR ירד ל-19, במרץ היה 23.', null).labs.filter((l) => l.value === 19 && l.dateSpec.kind !== 'doc').length, 0);
  // "~N" in a story is an approximation, not a measured value
  assert.equal(extractLabs('הקריאטינין היה 1.6 ב-01/01/2024, ואז נמדד ~1.8 במרץ 2024.', null).labs.filter((l) => l.value === 1.8).length, 0);
});

test('"(eGFR 31)" with no date inside is read as its own value, not swallowed as a history block', () => {
  const r = extractLabs('Creatinine: 1.9 (eGFR 31)', null).labs.map((l) => [l.test, l.value]);
  assert.deepEqual(r, [['creatinine', 1.9], ['egfr', 31]]);
});

test('patient level: the current value takes the next lab paragraph\'s date; year-less story dates that read two ways become a window', () => {
  const lab = (date, cr) => ({ id: 'L' + date, text: `מעבדה מרכזית - תוצאות בדיקות\nתאריך לקיחה: ${date} 08:00\nCreatinine ${cr} mg/dL\n` });
  const visit = { id: 'V', text: head('20/09/2025') + 'מהלך: הקריאטינין היה 1.50 ב-10/01/2024, עלה ל-1.95 בסביבות 15/08, וכעת יציב ב-1.70 (eGFR 40).\n\nמעבדה אחרונה 02/09/2025: Hb 12.0\n' };
  const p = buildPatient([lab('02/09/2025', '1.70'), visit]);
  const cur = p.items.find((i) => i.doc === 'V' && i.value === 1.7);
  assert.equal(cur.date, '2025-09-02');                                         // not the note's 2025-09-20
  const egfr = p.items.find((i) => i.doc === 'V' && i.test === 'egfr');
  assert.ok(egfr.precision !== 'day' || egfr.date === '2025-09-02', JSON.stringify(egfr));
  const story = p.items.find((i) => i.doc === 'V' && i.value === 1.95);         // 15/08 after 10/01/2024: 2024-08-15, or the last 15/08 before the note: 2025
  assert.equal(story.precision, 'window');
  assert.ok(story.lo <= '2024-08-15' && story.hi >= '2025-08-15', JSON.stringify(story));
});

test('patient level: a vague month is pinned to a draw only when the documented value is the written one', () => {
  const lab = (date, hb) => ({ id: 'L' + date, text: `מעבדה מרכזית - תוצאות בדיקות\nתאריך לקיחה: ${date} 08:00\nHemoglobin ${hb} g/dL\n` });
  const visit = { id: 'V', text: head('20/06/2025') + 'מעבדה אחרונה 15/06/2025: Hemoglobin 11.0 (10.3 באפריל)\n' };
  const p = buildPatient([lab('19/04/2025', '10.6'), visit]);
  const h = p.items.find((i) => i.doc === 'V' && i.value === 10.3);
  assert.equal(h.precision, 'month');                                             // 10.6 on 19/04 is a different draw
  const q = buildPatient([lab('19/04/2025', '10.3'), visit]).items.find((i) => i.doc === 'V' && i.value === 10.3);
  assert.equal(q.date, '2025-04-19');
});

test('patient level: an undated value in a visit note is not given the note\'s date', () => {
  const visit = { id: 'V', text: head('20/06/2025') + 'סיכום: Potassium 4.7, נראה יציב.\n' };
  assert.equal(buildPatient([visit]).labs.filter((l) => l.test === 'potassium').length, 0);
  const lab = { id: 'L', text: 'מעבדה מרכזית - תוצאות בדיקות\nתאריך לקיחה: 05/06/2025 08:00\nPotassium 4.7 mmol/L\n' };
  const rows = buildPatient([lab, visit]).labs.filter((l) => l.test === 'potassium');
  assert.deepEqual(rows.map((r) => [r.date, r.sources.length]), [['2025-06-05', 2]]);  // pinned to the documented draw
});

test('a visit note without a title line is still a nephrology visit; long-form medication lists and one-time doses', () => {
  assert.equal(classifyDoc(head('01/01/2025') + 'דיון:\n'), 'nephrology_visit');
  assert.equal(classifyDoc(head('01/01/2025', 'מרפאת עור') + 'דיון:\n'), 'clinic_note');
  const t = head('01/01/2025') + 'תרופות ומתן תרופות:\n  תרופה | מינון | תדירות | תאריכי מתן\n  NORVASC TAB 5 mg   5 mg   1X1 ביום\n  FERINJECT 500 mg IV   500 mg   חד פעמי   13.7.24\n\n';
  const m = extractMeds(t, 'nephrology_visit');
  assert.deepEqual(m.map((x) => [x.key, x.kind, x.given ?? null]), [['amlodipine', 'list', null], ['ferinject', 'once', '2024-07-13']]);
});
