/* On-device persistence.
   IndexedDB: `lessons` (whole packs, for offline reading), `state` (learner state per lesson and
   participant code: rungs, placement, concept progress), `events` (answers waiting to sync).
   localStorage: small preferences. Nothing here identifies a person. */

const DB_NAME = 'samajh';
const DB_VERSION = 2;
const STORES = { lessons: { keyPath: 'id' }, state: { keyPath: 'key' }, events: { keyPath: 'id' } };

function openDb() {
  return new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) return reject(new Error('IndexedDB unavailable'));
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      for (const [name, opts] of Object.entries(STORES)) {
        if (!db.objectStoreNames.contains(name)) {
          const store = db.createObjectStore(name, opts);
          if (name === 'events') store.createIndex('lesson', 'lesson_id', { unique: false });
        }
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function tx(storeName, mode, fn) {
  return openDb().then((db) => new Promise((resolve, reject) => {
    const t = db.transaction(storeName, mode);
    const store = t.objectStore(storeName);
    const req = fn(store);
    t.oncomplete = () => { db.close(); resolve(req && req.result); };
    t.onerror = () => { db.close(); reject(t.error); };
    t.onabort = () => { db.close(); reject(t.error); };
  }));
}

export const offline = {
  async savePack(pack) {
    if (!pack || pack.status !== 'ready') return false;
    const copy = { ...pack, saved_at: new Date().toISOString() };
    try { await tx('lessons', 'readwrite', (s) => s.put(copy)); return true; } catch (_) { return false; }
  },
  async getPack(id) {
    try { return await tx('lessons', 'readonly', (s) => s.get(id)); } catch (_) { return undefined; }
  },
  async listPacks() {
    try { return (await tx('lessons', 'readonly', (s) => s.getAll())) || []; } catch (_) { return []; }
  },
  async deletePack(id) {
    try { await tx('lessons', 'readwrite', (s) => s.delete(id)); } catch (_) { /* ignore */ }
  },
};

/* Learner state is keyed by lesson id and participant code (empty code = this device, no code). */
export const learnerStore = {
  key: (lessonId, participant) => `${lessonId}::${participant || ''}`,
  async get(lessonId, participant) {
    try { return await tx('state', 'readonly', (s) => s.get(this.key(lessonId, participant))); } catch (_) { return undefined; }
  },
  async put(lessonId, participant, state) {
    const record = { ...state, key: this.key(lessonId, participant), lesson_id: lessonId, participant: participant || '', updated_at: new Date().toISOString() };
    try { await tx('state', 'readwrite', (s) => s.put(record)); } catch (_) { /* quota */ }
    return record;
  },
  async clear(lessonId, participant) {
    try { await tx('state', 'readwrite', (s) => s.delete(this.key(lessonId, participant))); } catch (_) { /* ignore */ }
  },
};

export const eventStore = {
  async add(event) {
    try { await tx('events', 'readwrite', (s) => s.put(event)); } catch (_) { /* ignore */ }
  },
  async pending(lessonId) {
    try {
      const all = (await tx('events', 'readonly', (s) => s.getAll())) || [];
      return lessonId ? all.filter((e) => e.lesson_id === lessonId) : all;
    } catch (_) { return []; }
  },
  async remove(ids) {
    for (const id of ids) {
      try { await tx('events', 'readwrite', (s) => s.delete(id)); } catch (_) { /* ignore */ }
    }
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
