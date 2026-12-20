/* The bilingual check loop. One concept at a time:
     English item -> right: the paragraph's rung climbs one
                  -> wrong: the same item in Hindi
     Hindi twin   -> right: language gap. The glossed sentence, then a sibling English item.
                  -> wrong: concept gap. Rung 1 of the paragraph and of its prerequisite, then the same item again.
   Every answer is an event: on the device first, synced when there is a connection. */

import { t } from './i18n.js';
import { el, session, paragraphById } from './session.js';
import { logEvent } from './events.js';
import { afterEnglish, afterHindi, afterSibling, afterReask, optionOrder, orderItems, countDue, isDue } from './learner.js';
import { renderParagraph } from './reader.js';
import { icon } from './icons.js';

/* Renders one multiple-choice item. onAnswer({correct, unknown, ms, picked}) fires once, after submit
   or after "I don't know". With dontKnow: false the button is left out (pilot items). */
export function renderItem(container, text, { lang, order, answerIndex, onAnswer, phase = '', dontKnow = true }) {
  const name = `opt-${Math.random().toString(36).slice(2, 8)}`;
  const started = performance.now();
  const opts = el('div', { class: 'opts', role: 'radiogroup' }, order.map((orig, k) =>
    el('label', { dataset: { orig: String(orig) } }, el('input', { type: 'radio', name, value: String(orig) }), el('span', { class: 'opt-letter', 'aria-hidden': 'true' }, 'ABCD'[k]), el('span', { lang }, text.options[orig]))));
  const submit = el('button', { class: 'btn btn-primary', type: 'button' }, icon('check'), t('submit_answer'));
  const skip = dontKnow ? el('button', { class: 'btn btn-ghost', type: 'button' }, t('dont_know')) : null;
  const feedback = el('div', { class: 'feedback', 'aria-live': 'polite' });
  const card = el('div', { class: 'q' },
    phase ? el('div', { class: 'q-phase' }, phase) : null,
    el('p', { class: 'qt', lang }, text.stem),
    opts, el('div', { class: 'row' }, submit, skip), feedback);
  const finish = (pickedIndex, unknown) => {
    const correct = !unknown && pickedIndex === answerIndex;
    card.querySelectorAll('input').forEach((i) => { i.disabled = true; });
    submit.disabled = true;
    if (skip) skip.disabled = true;
    for (const label of opts.children) {
      const orig = Number(label.dataset.orig);
      if (orig === answerIndex) label.classList.add('correct');
      else if (orig === pickedIndex) label.classList.add('wrong');
    }
    feedback.className = `feedback ${correct ? 'ok' : unknown ? 'muted' : 'bad'}`;
    feedback.replaceChildren(el('b', {}, correct ? t('correct') : unknown ? t('unknown_noted') : t('wrong')), ' ', el('span', { lang }, text.explanation || ''));
    onAnswer({ correct, unknown, ms: Math.round(performance.now() - started), picked: pickedIndex });
  };
  submit.addEventListener('click', () => {
    const picked = card.querySelector(`input[name="${name}"]:checked`);
    if (!picked) return;
    finish(Number(picked.value), false);
  });
  if (skip) skip.addEventListener('click', () => finish(-1, true));
  container.append(card);
  return card;
}

/* The English stem as tappable words: a learner marks the words that blocked them. Each tap is a
   'blocker' event, so the pilot can list which English words stand between students and the concept. */
function tappableStem(stem, onTap) {
  const node = el('p', { class: 'qt tappable', lang: 'en' });
  const tapped = new Set();
  for (const token of stem.split(/(\s+)/)) {
    if (!token.trim()) { node.append(document.createTextNode(token)); continue; }
    const word = token.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, '').toLowerCase();
    if (!word) { node.append(document.createTextNode(token)); continue; }
    const btn = el('button', { class: 'word', type: 'button', 'aria-pressed': 'false' }, token);
    btn.addEventListener('click', () => {
      if (tapped.has(word)) return;
      tapped.add(word);
      btn.setAttribute('aria-pressed', 'true');
      onTap(word);
    });
    node.append(btn);
  }
  return node;
}

function rungNote(pid, before, after) {
  if (before === after) return el('p', { class: 'small muted' }, t('rung_same', { pid, rung: after }));
  return el('p', { class: 'small rung-note' }, t('rung_moved', { pid, before, after }));
}

export function renderCheck(root, pack, ctx, { all = false } = {}) {
  root.replaceChildren();
  const ordered = orderItems(pack.items || [], session.state.concepts);
  const dueCount = countDue(pack.items || [], session.state.concepts);
  const items = all || dueCount === 0 ? ordered : ordered.slice(0, dueCount);
  if (!items.length) { root.append(el('p', { class: 'empty' }, t('no_items'))); return; }
  const totals = { asked: 0, climbed: 0, language: 0, concept: 0, unknown: 0, retests: 0 };
  let i = 0;

  const log = (fields) => logEvent(pack.id, session.participant, fields);

  const header = (item, step) => {
    const pid = item.paragraph_ids[0];
    const retest = isDue(session.state.concepts[item.concept]);
    if (retest) totals.retests += 1;
    return el('div', {},
      el('div', { class: 'qbar', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': String(items.length), 'aria-valuenow': String(i + 1), 'aria-label': t('question_n', { i: i + 1, n: items.length }) },
        el('span', { style: `width:${Math.round((i / items.length) * 100)}%` })),
      el('div', { class: 'check-head' },
        el('b', {}, t('question_n', { i: i + 1, n: items.length })),
        el('span', {}, item.concept),
        retest ? el('span', { class: 'badge badge-ok', title: t('retest_help') }, t('retest')) : null,
        el('span', { class: 'faint' }, `${pid} · ${t('rung_short')} ${session.rungOf(pid)}`),
        step ? el('span', { class: 'badge badge-warn' }, step) : null));
  };

  const nextButton = () => el('div', { class: 'q-next' }, el('button', { class: 'btn btn-dark', type: 'button', onclick: () => { i += 1; draw(); } }, i + 1 < items.length ? t('next_question') : t('finish'), icon('chevron-right')));

  const finish = () => {
    root.replaceChildren(el('div', { class: 'panel check done-card' },
      el('h2', {}, t('check_done')),
      el('div', { class: 'stat-grid' },
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.asked)), el('div', { class: 'k' }, t('answered'))),
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.climbed)), el('div', { class: 'k' }, t('climbed'))),
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.language)), el('div', { class: 'k' }, t('diag_language_short'))),
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.concept)), el('div', { class: 'k' }, t('diag_concept_short'))),
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.unknown)), el('div', { class: 'k' }, t('diag_unknown_short'))),
        el('div', { class: 'stat' }, el('div', { class: 'v' }, String(totals.retests)), el('div', { class: 'k' }, t('retests')))),
      el('p', { class: 'muted' }, t('check_done_note')),
      el('p', { class: 'small muted' }, t('retest_note')),
      el('div', { class: 'actions', style: 'margin-top: var(--s4)' },
        el('button', { class: 'btn btn-primary', type: 'button', onclick: () => ctx.go('progress') }, t('tab_progress'), icon('chevron-right')),
        el('button', { class: 'btn', type: 'button', onclick: () => ctx.go('read') }, icon('book'), t('tab_read')),
        el('button', { class: 'btn btn-ghost', type: 'button', onclick: () => renderCheck(root, pack, ctx, { all: true }) }, icon('refresh'), t('again_all')))));
  };

  const draw = () => {
    if (i >= items.length) { finish(); return; }
    const item = items[i];
    const pids = item.paragraph_ids.length ? item.paragraph_ids : [];
    const pid = pids[0] || '';
    const order = optionOrder(item.id, item.en.options.length);
    const rungBefore = session.rungOf(pid);
    root.replaceChildren();
    const card = el('div', { class: 'panel check' }, header(item));
    root.append(card);
    const body = el('div');
    card.append(body);

    const askEnglish = () => {
      renderItem(body, item.en, { lang: 'en', order, answerIndex: item.answer_index, phase: t('phase_en'), onAnswer: async ({ correct, unknown, ms }) => {
        totals.asked += 1;
        const res = afterEnglish(unknown ? 'unknown' : correct, rungBefore);
        await log({ concept: item.concept, item_id: item.id, paragraph_id: pid, lang: 'en', correct, unknown, ms, rung_before: rungBefore, rung_after: res.rung_after });
        if (correct) {
          for (const p of pids) await session.setRung(p, res.rung_after);
          await session.noteConcept(item.concept, { correct: true });
          if (session.rungOf(pid) > rungBefore) totals.climbed += 1;
          body.append(rungNote(pid, rungBefore, session.rungOf(pid)), nextButton());
        } else {
          body.append(el('p', { class: 'step-note' }, t('hi_twin_intro')));
          askHindi();
        }
      } });
    };

    const askHindi = () => {
      renderItem(body, item.hi, { lang: 'hi', order, answerIndex: item.answer_index, phase: t('phase_hi'), onAnswer: async ({ correct, unknown, ms }) => {
        totals.asked += 1;
        const res = afterHindi(unknown ? 'unknown' : correct, rungBefore);
        await log({ concept: item.concept, item_id: item.id, paragraph_id: pid, lang: 'hi', correct, unknown, ms, rung_before: rungBefore, rung_after: res.rung_after, diagnosis: res.diagnosis });
        await session.noteConcept(item.concept, { correct: false, diagnosis: res.diagnosis });
        if (res.diagnosis === 'language') { totals.language += 1; showLanguageGap(); return; }
        totals[res.diagnosis === 'unknown' ? 'unknown' : 'concept'] += 1;
        for (const p of pids) await session.setRung(p, res.rung_after);
        showConceptGap(res.diagnosis === 'unknown');
      } });
    };

    const showLanguageGap = () => {
      const p = paragraphById(pack, pid);
      body.append(el('div', { class: 'diag diag-language' },
        el('h3', {}, t('diag_language')),
        el('p', {}, t('diag_language_note')),
        el('p', { class: 'small muted' }, t('tap_blockers')),
        el('div', { class: 'glossed' },
          tappableStem(item.en.stem, (word) => log({ phase: 'blocker', concept: item.concept, item_id: item.id, paragraph_id: pid, lang: 'en', correct: false, detail: word })),
          el('p', { lang: 'hi', class: 'muted' }, item.hi.stem)),
        p && p.terms && p.terms.length ? el('div', { class: 'terms-line' }, el('span', { class: 'lab' }, t('terms_in_para')), p.terms.map((x) => el('span', { class: 'term-pair' }, el('b', {}, x.en), ' · ', el('span', { lang: 'hi' }, x.hi)))) : null,
        el('button', { class: 'btn btn-dark', type: 'button', onclick: (e) => { e.currentTarget.disabled = true; body.append(el('p', { class: 'step-note' }, t('sibling_intro'))); askSibling(); } }, t('continue'), icon('chevron-right'))));
    };

    const askSibling = () => {
      const sib = { stem: item.sibling.stem, options: item.sibling.options, explanation: item.sibling.explanation };
      renderItem(body, sib, { lang: 'en', order: optionOrder(`${item.id}s`, sib.options.length), answerIndex: item.sibling_answer_index, phase: t('phase_sibling'), onAnswer: async ({ correct, ms }) => {
        totals.asked += 1;
        const res = afterSibling(correct, rungBefore);
        await log({ concept: item.concept, item_id: `${item.id}s`, paragraph_id: pid, lang: 'en', correct, ms, rung_before: rungBefore, rung_after: res.rung_after });
        if (correct) for (const p of pids) await session.setRung(p, res.rung_after);
        await session.noteConcept(item.concept, { correct });
        if (session.rungOf(pid) > rungBefore) totals.climbed += 1;
        body.append(rungNote(pid, rungBefore, session.rungOf(pid)), nextButton());
      } });
    };

    const showConceptGap = (unsure = false) => {
      const p = paragraphById(pack, pid);
      const dep = item.depends_on ? paragraphById(pack, item.depends_on) : null;
      const box = el('div', { class: 'diag diag-concept' },
        el('h3', {}, unsure ? t('diag_unknown') : t('diag_concept')),
        el('p', {}, unsure ? t('diag_unknown_note') : t('diag_concept_note')));
      if (dep) box.append(el('div', { class: 'lab' }, t('prerequisite')), renderParagraph(dep));
      if (p) box.append(el('div', { class: 'lab' }, t('this_paragraph')), renderParagraph(p));
      box.append(el('button', { class: 'btn btn-dark', type: 'button', onclick: (e) => { e.currentTarget.disabled = true; body.append(el('p', { class: 'step-note' }, t('reask_intro'))); askAgain(); } }, icon('refresh'), t('try_again')));
      body.append(box);
    };

    const askAgain = () => {
      renderItem(body, item.en, { lang: 'en', order, answerIndex: item.answer_index, phase: t('phase_reask'), onAnswer: async ({ correct, ms }) => {
        totals.asked += 1;
        const res = afterReask(correct);
        await log({ concept: item.concept, item_id: item.id, paragraph_id: pid, lang: 'en', correct, ms, rung_before: session.rungOf(pid), rung_after: res.rung_after });
        await session.noteConcept(item.concept, { correct });
        body.append(el('p', { class: 'small muted' }, correct ? t('reask_right') : t('reask_wrong')), nextButton());
      } });
    };

    askEnglish();
  };

  draw();
}
