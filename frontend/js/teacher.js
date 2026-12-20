/* Teacher review: read each generated rung against the original and record ok / minor / wrong.
   Paragraphs the pipeline marked come first. The latest verdict per paragraph and rung is what the
   server counts; that count is the correction rate we report, nothing softer. */

import { api } from './api.js';
import { t } from './i18n.js';
import { prefs } from './store.js';
import { el, paragraphsOf } from './session.js';
import { teacherBadge } from './reader.js';
import { icon } from './icons.js';

function order(p) {
  if (p.checks && (p.checks.status === 'needs_review' || p.checks.status === 'failed')) return 0;
  if (p.review_flags && p.review_flags.length) return 1;
  if ((p.terms || []).some((x) => !x.official)) return 2;
  if (p.checks && p.checks.status === 'retried') return 3;
  return 4;
}

function statCard(pack) {
  const s = pack.stats || {};
  const u = pack.usage || {};
  const cells = [
    [t('paragraphs'), s.paragraphs ?? 0],
    ['ok first try', s.checks_ok_first_try ?? 0],
    ['ok after retry', s.checks_ok_after_retry ?? 0],
    [t('needs_review'), s.needs_review ?? 0],
    [t('flagged'), s.review_flags ?? 0],
    [t('unofficial'), s.unofficial_terms ?? 0],
    [t('items'), s.items ?? 0],
    [t('items_flagged'), s.items_flagged ?? 0],
    [t('reviewed'), s.teacher_reviewed ?? 0],
    [t('teacher_corrected'), s.teacher_corrected ?? 0],
  ];
  if (u.calls) cells.push([t('cost'), `₹${(u.estimated_inr ?? 0).toFixed(2)}`], [t('seconds'), `${Math.round(u.seconds || 0)} s`]);
  const tone = (k, v) => (v && (k === t('needs_review') || k === t('items_flagged')) ? ' stat-bad' : v && (k === t('flagged') || k === t('unofficial')) ? ' stat-warn' : '');
  return el('div', { class: 'stat-grid cols-6' }, cells.map(([k, v]) => el('div', { class: `stat${tone(k, v)}` }, el('div', { class: 'v' }, String(v)), el('div', { class: 'k' }, k))));
}

export async function renderReview(root, pack) {
  root.replaceChildren();
  let reviews = { reviews: [], counts: { ok: 0, minor: 0, wrong: 0, reviewed: 0 } };
  try { reviews = await api.reviews(pack.id); } catch (_) { /* offline: verdicts cannot be saved */ }
  const latest = new Map();
  for (const r of reviews.reviews) latest.set(`${r.paragraph_id}:${r.rung}`, r);

  const reviewer = el('input', { type: 'text', id: 'reviewer', value: prefs.get('reviewer', ''), maxlength: 32, autocomplete: 'off' });
  reviewer.addEventListener('change', () => prefs.set('reviewer', reviewer.value.trim()));

  const counts = el('p', { class: 'small muted', style: 'min-height: var(--control); display: flex; align-items: center' });
  const drawCounts = (c) => { counts.textContent = `ok ${c.ok} · minor ${c.minor} · wrong ${c.wrong} · ${c.reviewed} ${t('reviewed')}`; };
  drawCounts(reviews.counts);

  const head = el('div', { class: 'panel' },
    el('div', { class: 'panel-head' }, el('div', {}, el('h2', {}, t('review_title')), el('p', { class: 'small muted' }, t('review_intro')))),
    el('div', { class: 'model-line' }, el('span', {}, `${t('model_badge')}: `, el('b', {}, pack.model)), el('span', {}, 'review: ', el('b', {}, pack.review_model)), el('span', {}, el('b', {}, pack.provider))),
    statCard(pack),
    el('div', { class: 'field-row' }, el('label', { class: 'field', for: 'reviewer' }, el('span', {}, t('reviewer')), reviewer), el('div', { class: 'field' }, el('span', { class: 'field-label' }, t('review_counts')), counts)));
  root.append(head);

  const flaggedItems = (pack.items || []).filter((it) => it.answerability === 'flagged');
  if (flaggedItems.length) {
    root.append(el('div', { class: 'panel review-card' }, el('h3', {}, t('flagged_items_title')), el('p', { class: 'muted small' }, t('flagged_items_help')),
      el('ul', { class: 'flags' }, flaggedItems.map((it) => el('li', {}, el('b', {}, `${it.id} · ${it.concept}: `), it.en.stem, ' ', el('span', { class: 'muted' }, (it.problems || []).join('; ')))))));
  }

  const paras = paragraphsOf(pack).filter((p) => p.r1).map((p, i) => ({ p, i })).sort((a, b) => order(a.p) - order(b.p) || a.i - b.i);
  for (const { p } of paras) {
    const card = el('div', { class: 'panel review-card', id: `review-${p.id}` });
    card.append(el('div', { class: 'phead' }, el('span', { class: 'pid' }, p.id),
      el('div', { class: 'markers' },
        p.checks && p.checks.status === 'needs_review' ? el('span', { class: 'badge badge-bad' }, t('needs_review')) : null,
        p.checks && p.checks.status === 'retried' ? el('span', { class: 'badge badge-outline' }, 'retried') : null,
        p.review_flags && p.review_flags.length ? el('span', { class: 'badge badge-warn' }, `${t('flagged')} (${p.review_flags.length})`) : null,
        (p.terms || []).some((x) => !x.official) ? el('span', { class: 'badge badge-outline' }, t('unofficial')) : null)));
    const compare = el('div', { class: 'compare' });
    const left = el('div', {}, el('div', { class: 'source' }, el('span', { class: 'lab' }, t('source_label')), p.source));
    const right = el('div', {});
    compare.append(left, right);
    card.append(compare);
    if (p.review_flags && p.review_flags.length) left.append(el('ul', { class: 'flags' }, p.review_flags.map((f) => el('li', {}, el('b', {}, `${f.kind}: `), el('span', { lang: 'hi' }, f.text), f.note ? ` (${f.note})` : ''))));
    if (p.checks && p.checks.failures && p.checks.failures.length) left.append(el('ul', { class: 'flags' }, p.checks.failures.map((f) => el('li', {}, f))));
    for (const rung of [1, 2]) {
      const text = rung === 1 ? p.r1 : p.r2;
      if (!text) continue;
      const prev = latest.get(`${p.id}:${rung}`);
      const name = `verdict-${p.id}-${rung}`;
      const radios = ['ok', 'minor', 'wrong'].map((v) => el('label', {}, el('input', { type: 'radio', name, value: v, checked: prev && prev.verdict === v ? true : null }), t(`verdict_${v}`)));
      const correction = el('textarea', { rows: 2, placeholder: t('correction'), 'aria-label': t('correction') }, prev ? prev.correction : '');
      const applyBox = el('input', { type: 'checkbox' });
      const applyLabel = el('label', { class: 'check-label small' }, applyBox, t('apply_correction'));
      const status = el('div', { class: 'small muted' }, prev ? `${t('saved')}: ${prev.verdict}${prev.reviewer ? ` (${prev.reviewer})` : ''}` : '');
      const rungText = el('p', { class: `para rung-${rung}`, lang: rung === 1 ? 'hi' : 'en' }, text);
      const markRow = el('div', { class: 'markers' }, teacherBadge(p, rung));
      const save = el('button', { class: 'btn btn-sm btn-primary', type: 'button' }, icon('check'), t('save_verdict'));
      save.addEventListener('click', async () => {
        const picked = card.querySelector(`input[name="${name}"]:checked`);
        if (!picked) return;
        save.disabled = true;
        try {
          const apply = applyBox.checked && picked.value !== 'ok' && correction.value.trim().length > 0;
          const res = await api.addReview(pack.id, { paragraph_id: p.id, rung, reviewer: reviewer.value.trim(), verdict: picked.value, correction: correction.value, apply });
          status.replaceChildren(`${t('saved')}: ${picked.value}`);
          if (res.applied) {
            p.r1 = res.paragraph.r1; p.r2 = res.paragraph.r2; p.teacher = res.paragraph.teacher;
            rungText.textContent = rung === 1 ? p.r1 : p.r2;
            const failures = (res.paragraph.teacher[String(rung)] || {}).check_failures || [];
            status.replaceChildren(...[t('applied'), failures.length ? el('div', {}, t('correction_checks'), el('ul', {}, failures.map((f) => el('li', {}, f)))) : null].filter(Boolean));
          } else if (res.paragraph) { p.teacher = res.paragraph.teacher; }
          markRow.replaceChildren(teacherBadge(p, rung));
          drawCounts(res.counts);
        } catch (err) {
          status.textContent = err.offline ? t('ask_offline') : `${t('error_generic')}: ${err.message}`;
        } finally { save.disabled = false; }
      });
      right.append(el('div', { class: 'review-rung' },
        el('div', { class: 'row row-between' }, el('span', { class: 'lab', style: 'margin: 0' }, t(`rung_${rung}_long`)), markRow),
        rungText,
        el('div', { class: 'verdict-row' }, el('div', { class: 'choice' }, radios)),
        correction,
        applyLabel,
        el('div', { class: 'row', style: 'margin-top: var(--s3)' }, save, status)));
    }
    root.append(card);
  }
}
