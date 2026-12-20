/* The progress map: one row per paragraph with its rung, whether the learner set it by hand, and
   the language and concept gaps the check found on it. A select per row overrides the rung; "auto"
   hands it back to the check loop. Also shows how many answers are still waiting to sync. */

import { t } from './i18n.js';
import { el, session } from './session.js';
import { progressRows } from './learner.js';
import { pendingCount, localCount, sync, onSync } from './events.js';
import { icon } from './icons.js';

function rungBar(rung) {
  return el('span', { class: 'rungbar', 'aria-label': `${t('rung_short')} ${rung}` }, [1, 2, 3].map((r) => el('span', { class: `rb${r <= rung ? ' on' : ''}${r === rung ? ' now' : ''}` }, String(r))));
}

export function renderProgress(root, pack, ctx) {
  root.replaceChildren();
  const state = session.state;
  const rows = progressRows(pack, state);
  const counts = { 1: 0, 2: 0, 3: 0 };
  for (const r of rows) counts[r.rung] += 1;
  const concepts = Object.entries(state.concepts);

  const syncLine = el('div', { class: 'small muted sync-line' });
  const drawSync = async () => {
    const n = await pendingCount();
    const kept = await localCount(pack.id);
    syncLine.replaceChildren(...[el('span', {}, n ? t('pending_events', { n }) : t('all_synced')), n ? el('button', { class: 'btn btn-sm', type: 'button', onclick: () => sync().then(drawSync) }, icon('refresh'), t('sync_now')) : null, kept ? el('span', { class: 'muted' }, t('kept_local', { n: kept })) : null].filter(Boolean));
  };
  drawSync();
  const off = onSync(() => drawSync());

  const placement = state.placement
    ? (state.placement.skipped ? t('placement_skipped') : t('placement_summary', { c: state.placement.correct, n: state.placement.total, r: state.placement.rung }))
    : t('placement_none');

  root.append(el('div', { class: 'panel' },
    el('div', { class: 'panel-head' }, el('div', {}, el('h2', {}, t('progress_title')), el('p', { class: 'small muted' }, t('progress_intro')))),
    el('div', { class: 'stat-grid' },
      [1, 2, 3].map((r) => el('div', { class: 'stat' }, el('div', { class: 'v' }, String(counts[r])), el('div', { class: 'k' }, t(`rung_${r}_long`)))),
      el('div', { class: 'stat' }, el('div', { class: 'v' }, String(concepts.filter(([, c]) => c.status === 'ok').length)), el('div', { class: 'k' }, `${t('concepts_ok')} / ${concepts.length}`))),
    el('div', { class: 'row small' }, el('span', {}, placement), state.placement ? el('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => ctx.go('place') }, icon('refresh'), t('placement_redo')) : null),
    syncLine,
    el('div', { class: 'actions', style: 'margin-top: var(--s4); padding-top: var(--s3); border-top: 1px solid var(--line)' },
      el('button', { class: 'btn btn-sm btn-ghost btn-danger', type: 'button', onclick: async () => { if (confirm(t('confirm_reset'))) { await session.reset(); renderProgress(root, pack, ctx); } } }, icon('trash'), t('reset_progress')),
      el('a', { class: 'btn btn-sm btn-ghost', href: `#/lesson/${pack.id}/pilot` }, icon('list'), t('pilot_link')))));

  let currentSection = null;
  let list = null;
  for (const r of rows) {
    if (r.section !== currentSection) {
      currentSection = r.section;
      list = el('div', { class: 'panel progress-section' }, el('h3', {}, r.section));
      root.append(list);
    }
    const sel = el('select', { 'aria-label': `${r.pid} ${t('rung_short')}` },
      el('option', { value: 'auto', selected: !r.manual || null }, t('rung_auto')),
      [1, 2, 3].map((n) => el('option', { value: String(n), selected: r.manual && r.rung === n ? true : null }, t(`rung_${n}`))));
    sel.addEventListener('change', async () => {
      if (sel.value === 'auto') { await session.clearManual(r.pid); } else { await session.setRung(r.pid, Number(sel.value), { manual: true }); }
      renderProgress(root, pack, ctx);
    });
    list.append(el('div', { class: 'progress-row' },
      el('a', { class: 'pid', href: `#/lesson/${pack.id}/read?pid=${r.pid}` }, r.pid),
      rungBar(r.rung),
      el('div', { class: 'markers' },
        r.manual ? el('span', { class: 'badge badge-outline' }, t('manual')) : null,
        r.language ? el('span', { class: 'badge badge-info' }, `${r.language} ${t('diag_language_short')}`) : null,
        r.concept ? el('span', { class: 'badge badge-warn' }, `${r.concept} ${t('diag_concept_short')}`) : null,
        r.unknown ? el('span', { class: 'badge' }, `${r.unknown} ${t('diag_unknown_short')}`) : null,
        r.needs_review ? el('span', { class: 'badge badge-bad' }, t('needs_review')) : null),
      sel));
  }

  if (concepts.length) {
    root.append(el('div', { class: 'panel progress-section' }, el('h3', {}, t('concepts_title')),
      el('div', { class: 'gloss' }, concepts.map(([name, c]) => el('div', { class: 'gloss-row' },
        el('span', { class: 'term-en' }, name),
        el('span', { class: 'small muted' }, `${c.correct}/${c.asked} ${t('correct_of').toLowerCase()}`),
        el('span', { class: `badge ${c.status === 'ok' ? 'badge-ok' : c.last_diagnosis === 'concept' ? 'badge-warn' : c.last_diagnosis === 'language' ? 'badge-info' : ''}` }, c.status === 'ok' ? t('verdict_ok') : c.last_diagnosis ? t(`diag_${c.last_diagnosis}`) : t('status_open')))))));
  }
  root.addEventListener('DOMNodeRemoved', off, { once: true });
}
