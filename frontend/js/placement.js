/* Placement: five English items spread across the chapter decide the starting rung.
   0-2 right starts at rung 1 (Hindi explanation), 3 at rung 2, 4-5 at rung 3 (original English).
   The learner can skip it and start at rung 1, and can change any paragraph's rung by hand later. */

import { t } from './i18n.js';
import { el, session } from './session.js';
import { logEvent } from './events.js';
import { pickPlacementItems, placementRung, optionOrder, PLACEMENT_SIZE } from './learner.js';
import { renderItem } from './check.js';
import { icon } from './icons.js';

export function placementPrompt(pack, ctx) {
  if (session.state.placement || (pack.items || []).length < 3) return null;
  return el('div', { class: 'panel placement-prompt' },
    el('h2', {}, t('placement_title')),
    el('p', { class: 'muted small', style: 'margin: var(--s2) 0 var(--s4)' }, t('placement_intro')),
    el('div', { class: 'actions' },
      el('button', { class: 'btn btn-primary', type: 'button', onclick: () => ctx.go('place') }, t('placement_start'), icon('chevron-right')),
      el('button', { class: 'btn btn-ghost', type: 'button', onclick: async () => { await session.setPlacement({ rung: 1, correct: 0, total: 0, skipped: true, at: new Date().toISOString() }); ctx.go('read'); } }, t('placement_skip'))));
}

export function renderPlacement(root, pack, ctx) {
  root.replaceChildren();
  const items = pickPlacementItems(pack.items || [], PLACEMENT_SIZE);
  if (!items.length) { root.append(el('p', { class: 'empty' }, t('no_items'))); return; }
  let i = 0;
  let correctCount = 0;
  const card = el('div', { class: 'panel check' }, el('h2', {}, t('placement_title')), el('p', { class: 'muted small', style: 'margin-top: var(--s1)' }, t('placement_running', { n: items.length })));
  root.append(card);
  const body = el('div');
  card.append(body);

  const finish = async () => {
    const rung = placementRung(correctCount, items.length);
    await session.setPlacement({ rung, correct: correctCount, total: items.length, at: new Date().toISOString() });
    body.replaceChildren(
      el('div', { class: 'placement-result' },
        el('div', { class: 'stat-grid' },
          el('div', { class: 'stat' }, el('div', { class: 'v' }, `${correctCount} / ${items.length}`), el('div', { class: 'k' }, t('correct_of'))),
          el('div', { class: 'stat' }, el('div', { class: 'v' }, `R${rung}`), el('div', { class: 'k' }, t('start_rung')))),
        el('p', {}, t(`placement_r${rung}`)),
        el('p', { class: 'small muted' }, t('placement_override_note')),
        el('div', { class: 'actions', style: 'margin-top: var(--s4)' },
          el('button', { class: 'btn btn-primary', type: 'button', onclick: () => ctx.go('read') }, icon('book'), t('tab_read')),
          el('button', { class: 'btn', type: 'button', onclick: () => ctx.go('check') }, t('tab_check'), icon('chevron-right')))));
  };

  const draw = () => {
    if (i >= items.length) { finish(); return; }
    const item = items[i];
    body.replaceChildren(
      el('div', { class: 'qbar', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': String(items.length), 'aria-valuenow': String(i + 1) }, el('span', { style: `width:${Math.round((i / items.length) * 100)}%` })),
      el('div', { class: 'check-head' }, el('b', {}, t('question_n', { i: i + 1, n: items.length })), el('span', {}, item.concept)));
    renderItem(body, item.en, { lang: 'en', order: optionOrder(item.id, item.en.options.length), answerIndex: item.answer_index, phase: t('phase_en'), onAnswer: async ({ correct, ms }) => {
      if (correct) correctCount += 1;
      await logEvent(pack.id, session.participant, { phase: 'placement', concept: item.concept, item_id: item.id, paragraph_id: item.paragraph_ids[0] || '', lang: 'en', correct, ms });
      body.append(el('div', { class: 'q-next' }, el('button', { class: 'btn btn-dark', type: 'button', onclick: () => { i += 1; draw(); } }, i + 1 < items.length ? t('next_question') : t('finish'), icon('chevron-right'))));
    } });
  };
  draw();
}
