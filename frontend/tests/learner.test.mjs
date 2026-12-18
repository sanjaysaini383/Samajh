import test from 'node:test';
import assert from 'node:assert/strict';
import { isDue, countDue, RETEST_AFTER_MS, usableItems, placementRung, pickPlacementItems, nextRung, diagnose, afterEnglish, afterHindi, afterSibling, afterReask, optionOrder, orderItems, progressRows, clampRung } from '../js/learner.js';

test('placement: 0-2 correct of 5 start at rung 1, 3 at rung 2, 4-5 at rung 3', () => {
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((c) => placementRung(c, 5)), [1, 1, 1, 2, 3, 3]);
  assert.equal(placementRung(0, 0), 1);
});

test('placement items are spread one per section first, in chapter order', () => {
  const items = [
    { id: 'I1', section_id: 'S1' }, { id: 'I2', section_id: 'S1' }, { id: 'I3', section_id: 'S2' },
    { id: 'I4', section_id: 'S3' }, { id: 'I5', section_id: 'S3' }, { id: 'I6', section_id: 'S4' },
  ];
  assert.deepEqual(pickPlacementItems(items, 5).map((i) => i.id), ['I1', 'I3', 'I4', 'I6', 'I2']);
  assert.deepEqual(pickPlacementItems(items.slice(0, 2), 5).map((i) => i.id), ['I1', 'I2']);
});

test('rungs climb one at a time and never pass 3', () => {
  assert.equal(nextRung(1), 2);
  assert.equal(nextRung(3), 3);
  assert.equal(clampRung('7'), 3);
  assert.equal(clampRung(undefined), 1);
});

test('diagnosis: English wrong and Hindi right is a language gap, both wrong a concept gap', () => {
  assert.equal(diagnose(true, false), '');
  assert.equal(diagnose(false, true), 'language');
  assert.equal(diagnose(false, false), 'concept');
});

test('English right climbs; English wrong asks the Hindi twin without moving', () => {
  assert.deepEqual(afterEnglish(true, 1), { next: 'done', rung_after: 2 });
  assert.deepEqual(afterEnglish(false, 2), { next: 'hindi', rung_after: 2 });
});

test('Hindi right: sibling item, rung unchanged; Hindi wrong: remediate at rung 1', () => {
  assert.deepEqual(afterHindi(true, 2), { next: 'sibling', diagnosis: 'language', rung_after: 2 });
  assert.deepEqual(afterHindi(false, 3), { next: 'remediate', diagnosis: 'concept', rung_after: 1 });
});

test('sibling right climbs (the concept was there); re-ask right keeps rung 1 for this reading', () => {
  assert.deepEqual(afterSibling(true, 1), { next: 'done', rung_after: 2, concept_ok: true });
  assert.deepEqual(afterSibling(false, 1), { next: 'done', rung_after: 1, concept_ok: false });
  assert.deepEqual(afterReask(true), { next: 'done', rung_after: 1, concept_ok: true });
});

test('option order is a stable permutation per item id, so the Hindi twin matches its English item', () => {
  const a = optionOrder('I7', 4);
  assert.deepEqual([...a].sort(), [0, 1, 2, 3]);
  assert.deepEqual(optionOrder('I7', 4), a);
  assert.notDeepEqual(optionOrder('I8', 4), optionOrder('I9', 4));
});

test('open concepts come before solved ones, each in chapter order', () => {
  const items = [{ id: 'I1', concept: 'a' }, { id: 'I2', concept: 'b' }, { id: 'I3', concept: 'c' }];
  assert.deepEqual(orderItems(items, { a: { status: 'ok' } }).map((i) => i.id), ['I2', 'I3', 'I1']);
});

test('progress rows: rung per paragraph with manual flag and diagnosis counts', () => {
  const pack = {
    sections: [{ heading_en: 'S', paragraphs: [{ id: 'P1', checks: { status: 'ok' } }, { id: 'P2', checks: { status: 'needs_review' } }] }],
    items: [{ concept: 'a', paragraph_ids: ['P1'] }, { concept: 'b', paragraph_ids: ['P1'] }, { concept: 'c', paragraph_ids: ['P2'] }],
  };
  const state = { placement: { rung: 2 }, rungs: { P2: 3 }, manual: { P2: true }, concepts: { a: { last_diagnosis: 'language', status: 'ok' }, b: { last_diagnosis: 'concept', status: 'open' } } };
  const rows = progressRows(pack, state);
  assert.equal(rows[0].rung, 2);
  assert.equal(rows[0].language, 1);
  assert.equal(rows[0].concept, 1);
  assert.equal(rows[1].rung, 3);
  assert.equal(rows[1].manual, true);
  assert.equal(rows[1].needs_review, true);
});

test('flagged items are never asked, in placement or in the check', () => {
  const items = [{ id: 'I1', section_id: 'S1', concept: 'a', answerability: 'ok' }, { id: 'I2', section_id: 'S1', concept: 'b', answerability: 'flagged' }, { id: 'I3', section_id: 'S2', concept: 'c' }];
  assert.deepEqual(usableItems(items).map((i) => i.id), ['I1', 'I3']);
  assert.deepEqual(pickPlacementItems(items, 5).map((i) => i.id), ['I1', 'I3']);
  assert.deepEqual(orderItems(items).map((i) => i.id), ['I1', 'I3']);
});

test('"I don\'t know" goes to the Hindi twin; unknown in Hindi too is recorded as unsure, not as a concept gap', () => {
  assert.deepEqual(afterEnglish('unknown', 2), { next: 'hindi', rung_after: 2 });
  assert.deepEqual(afterHindi('unknown', 2), { next: 'remediate', diagnosis: 'unknown', rung_after: 1 });
  assert.deepEqual(afterHindi(false, 2), { next: 'remediate', diagnosis: 'concept', rung_after: 1 });
});

test('a cleared concept is due again after about a day; open first, then due, then the rest', () => {
  const now = Date.parse('2026-12-20T10:00:00Z');
  const fresh = { status: 'ok', cleared_at: new Date(now - 60 * 60 * 1000).toISOString() };
  const old = { status: 'ok', cleared_at: new Date(now - RETEST_AFTER_MS - 1000).toISOString() };
  assert.equal(isDue(fresh, now), false);
  assert.equal(isDue(old, now), true);
  assert.equal(isDue({ status: 'ok' }, now), true, 'cleared before retests existed');
  assert.equal(isDue({ status: 'open' }, now), false);
  const items = [{ id: 'I1', concept: 'a' }, { id: 'I2', concept: 'b' }, { id: 'I3', concept: 'c' }];
  assert.deepEqual(orderItems(items, { a: fresh, b: old }, now).map((i) => i.id), ['I3', 'I2', 'I1']);
  assert.equal(countDue(items, { a: fresh, b: old }, now), 2);
});
