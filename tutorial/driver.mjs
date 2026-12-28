import CDP from 'chrome-remote-interface';
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const PAGE = process.argv[2] || 'ep02.html';
const SCEN = process.argv[3] || 'scenarios/ep02.json';
const OUT = process.argv[4] || './rec';

fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT + '/frames', { recursive: true });
const LOG = (m) => { try { fs.appendFileSync(OUT + '/progress.log', m + '\n'); } catch (e) {} };

const sleep = ms => new Promise(r => setTimeout(r, ms));
const PORT = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn('/usr/bin/google-chrome', [
  '--headless=new', `--remote-debugging-port=${PORT}`, '--no-sandbox', '--disable-dev-shm-usage',
  '--hide-scrollbars', '--window-size=1080,1920', '--force-color-profile=srgb',
  '--allow-file-access-from-files', '--disable-lcd-text', 'about:blank'
], { stdio: 'ignore' });
setTimeout(() => { LOG('WATCHDOG'); try { chrome.kill('SIGKILL'); } catch (e) {} process.exit(3); }, 200000);

for (let i = 0; i < 80; i++) {
  try { const v = await fetch(`http://127.0.0.1:${PORT}/json/version`); if (v.ok) break; } catch (e) {}
  await sleep(250);
}
const client = await CDP({ port: PORT });
const { Page, Runtime, Emulation, Input } = client;
await Page.enable(); await Runtime.enable();
await Emulation.setDeviceMetricsOverride({ width: 1080, height: 1920, deviceScaleFactor: 0.8, mobile: false });
await Page.navigate({ url: 'file://' + process.cwd() + '/' + PAGE });
for (let i = 0; i < 100; i++) {
  const { result } = await Runtime.evaluate({ expression: "document.readyState === 'complete'", returnByValue: true });
  if (result.value) break;
  await sleep(100);
}
for (let i = 0; i < 60; i++) {
  const { result } = await Runtime.evaluate({ expression: '!!window.__fontsReady', returnByValue: true });
  if (result.value) break;
  await sleep(100);
}

const frames = [];
let idx = 0;
Page.screencastFrame(async p => {
  frames.push({ name: String(idx++).padStart(5, '0') + '.jpg', t: p.metadata.timestamp, data: p.data });
  try { await Page.screencastFrameAck({ sessionId: p.sessionId }); } catch (e) {}
});

await Runtime.evaluate({ expression: `(()=>{
  const d=document.createElement('div');
  d.style.cssText='position:fixed;inset:0;pointer-events:none;z-index:99990;opacity:.01;background:#000';
  document.body.appendChild(d);
  let i=0; setInterval(()=>{ d.style.opacity=String(0.004+0.004*Math.sin(i++/6)); }, 95);
})()` });

// the screencast starts from the last composited frame; make sure that frame is the finished
// page and not the early paint the parser made before the grid was built
await Runtime.evaluate({ expression: 'new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,200))))', awaitPromise: true });
await Page.startScreencast({ format: 'jpeg', quality: 76, maxWidth: 1080, maxHeight: 1920, everyNthFrame: 1 });
// The caption band runs on video time, so it is armed as soon as there is a first frame to
// measure from, not later in the scenario where it would start half a second behind.
const scen = JSON.parse(fs.readFileSync(SCEN, 'utf8'));
const capStep = scen.find(s => s.op === 'captions');
if (capStep) {
  for (let i = 0; i < 60 && !frames.length; i++) await sleep(20);
  const tl = JSON.parse(fs.readFileSync(capStep.file, 'utf8'));
  // Paint the band once before the clock starts. The first caption is due a third of a
  // second in, and a cold first paint (fonts, the band's flex layout) can eat most of that,
  // which reads as an empty band on the opening frame. Rendering it, forcing layout and
  // waiting two frames here makes the real first paint cheap and the timing repeatable.
  await Runtime.evaluate({ expression: `(async () => {
    const el = document.getElementById('caption'), body = document.getElementById('capbody');
    if (!el || !body) return 'no band';
    const first = ${JSON.stringify(tl.captions)}[0];
    body.innerHTML = first.html; el.classList.add('on');
    el.getBoundingClientRect();
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const painted = body.getBoundingClientRect().height;
    el.classList.remove('on'); body.innerHTML = '';
    el.getBoundingClientRect();
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    return painted;
  })()`, awaitPromise: true }).then(r => LOG('caption band warmed, first line height ' + JSON.stringify(r && r.result && r.result.value)));
  const off = frames.length ? Math.max(0, Date.now() / 1000 - frames[0].t) : 0;
  await Runtime.evaluate({ expression: `window.__captions(${JSON.stringify(tl.captions)}, ${off.toFixed(3)})` });
  LOG('captions ' + tl.captions.length + ' offset ' + off.toFixed(3));
}
await sleep(400);

const marks = [];
const ev = (expr) => Runtime.evaluate({ expression: expr, awaitPromise: true, returnByValue: true });

const CHAR_CODE = { '=': { code: 'Equal', kc: 187 }, '(': { code: 'Digit9', kc: 57 }, ')': { code: 'Digit0', kc: 48 },
  ',': { code: 'Comma', kc: 188 }, '"': { code: 'Quote', kc: 222 }, '&': { code: 'Digit7', kc: 55 },
  ':': { code: 'Semicolon', kc: 186 }, '$': { code: 'Digit4', kc: 52 }, ' ': { code: 'Space', kc: 32 },
  '>': { code: 'Period', kc: 190 }, '<': { code: 'Comma', kc: 188 } };

async function typeText(text, delay = 110) {
  for (const ch of text) {
    const info = CHAR_CODE[ch] || (/[a-zA-Z]/.test(ch) ? { code: 'Key' + ch.toUpperCase(), kc: ch.toUpperCase().charCodeAt(0) }
      : /[0-9]/.test(ch) ? { code: 'Digit' + ch, kc: ch.charCodeAt(0) } : { code: '', kc: 0 });
    await Input.dispatchKeyEvent({ type: 'rawKeyDown', key: ch, code: info.code, windowsVirtualKeyCode: info.kc });
    await Input.dispatchKeyEvent({ type: 'char', key: ch, text: ch });
    await Input.dispatchKeyEvent({ type: 'keyUp', key: ch, code: info.code, windowsVirtualKeyCode: info.kc });
    await sleep(delay);
  }
}
async function pressEnter() {
  await Input.dispatchKeyEvent({ type: 'rawKeyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await Input.dispatchKeyEvent({ type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
}

let T0 = 0;
for (const st of scen) {
  if (st.mark) { marks.push({ name: st.mark, t: Date.now() / 1000 }); LOG('mark ' + st.mark + ' ' + (Date.now() / 1000 - T0).toFixed(2) + ' frames ' + frames.length); }
  switch (st.op) {
    case 'boot':
      await ev('window.__boot()');
      // the episode number on screen comes from the episode data, never from the file name
      if (process.env.EP_TAG) {
        await ev('document.querySelector(".tag").textContent = ' + JSON.stringify('TUTORIAL ' + process.env.EP_TAG));
        LOG('tag ' + process.env.EP_TAG);
      }
      T0 = Date.now() / 1000; break;
    case 'captions': break;   // armed above, on video time, before the scenario runs
    case 'sleep': await sleep(st.ms); break;
    case 'move': await ev(`window.__moveTo(${JSON.stringify(st.sel)}, ${st.dur || 650})`); await sleep(100); break;
    case 'click': await ev(`window.__clickAt(${JSON.stringify(st.sel)})`); break;
    case 'type': await typeText(st.text, st.delay || 110); break;
    case 'key': await pressEnter(); break;
    case 'grab': await ev(`window.__grab(${JSON.stringify(st.sel)}, ${st.hold || 700})`); break;
    case 'drag': await ev(`window.__drag(${JSON.stringify(st.from)}, ${JSON.stringify(st.to)}, ${st.dur || 900})`); break;
    case 'eval': await ev(st.expr); break;
    default: throw new Error('unknown op ' + st.op);
  }
}

LOG('stopping');
await Page.stopScreencast();
await sleep(300);
LOG('writing frames ' + frames.length);
for (let i = 0; i < frames.length; i += 40) {
  await Promise.all(frames.slice(i, i + 40).map(async f => {
    await fs.promises.writeFile(`${OUT}/frames/${f.name}`, Buffer.from(f.data, 'base64'));
    delete f.data;
  }));
}
LOG('frames written');
fs.writeFileSync(`${OUT}/meta.json`, JSON.stringify({ t0: T0, frames, marks, duration: Date.now() / 1000 - T0 }));
LOG('done ' + frames.length + ' frames, ' + (Date.now() / 1000 - T0).toFixed(1) + 's');
await client.close();
chrome.kill('SIGKILL');
process.exit(0);
