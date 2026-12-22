/* Samajh web app: hash routes, home (prepare a chapter), lesson shell with tabs.
   No framework: modules render into #main with DOM calls. Tabs register themselves in TABS so a
   later module (the check loop, the progress map) can add one without touching the shell. */

import { api } from './api.js';
import { t, setLang, getLang, detectLang } from './i18n.js';
import { offline, prefs } from './store.js';
import { el, session } from './session.js';
import { icon } from './icons.js';
import { renderReader, renderGlossary, stopSpeech } from './reader.js';
import { renderAsk } from './ask.js';
import { renderReview } from './teacher.js';
import { renderCheck } from './check.js';
import { sync as syncEvents, onSync, pendingCount } from './events.js';
import { renderPlacement, placementPrompt } from './placement.js';
import { renderProgress } from './progress.js';
import { renderPilot } from './pilot.js';
import { exportPack, importPackFile } from './pack.js';

const main = document.getElementById('main');
const banner = document.getElementById('banner');
const toastEl = document.getElementById('toast');

let config = null;
let pollTimer = null;
let stepTimer = null;
let toastTimer = null;
let demoTimer = null;

/* The home demo card shows one real paragraph of the sample chapter at its three rungs. The text is
   the verbatim output stored in the sample pack (P4, "Writing chemical equations"), trimmed to five
   sentences; the equation is the masked span that every rung must keep unchanged. */
const DEMO = {
  pid: 'P4',
  rungs: {
    3: ['Using chemical formulae instead of names makes the equation shorter still: ', { k: 'Mg + O2 → MgO' }, '. The arrow is read as "gives". Count the atoms on each side. There are two oxygen atoms on the left but only one on the right. This equation is not balanced.'],
    2: ['Using chemical formulae instead of names makes the equation even shorter: ', { k: 'Mg + O2 → MgO' }, '. The arrow means "gives". Count the atoms on each side. There are two oxygen atoms on the left, but only one on the right. This equation is not balanced.'],
    1: ['नामों के बजाय chemical formulae (रासायनिक सूत्र) का उपयोग करने से समीकरण और भी छोटा हो जाता है: ', { k: 'Mg + O2 → MgO' }, '। तीर को "देता है" पढ़ा जाता है। दोनों तरफ के atoms (परमाणु) की गिनती करें। बाईं ओर दो ऑक्सीजन परमाणु हैं लेकिन दाईं ओर केवल एक है। यह समीकरण संतुलित नहीं है।'],
  },
};

function demoCard() {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let rung = 1;
  let auto = !reduced;
  const card = el('div', { class: `demo${auto ? ' auto' : ''}`, 'aria-label': t('demo_label') });
  const seg = el('div', { class: 'seg', role: 'tablist', 'aria-label': t('rung_short') });
  const body = el('div', { class: 'demo-body', 'aria-live': 'polite' });
  const draw = (animate) => {
    seg.replaceChildren(...[1, 2, 3].map((r) => el('button', { type: 'button', role: 'tab', 'aria-selected': String(r === rung), title: t(`rung_${r}_long`), onclick: () => { stop(); rung = r; draw(true); } }, `R${r}`)));
    const p = el('p', { class: `para rung-${rung}`, lang: rung === 1 ? 'hi' : 'en' }, ...DEMO.rungs[rung].map((s) => (typeof s === 'string' ? s : el('span', { class: 'k' }, s.k))));
    const block = el('div', {}, el('div', { class: 'demo-rung' }, `R${rung} · ${t(`rung_${rung}_name`)}`), p);
    if (animate) block.classList.add('swap');
    body.replaceChildren(block);
  };
  const stop = () => { auto = false; card.classList.remove('auto'); clearInterval(demoTimer); demoTimer = null; };
  const tick = () => { rung = rung === 3 ? 1 : rung + 1; draw(true); };
  const pause = () => { if (auto) { clearInterval(demoTimer); demoTimer = null; card.classList.remove('auto'); } };
  const resume = () => { if (auto && !demoTimer) { card.classList.add('auto'); demoTimer = setInterval(tick, 4200); } };
  card.addEventListener('mouseenter', pause);
  card.addEventListener('mouseleave', resume);
  card.addEventListener('focusin', pause);
  card.addEventListener('focusout', (e) => { if (!card.contains(e.relatedTarget)) resume(); });
  card.append(
    el('div', { class: 'demo-head' }, el('span', { class: 'lab' }, `${t('demo_label')} · ${DEMO.pid}`), seg),
    el('div', { class: 'demo-bar', 'aria-hidden': 'true' }, el('span')),
    body,
    el('div', { class: 'demo-foot' }, icon('check'), el('span', {}, t('demo_note'))));
  draw(false);
  if (auto) demoTimer = setInterval(tick, 4200);
  return card;
}

export function toast(msg, isError = false) {
  toastEl.replaceChildren(icon(isError ? 'alert' : 'check'), el('span', {}, msg));
  toastEl.className = `toast${isError ? ' err' : ''}`;
  toastEl.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastEl.hidden = true; }, 3500);
}
document.addEventListener('samajh:toast', (e) => toast(e.detail));

/* ------------------------------------------------------------------ chrome */
function applyPrefs() {
  const size = prefs.get('fontSize', 17);
  document.documentElement.style.setProperty('--base', `${size}px`);
  document.documentElement.classList.toggle('hc', prefs.get('contrast', false));
  document.documentElement.classList.toggle('easy', prefs.get('spacing', false));
  document.getElementById('btn-contrast').setAttribute('aria-pressed', String(prefs.get('contrast', false)));
  document.getElementById('btn-spacing').setAttribute('aria-pressed', String(prefs.get('spacing', false)));
  const langBtn = document.getElementById('btn-ui-lang'); // shows the language you would switch to
  langBtn.textContent = getLang() === 'hi' ? 'English' : 'हिन्दी';
  langBtn.setAttribute('lang', getLang() === 'hi' ? 'en' : 'hi');
  document.documentElement.setAttribute('lang', getLang());
  document.querySelectorAll('[data-i18n]').forEach((node) => { node.textContent = t(node.dataset.i18n); });
  document.querySelector('#display-menu > summary').setAttribute('aria-label', t('display_settings'));
  document.getElementById('btn-text-minus').setAttribute('aria-label', t('text_smaller'));
  document.getElementById('btn-text-plus').setAttribute('aria-label', t('text_larger'));
}

function wireChrome() {
  document.getElementById('btn-ui-lang').addEventListener('click', () => { setLang(getLang() === 'hi' ? 'en' : 'hi'); prefs.set('uiLang', getLang()); applyPrefs(); route(); });
  document.getElementById('btn-text-plus').addEventListener('click', () => { prefs.set('fontSize', Math.min(24, prefs.get('fontSize', 17) + 1)); applyPrefs(); });
  document.getElementById('btn-text-minus').addEventListener('click', () => { prefs.set('fontSize', Math.max(14, prefs.get('fontSize', 17) - 1)); applyPrefs(); });
  document.getElementById('btn-contrast').addEventListener('click', () => { prefs.set('contrast', !prefs.get('contrast', false)); applyPrefs(); });
  document.getElementById('btn-spacing').addEventListener('click', () => { prefs.set('spacing', !prefs.get('spacing', false)); applyPrefs(); });
  const menu = document.getElementById('display-menu');
  document.addEventListener('click', (e) => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && menu.open) { menu.open = false; menu.querySelector('summary').focus(); } });
  window.addEventListener('online', updateBanner);
  window.addEventListener('offline', updateBanner);
  const bar = document.querySelector('.topbar');
  const onScroll = () => bar.classList.toggle('scrolled', scrollY > 4);
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
}

function updateBanner() {
  if (!navigator.onLine) { banner.replaceChildren(icon('wifi-off'), el('span', {}, t('offline_banner'))); banner.className = 'banner warn'; banner.hidden = false; return; }
  if (config && config.provider === 'mock') { banner.replaceChildren(icon('info'), el('span', {}, t('mock_banner'))); banner.className = 'banner'; banner.hidden = false; return; }
  banner.hidden = true;
}

function skeleton(lines = 2) {
  return el('div', { class: 'skeleton', 'aria-hidden': 'true' }, Array.from({ length: lines }, (_, i) => el('div', { class: `sk-line ${i % 2 ? 'w40' : 'w80'}` })));
}

/* -------------------------------------------------------------------- home */
async function renderHome() {
  stopPolling();
  main.replaceChildren();
  main.className = 'home';

  const form = el('form', { class: 'panel home-main prepare reveal', id: 'create-form', style: '--i: 1' });
  const sampleCta = el('a', { class: 'btn btn-primary', href: '#/lesson/sample-chem-hi' }, t('hero_cta_sample'), icon('chevron-right'));
  const ownCta = el('a', { class: 'btn btn-light', href: '#create-form', onclick: (e) => { e.preventDefault(); form.scrollIntoView({ behavior: 'smooth', block: 'start' }); const first = form.querySelector('select, textarea, input'); if (first) first.focus({ preventScroll: true }); } }, t('hero_cta_own'));
  main.append(el('section', { class: 'hero', 'aria-labelledby': 'hero-h' },
    el('div', { class: 'hero-inner' },
      el('div', { class: 'reveal' },
        el('p', { class: 'eyebrow' }, t('hero_eyebrow')),
        el('h1', { id: 'hero-h', html: t('hero_title') }),
        el('p', { class: 'hero-sub' }, t('hero_sub')),
        el('div', { class: 'hero-cta' }, sampleCta, ownCta),
        el('ol', { class: 'steps' }, [1, 2, 3].map((n) => el('li', {}, t(`step_${n}`))))),
      el('div', { class: 'reveal', style: '--i: 2' }, demoCard()))));

  const grid = el('div', { class: 'home-grid' });
  main.append(el('div', { class: 'container home-body' }, grid));
  form.append(el('div', { class: 'panel-head' }, el('div', {}, el('h2', { id: 'prepare-h' }, t('start_title')), el('p', { class: 'small muted' }, t('start_intro')))));
  let mode = 'sample';
  const seg = el('div', { class: 'seg seg-block', role: 'group', 'aria-label': t('chapter_source') });
  const samplePanel = el('div', { class: 'stack' });
  const pastePanel = el('div', { class: 'stack' }, el('textarea', { name: 'text', placeholder: t('paste_placeholder'), 'aria-label': t('source_paste') }));
  const fileInput = el('input', { type: 'file', name: 'file', accept: '.pdf,.txt,.md,image/*' });
  const fileName = el('span', { class: 'file-name' }, t('file_pick'));
  fileInput.addEventListener('change', () => { fileName.textContent = fileInput.files[0] ? fileInput.files[0].name : t('file_pick'); });
  const uploadPanel = el('div', { class: 'stack' }, el('label', { class: 'file' }, icon('upload', 18), fileName, fileInput), el('p', { class: 'help' }, t('upload_hint')));
  const panels = { sample: samplePanel, paste: pastePanel, upload: uploadPanel };
  const icons = { sample: 'book', paste: 'paste', upload: 'upload' };
  const drawSeg = () => {
    seg.replaceChildren(...['sample', 'paste', 'upload'].map((m) => el('button', { type: 'button', 'aria-pressed': String(m === mode), onclick: () => { mode = m; drawSeg(); } }, icon(icons[m]), t(`source_${m}`))));
    for (const [m, panel] of Object.entries(panels)) panel.hidden = m !== mode;
  };
  drawSeg();

  const sampleSel = el('select', { name: 'sample_id', 'aria-label': t('pick_sample') });
  const preview = el('span');
  samplePanel.append(el('label', { class: 'field' }, el('span', {}, t('pick_sample')), sampleSel), el('p', { class: 'sample-box' }, preview));
  try {
    const samples = await api.samples();
    sampleSel.replaceChildren(...samples.map((s) => el('option', { value: s.id, dataset: { preview: s.preview, words: String(s.words) } }, `${s.title} (${s.words} words)`)));
  } catch (_) { sampleSel.replaceChildren(el('option', { value: '' }, '—')); }
  const drawPreview = () => { const o = sampleSel.selectedOptions[0]; preview.textContent = o ? o.dataset.preview || '' : ''; };
  sampleSel.addEventListener('change', drawPreview);
  drawPreview();

  const title = el('input', { type: 'text', name: 'title', maxlength: 120 });
  const participant = el('input', { type: 'text', name: 'participant', value: session.participant, maxlength: 32, autocomplete: 'off', placeholder: 'P07' });
  const submit = el('button', { class: 'btn btn-primary', type: 'submit' }, t('create_btn'), icon('chevron-right'));
  form.append(
    el('div', { class: 'field' }, el('span', { class: 'field-label' }, t('chapter_source')), seg),
    el('div', { class: 'field' }, samplePanel, pastePanel, uploadPanel),
    el('div', { class: 'field-row' },
      el('label', { class: 'field' }, el('span', {}, t('title_label')), title),
      el('label', { class: 'field' }, el('span', {}, t('participant')), participant)),
    el('p', { class: 'help' }, t('participant_hint')),
    el('div', { class: 'form-foot' }, el('p', { class: 'small muted' }, t('language_note')), submit));
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    await session.setParticipant(participant.value);
    submit.disabled = true;
    submit.textContent = t('creating');
    try {
      let res;
      if (mode === 'upload') {
        const file = fileInput.files[0];
        if (!file) throw new Error(t('upload_hint'));
        res = await api.upload(file, { language: 'hi', title: title.value.trim() });
      } else if (mode === 'paste') {
        res = await api.createLesson({ title: title.value.trim(), text: pastePanel.querySelector('textarea').value, language: 'hi' });
      } else {
        res = await api.createLesson({ title: title.value.trim(), sample_id: sampleSel.value, language: 'hi' });
      }
      location.hash = `#/lesson/${res.id}`;
    } catch (err) {
      toast(err.offline ? t('offline_banner') : `${t('error_generic')}: ${err.message}`, true);
      submit.disabled = false;
      submit.replaceChildren(t('create_btn'), icon('chevron-right'));
    }
  });
  grid.append(form);

  const side = el('div', { class: 'home-side' });
  grid.append(side);
  const listPanel = el('section', { class: 'panel reveal', style: '--i: 2', 'aria-labelledby': 'chapters-h' }, el('div', { class: 'panel-head' }, el('h2', { id: 'chapters-h' }, t('my_lessons'))));
  const list = el('div', { class: 'lesson-list' }, skeleton(3));
  listPanel.append(list);
  side.append(listPanel);
  renderLessonList(list).then((lessons) => { // the hero opens the newest generated chapter when there is one
    const ready = (lessons || []).find((l) => l.status === 'ready' && !l.is_sample && !l.device_only);
    if (ready) sampleCta.href = `#/lesson/${ready.id}`;
  });

  const importInput = el('input', { type: 'file', accept: '.json,application/json' });
  importInput.addEventListener('change', async () => {
    const file = importInput.files[0];
    if (!file) return;
    try {
      const pack = await importPackFile(file);
      toast(t('imported_pack', { title: pack.title }));
      await renderLessonList(list);
    } catch (err) { toast(`${t('import_failed')}: ${err.message}`, true); }
    importInput.value = '';
  });
  side.append(el('section', { class: 'panel reveal', style: '--i: 3' },
    el('div', { class: 'panel-head' }, el('div', {}, el('h2', {}, t('import_pack')), el('p', { class: 'small muted' }, t('import_pack_help')))),
    el('label', { class: 'file' }, icon('download', 18), el('span', { class: 'file-name' }, t('import_pick')), importInput)));

  const tokenInput = el('input', { type: 'password', value: prefs.get('token', ''), autocomplete: 'off', id: 'token-input' });
  tokenInput.addEventListener('change', () => { prefs.set('token', tokenInput.value.trim()); toast(t('saved')); });
  side.append(el('details', { class: 'panel reveal', style: '--i: 4' },
    el('summary', {}, el('span', {}, t('settings_title')), icon('chevron-down')),
    el('label', { class: 'field', for: 'token-input' }, el('span', {}, t('token_label')), tokenInput),
    el('p', { class: 'help' }, config && config.token_required ? t('token_required_help') : t('token_help')),
    config && config.daily_budget_inr ? el('p', { class: 'help' }, t('budget_line', { spent: (config.spent_today.inr || 0).toFixed(2), cap: config.daily_budget_inr.toFixed(2) })) : null));
}

async function renderLessonList(container) {
  let lessons = [];
  let fromCache = false;
  try {
    lessons = await api.lessons();
  } catch (_) {
    fromCache = true;
    lessons = (await offline.listPacks()).map((p) => ({ ...p, sections: p.sections.length, paragraphs: p.stats.paragraphs, items: p.items.length, needs_review: p.stats.needs_review }));
  }
  const devicePacks = await offline.listPacks();
  const saved = new Set(devicePacks.map((p) => p.id));
  const onServer = new Set(lessons.map((l) => l.id));
  for (const p of devicePacks) { // packs that came in as a file exist only on this device
    if (!onServer.has(p.id)) lessons.push({ ...p, sections: p.sections.length, paragraphs: p.stats.paragraphs, items: p.items.length, needs_review: p.stats.needs_review, device_only: true });
  }
  const rows = lessons.map((l, i) => el('div', { class: 'lesson-item reveal', style: `--i: ${Math.min(i, 8)}` },
    el('div', { class: 'lesson-main' },
      el('a', { href: `#/lesson/${l.id}`, class: 'lesson-title' }, l.title),
      el('div', { class: 'lesson-meta' },
        el('span', { class: `status status-${l.status}` }, t(`status_${l.status}`)),
        el('span', {}, `${l.sections} ${t('sections_n')} · ${l.paragraphs} ${t('paragraphs')} · ${l.items} ${t('items')}`),
        l.is_sample ? el('span', { class: 'badge badge-info' }, t('sample_badge')) : null,
        l.device_only ? el('span', { class: 'badge badge-info' }, t('device_only_badge')) : saved.has(l.id) ? el('span', { class: 'badge badge-outline' }, t('saved_badge')) : null,
        l.needs_review ? el('span', { class: 'badge badge-bad' }, `${l.needs_review} ${t('needs_review_n')}`) : null)),
    el('div', { class: 'lesson-actions' },
      el('a', { class: 'btn btn-sm', href: `#/lesson/${l.id}` }, t('open')),
      l.is_sample || (fromCache && !l.device_only) ? null : el('button', { class: 'btn btn-sm btn-icon btn-ghost btn-danger', type: 'button', 'aria-label': `${t('delete')}: ${l.title}`, title: t('delete'), onclick: async () => {
        if (!confirm(t('confirm_delete'))) return;
        try {
          if (!l.device_only) await api.deleteLesson(l.id);
          await offline.deletePack(l.id);
          await renderLessonList(container);
        } catch (err) { toast(err.message, true); }
      } }, icon('trash')))));
  container.replaceChildren(...(rows.length ? rows : [el('p', { class: 'empty' }, t('no_lessons'))]));
  return lessons;
}

/* ------------------------------------------------------------------ lesson */
export const TABS = [
  { id: 'read', label: 'tab_read', render: (root, pack, ctx) => { const prompt = placementPrompt(pack, ctx); if (prompt) root.append(prompt); renderReader(root, pack, { onAsk: (pid, rung) => ctx.go('ask', { pid, rung }) }); } },
  { id: 'check', label: 'tab_check', render: (root, pack, ctx) => renderCheck(root, pack, ctx) },
  { id: 'progress', label: 'tab_progress', render: (root, pack, ctx) => renderProgress(root, pack, ctx) },
  { id: 'place', label: 'placement_title', hidden: true, render: (root, pack, ctx) => renderPlacement(root, pack, ctx) },
  { id: 'pilot', label: 'pilot_title', hidden: true, render: (root, pack, ctx) => renderPilot(root, pack, ctx) },
  { id: 'terms', label: 'tab_glossary', render: (root, pack, ctx) => renderGlossary(root, pack, ctx.glossaryTerms) },
  { id: 'ask', label: 'tab_ask', render: (root, pack, ctx, params) => renderAsk(root, pack, { paragraphId: params.pid || '', rung: params.rung ? Number(params.rung) : null, onCite: (pid) => ctx.go('read', { pid }) }) },
  { id: 'review', label: 'tab_review', render: (root, pack) => renderReview(root, pack) },
];

const STAGES = ['segment', 'adapt', 'review', 'items', 'answerability'];

function progressBlock(pack) {
  const done = new Set(pack.progress || []);
  return el('div', { class: 'panel progress' },
    el('div', { class: 'row' }, el('span', { class: `status status-${pack.status}` }, t(`status_${pack.status}`)), el('span', { class: 'muted small' }, t(config && config.generation === 'client' ? 'processing_note_client' : 'processing_note'))),
    el('ol', { class: 'stepper' }, STAGES.map((s) => {
      const state = done.has(s) ? 'done' : pack.stage === s ? 'active' : '';
      return el('li', { class: state }, el('span', { class: 'step-mark' }, state === 'done' ? icon('check', 12) : null), t(`stage_${s}`));
    })));
}

async function loadPack(id) {
  try {
    const pack = await api.lesson(id);
    if (pack.status === 'ready') offline.savePack(pack);
    return pack;
  } catch (err) {
    const cached = await offline.getPack(id);
    if (cached) return cached;
    throw err;
  }
}

function stopPolling() { clearTimeout(pollTimer); pollTimer = null; clearTimeout(stepTimer); stepTimer = null; clearInterval(demoTimer); demoTimer = null; stopSpeech(); }

/* On a serverless host the server cannot keep working after it has answered, so the open lesson
   page asks it for the next piece of the chapter, over and over, until the pack is ready. Each
   call returns after a few sections; the poll below redraws what has arrived meanwhile. */
function driveGeneration(id) {
  const tick = async () => {
    let r;
    try { r = await api.step(id); } catch (err) {
      if (err.status === 401 || err.status === 429) { toast(err.message, true); return; }
      stepTimer = setTimeout(tick, 5000);
      return;
    }
    if (r.status === 'queued' || r.status === 'processing') stepTimer = setTimeout(tick, r.busy ? 4000 : 100);
  };
  stepTimer = setTimeout(tick, 0);
}

async function renderLesson(id, tabId = 'read', params = {}) {
  stopPolling();
  main.className = 'container';
  if (!main.querySelector('.lesson-head')) main.replaceChildren(el('div', { class: 'lesson-head' }, skeleton(2)));
  let pack;
  try { pack = await loadPack(id); } catch (err) {
    main.replaceChildren(el('div', { class: 'notice notice-bad' }, icon('alert'), el('span', {}, `${t('error_generic')}: ${err.message}`)));
    return;
  }
  if (!session.pack || session.pack.id !== pack.id) await session.open(pack); else session.pack = pack;

  const tab = TABS.find((x) => x.id === tabId) || TABS[0];
  const ctx = {
    glossaryTerms: config ? (config.languages.find((l) => l.code === pack.language) || {}).glossary_terms : 0,
    go: (toTab, p = {}) => { const q = new URLSearchParams(p).toString(); location.hash = `#/lesson/${id}/${toTab}${q ? `?${q}` : ''}`; },
  };

  main.replaceChildren();
  const pendingBadge = el('span', { class: 'badge badge-warn', hidden: true });
  const drawPending = async () => { const n = await pendingCount(); pendingBadge.textContent = t('pending_events', { n }); pendingBadge.hidden = !n; };
  drawPending();
  const share = pack.status === 'ready' ? el('button', { class: 'btn btn-sm btn-ghost', type: 'button', title: t('export_pack_help'), onclick: async () => {
    try { const how = await exportPack(pack); if (how !== 'cancelled') toast(t(how === 'shared' ? 'pack_shared' : 'pack_downloaded')); } catch (err) { toast(err.message, true); }
  } }, icon('share'), t('export_pack')) : null;
  const head = el('div', { class: 'lesson-head reveal' },
    el('a', { class: 'back', href: '#/' }, icon('arrow-left', 14), t('my_lessons')),
    el('div', { class: 'lesson-head-row' }, el('h1', {}, pack.title), share),
    el('div', { class: 'lesson-meta' },
      el('span', {}, `${pack.sections.length} ${t('sections_n')} · ${pack.stats.paragraphs} ${t('paragraphs')} · ${pack.items.length} ${t('items')}`),
      pack.is_sample ? el('span', { class: 'badge badge-info' }, t('reference_badge')) : el('span', { class: 'badge badge-outline', title: t('model_badge') }, pack.model),
      pack.stats.needs_review ? el('span', { class: 'badge badge-bad' }, `${pack.stats.needs_review} ${t('needs_review_n')}`) : null,
      pack.stats.review_flags ? el('span', { class: 'badge badge-warn' }, `${pack.stats.review_flags} ${t('flagged').toLowerCase()}`) : null,
      session.participant ? el('span', { class: 'badge badge-outline' }, session.participant) : null,
      pack.imported ? el('span', { class: 'badge badge-info' }, t('device_only_badge')) : null,
      pendingBadge));
  main.append(head);

  const tabs = el('div', { class: 'tabs', role: 'tablist' }, TABS.filter((x) => !x.hidden || x.id === tab.id).map((x) => el('a', { class: 'tab', role: 'tab', href: `#/lesson/${id}/${x.id}`, 'aria-selected': String(x.id === tab.id) }, t(x.label))));
  main.append(tabs);
  if (pack.status === 'failed') {
    main.append(el('div', { class: 'notice notice-bad', style: 'margin-bottom: var(--s4)' }, icon('alert'),
      el('div', { class: 'grow' }, el('b', {}, t('status_failed')), pack.error ? el('p', { class: 'small' }, pack.error) : null),
      el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { await api.retry(id); renderLesson(id, tabId, params); } }, icon('refresh'), t('retry'))));
  }
  const progress = pack.status === 'queued' || pack.status === 'processing' ? progressBlock(pack) : null;
  if (progress) { progress.style.marginBottom = 'var(--s4)'; main.append(progress); }

  const body = el('div', { class: 'tab-body', id: 'tab-body' });
  main.append(body);
  const offSync = onSync(drawPending);
  body.addEventListener('samajh:leave', offSync, { once: true });
  await tab.render(body, pack, ctx, params);
  if (params.pid && tab.id === 'read') {
    const target = document.getElementById(`para-${params.pid}`);
    if (target) { target.scrollIntoView({ block: 'start' }); target.classList.add('target'); }
  }

  if (progress) {
    if (config && config.generation === 'client') driveGeneration(id);
    const poll = async () => {
      let fresh;
      try { fresh = await api.lesson(id); } catch (_) { pollTimer = setTimeout(poll, 4000); return; }
      session.pack = fresh;
      if (fresh.status === 'queued' || fresh.status === 'processing') {
        const block = main.querySelector('.progress');
        if (block) { const next = progressBlock(fresh); next.style.marginBottom = 'var(--s4)'; block.replaceWith(next); }
        if (tab.id === 'read') renderReader(body, fresh, { onAsk: (pid, rung) => ctx.go('ask', { pid, rung }) });
        pollTimer = setTimeout(poll, 2500);
      } else {
        renderLesson(id, tabId, params);
      }
    };
    pollTimer = setTimeout(poll, 2500);
  }
}

/* ------------------------------------------------------------------- routes */
export function route() {
  const hash = location.hash || '#/';
  const [path, query] = hash.slice(1).split('?');
  const params = Object.fromEntries(new URLSearchParams(query || ''));
  const parts = path.split('/').filter(Boolean);
  main.focus({ preventScroll: true });
  if (parts[0] === 'lesson' && parts[1]) return renderLesson(parts[1], parts[2] || 'read', params);
  return renderHome();
}

async function boot() {
  setLang(prefs.get('uiLang', detectLang()));
  applyPrefs();
  wireChrome();
  try { config = await api.config(); } catch (_) { config = null; }
  updateBanner();
  window.addEventListener('hashchange', route);
  await route();
  syncEvents().catch(() => {});
  if ('serviceWorker' in navigator) {
    // When a new shell takes over, reload once if this page has only just loaded; otherwise tell the
    // user so a half-filled form or a check in progress is not thrown away.
    const hadController = !!navigator.serviceWorker.controller;
    let handled = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (!hadController || handled) return;
      handled = true;
      if (performance.now() < 10000) location.reload(); else toast(t('update_ready'));
    });
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
}

boot();
