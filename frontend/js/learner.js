/* The learner loop as pure functions, so it can be tested with `node --test` and read in one sitting.

   Rungs: 1 Hindi explanation, 2 simplified English, 3 original English.
   Placement: five English items; 0-2 correct starts at rung 1, 3 at rung 2, 4-5 at rung 3.
   Check loop for one concept:
     English item right          -> rung for its paragraph climbs one (cap 3)
     English wrong, Hindi twin right -> language gap: show the glossed sentence, ask a sibling English item
     English wrong, Hindi twin wrong -> concept gap: show rung 1 of the paragraph and its prerequisite, re-ask
   Nothing here touches the DOM or the network. */

export const RUNG_MIN = 1;
export const RUNG_MAX = 3;
export const PLACEMENT_SIZE = 5;

export function clampRung(r) {
  const n = Number(r);
  if (!Number.isFinite(n)) return RUNG_MIN;
  return Math.min(RUNG_MAX, Math.max(RUNG_MIN, Math.round(n)));
}

/* 0-2 of 5 -> 1, 3 -> 2, 4-5 -> 3. For another total the same fractions apply (< 0.6 -> 1, < 0.8 -> 2). */
export function placementRung(correct, total = PLACEMENT_SIZE) {
  if (!total) return RUNG_MIN;
  const frac = correct / total;
  if (frac < 0.6) return 1;
  if (frac < 0.8) return 2;
  return 3;
}

/* Items a learner may be asked: a second model could answer them from their paragraphs with the same key. */
export function usableItems(items) {
  return (items || []).filter((it) => it.answerability !== 'flagged');
}

/* Picks up to n items spread across the chapter: one per section first, in chapter order, then fill. */
export function pickPlacementItems(items, n = PLACEMENT_SIZE) {
  const bySection = new Map();
  for (const it of usableItems(items)) {
    if (!bySection.has(it.section_id)) bySection.set(it.section_id, []);
    bySection.get(it.section_id).push(it);
  }
  const picked = [];
  const queues = [...bySection.values()];
  while (picked.length < n && queues.some((q) => q.length)) {
    for (const q of queues) {
      if (picked.length >= n) break;
      if (q.length) picked.push(q.shift());
    }
  }
  return picked;
}

export function nextRung(current) {
  return Math.min(RUNG_MAX, clampRung(current) + 1);
}

/* What the two answers mean. */
export function diagnose(enCorrect, hiCorrect) {
  if (enCorrect) return '';
  return hiCorrect ? 'language' : 'concept';
}

/* An answer is true (right), false (wrong) or 'unknown' (the learner chose "I don't know" rather than
   guess). A guess that happens to be wrong and an honest "I don't know" both lead to the Hindi twin,
   but only a wrong answer in Hindi is called a concept gap; "I don't know" in Hindi is recorded as
   'unknown', not as evidence either way. */
export function afterEnglish(result, rungBefore) {
  const before = clampRung(rungBefore);
  return result === true ? { next: 'done', rung_after: nextRung(before) } : { next: 'hindi', rung_after: before };
}

/* After the Hindi twin: a language gap gets a glossed sentence and a sibling item; a concept gap gets
   rung 1 of the paragraph and its prerequisite, then the same item again. The rung does not move on a
   language gap; on a concept gap or an unknown it goes to rung 1 so the next reading is the explanation. */
export function afterHindi(result, rungBefore) {
  const before = clampRung(rungBefore);
  if (result === true) return { next: 'sibling', diagnosis: 'language', rung_after: before };
  if (result === 'unknown') return { next: 'remediate', diagnosis: 'unknown', rung_after: RUNG_MIN };
  return { next: 'remediate', diagnosis: 'concept', rung_after: RUNG_MIN };
}

/* After the sibling English item (language gap path): right means the concept was there all along, so
   climb; wrong means stay. After the re-ask (concept gap path): right means the concept is now there,
   stay at rung 1 for this reading; wrong means it stays open. */
export function afterSibling(correct, rungBefore) {
  const before = clampRung(rungBefore);
  return { next: 'done', rung_after: correct ? nextRung(before) : before, concept_ok: correct };
}

export function afterReask(correct) {
  return { next: 'done', rung_after: RUNG_MIN, concept_ok: correct };
}

/* A stable option order per item id so the Hindi twin shows the same order as its English item. */
export function optionOrder(itemId, count = 4) {
  let h = 2166136261;
  for (const ch of String(itemId)) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; }
  const order = [...Array(count).keys()];
  for (let i = count - 1; i > 0; i -= 1) {
    h = (Math.imul(h, 1103515245) + 12345) >>> 0;
    const j = h % (i + 1);
    [order[i], order[j]] = [order[j], order[i]];
  }
  return order;
}

export const RETEST_AFTER_MS = 20 * 60 * 60 * 1000; // a cleared concept comes back after about a day

/* A cleared concept is due for a retest once enough time has passed since it was cleared. */
export function isDue(record, now = Date.now()) {
  if (!record || record.status !== 'ok') return false;
  if (!record.cleared_at) return true; // cleared before retests existed
  return now - Date.parse(record.cleared_at) >= RETEST_AFTER_MS;
}

/* Open concepts first, then cleared ones that are due for a retest, then the rest, each in chapter
   order. The caller can stop after the open and due ones. */
export function orderItems(items, concepts = {}, now = Date.now()) {
  const open = [];
  const due = [];
  const rest = [];
  for (const it of usableItems(items)) {
    const record = concepts[it.concept];
    if (!record || record.status !== 'ok') open.push(it);
    else if (isDue(record, now)) due.push(it);
    else rest.push(it);
  }
  return [...open, ...due, ...rest];
}

/* How many items at the front of orderItems() are open or due. */
export function countDue(items, concepts = {}, now = Date.now()) {
  return usableItems(items).filter((it) => { const r = concepts[it.concept]; return !r || r.status !== 'ok' || isDue(r, now); }).length;
}

/* Summary for the progress map: per paragraph, the rung and the concept diagnoses that touched it. */
export function progressRows(pack, state) {
  const rows = [];
  for (const sec of pack.sections || []) {
    for (const p of sec.paragraphs || []) {
      const items = (pack.items || []).filter((it) => (it.paragraph_ids || []).includes(p.id));
      const concepts = items.map((it) => ({ concept: it.concept, ...(state.concepts[it.concept] || { asked: 0, correct: 0, last_diagnosis: '', status: 'new' }) }));
      const explicit = state.rungs[p.id];
      rows.push({
        pid: p.id,
        section: sec.heading_en,
        rung: explicit !== undefined ? clampRung(explicit) : (state.placement ? state.placement.rung : RUNG_MIN),
        manual: Boolean(state.manual[p.id]),
        concepts,
        language: concepts.filter((c) => c.last_diagnosis === 'language').length,
        concept: concepts.filter((c) => c.last_diagnosis === 'concept').length,
        unknown: concepts.filter((c) => c.last_diagnosis === 'unknown').length,
        needs_review: Boolean(p.checks && p.checks.status === 'needs_review'),
      });
    }
  }
  return rows;
}
