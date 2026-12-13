// The recipe holds URL shapes only. These tests pin what is and is not a step, and that nothing patient-specific can get in.
import test from 'node:test';
import assert from 'node:assert/strict';
import { templateOf, fill, labelFor, makeRecipe, validRecipe, leaks, plan, stepStates, keyOf } from '../extractor/recipe.mjs';

const O = 'http://127.0.0.1:8090';
test('the three skins: tab/panel/section URLs become templates', () => {
  assert.equal(templateOf(`${O}/b/x/P001/tab/labs`, 'P001', O), '/b/x/{PID}/tab/labs');
  assert.equal(templateOf(`${O}/c/x/fb4dbe939ceb33/panel/visits`, 'fb4dbe939ceb33', O), '/c/x/{PID}/panel/visits');
  assert.equal(templateOf(`${O}/a/main?pid=P001&sec=labs`, 'P001', O), '/a/main?pid={PID}&sec=labs');
});
test('anything document- or patient-specific is not a step', () => {
  assert.equal(templateOf(`${O}/b/frame/P001/d123`, 'P001', O), null, 'document id (digits)');
  assert.equal(templateOf(`${O}/c/f/fb4dbe939ceb33/a1b2c3d4e5f6a7`, 'fb4dbe939ceb33', O), null, 'document token');
  assert.equal(templateOf(`${O}/c/f/fb4dbe939ceb33/deadbeefcafebabe`, 'fb4dbe939ceb33', O), null, 'a token that happens to be all letters');
  assert.equal(templateOf(`${O}/a/main?pid=P001&sec=labs&from=2026-01-01`, 'P001', O), null, 'a date');
  assert.equal(templateOf(`${O}/a/main?pid=P001&page=2`, 'P001', O), null, 'a page number');
  assert.equal(templateOf(`${O}/b/x/P001/tab/labs?after=Xk2`, 'P001', O), null, 'a cursor');
  assert.equal(templateOf(`${O}/static/sim.js`, 'P001', O), null, 'not about this patient');
  assert.equal(templateOf(`${O}/b/?q=000515373`, 'P001', O), null, 'a search');
  assert.equal(templateOf(`http://evil.example/b/x/P001/tab/labs`, 'P001', O), null, 'other origin');
  assert.equal(templateOf(`${O}/b/x/P001/tab/labs`, null, O), null, 'no key');
});
test('fill: the same template reads another patient', () => {
  assert.equal(fill('/b/x/{PID}/tab/labs', 'P002', O), `${O}/b/x/P002/tab/labs`);
  assert.equal(fill('/a/main?pid={PID}&sec=labs', 'P010', O), `${O}/a/main?pid=P010&sec=labs`);
  assert.equal(fill('/x/{PID}', 'a b', O), `${O}/x/a%20b`);
});
test('keyOf finds the key in the three chart URL shapes', () => {
  assert.equal(keyOf(`${O}/a/pt?pid=P001`), 'P001'); assert.equal(keyOf(`${O}/b/patient/P001`), 'P001'); assert.equal(keyOf(`${O}/c/p/fb4dbe939ceb33`), 'fb4dbe939ceb33'); assert.equal(keyOf(`${O}/b/?q=1`), null);
});
test('labels: the words clicked, unless they carry digits; else the URL words in Hebrew', () => {
  assert.equal(labelFor('/b/x/{PID}/tab/labs', 'בדיקות דם'), 'מעבדה', 'a known URL word wins');
  assert.equal(labelFor('/b/x/{PID}/tab/zzz', 'בדיקות דם'), 'בדיקות דם');
  assert.equal(labelFor('/b/x/{PID}/tab/labs', 'ביקור 12/08/2026'), 'מעבדה', 'a date in the label is patient data: never used');
  assert.equal(labelFor('/a/main?pid={PID}&sec=summary', ''), 'סיכום');
  assert.equal(labelFor('/a/banner?pid={PID}', ''), 'banner', 'a parameter name is not a screen name');
  assert.equal(labelFor('/c/x/{PID}/panel/visits', 'x'.repeat(40)), 'ביקורים');
});
test('a recipe: deduped, GET only, valid; and a clean one leaks nothing of the patient', () => {
  const r = makeRecipe(O, [{ tpl: '/b/x/{PID}/tab/labs', label: 'מעבדה' }, { tpl: '/b/x/{PID}/tab/labs', label: 'מעבדה' }, { tpl: '/b/x/{PID}/tab/visits', label: 'ביקורים' }], new Date('2026-12-08T10:00:00Z'));
  assert.equal(r.steps.length, 2); assert.ok(validRecipe(r)); assert.equal(r.learnedAt, '2026-12-08');
  assert.deepEqual(leaks(r, ['P001', '000515373', 'Cohen', '12/08/2026', '2026-08-12']), []);
  assert.deepEqual(leaks({ ...r, bad: 'P001' }, ['P001', 'x']), ['P001']);
});
test('a stored recipe that is wrong in shape is rejected, not trusted', () => {
  assert.ok(!validRecipe(null)); assert.ok(!validRecipe({ v: 2 })); assert.ok(!validRecipe({ v: 1, origin: O, steps: [] }));
  assert.ok(!validRecipe({ v: 1, origin: O, steps: [{ tpl: 'http://evil/x', method: 'GET' }] }), 'no template slot');
  assert.ok(!validRecipe({ v: 1, origin: O, steps: [{ tpl: '/x/{PID}', method: 'POST' }] }), 'GET only');
});
test('plan and step states: empty and failed steps are told apart', () => {
  const r = makeRecipe(O, [{ tpl: '/b/x/{PID}/tab/labs', label: 'מעבדה' }, { tpl: '/b/x/{PID}/tab/visits', label: 'ביקורים' }, { tpl: '/b/x/{PID}/tab/meds', label: 'תרופות' }, { tpl: '/b/x/{PID}/tab/imaging', label: 'הדמיה' }]);
  assert.equal(plan(r, 'P002')[0].url, `${O}/b/x/P002/tab/labs`);
  const st = stepStates(r, { s1: { docs: 5, pages: 3, done: true }, s2: { docs: 0, pages: 1, done: true }, s3: { docs: 0, pages: 0, failed: true, done: true }, s4: { docs: 1, pages: 1, done: false } });
  assert.deepEqual(st.map((x) => x.state), ['done', 'empty', 'fail', 'run']);
  assert.equal(stepStates(r, null)[0].state, 'wait');
});
