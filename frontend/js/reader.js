/* The reading view: every paragraph at the rung the learner is on, with the other two one tap away.
   Masked spans (equations, formulae, quantities) are highlighted so a reader can see they are the
   same at every rung. Markers from the pipeline (needs review, second-model flags, unofficial
   terms) are shown, never hidden. */

import { api } from './api.js';
import { t } from './i18n.js';
import { prefs } from './store.js';
import { tts } from './speech.js';
import { el, session, rungText } from './session.js';

const RUNGS = [1, 2, 3];

function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

function termPattern(en) {
  const words = en.trim().split(/[\s-]+/).map(escapeRe);
  return new RegExp(`(?<![A-Za-z])${words.join('[\\s-]+')}(?:e?s|e)?(?![A-Za-z])`, 'gi');
}

/* Splits text into segments: {text, cls, title}. Mask texts own their characters first (longest
   first, successive occurrences for duplicates), glossary terms take what is left. */
export function segments(text, masks = [], terms = []) {
  const ranges = [];
  const taken = (a, b) => ranges.some((r) => a < r.end && b > r.start);
  const counts = new Map();
  for (const m of masks) counts.set(m.text, (counts.get(m.text) || 0) + 1);
  const spanTexts = [...counts.keys()].sort((a, b) => b.length - a.length);
  for (const s of spanTexts) {
    let from = 0;
    let left = counts.get(s);
    while (left > 0) {
      const i = text.indexOf(s, from);
      if (i < 0) break;
      if (!taken(i, i + s.length)) { ranges.push({ start: i, end: i + s.length, cls: 'k', title: t('protected_hint') }); left -= 1; }
      from = i + s.length;
    }
  }
  for (const term of terms) {
    if (!term.en) continue;
    const re = termPattern(term.en);
    let m;
    while ((m = re.exec(text))) {
      if (!taken(m.index, m.index + m[0].length)) ranges.push({ start: m.index, end: m.index + m[0].length, cls: term.official ? 'term' : 'term unofficial', title: term.hi });
      if (m[0].length === 0) re.lastIndex += 1;
    }
  }
  ranges.sort((a, b) => a.start - b.start);
  const out = [];
  let pos = 0;
  for (const r of ranges) {
    if (r.start > pos) out.push({ text: text.slice(pos, r.start) });
    out.push({ text: text.slice(r.start, r.end), cls: r.cls, title: r.title });
    pos = r.end;
  }
  if (pos < text.length) out.push({ text: text.slice(pos) });
  return out;
}

function renderText(text, p, rung) {
  const node = el('p', { class: `para rung-${rung}`, lang: rung === 1 ? 'hi' : 'en' });
  for (const seg of segments(text, p.masks || [], p.terms || [])) {
    if (!seg.cls) node.append(document.createTextNode(seg.text));
    else node.append(el('span', { class: seg.cls, title: seg.title }, seg.text));
  }
  return node;
}

export function teacherBadge(p, rung) {
  const m = p.teacher && p.teacher[String(rung)];
  if (!m) return null;
  const who = m.reviewer ? ` (${m.reviewer})` : '';
  if (m.corrected) return el('span', { class: 'badge badge-ok' }, `${t('teacher_corrected')}${who}`);
  if (m.verdict === 'ok') return el('span', { class: 'badge badge-ok' }, `${t('teacher_ok')}${who}`);
  return el('span', { class: 'badge badge-warn' }, `${t('teacher_verdict')}: ${t(`verdict_${m.verdict}`)}${who}`);
}

function markers(p) {
  const out = [];
  const teacherSeen = p.teacher && p.teacher['1'];
  if (!teacherSeen && p.checks && p.checks.status === 'needs_review') out.push(el('span', { class: 'badge badge-bad', title: t('needs_review_help') }, t('needs_review')));
  if (p.checks && p.checks.status === 'failed') out.push(el('span', { class: 'badge badge-bad' }, t('section_failed')));
  for (const rung of [1, 2]) { const b = teacherBadge(p, rung); if (b) out.push(b); }
  if (p.review_flags && p.review_flags.length) out.push(el('span', { class: 'badge badge-warn', title: t('flagged_help') }, `${t('flagged')} (${p.review_flags.length})`));
  if ((p.terms || []).some((x) => !x.official)) out.push(el('span', { class: 'badge badge-info', title: t('unofficial_help') }, t('unofficial')));
  return out;
}

function flagList(p) {
  if (!p.review_flags || !p.review_flags.length) return null;
  return el('ul', { class: 'flags' }, p.review_flags.map((f) => el('li', {},
    el('b', {}, f.kind === 'missing' ? 'missing: ' : 'unsupported: '),
    el('span', { lang: 'hi' }, f.text), f.note ? el('span', { class: 'muted' }, ` (${f.note})`) : null)));
}

function failureList(p) {
  if (p.teacher && p.teacher['1']) return null; // a teacher has read it; the pipeline's complaint is history
  if (!p.checks || !p.checks.failures || !p.checks.failures.length) return null;
  return el('details', { class: 'failures' }, el('summary', {}, `${t('check_failures')} (${p.checks.failures.length})`),
    el('ul', {}, p.checks.failures.map((f) => el('li', {}, f))));
}

function chips(p, rung) {
  const row = [];
  const terms = p.terms || [];
  if (terms.length) {
    row.push(el('div', { class: 'chips' }, el('span', { class: 'chips-label' }, t('terms_in_para')),
      terms.map((x) => el('span', { class: x.official ? 'chip' : 'chip chip-unofficial', title: x.official ? '' : t('unofficial_help') },
        el('b', {}, x.en), ' = ', el('span', { lang: 'hi' }, x.hi)))));
  }
  if (rung === 2 && p.glosses && p.glosses.length) {
    row.push(el('div', { class: 'chips' }, el('span', { class: 'chips-label' }, t('glosses')),
      p.glosses.map((g) => el('span', { class: 'chip chip-gloss' }, el('b', {}, g.word), ' = ', el('span', { lang: 'hi' }, g.hi)))));
  }
  return row;
}

let speakingPid = null;

function listenButton(p, rung, rerender) {
  const btn = el('button', { class: 'btn btn-sm', type: 'button' }, speakingPid === p.id ? t('stop') : t('listen'));
  btn.addEventListener('click', () => {
    if (!tts.supported) { toast(t('tts_unsupported')); return; }
    if (speakingPid === p.id) { tts.stop(); speakingPid = null; rerender(); return; }
    const lang = rung === 1 ? 'hi-IN' : 'en-IN';
    if (!tts.hasVoiceFor(lang)) toast(t('no_voice'));
    speakingPid = p.id;
    rerender();
    tts.speak(rungText(p, rung), lang, { onEnd: () => { if (speakingPid === p.id) { speakingPid = null; rerender(); } } });
  });
  return btn;
}

function toast(msg) { document.dispatchEvent(new CustomEvent('samajh:toast', { detail: msg })); }

export function renderParagraph(p, { onAsk } = {}) {
  const wrap = el('article', { class: 'pwrap', id: `para-${p.id}` });
  const draw = () => {
    const rung = session.rungOf(p.id);
    const text = rungText(p, rung);
    wrap.replaceChildren(...[
      el('div', { class: 'phead' },
        el('span', { class: 'pid' }, p.id),
        el('div', { class: 'rungs', role: 'tablist', 'aria-label': `${p.id} rungs` }, RUNGS.map((r) =>
          el('button', { class: 'rung', role: 'tab', type: 'button', 'aria-selected': String(r === rung), disabled: !rungText(p, r),
            title: t(`rung_${r}_long`), onclick: async () => { await session.setRung(p.id, r, { manual: true }); draw(); } }, t(`rung_${r}`)))),
        el('div', { class: 'markers' }, markers(p))),
      text ? renderText(text, p, rung) : el('p', { class: 'para muted' }, t('section_pending')),
      rung === 1 ? flagList(p) : null,
      failureList(p),
      ...chips(p, rung),
      el('div', { class: 'ptools' },
        listenButton(p, rung, draw),
        onAsk ? el('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => onAsk(p.id, rung) }, t('ask_this')) : null,
        el('span', { class: 'muted small' }, (p.masks || []).length ? t('protected_hint') : '')),
    ].filter(Boolean));
  };
  draw();
  return wrap;
}

export function renderSection(sec, opts) {
  const node = el('section', { class: 'sec', id: `sec-${sec.id}` });
  node.append(el('div', { class: 'sec-head' },
    el('h2', {}, el('span', { lang: 'hi' }, sec.heading_hi || ''), sec.heading_hi ? ' ' : '', el('span', { class: 'en' }, sec.heading_en))));
  if (sec.status === 'failed') node.append(el('p', { class: 'badge badge-bad' }, t('section_failed')), sec.error ? el('p', { class: 'muted small' }, sec.error) : null);
  else if (sec.status !== 'ready' && !(sec.paragraphs || []).some((p) => p.r1)) node.append(el('p', { class: 'muted' }, t('section_pending')));
  for (const p of sec.paragraphs || []) node.append(renderParagraph(p, opts));
  return node;
}

/* Renders all sections into root; on a re-render during processing only changed sections are replaced. */
export function renderReader(root, pack, opts = {}) {
  root.classList.add('reader');
  const seen = new Set();
  for (const sec of pack.sections || []) {
    seen.add(sec.id);
    const key = JSON.stringify([sec.status, (sec.paragraphs || []).map((p) => [p.r1 ? 1 : 0, p.checks && p.checks.status, (p.review_flags || []).length])]);
    const existing = root.querySelector(`#sec-${sec.id}`);
    if (existing && existing.dataset.key === key) continue;
    const fresh = renderSection(sec, opts);
    fresh.dataset.key = key;
    if (existing) existing.replaceWith(fresh); else root.append(fresh);
  }
  for (const stale of [...root.querySelectorAll('section.sec')]) if (!seen.has(stale.id.replace('sec-', ''))) stale.remove();
}

export function stopSpeech() { tts.stop(); speakingPid = null; }

/* Glossary tab: the chapter's terms, official ones plain, model-proposed ones marked. */
export function renderGlossary(root, pack, fileCount) {
  root.replaceChildren();
  const terms = [...(pack.glossary || [])].sort((a, b) => a.en.localeCompare(b.en));
  const search = el('input', { type: 'search', placeholder: 'search', 'aria-label': 'search terms' });
  const list = el('div', { class: 'gloss' });
  const approve = async (x, button) => {
    let reviewer = prefs.get('reviewer', '');
    if (!reviewer) { reviewer = (prompt(t('reviewer')) || '').trim(); if (!reviewer) return; prefs.set('reviewer', reviewer); }
    button.disabled = true;
    try {
      await api.approveTerm({ lang: pack.language || 'hi', en: x.en, hi: x.hi, reviewer, lesson_id: pack.id });
      x.official = true;
      for (const p of (pack.sections || []).flatMap((s) => s.paragraphs || [])) for (const u of p.terms || []) if (u.en === x.en && u.hi === x.hi) u.official = true;
      toast(t('approved'));
      draw();
    } catch (err) { button.disabled = false; toast(`${t('error_generic')}: ${err.message}`); }
  };
  const draw = () => {
    const q = search.value.trim().toLowerCase();
    list.replaceChildren(...terms.filter((x) => !q || x.en.toLowerCase().includes(q) || x.hi.includes(q)).map((x) => {
      const row = el('div', { class: 'gloss-row' }, el('span', { class: 'term-en' }, x.en), el('span', { class: 'term-hi', lang: 'hi' }, x.hi));
      if (!x.official) {
        const btn = el('button', { class: 'btn btn-sm', type: 'button', title: t('approve_term_help') }, t('approve_term'));
        btn.addEventListener('click', () => approve(x, btn));
        row.append(el('span', { class: 'row' }, el('span', { class: 'badge badge-info', title: t('unofficial_help') }, t('unofficial')), btn));
      }
      return row;
    }));
  };
  search.addEventListener('input', draw);
  root.append(el('div', { class: 'card' },
    el('h2', {}, t('glossary_title')),
    el('p', { class: 'muted' }, t('glossary_hint')),
    el('p', { class: 'small muted' }, `${terms.length} ${t('terms_in_para').toLowerCase()} · ${fileCount || 0} ${t('glossary_file')}`),
    search, list));
  draw();
}
