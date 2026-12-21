/* Records a scripted walk through the real app as video, for the demo film.
   Usage: node scripts/record_demo.mjs <flow> <outDir> [baseUrl=http://localhost:8000] [lessonId]
   Flows: desktop (1920x1080 laptop) or phone (390x844 at 2x).
   Env:   CHROME=<path to chrome/msedge>
   Drives headless Chrome over the DevTools protocol with a visible cursor, captures the screencast,
   writes <outDir>/<flow>.mp4 (30 fps, via ffmpeg) and <outDir>/<flow>.markers.json, the time in seconds
   at which each named step happened, so the film can cut to it. Nothing is mocked: every frame is the
   app as served. */
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [flow = 'desktop', outDir = 'recordings', base = 'http://localhost:8000', lesson = '51da1c3b3f'] = process.argv.slice(2);
const phone = flow === 'phone';
const W = phone ? 390 : 1920;
const H = phone ? 844 : 1080;
const DPR = phone ? 2 : 1;
const CHROME = process.env.CHROME || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
].find((p) => existsSync(p));
if (!CHROME) { console.error('No Chrome/Edge found; set CHROME=<path>'); process.exit(2); }

mkdirSync(outDir, { recursive: true });
const frameDir = mkdtempSync(join(tmpdir(), `samajh-rec-${flow}-`));
const profile = mkdtempSync(join(tmpdir(), 'samajh-rec-profile-'));
const port = 9800 + Math.floor(Math.random() * 100);
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', '--font-render-hinting=none',
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const CURSOR = `
(() => {
  if (document.getElementById('__cur')) return;
  const c = document.createElement('div');
  c.id = '__cur';
  c.innerHTML = '<svg width="${phone ? 34 : 54}" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M5 3l14 8.5-6.2 1.3L10 19 5 3z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  c.style.cssText = 'position:fixed;left:-80px;top:-80px;z-index:2147483647;pointer-events:none;transform-origin:5px 3px;transition:left .55s cubic-bezier(.2,.7,.2,1),top .55s cubic-bezier(.2,.7,.2,1),transform .12s ease;filter:drop-shadow(0 2px 4px rgba(0,0,0,.35))';
  document.body.appendChild(c);
})();`;

const frames = [];
const markers = [];
let t0 = 0;
let ws; let seq = 0; const pending = new Map();
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pending.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value;

async function connect() {
  let target;
  for (let i = 0; i < 60 && !target; i += 1) {
    try { target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(); } catch { await sleep(250); }
  }
  if (!target) throw new Error('Chrome did not start');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('ws error')); });
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) { const { res, rej } = pending.get(msg.id); pending.delete(msg.id); msg.error ? rej(new Error(msg.error.message)) : res(msg.result); return; }
    if (msg.method === 'Page.screencastFrame') {
      const now = Date.now();
      if (!t0) t0 = now;
      const file = join(frameDir, `f${String(frames.length).padStart(5, '0')}.jpg`);
      writeFileSync(file, Buffer.from(msg.params.data, 'base64'));
      frames.push({ file, t: (now - t0) / 1000 });
      send('Page.screencastFrameAck', { sessionId: msg.params.sessionId }).catch(() => {});
    }
    if (msg.method === 'Runtime.exceptionThrown') console.log(`[exception] ${msg.params.exceptionDetails.text}`);
  };
  await send('Runtime.enable'); await send('Page.enable');
  // Width emulation only: mobile mode moves sticky bars out of the screencast's visual viewport.
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DPR, mobile: false });
  await send('Emulation.setScrollbarsHidden', { hidden: true });
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `document.addEventListener('DOMContentLoaded', () => { ${CURSOR} });` });
}

/* ------------------------------------------------------------- actions */
const mark = (name) => { markers.push({ name, t: (Date.now() - t0) / 1000 }); console.log(`  ${markers[markers.length - 1].t.toFixed(2)}s ${name}`); };
let cur = { x: W + 40, y: H + 40 };

let recording = false;
async function goto(url) {
  if (!recording) { // the screencast starts with the first real page, so frame 0 is the app, not a blank tab
    await send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W * DPR, maxHeight: H * DPR, everyNthFrame: 1 });
    recording = true;
  }
  await send('Page.navigate', { url });
  await sleep(2200);
  await evaluate(CURSOR);
}

/* Centre of an element in viewport coordinates. target: a selector, or { sel, text } for the first
   element matching sel whose text contains text, or { sel, text, last: true } for the last. */
async function centre(target) {
  const spec = typeof target === 'string' ? { sel: target } : target;
  const r = await evaluate(`(() => {
    const all = [...document.querySelectorAll(${JSON.stringify(spec.sel)})];
    const hits = ${JSON.stringify(spec.text || '')} ? all.filter((e) => e.textContent.trim().includes(${JSON.stringify(spec.text || '')})) : all;
    const e = ${spec.last ? 'hits[hits.length - 1]' : 'hits[0]'};
    if (!e) return null;
    const b = e.getBoundingClientRect();
    return { x: b.left + b.width / 2, y: b.top + b.height / 2, w: b.width, h: b.height, inView: b.top >= 0 && b.bottom <= innerHeight };
  })()`);
  if (!r) throw new Error(`not found: ${JSON.stringify(target)}`);
  return r;
}

async function moveTo(target, settle = 650) {
  let c = typeof target === 'object' && 'x' in target && !target.sel ? target : await centre(target);
  if (c.inView === false) { // bring an off-screen control into view before the cursor travels to it
    const spec = typeof target === 'string' ? { sel: target } : target;
    await evaluate(`(() => { const all = [...document.querySelectorAll(${JSON.stringify(spec.sel)})]; const hits = ${JSON.stringify(spec.text || '')} ? all.filter((e) => e.textContent.trim().includes(${JSON.stringify(spec.text || '')})) : all; const e = ${spec.last ? 'hits[hits.length - 1]' : 'hits[0]'}; if (e) e.scrollIntoView({ behavior: 'smooth', block: 'center' }); })()`);
    await sleep(900);
    c = await centre(target);
  }
  cur = { x: Math.round(c.x), y: Math.round(c.y) };
  await evaluate(`(() => { const c = document.getElementById('__cur'); c.style.left = '${cur.x}px'; c.style.top = '${cur.y}px'; })()`);
  await sleep(settle);
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cur.x, y: cur.y });
}

async function click(target, after = 900) {
  if (target) await moveTo(target);
  await evaluate(`document.getElementById('__cur').style.transform = 'scale(.82)'`);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: cur.x, y: cur.y, button: 'left', clickCount: 1 });
  await sleep(90);
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: cur.x, y: cur.y, button: 'left', clickCount: 1 });
  await evaluate(`document.getElementById('__cur').style.transform = ''`);
  await sleep(after);
}

async function scrollTo(target, block = 'start', wait = 1000) {
  const spec = typeof target === 'string' ? { sel: target } : target;
  await evaluate(`(() => {
    const all = [...document.querySelectorAll(${JSON.stringify(spec.sel)})];
    const e = ${JSON.stringify(spec.text || '')} ? all.find((x) => x.textContent.trim().includes(${JSON.stringify(spec.text || '')})) : all[0];
    if (e) e.scrollIntoView({ behavior: 'smooth', block: ${JSON.stringify(block)} });
  })()`);
  await sleep(wait);
}

async function scrollBy(px, wait = 1000) { await evaluate(`window.scrollBy({ top: ${px}, behavior: 'smooth' })`); await sleep(wait); }

async function type(text, perChar = 85) {
  for (const ch of text) { await send('Input.insertText', { text: ch }); await sleep(perChar); }
}

/* --------------------------------------------------------------- flows */
async function desktopFlow() {
  await goto(`${base}/#/`);
  await sleep(600);
  mark('home');
  await moveTo({ sel: '.demo .seg button', text: 'R2' });
  await sleep(400);
  await click(null, 1500);
  await click({ sel: '.demo .seg button', text: 'R3' }, 1500);
  await click({ sel: '.demo .seg button', text: 'R1' }, 1200);
  mark('home-demo-done');
  await scrollTo('#create-form', 'start', 1200);
  mark('form');
  await click({ sel: '.seg-block button', text: 'Paste text' }, 1100);
  await click({ sel: '.seg-block button', text: 'Upload file' }, 1100);
  await click({ sel: '.seg-block button', text: 'Sample chapter' }, 900);
  mark('form-done');
  await evaluate(`window.scrollTo({ top: 0, behavior: 'smooth' })`);
  await sleep(1100);
  await click({ sel: '.hero-cta a', text: 'Open the sample chapter' }, 2200);
  mark('reader');
  await click({ sel: 'button', text: 'Skip, start at rung 1' }, 1200);
  mark('reader-clean');
  await scrollTo('#para-P4', 'start', 1200);
  mark('p4');
  await click({ sel: '#para-P4 .seg button', text: 'R2' }, 1800);
  mark('p4-r2');
  await click({ sel: '#para-P4 .seg button', text: 'R3' }, 1800);
  mark('p4-r3');
  await click({ sel: '#para-P4 .seg button', text: 'R1' }, 1400);
  mark('p4-r1');
  await moveTo({ sel: '#para-P4 .term', text: 'formulae' }, 700);
  await sleep(900);
  mark('p4-term');

  await click({ sel: '.tab', text: 'Check' }, 1800);
  mark('check');
  await click({ sel: '.opts label', text: 'Products' }, 700);
  await click({ sel: '.q .btn-primary', text: 'Check answer', last: true }, 1600);
  mark('check-wrong');
  await scrollTo({ sel: '.q', last: true }, 'start', 1000);
  await evaluate(`(() => { const q = [...document.querySelectorAll('.q')].pop(); if (q) q.scrollIntoView({ behavior: 'smooth', block: 'start' }); })()`);
  await sleep(1100);
  mark('check-hindi');
  await click({ sel: '.q .opts label', text: 'Reactants', last: true }, 700);
  await click({ sel: '.q .btn-primary', text: 'Check answer', last: true }, 1500);
  mark('check-hindi-right');
  await evaluate(`(() => { const d = document.querySelector('.diag'); if (d) d.scrollIntoView({ behavior: 'smooth', block: 'start' }); })()`);
  await sleep(1400);
  mark('diag');
  await evaluate(`window.scrollBy({ top: 420, behavior: 'smooth' })`);
  await sleep(1100);
  mark('diag-sibling');
  await click({ sel: '.diag .opts label', text: 'Reactant', last: true }, 700).catch(() => {});
  await click({ sel: '.diag .btn-primary', text: 'Check answer', last: true }, 1500).catch(() => {});
  mark('sibling-right');
  await evaluate(`(() => { const b = [...document.querySelectorAll('.q-next button, .q-next .btn')].pop(); if (b) b.scrollIntoView({ behavior: 'smooth', block: 'center' }); })()`);
  await sleep(900);
  await click({ sel: '.q-next button, .q-next .btn', text: 'Next', last: true }, 1500).catch(() => {});
  mark('next-question');

  await evaluate(`window.scrollTo({ top: 0, behavior: 'smooth' })`);
  await sleep(800);
  await click({ sel: '.tab', text: 'Progress' }, 1800);
  mark('progress');
  await scrollBy(260, 1400);
  mark('progress-rows');

  await evaluate(`window.scrollTo({ top: 0, behavior: 'smooth' })`);
  await sleep(700);
  await click({ sel: '.tab', text: 'Terms' }, 1600);
  mark('terms');
  await click('.search input', 500);
  await type('oxid');
  await sleep(1300);
  mark('terms-filtered');

  await click({ sel: '.tab', text: 'Review' }, 1800);
  mark('review');
  await scrollTo('.review-card .compare', 'start', 1200);
  mark('review-compare');
  await click({ sel: '.review-rung .choice label', text: 'ok' }, 700);
  await click({ sel: '.review-rung .btn-primary', text: 'Save verdict' }, 1500);
  mark('review-saved');

  await evaluate(`window.scrollTo({ top: 0, behavior: 'smooth' })`);
  await sleep(900);
  await click({ sel: '.lesson-head button', text: 'Share pack' }, 1800);
  mark('share');
  await click('#btn-ui-lang', 1800);
  mark('hindi-ui');
  await scrollBy(300, 1200);
  mark('end');
}

async function phoneFlow() {
  await goto(`${base}/#/lesson/${lesson}/read`);
  await sleep(600);
  mark('reader');
  await click({ sel: 'button', text: 'Skip' }, 1000);
  await scrollTo('#para-P2', 'start', 1100);
  mark('p2');
  await click({ sel: '#para-P2 .seg button', text: 'R2' }, 1600);
  mark('p2-r2');
  await click({ sel: '#para-P2 .seg button', text: 'R1' }, 1300);
  mark('p2-r1');
  await scrollBy(420, 1200);
  mark('p2-terms');
  await click({ sel: '.tab', text: 'Check' }, 1600);
  mark('check');
  await click({ sel: '.opts label', text: 'Reactants' }, 600);
  await click({ sel: '.q .btn-primary', text: 'Check answer', last: true }, 1500);
  mark('check-right');
  await scrollBy(260, 1000);
  mark('end');
}

/* ----------------------------------------------------------------- main */
try {
  await connect();
  await (phone ? phoneFlow() : desktopFlow());
  await sleep(600);
  await send('Page.stopScreencast').catch(() => {});
  ws.close();
} catch (err) {
  console.error('recording failed:', err.message);
  process.exitCode = 1;
} finally {
  const exited = new Promise((r) => chrome.once('exit', r));
  chrome.kill();
  await Promise.race([exited, sleep(5000)]);
}

if (frames.length > 1) {
  const list = frames.map((f, i) => {
    const d = i + 1 < frames.length ? Math.max(frames[i + 1].t - f.t, 1 / 60) : 0.5;
    return `file '${f.file.replace(/\\/g, '/')}'\nduration ${d.toFixed(4)}`;
  }).join('\n') + `\nfile '${frames[frames.length - 1].file.replace(/\\/g, '/')}'\n`;
  const listFile = join(frameDir, 'list.txt');
  writeFileSync(listFile, list);
  const out = join(outDir, `${flow}.mp4`);
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listFile, '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-movflags', '+faststart', out], { stdio: 'inherit' });
  if (r.status !== 0) { console.error('ffmpeg failed'); process.exitCode = 1; }
  writeFileSync(join(outDir, `${flow}.markers.json`), JSON.stringify({ width: W * DPR, height: H * DPR, frames: frames.length, seconds: frames[frames.length - 1].t + 0.5, markers }, null, 2));
  console.log(`wrote ${out}: ${frames.length} frames, ${(frames[frames.length - 1].t + 0.5).toFixed(1)} s, ${markers.length} markers`);
}
for (const dir of [frameDir, profile]) { try { rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 400 }); } catch (_) { /* Chrome may still hold a lock; the temp dir is harmless */ } }
