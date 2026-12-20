/* "Ask about this paragraph": the tutor answers only from the chapter, at the rung the learner is on,
   and cites paragraphs as [P4]. Citations are buttons that jump to the paragraph. */

import { api } from './api.js';
import { t } from './i18n.js';
import { stt, tts } from './speech.js';
import { icon } from './icons.js';
import { el, session, paragraphsOf, firstWords, rungText } from './session.js';

const histories = new Map(); // lesson id -> [{role, content}]

function renderAnswer(text, onCite) {
  const node = el('div', { class: 'answer' });
  const parts = text.split(/(\[P\d+\])/g);
  for (const part of parts) {
    const m = /^\[(P\d+)\]$/.exec(part);
    if (m) node.append(el('button', { class: 'cite', type: 'button', onclick: () => onCite(m[1]) }, m[1]));
    else node.append(document.createTextNode(part));
  }
  return node;
}

export function renderAsk(root, pack, { paragraphId = '', rung = null, onCite } = {}) {
  root.replaceChildren();
  const paras = paragraphsOf(pack).filter((p) => p.r1);
  const history = histories.get(pack.id) || [];
  histories.set(pack.id, history);

  const paraSel = el('select', { id: 'ask-para', 'aria-label': t('ask_paragraph') },
    el('option', { value: '' }, '—'),
    paras.map((p) => el('option', { value: p.id, selected: p.id === paragraphId || null }, `${p.id} · ${firstWords(p.source, 6)}`)));
  const rungSel = el('select', { id: 'ask-rung', 'aria-label': t('ask_rung') }, [1, 2, 3].map((r) => el('option', { value: String(r) }, t(`rung_${r}_long`))));
  rungSel.value = String(rung || (paragraphId ? session.rungOf(paragraphId) : session.defaultRung()));
  paraSel.addEventListener('change', () => { if (paraSel.value) rungSel.value = String(session.rungOf(paraSel.value)); });

  const log = el('div', { class: 'chat', 'aria-live': 'polite' });
  const input = el('textarea', { placeholder: t('ask_placeholder'), rows: 2, 'aria-label': t('ask_title') });
  const send = el('button', { class: 'btn btn-primary btn-icon', type: 'button', 'aria-label': t('send'), title: t('send') }, icon('send', 18));
  const mic = el('button', { class: 'btn btn-icon', type: 'button', 'aria-label': t('mic'), title: t('mic') }, icon('mic', 18));
  let stop = null;

  const drawLog = () => {
    log.replaceChildren(...history.map((m) => {
      const bubble = el('div', { class: `msg ${m.role === 'user' ? 'user' : 'bot'}` });
      if (m.role === 'user') bubble.append(m.content);
      else {
        bubble.append(renderAnswer(m.content, (pid) => onCite && onCite(pid)));
        if (tts.supported && m.content) bubble.append(el('div', { class: 'msg-tools' }, el('button', { class: 'btn btn-sm btn-ghost', type: 'button',
          onclick: () => tts.speak(m.content, Number(rungSel.value) === 1 ? 'hi-IN' : 'en-IN') }, icon('volume'), t('listen'))));
      }
      return bubble;
    }));
    log.scrollTop = log.scrollHeight;
  };

  const submit = async () => {
    const question = input.value.trim();
    if (!question) return;
    if (!navigator.onLine) { document.dispatchEvent(new CustomEvent('samajh:toast', { detail: t('ask_offline') })); return; }
    input.value = '';
    send.disabled = true;
    const prior = history.slice(-8);
    history.push({ role: 'user', content: question });
    const answer = { role: 'assistant', content: '' };
    history.push(answer);
    drawLog();
    const thinking = el('div', { class: 'msg bot muted' }, t('thinking'));
    log.append(thinking);
    try {
      await api.ask(pack.id, { question, history: prior, paragraph_id: paraSel.value, rung: Number(rungSel.value), participant: session.participant },
        (_, full) => { answer.content = full; thinking.remove(); drawLog(); });
      if (!answer.content) { answer.content = '(no answer)'; }
    } catch (err) {
      answer.content = err.offline ? t('ask_offline') : `${t('error_generic')}: ${err.message}`;
    } finally {
      thinking.remove();
      drawLog();
      send.disabled = false;
    }
  };

  send.addEventListener('click', submit);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(); } });
  mic.addEventListener('click', () => {
    if (!stt.supported) { document.dispatchEvent(new CustomEvent('samajh:toast', { detail: t('stt_unsupported') })); return; }
    if (stop) { stop(); return; }
    mic.classList.add('mic-on');
    input.placeholder = t('listening');
    stop = stt.listen(Number(rungSel.value) === 1 ? 'hi-IN' : 'en-IN', {
      onResult: (text) => { input.value = text; },
      onEnd: () => { stop = null; mic.classList.remove('mic-on'); input.placeholder = t('ask_placeholder'); },
      onError: () => { stop = null; mic.classList.remove('mic-on'); input.placeholder = t('ask_placeholder'); },
    });
  });

  const context = el('div', { class: 'ask-context muted small' });
  const drawContext = () => {
    const p = paras.find((x) => x.id === paraSel.value);
    context.textContent = p ? firstWords(rungText(p, Number(rungSel.value)), 30) : '';
  };
  paraSel.addEventListener('change', drawContext);
  rungSel.addEventListener('change', drawContext);
  drawContext();

  root.append(el('div', { class: 'panel' },
    el('div', { class: 'panel-head' }, el('div', {}, el('h2', {}, t('ask_title')), el('p', { class: 'small muted' }, t('ask_intro')))),
    el('div', { class: 'ask-toolbar' },
      el('label', { class: 'field', for: 'ask-para' }, el('span', {}, t('ask_paragraph')), paraSel),
      el('label', { class: 'field', for: 'ask-rung' }, el('span', {}, t('ask_rung')), rungSel)),
    context,
    log,
    el('div', { class: 'composer' }, input, mic, send)));
  drawLog();
  if (paragraphId) input.focus();
}
