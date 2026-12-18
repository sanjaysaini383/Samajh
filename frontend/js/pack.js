/* Pack files: a lesson pack as one JSON file that moves by Bluetooth, WhatsApp or a USB stick.
   A teacher generates once where there is a connection; students import the file and read, check
   and track progress on their own device with no server at all. */

import { offline } from './store.js';

export const PACK_FORMAT = 'samajh-pack/1';

/* A pack is written out with the learner-facing parts only; source text stays (the reader shows
   rung 3 from it), review flags and teacher marks stay, the server-side usage counters go. */
export function packFile(pack) {
  const { usage, ...rest } = pack;
  return { format: PACK_FORMAT, exported_at: new Date().toISOString(), pack: { ...rest, imported: true } };
}

export function packFileName(pack) {
  const slug = (pack.title || pack.id).toLowerCase().replace(/[^a-z0-9\u0900-\u097F]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);
  return `samajh-${slug || pack.id}.json`;
}

/* Reads a pack file. Throws with a readable message when the file is not one. */
export function parsePackFile(text) {
  let doc;
  try { doc = JSON.parse(text); } catch (_) { throw new Error('not JSON'); }
  const pack = doc && doc.format === PACK_FORMAT ? doc.pack : doc;
  if (!pack || typeof pack !== 'object') throw new Error('not a pack');
  for (const key of ['id', 'title', 'language', 'sections', 'items']) {
    if (!(key in pack)) throw new Error(`pack has no ${key}`);
  }
  if (!Array.isArray(pack.sections) || !Array.isArray(pack.items)) throw new Error('pack sections or items are not lists');
  if (pack.status !== 'ready') throw new Error('pack is not finished');
  if (!pack.stats) throw new Error('pack has no stats');
  return { ...pack, imported: true, imported_at: new Date().toISOString() };
}

/* Shares the file where the browser can (Android Chrome shares to WhatsApp, Nearby, Files),
   otherwise downloads it. Returns 'shared' | 'downloaded'. */
export async function exportPack(pack) {
  const text = JSON.stringify(packFile(pack));
  const name = packFileName(pack);
  const file = new File([text], name, { type: 'application/json' });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: pack.title }); return 'shared'; } catch (err) { if (err && err.name === 'AbortError') return 'cancelled'; }
  }
  const url = URL.createObjectURL(file);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return 'downloaded';
}

/* Imports a pack file into the device store. Returns the pack. */
export async function importPackFile(file) {
  const pack = parsePackFile(await file.text());
  const ok = await offline.savePack(pack);
  if (!ok) throw new Error('could not save on this device');
  return pack;
}
