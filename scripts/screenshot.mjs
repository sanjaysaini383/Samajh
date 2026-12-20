/* Headless Chrome screenshot with real mobile emulation + console capture, via the DevTools protocol.
   Usage: node scripts/screenshot.mjs <url> <out.png> [width=412] [height=915] [waitMs=4000]
   Env:   CHROME=<path to chrome/msedge>   SHOT_SCRIPT=<JS to run before capture (may return a Promise)>
          SHOT_PROFILE=<dir to reuse as the browser profile; default is a fresh temporary one>
   Prints console messages and uncaught exceptions, so it doubles as a smoke test for the UI. */
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [url, out, w = '412', h = '915', wait = '4000'] = process.argv.slice(2);
if (!url || !out) { console.error('usage: node scripts/screenshot.mjs <url> <out.png> [width] [height] [waitMs]'); process.exit(2); }
const CHROME = process.env.CHROME || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
].find((p) => existsSync(p));
if (!CHROME) { console.error('No Chrome/Edge found; set CHROME=<path>'); process.exit(2); }

const port = 9300 + Math.floor(Math.random() * 500);
// SHOT_PROFILE=<dir> reuses a profile across runs, which exercises the service worker and HTTP cache.
const profile = process.env.SHOT_PROFILE || mkdtempSync(join(tmpdir(), 'samajh-shot-'));
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, '--window-size=1200,900', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

try {
  let target;
  for (let i = 0; i < 60 && !target; i += 1) {
    try { target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json(); } catch { await sleep(250); }
  }
  if (!target) throw new Error('Chrome did not start');
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('ws error')); });
  let seq = 0; const pending = new Map(); const logs = [];
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) { const { res, rej } = pending.get(msg.id); pending.delete(msg.id); msg.error ? rej(new Error(msg.error.message)) : res(msg.result); return; }
    if (msg.method === 'Runtime.consoleAPICalled') logs.push(`[console.${msg.params.type}] ${msg.params.args.map((a) => a.value ?? a.description ?? '').join(' ')}`);
    if (msg.method === 'Runtime.exceptionThrown') logs.push(`[exception] ${msg.params.exceptionDetails.text} ${msg.params.exceptionDetails.exception?.description || ''}`);
    if (msg.method === 'Log.entryAdded' && msg.params.entry.level !== 'verbose') logs.push(`[${msg.params.entry.source}/${msg.params.entry.level}] ${msg.params.entry.text}`);
  };
  const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pending.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
  await send('Runtime.enable'); await send('Page.enable'); await send('Log.enable');
  const mobile = +w < 900; // a wide capture is a laptop, not a tablet in landscape
  await send('Emulation.setDeviceMetricsOverride', { width: +w, height: +h, deviceScaleFactor: mobile ? 2 : 1, mobile });
  await send('Emulation.setTouchEmulationEnabled', { enabled: mobile });
  await send('Page.navigate', { url });
  await sleep(+wait);
  if (process.env.SHOT_SCRIPT) { await send('Runtime.evaluate', { expression: process.env.SHOT_SCRIPT, awaitPromise: true }); await sleep(1500); }
  const { result } = await send('Runtime.evaluate', { expression: 'document.documentElement.scrollHeight', returnByValue: true });
  const height = Math.min(result.value || +h, 3200);
  const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: +w, height, scale: 1 } });
  writeFileSync(out, Buffer.from(data, 'base64'));
  console.log(`saved ${out} (${w}x${height})`);
  logs.forEach((l) => console.log(l));
  if (!logs.length) console.log('(no console messages)');
  ws.close();
} finally {
  chrome.kill();
}
