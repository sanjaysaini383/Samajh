/* The reading view: every paragraph at the rung the learner is on, with the other two one tap away.
   Masked spans (equations, formulae, quantities) are highlighted so a reader can see they are the
   same at every rung. Markers from the pipeline (needs review, second-model flags, unofficial
   terms) are shown, never hidden. */

import { api } from './api.js';
import { t } from './i18n.js';
import { prefs } from './store.js';
import { tts } from './speech.js';
import { icon } from './icons.js';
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
  if ((p.terms || []).some((x) => !x.official)) out.push(el('span', { class: 'badge badge-outline', title: t('unofficial_help') }, t('unofficial')));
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
  return el('details', { class: 'failures plain' }, el('summary', {}, `${t('check_failures')} (${p.checks.failures.length})`),
    el('ul', {}, p.checks.failures.map((f) => el('li', {}, f))));
}

function pairLine(label, pairs, cls = '') {
  return el('div', { class: 'terms-line' }, el('span', { class: 'lab' }, label),
    pairs.map((x) => el('span', { class: `term-pair ${cls}${x.official === false ? ' unofficial' : ''}`, title: x.official === false ? t('unofficial_help') : '' },
      el('b', {}, x.en || x.word), ' · ', el('span', { lang: 'hi' }, x.hi))));
}

function chips(p, rung) {
  const row = [];
  const terms = p.terms || [];
  if (terms.length) row.push(pairLine(t('terms_in_para'), terms));
  if (rung === 2 && p.glosses && p.glosses.length) row.push(pairLine(t('glosses'), p.glosses.map((g) => ({ ...g, official: true }))));
  return row;
}

let speakingPid = null;

function listenButton(p, rung, rerender) {
  const on = speakingPid === p.id;
  const btn = el('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-pressed': String(on) }, icon(on ? 'square' : 'volume'), on ? t('stop') : t('listen'));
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
  let drawn = false;
  const draw = () => {
    const rung = session.rungOf(p.id);
    const text = rungText(p, rung);
    const body = text ? renderText(text, p, rung) : el('p', { class: 'para pending' }, t('section_pending'));
    if (drawn) body.classList.add('swap'); // a rung change eases the new text in; the first draw does not
    drawn = true;
    wrap.replaceChildren(...[
      el('div', { class: 'phead' },
        el('span', { class: 'pid' }, p.id),
        el('div', { class: 'rungs' },
          el('div', { class: 'seg', role: 'tablist', 'aria-label': `${p.id} ${t('rung_short')}` }, RUNGS.map((r) =>
            el('button', { role: 'tab', type: 'button', 'aria-selected': String(r === rung), disabled: !rungText(p, r),
              title: t(`rung_${r}_long`), onclick: async () => { await session.setRung(p.id, r, { manual: true }); draw(); } }, `R${r}`))),
          el('span', { class: 'rung-name' }, t(`rung_${rung}_name`))),
        el('div', { class: 'markers' }, markers(p))),
      body,
      rung === 1 ? flagList(p) : null,
      failureList(p),
      ...chips(p, rung),
      el('div', { class: 'ptools' },
        listenButton(p, rung, draw),
        onAsk ? el('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => onAsk(p.id, rung) }, icon('ask'), t('ask_this')) : null),
    ].filter(Boolean));
  };
  draw();
  return wrap;
}

function sectionHeading(sec) {
  const hi = (sec.heading_hi || '').trim();
  const en = (sec.heading_en || '').trim();
  if (!hi) return el('h2', {}, en);
  const h = el('h2', {}, el('span', { lang: 'hi' }, hi));
  if (en && !hi.toLowerCase().includes(en.toLowerCase())) h.append(el('span', { class: 'en' }, en));
  return h;
}

export function renderSection(sec, opts) {
  const node = el('section', { class: 'sec', id: `sec-${sec.id}` });
  node.append(el('div', { class: 'sec-head' }, sectionHeading(sec)));
  if (sec.status === 'failed') node.append(el('div', { class: 'notice notice-bad' }, icon('alert'), el('span', {}, t('section_failed'), sec.error ? el('span', { class: 'muted small' }, ` ${sec.error}`) : null)));
  else if (sec.status !== 'ready' && !(sec.paragraphs || []).some((p) => p.r1)) node.append(el('p', { class: 'para pending' }, t('section_pending')));
  for (const p of sec.paragraphs || []) node.append(renderParagraph(p, opts));
  return node;
}

function legend(pack) {
  const hasMasks = (pack.sections || []).some((s) => (s.paragraphs || []).some((p) => (p.masks || []).length));
  return el('div', { class: 'rung-legend' },
    RUNGS.map((r) => el('span', {}, el('b', {}, `R${r}`), ' ', t(`rung_${r}_name`))),
    hasMasks ? el('span', { class: 'k' }, t('protected_hint')) : null);
}

function rail(pack, main) {
  const nav = el('nav', { class: 'rail', 'aria-label': t('on_this_page') }, el('span', { class: 'lab' }, t('on_this_page')));
  const links = (pack.sections || []).map((sec) => {
    const a = el('a', { href: `#sec-${sec.id}`, dataset: { sec: sec.id } }, sec.heading_en || sec.heading_hi || sec.id);
    a.addEventListener('click', (e) => { e.preventDefault(); const node = main.querySelector(`#sec-${sec.id}`); if (node) node.scrollIntoView({ block: 'start', behavior: 'smooth' }); });
    return el('li', {}, a);
  });
  nav.append(el('ol', {}, links));
  return nav;
}

/* Renders all sections into root; on a re-render during processing only changed sections are replaced. */
export function renderReader(root, pack, opts = {}) {
  root.classList.add('reader');
  let layout = root.querySelector('.reader-layout');
  if (!layout) {
    layout = el('div', { class: 'reader-layout' }, el('div', { class: 'rail-slot' }), el('div', { class: 'reader-main' }, legend(pack)));
    root.append(layout);
  }
  const main = layout.querySelector('.reader-main');
  layout.querySelector('.rail-slot').replaceChildren(rail(pack, main));
  const seen = new Set();
  for (const sec of pack.sections || []) {
    seen.add(sec.id);
    const key = JSON.stringify([sec.status, (sec.paragraphs || []).map((p) => [p.r1 ? 1 : 0, p.checks && p.checks.status, (p.review_flags || []).length])]);
    const existing = main.querySelector(`#sec-${sec.id}`);
    if (existing && existing.dataset.key === key) continue;
    const fresh = renderSection(sec, opts);
    fresh.dataset.key = key;
    if (existing) existing.replaceWith(fresh); else main.append(fresh);
  }
  for (const stale of [...main.querySelectorAll('section.sec')]) if (!seen.has(stale.id.replace('sec-', ''))) stale.remove();
  if ('IntersectionObserver' in window) watchSections(main, layout);
}

/* Marks the section in view in the rail. One observer per reader root; rebuilt on each render. */
function watchSections(main, layout) {
  if (layout._observer) layout._observer.disconnect();
  const links = new Map([...layout.querySelectorAll('.rail a')].map((a) => [a.dataset.sec, a]));
  const visible = new Map();
  const update = () => {
    const first = [...visible.entries()].filter(([, v]) => v).map(([id]) => id).sort((a, b) => (main.querySelector(`#sec-${a}`)?.offsetTop || 0) - (main.querySelector(`#sec-${b}`)?.offsetTop || 0))[0];
    for (const [id, a] of links) a.classList.toggle('current', id === first);
  };
  const obs = new IntersectionObserver((entries) => { for (const e of entries) visible.set(e.target.id.replace('sec-', ''), e.isIntersecting); update(); }, { rootMargin: '-80px 0px -60% 0px' });
  main.querySelectorAll('section.sec').forEach((s) => obs.observe(s));
  layout._observer = obs;
}

export function stopSpeech() { tts.stop(); speakingPid = null; }

/* Glossary tab: the chapter's terms, official ones plain, model-proposed ones marked. */
export function renderGlossary(root, pack, fileCount) {
  root.replaceChildren();
  const terms = [...(pack.glossary || [])].sort((a, b) => a.en.localeCompare(b.en));
  const search = el('input', { type: 'search', placeholder: t('search_terms'), 'aria-label': t('search_terms') });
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
    const rows = terms.filter((x) => !q || x.en.toLowerCase().includes(q) || x.hi.includes(q)).map((x) => {
      const row = el('div', { class: 'gloss-row' }, el('span', { class: x.official ? 'term-en' : 'term-en unofficial', title: x.official ? '' : t('unofficial_help') }, x.en), el('span', { class: 'term-hi', lang: 'hi' }, x.hi));
      if (!x.official) {
        const btn = el('button', { class: 'btn btn-sm', type: 'button', title: `${t('unofficial_help')} ${t('approve_term_help')}` }, icon('check'), t('approve_term'));
        btn.addEventListener('click', () => approve(x, btn));
        row.append(btn);
      } else row.append(el('span'));
      return row;
    });
    list.replaceChildren(...(rows.length ? rows : [el('p', { class: 'empty' }, t('no_match'))]));
  };
  search.addEventListener('input', draw);
  root.append(el('div', { class: 'panel' },
    el('div', { class: 'panel-head' }, el('div', {}, el('h2', {}, t('glossary_title')), el('p', { class: 'small muted' }, t('glossary_hint')))),
    el('div', { class: 'search' }, icon('search'), search),
    el('p', { class: 'help' }, `${terms.length} ${t('terms_in_para').toLowerCase()} · ${fileCount || 0} ${t('glossary_file')}`),
    list));
  draw();
}
