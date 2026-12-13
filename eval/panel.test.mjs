// Regression tests for the panel display logic: (1) converted values keep their as-written form and highlight, (2) albuminuria stage from the latest UACR anywhere,
// (3) range arrow vs change column. Run: node --test eval/panel.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { buildPatient } from '../extractor/patient.mjs';
import { asWritten, orderedSources, albuminuria, change, rangeSide } from '../extractor/panel-logic.mjs';

const load = async (pid) => {
  const f = JSON.parse(await readFile(new URL(`../patients/${pid}/patient.json`, import.meta.url)));
  const docs = f.documents.map((d) => ({ id: d.doc_id, text: d.text }));
  return { docs, pred: buildPatient(docs) };
};
const row = (o) => ({ test: 'creatinine', unit: 'mg/dL', precision: 'day', date: '2026-01-01', sources: [], ...o });
const src = (o) => ({ docType: 'lab_report', start: 0, end: 3, ...o });

test('(1) a unit-converted value reports its as-written value and unit', () => {
  const r = row({ value: 1.6176, sources: [src({ written: 143, writtenUnit: 'µmol/L' })] });
  assert.deepEqual(asWritten(r), { value: 143, unit: 'µmol/L' });
});
test('(1) the as-written value is the document own characters ("20.0", "1,5"), not a re-formatted number', () => {
  const r = row({ value: 2.0, unit: 'g/dL', sources: [src({ doc: 'd1', start: 4, end: 8, written: 20, writtenUnit: 'g/L' })] });
  assert.deepEqual(asWritten(r, () => 'Alb 20.0 g/L'), { value: '20.0', unit: 'g/L' });
});
test('(1) the Hebrew spelling of the same unit is not a conversion', () => {
  assert.equal(asWritten(row({ value: 2.16, sources: [src({ written: 2.16, writtenUnit: 'מ"ג/ד"ל' })] })), null);
});
test('(1) a guessed unit (nothing written) still shows what was written', () => {
  const r = row({ value: 1.62, sources: [src({ written: 143, writtenUnit: null })] });
  assert.deepEqual(asWritten(r), { value: 143, unit: null });
});
test('(1) an unconverted value (even with different letter case) shows no "as written"', () => {
  assert.equal(asWritten(row({ value: 1.62, sources: [src({ written: 1.62, writtenUnit: 'MG/DL' })] })), null);
  assert.equal(asWritten(row({ value: 1.62, sources: [src({ written: 1.62, writtenUnit: null })] })), null);
});
test('(1) the lab report that supplied the value is opened first, not an earlier note mention', () => {
  const r = row({ value: 1.62, sources: [src({ docType: 'nephrology_visit', written: 1.6, writtenUnit: 'mg/dL' }), src({ written: 143, writtenUnit: 'µmol/L' })] });
  assert.equal(orderedSources(r)[0].docType, 'lab_report');
  assert.deepEqual(asWritten(r), { value: 143, unit: 'µmol/L' });
});
test('(1) real extraction: the source span of every converted row is exactly the as-written number', async () => {
  let converted = 0;
  for (const pid of ['P003', 'P004', 'P006', 'P010', 'P014', 'P021']) {
    const { docs, pred } = await load(pid);
    for (const r of [...pred.labs, ...pred.unknown]) {
      const w = r.test.startsWith('?') ? null : asWritten(r, (id) => docs.find((d) => d.id === id)?.text);
      if (!w) continue;
      converted++;
      const s = orderedSources(r)[0], text = docs.find((d) => d.id === s.doc).text.slice(s.start, s.end);
      assert.equal(text.trim(), String(w.value), `${pid} ${r.test}: highlighted "${text}" but as-written ${w.value}`);
    }
  }
  assert.ok(converted >= 5, `expected converted rows in the sample, saw ${converted}`);
});

test('(2) stage comes from the latest UACR value, not the note (P001-like: 202 mg/g -> A2, note says A3)', () => {
  const labs = [row({ test: 'uacr', unit: 'mg/g', value: 90, date: '2026-01-01' }), row({ test: 'uacr', unit: 'mg/g', value: 202, date: '2026-10-06' })];
  const a = albuminuria(labs, { alb: 'A3' });
  assert.equal(a.stage, 'A2'); assert.equal(a.from, 'uacr'); assert.equal(a.row.value, 202); assert.equal(a.row.date, '2026-10-06');
});
test('(2) thresholds: <30 A1, 30..300 A2, >300 A3', () => {
  const st = (v) => albuminuria([row({ test: 'uacr', unit: 'mg/g', value: v })], null).stage;
  assert.deepEqual([29.9, 30, 300, 300.1].map(st), ['A1', 'A2', 'A2', 'A3']);
});
test('(2) the note stage is used only when no UACR exists, and is marked as from the note', () => {
  assert.deepEqual(albuminuria([row({ test: 'egfr', value: 40 })], { alb: 'A2' }), { stage: 'A2', from: 'note' });
  assert.equal(albuminuria([], null), null);
});
test('(2) a month-precision UACR counts and a dated one beats an undated window', () => {
  const labs = [row({ test: 'uacr', unit: 'mg/g', value: 500, precision: 'window', date: null, lo: '2026-01-01', hi: '2026-12-01' }), row({ test: 'uacr', unit: 'mg/g', value: 10, precision: 'month', date: '2026-03' })];
  assert.equal(albuminuria(labs, null).stage, 'A1');
});
test('(2) real extraction: UACR in a lab report sets the stage for every sampled patient that has one', async () => {
  let n = 0;
  for (const pid of ['P001', 'P003', 'P004', 'P007', 'P014']) {
    const { pred } = await load(pid);
    const u = pred.labs.filter((r) => r.test === 'uacr' && r.precision === 'day').sort((a, b) => (a.date < b.date ? -1 : 1)).at(-1);
    if (!u) continue; n++;
    const a = albuminuria(pred.labs, pred.ckd);
    assert.equal(a.from, 'uacr'); assert.equal(a.row.date, u.date);
    assert.equal(a.stage, u.value < 30 ? 'A1' : u.value <= 300 ? 'A2' : 'A3');
  }
  assert.ok(n >= 4);
});

test('(3) range side and change are independent facts, and the change carries its comparison row', () => {
  assert.equal(rangeSide(32, [60, null]), 'low'); assert.equal(rangeSide(70, [60, null]), null); assert.equal(rangeSide(9, [null, 5]), 'high');
  const prev = row({ test: 'egfr', value: 25, date: '2026-08-12' }), last = row({ test: 'egfr', value: 32, date: '2026-10-06' });
  const c = change(last, prev);
  assert.equal(c.delta, 7); assert.equal(c.since.date, '2026-08-12');
  assert.equal(change(last, undefined), null);
});

test('(1) every lab that has a mg/dL form is shown in mg/dL, whatever unit the document used', async () => {
  const MGDL = new Set(['creatinine', 'urea', 'glucose', 'calcium', 'phosphorus', 'uric_acid', 'ldl']);
  let seen = 0, fromOther = 0;
  for (const pid of ['P001', 'P003', 'P004', 'P006', 'P010', 'P014', 'P021', 'P026']) {
    const { pred } = await load(pid);
    for (const r of pred.labs.filter((x) => MGDL.has(x.test))) {
      seen++; assert.equal(r.unit, 'mg/dL', `${pid} ${r.test} ${r.date}`);
      if (asWritten(r)) fromOther++;
    }
  }
  assert.ok(seen > 100 && fromOther > 5, `seen ${seen}, converted ${fromOther}`);
});
