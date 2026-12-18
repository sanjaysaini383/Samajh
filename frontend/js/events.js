/* Learner events: written to IndexedDB first, sent to the server in batches when there is a
   connection. Each event has a client id, so a batch re-sent after a lost response is stored once.
   Nothing in an event identifies a person: the participant field is a code handed out on paper. */

import { api } from './api.js';
import { eventStore } from './store.js';

function uid() {
  if (globalThis.crypto && crypto.randomUUID) return crypto.randomUUID().replace(/-/g, '').slice(0, 20);
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
}

let syncing = false;
const listeners = new Set();
export function onSync(fn) { listeners.add(fn); return () => listeners.delete(fn); }

export async function logEvent(lessonId, participant, fields) {
  const event = {
    id: uid(),
    lesson_id: lessonId,
    participant: participant || '',
    phase: 'check',
    concept: '',
    item_id: '',
    paragraph_id: '',
    lang: 'en',
    correct: false,
    ms: 0,
    rung_before: null,
    rung_after: null,
    diagnosis: '',
    arm: '',
    unknown: false,
    detail: '',
    ts: new Date().toISOString(),
    ...fields,
  };
  await eventStore.add(event);
  if (navigator.onLine) sync().catch(() => {});
  return event;
}

/* Sends everything pending, grouped by lesson and participant. Returns the number sent. */
export async function sync() {
  if (syncing) return 0;
  syncing = true;
  let sent = 0;
  try {
    const pending = await eventStore.pending();
    const groups = new Map();
    for (const e of pending) {
      const key = `${e.lesson_id}::${e.participant}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(e);
    }
    for (const [key, events] of groups) {
      const lessonId = key.split('::')[0];
      const participant = events[0].participant;
      const payload = events.map(({ lesson_id, ...rest }) => rest);
      try {
        await api.submitEvents(lessonId, { participant, events: payload });
        await eventStore.remove(events.map((e) => e.id));
        sent += events.length;
      } catch (err) {
        if (!err.offline && /404/.test(err.message)) await eventStore.remove(events.map((e) => e.id)); // lesson deleted on the server
        else break;
      }
    }
  } finally {
    syncing = false;
  }
  for (const fn of listeners) { try { fn(sent); } catch (_) { /* ignore */ } }
  return sent;
}

export async function pendingCount() {
  return (await eventStore.pending()).length;
}

if (typeof window !== 'undefined') window.addEventListener('online', () => sync().catch(() => {}));
