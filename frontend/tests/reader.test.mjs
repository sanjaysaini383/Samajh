import test from 'node:test';
import assert from 'node:assert/strict';
import { segments } from '../js/reader.js';

test('masked spans own their characters; duplicates take successive occurrences', () => {
  const text = 'Here 2 km then 2 km more, and 2H2 + O2 → 2H2O.';
  const masks = [{ token: '[[K1]]', text: '2 km', kind: 'quantity' }, { token: '[[K2]]', text: '2 km', kind: 'quantity' }, { token: '[[K3]]', text: '2H2 + O2 → 2H2O', kind: 'equation' }];
  const segs = segments(text, masks);
  assert.deepEqual(segs.filter((s) => s.cls === 'k').map((s) => s.text), ['2 km', '2 km', '2H2 + O2 → 2H2O']);
  assert.equal(segs.map((s) => s.text).join(''), text);
});

test('glossary terms are marked outside masks, plural tolerant, unofficial ones distinguished', () => {
  const text = 'Reactants become products; the reactant mass is kept.';
  const terms = [{ en: 'reactant', hi: 'अभिकारक', official: true }, { en: 'product', hi: 'उत्पाद', official: false }];
  const segs = segments(text, [], terms);
  assert.deepEqual(segs.filter((s) => s.cls).map((s) => [s.text, s.cls]), [['Reactants', 'term'], ['products', 'term unofficial'], ['reactant', 'term']]);
  assert.equal(segs.map((s) => s.text).join(''), text);
});
