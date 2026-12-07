/**
 * Panel 2 — Genuine @motion-canvas/core Vector Motion Graphics Scene
 * Renders strip x in [420, 1020] (600x1080, 60px bleed on both sides of [480, 960])
 * Uses real @motion-canvas/core tweening & easing primitives (easeOutElastic, easeOutBack, easeInOutCubic, clamp, map)
 * aligned pixel-for-pixel with spec/flight_spec.json!
 */
import {
  easeOutElastic,
  easeOutBack,
  easeInOutCubic,
  easeOutCubic,
  clamp,
  map,
} from '@motion-canvas/core';

const STRIP_X0 = 420; // World pixel X corresponding to canvas x = 0
const STRIP_W = 600;
const H = 1080;

const canvas = document.getElementById('mc-canvas');
const ctx = canvas.getContext('2d');

let SPEC = null;
let FLOWERS = [];
let TIMELINE_SHAPES = [];
let BUTTERFLIES = [];
let FAR_RIDGE_TREES = [];
let MID_RIDGE_SHRUBS = [];

function seededRand(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function interpCurveY(pts, worldX) {
  if (worldX <= pts[0][0]) return pts[0][1];
  if (worldX >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
  let lo = 0, hi = pts.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (pts[mid][0] <= worldX) lo = mid;
    else hi = mid;
  }
  const t = (worldX - pts[lo][0]) / Math.max(1e-5, pts[hi][0] - pts[lo][0]);
  return pts[lo][1] + (pts[hi][1] - pts[lo][1]) * t;
}

function drawStarPolygon(cx, cy, outerR, innerR, points, rot = -Math.PI / 2) {
  ctx.beginPath();
  const total = points * 2;
  for (let i = 0; i < total; i++) {
    const a = rot + (i * Math.PI) / points;
    const r = i % 2 === 0 ? outerR : innerR;
    const px = cx + Math.cos(a) * r;
    const py = cy + Math.sin(a) * r;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.closePath();
}

function drawRoundedStar5(cx, cy, outerR, innerR, rot = -Math.PI / 2) {
  // Smooth rounded-tip 5-point chibi star hairpin silhouette
  const pts = [];
  for (let i = 0; i < 10; i++) {
    const a = rot + (i * Math.PI) / 5;
    const r = i % 2 === 0 ? outerR : innerR;
    pts.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]);
  }
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const prev = pts[(i + 9) % 10];
    const curr = pts[i];
    const next = pts[(i + 1) % 10];
    const blend = i % 2 === 0 ? 0.24 : 0.16;
    const p1x = curr[0] + (prev[0] - curr[0]) * blend;
    const p1y = curr[1] + (prev[1] - curr[1]) * blend;
    const p2x = curr[0] + (next[0] - curr[0]) * blend;
    const p2y = curr[1] + (next[1] - curr[1]) * blend;
    if (i === 0) ctx.moveTo(p1x, p1y);
    else ctx.lineTo(p1x, p1y);
    ctx.quadraticCurveTo(curr[0], curr[1], p2x, p2y);
  }
  ctx.closePath();
}

function drawFourPointSparkle(cx, cy, rx, ry, rot = 0) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.beginPath();
  ctx.moveTo(0, -ry);
  ctx.quadraticCurveTo(rx * 0.24, -ry * 0.24, rx, 0);
  ctx.quadraticCurveTo(rx * 0.24, ry * 0.24, 0, ry);
  ctx.quadraticCurveTo(-rx * 0.24, ry * 0.24, -rx, 0);
  ctx.quadraticCurveTo(-rx * 0.24, -ry * 0.24, 0, -ry);
  ctx.closePath();
  ctx.restore();
}

function initProceduralProps() {
  const rand = seededRand(2026);
  const mainPts = SPEC.landmarks.hill_curves.main_crest;
  const distPts = SPEC.landmarks.hill_curves.distant;
  const midPts = SPEC.landmarks.hill_curves.mid_ridge;
  const palette = ['#fffdf5', '#ffd84a', '#ff9db8', '#c8f0ff'];

  // Filter flowers off the cream dirt path!
  const pathPts = SPEC.landmarks.dirt_path;
  const pathHalfW = (wx, wy) => {
    for (const p of pathPts) {
      if (Math.abs(p.sy - wy) < 28) {
        const hw = Math.max(12, p.ppu * 0.65);
        if (Math.abs(p.sx - wx) < hw) return true;
      }
    }
    return false;
  };
  FLOWERS = [];
  for (let i = 0; i < 110; i++) {
    const wx = STRIP_X0 + 10 + rand() * (STRIP_W - 20);
    const yTop = interpCurveY(mainPts, wx);
    const wy = yTop + 18 + rand() * (H - yTop - 32);
    if (pathHalfW(wx, wy)) continue;
    const df = (wy - yTop) / Math.max(1, H - yTop);
    FLOWERS.push({
      wx, wy,
      r: 3.0 + 4.8 * df,
      col: palette[Math.floor(rand() * palette.length)],
      phase: rand() * Math.PI * 2,
    });
  }

  // Geometric pops along the horizon timeline bar!
  const shapeCols = ['#ff6b6b', '#ffd166', '#06d6a0', '#4cc9f0', '#b583ff'];
  TIMELINE_SHAPES = [];
  for (let i = 0; i < 24; i++) {
    const wx = 460 + i * 22 + (rand() - 0.5) * 6;
    const wy = interpCurveY(mainPts, wx) - 4;
    TIMELINE_SHAPES.push({
      wx, wy,
      kind: i % 3, // 0=triangle, 1=circle, 2=square
      col: shapeCols[i % shapeCols.length],
      size: 6 + (i % 3) * 3,
      stemH: (i % 4 === 0) ? (38 + (i % 3) * 16) : 0,
    });
  }

  // Stylized flat-vector trees & scalloped shrubs tucked cleanly along the far ridge
  // Left & right clusters avoid the central SWOOP! zone (lx ~ 260..380)
  FAR_RIDGE_TREES = [
    // Left distant grove
    { wx: 492, kind: 'shrub', r: 15, h: 12 },
    { wx: 516, kind: 'round', r: 14, h: 24 },
    { wx: 540, kind: 'cypress', r: 9.5, h: 28 },
    { wx: 562, kind: 'round', r: 12, h: 20 },
    { wx: 586, kind: 'shrub', r: 16, h: 11 },
    // Gentle tiny distant accents in middle valley (kept very low!)
    { wx: 644, kind: 'shrub', r: 12, h: 8 },
    // Right distant grove
    { wx: 822, kind: 'shrub', r: 14, h: 10 },
    { wx: 848, kind: 'cypress', r: 10, h: 30 },
    { wx: 874, kind: 'round', r: 15, h: 25 },
    { wx: 898, kind: 'round', r: 11.5, h: 19 },
    { wx: 922, kind: 'cypress', r: 9, h: 26 },
    { wx: 944, kind: 'shrub', r: 15, h: 11 },
  ].map((tr) => ({ ...tr, wy: interpCurveY(distPts, tr.wx) }));

  // Mid-ridge lush flat-vector tree/shrub cluster tucked behind main_crest on the left seam
  // Continues naturally from Panel 1's bush near sx=460..515 without blocking the timeline track!
  MID_RIDGE_SHRUBS = [
    { wx: 468, r: 26, h: 20, tone: 0 },
    { wx: 504, r: 22, h: 18, tone: 1 },
    { wx: 536, r: 17, h: 14, tone: 0 },
    { wx: 568, r: 14, h: 11, tone: 1 },
  ].map((sh) => ({ ...sh, wy: interpCurveY(midPts, sh.wx) }));

  // 4 tiny fluttering geometric butterflies hovering over the meadow daisies!
  BUTTERFLIES = [
    { baseWx: 615, baseWy: 948, col: '#ffd166', accent: '#ff9f1c', size: 9.8, phase: 0.4, speed: 1.35, ampX: 22, ampY: 13 },
    { baseWx: 762, baseWy: 862, col: '#ff85b3', accent: '#ffe0ef', size: 8.8, phase: 2.1, speed: 1.55, ampX: 19, ampY: 11 },
    { baseWx: 868, baseWy: 920, col: '#4cc9f0', accent: '#d8f6ff', size: 9.6, phase: 3.9, speed: 1.25, ampX: 24, ampY: 14 },
    { baseWx: 702, baseWy: 998, col: '#c59bff', accent: '#f0e2ff', size: 8.6, phase: 5.2, speed: 1.48, ampX: 18, ampY: 10 },
  ];
}

function drawUnionCelCloud(puffs, isRibbon) {
  // Exact Motion Canvas bold-outlined union cel cloud (zero ugly interior circle lines!)
  const ink = '#1a2138';
  const strokeW = isRibbon ? 4.5 : 6.0;
  const syScale = isRibbon ? 0.68 : 1.0;

  ctx.save();
  // Pass 1: Thick dark outer silhouette ink stroke
  ctx.fillStyle = ink;
  for (const p of puffs) {
    const x = p.sx - STRIP_X0;
    const y = p.sy;
    const r = p.sr;
    ctx.beginPath();
    ctx.ellipse(x, y, r + strokeW, r * syScale + strokeW, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Pass 2: Soft lavender-periwinkle underside shadow fill
  ctx.fillStyle = isRibbon ? '#dde6f5' : '#cdd8f0';
  for (const p of puffs) {
    const x = p.sx - STRIP_X0;
    const y = p.sy;
    const r = p.sr;
    ctx.beginPath();
    ctx.ellipse(x, y, r, r * syScale, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Pass 3: Crisp sunlit warm cream inner volume shifted slightly up-right!
  ctx.fillStyle = '#fff9ee';
  for (const p of puffs) {
    const x = p.sx - STRIP_X0 + (isRibbon ? 0 : p.sr * 0.08);
    const y = p.sy - (isRibbon ? p.sr * 0.12 : p.sr * 0.14);
    const r = p.sr * 0.90;
    ctx.beginPath();
    ctx.ellipse(x, y, r, r * syScale, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // Pass 4: Warm sunlit inner cream-gold highlight arcs on cloud crowns!
  ctx.lineCap = 'round';
  if (!isRibbon) {
    for (let i = 0; i < puffs.length; i++) {
      const p = puffs[i];
      if (p.sr < 72) continue;
      const x = p.sx - STRIP_X0 + p.sr * 0.05;
      const y = p.sy - p.sr * 0.08;
      // Soft warm cream-butter rim glow arc
      ctx.strokeStyle = 'rgba(255, 241, 198, 0.85)';
      ctx.lineWidth = Math.max(4.5, p.sr * 0.075);
      ctx.beginPath();
      ctx.arc(x, y, p.sr * 0.76, -Math.PI * 0.72, -Math.PI * 0.24);
      ctx.stroke();

      // Crisp pure-white inner specular highlight tick on top crown
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.95)';
      ctx.lineWidth = Math.max(3.0, p.sr * 0.042);
      ctx.beginPath();
      ctx.arc(x + 2, y - 2, p.sr * 0.79, -Math.PI * 0.62, -Math.PI * 0.34);
      ctx.stroke();
    }

    // Subtle internal cel fold arcs for extra crispness
    ctx.strokeStyle = 'rgba(26, 33, 56, 0.22)';
    ctx.lineWidth = 2.5;
    for (let i = 0; i < puffs.length; i += 2) {
      const p = puffs[i];
      const x = p.sx - STRIP_X0;
      const y = p.sy;
      ctx.beginPath();
      ctx.arc(x, y, p.sr * 0.72, Math.PI * 0.58, Math.PI * 0.92);
      ctx.stroke();
    }
  } else {
    // Subtle sunlit cream crest arcs on horizon ribbon puffs
    ctx.strokeStyle = 'rgba(255, 252, 236, 0.9)';
    ctx.lineWidth = 3.2;
    for (let i = 0; i < puffs.length; i += 2) {
      const p = puffs[i];
      const x = p.sx - STRIP_X0;
      const y = p.sy - p.sr * 0.08;
      ctx.beginPath();
      ctx.ellipse(x, y, p.sr * 0.65, p.sr * syScale * 0.65, 0, -Math.PI * 0.72, -Math.PI * 0.28);
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawFarRidgeTrees() {
  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  const ink = '#1a2138';

  for (const tr of FAR_RIDGE_TREES) {
    const x = tr.wx - STRIP_X0;
    const baseY = tr.wy + 3;

    if (tr.kind === 'shrub') {
      // Scalloped 3-lobe flat-vector ridge shrub
      ctx.fillStyle = '#6da4bc';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.arc(x - tr.r * 0.55, baseY - tr.h * 0.3, tr.r * 0.52, Math.PI, 0);
      ctx.arc(x, baseY - tr.h * 0.55, tr.r * 0.68, Math.PI * 1.05, -Math.PI * 0.05);
      ctx.arc(x + tr.r * 0.58, baseY - tr.h * 0.28, tr.r * 0.48, Math.PI, 0);
      ctx.lineTo(x + tr.r * 1.05, baseY + 4);
      ctx.lineTo(x - tr.r * 1.05, baseY + 4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Sunlit cool-sage cap arc
      ctx.strokeStyle = '#a9d7e3';
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.arc(x, baseY - tr.h * 0.52, tr.r * 0.48, -Math.PI * 0.78, -Math.PI * 0.25);
      ctx.stroke();
    } else if (tr.kind === 'round') {
      // Stylized flat-vector lollipop tree
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.moveTo(x, baseY + 2);
      ctx.lineTo(x, baseY - tr.h * 0.62);
      ctx.stroke();

      const cy = baseY - tr.h * 0.88;
      ctx.fillStyle = '#5f9cb5';
      ctx.beginPath();
      ctx.arc(x, cy, tr.r, 0, Math.PI * 2);
      ctx.fill();
      // Sunlit upper-right cel crescent
      ctx.fillStyle = '#7bb8cc';
      ctx.beginPath();
      ctx.arc(x + tr.r * 0.12, cy - tr.r * 0.14, tr.r * 0.76, 0, Math.PI * 2);
      ctx.fill();
      // Crisp outer outline
      ctx.strokeStyle = ink;
      ctx.lineWidth = 2.3;
      ctx.beginPath();
      ctx.arc(x, cy, tr.r, 0, Math.PI * 2);
      ctx.stroke();
      // Subtle highlight arc
      ctx.strokeStyle = '#bce3ec';
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      ctx.arc(x, cy, tr.r * 0.72, -Math.PI * 0.72, -Math.PI * 0.26);
      ctx.stroke();
    } else {
      // Stylized flat-vector slender cypress / pine
      ctx.strokeStyle = ink;
      ctx.lineWidth = 3.0;
      ctx.beginPath();
      ctx.moveTo(x, baseY + 2);
      ctx.lineTo(x, baseY - tr.h * 0.35);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(x, baseY - tr.h - 4);
      ctx.bezierCurveTo(x + tr.r * 1.15, baseY - tr.h * 0.62, x + tr.r * 1.05, baseY - tr.h * 0.22, x, baseY - tr.h * 0.18);
      ctx.bezierCurveTo(x - tr.r * 1.05, baseY - tr.h * 0.22, x - tr.r * 1.15, baseY - tr.h * 0.62, x, baseY - tr.h - 4);
      ctx.closePath();
      ctx.fillStyle = '#5690ab';
      ctx.fill();
      ctx.strokeStyle = ink;
      ctx.lineWidth = 2.2;
      ctx.stroke();

      // Sunlit right half highlight strip
      ctx.beginPath();
      ctx.moveTo(x + 1, baseY - tr.h);
      ctx.quadraticCurveTo(x + tr.r * 0.72, baseY - tr.h * 0.55, x + tr.r * 0.45, baseY - tr.h * 0.26);
      ctx.strokeStyle = '#9dd0df';
      ctx.lineWidth = 2.2;
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawMidRidgeShrubs() {
  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  const ink = '#1a2138';

  for (const sh of MID_RIDGE_SHRUBS) {
    const x = sh.wx - STRIP_X0;
    const baseY = sh.wy + 6;
    const baseCol = sh.tone === 0 ? '#57ad4a' : '#6cc252';
    const hiCol = sh.tone === 0 ? '#84d862' : '#9be870';

    ctx.beginPath();
    ctx.arc(x - sh.r * 0.58, baseY - sh.h * 0.35, sh.r * 0.56, Math.PI * 0.92, -Math.PI * 0.05);
    ctx.arc(x, baseY - sh.h * 0.72, sh.r * 0.72, Math.PI * 1.02, -Math.PI * 0.04);
    ctx.arc(x + sh.r * 0.6, baseY - sh.h * 0.32, sh.r * 0.52, Math.PI * 0.95, 0);
    ctx.lineTo(x + sh.r * 1.12, baseY + 12);
    ctx.lineTo(x - sh.r * 1.12, baseY + 12);
    ctx.closePath();
    ctx.fillStyle = baseCol;
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.6;
    ctx.stroke();

    // Sunlit warm green cel highlight arc
    ctx.strokeStyle = hiCol;
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.arc(x + 1, baseY - sh.h * 0.72, sh.r * 0.48, -Math.PI * 0.78, -Math.PI * 0.22);
    ctx.stroke();
  }
  ctx.restore();
}

function drawButterflies(t) {
  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  const ink = '#1a2138';

  for (const bf of BUTTERFLIES) {
    const phase = t * bf.speed + bf.phase;
    const wx = bf.baseWx + Math.sin(phase) * bf.ampX;
    const wy = bf.baseWy + Math.sin(phase * 2.0 + 0.6) * bf.ampY;
    const vx = Math.cos(phase) * bf.ampX * bf.speed;
    const vy = Math.cos(phase * 2.0 + 0.6) * bf.ampY * bf.speed * 2.0;
    const lx = wx - STRIP_X0;
    const ly = wy;

    // Delicate tiny dotted flight loop trail behind butterfly
    ctx.save();
    ctx.strokeStyle = 'rgba(255, 253, 245, 0.55)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    for (let k = 0; k <= 10; k++) {
      const p2 = phase - k * 0.075;
      const tx = bf.baseWx + Math.sin(p2) * bf.ampX - STRIP_X0;
      const ty = bf.baseWy + Math.sin(p2 * 2.0 + 0.6) * bf.ampY;
      if (k === 0) ctx.moveTo(tx, ty);
      else ctx.lineTo(tx, ty);
    }
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();

    const flap = 0.28 + 0.72 * Math.abs(Math.sin(t * 17.5 + bf.phase * 3.1));
    const heading = Math.atan2(vy, vx) * 0.22;
    const s = bf.size;

    ctx.save();
    ctx.translate(lx, ly);
    ctx.rotate(heading);

    // Paired geometric flat-vector wings (upper + lower teardrops)
    for (const dir of [-1, 1]) {
      ctx.save();
      ctx.scale(dir * flap, 1);

      // Upper wing
      ctx.beginPath();
      ctx.moveTo(0, -1);
      ctx.bezierCurveTo(s * 0.5, -s * 1.15, s * 1.45, -s * 0.95, s * 1.18, -s * 0.12);
      ctx.quadraticCurveTo(s * 0.65, s * 0.18, 0, 0.5);
      ctx.closePath();
      ctx.fillStyle = bf.col;
      ctx.fill();
      ctx.strokeStyle = ink;
      ctx.lineWidth = 1.8;
      ctx.stroke();

      // Inner geometric wing dot
      ctx.fillStyle = bf.accent;
      ctx.beginPath();
      ctx.arc(s * 0.68, -s * 0.42, s * 0.22, 0, Math.PI * 2);
      ctx.fill();

      // Lower wing
      ctx.beginPath();
      ctx.moveTo(0, 0.5);
      ctx.bezierCurveTo(s * 0.85, s * 0.12, s * 1.02, s * 0.88, s * 0.42, s * 0.95);
      ctx.quadraticCurveTo(s * 0.1, s * 0.85, 0, 2.5);
      ctx.closePath();
      ctx.fillStyle = bf.col;
      ctx.fill();
      ctx.strokeStyle = ink;
      ctx.lineWidth = 1.7;
      ctx.stroke();

      ctx.restore();
    }

    // Tiny crisp body & antennae
    ctx.fillStyle = ink;
    ctx.beginPath();
    ctx.ellipse(0, 0.5, 1.5, s * 0.45, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.moveTo(-0.5, -s * 0.35);
    ctx.quadraticCurveTo(-2.5, -s * 0.78, -4.0, -s * 0.82);
    ctx.moveTo(0.5, -s * 0.35);
    ctx.quadraticCurveTo(2.5, -s * 0.78, 4.0, -s * 0.82);
    ctx.stroke();

    ctx.restore();
  }
  ctx.restore();
}

function drawRoundedRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

function drawEasingCard(x, y, w, h, title, codeTokens, easeFn, progress, openScale, accentCol = '#ffbe3b', tilt = -0.028, bezierSpec = null) {
  if (openScale <= 0.01) return;
  ctx.save();
  ctx.translate(x + w * 0.5, y + h * 0.5);
  ctx.scale(openScale, openScale);
  ctx.rotate(tilt);
  ctx.translate(-w * 0.5, -h * 0.5);

  const ink = '#1a2138';

  // Drop shadow block (hard crisp offset vector shadow!)
  ctx.fillStyle = 'rgba(20, 28, 48, 0.25)';
  drawRoundedRect(7, 9, w, h, 16);
  ctx.fill();

  // White card body + bold dark ink outline
  ctx.fillStyle = '#fffdf8';
  ctx.strokeStyle = ink;
  ctx.lineWidth = 4.0;
  drawRoundedRect(0, 0, w, h, 16);
  ctx.fill();
  ctx.stroke();

  // Subtle top bar tint
  ctx.save();
  drawRoundedRect(2, 2, w - 4, 34, [14, 14, 0, 0]);
  ctx.fillStyle = '#f3f6fc';
  ctx.fill();
  ctx.strokeStyle = '#dce3f2';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(2, 36);
  ctx.lineTo(w - 2, 36);
  ctx.stroke();
  ctx.restore();

  // macOS-style traffic light dots
  const dots = ['#ff6b6b', '#ffd166', '#06d6a0'];
  dots.forEach((c, idx) => {
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.arc(20 + idx * 15.5, 19, 4.8, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.7;
    ctx.stroke();
  });

  // Code font title
  ctx.fillStyle = ink;
  ctx.font = '700 17.5px "Menlo", "SF Mono", monospace';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(title, 70, 19.5);

  // Live syntax-highlighted code subtitle pill!
  const subY = 44;
  ctx.fillStyle = '#eef3fc';
  drawRoundedRect(14, subY, w - 28, 22, 6);
  ctx.fill();
  ctx.strokeStyle = '#d3ddef';
  ctx.lineWidth = 1.2;
  ctx.stroke();

  ctx.font = '600 10.6px "Menlo", "SF Mono", monospace';
  ctx.textBaseline = 'middle';
  let cxText = 21;
  for (const [tok, col] of codeTokens) {
    ctx.fillStyle = col;
    ctx.fillText(tok, cxText, subY + 11.5);
    cxText += ctx.measureText(tok).width;
  }

  // Graph plotting area
  const gx = 24, gy = 74, gw = w - 48, gh = h - 88;
  const baseLineY = gy + gh;
  const topLineY = gy + gh * 0.24;
  const spanY = baseLineY - topLineY;

  // Subtle dashed grid & baseline
  ctx.strokeStyle = '#d8e0ef';
  ctx.lineWidth = 1.7;
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(gx, baseLineY); ctx.lineTo(gx + gw, baseLineY);
  ctx.moveTo(gx, topLineY); ctx.lineTo(gx + gw, topLineY);
  ctx.stroke();
  ctx.setLineDash([]);

  // Left vertical dashed axis (teal)
  ctx.strokeStyle = '#2ec4b6';
  ctx.lineWidth = 2.6;
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(gx, gy + 2);
  ctx.lineTo(gx, baseLineY);
  ctx.stroke();
  ctx.setLineDash([]);

  // Live animated Bezier tangent handles (P1, P2)!
  const pClamped = clamp(0, 1, progress);
  const pulse = Math.sin(pClamped * Math.PI * 2.0) * 0.045;
  const bSpec = bezierSpec || { p1x: 0.24, p1y: 1.05, p2x: 0.68, p2y: 0.96 };
  const p0x = gx, p0y = baseLineY;
  const p3x = gx + gw, p3y = topLineY;
  const p1x = gx + (bSpec.p1x + pulse * 0.6) * gw;
  const p1y = baseLineY - (bSpec.p1y + pulse * 0.7) * spanY;
  const p2x = gx + (bSpec.p2x - pulse * 0.6) * gw;
  const p2y = baseLineY - (bSpec.p2y - pulse * 0.5) * spanY;

  // Tangent vector stems
  ctx.strokeStyle = '#7c5cff';
  ctx.lineWidth = 2.0;
  ctx.setLineDash([4, 3]);
  ctx.beginPath();
  ctx.moveTo(p0x, p0y); ctx.lineTo(p1x, p1y);
  ctx.moveTo(p3x, p3y); ctx.lineTo(p2x, p2y);
  ctx.stroke();
  ctx.setLineDash([]);

  // Full faint preview curve
  ctx.strokeStyle = 'rgba(26, 33, 56, 0.18)';
  ctx.lineWidth = 2.8;
  ctx.beginPath();
  for (let i = 0; i <= 60; i++) {
    const u = i / 60;
    const ev = easeFn(u);
    const px = gx + u * gw;
    const py = baseLineY - ev * spanY;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.stroke();

  // Animated active glowing curve up to `progress`!
  ctx.strokeStyle = '#e63946';
  ctx.lineWidth = 3.8;
  ctx.lineCap = 'round';
  ctx.beginPath();
  const steps = Math.max(2, Math.floor(pClamped * 60));
  let curX = gx, curY = baseLineY;
  for (let i = 0; i <= steps; i++) {
    const u = (i / steps) * pClamped;
    const ev = easeFn(u);
    curX = gx + u * gw;
    curY = baseLineY - ev * spanY;
    if (i === 0) ctx.moveTo(curX, curY);
    else ctx.lineTo(curX, curY);
  }
  ctx.stroke();

  // Subtle vertical playhead drop line from active bead
  ctx.strokeStyle = 'rgba(230, 57, 70, 0.32)';
  ctx.lineWidth = 1.6;
  ctx.setLineDash([3, 3]);
  ctx.beginPath();
  ctx.moveTo(curX, curY);
  ctx.lineTo(curX, baseLineY);
  ctx.stroke();
  ctx.setLineDash([]);

  // Draw P1 & P2 Bezier handle knobs + crisp mini badges (positioned 100% clear of curve & bead!)
  const p1Off = bSpec.p1Off || [12, -8];
  const p2Off = bSpec.p2Off || [-14, -10];
  for (const [hx, hy, label, offX, offY] of [
    [p1x, p1y, 'P1', p1Off[0], p1Off[1]],
    [p2x, p2y, 'P2', p2Off[0], p2Off[1]],
  ]) {
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#7c5cff';
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.arc(hx, hy, 4.6, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#5e3ee8';
    ctx.font = '700 9.5px "Menlo", "SF Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, hx + offX, hy + offY);
  }

  // Origin & end anchor dots
  for (const [ax, ay] of [[p0x, p0y], [p3x, p3y]]) {
    ctx.fillStyle = '#fff';
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.arc(ax, ay, 4.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  // Bouncing golden/cyan keyframe bead!
  ctx.fillStyle = accentCol;
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.arc(curX, curY, 7.2, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(curX - 2.0, curY - 2.0, 2.0, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

function drawHorizonPlayhead(planeWx, t, mainPts) {
  // Smoothly tracks Hakimi's X along the horizon dashed timeline ruler!
  const lx = planeWx - STRIP_X0;
  // Fade gracefully across the 60px bleeds outside visible [60..540]
  const fadeL = clamp(0, 1, (lx - 10) / 48);
  const fadeR = clamp(0, 1, (STRIP_W - 10 - lx) / 48);
  const alpha = Math.min(fadeL, fadeR);
  if (alpha <= 0.02) return;

  const wy = interpCurveY(mainPts, planeWx) - 18;
  const ink = '#1a2138';
  const crimson = '#e63946';

  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  // Delicate vertical dotted laser guide above playhead
  ctx.strokeStyle = 'rgba(230, 57, 70, 0.42)';
  ctx.lineWidth = 2.0;
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(lx, wy - 52);
  ctx.lineTo(lx, wy - 15);
  ctx.stroke();
  ctx.setLineDash([]);

  // Crisp vertical crimson playhead needle piercing the ruler
  ctx.strokeStyle = ink;
  ctx.lineWidth = 6.2;
  ctx.beginPath();
  ctx.moveTo(lx, wy - 16);
  ctx.lineTo(lx, wy + 17);
  ctx.stroke();
  ctx.strokeStyle = crimson;
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(lx, wy - 15);
  ctx.lineTo(lx, wy + 16);
  ctx.stroke();

  // Inverted pentagon playhead scrubber head perched proudly above the ruler
  ctx.beginPath();
  ctx.moveTo(lx - 9.5, wy - 30);
  ctx.lineTo(lx + 9.5, wy - 30);
  ctx.lineTo(lx + 9.5, wy - 20);
  ctx.lineTo(lx, wy - 11);
  ctx.lineTo(lx - 9.5, wy - 20);
  ctx.closePath();
  ctx.fillStyle = crimson;
  ctx.fill();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.4;
  ctx.stroke();

  // Tiny white specular notch on scrubber head
  ctx.fillStyle = '#fff5f5';
  ctx.fillRect(lx - 5.2, wy - 27.2, 10.4, 2.5);

  // Floating compact timecode pill right below the ruler (clamped inside visible seams!)
  const pillW = 76;
  const pillH = 24;
  const pillCx = clamp(104, 496, lx);
  const pillX = pillCx - pillW * 0.5;
  const pillY = wy + 17;

  // Offset drop shadow
  ctx.fillStyle = 'rgba(26, 33, 56, 0.25)';
  drawRoundedRect(pillX + 3, pillY + 3, pillW, pillH, 12);
  ctx.fill();

  // Pill body
  ctx.fillStyle = ink;
  drawRoundedRect(pillX, pillY, pillW, pillH, 12);
  ctx.fill();
  ctx.strokeStyle = '#ffd166';
  ctx.lineWidth = 2.2;
  ctx.stroke();

  // Pulsing live crimson record dot inside pill
  ctx.fillStyle = '#ff4d5a';
  ctx.beginPath();
  ctx.arc(pillX + 12.5, pillY + pillH * 0.5, 3.4, 0, Math.PI * 2);
  ctx.fill();

  // Compact monospace timecode e.g. "02.27s"
  const tc = `${t < 10 ? '0' : ''}${t.toFixed(2)}s`;
  ctx.fillStyle = '#fffdf8';
  ctx.font = '700 12.5px "Menlo", "SF Mono", monospace';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(tc, pillX + 20.5, pillY + pillH * 0.5 + 0.5);

  ctx.restore();
}

function drawComicActionBadge(zx, zy, label, env, rot, accentMain) {
  if (env <= 0.02) return;
  ctx.save();
  ctx.translate(zx, zy);
  ctx.scale(env, env);
  ctx.rotate(rot);

  const ink = '#1a2138';

  // Snappy radial comic kinetic speed-burst ticks around the badge!
  const tickCount = 12;
  for (let i = 0; i < tickCount; i++) {
    const a = (i / tickCount) * Math.PI * 2 + 0.14;
    const isMajor = i % 2 === 0;
    const rxIn = isMajor ? 58 : 64;
    const ryIn = isMajor ? 24 : 27;
    const rxOut = isMajor ? 84 : 78;
    const ryOut = isMajor ? 36 : 33;
    const x0 = Math.cos(a) * rxIn;
    const y0 = Math.sin(a) * ryIn;
    const x1 = Math.cos(a) * rxOut;
    const y1 = Math.sin(a) * ryOut;

    // Tapered comic burst wedge
    const nx = -Math.sin(a);
    const ny = Math.cos(a);
    const hw = isMajor ? 4.2 : 2.8;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1 + nx * hw, y1 + ny * hw);
    ctx.lineTo(x1 - nx * hw, y1 - ny * hw);
    ctx.closePath();
    ctx.fillStyle = isMajor ? '#ffffff' : (i % 4 === 1 ? accentMain : '#4cc9f0');
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.0;
    ctx.stroke();
  }

  // Two crisp comic 4-point sparkle accents flanking the text
  for (const [sx, sy, sr, col] of [
    [-76, -18, 9.0, '#ffffff'],
    [79, -14, 8.2, '#4cc9f0'],
  ]) {
    drawFourPointSparkle(sx, sy, sr, sr, 0.2);
    ctx.fillStyle = col;
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 2.0;
    ctx.stroke();
  }

  // Hard offset graphic shadow under comic text
  ctx.font = '900 34px "Avenir Next", "Arial Black", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  ctx.fillStyle = ink;
  ctx.fillText(label, 3.5, 4.5);

  // Thick cel outline + sunny yellow-gold gradient fill
  ctx.lineWidth = 7.5;
  ctx.strokeStyle = ink;
  ctx.strokeText(label, 0, 0);

  const tg = ctx.createLinearGradient(0, -18, 0, 18);
  tg.addColorStop(0, '#fff49c');
  tg.addColorStop(0.55, accentMain);
  tg.addColorStop(1, '#ff9f1c');
  ctx.fillStyle = tg;
  ctx.fillText(label, 0, 0);

  ctx.restore();
}

function drawHakimiBiplaneVector(scale2d, t, propAngle, isReturnPass) {
  /**
   * Upgraded silky Japanese cel-vector Hakimi (official 星猫 chibi design) + Red Biplane!
   * Macro anchors locked pixel-for-pixel to flight_spec.json & adjacent engine seams:
   *   Fuselage center (0, 0), facing RIGHT (+X)
   *   Head center (hx = -7, hy = -47), Upper wing y = -36..-23, Lower wing y = 8..19
   *   Propeller hub (86, -3), Main wheel (30, 45), Tail fin x = -98..-61
   */
  ctx.save();
  ctx.scale(scale2d, scale2d);

  const ink = '#1a2138';
  const redMain = '#e2363c';
  const redHi = '#ff726a';
  const redDark = '#991b28';
  const cream = '#fff5e0';
  const wood = '#b8733d';
  const periBase = '#7587de';
  const periLight = '#99a8f0';
  const periDark = '#5262b5';
  const orchidPink = '#eb98dc';
  const sakuraInner = '#ffb3cf';
  const skinBase = '#fff3ea';

  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  const fillStroke = (fill, lw = 2.8, strokeCol = ink) => {
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (lw > 0) { ctx.strokeStyle = strokeCol; ctx.lineWidth = lw; ctx.stroke(); }
  };

  // =========================================================================
  // 1. FLOATING GOLDEN NANO BANANA + ROTATING DASHED ORBIT + SPARKLE TICKS!
  // =========================================================================
  const banBob = Math.sin(t * 4.2) * 5.0;
  ctx.save();
  ctx.translate(-114, -26 + banBob);

  // Rotating dashed vector orbit ring
  ctx.save();
  ctx.rotate(t * 1.45);
  ctx.strokeStyle = '#ffd166';
  ctx.lineWidth = 2.2;
  ctx.setLineDash([5, 4]);
  ctx.beginPath();
  ctx.arc(0, 0, 17.5, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([]);

  // Orbiting vector sparkle ticks!
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + 0.35;
    const sx = Math.cos(a) * 19.5;
    const sy = Math.sin(a) * 19.5;
    if (i % 2 === 0) {
      drawFourPointSparkle(sx, sy, 4.8, 4.8, a);
      fillStroke('#fff7b8', 1.3);
    } else {
      ctx.fillStyle = '#4cc9f0';
      ctx.strokeStyle = ink;
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.arc(sx, sy, 2.3, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  }
  ctx.restore();

  // Sculpted cel-shaded golden Nano Banana
  ctx.beginPath();
  ctx.moveTo(-7.5, 11.5);
  ctx.bezierCurveTo(6.5, 10.5, 12.0, -1.5, 6.2, -11.5);
  ctx.bezierCurveTo(3.6, -13.2, 0.2, -12.4, -0.8, -10.5);
  ctx.bezierCurveTo(3.4, -3.5, 0.8, 4.6, -8.8, 8.2);
  ctx.quadraticCurveTo(-10.2, 10.0, -7.5, 11.5);
  ctx.closePath();
  const banGrad = ctx.createLinearGradient(-8, -10, 10, 10);
  banGrad.addColorStop(0, '#fff29c');
  banGrad.addColorStop(0.5, '#ffd84a');
  banGrad.addColorStop(1, '#f0a61a');
  fillStroke(banGrad, 2.3);

  // Banana specular highlight & brown stem tips
  ctx.strokeStyle = '#fffce0';
  ctx.lineWidth = 1.9;
  ctx.beginPath();
  ctx.moveTo(3.5, -7.5);
  ctx.quadraticCurveTo(6.2, 0.2, -2.5, 7.6);
  ctx.stroke();
  ctx.fillStyle = '#5c3317';
  ctx.beginPath();
  ctx.arc(2.8, -11.8, 1.8, 0, Math.PI * 2);
  ctx.arc(-8.6, 9.8, 1.4, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // =========================================================================
  // 2. LANDING GEAR STRUTS & VINTAGE SPOKED WHEEL
  // =========================================================================
  ctx.strokeStyle = ink;
  ctx.lineWidth = 5.4;
  ctx.beginPath();
  ctx.moveTo(22, 16); ctx.lineTo(30, 44);
  ctx.moveTo(46, 16); ctx.lineTo(30, 44);
  ctx.stroke();
  ctx.strokeStyle = '#6c738a';
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  ctx.moveTo(22, 16); ctx.lineTo(30, 44);
  ctx.moveTo(46, 16); ctx.lineTo(30, 44);
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(30, 45, 11.5, 0, Math.PI * 2);
  fillStroke('#2c3042', 3.0);
  // Subtle tire highlight arc
  ctx.strokeStyle = '#515875';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.arc(30, 45, 8.6, -Math.PI * 0.82, -Math.PI * 0.2);
  ctx.stroke();
  // Cream hubcap + brass axle bolt
  ctx.beginPath();
  ctx.arc(30, 45, 5.4, 0, Math.PI * 2);
  fillStroke('#ffecc2', 1.8);
  ctx.beginPath();
  ctx.arc(30, 45, 2.0, 0, Math.PI * 2);
  fillStroke('#e8a224', 1.0);

  // =========================================================================
  // 3. BIG FLUFFY PERIWINKLE CAT TAIL (arching proudly behind cockpit & hair!)
  // =========================================================================
  const tailWag = Math.sin(t * 8.2) * 5.5;
  const tailWag2 = Math.cos(t * 8.2) * 3.2;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(-24, -22);
  // Graceful soaring S-arch rising cleanly above her back hair locks!
  ctx.bezierCurveTo(-36, -42 + tailWag * 0.3, -46, -73 + tailWag * 0.7, -66, -68 + tailWag);
  ctx.bezierCurveTo(-80, -64 + tailWag, -85, -48 + tailWag + tailWag2 * 0.5, -75, -40 + tailWag);
  // Fluffy fur tuft notches at curled tail tip (signature 星猫 fluff!)
  ctx.lineTo(-69, -45 + tailWag * 0.9);
  ctx.lineTo(-73, -49 + tailWag * 0.85);
  ctx.bezierCurveTo(-66, -56 + tailWag * 0.72, -56, -54 + tailWag * 0.58, -46, -38 + tailWag * 0.35);
  ctx.bezierCurveTo(-39, -28, -32, -20, -24, -18);
  ctx.closePath();
  const tailGrad = ctx.createLinearGradient(-24, -20, -78, -68);
  tailGrad.addColorStop(0, periDark);
  tailGrad.addColorStop(0.38, periBase);
  tailGrad.addColorStop(1, periLight);
  fillStroke(tailGrad, 2.7);

  // Soft glossy highlight along upper tail ridge
  ctx.strokeStyle = 'rgba(228, 236, 255, 0.80)';
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(-40, -48 + tailWag * 0.45);
  ctx.quadraticCurveTo(-56, -67 + tailWag * 0.82, -70, -62 + tailWag * 0.95);
  ctx.stroke();
  ctx.restore();

  // =========================================================================
  // 4. TAIL FIN, RUDDER TRIM & TAIL WHEEL
  // =========================================================================
  ctx.beginPath();
  ctx.moveTo(-84, -3);
  ctx.bezierCurveTo(-93, -15, -99, -28, -96, -34);
  ctx.quadraticCurveTo(-86, -37, -75, -34);
  ctx.lineTo(-61, -6);
  ctx.closePath();
  fillStroke(redMain, 3.0);

  // Tail fin cel highlight & cream rudder trim stripe
  ctx.beginPath();
  ctx.moveTo(-91, -18);
  ctx.lineTo(-93, -31);
  ctx.lineTo(-82, -32);
  ctx.lineTo(-77, -18);
  ctx.closePath();
  ctx.fillStyle = redHi;
  ctx.fill();

  ctx.strokeStyle = cream;
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(-87, -23);
  ctx.lineTo(-71, -24);
  ctx.stroke();

  // Tail skid wheel
  ctx.beginPath();
  ctx.arc(-79, 11, 5.2, 0, Math.PI * 2);
  fillStroke('#2c3042', 2.2);
  ctx.beginPath();
  ctx.arc(-79, 11, 2.0, 0, Math.PI * 2);
  ctx.fillStyle = cream;
  ctx.fill();

  // =========================================================================
  // 5. MAIN STREAMLINED CRIMSON FUSELAGE + TRIM + RIVETS
  // =========================================================================
  ctx.beginPath();
  ctx.moveTo(-86, -4);
  ctx.bezierCurveTo(-50, -21, 18, -22, 76, -18);
  ctx.quadraticCurveTo(86, 0, 76, 17);
  ctx.bezierCurveTo(28, 25, -36, 19, -84, 7);
  ctx.closePath();
  fillStroke(redMain, 3.2);

  // Upper cel highlight band
  ctx.beginPath();
  ctx.moveTo(-72, -4);
  ctx.quadraticCurveTo(0, -18, 64, -14);
  ctx.lineTo(64, -6.5);
  ctx.quadraticCurveTo(0, -9, -72, -1);
  ctx.closePath();
  ctx.fillStyle = redHi;
  ctx.fill();

  // Lower cel belly shadow
  ctx.beginPath();
  ctx.moveTo(-72, 5);
  ctx.quadraticCurveTo(16, 17.5, 68, 12);
  ctx.lineTo(66, 17);
  ctx.quadraticCurveTo(16, 23, -72, 8);
  ctx.closePath();
  ctx.fillStyle = redDark;
  ctx.fill();

  // Crisp twin racing stripe (cream + gold pinstripe)
  ctx.strokeStyle = cream;
  ctx.lineWidth = 4.4;
  ctx.beginPath();
  ctx.moveTo(-71, 0);
  ctx.quadraticCurveTo(8, 3, 66, -1);
  ctx.stroke();
  ctx.strokeStyle = '#ffd166';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(-69, 3.4);
  ctx.quadraticCurveTo(8, 6.2, 65, 2.4);
  ctx.stroke();

  // Subtle fuselage panel seam + gleaming rivets!
  ctx.strokeStyle = 'rgba(26, 33, 56, 0.35)';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(-40, -13); ctx.lineTo(-40, 12);
  ctx.moveTo(14, -17); ctx.lineTo(14, 17);
  ctx.stroke();

  ctx.fillStyle = '#ffe9b8';
  for (const [rx, ry] of [[-44, -9], [-44, 7], [-36, -9], [-36, 7], [10, -12], [10, 11], [58, -13], [58, -5], [58, 5], [58, 12]]) {
    ctx.beginPath();
    ctx.arc(rx, ry, 1.35, 0, Math.PI * 2);
    ctx.fill();
  }

  // Horizontal stabilizer accent bar on tail
  ctx.beginPath();
  ctx.ellipse(-74, -2, 13, 3.2, -0.05, 0, Math.PI * 2);
  fillStroke(redHi, 2.0);

  // =========================================================================
  // 6. CREAM VINTAGE ENGINE COWL + BRASS COLLAR + EXHAUST SLOTS
  // =========================================================================
  ctx.beginPath();
  ctx.moveTo(63, -19);
  ctx.lineTo(80, -17);
  ctx.quadraticCurveTo(88, 0, 78, 17);
  ctx.lineTo(62, 18);
  ctx.closePath();
  fillStroke(cream, 3.0);

  // Cool cream underside shadow on cowl
  ctx.beginPath();
  ctx.moveTo(63, 8);
  ctx.lineTo(81, 8);
  ctx.quadraticCurveTo(80, 13, 77, 16);
  ctx.lineTo(63, 17);
  ctx.closePath();
  ctx.fillStyle = '#e6d2a5';
  ctx.fill();

  // Brass cowling trim collar
  ctx.strokeStyle = '#e8a832';
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(64.5, -17);
  ctx.lineTo(63.5, 16);
  ctx.stroke();

  // Cute engine exhaust louver pills
  ctx.fillStyle = '#4a3f4d';
  for (const ey of [-8.5, -2.5, 3.5]) {
    ctx.beginPath();
    ctx.roundRect(70, ey, 7.5, 2.8, 1.4);
    ctx.fill();
  }

  // =========================================================================
  // 7. SNAPPING TWO-TONE RED BEZIER PILOT SCARF (trailing from neck!)
  // =========================================================================
  const scarfTop = [], scarfBot = [];
  for (let k = 0; k <= 10; k++) {
    const u = k / 10;
    const sx = -12 - u * 82;
    const wy = -25 + Math.sin(t * 14.0 - u * 5.4) * (6.6 * u + 1.3) - u * 3.0;
    const hw = 5.4 - u * 1.1;
    scarfTop.push([sx, wy - hw]);
    scarfBot.push([sx, wy + hw]);
  }
  ctx.beginPath();
  ctx.moveTo(scarfTop[0][0], scarfTop[0][1]);
  for (let k = 1; k < scarfTop.length; k++) ctx.lineTo(scarfTop[k][0], scarfTop[k][1]);
  // Swallowtail notch at scarf tip
  const tipX = (scarfTop[10][0] + scarfBot[10][0]) * 0.5 + 8;
  const tipY = (scarfTop[10][1] + scarfBot[10][1]) * 0.5;
  ctx.lineTo(tipX, tipY);
  for (let k = scarfBot.length - 1; k >= 0; k--) ctx.lineTo(scarfBot[k][0], scarfBot[k][1]);
  ctx.closePath();
  const scGrad = ctx.createLinearGradient(-12, -25, -94, -25);
  scGrad.addColorStop(0, '#ff4752');
  scGrad.addColorStop(0.6, '#e62e3d');
  scGrad.addColorStop(1, '#ff646e');
  fillStroke(scGrad, 2.5);

  // Subtle silk fold stripe along scarf
  ctx.strokeStyle = 'rgba(255, 215, 215, 0.55)';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  for (let k = 0; k <= 8; k++) {
    const px = scarfTop[k][0];
    const py = scarfTop[k][1] + 2.6;
    if (k === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.stroke();

  // =========================================================================
  // 8. QUILTED LEATHER COCKPIT RIM
  // =========================================================================
  ctx.beginPath();
  ctx.ellipse(-8, -19, 21, 7.2, 0, 0, Math.PI * 2);
  fillStroke('#6b3b24', 2.6);
  ctx.strokeStyle = '#a0603e';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.ellipse(-8, -20.2, 16, 4.2, 0, Math.PI * 1.05, Math.PI * 1.95);
  ctx.stroke();

  // =========================================================================
  // 9. OFFICIAL CHIBI HAKIMI (星猫.jpg FAITHFUL CEL-VECTOR!)
  // =========================================================================
  const hx = -7, hy = -47;
  const hairWave1 = Math.sin(t * 10.5) * 3.6;
  const hairWave2 = Math.sin(t * 10.5 - 1.3) * 4.4;

  // --- 9A. Multi-lock flowing wavy back hair (Periwinkle -> Orchid-Pink gradient!) ---
  const backHairGrad = ctx.createLinearGradient(hx - 6, hy - 14, hx - 44, hy + 20);
  backHairGrad.addColorStop(0, periBase);
  backHairGrad.addColorStop(0.52, '#a78ce2');
  backHairGrad.addColorStop(1, orchidPink);

  const backHairShadowGrad = ctx.createLinearGradient(hx - 8, hy - 8, hx - 42, hy + 22);
  backHairShadowGrad.addColorStop(0, periDark);
  backHairShadowGrad.addColorStop(0.55, '#866bc4');
  backHairShadowGrad.addColorStop(1, '#c96fc4');

  // Deep underside wavy hair layer
  ctx.beginPath();
  ctx.moveTo(hx - 14, hy - 8);
  ctx.bezierCurveTo(hx - 30, hy - 4 + hairWave1 * 0.4, hx - 38, hy + 12 + hairWave2 * 0.6, hx - 48, hy + 8 + hairWave2);
  ctx.bezierCurveTo(hx - 43, hy + 20 + hairWave2 * 0.8, hx - 30, hy + 24 + hairWave1 * 0.5, hx - 18, hy + 18);
  ctx.closePath();
  fillStroke(backHairShadowGrad, 2.3);

  // Upper voluminous flowing curly lock 1 (sweeping gracefully backward!)
  ctx.beginPath();
  ctx.moveTo(hx - 16, hy - 18);
  ctx.bezierCurveTo(hx - 32, hy - 19 + hairWave1 * 0.35, hx - 40, hy - 4 + hairWave1 * 0.65, hx - 52, hy - 8 + hairWave2 * 0.9);
  ctx.bezierCurveTo(hx - 45, hy + 4 + hairWave2 * 0.7, hx - 34, hy + 8 + hairWave1 * 0.45, hx - 22, hy + 6);
  ctx.closePath();
  fillStroke(backHairGrad, 2.4);

  // Mid flowing curly lock 2 (bouncy S-curl ending in orchid-pink tip!)
  ctx.beginPath();
  ctx.moveTo(hx - 14, hy - 4);
  ctx.bezierCurveTo(hx - 27, hy - 2 + hairWave1 * 0.3, hx - 34, hy + 10 + hairWave1 * 0.55, hx - 47, hy + 4 + hairWave2 * 0.85);
  ctx.bezierCurveTo(hx - 41, hy + 16 + hairWave2 * 0.75, hx - 28, hy + 19 + hairWave1 * 0.4, hx - 15, hy + 13);
  ctx.closePath();
  fillStroke(backHairGrad, 2.4);

  // Inner anime curl crease line on back lock
  ctx.strokeStyle = 'rgba(72, 74, 148, 0.55)';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(hx - 21, hy - 8);
  ctx.quadraticCurveTo(hx - 33, hy - 4 + hairWave1 * 0.4, hx - 42, hy - 5 + hairWave2 * 0.65);
  ctx.stroke();

  // --- 9B. Navy Off-Shoulder Top + Puffy White Sleeves + Glowing 4-Point Chest Star Gem ---
  // Cute bare shoulder/collarbone hint
  ctx.beginPath();
  ctx.ellipse(hx + 1, hy + 23.5, 11.5, 5.2, 0, 0, Math.PI * 2);
  fillStroke(skinBase, 2.1);

  // Back/left puffy white off-shoulder sleeve
  ctx.beginPath();
  ctx.ellipse(hx - 12.5, hy + 28.5, 7.2, 6.4, -0.25, 0, Math.PI * 2);
  fillStroke('#ffffff', 2.2);

  // Navy turtleneck / off-shoulder bodice (matching 星猫.jpg!)
  ctx.beginPath();
  ctx.moveTo(hx - 6, hy + 20.5);
  ctx.lineTo(hx + 7.5, hy + 20.5);
  ctx.quadraticCurveTo(hx + 11.5, hy + 24, hx + 13.5, hy + 34.5);
  ctx.lineTo(hx - 12.5, hy + 34.5);
  ctx.quadraticCurveTo(hx - 10.5, hy + 24, hx - 6, hy + 20.5);
  ctx.closePath();
  fillStroke('#293163', 2.4);

  // Subtle navy chest highlight strip
  ctx.fillStyle = '#3b4685';
  ctx.beginPath();
  ctx.roundRect(hx - 5.5, hy + 22, 12.5, 4.5, 2);
  ctx.fill();

  // Front puffy white sleeve (resting nicely at cockpit rim unless waving on Pass 2)
  if (!isReturnPass) {
    ctx.beginPath();
    ctx.ellipse(hx + 13.5, hy + 29, 6.8, 5.6, 0.2, 0, Math.PI * 2);
    fillStroke('#ffffff', 2.1);
    ctx.beginPath();
    ctx.ellipse(hx + 16.2, hy + 31.5, 3.2, 2.6, 0.2, 0, Math.PI * 2);
    fillStroke('#293163', 1.6);
  }

  // Glowing 4-point iridescent chest star gem!
  const gemX = hx + 2.2, gemY = hy + 28.2;
  ctx.save();
  ctx.fillStyle = 'rgba(130, 232, 255, 0.38)';
  ctx.beginPath();
  ctx.arc(gemX, gemY, 7.2, 0, Math.PI * 2);
  ctx.fill();
  drawFourPointSparkle(gemX, gemY, 5.6, 6.6, 0);
  const gemGrad = ctx.createLinearGradient(gemX - 5, gemY - 6, gemX + 5, gemY + 6);
  gemGrad.addColorStop(0, '#7ce8ff');
  gemGrad.addColorStop(0.5, '#d6b4ff');
  gemGrad.addColorStop(1, '#ff9ad5');
  fillStroke(gemGrad, 1.4);
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(gemX - 0.8, gemY - 1.2, 1.4, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // --- 9C. Far Spiral Side Bun + Far Fluffy Cat Ear ---
  ctx.beginPath();
  ctx.arc(hx + 20.2, hy - 12.2, 6.4, 0, Math.PI * 2);
  fillStroke(periBase, 2.3);
  ctx.strokeStyle = periDark;
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.arc(hx + 20.4, hy - 12.2, 3.3, 0.2, Math.PI * 1.65);
  ctx.stroke();

  // Far fluffy periwinkle cat ear with outer fur notch
  ctx.beginPath();
  ctx.moveTo(hx + 3, hy - 22);
  ctx.quadraticCurveTo(hx + 10, hy - 36, hx + 17.5, hy - 44.5);
  ctx.quadraticCurveTo(hx + 22.5, hy - 34, hx + 22.8, hy - 26);
  ctx.lineTo(hx + 25.0, hy - 24);
  ctx.quadraticCurveTo(hx + 23.0, hy - 19, hx + 20.5, hy - 16);
  ctx.closePath();
  fillStroke(periBase, 2.6);

  // Sakura-pink inner far ear
  ctx.beginPath();
  ctx.moveTo(hx + 7.5, hy - 22.5);
  ctx.quadraticCurveTo(hx + 12.5, hy - 33, hx + 16.5, hy - 38.5);
  ctx.quadraticCurveTo(hx + 19.5, hy - 30, hx + 18.8, hy - 20.5);
  ctx.closePath();
  ctx.fillStyle = sakuraInner;
  ctx.fill();

  // Crisp white fluffy inner ear tufts (far ear!)
  ctx.beginPath();
  ctx.moveTo(hx + 7.2, hy - 22.0);
  ctx.lineTo(hx + 11.2, hy - 29.5);
  ctx.lineTo(hx + 11.8, hy - 25.2);
  ctx.lineTo(hx + 15.8, hy - 30.2);
  ctx.lineTo(hx + 15.4, hy - 24.5);
  ctx.lineTo(hx + 18.6, hy - 24.2);
  ctx.lineTo(hx + 18.0, hy - 19.5);
  ctx.closePath();
  fillStroke('#ffffff', 1.3, '#5262b5');

  // --- 9D. Sculpted Chibi Milk-Peach Face (plump anime cheeks!) ---
  ctx.beginPath();
  ctx.moveTo(hx - 19.5, hy - 6);
  ctx.bezierCurveTo(hx - 21.5, hy + 8, hx - 13.5, hy + 21.5, hx + 3.5, hy + 21.5);
  ctx.bezierCurveTo(hx + 18.5, hy + 21.5, hx + 23.5, hy + 9.5, hx + 21.5, hy - 5.5);
  ctx.bezierCurveTo(hx + 19.5, hy - 22, hx - 17.5, hy - 22, hx - 19.5, hy - 6);
  ctx.closePath();
  fillStroke(skinBase, 2.8);

  // Soft warm shadow under bangs
  ctx.fillStyle = 'rgba(235, 190, 175, 0.34)';
  ctx.beginPath();
  ctx.ellipse(hx + 2, hy - 9, 17, 6.5, 0, 0, Math.PI * 2);
  ctx.fill();

  // --- 9E. Expressive Winged-Lash Heterochromia Eyes + Blush Hatches + ':3' Fang Grin ---
  // Cute rosy cheek blushes + delicate pink diagonal hatches '///'!
  for (const [bx, by] of [[hx - 9.2, hy + 8.8], [hx + 14.5, hy + 8.4]]) {
    ctx.fillStyle = 'rgba(255, 134, 168, 0.45)';
    ctx.beginPath();
    ctx.ellipse(bx, by, 5.4, 3.0, 0, 0, Math.PI * 2);
    ctx.fill();
    // 3 tiny rosy diagonal blush hatches ///
    ctx.strokeStyle = '#ff6b98';
    ctx.lineWidth = 1.25;
    for (let h = -1; h <= 1; h++) {
      ctx.beginPath();
      ctx.moveTo(bx + h * 2.4 - 1.1, by + 1.4);
      ctx.lineTo(bx + h * 2.4 + 1.0, by - 1.4);
      ctx.stroke();
    }
  }

  // Helper for expressive chibi winged-lash anime eye
  const drawAnimeEye = (ex, ey, rx, ry, topCol, midCol, botCol, pupilCol, isFar) => {
    // Crisp white sclera base
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.ellipse(ex, ey, rx + 0.9, ry + 0.4, 0, 0, Math.PI * 2);
    ctx.fill();

    // Rich vertical gradient iris
    const ig = ctx.createLinearGradient(ex, ey - ry, ex, ey + ry);
    ig.addColorStop(0, topCol);
    ig.addColorStop(0.55, midCol);
    ig.addColorStop(1, botCol);
    ctx.beginPath();
    ctx.ellipse(ex, ey + 0.3, rx, ry, 0, 0, Math.PI * 2);
    fillStroke(ig, 1.4, '#291c38');

    // Deep glossy pupil
    ctx.fillStyle = pupilCol;
    ctx.beginPath();
    ctx.ellipse(ex, ey - 0.1, rx * 0.46, ry * 0.48, 0, 0, Math.PI * 2);
    ctx.fill();

    // Luminous glowing lower iris crescent
    ctx.fillStyle = botCol;
    ctx.beginPath();
    ctx.ellipse(ex, ey + ry * 0.42, rx * 0.62, ry * 0.34, 0, 0, Math.PI * 2);
    ctx.fill();

    // Thick expressive winged-lash upper eyelid!
    ctx.strokeStyle = '#231833';
    ctx.lineWidth = isFar ? 2.6 : 3.0;
    ctx.beginPath();
    ctx.arc(ex, ey + 0.5, rx + 0.8, Math.PI * 1.06, Math.PI * 1.94);
    ctx.stroke();

    // Cute flared outer lash wing!
    ctx.fillStyle = '#231833';
    ctx.beginPath();
    if (!isFar) {
      // Near eye outer corner is viewer-left
      ctx.moveTo(ex - rx - 0.5, ey - 1.5);
      ctx.lineTo(ex - rx - 4.4, ey - 4.0);
      ctx.lineTo(ex - rx + 0.4, ey - 3.6);
    } else {
      // Far eye outer corner is viewer-right
      ctx.moveTo(ex + rx + 0.5, ey - 1.5);
      ctx.lineTo(ex + rx + 4.0, ey - 4.0);
      ctx.lineTo(ex + rx - 0.4, ey - 3.6);
    }
    ctx.closePath();
    ctx.fill();

    // Twin crisp white sparkle catches (large upper-left + tiny lower-right!)
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.ellipse(ex - rx * 0.34, ey - ry * 0.34, rx * 0.36, ry * 0.30, -0.25, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(ex + rx * 0.34, ey + ry * 0.34, rx * 0.17, 0, Math.PI * 2);
    ctx.fill();
  };

  // Near eye = Vivid Magenta-Pink, Far eye = Warm Honey-Amber Gold!
  drawAnimeEye(hx - 2.2, hy + 2.0, 5.7, 6.7, '#991562', '#e82e8e', '#ff9cd6', '#4a0c35', false);
  drawAnimeEye(hx + 13.6, hy + 1.6, 4.9, 6.3, '#9c5208', '#ec9a18', '#ffe975', '#522906', true);

  // Cute arched periwinkle eyebrows peeking cleanly above eyes
  ctx.strokeStyle = '#535d9e';
  ctx.lineWidth = 1.9;
  ctx.beginPath();
  ctx.moveTo(hx - 6.8, hy - 6.2);
  ctx.quadraticCurveTo(hx - 2.2, hy - 8.2, hx + 1.8, hy - 6.0);
  ctx.moveTo(hx + 9.5, hy - 6.2);
  ctx.quadraticCurveTo(hx + 13.5, hy - 8.0, hx + 17.2, hy - 5.8);
  ctx.stroke();

  // Adorable ':3' cat grin + tiny crisp white fang!
  ctx.strokeStyle = '#3b1c2e';
  ctx.lineWidth = 2.1;
  ctx.beginPath();
  ctx.arc(hx + 4.0, hy + 9.6, 3.0, 0.12, Math.PI - 0.08);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(hx + 9.9, hy + 9.6, 2.9, 0.08, Math.PI - 0.12);
  ctx.stroke();

  // Tiny white cat fang peeking on the right smile curve!
  ctx.beginPath();
  ctx.moveTo(hx + 10.6, hy + 12.1);
  ctx.lineTo(hx + 12.0, hy + 14.6);
  ctx.lineTo(hx + 12.8, hy + 11.7);
  ctx.closePath();
  fillStroke('#ffffff', 1.0, '#3b1c2e');

  // --- 9F. Silky Multi-Lock Bangs, Wavy Cheek Sidelocks, Highlights, Near Bun, Near Ear & Curly Ahoge ---
  // Far cheek wavy sidelock (ending in orchid-pink curl!)
  const sideGrad = ctx.createLinearGradient(hx, hy - 6, hx, hy + 24);
  sideGrad.addColorStop(0, periBase);
  sideGrad.addColorStop(0.55, '#9f8ce4');
  sideGrad.addColorStop(1, orchidPink);

  ctx.beginPath();
  ctx.moveTo(hx + 17, hy - 8);
  ctx.bezierCurveTo(hx + 24, hy + 2, hx + 24, hy + 12, hx + 19, hy + 18);
  ctx.quadraticCurveTo(hx + 22, hy + 10, hx + 18.5, hy + 1);
  ctx.closePath();
  fillStroke(sideGrad, 2.1);

  // Main crown + lush parted anime bangs (periwinkle-blue with crisp multi-lock tips!)
  const bangGrad = ctx.createLinearGradient(hx, hy - 28, hx, hy + 14);
  bangGrad.addColorStop(0, '#6e7fd9');
  bangGrad.addColorStop(0.65, periBase);
  bangGrad.addColorStop(1, '#9894e6');

  ctx.beginPath();
  ctx.moveTo(hx - 22.5, hy - 2);
  ctx.bezierCurveTo(hx - 24, hy - 24, hx - 6, hy - 29, hx + 6, hy - 27.5);
  ctx.bezierCurveTo(hx + 19, hy - 25.5, hx + 24.5, hy - 14, hx + 22.5, hy - 2.5);
  // Crisp tapered multi-lock anime bang tips framing her forehead & eyes!
  ctx.quadraticCurveTo(hx + 18.5, hy - 9, hx + 16.5, hy - 11.5);
  ctx.quadraticCurveTo(hx + 13.5, hy - 4.5, hx + 11.0, hy - 2.5);
  ctx.quadraticCurveTo(hx + 9.2, hy - 9.5, hx + 7.2, hy - 13.2);
  // Central lush heart-lock dipping gracefully between brows
  ctx.quadraticCurveTo(hx + 5.6, hy - 4.5, hx + 3.2, hy - 0.8);
  ctx.quadraticCurveTo(hx + 0.5, hy - 6.8, hx - 1.5, hy - 12.8);
  ctx.quadraticCurveTo(hx - 5.2, hy - 6.2, hx - 7.8, hy - 1.2);
  ctx.quadraticCurveTo(hx - 11.2, hy - 7.5, hx - 13.8, hy - 10.5);
  // Sweeping wavy near cheek sidelock cascading down with pink tip!
  ctx.bezierCurveTo(hx - 16.5, hy + 2, hx - 19.5, hy + 12, hx - 15.5, hy + 19.5);
  ctx.bezierCurveTo(hx - 23.0, hy + 15.0, hx - 25.5, hy + 6.5, hx - 22.5, hy - 2);
  ctx.closePath();
  fillStroke(bangGrad, 2.6);

  // Orchid-pink gradient tint blended into the tip of the near cheek curl
  ctx.beginPath();
  ctx.moveTo(hx - 18.8, hy + 8.5);
  ctx.bezierCurveTo(hx - 19.6, hy + 13.8, hx - 17.6, hy + 17.2, hx - 15.8, hy + 18.8);
  ctx.bezierCurveTo(hx - 21.5, hy + 15.2, hx - 23.2, hy + 10.2, hx - 21.8, hy + 5.5);
  ctx.closePath();
  ctx.fillStyle = orchidPink;
  ctx.fill();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 1.8;
  ctx.stroke();

  // Tiny cute pastel star charm dangling from near cheek lock (星猫.jpg Easter egg!)
  drawStarPolygon(hx - 19.2, hy + 18.0, 3.6, 1.7, 5);
  fillStroke('#ffe87a', 1.1);

  // Glossy crescent anime hair highlights across upper bangs!
  ctx.fillStyle = 'rgba(232, 240, 255, 0.86)';
  ctx.beginPath();
  ctx.ellipse(hx - 6.5, hy - 16.2, 5.2, 2.3, -0.32, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.ellipse(hx + 6.2, hy - 16.8, 5.0, 2.1, 0.22, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(hx - 1.2, hy - 18.0, 1.6, 0, Math.PI * 2);
  ctx.fill();

  // Near spiral side bun with crisp spiral swirl crease (clearly peeking beside the star hairpin!)
  ctx.beginPath();
  ctx.arc(hx - 23.6, hy - 7.8, 7.2, 0, Math.PI * 2);
  fillStroke(periBase, 2.5);
  ctx.strokeStyle = periDark;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.arc(hx - 23.6, hy - 7.8, 4.1, 0.3, Math.PI * 1.72);
  ctx.stroke();
  ctx.strokeStyle = '#dbe5ff';
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.arc(hx - 23.6, hy - 7.8, 5.2, -Math.PI * 0.78, -Math.PI * 0.32);
  ctx.stroke();

  // Near fluffy cat ear (periwinkle + sakura-pink inner + crisp white fluffy tufts!)
  ctx.beginPath();
  ctx.moveTo(hx - 20.5, hy - 16.5);
  ctx.quadraticCurveTo(hx - 26.2, hy - 30.0, hx - 25.2, hy - 44.5);
  ctx.quadraticCurveTo(hx - 14.2, hy - 37.0, hx - 3.5, hy - 23.5);
  ctx.closePath();
  fillStroke(periBase, 2.7);

  // Sakura-pink inner near ear
  ctx.beginPath();
  ctx.moveTo(hx - 18.8, hy - 19.8);
  ctx.quadraticCurveTo(hx - 22.5, hy - 30.0, hx - 22.0, hy - 38.0);
  ctx.quadraticCurveTo(hx - 14.5, hy - 32.5, hx - 8.5, hy - 24.5);
  ctx.closePath();
  ctx.fillStyle = sakuraInner;
  ctx.fill();

  // Crisp white fluffy ear tufts overlapping near inner ear!
  ctx.beginPath();
  ctx.moveTo(hx - 19.2, hy - 19.5);
  ctx.lineTo(hx - 18.2, hy - 26.8);
  ctx.lineTo(hx - 15.2, hy - 24.4);
  ctx.lineTo(hx - 13.8, hy - 30.2);
  ctx.lineTo(hx - 11.4, hy - 25.0);
  ctx.lineTo(hx - 8.2, hy - 24.8);
  ctx.lineTo(hx - 10.5, hy - 19.2);
  ctx.closePath();
  fillStroke('#ffffff', 1.3, '#5262b5');

  // Thick curly top ahoge (filled sculpted periwinkle C-curl, bouncy in wind!)
  const ahogeSway = Math.sin(t * 11.0 + 0.5) * 2.2;
  ctx.beginPath();
  ctx.moveTo(hx - 3.8, hy - 25.5);
  ctx.bezierCurveTo(hx - 9.5, hy - 38.5, hx - 1.0 + ahogeSway, hy - 46.5, hx + 6.5 + ahogeSway, hy - 42.5);
  ctx.bezierCurveTo(hx + 12.2 + ahogeSway, hy - 39.2, hx + 10.5 + ahogeSway, hy - 31.2, hx + 5.2 + ahogeSway, hy - 31.8);
  ctx.bezierCurveTo(hx + 7.2 + ahogeSway, hy - 35.0, hx + 6.4 + ahogeSway, hy - 38.2, hx + 2.8 + ahogeSway, hy - 38.8);
  ctx.bezierCurveTo(hx - 2.2, hy - 39.5, hx - 3.5, hy - 32.5, hx + 0.4, hy - 25.8);
  ctx.closePath();
  fillStroke(periBase, 2.3);

  // --- 9G. Gleaming Brass Aviator Goggles (perched snugly across upper bangs!) ---
  ctx.strokeStyle = '#563018';
  ctx.lineWidth = 4.6;
  ctx.beginPath();
  ctx.moveTo(hx - 20.5, hy - 17.5);
  ctx.quadraticCurveTo(hx + 2, hy - 20.5, hx + 21.5, hy - 15.8);
  ctx.stroke();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(hx - 20.5, hy - 19.5);
  ctx.quadraticCurveTo(hx + 2, hy - 22.5, hx + 21.5, hy - 17.8);
  ctx.stroke();

  for (const [gx, gy, rx, ry] of [
    [hx + 1.0, hy - 19.2, 7.6, 6.8],
    [hx + 15.4, hy - 18.2, 6.6, 6.4],
  ]) {
    // Outer ink rim + gleaming brass frame
    ctx.beginPath();
    ctx.ellipse(gx, gy, rx + 1.6, ry + 1.6, 0, 0, Math.PI * 2);
    fillStroke('#ebb035', 2.0);

    // Reflective sky-cyan glass lens
    const lg = ctx.createLinearGradient(gx - rx, gy - ry, gx + rx, gy + ry);
    lg.addColorStop(0, '#c8f6ff');
    lg.addColorStop(0.45, '#68d5ff');
    lg.addColorStop(1, '#2da2e8');
    ctx.beginPath();
    ctx.ellipse(gx, gy, rx - 0.8, ry - 0.8, 0, 0, Math.PI * 2);
    fillStroke(lg, 1.4, '#8a5912');

    // Diagonal crisp white glass sheen bar + tiny sparkle dot
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.92)';
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    ctx.moveTo(gx - rx * 0.45, gy + ry * 0.12);
    ctx.lineTo(gx + rx * 0.15, gy - ry * 0.52);
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(gx + rx * 0.28, gy + ry * 0.22, 1.3, 0, Math.PI * 2);
    ctx.fill();
  }

  // --- 9H. ICONIC RAINBOW GRADIENT 5-POINT STAR HAIRPIN + 2 GOLD BAR PINS + DANGLING MINI STAR! ---
  const pinX = hx - 13.5, pinY = hy - 13.2;
  ctx.save();
  ctx.translate(pinX, pinY);
  ctx.rotate(-0.26);

  // 2 parallel gold hair bar pins sticking out cleanly like 星猫.jpg!
  for (const by of [-2.8, 2.4]) {
    ctx.beginPath();
    ctx.roundRect(-14.0, by - 1.35, 14.5, 2.7, 1.35);
    fillStroke('#f8c648', 1.3);
  }

  // Dangling mini pastel 5-point star charm swinging gently in the slipstream!
  const charmSwing = Math.sin(t * 13.0) * 0.18;
  ctx.save();
  ctx.translate(1.5, 6.2);
  ctx.rotate(charmSwing);
  ctx.strokeStyle = '#d99626';
  ctx.lineWidth = 1.3;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, 6.5);
  ctx.stroke();
  drawStarPolygon(0, 9.2, 4.3, 2.0, 5);
  fillStroke('#b8f2ff', 1.25);
  ctx.restore();

  // Chunky gold-rimmed rainbow 5-point star (yellow -> mint -> cyan -> orchid pink!)
  drawRoundedStar5(0, 0, 11.0, 5.4, -Math.PI / 2);
  fillStroke('#f5bc3b', 1.9);

  drawRoundedStar5(0, 0, 8.6, 4.2, -Math.PI / 2);
  const rbGrad = ctx.createLinearGradient(-7.5, -5.5, 7.5, 6.5);
  rbGrad.addColorStop(0.0, '#fff052'); // sunny yellow
  rbGrad.addColorStop(0.34, '#6ff5ba'); // fresh mint
  rbGrad.addColorStop(0.66, '#5cdbff'); // bright cyan
  rbGrad.addColorStop(1.0, '#ff7acc'); // vivid sakura orchid pink
  ctx.fillStyle = rbGrad;
  ctx.fill();
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.85)';
  ctx.lineWidth = 1.1;
  ctx.stroke();
  ctx.restore();

  // --- 9I. Cheerful Waving Hand on Return Pass 2! ---
  if (isReturnPass) {
    const wave = Math.sin(t * 14.0) * 6.5;
    const armX = hx + 30.5 + wave * 0.35;
    const armY = hy + 3.0 + wave * 0.42;

    // Puffy white off-shoulder sleeve raised cheerfully outward!
    ctx.beginPath();
    ctx.moveTo(hx + 10.5, hy + 25.5);
    ctx.quadraticCurveTo(hx + 21.0, hy + 24.5, hx + 25.2, hy + 13.5 + wave * 0.2);
    ctx.lineTo(hx + 18.2, hy + 12.2 + wave * 0.2);
    ctx.quadraticCurveTo(hx + 15.2, hy + 19.0, hx + 10.2, hy + 20.5);
    ctx.closePath();
    fillStroke('#ffffff', 2.2);

    // Navy sleeve cuff
    ctx.strokeStyle = '#293163';
    ctx.lineWidth = 4.6;
    ctx.beginPath();
    ctx.moveTo(hx + 18.8, hy + 13.5 + wave * 0.2);
    ctx.lineTo(hx + 24.8, hy + 14.8 + wave * 0.2);
    ctx.stroke();

    // Cute chibi forearm + cheerful open waving palm!
    ctx.strokeStyle = ink;
    ctx.lineWidth = 7.4;
    ctx.beginPath();
    ctx.moveTo(hx + 22.0, hy + 12.8 + wave * 0.2);
    ctx.lineTo(armX, armY);
    ctx.stroke();
    ctx.strokeStyle = skinBase;
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.moveTo(hx + 22.0, hy + 12.8 + wave * 0.2);
    ctx.lineTo(armX, armY);
    ctx.stroke();

    // Dainty round waving chibi hand + tiny cute thumb nub!
    ctx.beginPath();
    ctx.arc(armX, armY, 5.0, 0, Math.PI * 2);
    fillStroke(skinBase, 2.0);
    ctx.beginPath();
    ctx.arc(armX - 4.0, armY + 1.4, 2.2, 0, Math.PI * 2);
    fillStroke(skinBase, 1.5);

    // Twin joyful comic motion arcs around waving hand!
    ctx.strokeStyle = '#ffd166';
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    ctx.arc(armX + 4.0, armY - 2.5, 8.2, -1.05, 0.25);
    ctx.stroke();
    ctx.strokeStyle = '#ff9db8';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(armX + 5.5, armY - 3.0, 12.2, -0.95, 0.15);
    ctx.stroke();
  }

  // =========================================================================
  // 10. CROSS-RIGGING WIRES, WOODEN STRUTS, LOWER & UPPER WINGS (with trim + rivets!)
  // =========================================================================
  // Vintage biplane cross-rigging wires
  ctx.strokeStyle = 'rgba(26, 33, 56, 0.42)';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(21, 10); ctx.lineTo(49, -26);
  ctx.moveTo(47, 10); ctx.lineTo(23, -26);
  ctx.stroke();

  // Wooden interplane struts with highlight
  ctx.strokeStyle = ink;
  ctx.lineWidth = 7.0;
  ctx.beginPath();
  ctx.moveTo(20, 12); ctx.lineTo(24, -28);
  ctx.moveTo(46, 12); ctx.lineTo(50, -28);
  ctx.stroke();
  ctx.strokeStyle = wood;
  ctx.lineWidth = 3.6;
  ctx.beginPath();
  ctx.moveTo(20, 12); ctx.lineTo(24, -28);
  ctx.moveTo(46, 12); ctx.lineTo(50, -28);
  ctx.stroke();
  ctx.strokeStyle = '#e6ad72';
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(21, 10); ctx.lineTo(25, -27);
  ctx.moveTo(47, 10); ctx.lineTo(51, -27);
  ctx.stroke();

  // Lower red wing + cream trim stripe + rivets
  ctx.beginPath();
  ctx.moveTo(-6, 10); ctx.lineTo(54, 8); ctx.lineTo(64, 18); ctx.lineTo(-14, 19); ctx.closePath();
  fillStroke(redMain, 3.0);
  ctx.beginPath();
  ctx.moveTo(-4, 12); ctx.lineTo(52, 10.2); ctx.lineTo(55, 13.5); ctx.lineTo(-7, 14.5); ctx.closePath();
  ctx.fillStyle = redHi;
  ctx.fill();
  ctx.strokeStyle = cream;
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(44, 9.5); ctx.lineTo(52, 17.2);
  ctx.stroke();

  // Upper red wing + cel highlight + crisp cream wingtip trim stripes + rivets
  ctx.beginPath();
  ctx.moveTo(6, -34); ctx.lineTo(68, -36); ctx.lineTo(76, -24); ctx.lineTo(10, -23); ctx.closePath();
  fillStroke(redMain, 3.0);
  ctx.beginPath();
  ctx.moveTo(8, -32); ctx.lineTo(66, -34); ctx.lineTo(69, -29); ctx.lineTo(11, -28); ctx.closePath();
  ctx.fillStyle = redHi;
  ctx.fill();

  // Twin cream wingtip racing bands on upper wing
  ctx.strokeStyle = cream;
  ctx.lineWidth = 3.0;
  ctx.beginPath();
  ctx.moveTo(52, -34.6); ctx.lineTo(58, -24.5);
  ctx.stroke();
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.moveTo(60, -35.0); ctx.lineTo(66, -24.5);
  ctx.stroke();

  // Wing leading-edge rivets
  ctx.fillStyle = '#ffe9b8';
  for (const rx of [16, 26, 36, 46]) {
    ctx.beginPath();
    ctx.arc(rx, -30.5, 1.2, 0, Math.PI * 2);
    ctx.fill();
  }

  // =========================================================================
  // 11. TINTED CYAN GLASS COCKPIT WINDSCREEN (mounted proudly in front of cockpit!)
  // =========================================================================
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(2, -19.5);
  ctx.quadraticCurveTo(10.5, -26.5, 7.2, -37.2);
  ctx.lineTo(14.8, -35.2);
  ctx.quadraticCurveTo(19.2, -25.8, 13.5, -18.2);
  ctx.closePath();
  const wsGrad = ctx.createLinearGradient(4, -37, 18, -19);
  wsGrad.addColorStop(0, 'rgba(222, 252, 255, 0.88)');
  wsGrad.addColorStop(0.5, 'rgba(98, 218, 255, 0.66)');
  wsGrad.addColorStop(1, 'rgba(42, 162, 224, 0.54)');
  ctx.fillStyle = wsGrad;
  ctx.fill();
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.3;
  ctx.stroke();

  // Crisp gleaming white glass specular streaks + brass mounting bracket
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.96)';
  ctx.lineWidth = 2.1;
  ctx.beginPath();
  ctx.moveTo(9.4, -33.5);
  ctx.lineTo(12.2, -22.8);
  ctx.stroke();
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(12.6, -32.2);
  ctx.lineTo(14.2, -26.2);
  ctx.stroke();

  // Brass windscreen base bracket
  ctx.beginPath();
  ctx.roundRect(2.2, -20.5, 12.0, 3.2, 1.5);
  fillStroke('#e8a832', 1.4);
  ctx.restore();

  // =========================================================================
  // 12. CRISP VECTOR SPINNING PROPELLER + ROTATING DASHED MOTION DISC!
  // =========================================================================
  ctx.save();
  ctx.translate(86, -3);
  ctx.fillStyle = 'rgba(255, 250, 232, 0.46)';
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 2.4;
  ctx.setLineDash([8, 6]);
  ctx.lineDashOffset = -propAngle * 5.0;
  ctx.beginPath();
  ctx.ellipse(1, 0, 8.2, 33, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.setLineDash([]);

  const bl = 28 * (0.42 + 0.58 * Math.abs(Math.sin(propAngle)));
  ctx.strokeStyle = ink;
  ctx.lineWidth = 7.4;
  ctx.beginPath(); ctx.moveTo(1, -bl); ctx.lineTo(1, bl); ctx.stroke();
  ctx.strokeStyle = '#8b4d24';
  ctx.lineWidth = 4.2;
  ctx.beginPath(); ctx.moveTo(1, -bl); ctx.lineTo(1, bl); ctx.stroke();
  // Yellow safety propeller tips!
  ctx.strokeStyle = '#ffd84a';
  ctx.lineWidth = 4.2;
  ctx.beginPath();
  ctx.moveTo(1, -bl); ctx.lineTo(1, -bl + 5);
  ctx.moveTo(1, bl - 5); ctx.lineTo(1, bl);
  ctx.stroke();

  // Gleaming golden nose spinner
  ctx.beginPath();
  ctx.arc(1, -1.5, 6.2, 0, Math.PI * 2);
  fillStroke('#ffd166', 2.4);
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(-1.0, -3.5, 1.9, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  ctx.restore();
}

function renderFrame(frameIdx) {
  const fr = SPEC.frames[frameIdx];
  const t = fr.t;

  // 1. Crisp saturated vector sky gradient + stylish diagonal Motion Canvas accent bands!
  const skyGrad = ctx.createLinearGradient(0, 0, 0, 680);
  skyGrad.addColorStop(0, '#3a7ed2');
  skyGrad.addColorStop(0.55, '#60a6e8');
  skyGrad.addColorStop(1, '#b8dcf6');
  ctx.fillStyle = skyGrad;
  ctx.fillRect(0, 0, STRIP_W, H);

  // Diagonal flat graphic sky accents (signature Motion Canvas poster vibe!)
  ctx.save();
  ctx.fillStyle = 'rgba(222, 118, 108, 0.55)';
  ctx.beginPath();
  ctx.moveTo(450, 0); ctx.lineTo(600, 0); ctx.lineTo(240, 640); ctx.lineTo(120, 640);
  ctx.closePath(); ctx.fill();

  ctx.fillStyle = 'rgba(255, 224, 130, 0.22)';
  ctx.beginPath();
  ctx.moveTo(80, 0); ctx.lineTo(175, 0); ctx.lineTo(-10, 480); ctx.lineTo(-80, 480);
  ctx.closePath(); ctx.fill();
  ctx.restore();

  // 2. Crisp Union-Outlined Cel Clouds from EXACT shared spec["clouds"]!
  const orderedClouds = [
    ...SPEC.clouds.filter(c => c.id === 'cloud_horizon_ribbon'),
    ...SPEC.clouds.filter(c => c.id !== 'cloud_horizon_ribbon'),
  ];
  for (const c of orderedClouds) {
    const visible = c.projected.filter(p => p.sx + p.sr > STRIP_X0 - 80 && p.sx - p.sr < STRIP_X0 + STRIP_W + 80);
    if (visible.length === 0) continue;
    drawUnionCelCloud(visible, c.id === 'cloud_horizon_ribbon');
  }

  // 3. Stylized Flat-Vector Trees/Shrubs tucked along the Far Hill Ridge + Distant Mountain!
  drawFarRidgeTrees();
  const distPts = SPEC.landmarks.hill_curves.distant;
  ctx.beginPath();
  ctx.moveTo(distPts[0][0] - STRIP_X0, H);
  for (const [x, y] of distPts) ctx.lineTo(x - STRIP_X0, y);
  ctx.lineTo(distPts[distPts.length - 1][0] - STRIP_X0, H);
  ctx.closePath();
  ctx.fillStyle = '#8cb6cc';
  ctx.fill();
  ctx.strokeStyle = '#1a2138';
  ctx.lineWidth = 3.0;
  ctx.stroke();

  // 4. Rolling Midground & Foreground Crisp Cel Hills (+ left mid-ridge flat-vector shrubs!)
  const midPts = SPEC.landmarks.hill_curves.mid_ridge;
  drawMidRidgeShrubs();
  for (const [key, fillTop, fillBot] of [
    ['mid_ridge', '#82c858', '#5fa440'],
    ['main_crest', '#72bc4c', '#458e36'],
  ]) {
    const pts = SPEC.landmarks.hill_curves[key];
    const g = ctx.createLinearGradient(0, 620, 0, H);
    g.addColorStop(0, fillTop);
    g.addColorStop(1, fillBot);
    ctx.beginPath();
    ctx.moveTo(pts[0][0] - STRIP_X0, H);
    for (const [x, y] of pts) ctx.lineTo(x - STRIP_X0, y);
    ctx.lineTo(pts[pts.length - 1][0] - STRIP_X0, H);
    ctx.closePath();
    ctx.fillStyle = g;
    ctx.fill();
    ctx.strokeStyle = '#1a2138';
    ctx.lineWidth = 3.6;
    ctx.stroke();
  }

  // 5. Crisp Vector Winding Footpath (seamless continuation from Panel 1!)
  const pathPts = SPEC.landmarks.dirt_path;
  if (pathPts.length >= 2) {
    const leftEdge = [], rightEdge = [];
    for (const p of pathPts) {
      const hw = Math.max(8, p.ppu * 0.54);
      leftEdge.push([p.sx - STRIP_X0 - hw, p.sy]);
      rightEdge.push([p.sx - STRIP_X0 + hw, p.sy]);
    }
    ctx.beginPath();
    ctx.moveTo(leftEdge[0][0], leftEdge[0][1]);
    for (let i = 1; i < leftEdge.length; i++) ctx.lineTo(leftEdge[i][0], leftEdge[i][1]);
    for (let i = rightEdge.length - 1; i >= 0; i--) ctx.lineTo(rightEdge[i][0], rightEdge[i][1]);
    ctx.closePath();
    ctx.fillStyle = '#f3e1b4';
    ctx.fill();
    ctx.strokeStyle = '#1a2138';
    ctx.lineWidth = 3.4;
    ctx.stroke();
  }

  // 6. Signature Motion Canvas Horizon Timeline Track & Popping Keyframe Lollipops!
  const mainPts = SPEC.landmarks.hill_curves.main_crest;
  const planeWx = fr.screen_x;

  // Yellow-black dashed timeline ruler along crest
  ctx.save();
  ctx.lineWidth = 7.0;
  ctx.strokeStyle = '#1a2138';
  ctx.beginPath();
  for (let wx = STRIP_X0 - 10; wx <= STRIP_X0 + STRIP_W + 10; wx += 12) {
    const wy = interpCurveY(mainPts, wx) - 18;
    if (wx === STRIP_X0 - 10) ctx.moveTo(wx - STRIP_X0, wy);
    else ctx.lineTo(wx - STRIP_X0, wy);
  }
  ctx.stroke();
  ctx.lineWidth = 4.2;
  ctx.strokeStyle = '#ffd166';
  ctx.setLineDash([16, 10]);
  ctx.lineDashOffset = -t * 48;
  ctx.stroke();
  ctx.setLineDash([]);

  // Lollipop stems & popping vector shapes reacting to Hakimi's X position!
  for (const sh of TIMELINE_SHAPES) {
    const dist = Math.abs(planeWx - sh.wx);
    const prox = clamp(0, 1, 1.0 - dist / 140.0);
    const bounce = easeOutElastic(clamp(0, 1, prox * 1.15)) * 12.0;
    const lx = sh.wx - STRIP_X0;
    const ly = sh.wy - 18;
    if (sh.stemH > 0) {
      ctx.strokeStyle = '#1a2138'; ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(lx, ly - sh.stemH - bounce * 0.6); ctx.stroke();
      ctx.fillStyle = '#ffffff';
      ctx.beginPath(); ctx.arc(lx, ly - sh.stemH - bounce * 0.6, 8.5, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    }
    const sy = ly - 4 - bounce;
    ctx.fillStyle = sh.col; ctx.strokeStyle = '#1a2138'; ctx.lineWidth = 2.2;
    if (sh.kind === 0) {
      ctx.beginPath();
      ctx.moveTo(lx, sy - sh.size); ctx.lineTo(lx + sh.size, sy + sh.size * 0.7); ctx.lineTo(lx - sh.size, sy + sh.size * 0.7);
      ctx.closePath(); ctx.fill(); ctx.stroke();
    } else if (sh.kind === 1) {
      ctx.beginPath(); ctx.arc(lx, sy, sh.size * 0.7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    } else {
      ctx.fillRect(lx - sh.size * 0.6, sy - sh.size * 0.6, sh.size * 1.2, sh.size * 1.2);
      ctx.strokeRect(lx - sh.size * 0.6, sy - sh.size * 0.6, sh.size * 1.2, sh.size * 1.2);
    }
  }
  ctx.restore();

  // Animated Crimson Playhead Scrubber + Compact Timecode Pill tracking Hakimi!
  drawHorizonPlayhead(planeWx, t, mainPts);

  // 7. Crisp Geometric Daisies + Fluttering Geometric Butterflies on the green hill!
  for (const fl of FLOWERS) {
    const lx = fl.wx - STRIP_X0 + Math.sin(t * 2.6 + fl.phase) * 2.0;
    ctx.fillStyle = fl.col;
    ctx.beginPath(); ctx.arc(lx, fl.wy, fl.r, 0, Math.PI * 2); ctx.fill();
    if (fl.r > 4.6) {
      ctx.fillStyle = '#ffbe3b';
      ctx.beginPath(); ctx.arc(lx, fl.wy, fl.r * 0.36, 0, Math.PI * 2); ctx.fill();
    }
  }
  drawButterflies(t);

  // 8. LIVE MOTION CANVAS FLOATING UI EASING CARDS
  // Panel 2 visible area is canvas x in [60..540]; top header ends at y=100;
  // Pass 1 card kept tightly at y=108..244 (100% clear of header AND Hakimi's ears even at peak altitude f=64!)
  const p1Open = t < 1.35 ? 0 : (t < 4.5 ? easeOutElastic(clamp(0, 1, (t - 1.35) / 0.85)) : Math.max(0, 1 - easeInOutCubic(clamp(0, 1, (t - 4.5) / 0.5))));
  const p1Prog = clamp(0, 1, (t - 1.65) / 1.45);
  const p1LiveY = fr.pos[1].toFixed(1);
  drawEasingCard(
    84, 108, 326, 136,
    'easeOutElastic',
    [
      ['yield* ', '#7c5cff'],
      ['plane.y(', '#1a2138'],
      [p1LiveY, '#e63946'],
      [', 1.1, ', '#5e6b8a'],
      ['easeOutElastic', '#0b8a7d'],
      [')', '#1a2138'],
    ],
    easeOutElastic, p1Prog, p1Open, '#ffd166', -0.022,
    { p1x: 0.16, p1y: 1.24, p2x: 0.56, p2y: 0.86, p1Off: [14, -7], p2Off: [-15, 11] }
  );

  // Pass 2 card at y=114..264 (84px+ clear of Hakimi's ears on Return Pass 2!)
  const p2Open = t < 10.1 ? 0 : (t < 12.6 ? easeOutBack(clamp(0, 1, (t - 10.1) / 0.55)) : Math.max(0, 1 - easeOutCubic(clamp(0, 1, (t - 12.6) / 0.45))));
  const p2Prog = clamp(0, 1, (t - 10.35) / 1.45);
  const p2LiveScale = `${fr.scale_2d.toFixed(2)}x`;
  drawEasingCard(
    182, 114, 324, 150,
    'easeInOutCubic',
    [
      ['yield* ', '#7c5cff'],
      ['plane.scale(', '#1a2138'],
      [p2LiveScale, '#e63946'],
      [', ', '#5e6b8a'],
      ['easeInOutCubic', '#0b8a7d'],
      [')', '#1a2138'],
    ],
    easeInOutCubic, p2Prog, p2Open, '#4cc9f0', -0.026,
    { p1x: 0.42, p1y: 0.08, p2x: 0.58, p2y: 0.94, p1Off: [13, 2], p2Off: [-15, -9] }
  );

  // 9. Crisp Dashed Bezier Vector Flight Trajectory Trail + Control Handles
  const curPass = fr.pass;
  const trail = [];
  for (let k = Math.max(0, frameIdx - 44); k <= frameIdx; k++) {
    const fk = SPEC.frames[k];
    if (fk.pass !== curPass) continue;
    if (fk.tail_sx >= STRIP_X0 - 120 && fk.tail_sx <= STRIP_X0 + STRIP_W + 120) {
      trail.push(fk);
    }
  }
  if (trail.length >= 2) {
    ctx.save();
    ctx.lineCap = 'round';
    ctx.setLineDash([16, 12]);
    ctx.strokeStyle = '#1a2138';
    ctx.lineWidth = 6.2 * fr.scale_2d;
    ctx.beginPath();
    ctx.moveTo(trail[0].tail_sx - STRIP_X0, trail[0].tail_sy);
    for (let i = 1; i < trail.length; i++) ctx.lineTo(trail[i].tail_sx - STRIP_X0, trail[i].tail_sy);
    ctx.stroke();

    ctx.strokeStyle = '#4cc9f0';
    ctx.lineWidth = 3.2 * fr.scale_2d;
    ctx.stroke();
    ctx.setLineDash([]);

    // Cute tiny bezier keyframe nodes on every 10th trail point!
    for (let i = 4; i < trail.length - 4; i += 10) {
      const pt = trail[i];
      const lx = pt.tail_sx - STRIP_X0;
      const ly = pt.tail_sy;
      ctx.fillStyle = '#ffd166';
      ctx.strokeStyle = '#1a2138';
      ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.arc(lx, ly, 5.0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    ctx.restore();
  }

  // 10. Popping Comic "ZOOM!" / "SWOOP!" Badge + Snappy Kinetic Speed-Burst Ticks!
  const zoomEnv1 = (t > 2.0 && t < 3.1) ? easeOutElastic(clamp(0, 1, (t - 2.0) / 0.45)) * (1 - clamp(0, 1, (t - 2.8) / 0.3)) : 0;
  const zoomEnv2 = (t > 10.9 && t < 11.9) ? easeOutBack(clamp(0, 1, (t - 10.9) / 0.35)) * (1 - clamp(0, 1, (t - 11.6) / 0.3)) : 0;
  if (zoomEnv1 > 0.02) {
    drawComicActionBadge(306, 520, 'ZOOM!', zoomEnv1, -0.12, '#ffd84a');
  }
  if (zoomEnv2 > 0.02) {
    drawComicActionBadge(304, 624, 'SWOOP!', zoomEnv2, 0.08, '#ffd84a');
  }

  // 11. Bold Vector Cel-Shaded Hakimi + Red Biplane!
  const lx = fr.screen_x - STRIP_X0;
  const ly = fr.screen_y;
  if (lx >= -280 && lx <= STRIP_W + 280) {
    ctx.save();
    ctx.translate(lx, ly);
    if (fr.facing < 0) {
      const relAng = Math.atan2(Math.sin(fr.screen_angle - Math.PI), Math.cos(fr.screen_angle - Math.PI));
      ctx.rotate(relAng);
      ctx.scale(-1, 1);
    } else {
      ctx.rotate(fr.screen_angle);
    }
    drawHakimiBiplaneVector(fr.scale_2d, t, fr.prop_angle, curPass === 2);
    ctx.restore();
  }
}

async function boot() {
  const res = await fetch('/spec/flight_spec.json');
  SPEC = await res.json();
  initProceduralProps();
  renderFrame(72); // default showcase frame if opened interactively
  window.__MC_READY = true;
  window.__MC_RENDER = (f) => {
    renderFrame(f);
    return true;
  };
}

boot();
