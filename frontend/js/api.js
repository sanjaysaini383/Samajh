/* Thin client for the Samajh API. Every function throws an Error with a readable message;
   a network failure sets err.offline so callers can fall back to the device cache. */

import { prefs } from './store.js';

/* A server behind SAMAJH_API_TOKEN needs the same token on generation calls. It is sent on every
   call; the server ignores it where it is not needed. */
function withToken(options = {}) {
  const token = prefs.get('token', '');
  if (!token) return options;
  const headers = options.headers instanceof Headers ? options.headers : { ...(options.headers || {}) };
  if (headers instanceof Headers) headers.set('X-Samajh-Token', token); else headers['X-Samajh-Token'] = token;
  return { ...options, headers };
}

async function request(path, options = {}) {
  let resp;
  try {
    resp = await fetch(path, withToken(options));
  } catch (err) {
    const e = new Error('offline');
    e.offline = true;
    throw e;
  }
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const body = await resp.json();
      if (body && body.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch (_) { /* non-JSON error body */ }
    const e = new Error(detail);
    e.status = resp.status;
    throw e;
  }
  const type = resp.headers.get('content-type') || '';
  return type.includes('application/json') ? resp.json() : resp.text();
}

const json = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export const api = {
  health: () => request('/api/health'),
  config: () => request('/api/config'),
  samples: () => request('/api/samples'),
  glossary: (lang = 'hi') => request(`/api/glossary?lang=${encodeURIComponent(lang)}`),
  lessons: () => request('/api/lessons'),
  lesson: (id) => request(`/api/lessons/${encodeURIComponent(id)}`),
  createLesson: (payload) => request('/api/lessons', json('POST', payload)),
  deleteLesson: (id) => request(`/api/lessons/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  retry: (id) => request(`/api/lessons/${encodeURIComponent(id)}/retry`, { method: 'POST' }),
  step: (id) => request(`/api/lessons/${encodeURIComponent(id)}/step`, { method: 'POST' }),
  submitEvents: (id, payload) => request(`/api/lessons/${encodeURIComponent(id)}/events`, json('POST', payload)),
  report: (id) => request(`/api/lessons/${encodeURIComponent(id)}/report`),
  reviews: (id) => request(`/api/lessons/${encodeURIComponent(id)}/reviews`),
  addReview: (id, payload) => request(`/api/lessons/${encodeURIComponent(id)}/reviews`, json('POST', payload)),
  approveTerm: (payload) => request('/api/glossary/approve', json('POST', payload)),

  upload(file, { language = 'hi', title = '' }) {
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('language', language);
    form.append('title', title);
    return request('/api/lessons/upload', { method: 'POST', body: form });
  },

  /* Streams the tutor's answer. onDelta(chunk, fullTextSoFar) is called per chunk. */
  async ask(id, { question, history, paragraph_id = '', rung = 1, participant = '' }, onDelta) {
    let resp;
    try {
      resp = await fetch(`/api/lessons/${encodeURIComponent(id)}/ask`, withToken(json('POST', { question, history, paragraph_id, rung, participant })));
    } catch (_) {
      const e = new Error('offline');
      e.offline = true;
      throw e;
    }
    if (!resp.ok) {
      let detail = `${resp.status}`;
      try { detail = (await resp.json()).detail || detail; } catch (_) { /* ignore */ }
      throw new Error(detail);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let text = '';
    let usage = null;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        const line = frame.split('\n').find((l) => l.startsWith('data:'));
        if (!line) continue;
        const event = JSON.parse(line.slice(5).trim());
        if (event.error) throw new Error(event.error);
        if (event.delta) {
          text += event.delta;
          onDelta && onDelta(event.delta, text);
        }
        if (event.done) usage = event.usage || null;
      }
    }
    return { text, usage };
  },
};
