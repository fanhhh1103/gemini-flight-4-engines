#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const OUT_DIR = path.join(ROOT, 'renders', 'p2_motion');
const PREVIEW_DIR = path.join(ROOT, 'preview');
fs.mkdirSync(OUT_DIR, { recursive: true });
fs.mkdirSync(PREVIEW_DIR, { recursive: true });

const mode = process.argv.includes('--full') ? 'full' : 'preview';
const spec = JSON.parse(fs.readFileSync(path.join(ROOT, 'spec', 'flight_spec.json'), 'utf8'));
const totalFrames = spec.meta.total_frames;

const PORT = 5192;
const vite = spawn('npx', ['vite', '--port', String(PORT), '--host', '127.0.0.1'], {
  cwd: ROOT,
  stdio: ['ignore', 'pipe', 'pipe'],
});

await new Promise((resolve, reject) => {
  let buf = '';
  const timer = setTimeout(() => reject(new Error('Vite timeout: ' + buf)), 15000);
  const onData = (d) => {
    buf += d.toString();
    if (buf.includes(String(PORT))) { clearTimeout(timer); resolve(); }
  };
  vite.stdout.on('data', onData);
  vite.stderr.on('data', onData);
});

function detectChrome() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  const candidates = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ];
  return candidates.find((p) => fs.existsSync(p)) || candidates[0];
}

let browser;
try {
  browser = await puppeteer.launch({
    executablePath: detectChrome(),
    headless: 'new',
    args: ['--no-sandbox', '--window-size=600,1080'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 600, height: 1080, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => console.error('P2 PAGEERR:', e.message));

  await page.goto(`http://127.0.0.1:${PORT}/panel2_motion_canvas/index.html`, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForFunction(() => window.__MC_READY === true, { timeout: 20000 });

  const t0 = Date.now();
  const targets = mode === 'preview'
    ? [
        { f: 49, out: path.join(PREVIEW_DIR, '02_p2_seam1_f049.png') },
        { f: 68, out: path.join(PREVIEW_DIR, '02_p2_pass1_f068.png') },
        { f: 334, out: path.join(PREVIEW_DIR, '02_p2_pass2_closeup_f334.png') },
      ]
    : Array.from({ length: totalFrames }, (_, f) => ({
        f,
        out: path.join(OUT_DIR, `frame_${String(f).padStart(4, '0')}.png`),
      }));

  for (let i = 0; i < targets.length; i++) {
    const { f, out } = targets[i];
    const dataUrl = await page.evaluate((fi) => {
      window.__MC_RENDER(fi);
      return document.getElementById('mc-canvas').toDataURL('image/png');
    }, f);
    const b64 = dataUrl.split(',')[1];
    fs.writeFileSync(out, Buffer.from(b64, 'base64'));
    if (mode === 'preview' || (i + 1) % 70 === 0 || i === targets.length - 1) {
      console.log(`Panel 2 (Motion Canvas): ${i + 1}/${targets.length} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
    }
  }
} finally {
  if (browser) await browser.close();
  vite.kill('SIGTERM');
}
