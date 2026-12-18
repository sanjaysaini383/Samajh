import test from 'node:test';
import assert from 'node:assert/strict';
import { packFile, parsePackFile, packFileName, PACK_FORMAT } from '../js/pack.js';

const pack = { id: 'L1', title: 'Chemical reactions', language: 'hi', status: 'ready', sections: [], items: [], stats: { paragraphs: 0 }, usage: { calls: 9 } };

test('a pack file round-trips without the usage counters and is marked imported', () => {
  const file = packFile(pack);
  assert.equal(file.format, PACK_FORMAT);
  assert.equal(file.pack.usage, undefined);
  const back = parsePackFile(JSON.stringify(file));
  assert.equal(back.id, 'L1');
  assert.equal(back.imported, true);
  assert.equal(packFileName(pack), 'samajh-chemical-reactions.json');
});

test('a file that is not a finished pack is refused with a reason', () => {
  assert.throws(() => parsePackFile('{'), /not JSON/);
  assert.throws(() => parsePackFile(JSON.stringify({ id: 'x' })), /no title/);
  assert.throws(() => parsePackFile(JSON.stringify({ ...pack, status: 'processing' })), /not finished/);
});
