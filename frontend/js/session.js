/* The open lesson and the learner's state for it.

   Learner state is per lesson and participant code and lives on the device:
     placement  {rung, correct, total, at} | null
     rungs      {P4: 2, ...}   current rung per paragraph (absent = placement rung, else 1)
     manual     {P4: true}     the learner picked that rung by hand; the check loop leaves it alone
     concepts   {concept: {asked, correct, last_diagnosis, status}}
   The check loop (check.js) and the progress map (progress.js) read and write it through here. */

import { learnerStore, prefs } from './store.js';

const RUNGS = [1, 2, 3];

export function emptyState() {
  return { placement: null, rungs: {}, manual: {}, concepts: {} };
}

export class Session {
  constructor() {
    this.pack = null;
    this.state = emptyState();
    this.participant = prefs.get('participant', '');
    this.listeners = new Set();
  }

  async open(pack) {
    this.pack = pack;
    const saved = await learnerStore.get(pack.id, this.participant);
    this.state = saved ? { ...emptyState(), ...saved } : emptyState();
    this.emit();
  }

  async setParticipant(code) {
    this.participant = (code || '').trim().slice(0, 32);
    prefs.set('participant', this.participant);
    if (this.pack) await this.open(this.pack);
  }

  defaultRung() {
    return this.state.placement ? this.state.placement.rung : 1;
  }

  rungOf(pid) {
    const r = this.state.rungs[pid];
    return RUNGS.includes(r) ? r : this.defaultRung();
  }

  /* manual = the learner chose it; the check loop's own moves never override a manual choice. */
  async setRung(pid, rung, { manual = false } = {}) {
    rung = Math.min(3, Math.max(1, Number(rung) || 1));
    if (!manual && this.state.manual[pid]) return this.rungOf(pid);
    this.state.rungs[pid] = rung;
    if (manual) this.state.manual[pid] = true;
    await this.save();
    return rung;
  }

  async clearManual(pid) {
    delete this.state.manual[pid];
    await this.save();
  }

  async setPlacement(placement) {
    this.state.placement = placement;
    await this.save();
  }

  async noteConcept(concept, { correct, diagnosis }) {
    const c = this.state.concepts[concept] || { asked: 0, correct: 0, last_diagnosis: '', status: 'open' };
    c.asked += 1;
    if (correct) c.correct += 1;
    if (diagnosis) c.last_diagnosis = diagnosis;
    if (correct && c.status === 'ok' && c.cleared_at) c.retests = (c.retests || 0) + 1;
    c.status = correct ? 'ok' : 'open';
    if (correct) c.cleared_at = new Date().toISOString();
    this.state.concepts[concept] = c;
    await this.save();
  }

  async reset() {
    this.state = emptyState();
    if (this.pack) await learnerStore.clear(this.pack.id, this.participant);
    this.emit();
  }

  async save() {
    if (this.pack) await learnerStore.put(this.pack.id, this.participant, this.state);
    this.emit();
  }

  onChange(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit() { for (const fn of this.listeners) { try { fn(this); } catch (_) { /* listener error */ } } }
}

export const session = new Session();

/* Small DOM helpers shared by the views. */
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'html') node.innerHTML = v;
    else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
    else if (k === 'dataset') Object.assign(node.dataset, v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

export function paragraphsOf(pack) {
  return (pack.sections || []).flatMap((s) => s.paragraphs || []);
}

export function paragraphById(pack, pid) {
  return paragraphsOf(pack).find((p) => p.id === pid) || null;
}

export function rungText(p, rung) {
  if (rung === 1) return p.r1 || '';
  if (rung === 2) return p.r2 || '';
  return p.source || '';
}

export function firstWords(text, n = 7) {
  const words = String(text || '').split(/\s+/).filter(Boolean);
  return words.slice(0, n).join(' ') + (words.length > n ? ' ...' : '');
}
