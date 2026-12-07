#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const OUT_DIR = path.join(ROOT, 'renders', 'p3_three');
const PREVIEW_DIR = path.join(ROOT, 'preview');
fs.mkdirSync(OUT_DIR, { recursive: true });
fs.mkdirSync(PREVIEW_DIR, { recursive: true });

const mode = process.argv.includes('--full') ? 'full' : 'preview';
const spec = JSON.parse(fs.readFileSync(path.join(ROOT, 'spec', 'flight_spec.json'), 'utf8'));
const totalFrames = spec.meta.total_frames;

const PORT = 5193;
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
    args: [
      '--use-gl=angle',
      '--use-angle=metal',
      '--ignore-gpu-blocklist',
      '--no-sandbox',
      '--window-size=600,1080',
    ],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 600, height: 1080, deviceScaleFactor: 1 });
  page.on('console', (m) => { if (m.type() === 'error') console.error('P3 CONSOLE ERR:', m.text()); });
  page.on('pageerror', (e) => console.error('P3 PAGEERR:', e.message));

  await page.goto(`http://127.0.0.1:${PORT}/panel3_threejs/index.html`, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForFunction(() => window.__THREE_READY === true, { timeout: 45000 });

  const t0 = Date.now();
  const targets = mode === 'preview'
    ? [
        { f: 92, out: path.join(PREVIEW_DIR, '03_p3_seam2_f092.png') },
        { f: 112, out: path.join(PREVIEW_DIR, '03_p3_pass1_f112.png') },
        { f: 304, out: path.join(PREVIEW_DIR, '03_p3_pass2_closeup_f304.png') },
      ]
    : Array.from({ length: totalFrames }, (_, f) => ({
        f,
        out: path.join(OUT_DIR, `frame_${String(f).padStart(4, '0')}.png`),
      }));

  for (let i = 0; i < targets.length; i++) {
    const { f, out } = targets[i];
    await page.evaluate((fi) => window.__THREE_RENDER(fi), f);
    await page.screenshot({ path: out, type: 'png' });
    if (mode === 'preview' || (i + 1) % 60 === 0 || i === targets.length - 1) {
      console.log(`Panel 3 (Three.js): ${i + 1}/${targets.length} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
    }
  }
} finally {
  if (browser) await browser.close();
  vite.kill('SIGTERM');
}
