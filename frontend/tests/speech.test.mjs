import test from 'node:test';
import assert from 'node:assert/strict';
import { splitByScript } from '../js/speech.js';

test('a rung-1 sentence is cut into Hindi and English runs, each for its own voice', () => {
  const runs = splitByScript('इसे chemical reaction (रासायनिक अभिक्रिया) कहलाता है।', 'hi-IN');
  assert.deepEqual(runs, [
    { lang: 'hi-IN', text: 'इसे' },
    { lang: 'en-IN', text: 'chemical reaction (' },
    { lang: 'hi-IN', text: 'रासायनिक अभिक्रिया) कहलाता है।' },
  ]);
});

test('short Latin fragments such as a unit stay with the Hindi run; pure English stays one run', () => {
  assert.deepEqual(splitByScript('दूरी 2 km है।', 'hi-IN'), [{ lang: 'hi-IN', text: 'दूरी 2 km है।' }]);
  assert.deepEqual(splitByScript('Speed is distance per unit time.', 'en-IN'), [{ lang: 'en-IN', text: 'Speed is distance per unit time.' }]);
});
