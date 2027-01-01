/* Hopline — original 3D lane hopper. Tuning lives in CFG; every number is a placeholder. */
import * as THREE from '../vendor/three/r170/three.module.min.js?v=1';

const CFG = {
  idleSeconds: 7, /* [PLACEHOLDER 7s] */
  idleWarn: 2, /* [PLACEHOLDER 2s] */
  hopDuration: 0.16, /* [PLACEHOLDER] */
  hopHeight: 0.52, /* [PLACEHOLDER] */
  hopBuffer: 1, /* [PLACEHOLDER] */
  colsMin: -4, /* [PLACEHOLDER] */
  colsMax: 4, /* [PLACEHOLDER] */
  laneWindowBehind: 6, /* [PLACEHOLDER] */
  laneWindowAhead: 18, /* [PLACEHOLDER] */
  startSafeRows: 3, /* [PLACEHOLDER] */
  swipeMinPx: 28, /* [PLACEHOLDER] */
  tapMaxPx: 14, /* [PLACEHOLDER] */
  tapMaxMs: 280, /* [PLACEHOLDER] */
  maxDelta: 0.05, /* [PLACEHOLDER] */
  camFollow: 8, /* [PLACEHOLDER] */
  camHeight: 11, /* [PLACEHOLDER] */
  camBack: 9, /* [PLACEHOLDER] */
  camLookAhead: 3.45, /* [PLACEHOLDER] */
  orthoHalfH: 5.4, /* [PLACEHOLDER] */
  pixelRatioCap: 2, /* [PLACEHOLDER] */
  shadowMapSize: 512, /* [PLACEHOLDER] */
  carSpeedMin: 1.6, /* [PLACEHOLDER] */
  carSpeedMax: 4.4, /* [PLACEHOLDER] */
  logSpeedMin: 0.9, /* [PLACEHOLDER] */
  logSpeedMax: 2.2, /* [PLACEHOLDER] */
  trainWarn: 1.15, /* [PLACEHOLDER] */
  trainSpeed: 14, /* [PLACEHOLDER] */
  trainGapMin: 2.4, /* [PLACEHOLDER] */
  trainGapMax: 4.6, /* [PLACEHOLDER] */
  wrapPad: 7, /* [PLACEHOLDER] */
  rideLimit: 5.15, /* [PLACEHOLDER] */
  hitPad: 0.38, /* [PLACEHOLDER] */
  logRidePad: 0.12, /* [PLACEHOLDER] */
  dustCount: 16, /* [PLACEHOLDER] */
  splashCount: 24, /* [PLACEHOLDER] */
  shakeMs: 180, /* [PLACEHOLDER] */
  squashTime: 0.12, /* [PLACEHOLDER] */
  kiteTime: 0.85, /* [PLACEHOLDER] */
  densityRamp: 40, /* [PLACEHOLDER] */
  speedRamp: 50 /* [PLACEHOLDER] */
};

const BEST_KEY = 'hopline.best';
const DIRS = {
  forward: { dc: 0, dr: 1 },
  back: { dc: 0, dr: -1 },
  left: { dc: 1, dr: 0 },
  right: { dc: -1, dr: 0 }
};

const stage = document.getElementById('stage');
const canvas = document.getElementById('view');
const hud = document.getElementById('hud');
const statusEl = document.getElementById('status');
const titleEl = document.getElementById('title');
const overEl = document.getElementById('over');
const fallbackEl = document.getElementById('fallback');
const padEl = document.getElementById('pad');
const cueEl = document.getElementById('cue');
const titleBest = document.getElementById('titleBest');
const overTitle = document.getElementById('overTitle');
const overScore = document.getElementById('overScore');
const overBest = document.getElementById('overBest');

const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
let reduceMotion = motionQuery.matches;
if (motionQuery.addEventListener) {
  motionQuery.addEventListener('change', function () { reduceMotion = motionQuery.matches; });
}

function debugEnabled() {
  try {
    return new URLSearchParams(window.location.search).get('debug') === '1';
  } catch (e) {
    return false;
  }
}

function todayKey() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return y + '-' + m + '-' + day;
}

function dailyKey() {
  return 'hopline.daily.' + todayKey();
}

function readNum(key) {
  try {
    const n = parseInt(localStorage.getItem(key) || '0', 10);
    return isFinite(n) && n > 0 ? n : 0;
  } catch (e) {
    return 0;
  }
}

function writeNum(key, value) {
  try { localStorage.setItem(key, String(value)); } catch (e) { /* private mode */ }
}

function hashSeed(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function mulberry32(a) {
  return function () {
    a |= 0;
    a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
function lerp(a, b, t) { return a + (b - a) * t; }

function webglOk() {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl'));
  } catch (e) {
    return false;
  }
}

function showFallback() {
  titleEl.hidden = true;
  overEl.hidden = true;
  padEl.hidden = true;
  cueEl.hidden = true;
  fallbackEl.hidden = false;
  hud.textContent = 'Hopline';
}

if (!webglOk()) {
  showFallback();
} else {
  boot();
}

function boot() {
  let renderer;
  try {
    const probe = canvas.getContext('webgl2', { antialias: true, alpha: false })
      || canvas.getContext('webgl', { antialias: true, alpha: false });
    if (!probe) {
      showFallback();
      return;
    }
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: false,
      powerPreference: 'low-power'
    });
  } catch (e) {
    showFallback();
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, CFG.pixelRatioCap));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.BasicShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x87b7d6);
  scene.fog = new THREE.Fog(0x87b7d6, 18, 34);

  const camera = new THREE.OrthographicCamera(-8, 8, 7, -7, 0.1, 80);
  const hemi = new THREE.HemisphereLight(0xf2f6ff, 0x5a6b3a, 0.95);
  const sun = new THREE.DirectionalLight(0xfff4d6, 1.05);
  sun.position.set(6, 14, -4);
  sun.castShadow = true;
  sun.shadow.mapSize.set(CFG.shadowMapSize, CFG.shadowMapSize);
  sun.shadow.camera.near = 1;
  sun.shadow.camera.far = 40;
  sun.shadow.camera.left = -12;
  sun.shadow.camera.right = 12;
  sun.shadow.camera.top = 12;
  sun.shadow.camera.bottom = -12;
  scene.add(hemi);
  scene.add(sun);
  scene.add(sun.target);

  const geo = {
    box: new THREE.BoxGeometry(1, 1, 1),
    plane: new THREE.PlaneGeometry(1, 1),
    cyl: new THREE.CylinderGeometry(0.5, 0.5, 1, 7),
    cone: new THREE.ConeGeometry(0.5, 1, 6),
    ico: new THREE.IcosahedronGeometry(0.5, 0),
    sph: new THREE.SphereGeometry(0.5, 6, 5),
    blob: new THREE.CircleGeometry(0.42, 10)
  };
  geo.plane.rotateX(-Math.PI / 2);

  function mat(color, extras) {
    return new THREE.MeshLambertMaterial(Object.assign({
      color: color,
      flatShading: true
    }, extras || {}));
  }

  const mats = {
    grassA: mat(0x6fbf4a),
    grassB: mat(0x5eae3e),
    dirt: mat(0x8a6a3b),
    road: mat(0x3d4450),
    dash: mat(0xe8d48a),
    water: mat(0x2f7fb8),
    waterDeep: mat(0x246894),
    railBed: mat(0x6b6258),
    rail: mat(0xb0b7c0),
    wood: mat(0x8b5a2b),
    bark: mat(0x6a4324),
    leaf: mat(0x2f7a38),
    leaf2: mat(0x3d9144),
    rock: mat(0x7d848c),
    pip: mat(0x2bb3a8),
    pipBelly: mat(0xf3e2b8),
    pipEye: mat(0x1a1f27),
    crest: mat(0xd4652f),
    kite: mat(0x8a3b32),
    kiteWing: mat(0x5c2a28),
    lampOff: mat(0x4a4038),
    lampOn: mat(0xffcc4a),
    shadow: new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.22, depthWrite: false }),
    warn: new THREE.MeshBasicMaterial({ color: 0x140e0a, transparent: true, opacity: 0.42, depthWrite: false }),
    dust: mat(0xd9c7a2),
    splash: mat(0xb9e3ff),
    car: [mat(0xd4533e), mat(0xe0a13a), mat(0x3d7ec9), mat(0x6b4ea0), mat(0x3f9a6a)],
    train: mat(0x4c5564),
    trainNose: mat(0xc4493a)
  };

  function mesh(geometry, material, sx, sy, sz) {
    const m = new THREE.Mesh(geometry, material);
    if (sx != null) m.scale.set(sx, sy, sz);
    m.castShadow = true;
    m.receiveShadow = true;
    return m;
  }

  const pip = new THREE.Group();
  const pipBody = mesh(geo.ico, mats.pip, 0.72, 0.62, 0.78);
  pipBody.position.y = 0.38;
  const pipBelly = mesh(geo.sph, mats.pipBelly, 0.42, 0.32, 0.28);
  pipBelly.position.set(0, 0.3, 0.22);
  const eyeL = mesh(geo.sph, mats.pipEye, 0.12, 0.14, 0.1);
  eyeL.position.set(-0.14, 0.5, 0.28);
  const eyeR = mesh(geo.sph, mats.pipEye, 0.12, 0.14, 0.1);
  eyeR.position.set(0.14, 0.5, 0.28);
  const crest = mesh(geo.cone, mats.crest, 0.28, 0.38, 0.18);
  crest.position.set(0, 0.78, -0.04);
  const footL = mesh(geo.box, mats.pip, 0.16, 0.1, 0.22);
  footL.position.set(-0.16, 0.06, 0.08);
  const footR = mesh(geo.box, mats.pip, 0.16, 0.1, 0.22);
  footR.position.set(0.16, 0.06, 0.08);
  pip.add(pipBody, pipBelly, eyeL, eyeR, crest, footL, footR);
  scene.add(pip);

  const blob = new THREE.Mesh(geo.blob, mats.shadow);
  blob.rotation.x = -Math.PI / 2;
  blob.position.y = 0.02;
  blob.castShadow = false;
  scene.add(blob);

  const warnShadow = new THREE.Mesh(geo.blob, mats.warn);
  warnShadow.rotation.x = -Math.PI / 2;
  warnShadow.position.y = 0.035;
  warnShadow.castShadow = false;
  warnShadow.visible = false;
  scene.add(warnShadow);

  const kite = new THREE.Group();
  const kiteBody = mesh(geo.cone, mats.kite, 0.28, 0.7, 0.28);
  kiteBody.rotation.x = Math.PI / 2;
  const wingL = mesh(geo.box, mats.kiteWing, 0.7, 0.06, 0.28);
  wingL.position.set(-0.4, 0.04, 0);
  const wingR = mesh(geo.box, mats.kiteWing, 0.7, 0.06, 0.28);
  wingR.position.set(0.4, 0.04, 0);
  kite.add(kiteBody, wingL, wingR);
  kite.visible = false;
  scene.add(kite);

  const dustPool = [];
  const splashPool = [];
  for (let i = 0; i < CFG.dustCount; i++) {
    const p = mesh(geo.box, mats.dust, 0.12, 0.12, 0.12);
    p.visible = false;
    p.castShadow = false;
    scene.add(p);
    dustPool.push({ mesh: p, life: 0, vx: 0, vy: 0, vz: 0 });
  }
  for (let i = 0; i < CFG.splashCount; i++) {
    const p = mesh(geo.box, mats.splash, 0.1, 0.1, 0.1);
    p.visible = false;
    p.castShadow = false;
    scene.add(p);
    splashPool.push({ mesh: p, life: 0, vx: 0, vy: 0, vz: 0 });
  }

  const lanePool = [];
  const lanes = new Map();
  let seed = 1;
  let mode = 'endless';
  let running = false;
  let dead = false;
  let paused = false;
  let deathCause = '';
  let score = 0;
  let furthest = 0;
  let idleT = 0;
  let hopT = 0;
  let hopping = false;
  let hopFrom = { x: 0, z: 0 };
  let hopTo = { x: 0, z: 0, c: 0, r: 0 };
  let queued = null;
  let playerC = 0;
  let playerR = 0;
  let playerX = 0;
  let playerZ = 0;
  let riding = null;
  let squashT = 0;
  let shakeT = 0;
  let kiteT = 0;
  let firstHop = true;
  let lastTs = 0;
  let rawDt = 0;
  let raf = 0;
  let camX = 0;
  let camZ = 0;
  let viewHalfW = CFG.orthoHalfH;
  const ptr = { id: null, x: 0, y: 0, t: 0 };

  function laneCount() {
    return CFG.laneWindowBehind + CFG.laneWindowAhead + 1;
  }

  function makeLaneView() {
    const group = new THREE.Group();
    const ground = mesh(geo.plane, mats.grassA, 16, 1, 1);
    ground.receiveShadow = true;
    ground.castShadow = false;
    group.add(ground);
    const extras = new THREE.Group();
    group.add(extras);
    const movers = new THREE.Group();
    group.add(movers);
    scene.add(group);
    return { group: group, ground: ground, extras: extras, movers: movers, row: -999, data: null };
  }

  for (let i = 0; i < laneCount(); i++) lanePool.push(makeLaneView());

  function recycleChildren(group, keep) {
    while (group.children.length > keep) {
      const child = group.children[group.children.length - 1];
      group.remove(child);
    }
  }

  function takeMesh(group, index, geometry, material) {
    let m = group.children[index];
    if (!m) {
      m = mesh(geometry, material);
      group.add(m);
    } else {
      m.geometry = geometry;
      m.material = material;
      m.visible = true;
    }
    return m;
  }

  function difficulty(row) {
    return clamp(row / CFG.densityRamp, 0, 1);
  }

  function speedMul(row) {
    return 1 + clamp(row / CFG.speedRamp, 0, 1) * 0.7;
  }

  function laneRand(row) {
    return mulberry32((seed ^ Math.imul(row + 1, 0x9e3779b9)) >>> 0);
  }

  function laneTypeAt(row) {
    if (row < CFG.startSafeRows) return 'grass';
    const rand = laneRand(row);
    const d = difficulty(row);
    const roll = rand();
    let type = 'grass';
    if (roll < 0.28 + d * 0.08) type = 'road';
    else if (roll < 0.5 + d * 0.1) type = 'river';
    else if (roll < 0.62 + d * 0.1) type = 'rail';
    if (row > 0 && type !== 'grass' && laneTypeAt(row - 1) === type && rand() < 0.55) type = 'grass';
    return type;
  }

  function ensureLane(row) {
    if (lanes.has(row)) return lanes.get(row);
    const rand = laneRand(row);
    rand();
    rand();
    const d = difficulty(row);
    const type = laneTypeAt(row);
    const lane = {
      row: row,
      type: type,
      dir: rand() < 0.5 ? 1 : -1,
      speed: 0,
      blockers: [],
      movers: [],
      warn: 0,
      trainT: 1.5 + rand() * 2,
      trainX: 0,
      trainOn: false,
      lamp: 0
    };
    if (type === 'grass' && row >= CFG.startSafeRows) {
      const n = 1 + Math.floor(rand() * (2 + d * 2));
      const used = {};
      used[0] = row < CFG.startSafeRows + 1;
      for (let i = 0; i < n; i++) {
        const c = CFG.colsMin + Math.floor(rand() * (CFG.colsMax - CFG.colsMin + 1));
        if (used[c]) continue;
        used[c] = true;
        lane.blockers.push({ c: c, kind: rand() < 0.55 ? 'tree' : 'rock' });
      }
      let open = 0;
      for (let c = CFG.colsMin; c <= CFG.colsMax; c++) if (!used[c]) open++;
      if (open === 0) lane.blockers.pop();
    }
    if (type === 'road') {
      lane.speed = (CFG.carSpeedMin + rand() * (CFG.carSpeedMax - CFG.carSpeedMin)) * speedMul(row);
      const cars = 2 + Math.floor(rand() * (1 + d * 2));
      for (let i = 0; i < cars; i++) {
        lane.movers.push({
          x: -CFG.wrapPad + (i + rand()) * ((CFG.wrapPad * 2) / cars),
          w: 1.15 + rand() * 0.45,
          kind: 'car',
          color: Math.floor(rand() * mats.car.length)
        });
      }
    }
    if (type === 'river') {
      lane.speed = (CFG.logSpeedMin + rand() * (CFG.logSpeedMax - CFG.logSpeedMin)) * speedMul(row);
      const logs = 3 + Math.floor(rand() * 2);
      for (let i = 0; i < logs; i++) {
        lane.movers.push({
          x: -CFG.wrapPad + (i + 0.2) * ((CFG.wrapPad * 2) / logs),
          w: 1.7 + rand() * 1.1,
          kind: 'log'
        });
      }
    }
    if (type === 'rail') {
      lane.speed = CFG.trainSpeed * speedMul(row);
      lane.trainT = CFG.trainGapMin + rand() * (CFG.trainGapMax - CFG.trainGapMin);
    }
    lanes.set(row, lane);
    return lane;
  }

  function blocked(row, col) {
    if (col < CFG.colsMin || col > CFG.colsMax) return true;
    if (row < 0) return true;
    const lane = ensureLane(row);
    if (lane.type !== 'grass') return false;
    for (let i = 0; i < lane.blockers.length; i++) {
      if (lane.blockers[i].c === col) return true;
    }
    return false;
  }

  function paintLane(view, lane) {
    view.row = lane.row;
    view.data = lane;
    view.group.position.set(0, 0, lane.row);
    view.group.visible = true;
    const g = view.ground;
    if (lane.type === 'grass') g.material = lane.row % 2 ? mats.grassA : mats.grassB;
    else if (lane.type === 'road') g.material = mats.road;
    else if (lane.type === 'river') g.material = lane.row % 2 ? mats.water : mats.waterDeep;
    else g.material = mats.railBed;
    g.scale.set(16, 1, 1);
    g.position.set(0, 0, 0);

    let ei = 0;
    if (lane.type === 'road') {
      for (let x = -6; x <= 6; x += 2) {
        const dash = takeMesh(view.extras, ei++, geo.box, mats.dash);
        dash.scale.set(0.7, 0.03, 0.08);
        dash.position.set(x, 0.03, 0);
        dash.castShadow = false;
      }
    }
    if (lane.type === 'rail') {
      const r1 = takeMesh(view.extras, ei++, geo.box, mats.rail);
      r1.scale.set(16, 0.06, 0.08);
      r1.position.set(0, 0.05, -0.22);
      const r2 = takeMesh(view.extras, ei++, geo.box, mats.rail);
      r2.scale.set(16, 0.06, 0.08);
      r2.position.set(0, 0.05, 0.22);
      const post = takeMesh(view.extras, ei++, geo.box, mats.bark);
      post.scale.set(0.12, 0.9, 0.12);
      post.position.set(5.4, 0.45, 0.38);
      const lamp = takeMesh(view.extras, ei++, geo.sph, lane.lamp > 0 ? mats.lampOn : mats.lampOff);
      lamp.scale.set(0.22, 0.22, 0.22);
      lamp.position.set(5.4, 0.95, 0.38);
      lamp.castShadow = false;
    }
    if (lane.type === 'grass') {
      for (let i = 0; i < lane.blockers.length; i++) {
        const b = lane.blockers[i];
        if (b.kind === 'tree') {
          const trunk = takeMesh(view.extras, ei++, geo.cyl, mats.bark);
          trunk.scale.set(0.28, 0.55, 0.28);
          trunk.position.set(b.c, 0.28, 0);
          const top = takeMesh(view.extras, ei++, geo.cone, lane.row % 2 ? mats.leaf : mats.leaf2);
          top.scale.set(0.85, 1.05, 0.85);
          top.position.set(b.c, 0.95, 0);
        } else {
          const rock = takeMesh(view.extras, ei++, geo.ico, mats.rock);
          rock.scale.set(0.7, 0.45, 0.62);
          rock.position.set(b.c, 0.22, 0.05);
        }
      }
    }
    recycleChildren(view.extras, ei);

    let mi = 0;
    if (lane.type === 'road' || lane.type === 'river') {
      for (let i = 0; i < lane.movers.length; i++) {
        const mv = lane.movers[i];
        if (mv.kind === 'car') {
          const body = takeMesh(view.movers, mi++, geo.box, mats.car[mv.color]);
          body.scale.set(mv.w, 0.42, 0.7);
          body.position.set(mv.x, 0.28, 0);
          const cab = takeMesh(view.movers, mi++, geo.box, mats.car[mv.color]);
          cab.scale.set(mv.w * 0.45, 0.28, 0.62);
          cab.position.set(mv.x - lane.dir * mv.w * 0.12, 0.58, 0);
        } else {
          const log = takeMesh(view.movers, mi++, geo.cyl, mats.wood);
          log.rotation.z = Math.PI / 2;
          log.scale.set(0.42, mv.w, 0.42);
          log.position.set(mv.x, 0.16, 0);
        }
      }
    }
    if (lane.type === 'rail' && lane.trainOn) {
      const nose = takeMesh(view.movers, mi++, geo.box, mats.trainNose);
      nose.scale.set(1.1, 0.7, 0.78);
      nose.position.set(lane.trainX, 0.42, 0);
      for (let k = 1; k <= 4; k++) {
        const car = takeMesh(view.movers, mi++, geo.box, mats.train);
        car.scale.set(1.15, 0.62, 0.74);
        car.position.set(lane.trainX - lane.dir * k * 1.25, 0.38, 0);
      }
    }
    recycleChildren(view.movers, mi);
  }

  function syncViews() {
    const minR = Math.max(0, playerR - CFG.laneWindowBehind);
    const maxR = playerR + CFG.laneWindowAhead;
    for (let r = minR; r <= maxR; r++) ensureLane(r);
    let i = 0;
    for (let r = minR; r <= maxR; r++, i++) {
      paintLane(lanePool[i], lanes.get(r));
    }
    for (; i < lanePool.length; i++) lanePool[i].group.visible = false;
  }

  function burst(pool, x, y, z, n, up) {
    let spawned = 0;
    for (let i = 0; i < pool.length && spawned < n; i++) {
      const p = pool[i];
      if (p.life > 0) continue;
      p.life = 0.35 + (i % 5) * 0.03;
      p.vx = ((i % 7) - 3) * 0.55;
      p.vy = up + (i % 4) * 0.25;
      p.vz = ((i % 5) - 2) * 0.45;
      p.mesh.position.set(x, y, z);
      p.mesh.visible = true;
      spawned++;
    }
  }

  function stepParticles(pool, dt) {
    for (let i = 0; i < pool.length; i++) {
      const p = pool[i];
      if (p.life <= 0) continue;
      p.life -= dt;
      p.vy -= 4.5 * dt;
      p.mesh.position.x += p.vx * dt;
      p.mesh.position.y += p.vy * dt;
      p.mesh.position.z += p.vz * dt;
      if (p.life <= 0 || p.mesh.position.y < 0) {
        p.life = 0;
        p.mesh.visible = false;
      }
    }
  }

  function persistBest() {
    const best = readNum(BEST_KEY);
    if (score > best) writeNum(BEST_KEY, score);
    if (mode === 'daily') {
      const dBest = readNum(dailyKey());
      if (score > dBest) writeNum(dailyKey(), score);
    }
  }

  function paintHud() {
    const best = readNum(BEST_KEY);
    hud.textContent = 'Distance ' + score + ' · Best ' + best;
    titleBest.textContent = 'Best ' + best + (readNum(dailyKey()) ? ' · Daily ' + readNum(dailyKey()) : '');
  }

  function setStatus(text) {
    statusEl.textContent = text;
  }

  function showCue(on) {
    cueEl.hidden = !on;
  }

  function startRun(nextMode) {
    mode = nextMode === 'daily' ? 'daily' : 'endless';
    seed = mode === 'daily' ? hashSeed('hopline.daily.' + todayKey()) : ((Math.random() * 0xffffffff) >>> 0);
    lanes.clear();
    running = true;
    dead = false;
    paused = document.hidden;
    deathCause = '';
    score = 0;
    furthest = 0;
    idleT = 0;
    hopT = 0;
    hopping = false;
    queued = null;
    playerC = 0;
    playerR = 0;
    playerX = 0;
    playerZ = 0;
    riding = null;
    squashT = 0;
    shakeT = 0;
    kiteT = 0;
    firstHop = true;
    kite.visible = false;
    warnShadow.visible = false;
    pip.visible = true;
    titleEl.hidden = true;
    overEl.hidden = true;
    fallbackEl.hidden = true;
    padEl.hidden = false;
    showCue(true);
    camX = 0;
    camZ = 0;
    for (let r = 0; r <= CFG.laneWindowAhead; r++) ensureLane(r);
    syncViews();
    paintHud();
    setStatus(mode === 'daily' ? 'Daily course' : 'Endless run');
    canvas.focus();
  }

  function endRun(cause) {
    if (dead) return;
    dead = true;
    running = false;
    deathCause = cause;
    persistBest();
    riding = null;
    hopping = false;
    queued = null;
    padEl.hidden = true;
    showCue(false);
    warnShadow.visible = false;
    overEl.hidden = false;
    const titles = {
      car: 'Hit by a cart',
      water: 'Into the river',
      train: 'Caught by the rail',
      offscreen: 'Carried off the trail',
      idle: 'The kite took you',
      swoop: 'The kite took you'
    };
    overTitle.textContent = titles[cause] || 'Run over';
    overScore.textContent = 'Distance ' + score;
    const best = readNum(BEST_KEY);
    const dailyBest = readNum(dailyKey());
    overBest.textContent = 'Best ' + best + ' · Daily ' + dailyBest;
    paintHud();
    setStatus(overTitle.textContent + '. Distance ' + score);
    if (!reduceMotion) {
      shakeT = CFG.shakeMs / 1000;
      stage.classList.add('shake');
    }
    if (cause === 'water') burst(splashPool, playerX, 0.2, playerZ, 14, 1.6);
  }

  function findLog(lane, x) {
    for (let i = 0; i < lane.movers.length; i++) {
      const mv = lane.movers[i];
      if (Math.abs(x - mv.x) <= mv.w * 0.5 + CFG.logRidePad) return mv;
    }
    return null;
  }

  function hitMover(lane, x, pad) {
    for (let i = 0; i < lane.movers.length; i++) {
      const mv = lane.movers[i];
      if (Math.abs(x - mv.x) <= mv.w * 0.5 + pad) return true;
    }
    return false;
  }

  function landCheck() {
    const lane = ensureLane(playerR);
    riding = null;
    if (lane.type === 'road' && hitMover(lane, playerX, CFG.hitPad)) {
      endRun('car');
      return;
    }
    if (lane.type === 'rail' && lane.trainOn && Math.abs(playerX - lane.trainX) < 3.4) {
      endRun('train');
      return;
    }
    if (lane.type === 'river') {
      const log = findLog(lane, playerX);
      if (!log) {
        endRun('water');
        return;
      }
      riding = log;
    }
    if (playerR > furthest) {
      furthest = playerR;
      score = furthest;
      idleT = 0;
      warnShadow.visible = false;
      persistBest();
      paintHud();
    }
  }

  function tryHop(dirName) {
    if (!running || dead || paused) return;
    if (hopping) {
      if (CFG.hopBuffer > 0 && !queued) queued = dirName;
      return;
    }
    const dir = DIRS[dirName];
    if (!dir) return;
    const nc = playerC + dir.dc;
    const nr = playerR + dir.dr;
    if (blocked(nr, nc)) return;
    hopping = true;
    hopT = 0;
    hopFrom.x = playerX;
    hopFrom.z = playerZ;
    hopTo.c = nc;
    hopTo.r = nr;
    hopTo.x = nc;
    hopTo.z = nr;
    riding = null;
    playerC = nc;
    playerR = nr;
    if (firstHop) {
      firstHop = false;
      showCue(false);
    }
    const face = dirName === 'left' ? Math.PI / 2 : dirName === 'right' ? -Math.PI / 2 : dirName === 'back' ? Math.PI : 0;
    pip.rotation.y = face;
  }

  function finishHop() {
    hopping = false;
    playerX = hopTo.x;
    playerZ = hopTo.z;
    playerC = hopTo.c;
    playerR = hopTo.r;
    squashT = reduceMotion ? 0 : CFG.squashTime;
    burst(dustPool, playerX, 0.08, playerZ, 6, 0.8);
    landCheck();
    syncViews();
    if (!dead && queued) {
      const next = queued;
      queued = null;
      tryHop(next);
    }
  }

  function updateMovers(dt) {
    const minR = Math.max(0, playerR - CFG.laneWindowBehind);
    const maxR = playerR + CFG.laneWindowAhead;
    for (let r = minR; r <= maxR; r++) {
      const lane = ensureLane(r);
      if (lane.type === 'road' || lane.type === 'river') {
        for (let i = 0; i < lane.movers.length; i++) {
          const mv = lane.movers[i];
          mv.x += lane.dir * lane.speed * dt;
          if (mv.x > CFG.wrapPad) mv.x -= CFG.wrapPad * 2;
          if (mv.x < -CFG.wrapPad) mv.x += CFG.wrapPad * 2;
        }
      }
      if (lane.type === 'rail') {
        if (!lane.trainOn) {
          lane.trainT -= dt;
          if (lane.trainT <= CFG.trainWarn) lane.lamp = 1;
          if (lane.trainT <= 0) {
            lane.trainOn = true;
            lane.trainX = -lane.dir * (CFG.wrapPad + 3);
            lane.lamp = 1;
          }
        } else {
          lane.trainX += lane.dir * lane.speed * dt;
          if ((lane.dir > 0 && lane.trainX > CFG.wrapPad + 6) || (lane.dir < 0 && lane.trainX < -CFG.wrapPad - 6)) {
            lane.trainOn = false;
            lane.lamp = 0;
            lane.trainT = CFG.trainGapMin + (lane.row % 5) * 0.3;
          }
        }
      }
    }
  }

  function liveHazards() {
    if (dead || hopping) return;
    const lane = ensureLane(playerR);
    if (lane.type === 'road' && hitMover(lane, playerX, CFG.hitPad)) endRun('car');
    if (lane.type === 'rail' && lane.trainOn && Math.abs(playerX - lane.trainX) < 3.4) endRun('train');
    if (lane.type === 'river') {
      const log = findLog(lane, playerX);
      if (!log) endRun('water');
      else riding = log;
    }
  }

  function updatePlayer(dt) {
    if (dead) {
      if (kiteT > 0) {
        kiteT -= dt;
        const t = 1 - Math.max(0, kiteT) / CFG.kiteTime;
        kite.visible = true;
        kite.position.set(lerp(playerX + 4, playerX, t), lerp(6, 0.7, t), lerp(playerZ - 3, playerZ, t));
        kite.rotation.y = -0.6;
        if (t > 0.72) pip.visible = false;
      }
      return;
    }
    if (!running) return;
    idleT += rawDt;
    updateIdleWarn();
    if (idleT >= CFG.idleSeconds) {
      kiteT = CFG.kiteTime;
      kite.visible = true;
      warnShadow.visible = false;
      endRun('idle');
      return;
    }
    if (hopping) {
      hopT += dt;
      const t = clamp(hopT / CFG.hopDuration, 0, 1);
      playerX = lerp(hopFrom.x, hopTo.x, t);
      playerZ = lerp(hopFrom.z, hopTo.z, t);
      const arc = Math.sin(t * Math.PI) * CFG.hopHeight;
      pip.position.set(playerX, arc, playerZ);
      if (!reduceMotion) {
        const stretch = 1 + Math.sin(t * Math.PI) * 0.18;
        pip.scale.set(1 / stretch, stretch, 1 / stretch);
      }
      if (t >= 1) {
        pip.scale.set(1, 1, 1);
        pip.position.set(hopTo.x, 0, hopTo.z);
        finishHop();
      }
    } else {
      if (riding) {
        const lane = ensureLane(playerR);
        playerX += lane.dir * lane.speed * dt;
        playerC = Math.round(playerX);
        if (Math.abs(playerX) > CFG.rideLimit) {
          endRun('offscreen');
          return;
        }
      }
      pip.position.set(playerX, 0, playerZ);
      if (squashT > 0 && !reduceMotion) {
        squashT -= dt;
        const k = clamp(squashT / CFG.squashTime, 0, 1);
        pip.scale.set(1 + 0.16 * k, 1 - 0.18 * k, 1 + 0.16 * k);
      } else {
        pip.scale.set(1, 1, 1);
      }
    }
    blob.position.set(playerX, 0.02, playerZ);
    liveHazards();
  }

  function updateIdleWarn() {
    const warnStart = CFG.idleSeconds - CFG.idleWarn;
    if (!running || dead || idleT < warnStart) {
      warnShadow.visible = false;
      return;
    }
    const t = clamp((idleT - warnStart) / CFG.idleWarn, 0, 1);
    warnShadow.visible = true;
    if (reduceMotion) {
      warnShadow.position.set(playerX, 0.035, playerZ);
      warnShadow.scale.set(2.1, 2.1, 1);
      mats.warn.opacity = 0.62;
      return;
    }
    const ang = idleT * 5.2;
    const radius = 0.5 + t * 0.35;
    warnShadow.position.set(playerX + Math.cos(ang) * radius, 0.035, playerZ + Math.sin(ang) * radius);
    const s = 1.15 + t * 1.35;
    warnShadow.scale.set(s, s, 1);
    mats.warn.opacity = 0.34 + t * 0.4;
  }

  function cameraTargetX() {
    /* Keep the board centered while the hopper fits; pan only enough to keep an edge column on screen. */
    const margin = 0.58;
    const maxOffset = Math.max(0.35, viewHalfW - margin);
    if (playerX > maxOffset) return playerX - maxOffset;
    if (playerX < -maxOffset) return playerX + maxOffset;
    return 0;
  }

  function updateCamera(dt) {
    const follow = 1 - Math.exp(-CFG.camFollow * dt);
    camX = lerp(camX, cameraTargetX(), follow);
    camZ = lerp(camZ, playerZ, follow);
    camera.position.set(camX, CFG.camHeight, camZ - CFG.camBack);
    camera.lookAt(camX, 0.2, camZ + CFG.camLookAhead);
    sun.target.position.set(playerX, 0, playerZ);
    sun.position.set(playerX + 6, 14, playerZ - 4);
  }

  function resize() {
    const w = Math.max(1, stage.clientWidth);
    const h = Math.max(1, stage.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, CFG.pixelRatioCap));
    renderer.setSize(w, h, false);
    const aspect = w / h;
    const halfH = CFG.orthoHalfH;
    const halfW = halfH * aspect;
    viewHalfW = halfW;
    camera.left = -halfW;
    camera.right = halfW;
    camera.top = halfH;
    camera.bottom = -halfH;
    camera.updateProjectionMatrix();
  }

  const ro = new ResizeObserver(function () { resize(); });
  ro.observe(stage);
  resize();

  function frame(ts) {
    raf = 0;
    if (paused || document.hidden) return;
    if (!lastTs) lastTs = ts;
    rawDt = (ts - lastTs) / 1000;
    lastTs = ts;
    let dt = rawDt;
    if (dt > CFG.maxDelta) dt = CFG.maxDelta;
    if (rawDt > 1) rawDt = 1;
    if (shakeT > 0) {
      shakeT -= dt;
      if (shakeT <= 0) stage.classList.remove('shake');
    }
    if (running || dead) {
      if (running) updateMovers(dt);
      updatePlayer(dt);
      stepParticles(dustPool, dt);
      stepParticles(splashPool, dt);
      updateCamera(dt);
      if (running) syncViews();
    } else {
      pip.position.set(0, 0, 0);
      blob.position.set(0, 0.02, 0);
      updateCamera(dt);
    }
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  }

  function startLoop() {
    if (raf || paused || document.hidden) return;
    lastTs = 0;
    raf = requestAnimationFrame(frame);
  }

  function stopLoop() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    lastTs = 0;
  }

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      paused = true;
      stopLoop();
    } else {
      paused = false;
      startLoop();
    }
  });

  function onKey(event) {
    const k = event.key;
    let dir = null;
    if (k === 'ArrowUp' || k === 'w' || k === 'W') dir = 'forward';
    else if (k === 'ArrowDown' || k === 's' || k === 'S') dir = 'back';
    else if (k === 'ArrowLeft' || k === 'a' || k === 'A') dir = 'left';
    else if (k === 'ArrowRight' || k === 'd' || k === 'D') dir = 'right';
    if (!dir) return;
    event.preventDefault();
    tryHop(dir);
  }
  window.addEventListener('keydown', onKey);

  padEl.addEventListener('click', function (event) {
    const btn = event.target.closest('button[data-hop]');
    if (!btn) return;
    tryHop(btn.getAttribute('data-hop'));
  });

  function pointerDown(event) {
    if (event.target.closest('button, a, .overlay')) return;
    ptr.id = event.pointerId;
    ptr.x = event.clientX;
    ptr.y = event.clientY;
    ptr.t = performance.now();
  }
  function pointerUp(event) {
    if (ptr.id !== event.pointerId) return;
    const dx = event.clientX - ptr.x;
    const dy = event.clientY - ptr.y;
    const adx = Math.abs(dx);
    const ady = Math.abs(dy);
    const dt = performance.now() - ptr.t;
    ptr.id = null;
    if (!running || dead) return;
    if (adx < CFG.tapMaxPx && ady < CFG.tapMaxPx && dt <= CFG.tapMaxMs) {
      tryHop('forward');
      return;
    }
    if (Math.max(adx, ady) < CFG.swipeMinPx) return;
    if (adx > ady) tryHop(dx > 0 ? 'right' : 'left');
    else tryHop(dy > 0 ? 'back' : 'forward');
  }
  stage.addEventListener('pointerdown', pointerDown);
  stage.addEventListener('pointerup', pointerUp);
  stage.addEventListener('pointercancel', function () { ptr.id = null; });

  document.getElementById('endless').addEventListener('click', function () { startRun('endless'); });
  document.getElementById('daily').addEventListener('click', function () { startRun('daily'); });
  document.getElementById('retry').addEventListener('click', function () { startRun(mode); });
  document.getElementById('overDaily').addEventListener('click', function () { startRun('daily'); });

  for (let r = 0; r <= CFG.laneWindowAhead; r++) ensureLane(r);
  syncViews();
  paintHud();
  pip.position.set(0, 0, 0);
  updateCamera(1);
  renderer.render(scene, camera);
  startLoop();

  function snapshotLane(lane) {
    return {
      row: lane.row,
      type: lane.type,
      dir: lane.dir,
      speed: lane.speed,
      blockers: lane.blockers.map(function (b) { return b.c; }),
      movers: lane.movers.map(function (m) { return { x: m.x, w: m.w, kind: m.kind }; }),
      trainOn: lane.trainOn,
      trainX: lane.trainX,
      lamp: lane.lamp,
      trainT: lane.trainT
    };
  }

  if (debugEnabled()) window.hopline = {
    cfg: CFG,
    start: startRun,
    hop: tryHop,
    getState: function () {
      const ahead = [];
      for (let r = playerR; r <= playerR + 6; r++) ahead.push(snapshotLane(ensureLane(r)));
      return {
        running: running,
        dead: dead,
        paused: paused || document.hidden,
        deathCause: deathCause,
        row: playerR,
        col: playerC,
        x: playerX,
        z: playerZ,
        score: score,
        best: readNum(BEST_KEY),
        dailyBest: readNum(dailyKey()),
        mode: mode,
        idle: idleT,
        idleWarn: warnShadow.visible,
        hopping: hopping,
        riding: !!riding,
        firstHop: firstHop,
        seed: seed,
        lanes: ahead
      };
    }
  };
}
