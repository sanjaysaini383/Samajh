/* Samajh web app: hash routes, home (prepare a chapter), lesson shell with tabs.
   No framework: modules render into #main with DOM calls. Tabs register themselves in TABS so a
   later module (the check loop, the progress map) can add one without touching the shell. */

import { api } from './api.js';
import { t, setLang, getLang, detectLang } from './i18n.js';
import { offline, prefs } from './store.js';
import { el, session } from './session.js';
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
let toastTimer = null;

export function toast(msg, isError = false) {
  toastEl.textContent = msg;
  toastEl.className = `toast${isError ? ' err' : ''}`;
  toastEl.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastEl.hidden = true; }, 3500);
}
document.addEventListener('samajh:toast', (e) => toast(e.detail));

/* ------------------------------------------------------------------ chrome */
function applyPrefs() {
  const size = prefs.get('fontSize', 18);
  document.documentElement.style.setProperty('--base', `${size}px`);
  document.documentElement.classList.toggle('hc', prefs.get('contrast', false));
  document.documentElement.classList.toggle('easy', prefs.get('spacing', false));
  document.getElementById('btn-contrast').setAttribute('aria-pressed', String(prefs.get('contrast', false)));
  document.getElementById('btn-spacing').setAttribute('aria-pressed', String(prefs.get('spacing', false)));
  document.querySelectorAll('[data-i18n]').forEach((node) => { node.textContent = t(node.dataset.i18n); });
}

function wireChrome() {
  document.getElementById('btn-ui-lang').addEventListener('click', () => { setLang(getLang() === 'hi' ? 'en' : 'hi'); prefs.set('uiLang', getLang()); applyPrefs(); route(); });
  document.getElementById('btn-text-plus').addEventListener('click', () => { prefs.set('fontSize', Math.min(26, prefs.get('fontSize', 18) + 2)); applyPrefs(); });
  document.getElementById('btn-text-minus').addEventListener('click', () => { prefs.set('fontSize', Math.max(14, prefs.get('fontSize', 18) - 2)); applyPrefs(); });
  document.getElementById('btn-contrast').addEventListener('click', () => { prefs.set('contrast', !prefs.get('contrast', false)); applyPrefs(); });
  document.getElementById('btn-spacing').addEventListener('click', () => { prefs.set('spacing', !prefs.get('spacing', false)); applyPrefs(); });
  window.addEventListener('online', updateBanner);
  window.addEventListener('offline', updateBanner);
}

function updateBanner() {
  if (!navigator.onLine) { banner.textContent = t('offline_banner'); banner.className = 'banner warn'; banner.hidden = false; return; }
  if (config && config.provider === 'mock') { banner.textContent = t('mock_banner'); banner.className = 'banner'; banner.hidden = false; return; }
  banner.hidden = true;
}

/* -------------------------------------------------------------------- home */
async function renderHome() {
  stopPolling();
  main.replaceChildren();
  const hero = el('section', { class: 'card hero' },
    el('h1', {}, 'Samajh ', el('span', { lang: 'hi' }, 'समझ')),
    el('p', {}, t('tagline')),
    el('div', { class: 'steps' }, [1, 2, 3].map((n) => el('div', { class: 'step' }, el('b', {}, String(n)), t(`step_${n}`)))));
  main.append(hero);

  const form = el('form', { class: 'card', id: 'create-form' });
  let mode = 'sample';
  const seg = el('div', { class: 'seg', role: 'group' });
  const samplePanel = el('div', { class: 'stack' });
  const pastePanel = el('div', { class: 'stack' }, el('textarea', { name: 'text', placeholder: t('paste_placeholder') }));
  const uploadPanel = el('div', { class: 'stack' }, el('input', { type: 'file', name: 'file', accept: '.pdf,.txt,.md,image/*' }), el('p', { class: 'help' }, t('upload_hint')));
  const panels = { sample: samplePanel, paste: pastePanel, upload: uploadPanel };
  const drawSeg = () => {
    seg.replaceChildren(...['sample', 'paste', 'upload'].map((m) => el('button', { type: 'button', 'aria-pressed': String(m === mode), onclick: () => { mode = m; drawSeg(); } }, t(`source_${m}`))));
    for (const [m, panel] of Object.entries(panels)) panel.hidden = m !== mode;
  };
  drawSeg();

  const sampleSel = el('select', { name: 'sample_id', 'aria-label': t('pick_sample') });
  samplePanel.append(el('label', {}, t('pick_sample'), sampleSel), el('p', { class: 'help', id: 'sample-preview' }));
  try {
    const samples = await api.samples();
    sampleSel.replaceChildren(...samples.map((s) => el('option', { value: s.id, dataset: { preview: s.preview, words: String(s.words) } }, `${s.title} (${s.words} words)`)));
  } catch (_) { sampleSel.replaceChildren(el('option', { value: '' }, '—')); }
  const preview = samplePanel.querySelector('#sample-preview');
  const drawPreview = () => { const o = sampleSel.selectedOptions[0]; preview.textContent = o ? o.dataset.preview || '' : ''; };
  sampleSel.addEventListener('change', drawPreview);
  drawPreview();

  const title = el('input', { type: 'text', name: 'title', maxlength: 120 });
  const participant = el('input', { type: 'text', name: 'participant', value: session.participant, maxlength: 32, autocomplete: 'off', placeholder: 'e.g. P07' });
  const submit = el('button', { class: 'btn btn-primary btn-block', type: 'submit' }, t('create_btn'));
  form.append(
    el('h2', {}, t('start_title')),
    el('p', { class: 'muted' }, t('start_intro')),
    seg, samplePanel, pastePanel, uploadPanel,
    el('label', {}, t('title_label'), title),
    el('label', {}, t('participant'), participant), el('p', { class: 'help' }, t('participant_hint')),
    el('p', { class: 'help' }, t('language_note')),
    submit);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    await session.setParticipant(participant.value);
    submit.disabled = true;
    submit.textContent = t('creating');
    try {
      let res;
      if (mode === 'upload') {
        const file = uploadPanel.querySelector('input[type=file]').files[0];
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
      submit.textContent = t('create_btn');
    }
  });
  main.append(form);

  const list = el('section', { class: 'card' }, el('h2', {}, t('my_lessons')));
  main.append(list);
  await renderLessonList(list);

  const importInput = el('input', { type: 'file', accept: '.json,application/json', 'aria-label': t('import_pack') });
  importInput.addEventListener('change', async () => {
    const file = importInput.files[0];
    if (!file) return;
    try {
      const pack = await importPackFile(file);
      toast(t('imported_pack', { title: pack.title }));
      list.replaceChildren(el('h2', {}, t('my_lessons')));
      await renderLessonList(list);
    } catch (err) { toast(`${t('import_failed')}: ${err.message}`, true); }
    importInput.value = '';
  });
  main.append(el('section', { class: 'card' },
    el('h2', {}, t('import_pack')),
    el('p', { class: 'muted' }, t('import_pack_help')),
    importInput));

  const tokenInput = el('input', { type: 'password', value: prefs.get('token', ''), autocomplete: 'off', 'aria-label': t('token_label') });
  tokenInput.addEventListener('change', () => { prefs.set('token', tokenInput.value.trim()); toast(t('saved')); });
  main.append(el('details', { class: 'card' },
    el('summary', {}, t('settings_title')),
    el('label', {}, t('token_label'), tokenInput),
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
  const rows = lessons.map((l) => {
    const status = l.status === 'ready' ? 'badge-ok' : l.status === 'failed' ? 'badge-bad' : 'badge-warn';
    return el('div', { class: 'lesson-item' },
      el('div', {},
        el('a', { href: `#/lesson/${l.id}`, class: 'lesson-title' }, l.title),
        el('div', { class: 'lesson-meta' },
          el('span', { class: `badge ${status}` }, t(`status_${l.status}`)),
          l.is_sample ? el('span', { class: 'badge badge-info' }, t('sample_badge')) : null,
          l.device_only ? el('span', { class: 'badge badge-info' }, t('device_only_badge')) : saved.has(l.id) ? el('span', { class: 'badge' }, t('saved_badge')) : null,
          el('span', {}, `${l.sections} · ${l.paragraphs} ${t('paragraphs')} · ${l.items} ${t('items')}`),
          l.needs_review ? el('span', { class: 'badge badge-bad' }, `${l.needs_review} ${t('needs_review_n')}`) : null)),
      el('div', { class: 'row' },
        el('a', { class: 'btn btn-sm', href: `#/lesson/${l.id}` }, t('open')),
        l.is_sample || (fromCache && !l.device_only) ? null : el('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: async () => {
          if (!confirm(t('confirm_delete'))) return;
          try {
            if (!l.device_only) await api.deleteLesson(l.id);
            await offline.deletePack(l.id);
            container.replaceChildren(el('h2', {}, t('my_lessons')));
            await renderLessonList(container);
          } catch (err) { toast(err.message, true); }
        } }, t('delete'))));
  });
  container.append(...(rows.length ? rows : [el('p', { class: 'muted' }, t('no_lessons'))]));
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
  return el('div', { class: 'progress card' },
    el('div', { class: 'row' }, el('span', { class: 'badge badge-warn' }, t(`status_${pack.status}`)), el('span', { class: 'muted small' }, t('processing_note'))),
    el('ol', {}, STAGES.map((s) => el('li', { class: done.has(s) ? 'done' : pack.stage === s ? 'active' : '' }, el('span', { class: 'dot' }), t(`stage_${s}`)))));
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

function stopPolling() { clearTimeout(pollTimer); pollTimer = null; stopSpeech(); }

async function renderLesson(id, tabId = 'read', params = {}) {
  stopPolling();
  let pack;
  try { pack = await loadPack(id); } catch (err) { main.replaceChildren(el('p', { class: 'card' }, `${t('error_generic')}: ${err.message}`)); return; }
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
  const head = el('div', { class: 'lesson-head' },
    el('h1', {}, pack.title),
    el('div', { class: 'lesson-meta' },
      pack.is_sample ? el('span', { class: 'badge badge-info' }, t('reference_badge')) : el('span', { class: 'badge' }, `${t('model_badge')}: ${pack.model}`),
      el('span', {}, `${pack.sections.length} · ${pack.stats.paragraphs} ${t('paragraphs')} · ${pack.items.length} ${t('items')}`),
      pack.stats.needs_review ? el('span', { class: 'badge badge-bad' }, `${pack.stats.needs_review} ${t('needs_review_n')}`) : null,
      pack.stats.review_flags ? el('span', { class: 'badge badge-warn' }, `${pack.stats.review_flags} ${t('flagged').toLowerCase()}`) : null,
      session.participant ? el('span', { class: 'badge' }, session.participant) : null,
      pack.imported ? el('span', { class: 'badge badge-info' }, t('device_only_badge')) : null,
      pendingBadge,
      pack.status === 'ready' ? el('button', { class: 'btn btn-sm btn-ghost', type: 'button', title: t('export_pack_help'), onclick: async () => {
        try { const how = await exportPack(pack); if (how !== 'cancelled') toast(t(how === 'shared' ? 'pack_shared' : 'pack_downloaded')); } catch (err) { toast(err.message, true); }
      } }, t('export_pack')) : null));
  main.append(head);
  if (pack.status === 'failed') {
    main.append(el('div', { class: 'card' }, el('p', { class: 'badge badge-bad' }, t('status_failed')), el('p', {}, pack.error || ''),
      el('button', { class: 'btn', type: 'button', onclick: async () => { await api.retry(id); renderLesson(id, tabId, params); } }, t('retry'))));
  }

  const tabs = el('div', { class: 'tabs', role: 'tablist' }, TABS.filter((x) => !x.hidden || x.id === tab.id).map((x) => el('a', { class: 'tab', role: 'tab', href: `#/lesson/${id}/${x.id}`, 'aria-selected': String(x.id === tab.id) }, t(x.label))));
  main.append(tabs);
  const progress = pack.status === 'queued' || pack.status === 'processing' ? progressBlock(pack) : null;
  if (progress) main.append(progress);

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
    const poll = async () => {
      let fresh;
      try { fresh = await api.lesson(id); } catch (_) { pollTimer = setTimeout(poll, 4000); return; }
      session.pack = fresh;
      if (fresh.status === 'queued' || fresh.status === 'processing') {
        const block = main.querySelector('.progress');
        if (block) block.replaceWith(progressBlock(fresh));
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
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
}

boot();
