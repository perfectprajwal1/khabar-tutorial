import CDP from 'chrome-remote-interface';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
const PORT = 9800 + Math.floor(Math.random() * 150);
const page = process.argv[2] || 'ep02-face.html';
const out = process.argv[3] || './shot.png';
const setup = process.argv[4] || '';
const chrome = spawn('/usr/bin/google-chrome', ['--headless=new', `--remote-debugging-port=${PORT}`, '--no-sandbox', '--disable-dev-shm-usage', '--hide-scrollbars', '--window-size=1080,1920', '--allow-file-access-from-files', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
for (let i = 0; i < 80; i++) { try { const v = await fetch(`http://127.0.0.1:${PORT}/json/version`); if (v.ok) break; } catch (e) {} await sleep(250); }
const client = await CDP({ port: PORT });
const { Page, Runtime, Emulation } = client;
await Page.enable(); await Runtime.enable();
await Emulation.setDeviceMetricsOverride({ width: 1080, height: 1920, deviceScaleFactor: 1, mobile: false });
await Page.navigate({ url: 'file://' + process.cwd() + '/' + page });
await sleep(1200);
await Runtime.evaluate({ expression: 'window.__boot && window.__boot()' });
await sleep(800);
if (setup) { await Runtime.evaluate({ expression: setup, awaitPromise: true }); await sleep(900); }
const { data } = await Page.captureScreenshot({ format: 'png' });
fs.writeFileSync(out, Buffer.from(data, 'base64'));
console.log('wrote', out);
await client.close(); chrome.kill('SIGKILL'); process.exit(0);
