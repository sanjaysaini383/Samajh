/* Samajh front end: a small hash-routed app. Views are rendered as HTML strings; events are
   delegated through data-action attributes. */
import { api } from './api.js';
import { offline, prefs } from './store.js';
import { t, setLang, getLang, detectLang } from './i18n.js';
import { tts, stt } from './speech.js';

const BCP47 = { hi: 'hi-IN', kn: 'kn-IN', ta: 'ta-IN', te: 'te-IN', mr: 'mr-IN', bn: 'bn-IN', gu: 'gu-IN', ml: 'ml-IN', pa: 'pa-IN', or: 'or-IN', en: 'en-IN' };
const FALLBACK_LANGS = [
  { code: 'hi', name: 'Hindi', native: 'हिन्दी' }, { code: 'kn', name: 'Kannada', native: 'ಕನ್ನಡ' }, { code: 'ta', name: 'Tamil', native: 'தமிழ்' },
  { code: 'te', name: 'Telugu', native: 'తెలుగు' }, { code: 'mr', name: 'Marathi', native: 'मराठी' }, { code: 'bn', name: 'Bengali', native: 'বাংলা' },
  { code: 'gu', name: 'Gujarati', native: 'ગુજરાતી' }, { code: 'en', name: 'English', native: 'English' },
];
const FALLBACK_LEVELS = [
  { code: 'basic', label: 'Basic', description: 'Class 6-7 reader' },
  { code: 'standard', label: 'Standard', description: 'Class 9-10 reader' },
  { code: 'exam', label: 'Exam', description: 'Class 11-12 / college' },
];
const STAGES = ['segment', 'adapt', 'verify', 'enrich', 'assess'];
const TABS = ['read', 'summary', 'examples', 'practice', 'glossary', 'ask', 'study'];
const TEXT_SIZES = [16, 18, 20, 22, 24];

const state = {
  config: null, samples: [], lessons: [], offlinePacks: [], online: navigator.onLine,
  route: { view: 'home' }, pack: null, packFromCache: false, pollTimer: null,
  source: 'sample', creating: false,
  chats: {}, practice: {}, study: {}, speaking: null, micStop: null,
};

const main = document.getElementById('main');
const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const langOf = (pack) => BCP47[pack.language] || 'hi-IN';

/* ------------------------------------------------------------------ helpers */
let toastTimer;
function toast(message, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = message;
  el.className = 'toast' + (isError ? ' err' : '');
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, isError ? 5000 : 2600);
}

function setBanner() {
  const el = document.getElementById('banner');
  if (!state.online) { el.textContent = t('offline_banner'); el.className = 'banner warn'; el.hidden = false; return; }
  if (state.config && state.config.provider === 'mock') { el.textContent = t('mock_banner'); el.className = 'banner'; el.hidden = false; return; }
  el.hidden = true;
}

function applyPrefs() {
  const size = prefs.get('textSize', 18);
  document.documentElement.style.setProperty('--base', `${size}px`);
  document.documentElement.classList.toggle('hc', Boolean(prefs.get('contrast', false)));
  document.documentElement.classList.toggle('easy', Boolean(prefs.get('spacing', false)));
  $('#btn-contrast').setAttribute('aria-pressed', String(Boolean(prefs.get('contrast', false))));
  $('#btn-spacing').setAttribute('aria-pressed', String(Boolean(prefs.get('spacing', false))));
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
}

function statusBadge(status) {
  const cls = { ready: 'badge-ok', processing: 'badge-warn', queued: 'badge-info', failed: 'badge-bad' }[status] || '';
  return `<span class="badge ${cls}">${esc(t('status_' + status))}</span>`;
}

function fidelityBadge(f) {
  if (f === null || f === undefined) return '';
  const cls = f >= 0.9 ? 'badge-ok' : f >= 0.7 ? 'badge-warn' : 'badge-bad';
  return `<span class="badge ${cls}" title="${esc(t('fidelity_help'))}">${esc(t('fidelity'))} ${(f * 100).toFixed(0)}%</span>`;
}

function highlightFlags(text, flags) {
  let html = esc(text);
  for (const f of flags || []) {
    const needle = esc(f.trim());
    if (needle && html.includes(needle)) html = html.replace(needle, `<mark class="flag" title="${esc(t('flagged'))}">${needle}</mark>`);
  }
  return html;
}

function renderMcq(q, { name, selected, checked, lang }) {
  const opts = q.options.map((o, i) => {
    let cls = '';
    if (checked) cls = i === q.answer_index ? 'correct' : (selected === i ? 'wrong' : '');
    return `<label class="${cls}"><input type="radio" name="${esc(name)}" value="${i}" ${selected === i ? 'checked' : ''} ${checked ? 'disabled' : ''}><span>${esc(o)}</span></label>`;
  }).join('');
  let feedback = '';
  if (checked) {
    const ok = selected === q.answer_index;
    feedback = `<div class="feedback ${ok ? 'ok' : 'bad'}"><b>${esc(ok ? t('correct') : t('incorrect'))}.</b> ${esc(q.explanation)} <button class="btn btn-sm btn-ghost" data-action="say" data-say="${esc(q.explanation)}" data-lang="${esc(lang)}" aria-label="${esc(t('listen'))}">🔊</button></div>`;
  }
  return `<div class="q" data-q="${esc(q.id)}"><div class="qt">${esc(q.question)} <button class="btn btn-sm btn-ghost" data-action="say" data-say="${esc(q.question + '. ' + q.options.join('. '))}" data-lang="${esc(lang)}" aria-label="${esc(t('listen'))}">🔊</button></div><div class="opts">${opts}</div>${feedback}</div>`;
}

/* ------------------------------------------------------------------ routing */
function parseRoute() {
  const hash = location.hash || '#/';
  const [path, query] = hash.slice(1).split('?');
  const params = new URLSearchParams(query || '');
  const m = path.match(/^\/lesson\/([^/]+)$/);
  if (m) return { view: 'lesson', id: decodeURIComponent(m[1]), tab: TABS.includes(params.get('tab')) ? params.get('tab') : 'read' };
  return { view: 'home' };
}

function navigate(path) { location.hash = path; }

async function route() {
  stopPolling();
  tts.stop();
  state.speaking = null;
  state.route = parseRoute();
  if (state.route.view === 'lesson') await loadLesson(state.route.id);
  else { state.pack = null; await loadHome(); }
}

/* --------------------------------------------------------------------- home */
async function loadHome() {
  main.innerHTML = `<div class="card"><p class="muted">...</p></div>`;
  try {
    const [lessons, samples] = await Promise.all([api.lessons(), state.samples.length ? state.samples : api.samples()]);
    state.lessons = lessons;
    state.samples = samples;
    state.online = true;
  } catch (err) {
    if (err.offline) state.online = false;
    else toast(err.message, true);
  }
  state.offlinePacks = await offline.listPacks();
  setBanner();
  renderHome();
}

function renderHome() {
  const langs = (state.config && state.config.languages) || FALLBACK_LANGS;
  const levels = (state.config && state.config.reading_levels) || FALLBACK_LEVELS;
  const savedLang = prefs.get('learnLang', 'hi');
  const savedLevel = prefs.get('level', 'standard');
  const savedIds = new Set(state.offlinePacks.map((p) => p.id));
  const serverIds = new Set(state.lessons.map((l) => l.id));
  const items = [
    ...state.lessons,
    ...state.offlinePacks.filter((p) => !serverIds.has(p.id)).map((p) => ({ id: p.id, title: p.title, language_native: p.language_native, reading_level: p.reading_level, status: 'ready', stage: 'done', sections: p.sections.length, is_sample: p.is_sample })),
  ];

  const sourcePanel = {
    sample: `<label for="sample">${esc(t('pick_sample'))}</label><select id="sample" name="sample_id" required>${state.samples.map((s) => `<option value="${esc(s.id)}">${esc(s.title)} (${s.words} words)</option>`).join('')}</select>`,
    paste: `<label for="text">${esc(t('source_paste'))}</label><textarea id="text" name="text" placeholder="${esc(t('paste_placeholder'))}"></textarea>`,
    upload: `<label for="file">${esc(t('source_upload'))}</label><input id="file" name="file" type="file" accept=".pdf,.txt,.md,image/*"><p class="help">${esc(t('upload_hint'))}</p>`,
  }[state.source];

  main.innerHTML = `
    <section class="card hero">
      <h1>${esc(t('app_name'))} <span style="font-weight:400;opacity:.85">(${getLang() === 'hi' ? 'Samajh' : 'समझ'})</span></h1>
      <p>${esc(t('tagline'))}</p>
      <div class="steps">
        <div class="step"><b>1</b>${esc(getLang() === 'hi' ? 'अध्याय दें' : 'Give a chapter')}</div>
        <div class="step"><b>2</b>${esc(getLang() === 'hi' ? 'अपनी भाषा में पढ़ें और सुनें' : 'Read and listen in your language')}</div>
        <div class="step"><b>3</b>${esc(getLang() === 'hi' ? 'अभ्यास करें, शंका पूछें' : 'Practise, ask doubts')}</div>
      </div>
    </section>

    <section class="card">
      <h2>${esc(t('start_title'))}</h2>
      <p class="muted">${esc(t('start_intro'))}</p>
      <form id="create-form" class="stack" data-action="create">
        <div class="seg" role="group" aria-label="Source">
          ${['sample', 'paste', 'upload'].map((s) => `<button type="button" data-action="set-source" data-source="${s}" aria-pressed="${state.source === s}">${esc(t('source_' + s))}</button>`).join('')}
        </div>
        <div>${sourcePanel}</div>
        <div><label for="title">${esc(t('title_label'))}</label><input id="title" name="title" type="text" maxlength="120"></div>
        <div>
          <label for="language">${esc(t('language'))}</label>
          <select id="language" name="language">${langs.map((l) => `<option value="${esc(l.code)}" ${l.code === savedLang ? 'selected' : ''}>${esc(l.native)} (${esc(l.name)})</option>`).join('')}</select>
        </div>
        <div>
          <span class="muted" style="font-weight:600;display:block;margin-bottom:.3rem">${esc(t('reading_level'))}</span>
          <div class="choice">${levels.map((l) => `<label><input type="radio" name="reading_level" value="${esc(l.code)}" ${l.code === savedLevel ? 'checked' : ''}><span><b>${esc(l.label)}</b><br><span class="small muted">${esc(l.description)}</span></span></label>`).join('')}</div>
        </div>
        <button class="btn btn-primary btn-block" type="submit" ${state.creating || !state.online ? 'disabled' : ''}>${esc(state.creating ? t('creating') : t('create_btn'))}</button>
      </form>
    </section>

    <section class="card">
      <h2>${esc(t('my_lessons'))}</h2>
      ${items.length ? items.map((l) => `
        <div class="lesson-item">
          <div class="grow">
            <div><a href="#/lesson/${encodeURIComponent(l.id)}"><b>${esc(l.title)}</b></a></div>
            <div class="lesson-meta">
              ${statusBadge(l.status)}
              <span>${esc(l.language_native)}</span> · <span>${esc(l.reading_level)}</span> · <span>${l.sections} ${getLang() === 'hi' ? 'हिस्से' : 'sections'}</span>
              ${l.is_sample ? `<span class="badge">${esc(t('sample_badge'))}</span>` : ''}
              ${savedIds.has(l.id) ? `<span class="badge badge-ok">✓ ${esc(t('saved_badge'))}</span>` : ''}
            </div>
          </div>
          <div class="row">
            <a class="btn btn-sm" href="#/lesson/${encodeURIComponent(l.id)}">${esc(t('open'))}</a>
            ${l.status === 'failed' ? `<button class="btn btn-sm" data-action="retry-lesson" data-id="${esc(l.id)}">${esc(t('retry'))}</button>` : ''}
            ${!l.is_sample ? `<button class="btn btn-sm btn-ghost" data-action="delete-lesson" data-id="${esc(l.id)}" aria-label="${esc(t('delete'))}">🗑</button>` : ''}
          </div>
        </div>`).join('') : `<p class="muted">${esc(t('no_lessons'))}</p>`}
    </section>`;
}

async function createLesson(form) {
  const data = new FormData(form);
  const language = data.get('language') || 'hi';
  const reading_level = data.get('reading_level') || 'standard';
  const title = (data.get('title') || '').toString();
  prefs.set('learnLang', language);
  prefs.set('level', reading_level);
  const file = state.source === 'upload' ? data.get('file') : null;
  const text = state.source === 'paste' ? (data.get('text') || '') : '';
  const sampleId = state.source === 'sample' ? data.get('sample_id') : '';
  state.creating = true;
  renderHome();
  try {
    let result;
    if (state.source === 'upload') {
      if (!file || !file.name) throw new Error(t('upload_hint'));
      result = await api.upload(file, { language, reading_level, title });
    } else if (state.source === 'paste') {
      result = await api.createLesson({ text, title, language, reading_level });
    } else {
      result = await api.createLesson({ sample_id: sampleId, title, language, reading_level });
    }
    state.creating = false;
    navigate(`/lesson/${encodeURIComponent(result.id)}`);
  } catch (err) {
    state.creating = false;
    toast(err.offline ? t('offline_banner') : err.message, true);
    if (state.route.view === 'home') renderHome();
  }
}

/* ------------------------------------------------------------------- lesson */
async function loadLesson(id) {
  main.innerHTML = `<div class="card"><p class="muted">...</p></div>`;
  state.packFromCache = false;
  try {
    state.pack = await api.lesson(id);
    state.online = true;
    if (state.pack.status === 'ready') offline.savePack(state.pack);
  } catch (err) {
    const cached = await offline.getPack(id);
    if (cached) { state.pack = cached; state.packFromCache = true; if (err.offline) state.online = false; }
    else { toast(err.offline ? t('offline_banner') : err.message, true); navigate('/'); return; }
  }
  setBanner();
  renderLesson();
  if (['queued', 'processing'].includes(state.pack.status)) startPolling(id);
}

function startPolling(id) {
  stopPolling();
  state.pollTimer = setInterval(async () => {
    try {
      const fresh = await api.lesson(id);
      const readyCount = (p) => p.sections.filter((s) => s.status === 'ready').length;
      const changed = JSON.stringify(fresh.progress) !== JSON.stringify(state.pack.progress) || fresh.status !== state.pack.status
        || fresh.stage !== state.pack.stage || readyCount(fresh) !== readyCount(state.pack);
      fresh._openSource = state.pack._openSource;
      state.pack = fresh;
      if (changed) renderLesson();
      if (!['queued', 'processing'].includes(fresh.status)) { stopPolling(); if (fresh.status === 'ready') offline.savePack(fresh); }
    } catch (_) { /* keep polling */ }
  }, 2500);
}
function stopPolling() { if (state.pollTimer) clearInterval(state.pollTimer); state.pollTimer = null; }

function renderLesson() {
  const pack = state.pack;
  const tab = state.route.tab || 'read';
  const scrollY = window.scrollY;
  const processing = ['queued', 'processing'].includes(pack.status);
  const meta = [];
  if (pack.provider === 'reference') meta.push(`<span class="badge badge-info">${esc(t('reference_badge'))}</span>`);
  else if (pack.model) meta.push(`<span class="badge">${esc(t('model_badge'))}: ${esc(pack.model)}</span>`);
  if (pack.usage && pack.usage.estimated_inr) meta.push(`<span class="badge">${esc(t('cost'))}: ₹${pack.usage.estimated_inr.toFixed(0)}</span>`);
  if (pack.usage && pack.usage.seconds) meta.push(`<span class="badge">${esc(t('seconds'))}: ${Math.round(pack.usage.seconds)}s</span>`);
  if (state.packFromCache) meta.push(`<span class="badge badge-ok">✓ ${esc(t('saved_badge'))}</span>`);

  main.innerHTML = `
    <div class="lesson-head">
      <h1>${esc(pack.title)}</h1>
      <div class="row small muted">${statusBadge(pack.status)} <span>${esc(pack.language_native)}</span> · <span>${esc(pack.reading_level)}</span> ${meta.join(' ')}</div>
    </div>
    ${processing ? renderProgress(pack) : ''}
    ${pack.status === 'failed' ? `<div class="card" style="border-color:var(--bad)"><b>${esc(t('status_failed'))}:</b> ${esc(pack.error || t('error_generic'))}<div class="row" style="margin-top:.6rem"><button class="btn btn-sm" data-action="retry-lesson" data-id="${esc(pack.id)}">${esc(t('retry'))}</button></div></div>` : ''}
    <div class="tabs" role="tablist">${TABS.map((tb) => `<button class="tab" role="tab" aria-selected="${tb === tab}" data-action="tab" data-tab="${tb}">${esc(t('tab_' + tb))}</button>`).join('')}</div>
    <div id="tabpanel" role="tabpanel">${renderTab(pack, tab)}</div>`;
  window.scrollTo(0, scrollY);
}

function renderProgress(pack) {
  const done = new Set(pack.progress || []);
  const current = pack.stage === 'queued' ? 'segment' : pack.stage;
  return `<div class="card progress">
    <b>${esc(t('stage_' + current))}...</b> <span class="muted small">${esc(t('processing_note'))}</span>
    <ol>${STAGES.map((s) => `<li class="${done.has(s) ? 'done' : (current === s ? 'active' : '')}"><span class="dot"></span>${esc(t('stage_' + s))}</li>`).join('')}</ol>
  </div>`;
}

function renderTab(pack, tab) {
  switch (tab) {
    case 'summary': return renderSummary(pack);
    case 'examples': return renderExamples(pack);
    case 'practice': return renderPractice(pack);
    case 'glossary': return renderGlossary(pack);
    case 'ask': return renderAsk(pack);
    case 'study': return renderStudy(pack);
    default: return renderRead(pack);
  }
}

function renderRead(pack) {
  const lang = langOf(pack);
  const html = pack.sections.map((sec) => {
    const open = pack._openSource && pack._openSource[sec.id];
    const paras = sec.adapted_paragraphs || [];
    const body = paras.length ? paras.map((p, i) => `
      <div class="para-wrap">
        <p class="para">${highlightFlags(p, sec.flagged_sentences)}</p>
        ${open && sec.source_paragraphs[i] ? `<div class="source"><span class="lab">English</span>${esc(sec.source_paragraphs[i])}</div>` : ''}
      </div>`).join('') : `<p class="muted">${esc(t('section_pending'))}</p>`;
    const notes = [];
    if (sec.missing_points && sec.missing_points.length) notes.push(`<b>${esc(t('missing'))}:</b> ${sec.missing_points.map(esc).join('; ')}`);
    if (sec.added_points && sec.added_points.length) notes.push(`<b>${esc(t('added'))}:</b> ${sec.added_points.map(esc).join('; ')}`);
    return `<section class="sec card" id="sec-${esc(sec.id)}" aria-labelledby="h-${esc(sec.id)}" tabindex="-1">
      <div class="sec-head"><h2 id="h-${esc(sec.id)}">${esc(sec.heading || sec.heading_en)}<span class="en">${esc(sec.heading_en)}</span></h2>${fidelityBadge(sec.fidelity)}</div>
      ${paras.length ? `<div class="sec-tools">
        <button class="btn btn-sm" data-action="say-section" data-sec="${esc(sec.id)}" data-lang="${esc(lang)}">${state.speaking === sec.id ? '⏹ ' + esc(t('stop')) : '🔊 ' + esc(t('listen_all'))}</button>
        <button class="btn btn-sm btn-ghost" data-action="toggle-source" data-sec="${esc(sec.id)}" aria-pressed="${Boolean(open)}">${esc(open ? t('hide_source') : t('show_source'))}</button>
      </div>` : ''}
      ${body}
      ${notes.length ? `<div class="notes">${notes.join('<br>')}</div>` : ''}
      ${sec.key_terms && sec.key_terms.length ? `<div class="small muted" style="margin-top:.4rem">${esc(t('key_terms'))}</div><div class="chips">${sec.key_terms.map((k) => `<span class="chip"><b>${esc(k.term_en)}</b> · ${esc(k.transliteration)}</span>`).join('')}</div>` : ''}
    </section>`;
  }).join('');
  return html || `<div class="card muted">${esc(t('section_pending'))}</div>`;
}

function renderSummary(pack) {
  const lang = langOf(pack);
  if (!pack.summary.length) return `<div class="card muted">${esc(t('section_pending'))}</div>`;
  return `<section class="card">
    <div class="row"><h2 class="grow">${esc(t('tab_summary'))}</h2><button class="btn btn-sm" data-action="say" data-say="${esc(pack.summary.join('. '))}" data-lang="${esc(lang)}">🔊 ${esc(t('listen'))}</button></div>
    <ol class="bullets">${pack.summary.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
  </section>`;
}

function renderExamples(pack) {
  const lang = langOf(pack);
  if (!pack.examples.length) return `<div class="card muted">${esc(t('section_pending'))}</div>`;
  return `<h2>${esc(t('examples_title'))}</h2>` + pack.examples.map((ex) => `<section class="card example">
    <div class="row"><h3 class="grow" style="margin:0">${esc(ex.title)}</h3><button class="btn btn-sm" data-action="say" data-say="${esc(ex.problem + '. ' + ex.steps.join('. ') + '. ' + ex.answer)}" data-lang="${esc(lang)}">🔊 ${esc(t('listen'))}</button></div>
    <p>${esc(ex.problem)}</p>
    <b>${esc(t('steps'))}</b><ol>${ex.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
    <p><b>${esc(t('answer'))}:</b> ${esc(ex.answer)}</p>
  </section>`).join('');
}

function renderPractice(pack) {
  const lang = langOf(pack);
  if (!pack.practice_mcqs.length) return `<div class="card muted">${esc(t('section_pending'))}</div>`;
  const st = state.practice[pack.id] || (state.practice[pack.id] = { selected: {}, checked: {}, submitted: false });
  const total = pack.practice_mcqs.length;
  const checkedCount = Object.keys(st.checked).length;
  const score = pack.practice_mcqs.filter((q) => st.checked[q.id] && st.selected[q.id] === q.answer_index).length;
  return `<section class="card">
    <h2>${esc(t('practice_title'))}</h2>
    ${pack.practice_mcqs.map((q) => renderMcq(q, { name: 'p-' + q.id, selected: st.selected[q.id], checked: st.checked[q.id], lang }) +
      (st.checked[q.id] ? '' : `<button class="btn btn-sm btn-dark" data-action="check-mcq" data-q="${esc(q.id)}" style="margin:-.5rem 0 1rem">${esc(t('check'))}</button>`)).join('')}
    ${checkedCount === total ? `<p><b>${esc(t('practice_score'))}: ${score}/${total}</b> · <span class="muted small">${esc(t('practice_done'))}</span></p>` : ''}
  </section>
  ${pack.practice_short.length ? `<section class="card"><h2>${esc(t('short_title'))}</h2>${pack.practice_short.map((q) => `<div class="q"><div class="qt">${esc(q.question)}</div><details><summary>${esc(t('show_answer'))}</summary>${esc(q.model_answer)} <button class="btn btn-sm btn-ghost" data-action="say" data-say="${esc(q.model_answer)}" data-lang="${esc(lang)}">🔊</button></details></div>`).join('')}</section>` : ''}`;
}

function renderGlossary(pack) {
  const lang = langOf(pack);
  if (!pack.glossary.length) return `<div class="card muted">${esc(t('section_pending'))}</div>`;
  return `<section class="card"><h2>${esc(t('glossary_title'))}</h2><p class="muted small">${esc(t('glossary_hint'))}</p>
    <div class="gloss">${pack.glossary.map((g) => `<div class="gloss-row"><div><span class="term">${esc(g.term_en)}</span> · <span class="tr">${esc(g.transliteration)}</span><br><span class="small">${esc(g.meaning)}</span></div><button class="btn btn-sm btn-icon" data-action="say" data-say="${esc(g.term_en + '. ' + g.transliteration + '. ' + g.meaning)}" data-lang="${esc(lang)}" aria-label="${esc(t('listen'))} ${esc(g.term_en)}">🔊</button></div>`).join('')}</div>
  </section>`;
}

function renderAnswer(text) {
  let html = esc(text).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');
  html = html.replace(/\[(S\d+)\]/g, (_, id) => `<button class="cite" data-action="cite" data-sec="${id}">${id}</button>`);
  return html;
}

function renderAsk(pack) {
  const lang = langOf(pack);
  const chat = state.chats[pack.id] || (state.chats[pack.id] = { history: [], pending: false, draft: '', listening: false });
  const ready = pack.sections.some((s) => s.adapted_paragraphs && s.adapted_paragraphs.length);
  return `<section class="card">
    <h2>${esc(t('ask_title'))}</h2><p class="muted small">${esc(t('ask_intro'))}</p>
    <div class="chat" id="chat" aria-live="polite">
      ${chat.history.map((m) => `<div class="msg ${m.role === 'user' ? 'user' : 'bot'}">${m.role === 'user' ? esc(m.content) : (m.content ? renderAnswer(m.content) : `<span class="muted">${esc(t('thinking'))}</span>`)}${m.role === 'assistant' && m.content ? `<div class="msg-tools"><button class="btn btn-sm btn-ghost" data-action="say" data-say="${esc(m.content.replace(/\[S\d+\]/g, ''))}" data-lang="${esc(lang)}">🔊 ${esc(t('listen'))}</button></div>` : ''}</div>`).join('')}
    </div>
    <form class="chat-form" data-action="ask-send">
      <textarea name="q" id="ask-q" placeholder="${esc(chat.listening ? t('listening') : t('ask_placeholder'))}" ${!ready || chat.pending ? 'disabled' : ''}>${esc(chat.draft)}</textarea>
      <button type="button" class="btn btn-icon ${chat.listening ? 'mic-on' : ''}" data-action="ask-mic" data-lang="${esc(lang)}" aria-label="${esc(t('mic'))}" ${!stt.supported || !ready ? 'disabled' : ''}>🎤</button>
      <button type="submit" class="btn btn-primary" ${!ready || chat.pending ? 'disabled' : ''}>${esc(t('send'))}</button>
    </form>
    ${!state.online ? `<p class="help">${esc(t('ask_offline'))}</p>` : ''}
    ${!stt.supported ? `<p class="help">${esc(t('stt_unsupported'))}</p>` : ''}
  </section>`;
}

async function sendQuestion(form) {
  const pack = state.pack;
  const chat = state.chats[pack.id];
  const q = (new FormData(form).get('q') || '').toString().trim();
  if (!q || chat.pending) return;
  const history = chat.history.map((m) => ({ role: m.role, content: m.content })).filter((m) => m.content);
  chat.history.push({ role: 'user', content: q });
  chat.history.push({ role: 'assistant', content: '' });
  chat.pending = true;
  chat.draft = '';
  renderLesson();
  const idx = chat.history.length - 1;
  try {
    await api.ask(pack.id, { question: q, history }, (_, full) => {
      chat.history[idx].content = full;
      const el = document.querySelectorAll('#chat .msg')[idx];
      if (el) el.innerHTML = renderAnswer(full);
    });
  } catch (err) {
    chat.history[idx].content = (err.offline ? t('ask_offline') : err.message) || t('error_generic');
    toast(chat.history[idx].content, true);
  } finally {
    chat.pending = false;
    if (state.route.view === 'lesson' && state.route.tab === 'ask') renderLesson();
  }
}

function toggleMic(lang) {
  const chat = state.chats[state.pack.id];
  if (state.micStop) { state.micStop(); state.micStop = null; chat.listening = false; renderLesson(); return; }
  chat.listening = true;
  renderLesson();
  state.micStop = stt.listen(lang, {
    onResult: (text) => { chat.draft = text; const ta = $('#ask-q'); if (ta) ta.value = text; },
    onEnd: (text) => { state.micStop = null; chat.listening = false; if (text) chat.draft = text; renderLesson(); const ta = $('#ask-q'); if (ta) ta.focus(); },
    onError: (e) => { state.micStop = null; chat.listening = false; toast(e.message === 'unsupported' ? t('stt_unsupported') : e.message, true); renderLesson(); },
  });
}

/* --------------------------------------------------------------- study mode */
function studyState(pack) {
  return state.study[pack.id] || (state.study[pack.id] = {
    step: 'intro', participant: prefs.get('participant', ''),
    before: { selected: {}, times: {}, startedAt: 0, lastAt: 0, confidence: 3 },
    after: { selected: {}, times: {}, startedAt: 0, lastAt: 0, confidence: 3 },
    beforeSummary: null, result: null,
  });
}

function renderStudy(pack) {
  const st = studyState(pack);
  if (!pack.study_pairs.length) return `<div class="card muted">${esc(t('study_no_pairs'))}</div>`;
  if (st.step === 'intro') {
    return `<section class="card"><h2>${esc(t('study_title'))}</h2><p class="muted">${esc(t('study_intro'))}</p>
      <label for="participant">${esc(t('participant'))}</label><input id="participant" type="text" maxlength="12" value="${esc(st.participant)}" data-action="participant">
      <div class="row" style="margin-top:.8rem"><button class="btn btn-primary" data-action="study-start">${esc(t('study_start'))}</button><a class="btn btn-ghost" href="/api/report.csv" download>${esc(t('export_csv'))}</a></div>
    </section>`;
  }
  if (st.step === 'before' || st.step === 'after') {
    const part = st[st.step];
    const isBefore = st.step === 'before';
    const qs = pack.study_pairs.map((p) => (isBefore ? p.before : p.after));
    const lang = isBefore ? 'en-IN' : langOf(pack);
    const readText = isBefore ? pack.source_text : pack.sections.map((s) => `${s.heading || s.heading_en}\n\n${s.adapted_paragraphs.join('\n\n')}`).join('\n\n');
    const answered = qs.every((q) => part.selected[q.id] !== undefined);
    return `<section class="card">
      <h2>${esc(isBefore ? t('study_before') : t('study_after'))}</h2>
      <p class="muted small">${esc(t('study_read_first'))}</p>
      <details open><summary>${esc(isBefore ? 'English' : pack.language_native)}</summary><div class="readbox">${esc(readText).replace(/\n/g, '<br>')}</div></details>
      <div style="margin-top:1rem">${qs.map((q) => renderMcq(q, { name: 'st-' + q.id, selected: part.selected[q.id], checked: false, lang })).join('')}</div>
      <label for="conf">${esc(t('confidence'))}</label>
      <div class="row"><span class="small muted">${esc(t('conf_low'))}</span><input id="conf" class="slider grow" type="range" min="1" max="5" value="${part.confidence}" data-action="confidence"><span class="small muted">${esc(t('conf_high'))}</span><b id="conf-v">${part.confidence}</b></div>
      <div class="row" style="margin-top:.8rem"><button class="btn btn-primary" data-action="study-submit" ${answered ? '' : 'disabled'}>${esc(isBefore ? t('study_next') : t('submit'))}</button></div>
    </section>`;
  }
  const r = st.result;
  const fmt = (x) => (x === null || x === undefined ? '–' : x);
  const dAcc = r.after.accuracy - r.before.accuracy;
  const group = r.group && r.group.modes ? r.group : null;
  return `<section class="card"><h2>${esc(t('study_result'))}</h2>
    <div class="stat-grid">
      <div class="stat"><div class="k">${esc(t('before'))} · ${esc(t('accuracy'))}</div><div class="v">${r.before.accuracy}%</div><div class="k">${esc(t('time'))}: ${r.before.avgTime}s · ${esc(t('confidence'))}: ${r.before.confidence}/5</div></div>
      <div class="stat"><div class="k">${esc(t('after'))} · ${esc(t('accuracy'))}</div><div class="v">${r.after.accuracy}%</div><div class="k">${esc(t('time'))}: ${r.after.avgTime}s · ${esc(t('confidence'))}: ${r.after.confidence}/5</div></div>
      <div class="stat"><div class="k">${esc(t('delta'))}</div><div class="v ${dAcc > 0 ? 'delta-up' : dAcc < 0 ? 'delta-down' : ''}">${dAcc > 0 ? '+' : ''}${dAcc} pp</div><div class="k">${esc(t('time'))}: ${(r.after.avgTime - r.before.avgTime).toFixed(1)}s</div></div>
    </div>
    ${group ? `<h3>${esc(t('study_group'))}</h3><div class="stat-grid">
      ${['before', 'after'].map((m) => group.modes[m] ? `<div class="stat"><div class="k">${esc(t(m))} · ${group.modes[m].attempts} ${esc(t('attempts'))}</div><div class="v">${group.modes[m].accuracy_pct}%</div><div class="k">${esc(t('time'))}: ${group.modes[m].avg_time_s}s · ${esc(t('confidence'))}: ${fmt(group.modes[m].avg_confidence)}</div></div>` : '').join('')}
      ${group.delta ? `<div class="stat"><div class="k">${esc(t('delta'))}</div><div class="v ${group.delta.accuracy_pp > 0 ? 'delta-up' : ''}">${group.delta.accuracy_pp > 0 ? '+' : ''}${group.delta.accuracy_pp} pp</div><div class="k">${esc(t('confidence'))}: ${fmt(group.delta.confidence)}</div></div>` : ''}
    </div>` : ''}
    <div class="row" style="margin-top:.9rem"><button class="btn" data-action="study-reset">${esc(t('study_again'))}</button><a class="btn btn-ghost" href="/api/report.csv" download>${esc(t('export_csv'))}</a></div>
  </section>`;
}

function studyAnswer(qid, idx) {
  const st = studyState(state.pack);
  const part = st[st.step];
  if (!part) return;
  const now = Date.now();
  if (part.selected[qid] === undefined) { part.times[qid] = now - (part.lastAt || part.startedAt); part.lastAt = now; }
  part.selected[qid] = idx;
  const btn = $('[data-action="study-submit"]');
  const qs = state.pack.study_pairs.map((p) => (st.step === 'before' ? p.before : p.after));
  if (btn) btn.disabled = !qs.every((q) => part.selected[q.id] !== undefined);
}

async function studySubmit() {
  const pack = state.pack;
  const st = studyState(pack);
  const mode = st.step;
  const part = st[mode];
  const qs = pack.study_pairs.map((p) => (mode === 'before' ? p.before : p.after));
  const answers = qs.map((q) => ({ question_id: q.id, concept: q.concept, correct: part.selected[q.id] === q.answer_index, time_ms: part.times[q.id] || 0 }));
  const correct = answers.filter((a) => a.correct).length;
  const summary = { accuracy: Math.round((correct / qs.length) * 100), avgTime: Number((answers.reduce((s, a) => s + a.time_ms, 0) / qs.length / 1000).toFixed(1)), confidence: part.confidence };
  let group = null;
  try {
    const resp = await api.submitResults(pack.id, { mode, answers, confidence: part.confidence, participant: st.participant || '' });
    group = resp.report;
  } catch (err) { toast(err.offline ? t('offline_banner') : err.message, true); }
  if (mode === 'before') {
    st.beforeSummary = summary;
    st.step = 'after';
    st.after.startedAt = Date.now();
    st.after.lastAt = 0;
  } else {
    st.result = { before: st.beforeSummary, after: summary, group };
    st.step = 'result';
  }
  renderLesson();
  window.scrollTo(0, 0);
}

/* ------------------------------------------------------------------- speech */
function say(text, lang, id = null) {
  if (!tts.supported) { toast(t('tts_unsupported'), true); return; }
  if (state.speaking && (id === state.speaking || id === null)) { tts.stop(); state.speaking = null; if (id) renderLesson(); return; }
  state.speaking = id || '__inline__';
  tts.speak(text, lang, { onEnd: () => { state.speaking = null; if (id && state.route.view === 'lesson') renderLesson(); } });
  if (id) renderLesson();
}

/* ------------------------------------------------------------------- events */
main.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-action]');
  if (!el) return;
  const { action } = el.dataset;
  if (action === 'set-source') { state.source = el.dataset.source; renderHome(); return; }
  if (action === 'delete-lesson') {
    if (!confirm(t('confirm_delete'))) return;
    try { await api.deleteLesson(el.dataset.id); } catch (err) { if (!err.offline) toast(err.message, true); }
    await offline.deletePack(el.dataset.id);
    loadHome();
    return;
  }
  if (action === 'retry-lesson') {
    try {
      await api.retry(el.dataset.id);
      if (state.route.view === 'lesson') loadLesson(el.dataset.id);
      else navigate(`/lesson/${encodeURIComponent(el.dataset.id)}`);
    } catch (err) { toast(err.message, true); }
    return;
  }
  if (action === 'tab') { tts.stop(); state.speaking = null; state.route.tab = el.dataset.tab; history.replaceState(null, '', `#/lesson/${encodeURIComponent(state.pack.id)}?tab=${el.dataset.tab}`); renderLesson(); window.scrollTo(0, 0); return; }
  if (action === 'toggle-source') { state.pack._openSource = state.pack._openSource || {}; state.pack._openSource[el.dataset.sec] = !state.pack._openSource[el.dataset.sec]; renderLesson(); return; }
  if (action === 'say') { say(el.dataset.say, el.dataset.lang); return; }
  if (action === 'say-section') {
    const sec = state.pack.sections.find((s) => s.id === el.dataset.sec);
    say(`${sec.heading || sec.heading_en}. ${sec.adapted_paragraphs.join(' ')}`, el.dataset.lang, sec.id);
    return;
  }
  if (action === 'check-mcq') {
    const st = state.practice[state.pack.id];
    const q = state.pack.practice_mcqs.find((x) => x.id === el.dataset.q);
    const picked = main.querySelector(`input[name="p-${q.id}"]:checked`);
    if (!picked) return;
    st.selected[q.id] = Number(picked.value);
    st.checked[q.id] = true;
    renderLesson();
    if (Object.keys(st.checked).length === state.pack.practice_mcqs.length && !st.submitted) {
      st.submitted = true;
      const answers = state.pack.practice_mcqs.map((x) => ({ question_id: x.id, concept: x.concept, correct: st.selected[x.id] === x.answer_index, time_ms: 0 }));
      api.submitResults(state.pack.id, { mode: 'practice', answers }).catch(() => {});
    }
    return;
  }
  if (action === 'ask-mic') { toggleMic(el.dataset.lang); return; }
  if (action === 'cite') {
    state.route.tab = 'read';
    renderLesson();
    const target = document.getElementById('sec-' + el.dataset.sec);
    if (target) { target.scrollIntoView({ behavior: 'smooth', block: 'start' }); target.focus(); }
    return;
  }
  if (action === 'study-start') { const st = studyState(state.pack); st.step = 'before'; st.before.startedAt = Date.now(); renderLesson(); window.scrollTo(0, 0); return; }
  if (action === 'study-submit') { await studySubmit(); return; }
  if (action === 'study-reset') { delete state.study[state.pack.id]; renderLesson(); }
});

main.addEventListener('submit', (e) => {
  const form = e.target.closest('form[data-action]');
  if (!form) return;
  e.preventDefault();
  if (form.dataset.action === 'create') createLesson(form);
  if (form.dataset.action === 'ask-send') sendQuestion(form);
});

main.addEventListener('input', (e) => {
  const el = e.target;
  if (el.dataset.action === 'participant') { const st = studyState(state.pack); st.participant = el.value.trim(); prefs.set('participant', st.participant); }
  if (el.dataset.action === 'confidence') { const st = studyState(state.pack); st[st.step].confidence = Number(el.value); const v = $('#conf-v'); if (v) v.textContent = el.value; }
  if (el.id === 'ask-q') { const chat = state.chats[state.pack.id]; if (chat) chat.draft = el.value; }
});

main.addEventListener('change', (e) => {
  const el = e.target;
  if (el.name && el.name.startsWith('st-') && el.type === 'radio') studyAnswer(el.name.slice(3), Number(el.value));
});

main.addEventListener('keydown', (e) => {
  if (e.target.id === 'ask-q' && e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); const form = e.target.closest('form'); if (form) sendQuestion(form); }
});

/* top bar tools */
$('#btn-ui-lang').addEventListener('click', () => { const next = getLang() === 'hi' ? 'en' : 'hi'; setLang(next); prefs.set('uiLang', next); applyPrefs(); setBanner(); if (state.route.view === 'lesson' && state.pack) renderLesson(); else renderHome(); });
$('#btn-text-plus').addEventListener('click', () => { const i = TEXT_SIZES.indexOf(prefs.get('textSize', 18)); prefs.set('textSize', TEXT_SIZES[Math.min(TEXT_SIZES.length - 1, Math.max(i, 0) + 1)]); applyPrefs(); });
$('#btn-text-minus').addEventListener('click', () => { const i = TEXT_SIZES.indexOf(prefs.get('textSize', 18)); prefs.set('textSize', TEXT_SIZES[Math.max(0, (i < 0 ? 1 : i) - 1)]); applyPrefs(); });
$('#btn-contrast').addEventListener('click', () => { prefs.set('contrast', !prefs.get('contrast', false)); applyPrefs(); });
$('#btn-spacing').addEventListener('click', () => { prefs.set('spacing', !prefs.get('spacing', false)); applyPrefs(); });

window.addEventListener('hashchange', route);
window.addEventListener('online', () => { state.online = true; setBanner(); if (state.route.view === 'home') loadHome(); });
window.addEventListener('offline', () => { state.online = false; setBanner(); });

/* --------------------------------------------------------------------- init */
(async function init() {
  setLang(prefs.get('uiLang', detectLang()));
  applyPrefs();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
  try { state.config = await api.config(); state.online = true; } catch (err) { if (err.offline) state.online = false; }
  setBanner();
  await route();
})();
