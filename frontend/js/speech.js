/* On-device speech: Web Speech API text-to-speech and speech-to-text. Zero cost, works on most
   Android phones (Chrome) with downloaded Indic voices. The server can plug in Bhashini/Sarvam later. */

const synth = typeof window !== 'undefined' ? window.speechSynthesis : undefined;
const Recognition = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : undefined;

let voicesCache = [];
if (synth) {
  const load = () => { voicesCache = synth.getVoices() || []; };
  load();
  if (typeof synth.addEventListener === 'function') synth.addEventListener('voiceschanged', load);
}

function pickVoice(lang) {
  const base = lang.split('-')[0].toLowerCase();
  const exact = voicesCache.find((v) => v.lang.toLowerCase() === lang.toLowerCase());
  if (exact) return exact;
  const loose = voicesCache.find((v) => v.lang.toLowerCase().startsWith(base));
  return loose || null;
}

/* Chrome cuts long utterances; speaking sentence by sentence is reliable and lets us stop quickly. */
function splitSentences(text) {
  return text
    .replace(/\s+/g, ' ')
    .split(/(?<=[.!?।])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

const DEVANAGARI = /[\u0900-\u097F]/;
const LATIN = /[A-Za-z]/;

/* Rung 1 mixes Hindi prose with English terms. A Hindi voice mangles the English and an English voice
   mangles the Hindi, so each sentence is cut into runs by script and every run gets the matching
   voice. Punctuation, digits and symbols stay with the run they follow. Runs shorter than three
   letters (an "a", a unit) are folded into their neighbour so the voice does not flicker. */
export function splitByScript(sentence, primaryLang = 'hi-IN') {
  const primary = primaryLang.startsWith('hi') ? 'hi-IN' : 'en-IN';
  const other = primary === 'hi-IN' ? 'en-IN' : 'hi-IN';
  const runs = [];
  let current = null;
  for (const ch of sentence) {
    const lang = DEVANAGARI.test(ch) ? 'hi-IN' : LATIN.test(ch) ? 'en-IN' : null;
    if (current && (lang === null || lang === current.lang)) { current.text += ch; continue; }
    if (current && lang !== current.lang) { current = { lang, text: ch }; runs.push(current); continue; }
    current = { lang: lang || primary, text: ch };
    runs.push(current);
  }
  const letters = (r) => (r.text.match(r.lang === 'hi-IN' ? /[\u0900-\u097F]/g : /[A-Za-z]/g) || []).length;
  const merged = [];
  for (const r of runs) {
    const last = merged[merged.length - 1];
    if (last && (last.lang === r.lang || letters(r) < 3)) { last.text += r.text; continue; }
    if (last && letters(last) < 3) { last.text += r.text; last.lang = r.lang; continue; }
    merged.push({ ...r });
  }
  return merged.filter((r) => r.text.trim()).map((r) => ({ lang: [primary, other].includes(r.lang) ? r.lang : primary, text: r.text.trim() }));
}

let queue = [];
let active = false;

export const tts = {
  supported: Boolean(synth),
  speaking: () => active,
  stop() {
    queue = [];
    active = false;
    if (synth) synth.cancel();
  },
  speak(text, lang = 'hi-IN', { onEnd, onStart, rate = 0.95 } = {}) {
    if (!synth) { onEnd && onEnd(); return; }
    this.stop();
    queue = splitSentences(text).flatMap((sentence) => splitByScript(sentence, lang));
    if (!queue.length) { onEnd && onEnd(); return; }
    active = true;
    const voices = { 'hi-IN': pickVoice('hi-IN'), 'en-IN': pickVoice('en-IN') || pickVoice('en') };
    const voice = voices[lang.startsWith('hi') ? 'hi-IN' : 'en-IN'];
    onStart && onStart({ voice: voice ? voice.name : null });
    const next = () => {
      if (!active || !queue.length) { active = false; onEnd && onEnd(); return; }
      const run = queue.shift();
      const u = new SpeechSynthesisUtterance(run.text);
      u.lang = run.lang;
      if (voices[run.lang]) u.voice = voices[run.lang];
      u.rate = rate;
      u.onend = next;
      u.onerror = (e) => { if (e.error === 'interrupted' || e.error === 'canceled') { active = false; onEnd && onEnd(); } else next(); };
      synth.speak(u);
    };
    next();
  },
  hasVoiceFor(lang) { return Boolean(pickVoice(lang)); },
};

export const stt = {
  supported: Boolean(Recognition),
  /* Returns a stop() function. onResult(text, isFinal). */
  listen(lang = 'hi-IN', { onResult, onEnd, onError } = {}) {
    if (!Recognition) { onError && onError(new Error('unsupported')); return () => {}; }
    const rec = new Recognition();
    rec.lang = lang;
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    let finalText = '';
    rec.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const r = event.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      onResult && onResult((finalText + interim).trim(), Boolean(finalText) && !interim);
    };
    rec.onerror = (e) => onError && onError(new Error(e.error || 'speech error'));
    rec.onend = () => onEnd && onEnd(finalText.trim());
    try { rec.start(); } catch (e) { onError && onError(e); }
    return () => { try { rec.stop(); } catch (_) { /* ignore */ } };
  },
};
