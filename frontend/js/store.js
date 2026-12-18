/* Offline persistence: Lesson Packs in IndexedDB, small preferences in localStorage. */

const DB_NAME = 'samajh';
const DB_VERSION = 1;
const STORE = 'lessons';

function openDb() {
  return new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) return reject(new Error('IndexedDB unavailable'));
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE, { keyPath: 'id' });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function tx(mode, fn) {
  return openDb().then((db) => new Promise((resolve, reject) => {
    const t = db.transaction(STORE, mode);
    const store = t.objectStore(STORE);
    const req = fn(store);
    t.oncomplete = () => resolve(req && req.result);
    t.onerror = () => reject(t.error);
    t.onabort = () => reject(t.error);
  }));
}

export const offline = {
  async savePack(pack) {
    if (!pack || pack.status !== 'ready') return false;
    const copy = { ...pack, saved_at: new Date().toISOString() };
    try { await tx('readwrite', (s) => s.put(copy)); return true; } catch (_) { return false; }
  },
  async getPack(id) {
    try { return await tx('readonly', (s) => s.get(id)); } catch (_) { return undefined; }
  },
  async listPacks() {
    try { return (await tx('readonly', (s) => s.getAll())) || []; } catch (_) { return []; }
  },
  async deletePack(id) {
    try { await tx('readwrite', (s) => s.delete(id)); } catch (_) { /* ignore */ }
  },
};

const PREFIX = 'samajh:';
export const prefs = {
  get(key, fallback) {
    try {
      const raw = localStorage.getItem(PREFIX + key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (_) { return fallback; }
  },
  set(key, value) {
    try { localStorage.setItem(PREFIX + key, JSON.stringify(value)); } catch (_) { /* quota */ }
  },
};
