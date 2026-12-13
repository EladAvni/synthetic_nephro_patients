// Milestone 2: one patient only. Run: node --test eval/identity.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { idOf, partition } from '../extractor/identity.mjs';

const doc = (id, who, body = 'x') => ({ id, text: `המרכז הרפואי\nסיכום ביקור\nשם: ${who.name} | ת.ז.: ${who.id} (פיקטיבי) | גיל: 80\nתאריך: 01/01/2026\n${body}` });
const A = { id: '000111222', name: 'רות חורי' }, B = { id: '000333444', name: 'דן כהן' };

test('reads id and name from a document header', () => {
  assert.deepEqual(idOf(doc('d', A).text), { id: '000111222', name: 'רות חורי' });
  assert.equal(idOf('no header here'), null);
  assert.deepEqual(idOf('מעבדה\nנבדק/ת: אסתר נחום\nנלקח: 15.08.22'), { id: null, name: 'אסתר נחום' });
});
test('an ID far below the header is not read as the patient (only the first lines count)', () => {
  assert.equal(idOf('a\n'.repeat(30) + 'ת.ז.: 123456789'), null);
});
test('documents of another patient are dropped, never mixed in', () => {
  const r = partition([doc('1', A), doc('2', A), doc('3', B), doc('4', A)], { id: A.id, name: null });
  assert.equal(r.expected, A.id); assert.deepEqual(r.kept.map((d) => d.id), ['1', '2', '4']); assert.deepEqual(r.dropped, [{ doc: '3', id: B.id }]);
  assert.equal(r.source, 'page'); assert.equal(r.name, 'רות חורי');
});
test('the page decides which patient is expected when documents confirm it, even if most documents belong to someone else', () => {
  const r = partition([doc('1', A), doc('2', B), doc('3', B), doc('4', B)], { id: A.id });
  assert.equal(r.expected, A.id); assert.equal(r.kept.length, 1);
});
test('a page ID that no document confirms is flagged and the documents majority is used', () => {
  const r = partition([doc('1', A), doc('2', A)], { id: '999999999' });
  assert.equal(r.expected, A.id); assert.equal(r.pageMismatch, true); assert.equal(r.source, 'documents'); assert.equal(r.kept.length, 2);
});
test('documents without any ID are kept but counted as unverified; none at all -> source "none"', () => {
  const r = partition([doc('1', A), { id: '2', text: 'free text' }], null);
  assert.equal(r.unverified, 1); assert.equal(r.kept.length, 2);
  const n = partition([{ id: '1', text: 'a' }], null);
  assert.equal(n.source, 'none'); assert.equal(n.expected, null);
});

test('a lab report with a name but no ID is matched by name: same name kept, other name dropped', () => {
  const lab = (n) => ({ id: 'L' + n, text: `מעבדה אזורית\nנבדק/ת: ${n}\nנלקח: 15.08.22\nקראטינין ... 1.0` });
  const r = partition([doc('1', A), lab(A.name), lab(B.name)], { id: A.id });
  assert.deepEqual(r.kept.map((d) => d.id), ['1', 'L' + A.name]); assert.deepEqual(r.dropped, [{ doc: 'L' + B.name, name: B.name }]);
  assert.equal(r.byName, 1); assert.equal(r.unverified, 0);
});

test('separators lost by noise ("שם: X ת.ז.: N") do not leak the ID into the name, so name matching still works', () => {
  assert.deepEqual(idOf('המרכז\nשם: דבורה אזולאי ת.ז.: 000575222 (פיקטיבי) גיל: 80\nתאריך: 01/01/2026'), { id: '000575222', name: 'דבורה אזולאי' });
  const lab = { id: 'L', text: 'מעבדה\nנבדק/ת: דבורה אזולאי\nנלקח: 12.11.26\nקריאטינין 1.0' };
  const r = partition([{ id: '1', text: 'המרכז\nשם: דבורה אזולאי ת.ז.: 000575222 גיל: 80\nx' }, lab], null);
  assert.equal(r.kept.length, 2); assert.equal(r.dropped.length, 0);
});
