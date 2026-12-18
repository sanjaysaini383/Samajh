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
    queue = splitSentences(text);
    if (!queue.length) { onEnd && onEnd(); return; }
    active = true;
    const voice = pickVoice(lang);
    onStart && onStart({ voice: voice ? voice.name : null });
    const next = () => {
      if (!active || !queue.length) { active = false; onEnd && onEnd(); return; }
      const u = new SpeechSynthesisUtterance(queue.shift());
      u.lang = lang;
      if (voice) u.voice = voice;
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
