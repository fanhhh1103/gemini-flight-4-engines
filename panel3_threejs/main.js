/**
 * Panel 3 — Genuine Three.js Real-Time WebGL 3D Scene + Calibrated UnrealBloomPass
 * + 16,000 Swaying Grass Blades + Drifting Cloud Shadows + 3D 5-Petal Wildflowers + Pastel Butterflies
 * + Midground Wooden Fence & Leafy Stylized Sunlit Trees + Diagonal Golden God Rays + Unified Fluffy FBM Cumulus
 * + Live-Posed 3D Hakimi (hakimi_rigged.glb) & Red Biplane (biplane_red.glb)
 *
 * Uses PerspectiveCamera.setViewOffset(1920, 1080, 900, 0, 600, 1080) and exact 36.0° vertical FOV
 * locked pixel-for-pixel to spec/flight_spec.json across seams x = 960 and x = 1440!
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

const FULL_W = 1920;
const FULL_H = 1080;
const STRIP_X0 = 900; // Covers x in [900, 1500] (60px bleed around [960, 1440])
const STRIP_W = 600;

function hillHeight(x, z) {
  const ridge =
    2.35 +
    1.15 * Math.sin(0.145 * x + 0.55) +
    0.55 * Math.cos(0.29 * x - 0.65) +
    0.25 * Math.sin(0.07 * x + 1.8);
  const zProfile = Math.exp(-(((z - 1.5) / 14.0) ** 2));
  const gentleSlope = 0.22 * Math.sin(0.16 * z + 0.3);
  return -0.9 + ridge * (0.45 + 0.72 * zProfile) + gentleSlope;
}

function distantHillHeight(x) {
  return (
    3.9 +
    1.25 * Math.sin(0.095 * x - 0.7) +
    0.72 * Math.cos(0.21 * x + 1.1) +
    0.35 * Math.sin(0.37 * x)
  );
}

function seededRand(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function makeSoftGlowTex(innerColor, midColor, outerColor) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(128, 128, 2, 128, 128, 126);
  g.addColorStop(0.0, innerColor);
  g.addColorStop(0.28, midColor);
  g.addColorStop(0.68, outerColor);
  g.addColorStop(1.0, 'rgba(255,255,255,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeStarSparkleTex() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(64, 64, 1, 64, 64, 52);
  g.addColorStop(0.0, 'rgba(255,255,255,1.0)');
  g.addColorStop(0.18, 'rgba(255,250,224,0.94)');
  g.addColorStop(0.45, 'rgba(200,238,255,0.28)');
  g.addColorStop(1.0, 'rgba(255,255,255,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);

  // Crisp Gemini-style 4-point star flare spikes
  ctx.fillStyle = 'rgba(255,255,255,0.97)';
  ctx.beginPath();
  ctx.moveTo(64, 2);
  ctx.quadraticCurveTo(66, 58, 126, 64);
  ctx.quadraticCurveTo(66, 70, 64, 126);
  ctx.quadraticCurveTo(62, 70, 2, 64);
  ctx.quadraticCurveTo(62, 58, 64, 2);
  ctx.closePath();
  ctx.fill();

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeWindscreenTex() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 128;
  const ctx = c.getContext('2d');
  const bg = ctx.createLinearGradient(0, 0, 0, 128);
  bg.addColorStop(0, 'rgba(175, 238, 255, 0.56)');
  bg.addColorStop(1, 'rgba(115, 206, 245, 0.34)');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 256, 128);
  // Crisp diagonal vintage glass glint streaks
  ctx.fillStyle = 'rgba(255, 255, 255, 0.65)';
  ctx.beginPath();
  ctx.moveTo(58, 0); ctx.lineTo(86, 0); ctx.lineTo(48, 128); ctx.lineTo(22, 128);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = 'rgba(255, 255, 255, 0.42)';
  ctx.beginPath();
  ctx.moveTo(98, 0); ctx.lineTo(112, 0); ctx.lineTo(76, 128); ctx.lineTo(64, 128);
  ctx.closePath();
  ctx.fill();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createFourPointStarGeo(outerR = 0.08, innerR = 0.024, depth = 0.022) {
  const shape = new THREE.Shape();
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    const r = i % 2 === 0 ? outerR : innerR;
    const x = Math.cos(a) * r;
    const y = Math.sin(a) * r;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: depth * 0.35,
    bevelSize: innerR * 0.25,
    bevelSegments: 2,
  });
  geo.center();
  return geo;
}

/**
 * Snug brass aviator goggles in Hakimi's Head-bone local space (+Z = face front).
 * Partial curved leather strap tucks cleanly into her bangs/hair at the temples — ZERO protruding bar!
 */
function createSnugPilotGoggles() {
  const g = new THREE.Group();
  const strapMat = new THREE.MeshStandardMaterial({
    color: 0x4b2a17,
    roughness: 0.84,
    metalness: 0.04,
  });
  const brassMat = new THREE.MeshStandardMaterial({
    color: 0xd99b26,
    roughness: 0.36,
    metalness: 0.56,
  });
  const cushionMat = new THREE.MeshStandardMaterial({
    color: 0x3a2012,
    roughness: 0.88,
  });
  const lensMat = new THREE.MeshStandardMaterial({
    color: 0x6cd8ff,
    emissive: 0x1e6e9e,
    emissiveIntensity: 0.38,
    roughness: 0.16,
    metalness: 0.10,
  });
  const glintMat = new THREE.MeshBasicMaterial({ color: 0xeefbff });

  // Snug front-to-temple curved leather strap that tucks smoothly into her hair locks (no floating ring behind head!)
  const strapPts = [];
  for (let i = 0; i <= 18; i++) {
    const u = i / 18;
    const ang = -Math.PI * 0.44 + u * Math.PI * 0.88; // hugs front + temples cleanly
    const rx = 0.225;
    const rz = 0.215;
    strapPts.push(new THREE.Vector3(Math.sin(ang) * rx, -0.005 * Math.cos(ang), Math.cos(ang) * rz));
  }
  const strap = new THREE.Mesh(
    new THREE.TubeGeometry(new THREE.CatmullRomCurve3(strapPts), 22, 0.019, 8, false),
    strapMat
  );
  g.add(strap);

  for (const side of [-1, 1]) {
    const buckle = new THREE.Mesh(new THREE.BoxGeometry(0.020, 0.032, 0.036), brassMat);
    buckle.position.set(side * 0.212, 0.0, 0.078);
    buckle.rotation.y = side * 0.35;
    g.add(buckle);

    const cupGroup = new THREE.Group();
    cupGroup.position.set(side * 0.095, 0.004, 0.216);
    cupGroup.rotation.y = side * 0.28;

    const cushion = new THREE.Mesh(new THREE.TorusGeometry(0.076, 0.016, 8, 20), cushionMat);
    cushion.position.z = -0.011;
    cupGroup.add(cushion);

    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.078, 0.017, 10, 22), brassMat);
    cupGroup.add(rim);

    const lens = new THREE.Mesh(
      new THREE.SphereGeometry(0.072, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.48),
      lensMat
    );
    lens.rotation.x = Math.PI * 0.5;
    lens.scale.set(1, 0.45, 1);
    lens.position.z = -0.004;
    cupGroup.add(lens);

    const glint = new THREE.Mesh(new THREE.CircleGeometry(0.016, 10), glintMat);
    glint.position.set(-0.024, 0.024, 0.028);
    cupGroup.add(glint);

    g.add(cupGroup);
  }

  const bridge = new THREE.Mesh(new THREE.CylinderGeometry(0.013, 0.013, 0.052, 8), brassMat);
  bridge.rotation.z = Math.PI * 0.5;
  bridge.position.set(0, 0.006, 0.232);
  g.add(bridge);

  return g;
}

/**
 * Cute vintage curved translucent tinted glass biplane windscreen ahead of cockpit coaming.
 */
function createBiplaneWindscreen() {
  const g = new THREE.Group();
  const radiusTop = 0.43;
  const radiusBot = 0.47;
  const height = 0.48;
  const arc = Math.PI * 0.64;
  const thetaStart = Math.PI - arc * 0.5; // Centered along -Z (nose direction)

  const glassGeo = new THREE.CylinderGeometry(radiusTop, radiusBot, height, 24, 1, true, thetaStart, arc);
  const glassMat = new THREE.MeshStandardMaterial({
    map: makeWindscreenTex(),
    color: 0xc8f4ff,
    emissive: 0x45a0d0,
    emissiveIntensity: 0.22,
    transparent: true,
    opacity: 0.58,
    roughness: 0.16,
    metalness: 0.08,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const glass = new THREE.Mesh(glassGeo, glassMat);
  g.add(glass);

  const brassMat = new THREE.MeshStandardMaterial({
    color: 0xe0a228,
    roughness: 0.34,
    metalness: 0.60,
  });

  // Top & bottom curved brass frame arches
  for (const [r, y] of [[radiusTop, height * 0.5], [radiusBot, -height * 0.5]]) {
    const pts = [];
    for (let i = 0; i <= 16; i++) {
      const th = thetaStart + (i / 16) * arc;
      pts.push(new THREE.Vector3(Math.sin(th) * r, y, Math.cos(th) * r));
    }
    const rail = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 16, 0.026, 8, false),
      brassMat
    );
    g.add(rail);
  }

  // Left, center-divider, and right brass struts
  for (const frac of [0.0, 0.5, 1.0]) {
    const th = thetaStart + frac * arc;
    const p0 = new THREE.Vector3(Math.sin(th) * radiusBot, -height * 0.5, Math.cos(th) * radiusBot);
    const p1 = new THREE.Vector3(Math.sin(th) * radiusTop, height * 0.5, Math.cos(th) * radiusTop);
    const rTube = frac === 0.5 ? 0.015 : 0.025;
    const post = new THREE.Mesh(new THREE.TubeGeometry(new THREE.LineCurve3(p0, p1), 2, rTube, 8, false), brassMat);
    g.add(post);
  }

  return g;
}

/**
 * Rich billowing crimson aviator scarf with natural twist roll so it reads plush & vibrant from ALL angles!
 */
function createFlutteringScarf() {
  const segs = 18;
  const len = 2.65;
  const geo = new THREE.PlaneGeometry(0.30, len, 2, segs);
  geo.rotateX(Math.PI * 0.5);
  geo.translate(0, 0, len * 0.5);

  const mat = new THREE.MeshStandardMaterial({
    color: 0xf02b32,
    emissive: 0x8a1016,
    emissiveIntensity: 0.36,
    roughness: 0.68,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geo, mat);
  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.056, 8, 18), mat);
  collar.rotation.x = Math.PI * 0.5;
  collar.position.set(0, -0.02, -0.14);
  mesh.add(collar);

  const basePos = new Float32Array(geo.attributes.position.array);
  const update = (time) => {
    const pos = geo.attributes.position;
    const freq = 14.2;
    for (let i = 0; i < pos.count; i++) {
      const bx = basePos[i * 3];
      const by = basePos[i * 3 + 1];
      const bz = basePos[i * 3 + 2];
      const u = Math.max(0, bz / len);
      // Graceful helical ribbon roll (~38 deg base + wind twist) so scarf never goes paper-thin edge-on!
      const twist = 0.68 + Math.sin(time * 6.5 - u * 4.2) * 0.42 * u;
      const rx = bx * Math.cos(twist) - by * Math.sin(twist);
      const ry = bx * Math.sin(twist) + by * Math.cos(twist);
      const waveY = Math.sin(time * freq - u * 6.6) * 0.26 * u;
      const waveX = Math.cos(time * freq * 0.74 - u * 5.2) * 0.28 * u;
      pos.setXYZ(i, rx + waveX, ry + waveY + 0.08 * u, bz);
    }
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  };
  return { mesh, update };
}

/**
 * Floating golden Nano Banana + delicate halo ring + 3 tiny orbiting golden 4-point star motes!
 */
function createAntiGravityBanana(starTex) {
  const g = new THREE.Group();
  const curve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-0.22, -0.32, 0),
    new THREE.Vector3(0.06, -0.12, 0),
    new THREE.Vector3(0.12, 0.14, 0),
    new THREE.Vector3(-0.08, 0.36, 0),
  ]);
  const mat = new THREE.MeshStandardMaterial({
    color: 0xffe054,
    emissive: 0xffb200,
    emissiveIntensity: 0.85,
    roughness: 0.36,
  });
  const body = new THREE.Mesh(new THREE.TubeGeometry(curve, 14, 0.105, 10, false), mat);
  g.add(body);

  const tipMat = new THREE.MeshStandardMaterial({ color: 0x5c3a18, roughness: 0.8 });
  const tip = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.042, 0.09, 8), tipMat);
  tip.position.set(-0.11, 0.39, 0);
  tip.rotation.z = 0.55;
  g.add(tip);

  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(0.40, 0.020, 6, 24),
    new THREE.MeshBasicMaterial({ color: 0xfff0a0, transparent: true, opacity: 0.82 })
  );
  ring.rotation.x = Math.PI * 0.45;
  g.add(ring);

  const starGeo = createFourPointStarGeo(0.095, 0.030, 0.022);
  const starMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.42, 1.18, 0.42) });
  const motes = [];
  const orbits = [
    { r: 0.48, speed: 3.1, phase: 0.0, tiltX: 0.55 },
    { r: 0.54, speed: -2.6, phase: 2.1, tiltX: -0.62 },
    { r: 0.45, speed: 3.6, phase: 4.2, tiltX: 0.20 },
  ];
  for (const ob of orbits) {
    const holder = new THREE.Group();
    const starMesh = new THREE.Mesh(starGeo, starMat);
    holder.add(starMesh);
    const glow = new THREE.Sprite(
      new THREE.SpriteMaterial({
        map: starTex,
        color: new THREE.Color(1.38, 1.10, 0.38),
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      })
    );
    glow.scale.set(0.32, 0.32, 1);
    holder.add(glow);
    g.add(holder);
    motes.push({ holder, starMesh, ...ob });
  }

  const update = (t) => {
    body.rotation.y = t * 1.4;
    ring.rotation.z = t * 0.9;
    for (const m of motes) {
      const a = t * m.speed + m.phase;
      const lx = Math.cos(a) * m.r;
      const lz = Math.sin(a) * m.r;
      const ly = Math.sin(a + m.tiltX) * m.r * 0.45;
      m.holder.position.set(lx, ly, lz);
      m.starMesh.rotation.z = t * 4.0 + m.phase;
      m.starMesh.rotation.y = t * 2.5;
      const tw = 0.72 + 0.28 * Math.sin(t * 9.0 + m.phase);
      m.holder.scale.setScalar(tw);
    }
  };

  return { group: g, update };
}

/**
 * Matte satin anime finish + subtle soft warm sky-rim sheen (strictly clamped < 0.91 linear
 * so ZERO white bloom hotspot ever appears on the red wing or Hakimi!).
 */
function styleSatinRimModel(model, emissiveLift = 0.18, rimStrength = 0.20) {
  model.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    mats.forEach((m) => {
      m.roughnessMap = null;
      m.metalnessMap = null;
      if (m.roughness !== undefined) m.roughness = 0.80;
      if (m.metalness !== undefined) m.metalness = 0.04;
      if (m.map && m.emissiveMap === null) {
        m.emissiveMap = m.map;
        m.emissive = new THREE.Color(0xffffff);
        m.emissiveIntensity = emissiveLift;
      }
      m.onBeforeCompile = (shader) => {
        shader.uniforms.uRimStrength = { value: rimStrength };
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', `#include <common>\nvarying vec3 vRimWorldN;`)
          .replace(
            '#include <worldpos_vertex>',
            `#include <worldpos_vertex>\nvRimWorldN = normalize(mat3(modelMatrix) * objectNormal);`
          );
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', `#include <common>\nuniform float uRimStrength;\nvarying vec3 vRimWorldN;`)
          .replace(
            '#include <dithering_fragment>',
            `
            vec3 rimV = normalize(vViewPosition);
            float rimFres = pow(1.0 - clamp(abs(dot(normalize(normal), rimV)), 0.0, 1.0), 2.8);
            float skyMask = smoothstep(-0.25, 0.70, vRimWorldN.y);
            vec3 warmRim = vec3(1.0, 0.86, 0.62) * rimFres * (0.28 + 0.72 * skyMask) * uRimStrength;
            gl_FragColor.rgb = min(gl_FragColor.rgb + warmRim, vec3(0.91));
            #include <dithering_fragment>
            `
          );
      };
      m.customProgramCacheKey = () => `satinRim_${rimStrength.toFixed(2)}`;
      m.needsUpdate = true;
    });
  });
}

/**
 * Stylized sunlit Ghibli ridge tree with leafy dappled procedural texture & gentle wind sway.
 */
function createStylizedTree(radius, rand, worldUniforms) {
  const g = new THREE.Group();

  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x6b472d, roughness: 0.90 });
  const trunk = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.14, radius * 0.24, radius * 1.45, 9),
    trunkMat
  );
  trunk.position.y = radius * 0.68;
  g.add(trunk);

  const makeCanopyMat = (hex) => {
    const m = new THREE.MeshStandardMaterial({ color: hex, roughness: 0.84, metalness: 0.0 });
    m.onBeforeCompile = (shader) => {
      shader.uniforms.uTime = worldUniforms.uTime;
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying vec3 vLeafPos;`)
        .replace(
          '#include <begin_vertex>',
          `#include <begin_vertex>
          vLeafPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
          float wSway = sin(uTime * 1.9 + vLeafPos.x * 0.8 + position.y * 1.5) * 0.048 * max(0.0, position.y + 0.6);
          transformed.x += wSway;
          `
        );
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\nvarying vec3 vLeafPos;`)
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
          // Subtle sunlit dappled foliage variation so canopies look leafy and painterly!
          float dapple = sin(vLeafPos.x * 5.2 + vLeafPos.y * 4.4) * cos(vLeafPos.z * 5.6 - vLeafPos.y * 3.8);
          diffuseColor.rgb *= (0.90 + 0.16 * dapple);
          `
        );
    };
    m.customProgramCacheKey = () => `treeLeafy_${hex}`;
    return m;
  };

  const deepMat = makeCanopyMat(0x2a6a33);
  const midMat = makeCanopyMat(0x45983b);
  const sunMat = makeCanopyMat(0x88cc46);

  const puffGeo = new THREE.IcosahedronGeometry(1, 2);
  const clusters = [
    { pos: [-0.42, 1.05, 0.18], s: [0.68, 0.56, 0.64], m: deepMat },
    { pos: [0.44, 1.02, -0.10], s: [0.70, 0.54, 0.66], m: deepMat },
    { pos: [0.02, 0.96, 0.36], s: [0.66, 0.50, 0.58], m: deepMat },
    { pos: [0.0, 1.38, 0.0], s: [0.92, 0.80, 0.86], m: midMat },
    { pos: [-0.54, 1.32, -0.14], s: [0.64, 0.58, 0.62], m: midMat },
    { pos: [0.56, 1.34, 0.16], s: [0.66, 0.60, 0.62], m: midMat },
    { pos: [0.14, 1.82, 0.14], s: [0.64, 0.52, 0.58], m: sunMat },
    { pos: [-0.26, 1.72, 0.24], s: [0.52, 0.44, 0.50], m: sunMat },
    { pos: [0.46, 1.62, 0.26], s: [0.44, 0.38, 0.44], m: sunMat },
  ];

  for (const cl of clusters) {
    const m = new THREE.Mesh(puffGeo, cl.m);
    m.position.set(
      (cl.pos[0] + (rand() - 0.5) * 0.08) * radius,
      cl.pos[1] * radius,
      (cl.pos[2] + (rand() - 0.5) * 0.08) * radius
    );
    m.scale.set(cl.s[0] * radius, cl.s[1] * radius, cl.s[2] * radius);
    m.rotation.set(rand() * 1.2, rand() * 3.1, rand() * 1.2);
    g.add(m);
  }
  return g;
}

/**
 * Charming weathered warm-cedar wooden meadow fence curving picturesquely along the sunlit hillside crest!
 */
function createMeadowFence(rand) {
  const group = new THREE.Group();
  const postMat = new THREE.MeshStandardMaterial({ color: 0xa46f42, roughness: 0.86 });
  const railMat = new THREE.MeshStandardMaterial({ color: 0xc28a58, roughness: 0.84 });

  const postPts = [];
  const count = 11;
  for (let i = 0; i < count; i++) {
    const u = i / (count - 1);
    const fx = 0.75 + u * 6.45;
    const fz = -3.1 + Math.sin(u * Math.PI * 1.15) * 1.35;
    const fy = hillHeight(fx, fz);
    const h = 1.12 + (rand() - 0.5) * 0.08;
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.064, 0.082, h, 7), postMat);
    post.position.set(fx, fy + h * 0.48, fz);
    post.rotation.set((rand() - 0.5) * 0.05, rand() * Math.PI, (rand() - 0.5) * 0.06);
    group.add(post);

    // Warm beveled post cap
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.074, 0.070, 0.04, 7), railMat);
    cap.position.set(fx, fy + h * 0.96, fz);
    group.add(cap);

    postPts.push(new THREE.Vector3(fx, fy, fz));
  }

  for (let i = 0; i < postPts.length - 1; i++) {
    const a = postPts[i];
    const b = postPts[i + 1];
    for (const yOff of [0.56, 0.90]) {
      const p0 = new THREE.Vector3(a.x, a.y + yOff, a.z);
      const p1 = new THREE.Vector3(b.x, b.y + yOff, b.z);
      const mid = p0.clone().add(p1).multiplyScalar(0.5);
      const len = p1.clone().sub(p0).length();
      const rail = new THREE.Mesh(new THREE.BoxGeometry(0.058, 0.085, len + 0.04), railMat);
      rail.position.copy(mid);
      rail.lookAt(p1);
      group.add(rail);
    }
  }
  return { group, postPts };
}

/**
 * 3D sculpted 5-petal wildflower blossom geometry (cupped petals!).
 */
function createWildflowerBlossomGeo() {
  const positions = [];
  const normals = [];
  const indices = [];
  const petals = 5;
  let vIdx = 0;
  for (let p = 0; p < petals; p++) {
    const ang = (p / petals) * Math.PI * 2;
    const ca = Math.cos(ang);
    const sa = Math.sin(ang);
    const perpX = -sa;
    const perpZ = ca;

    const pts = [
      [ca * 0.015, 0.005, sa * 0.015],
      [ca * 0.068 + perpX * 0.036, 0.022, sa * 0.068 + perpZ * 0.036],
      [ca * 0.125, 0.034, sa * 0.125],
      [ca * 0.068 - perpX * 0.036, 0.022, sa * 0.068 - perpZ * 0.036],
    ];
    for (const pt of pts) {
      positions.push(pt[0], pt[1], pt[2]);
      normals.push(0, 1, 0);
    }
    indices.push(vIdx, vIdx + 1, vIdx + 2, vIdx, vIdx + 2, vIdx + 3);
    vIdx += 4;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

/**
 * 8 vibrant animated fluttering pastel 3D butterflies hovering gracefully above the meadow!
 */
function createButterflies(rand) {
  const palette = [
    { main: 0xffe45e, accent: 0xffb703 }, // Sunny lemon gold
    { main: 0x8be4ff, accent: 0x38b6ff }, // Sky aqua
    { main: 0xff9ec7, accent: 0xff5c9d }, // Sakura pink
    { main: 0xc9a8ff, accent: 0x9b6bff }, // Soft lavender
    { main: 0xffbe88, accent: 0xff8c42 }, // Warm peach
    { main: 0x98ffd8, accent: 0x34d399 }, // Mint cyan
    { main: 0xfff5c8, accent: 0xffd166 }, // Sunlit cream
    { main: 0xffa8d8, accent: 0xe86ca8 }, // Blossom rose
  ];

  const makeWingGeo = (side) => {
    const shape = new THREE.Shape();
    shape.moveTo(0, 0);
    shape.bezierCurveTo(side * 0.08, 0.10, side * 0.19, 0.11, side * 0.18, 0.015);
    shape.bezierCurveTo(side * 0.16, -0.02, side * 0.09, -0.025, side * 0.07, -0.035);
    shape.bezierCurveTo(side * 0.14, -0.06, side * 0.12, -0.14, side * 0.035, -0.115);
    shape.bezierCurveTo(side * 0.012, -0.09, 0, -0.04, 0, 0);
    const geo = new THREE.ShapeGeometry(shape, 8);
    geo.rotateX(-Math.PI * 0.5);
    return geo;
  };
  const leftWingGeo = makeWingGeo(1);
  const rightWingGeo = makeWingGeo(-1);
  const bodyGeo = new THREE.CapsuleGeometry(0.012, 0.085, 4, 6);
  bodyGeo.rotateX(Math.PI * 0.5);
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x3b2c26, roughness: 0.85 });

  // Curated graceful positions across foreground & midground meadow (always clear of the biplane!)
  const spots = [
    { cx: 1.15, cz: 9.8,  h: 0.72, sc: 1.18 },
    { cx: 3.85, cz: 10.6, h: 0.65, sc: 1.15 },
    { cx: 2.35, cz: 7.4,  h: 0.95, sc: 1.25 },
    { cx: 4.95, cz: 6.8,  h: 1.05, sc: 1.22 },
    { cx: 0.95, cz: 4.6,  h: 1.25, sc: 1.30 },
    { cx: 3.45, cz: 3.5,  h: 1.35, sc: 1.28 },
    { cx: 5.55, cz: 2.2,  h: 1.45, sc: 1.32 },
    { cx: 2.05, cz: 1.2,  h: 1.60, sc: 1.35 },
  ];

  const butterflies = [];
  for (let i = 0; i < spots.length; i++) {
    const pal = palette[i % palette.length];
    const wingMat = new THREE.MeshStandardMaterial({
      color: pal.main,
      emissive: pal.accent,
      emissiveIntensity: 0.42,
      roughness: 0.55,
      side: THREE.DoubleSide,
    });
    const root = new THREE.Group();
    root.add(new THREE.Mesh(bodyGeo, bodyMat));

    const wL = new THREE.Mesh(leftWingGeo, wingMat);
    const wR = new THREE.Mesh(rightWingGeo, wingMat);
    root.add(wL, wR);
    root.scale.setScalar(spots[i].sc);

    butterflies.push({
      root,
      wL,
      wR,
      cx: spots[i].cx,
      cz: spots[i].cz,
      hBase: spots[i].h,
      rx: 0.42 + rand() * 0.48,
      rz: 0.36 + rand() * 0.40,
      speed: 0.55 + rand() * 0.35,
      flapSpeed: 19.0 + rand() * 7.0,
      phase: rand() * Math.PI * 2,
    });
  }

  const update = (t) => {
    for (const b of butterflies) {
      const a = t * b.speed + b.phase;
      const x = b.cx + Math.sin(a) * b.rx;
      const z = b.cz + Math.sin(a * 2.0) * b.rz * 0.5;
      const y = hillHeight(x, z) + b.hBase + Math.sin(t * 2.9 + b.phase) * 0.22;

      const dx = Math.cos(a) * b.rx * b.speed;
      const dz = Math.cos(a * 2.0) * b.rz * b.speed;
      b.root.position.set(x, y, z);
      // Slight gentle pitch toward camera so colorful pastel wings read brightly!
      b.root.rotation.set(0.36 + 0.14 * Math.sin(t * 2.9 + b.phase), Math.atan2(dx, dz), 0);

      const flap = 0.25 + Math.sin(t * b.flapSpeed + b.phase) * 0.85;
      b.wL.rotation.z = flap;
      b.wR.rotation.z = -flap;
    }
  };

  return { butterflies, update };
}

/**
 * Soft diagonal translucent golden god-ray light shafts slanting gracefully down from the sun disk
 * across the upper clouds & meadow (placed cleanly between clouds z=-14 and flight plane z=-1.8!).
 */
function createGodRays(sunPos, worldUniforms) {
  const group = new THREE.Group();

  const configs = [
    { offsetX: -3.2, offsetY: -4.2, z: -10.8, width: 3.4, height: 18.0, rotZ: -0.38, opacity: 0.22, phase: 0.4 },
    { offsetX: -1.4, offsetY: -4.8, z: -10.2, width: 4.0, height: 19.0, rotZ: -0.28, opacity: 0.25, phase: 1.7 },
    { offsetX:  0.5, offsetY: -5.0, z: -10.6, width: 3.6, height: 18.5, rotZ: -0.18, opacity: 0.21, phase: 3.1 },
    { offsetX:  2.3, offsetY: -4.8, z: -11.0, width: 3.4, height: 17.5, rotZ: -0.09, opacity: 0.17, phase: 4.5 },
    { offsetX: -0.4, offsetY: -4.5, z:  -9.6, width: 2.2, height: 17.5, rotZ: -0.23, opacity: 0.20, phase: 2.4 },
    { offsetX: -2.2, offsetY: -4.4, z:  -9.8, width: 2.0, height: 17.0, rotZ: -0.33, opacity: 0.18, phase: 5.2 },
  ];

  for (const cfg of configs) {
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
      uniforms: {
        uTime: worldUniforms.uTime,
        uOpacity: { value: cfg.opacity },
        uPhase: { value: cfg.phase },
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uOpacity;
        uniform float uPhase;
        varying vec2 vUv;
        void main() {
          // Soft Gaussian beam envelope + subtle golden shimmering ray striations
          float edge = pow(sin(clamp(vUv.x, 0.0, 1.0) * 3.14159265), 2.1);
          float vFade = smoothstep(0.0, 0.36, vUv.y) * smoothstep(1.0, 0.78, vUv.y);
          float streak = 0.62 + 0.38 * sin(vUv.x * 14.0 + uPhase + uTime * 0.38)
                              * cos(vUv.x * 8.0 - uPhase * 0.65);
          float alpha = edge * vFade * streak * uOpacity;
          vec3 col = mix(vec3(0.95, 0.74, 0.28), vec3(1.0, 0.90, 0.56), vUv.y);
          gl_FragColor = vec4(col * alpha, alpha);
        }
      `,
    });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(cfg.width, cfg.height, 1, 1), mat);
    mesh.position.set(sunPos.x + cfg.offsetX, sunPos.y + cfg.offsetY, cfg.z);
    mesh.rotation.z = cfg.rotZ;
    group.add(mesh);
  }
  return group;
}

/**
 * Continuous seamless 3D sculpted horizon cloud bank along flight_spec.json's cloud_horizon_ribbon
 * (zero vertical bead creases!).
 */
function buildSeamlessHorizonRibbonGeo(ribbonCloud) {
  const pts = ribbonCloud.projected;
  const nSegX = 110;
  const nSegR = 16;
  const xMin = pts[0].world[0];
  const xMax = pts[pts.length - 1].world[0];

  const sampleRibbon = (x) => {
    const u = THREE.MathUtils.clamp((x - xMin) / (xMax - xMin), 0, 1) * (pts.length - 1);
    const i0 = Math.floor(u);
    const i1 = Math.min(pts.length - 1, i0 + 1);
    const f = u - i0;
    const sf = f * f * (3 - 2 * f);
    const p0 = pts[i0];
    const p1 = pts[i1];
    return {
      y: p0.world[1] + (p1.world[1] - p0.world[1]) * sf,
      z: p0.world[2],
      r: p0.radius + (p1.radius - p0.radius) * sf,
    };
  };

  const positions = [];
  const normals = [];
  const indices = [];

  for (let ix = 0; ix <= nSegX; ix++) {
    const x = -12.0 + (ix / nSegX) * 38.0; // spans comfortably across Panel 3 + bleeds
    const s = sampleRibbon(x);
    const ry = s.r * 0.64;
    const rz = s.r * 0.92;
    for (let ir = 0; ir <= nSegR; ir++) {
      const th = (ir / nSegR) * Math.PI * 2;
      const ny = Math.sin(th);
      const nz = Math.cos(th);
      // Gentle billowy wave along top of horizon cloud bank
      const topBillow = ny > 0 ? (1.0 + 0.14 * Math.sin(x * 0.95) * ny) : 1.0;
      positions.push(x, s.y + ny * ry * topBillow, s.z + nz * rz);
      normals.push(0, ny, nz);
    }
  }

  const stride = nSegR + 1;
  for (let ix = 0; ix < nSegX; ix++) {
    for (let ir = 0; ir < nSegR; ir++) {
      const a = ix * stride + ir;
      const b = (ix + 1) * stride + ir;
      const c = (ix + 1) * stride + (ir + 1);
      const d = ix * stride + (ir + 1);
      indices.push(a, b, d, b, c, d);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

async function boot() {
  const spec = await (await fetch('/spec/flight_spec.json')).json();

  // Renderer + Exact ViewOffset Camera locked pixel-for-pixel to flight_spec.json!
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  });
  renderer.setSize(STRIP_W, FULL_H, false);
  renderer.setPixelRatio(1);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.04;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  document.body.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x66aae4, 0.0032);

  const camera = new THREE.PerspectiveCamera(spec.camera.fov_y_deg, FULL_W / FULL_H, 0.2, 240);
  camera.position.set(...spec.camera.pos);
  camera.lookAt(...spec.camera.target);
  camera.setViewOffset(FULL_W, FULL_H, STRIP_X0, 0, STRIP_W, FULL_H);
  camera.updateProjectionMatrix();

  // Calibrated Real-Time UnrealBloomPass (threshold 0.97 >= 0.96: ONLY sun core & sparkles bloom!)
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(STRIP_W, FULL_H), 0.28, 0.44, 0.97);
  composer.addPass(bloomPass);
  composer.addPass(new OutputPass());

  const worldUniforms = { uTime: { value: 0 } };
  const rand = seededRand(3033);
  const starTex = makeStarSparkleTex();

  // Lighting: Radiant golden sun + vibrant sky/meadow hemisphere + crisp backlight
  const hemiLight = new THREE.HemisphereLight(0x82c6ff, 0x3e8432, 1.12);
  scene.add(hemiLight);

  const sunPos = new THREE.Vector3(...spec.landmarks.sun.world);
  const sunLight = new THREE.DirectionalLight(0xfff0cc, 2.05);
  sunLight.position.set(10, 18, 16);
  scene.add(sunLight);

  const rimLight = new THREE.DirectionalLight(0xffe09a, 1.05);
  rimLight.position.set(sunPos.x, sunPos.y, sunPos.z);
  scene.add(rimLight);

  // 1. Rich Deep Sapphire Summer Sky Dome (LINEAR RGB calibrated for ACES + sRGB OutputPass)
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uSunDir: { value: sunPos.clone().normalize() },
    },
    vertexShader: `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform vec3 uSunDir;
      varying vec3 vWorldPos;
      void main() {
        vec3 dir = normalize(vWorldPos);
        float h = clamp((dir.y + 0.02) / 0.34, 0.0, 1.0);
        vec3 horizon = vec3(0.19, 0.49, 0.84);
        vec3 midSky  = vec3(0.024, 0.205, 0.66);
        vec3 zenith  = vec3(0.008, 0.090, 0.42);
        vec3 col = mix(horizon, midSky, smoothstep(0.0, 0.44, h));
        col = mix(col, zenith, smoothstep(0.38, 0.94, h));

        // Tight golden sun disk & warm corona (never washes out the rich sapphire zenith!)
        float sunDot = max(dot(dir, uSunDir), 0.0);
        col += vec3(0.70, 0.56, 0.28) * pow(sunDot, 52.0) * 0.26;
        col += vec3(1.20, 1.02, 0.68) * pow(sunDot, 280.0) * 1.15;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(160, 32, 24), skyMat));

  // 2. Focused Radiant Golden Sun Core + Subtle Anamorphic Flare + Diagonal Golden God-Ray Shafts!
  const sunSprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: makeSoftGlowTex('rgba(255,255,238,1.0)', 'rgba(255,222,140,0.58)', 'rgba(255,198,105,0.04)'),
      color: new THREE.Color(1.48, 1.28, 0.88),
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  sunSprite.position.set(sunPos.x, sunPos.y - 0.5, sunPos.z + 0.5);
  sunSprite.scale.set(5.8, 5.8, 1);
  scene.add(sunSprite);

  const flareSprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: makeSoftGlowTex('rgba(255,242,202,0.28)', 'rgba(150,218,255,0.12)', 'rgba(130,195,255,0)'),
      color: new THREE.Color(1.05, 1.08, 1.15),
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  flareSprite.position.set(2.9, 7.6, -16.5);
  flareSprite.scale.set(3.6, 3.6, 1);
  scene.add(flareSprite);

  // Soft diagonal translucent golden god-ray light shafts slanting across clouds & meadow!
  scene.add(createGodRays(sunPos, worldUniforms));

  // 3. Unified Fluffy FBM Cumulus Clouds!
  // Uses cloud-level world-height gradient (uCloudYMin..uCloudYMax) instead of per-sphere Y
  // so tucked multi-scale sub-puffs blend SEAMLESSLY into cohesive velvety Ghibli clouds!
  const makeCloudMat = (yMin, yMax, isRibbon = false) =>
    new THREE.ShaderMaterial({
      uniforms: {
        uSunPos: { value: sunPos.clone() },
        uSunDir: { value: new THREE.Vector3(0.22, 0.90, 0.28).normalize() },
        uCloudYMin: { value: yMin },
        uCloudYMax: { value: yMax },
        uIsRibbon: { value: isRibbon ? 1.0 : 0.0 },
      },
      vertexShader: `
        varying vec3 vNormal;
        varying vec3 vWorldPos;
        float hash(vec3 p) {
          p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }
        float vnoise(vec3 x) {
          vec3 i = floor(x), f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i), hash(i+vec3(1,0,0)), f.x), mix(hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i+vec3(0,0,1)), hash(i+vec3(1,0,1)), f.x), mix(hash(i+vec3(0,1,1)), hash(i+vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }
        void main() {
          vec4 wp0 = modelMatrix * vec4(position, 1.0);
          float n = vnoise(wp0.xyz * 0.56) * 0.58 + vnoise(wp0.xyz * 1.35) * 0.28 + vnoise(wp0.xyz * 2.8) * 0.14;
          vec3 displaced = position + normal * ((n - 0.5) * 0.20);
          vNormal = normalize(mat3(modelMatrix) * normal);
          vec4 wp = modelMatrix * vec4(displaced, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uSunPos;
        uniform vec3 uSunDir;
        uniform float uCloudYMin;
        uniform float uCloudYMax;
        uniform float uIsRibbon;
        varying vec3 vNormal;
        varying vec3 vWorldPos;
        float hash(vec3 p) {
          p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }
        float vnoise(vec3 x) {
          vec3 i = floor(x), f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i), hash(i+vec3(1,0,0)), f.x), mix(hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i+vec3(0,0,1)), hash(i+vec3(1,0,1)), f.x), mix(hash(i+vec3(0,1,1)), hash(i+vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }
        float fbm(vec3 p) {
          return vnoise(p * 0.50) * 0.52 + vnoise(p * 1.25) * 0.31 + vnoise(p * 2.75) * 0.17;
        }
        void main() {
          float e = 0.16;
          float f0 = fbm(vWorldPos);
          vec3 grad = vec3(
            fbm(vWorldPos + vec3(e, 0.0, 0.0)) - f0,
            fbm(vWorldPos + vec3(0.0, e, 0.0)) - f0,
            fbm(vWorldPos + vec3(0.0, 0.0, e)) - f0
          ) / e;
          // Soft fluffy FBM micro-billow normal perturbation (unified across overlapping sub-puffs!)
          vec3 N = normalize(vNormal - grad * 0.30);
          vec3 V = normalize(cameraPosition - vWorldPos);

          // Unified cloud-group vertical height gradient -> zero dark seam rings between overlapping puffs!
          float cloudH = clamp((vWorldPos.y - uCloudYMin) / max(0.5, uCloudYMax - uCloudYMin), 0.0, 1.0);
          float ndl = dot(N, uSunDir) * 0.45 + 0.55;
          float shade = clamp(cloudH * 0.58 + ndl * 0.42 + (f0 - 0.5) * 0.24, 0.0, 1.0);

          vec3 underCol = vec3(0.18, 0.27, 0.54);  // Rich Ghibli sapphire-lavender underside
          vec3 midCol   = vec3(0.50, 0.62, 0.82);  // Airy cool periwinkle midtone
          vec3 litCol   = vec3(0.90, 0.88, 0.82);  // Warm sunlit ivory billow crown

          vec3 col = mix(underCol, midCol, smoothstep(0.12, 0.48, shade));
          col = mix(col, litCol, smoothstep(0.42, 0.84, shade));

          // Warm golden sunlit edge rim along upper & sun-facing silhouettes!
          vec3 toSun = normalize(uSunPos - vWorldPos);
          float fresnel = pow(1.0 - max(dot(N, V), 0.0), 2.2);
          float sunSide = smoothstep(-0.15, 0.85, dot(N, toSun) * 0.55 + cloudH * 0.65);
          float distSun = length(vWorldPos.xy - uSunPos.xy);
          float sunGlow = exp(-distSun * 0.20);
          col += vec3(1.02, 0.78, 0.34) * fresnel * sunSide * (0.28 + 0.48 * sunGlow);

          // Soft atmospheric sapphire veil for distant horizon cloud bank
          if (uIsRibbon > 0.5) {
            col = mix(vec3(0.25, 0.47, 0.78), col, 0.72);
          }

          gl_FragColor = vec4(min(col, vec3(0.94)), 1.0);
        }
      `,
    });

  const puffGeo = new THREE.SphereGeometry(1, 30, 24);
  const cloudRand = seededRand(8842);
  for (const c of spec.clouds) {
    if (c.id === 'cloud_horizon_ribbon') {
      // Seamless continuous distant cloud bank locked to spec horizon curve!
      const ribbonGeo = buildSeamlessHorizonRibbonGeo(c);
      const ribbonMat = makeCloudMat(4.6, 6.7, true);
      scene.add(new THREE.Mesh(ribbonGeo, ribbonMat));
      continue;
    }

    // Compute unified Y-range for this entire cumulus cloud group
    let yMin = Infinity;
    let yMax = -Infinity;
    for (const p of c.projected) {
      yMin = Math.min(yMin, p.world[1] - p.radius * 0.9);
      yMax = Math.max(yMax, p.world[1] + p.radius * 0.9);
    }
    const cMat = makeCloudMat(yMin, yMax, false);
    const isSeamCloud = c.id === 'cloud_seam2' || c.id === 'cloud_seam3';

    for (const p of c.projected) {
      const [wx, wy, wz] = p.world;
      if (wx < -8 || wx > 26) continue;

      // Primary spec-locked cumulus puff
      const m = new THREE.Mesh(puffGeo, cMat);
      m.position.set(wx, wy, wz);
      m.scale.set(p.radius * 1.03, p.radius * 0.95, p.radius * 0.88);
      scene.add(m);

      // Multi-scale organically tucked sub-puffs (strictly inside outer spec silhouette across seams!)
      const subCount = isSeamCloud ? 3 : 4;
      for (let k = 0; k < subCount; k++) {
        const ang = (k / subCount) * Math.PI * 2 + cloudRand() * 0.75;
        const dist = p.radius * (isSeamCloud ? (0.26 + cloudRand() * 0.14) : (0.32 + cloudRand() * 0.16));
        const subR = p.radius * (isSeamCloud ? (0.52 + cloudRand() * 0.14) : (0.54 + cloudRand() * 0.18));
        const sx = wx + Math.cos(ang) * dist;
        const sy = wy + Math.sin(ang) * dist * 0.78 + p.radius * 0.06;
        const sz = wz + (0.18 + cloudRand() * 0.30) * p.radius;
        const sm = new THREE.Mesh(puffGeo, cMat);
        sm.position.set(sx, sy, sz);
        sm.scale.set(subR * 1.05, subR * 0.92, subR * 0.82);
        scene.add(sm);
      }
    }
  }

  // 4. Distant Misty Mountain Ridge at z = -34
  {
    const segs = 120;
    const distGeo = new THREE.PlaneGeometry(96, 18, segs, 4);
    const pos = distGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const v = (pos.getY(i) + 9) / 18;
      const topY = distantHillHeight(x);
      pos.setY(i, -6.0 + v * (topY + 6.0));
    }
    distGeo.computeVertexNormals();
    const distMat = new THREE.MeshBasicMaterial({ color: 0x6ea2c4 });
    const distMesh = new THREE.Mesh(distGeo, distMat);
    distMesh.position.set(0, 0, -34.0);
    scene.add(distMesh);
  }

  // Shared GLSL for clearly readable soft drifting cloud shadows gliding across the sunlit meadow!
  const CLOUD_SHADOW_GLSL = `
    float calcCloudSunlit(vec2 xz, float time) {
      vec2 p1 = xz * 0.24 + vec2(-time * 0.34, time * 0.11);
      vec2 p2 = xz * 0.42 + vec2(-time * 0.24, -time * 0.15);
      float w = sin(p1.x) * cos(p1.y) * 0.65 + sin(p2.x + p2.y * 0.75) * 0.35;
      return smoothstep(-0.28, 0.32, w);
    }
  `;

  // 5. Exact Continuous Rolling Ghibli Hill Terrain (`hillHeight(x, z)`) + Drifting Cloud Shadows
  const terrainGeo = new THREE.PlaneGeometry(46, 42, 96, 84);
  terrainGeo.rotateX(-Math.PI * 0.5);
  {
    const pos = terrainGeo.attributes.position;
    const cols = new Float32Array(pos.count * 3);
    const cHigh = new THREE.Color(0x6ac447);
    const cLow = new THREE.Color(0x367632);
    const cSun = new THREE.Color(0x9be052);
    const tmpC = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i) + 4.0;
      const z = pos.getZ(i) + 2.0;
      const y = hillHeight(x, z);
      pos.setXYZ(i, x, y, z);
      const t = THREE.MathUtils.clamp((y - 0.5) / 3.2, 0, 1);
      tmpC.copy(cLow).lerp(cHigh, t);
      const sunPatch = Math.max(0, Math.sin(x * 0.25) * Math.cos(z * 0.22));
      tmpC.lerp(cSun, sunPatch * 0.28);
      cols[i * 3] = tmpC.r;
      cols[i * 3 + 1] = tmpC.g;
      cols[i * 3 + 2] = tmpC.b;
    }
    terrainGeo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    terrainGeo.computeVertexNormals();
  }
  const terrainMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0.0 });
  terrainMat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = worldUniforms.uTime;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nvarying vec2 vTerrainXZ;`)
      .replace('#include <worldpos_vertex>', `#include <worldpos_vertex>\nvTerrainXZ = (modelMatrix * vec4(transformed, 1.0)).xz;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying vec2 vTerrainXZ;\n${CLOUD_SHADOW_GLSL}`)
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        float cs = calcCloudSunlit(vTerrainXZ, uTime);
        diffuseColor.rgb *= mix(vec3(0.48, 0.66, 0.78), vec3(1.14, 1.12, 0.94), cs);
        `
      );
  };
  scene.add(new THREE.Mesh(terrainGeo, terrainMat));

  // 5b. Leafy Stylized Sunlit Midground Trees (aligning with spec trees at seam x=1440 + Panel 3 ridge!)
  const treeSpecs = [
    ...spec.landmarks.trees
      .filter((tr) => tr.world[0] >= 8.5 && tr.world[0] <= 12.5)
      .map((tr) => ({ x: tr.world[0], z: tr.world[2], r: tr.radius })),
    { x: 1.25, z: -8.4, r: 1.12 },
    { x: 2.55, z: -8.9, r: 0.88 },
    { x: 7.75, z: -8.3, r: 1.08 },
  ];
  for (const ts of treeSpecs) {
    const tr = createStylizedTree(ts.r, rand, worldUniforms);
    tr.position.set(ts.x, hillHeight(ts.x, ts.z) - 0.16, ts.z);
    scene.add(tr);
  }

  // 5c. Charming Weathered Wooden Meadow Fence along Midground Hillside Crest
  const fence = createMeadowFence(rand);
  scene.add(fence.group);

  // 6. 16,000 Real-Time Swaying 3D Instanced Grass Blades with Drifting Cloud Shadows!
  const bladeGeo = new THREE.BufferGeometry();
  const bladeVerts = new Float32Array([
    -0.052, 0.0, 0.0,
     0.052, 0.0, 0.0,
    -0.030, 0.46, 0.035,
     0.030, 0.46, 0.035,
     0.0,   0.94, 0.12,
  ]);
  bladeGeo.setAttribute('position', new THREE.BufferAttribute(bladeVerts, 3));
  bladeGeo.setIndex([0, 1, 2, 1, 3, 2, 2, 3, 4]);
  bladeGeo.computeVertexNormals();

  const grassMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.78,
    side: THREE.DoubleSide,
  });
  grassMat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = worldUniforms.uTime;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying float vBladeH;\nvarying vec2 vGrassXZ;`)
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vBladeH = clamp(position.y / 0.94, 0.0, 1.0);
        vec3 instPos = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]);
        vGrassXZ = instPos.xz;
        float gust = sin(uTime * 2.8 + instPos.x * 0.45 + instPos.z * 0.32)
                   + 0.35 * sin(uTime * 5.2 + instPos.x * 0.85 - instPos.z * 0.55);
        float sway = gust * 0.21 * vBladeH * vBladeH;
        transformed.x += sway;
        transformed.z += sway * 0.42;
        `
      );
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying float vBladeH;\nvarying vec2 vGrassXZ;\n${CLOUD_SHADOW_GLSL}`)
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        float cs = calcCloudSunlit(vGrassXZ, uTime);
        vec3 bladeGrad = mix(vec3(0.42, 0.62, 0.34), vec3(1.18, 1.26, 0.84), vBladeH);
        diffuseColor.rgb *= bladeGrad * mix(vec3(0.54, 0.70, 0.82), vec3(1.12, 1.10, 0.94), cs);
        `
      );
  };

  const GRASS_COUNT = 16000;
  const grassMesh = new THREE.InstancedMesh(bladeGeo, grassMat, GRASS_COUNT);
  const dummy = new THREE.Object3D();
  const c1 = new THREE.Color(0x499f3a);
  const c2 = new THREE.Color(0x8cd248);
  const tc = new THREE.Color();
  for (let i = 0; i < GRASS_COUNT; i++) {
    const gx = -4.5 + rand() * 20.0;
    const gz = -8.5 + rand() * 23.5;
    const gy = hillHeight(gx, gz) - 0.04;
    // Trim grass slightly shorter right near the wooden fence so rails read cleanly!
    const nearFence = gx > 0.4 && gx < 7.6 && gz > -4.0 && gz < -1.0;
    dummy.position.set(gx, gy, gz);
    dummy.rotation.set((rand() - 0.5) * 0.25, rand() * Math.PI * 2, (rand() - 0.5) * 0.25);
    const sc = (0.44 + rand() * 0.56) * (gz > 8 ? 0.68 : 1.0) * (nearFence ? 0.62 : 1.0);
    dummy.scale.set(sc * 0.84, sc, sc);
    dummy.updateMatrix();
    grassMesh.setMatrixAt(i, dummy.matrix);
    tc.copy(c1).lerp(c2, rand());
    grassMesh.setColorAt(i, tc);
  }
  grassMesh.instanceMatrix.needsUpdate = true;
  grassMesh.instanceColor.needsUpdate = true;
  scene.add(grassMesh);

  // 6b. Richer Multi-Color 3D Wildflower Blossoms (5-petal daisies w/ golden centers, sakura pink & sky-blue petals!)
  const FLOWER_COUNT = 780;
  const petalGeo = createWildflowerBlossomGeo();
  const centerGeo = new THREE.SphereGeometry(0.036, 7, 6);
  centerGeo.scale(1, 0.55, 1);
  centerGeo.translate(0, 0.020, 0);

  const applyFlowerWind = (mat, tag) => {
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uTime = worldUniforms.uTime;
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying vec2 vFlXZ;`)
        .replace(
          '#include <begin_vertex>',
          `#include <begin_vertex>
          vec3 instPos = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]);
          vFlXZ = instPos.xz;
          float sway = sin(uTime * 2.8 + instPos.x * 0.45 + instPos.z * 0.32) * 0.14;
          transformed.x += sway;
          transformed.z += sway * 0.42;
          `
        );
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying vec2 vFlXZ;\n${CLOUD_SHADOW_GLSL}`)
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
          float cs = calcCloudSunlit(vFlXZ, uTime);
          diffuseColor.rgb *= mix(vec3(0.66, 0.78, 0.88), vec3(1.08, 1.06, 0.98), cs);
          `
        );
    };
    mat.customProgramCacheKey = () => `flowerWind_${tag}`;
  };

  const petalMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.68, side: THREE.DoubleSide });
  const centerMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.65 });
  applyFlowerWind(petalMat, 'petal');
  applyFlowerWind(centerMat, 'center');

  const flowerPetals = new THREE.InstancedMesh(petalGeo, petalMat, FLOWER_COUNT);
  const flowerCenters = new THREE.InstancedMesh(centerGeo, centerMat, FLOWER_COUNT);

  const flowerPalette = [
    { petal: new THREE.Color(0xfffdf6), center: new THREE.Color(0xffbe22) },
    { petal: new THREE.Color(0xfffdf6), center: new THREE.Color(0xffbe22) },
    { petal: new THREE.Color(0xff94be), center: new THREE.Color(0xffe169) },
    { petal: new THREE.Color(0x7fd4ff), center: new THREE.Color(0xfff08a) },
    { petal: new THREE.Color(0xffe259), center: new THREE.Color(0xe88918) },
  ];

  for (let i = 0; i < FLOWER_COUNT; i++) {
    const fx = -2.8 + rand() * 17.0;
    const fz = -5.5 + rand() * 20.5;
    const fy = hillHeight(fx, fz) + 0.26 + rand() * 0.14;
    dummy.position.set(fx, fy, fz);
    dummy.rotation.set(0.32 + (rand() - 0.5) * 0.25, rand() * Math.PI * 2, (rand() - 0.5) * 0.22);
    const sc = (0.80 + rand() * 0.72) * (fz > 8 ? 0.78 : 1.0);
    dummy.scale.setScalar(sc);
    dummy.updateMatrix();
    flowerPetals.setMatrixAt(i, dummy.matrix);
    flowerCenters.setMatrixAt(i, dummy.matrix);

    const pick = flowerPalette[Math.floor(rand() * flowerPalette.length)];
    flowerPetals.setColorAt(i, pick.petal);
    flowerCenters.setColorAt(i, pick.center);
  }
  flowerPetals.instanceMatrix.needsUpdate = true;
  flowerPetals.instanceColor.needsUpdate = true;
  flowerCenters.instanceMatrix.needsUpdate = true;
  flowerCenters.instanceColor.needsUpdate = true;
  scene.add(flowerPetals, flowerCenters);

  // 6c. 8 Animated Fluttering Pastel 3D Butterflies!
  const butterflySystem = createButterflies(rand);
  for (const b of butterflySystem.butterflies) scene.add(b.root);

  // 7. REAL 3D BIPLANE + HAKIMI GLB MODELS (fuselage centered at local y = -1.65)
  const loader = new GLTFLoader();
  const planeRoot = new THREE.Group();
  planeRoot.scale.setScalar(spec.meta.plane_scale);
  scene.add(planeRoot);

  const fuselageGroup = new THREE.Group();
  fuselageGroup.position.set(0, spec.meta.fuselage_y_offset, 0);
  planeRoot.add(fuselageGroup);

  const [planeGltf, hakGltf] = await Promise.all([
    loader.loadAsync('/panel3_threejs/public/assets/models/biplane_red.glb'),
    loader.loadAsync('/panel3_threejs/public/assets/models/hakimi_rigged.glb'),
  ]);
  const planeModel = planeGltf.scene;
  styleSatinRimModel(planeModel, 0.18, 0.19);
  fuselageGroup.add(planeModel);

  let propeller = null;
  planeModel.traverse((o) => {
    if (o.name === 'Propeller' || o.name.toLowerCase().includes('propeller')) propeller = o;
  });

  // Translucent spinning propeller blur disc
  const propDisc = new THREE.Mesh(
    new THREE.PlaneGeometry(2.15, 2.15),
    new THREE.MeshBasicMaterial({
      map: makeSoftGlowTex('rgba(255,248,225,0.08)', 'rgba(255,242,205,0.42)', 'rgba(255,250,232,0.48)'),
      transparent: true,
      opacity: 0.72,
      side: THREE.DoubleSide,
      depthWrite: false,
    })
  );
  if (propeller) {
    propDisc.position.copy(propeller.position);
    propDisc.position.z -= 0.06;
    propeller.parent.add(propDisc);
  }

  // Cute translucent tinted curved glass biplane windscreen perched right on front cockpit rim!
  const windscreen = createBiplaneWindscreen();
  windscreen.position.set(0.0, 2.42, -0.22);
  windscreen.rotation.x = 0.34;
  fuselageGroup.add(windscreen);

  // Seat rigged Hakimi snugly INSIDE the leather cockpit collar while her chest star & whole face shine proudly above!
  const hakModel = hakGltf.scene;
  styleSatinRimModel(hakModel, 0.24, 0.24);
  const hakAnchor = new THREE.Group();
  hakAnchor.position.set(0.0, 2.12, 0.10);
  hakModel.scale.setScalar(1.55);
  hakModel.rotation.y = Math.PI;
  hakAnchor.add(hakModel);
  fuselageGroup.add(hakAnchor);

  const bones = {};
  const restQ = {};
  const trackedNames = [
    'Hips', 'Spine', 'Chest', 'Neck', 'Head',
    'LeftArm', 'RightArm', 'Hair_L', 'Hair_R', 'Hair_Back', 'Tail',
  ];
  hakModel.traverse((o) => {
    if (trackedNames.includes(o.name)) {
      bones[o.name] = o;
      restQ[o.name] = o.quaternion.clone();
    }
  });

  // Attach snug brass aviator goggles directly to Head bone (zero floating ring, turns with her head!)
  const goggles = createSnugPilotGoggles();
  goggles.position.set(0.0, 0.345, 0.014);
  goggles.rotation.x = -0.24;
  if (bones.Head) {
    bones.Head.add(goggles);
  }

  // Orbiting glowing miniature 4-point star sparkle near her rainbow hairpin (upper-left temple!)
  const hairpinStarPivot = new THREE.Group();
  hairpinStarPivot.position.set(0.20, 0.36, 0.21);
  const hairpinStarMesh = new THREE.Mesh(
    createFourPointStarGeo(0.072, 0.022, 0.018),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(1.42, 1.24, 0.62) })
  );
  const hairpinStarSprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: starTex,
      color: new THREE.Color(1.40, 1.22, 0.72),
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  hairpinStarSprite.scale.set(0.26, 0.26, 1);
  const hairpinStarNode = new THREE.Group();
  hairpinStarNode.add(hairpinStarMesh, hairpinStarSprite);
  hairpinStarPivot.add(hairpinStarNode);
  if (bones.Head) {
    bones.Head.add(hairpinStarPivot);
  }

  // Lush billowing crimson aviator scarf around Hakimi's neck
  const scarf = createFlutteringScarf();
  scarf.mesh.position.set(0.0, 0.36, 0.20);
  hakAnchor.add(scarf.mesh);

  // Floating golden Nano Banana + 3 orbiting golden star motes cleanly above the tail fin!
  const banana = createAntiGravityBanana(starTex);
  banana.group.position.set(0.55, 2.76, 1.56);
  fuselageGroup.add(banana.group);

  // Soft warm hero fill light gently illuminating Hakimi's face (zero harsh glare on red wing!)
  const heroLight = new THREE.PointLight(0xfff4de, 1.12, 20, 1.5);
  heroLight.position.set(-2.2, 3.9, 5.4);
  planeRoot.add(heroLight);

  // 8. Signature Three.js Sparkling Starlight + Nano-Banana-Gold Contrail + Delicate Meadow Pollen
  const SPARK_COUNT = 1220;
  const sparkPos = new Float32Array(SPARK_COUNT * 3);
  const sparkCol = new Float32Array(SPARK_COUNT * 3);
  const sparkSize = new Float32Array(SPARK_COUNT);
  const sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute('position', new THREE.BufferAttribute(sparkPos, 3));
  sparkGeo.setAttribute('color', new THREE.BufferAttribute(sparkCol, 3));
  sparkGeo.setAttribute('aSize', new THREE.BufferAttribute(sparkSize, 1));

  const sparkMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTex: { value: starTex } },
    vertexShader: `
      attribute float aSize;
      attribute vec3 color;
      varying vec3 vColor;
      void main() {
        vColor = color;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = aSize * (320.0 / max(1.0, -mv.z));
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: `
      uniform sampler2D uTex;
      varying vec3 vColor;
      void main() {
        vec4 tex = texture2D(uTex, gl_PointCoord);
        if (tex.a < 0.02) discard;
        gl_FragColor = vec4(vColor * tex.rgb, tex.a);
      }
    `,
  });
  const sparkPoints = new THREE.Points(sparkGeo, sparkMat);
  sparkPoints.frustumCulled = false;
  scene.add(sparkPoints);

  const TRAIL_COUNT = 1000;
  const sparkSeeds = Array.from({ length: SPARK_COUNT }, (_, i) => {
    const isAmbient = i >= TRAIL_COUNT;
    const isFlare = !isAmbient && (i % 8 === 0);
    return {
      ageFrac: (i % TRAIL_COUNT) / TRAIL_COUNT,
      isAmbient,
      isFlare,
      ox: (rand() - 0.5) * 1.12,
      oy: (rand() - 0.5) * 0.92,
      oz: (rand() - 0.5) * 0.92,
      phase: rand() * Math.PI * 2,
      stream: i % 4 === 0 ? 1 : (i % 4 === 1 ? 2 : 0),
      baseSize: isFlare ? (0.88 + rand() * 0.70) : (0.34 + rand() * 0.62),
      hue: rand(),
      ax: -0.5 + rand() * 11.5,
      ay: i % 2 === 0 ? (1.8 + rand() * 2.7) : (9.2 + rand() * 4.2),
      az: i % 2 === 0 ? (-3.0 + rand() * 14.0) : (-12.5 + rand() * 5.0),
    };
  });

  const mBasis = new THREE.Matrix4();
  const vR = new THREE.Vector3();
  const vU = new THREE.Vector3();
  const vB = new THREE.Vector3();
  const qTmp = new THREE.Quaternion();
  const eTmp = new THREE.Euler();

  function setBoneParentEuler(name, ex, ey, ez, order = 'YXZ') {
    const b = bones[name];
    if (!b || !restQ[name]) return;
    eTmp.set(ex, ey, ez, order);
    qTmp.setFromEuler(eTmp);
    b.quaternion.copy(qTmp).multiply(restQ[name]);
  }

  function renderFrame(frameIdx) {
    const fr = spec.frames[frameIdx];
    const t = fr.t;
    worldUniforms.uTime.value = t;

    // Exact orthonormal planeRoot transform locked to flight_spec.json!
    planeRoot.position.set(fr.pos[0], fr.pos[1], fr.pos[2]);
    vR.set(fr.right[0], fr.right[1], fr.right[2]);
    vU.set(fr.up[0], fr.up[1], fr.up[2]);
    vB.set(fr.back[0], fr.back[1], fr.back[2]);
    mBasis.makeBasis(vR, vU, vB);
    planeRoot.quaternion.setFromRotationMatrix(mBasis);

    if (propeller) propeller.rotation.z = fr.prop_angle;
    propDisc.rotation.z = -fr.prop_angle * 0.45;

    // Live Per-Frame Hakimi Skeletal Animation!
    setBoneParentEuler('Spine', Math.sin(t * 4.2) * 0.03, 0, Math.sin(t * 2.6) * 0.025);
    setBoneParentEuler('Chest', Math.sin(t * 4.2 + 0.4) * 0.035, fr.pass === 2 ? 0.10 : -0.05, 0);

    if (fr.pass === 2) {
      // Return Close-Up Pass 2: turn Head ~30° toward camera (+X) so BOTH magenta/amber eyes shine clearly!
      setBoneParentEuler('Neck', -0.04, 0.13, -0.02);
      setBoneParentEuler(
        'Head',
        -0.04 + Math.sin(t * 4.0) * 0.03,
        0.40 + Math.sin(t * 3.0) * 0.035,
        -0.07 + Math.sin(t * 5.2) * 0.035
      );
      // Raise & wave her camera-facing LeftArm UP and slightly FORWARD (+X tilt pushes +Y arm toward +Z face-front!)
      setBoneParentEuler(
        'LeftArm',
        0.38 + Math.sin(t * 11.5) * 0.08,
        0.18,
        1.72 + Math.sin(t * 11.5) * 0.34
      );
      setBoneParentEuler('RightArm', 0.24, 0.10, -0.26);
    } else {
      // Pass 1: Eager joyful flight posture with slight glance & excited wave toward camera (-X = her Right)
      setBoneParentEuler('Neck', 0.05, -0.07, 0.0);
      setBoneParentEuler(
        'Head',
        -0.03 + Math.sin(t * 4.4) * 0.038,
        -0.20 + Math.sin(t * 2.8) * 0.04,
        Math.sin(t * 3.8) * 0.038
      );
      setBoneParentEuler('RightArm', 0.34, -0.18, -1.35 + Math.sin(t * 9.0) * 0.24);
      setBoneParentEuler('LeftArm', 0.24, -0.10, 0.28);
    }

    // Dynamic slipstream sway for Hair_L, Hair_R, Hair_Back & Tail on BOTH passes!
    // Slightly sweep Hair_L further back on Pass 2 so her waving LeftArm stays 100% clear!
    setBoneParentEuler(
      'Hair_L',
      (fr.pass === 2 ? 0.62 : 0.46) + Math.sin(t * 13.5) * 0.13,
      0.08 + Math.cos(t * 9.2) * 0.08,
      0.10 + Math.sin(t * 11.0 + 0.7) * 0.09
    );
    setBoneParentEuler(
      'Hair_R',
      0.46 + Math.sin(t * 13.5 + 1.4) * 0.13,
      -0.08 + Math.cos(t * 9.2 + 1.1) * 0.08,
      -0.12 + Math.sin(t * 11.0 + 2.0) * 0.09
    );
    setBoneParentEuler(
      'Hair_Back',
      0.55 + Math.sin(t * 14.5 + 0.5) * 0.16,
      Math.sin(t * 8.0) * 0.07,
      Math.cos(t * 10.5) * 0.06
    );
    setBoneParentEuler(
      'Tail',
      0.16 + Math.cos(t * 8.5) * 0.16,
      Math.sin(t * 10.2) * 0.30,
      Math.sin(t * 7.4) * 0.10
    );

    // Orbiting miniature 4-point star sparkle near Hakimi's rainbow hairpin
    const hpAng = t * 3.4;
    hairpinStarNode.position.set(
      Math.cos(hpAng) * 0.065,
      Math.sin(hpAng) * 0.048,
      Math.sin(hpAng * 1.3) * 0.032
    );
    hairpinStarMesh.rotation.z = t * 4.2;
    hairpinStarNode.scale.setScalar(0.78 + 0.28 * Math.sin(t * 10.5));

    scarf.update(t);
    banana.group.position.y = 2.76 + Math.sin(t * 3.8) * 0.16;
    banana.group.rotation.y = t * 1.4;
    banana.group.rotation.z = 0.22 + Math.sin(t * 2.6) * 0.12;
    banana.update(t);

    butterflySystem.update(t);

    // Crisp Starlight + Nano-Banana-Gold particle contrail cleanly behind tail & wingtips!
    const historyLen = 74;
    const pArr = sparkGeo.attributes.position.array;
    const cArr = sparkGeo.attributes.color.array;
    const sArr = sparkGeo.attributes.aSize.array;

    for (let i = 0; i < SPARK_COUNT; i++) {
      const sd = sparkSeeds[i];
      if (sd.isAmbient) {
        pArr[i * 3] = sd.ax + Math.sin(t * 0.65 + sd.phase) * 0.75;
        pArr[i * 3 + 1] = sd.ay + Math.cos(t * 0.85 + sd.phase) * 0.45;
        pArr[i * 3 + 2] = sd.az;
        const tw = 0.45 + 0.55 * Math.pow(0.5 + 0.5 * Math.sin(t * 3.4 + sd.phase), 1.6);
        cArr[i * 3] = 1.25 * tw;
        cArr[i * 3 + 1] = 1.15 * tw;
        cArr[i * 3 + 2] = 0.75 * tw;
        sArr[i] = sd.baseSize * 0.70 * tw;
      } else {
        const minBack = sd.stream === 0 ? 4 : 7;
        const backF = minBack + Math.floor(sd.ageFrac * historyLen);
        const srcF = frameIdx - backF;
        if (srcF < 0 || spec.frames[srcF].pass !== fr.pass) {
          pArr[i * 3] = 0;
          pArr[i * 3 + 1] = -999;
          pArr[i * 3 + 2] = 0;
          sArr[i] = 0;
          continue;
        }
        const fSrc = spec.frames[srcF];
        const anchor =
          sd.stream === 0 ? fSrc.tail_smoke : sd.stream === 1 ? fSrc.left_tip : fSrc.right_tip;
        const age = sd.ageFrac;
        const spread = (sd.stream === 0 ? 0.08 : 0.05) + age * 0.94;
        const driftY = Math.sin(t * 3.0 + sd.phase) * 0.18 * age + age * 0.24;
        pArr[i * 3] = anchor[0] + sd.ox * spread;
        pArr[i * 3 + 1] = anchor[1] + sd.oy * spread + driftY;
        pArr[i * 3 + 2] = anchor[2] + sd.oz * spread;

        const twinkle = sd.isFlare
          ? 0.35 + 0.88 * Math.pow(0.5 + 0.5 * Math.sin(t * 14.0 + sd.phase), 2.4)
          : 0.65 + 0.35 * Math.sin(t * 9.0 + sd.phase);
        const fade = Math.pow(1.0 - age, 1.28) * twinkle;

        if (sd.hue < 0.50) {
          cArr[i * 3] = 1.72 * fade;
          cArr[i * 3 + 1] = 1.22 * fade;
          cArr[i * 3 + 2] = 0.18 * fade; // Vivid Nano Banana Gold
        } else if (sd.hue < 0.78) {
          cArr[i * 3] = 0.42 * fade;
          cArr[i * 3 + 1] = 1.32 * fade;
          cArr[i * 3 + 2] = 1.82 * fade; // Electric Sky Cyan
        } else {
          cArr[i * 3] = 1.48 * fade;
          cArr[i * 3 + 1] = 1.46 * fade;
          cArr[i * 3 + 2] = 1.56 * fade; // Crisp Starlight White
        }
        const closeScale = fr.pass === 2 ? 1.05 : 1.0;
        sArr[i] = sd.baseSize * (0.76 - age * 0.34) * closeScale * (sd.isFlare ? 1.15 : 1.0);
      }
    }
    sparkGeo.attributes.position.needsUpdate = true;
    sparkGeo.attributes.color.needsUpdate = true;
    sparkGeo.attributes.aSize.needsUpdate = true;

    composer.render();
    return true;
  }

  renderFrame(112);
  window.__THREE_READY = true;
  window.__THREE_RENDER = renderFrame;
}

boot();
