// Site terms (run: node --test eval/). A user-added name reads values, but never past the unit and plausibility checks.
import test from 'node:test';
import assert from 'node:assert/strict';
import { termProblem, addLabTerm, removeLabTerm, addUnitTerm, cleanTerms, emptyTerms, labNames } from '../extractor/terms.mjs';
import { buildPatient } from '../extractor/patient.mjs';
import { classifyDocWhy } from '../extractor/clinical.mjs';

const lab = (date, line) => ({ id: 'L' + date, text: `מעבדה מרכזית - תוצאות בדיקות\nתאריך לקיחה: ${date} 08:00\n${line}\n` });
const head = (unit) => `המרכז הרפואי "בדיקה"\nשם יחידה: ${unit}\nשם: ישראל ישראלי | גיל: 70\nתאריך: 20/06/2025 שעה: 10:00 | מספר ביקור: 1\n----------\n`;

test('a term is a short name, never a number, a date or patient-looking text', () => {
  for (const ok of ['Kalium', 'אשלגן בסרום', 'PO4', 'Urea nitrogen']) assert.equal(termProblem(ok), null, ok);
  for (const bad of ['', 'K', '000123456', '12/03', 'שם: ישראל', 'a b c d e', '1234']) assert.ok(termProblem(bad), bad);
  assert.match(addLabTerm(emptyTerms(), 'potassium', 'potassium').error, /כבר מוכר/);
  assert.match(addLabTerm(emptyTerms(), 'Kalium', 'nope').error, /לא מוכרת/);
  const t0 = emptyTerms(), t1 = addLabTerm(t0, 'Kalium', 'potassium').terms;
  assert.deepEqual(t0.labs, {});                                                  // never mutates
  assert.deepEqual(removeLabTerm(t1, 'Kalium').terms.labs, {});
  assert.deepEqual(cleanTerms({ v: 1, labs: { Kalium: 'potassium', '000123456': 'sodium', X: 'potassium' }, nephroUnits: ['מרפאת ד"ר כהן', 7] }),
    { v: 1, labs: { Kalium: 'potassium' }, nephroUnits: ['מרפאת ד"ר כהן'] });
  assert.deepEqual(cleanTerms('junk'), emptyTerms());
  assert.deepEqual(labNames(t1).potassium.user, ['Kalium']);
});

test('a user term turns an unknown name into a lab row, marked as the user\'s', () => {
  const docs = [lab('05/06/2025', 'Kalium: 4.2 mmol/L')];
  const before = buildPatient(docs);
  assert.equal(before.labs.length, 0);
  assert.equal(before.unknown.length, 1);
  const terms = addLabTerm(emptyTerms(), 'Kalium', 'potassium').terms;
  const after = buildPatient(docs, [], { terms });
  assert.deepEqual(after.labs.map((r) => [r.test, r.value, r.date, !!r.userTerm]), [['potassium', 4.2, '2025-06-05', true]]);
  assert.equal(after.unknown.length, 0);
});

test('a user term never bypasses the unit and plausibility checks', () => {
  const terms = addLabTerm(emptyTerms(), 'Kalium', 'potassium').terms;
  const p = buildPatient([lab('05/06/2025', 'Kalium: 4.2 mg/g')], [], { terms });   // a unit potassium cannot have
  assert.equal(p.labs.length, 0);
  const q = buildPatient([lab('05/06/2025', 'Kalium: 420')], [], { terms });          // no unit, impossible value
  assert.equal(q.labs.length, 0);
});

test('a unit term makes a clinic a nephrology visit; without it the note is another clinic\'s', () => {
  const t = head('מרפאת ד"ר כהן') + 'דיון:\n';
  assert.equal(classifyDocWhy(t).type, 'clinic_note');
  const terms = addUnitTerm(emptyTerms(), 'ד"ר כהן').terms;
  assert.deepEqual(classifyDocWhy(t, terms), { type: 'nephrology_visit', why: 'יחידה: מרפאת ד"ר כהן' });
  assert.equal(classifyDocWhy('סיכום ביקור רפואי\nפריחה בעור, משחה.\n').type, 'unknown');  // the title alone is not enough
});

test('what is left out is listed with a reason, never dropped silently', () => {
  const visit = { id: 'V', text: head('מרפאה נפרולוגית') + 'מהלך: הקריאטינין היה 1.6 בתחילת השנה, ואז נמדד ~1.8 ב-01/03/2025. Potassium 4.7 בסיכום.\n' };
  const reasons = buildPatient([visit]).notUsed.map((x) => [x.test, x.value, x.reason]);
  assert.deepEqual(reasons.sort(), [['creatinine', 1.6, 'no_date'], ['creatinine', 1.8, 'approx'], ['potassium', 4.7, 'undated']].sort());
});
