/* Cinderlatch in three dimensions. Puzzle rules stay in escape.js. */
import * as THREE from '/vendor/three/r170/three.module.min.js?v=1';

const TUNE = {
  hintGlowMs: 8000,
  camLerp: 7.2,
  lookSens: 0.0052,
  pitchMin: -0.72,
  pitchMax: 0.62,
  sparkCount: 24,
  sparkLife: 0.42,
  pulseLife: 0.38,
  dialStep: Math.PI / 5,
  drawerSlide: 0.28,
  tapSlop: 10,
  shadowSize: 512,
  maxDt: 0.05
};

const LOOK = { x: 0, y: 1.52, z: 0 };

function game() { return window.CINDERLATCH; }
function reduced() {
  const g = game();
  if (g && g.reduced) return g.reduced();
  return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}
function webglOk() {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl'));
  } catch (e) {
    return false;
  }
}

const canvas = document.getElementById('room3d');
const art = document.getElementById('roomArt');
const fadeEl = document.getElementById('latchFade');
const backBtn = document.getElementById('backBtn');
const stage = document.getElementById('playCrt');

if (!canvas || !webglOk()) {
  document.body.classList.add('latch-2d');
} else {
  boot3d();
}

function boot3d() {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: false,
      alpha: false,
      powerPreference: 'low-power'
    });
  } catch (e) {
    document.body.classList.add('latch-2d');
    return;
  }
  if (!renderer.getContext()) {
    document.body.classList.add('latch-2d');
    return;
  }

  document.body.classList.add('latch-3d');
  canvas.hidden = false;
  if (art) art.hidden = true;

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.BasicShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.28;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x100c09);
  scene.fog = new THREE.Fog(0x1a120c, 9, 18);

  const camera = new THREE.PerspectiveCamera(62, 1, 0.08, 24);
  camera.position.set(LOOK.x, LOOK.y, LOOK.z);

  const geo = {
    box: new THREE.BoxGeometry(1, 1, 1),
    cyl: new THREE.CylinderGeometry(0.5, 0.5, 1, 12),
    sph: new THREE.SphereGeometry(0.5, 10, 8),
    cone: new THREE.ConeGeometry(0.5, 1, 8),
    plane: new THREE.PlaneGeometry(1, 1)
  };

  const mats = {};
  function mat(name, color, extras) {
    if (mats[name]) return mats[name];
    const m = new THREE.MeshStandardMaterial(Object.assign({
      color,
      roughness: 0.78,
      metalness: 0.08
    }, extras || {}));
    mats[name] = m;
    return m;
  }
  mat('wall', 0x3a2c22);
  mat('wall2', 0x2c221c);
  mat('floor', 0x1c1612, { roughness: 0.9 });
  mat('ceil', 0x241c16);
  mat('wood', 0x5a3c28);
  mat('woodDark', 0x2e2018);
  mat('brass', 0xc4924a, { metalness: 0.72, roughness: 0.32 });
  mat('iron', 0x4a4640, { metalness: 0.45, roughness: 0.5 });
  mat('cloth', 0x4a2c22);
  mat('cloth2', 0x6b4030);
  mat('paper', 0xe6dcc8, { roughness: 0.95 });
  mat('glass', 0x8eb4cc, { roughness: 0.2, metalness: 0.1, transparent: true, opacity: 0.45 });
  mat('ember', 0xe25822, { emissive: 0xe25822, emissiveIntensity: 0.8 });
  mat('ash', 0x2a241e);
  mat('cavity', 0x0b0908, { roughness: 1 });
  mat('canvas', 0x1a1420);
  mat('frame', 0x8a7048, { metalness: 0.3, roughness: 0.45 });
  mat('safe', 0x2a2c2a, { metalness: 0.5, roughness: 0.4 });
  mat('leaf', 0x1d4e3a);
  mat('bookR', 0x6e2430);
  mat('bookG', 0x1d4e3a);
  mat('bookY', 0x8a6428);
  mat('bookB', 0x243048);
  mat('glow', 0xf0c36a, { emissive: 0xf0c36a, emissiveIntensity: 0.15 });
  mat('hit', 0xffffff, { transparent: true, opacity: 0, depthWrite: false });

  const digitTex = [];
  function digitTexture(n) {
    if (digitTex[n]) return digitTex[n];
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#2a1c10';
    ctx.fillRect(0, 0, 64, 64);
    ctx.fillStyle = '#f0c36a';
    ctx.font = '42px VT323, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(n), 32, 36);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    digitTex[n] = tex;
    return tex;
  }
  const digitMats = [];
  for (let i = 0; i < 10; i++) {
    digitMats[i] = new THREE.MeshStandardMaterial({
      map: digitTexture(i),
      roughness: 0.45,
      metalness: 0.35
    });
  }

  function add(parent, mesh, x, y, z, sx, sy, sz) {
    mesh.position.set(x, y, z);
    if (sx != null) mesh.scale.set(sx, sy, sz);
    parent.add(mesh);
    return mesh;
  }
  function box(parent, material, x, y, z, sx, sy, sz, cast) {
    const m = new THREE.Mesh(geo.box, material);
    m.castShadow = !!cast;
    m.receiveShadow = true;
    return add(parent, m, x, y, z, sx, sy, sz);
  }
  function cyl(parent, material, x, y, z, sx, sy, sz, cast) {
    const m = new THREE.Mesh(geo.cyl, material);
    m.castShadow = !!cast;
    m.receiveShadow = true;
    return add(parent, m, x, y, z, sx, sy, sz);
  }

  const rooms = {};
  const hotspots = {};
  const pickables = [];
  const glowTargets = [];

  function hitVolume(parent, id, x, y, z, sx, sy, sz) {
    const m = new THREE.Mesh(geo.box, mats.hit);
    m.position.set(x, y, z);
    m.scale.set(sx, sy, sz);
    m.userData.hot = id;
    parent.add(m);
    pickables.push(m);
    return m;
  }
  function part(mesh, hot, kind, extra) {
    mesh.userData.hot = hot;
    mesh.userData.part = kind;
    if (extra) Object.assign(mesh.userData, extra);
    pickables.push(mesh);
    return mesh;
  }

  function makeDial(parent, hot, index, x, y, z, yaw) {
    const group = new THREE.Group();
    group.position.set(x, y, z);
    group.rotation.y = yaw || 0;
    parent.add(group);
    const body = cyl(group, mats.brass, 0, 0, 0, 0.18, 0.08, 0.18, true);
    body.rotation.x = Math.PI / 2;
    const face = new THREE.Mesh(geo.plane, digitMats[0]);
    face.position.set(0, 0, 0.045);
    face.scale.set(0.14, 0.14, 1);
    group.add(face);
    part(body, hot, 'dial', { index, group, face, value: 0, spin: 0 });
    part(face, hot, 'dial', { index, group, face, value: 0, spin: 0, body });
    body.userData.face = face;
    face.userData.body = body;
    return body;
  }
  function plaqueTex(text) {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 64;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#c4924a';
    ctx.fillRect(0, 0, 128, 64);
    ctx.fillStyle = '#1a1008';
    ctx.font = '36px VT323, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, 64, 36);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return new THREE.MeshStandardMaterial({ map: tex, roughness: 0.45, metalness: 0.4 });
  }

  function roomShell(root, wallMat) {
    const floor = box(root, mats.floor, 0, -0.04, 0, 7.2, 0.08, 7.2, false);
    floor.receiveShadow = true;
    for (let i = -3; i <= 3; i++) {
      box(root, mats.woodDark, i * 0.95, 0.005, 0, 0.04, 0.01, 7.1, false);
    }
    box(root, mats.ceil, 0, 3.12, 0, 7.2, 0.08, 7.2, false);
    box(root, wallMat, 0, 1.54, -3.52, 7.2, 3.16, 0.12, false);
    box(root, wallMat, 0, 1.54, 3.52, 7.2, 3.16, 0.12, false);
    box(root, wallMat, -3.52, 1.54, 0, 0.12, 3.16, 7.2, false);
    box(root, wallMat, 3.52, 1.54, 0, 0.12, 3.16, 7.2, false);
  }

  function buildFoyer() {
    const root = new THREE.Group();
    roomShell(root, mats.wall);
    box(root, mats.glass, -1.7, 1.85, -3.44, 1.5, 1.2, 0.04, false);
    box(root, mats.woodDark, -1.7, 1.85, -3.46, 1.62, 1.32, 0.06, false);

    const coat = new THREE.Group();
    coat.position.set(-3.2, 0, -0.7);
    root.add(coat);
    box(coat, mats.wood, 0.12, 1.85, 0, 0.08, 0.7, 0.08, true);
    box(coat, mats.cloth, 0.18, 1.25, 0, 0.22, 1.05, 0.55, true);
    box(coat, mats.cloth2, 0.18, 1.72, 0, 0.24, 0.16, 0.5, false);
    const tag = box(coat, mats.paper, 0.3, 1.55, 0.12, 0.02, 0.1, 0.14, false);
    part(tag, 'coat', 'note');
    hitVolume(root, 'coat', -3.05, 1.3, -0.7, 0.5, 1.5, 0.8);
    glowTargets.push({ id: 'coat', mesh: coat.children[1], puzzle: 'cupboard' });

    const hook = new THREE.Group();
    hook.position.set(-3.2, 0, 0.55);
    root.add(hook);
    box(hook, mats.wood, 0.1, 1.85, 0, 0.08, 0.08, 0.7, true);
    for (let i = 0; i < 4; i++) {
      cyl(hook, mats.brass, 0.16, 1.72, -0.27 + i * 0.18, 0.05, 0.12, 0.05, false);
    }
    box(hook, mats.iron, 0.22, 1.35, 0.27, 0.08, 0.7, 0.08, true);
    hitVolume(root, 'hook', -3.05, 1.55, 0.55, 0.5, 0.9, 0.9);
    glowTargets.push({ id: 'hook', mesh: hook.children[0], puzzle: 'cupboard' });

    box(root, mats.wood, -2.15, 0.42, 1.85, 0.7, 0.08, 0.5, true);
    box(root, mats.woodDark, -2.15, 0.2, 1.85, 0.08, 0.4, 0.08, true);
    const book = box(root, mats.bookR, -2.15, 0.5, 1.85, 0.32, 0.06, 0.24, true);
    part(book, 'book', 'note');
    hitVolume(root, 'book', -2.15, 0.5, 1.85, 0.8, 0.7, 0.6);
    glowTargets.push({ id: 'book', mesh: book, puzzle: 'final' });

    const clock = new THREE.Group();
    clock.position.set(0.15, 2.15, -3.4);
    root.add(clock);
    box(clock, mats.woodDark, 0, 0, 0, 0.62, 0.62, 0.08, true);
    cyl(clock, mats.paper, 0, 0, 0.05, 0.5, 0.04, 0.5, false).rotation.x = Math.PI / 2;
    box(clock, mats.iron, 0, 0.08, 0.08, 0.03, 0.18, 0.02, false);
    box(clock, mats.iron, 0.08, 0, 0.08, 0.16, 0.03, 0.02, false);
    const clockPlate = new THREE.Mesh(geo.plane, plaqueTex('19'));
    clockPlate.position.set(0, -0.42, 0.06);
    clockPlate.scale.set(0.28, 0.12, 1);
    clock.add(clockPlate);
    part(clockPlate, 'clock', 'note');
    hitVolume(root, 'clock', 0.15, 2.15, -3.25, 0.8, 0.8, 0.4);
    glowTargets.push({ id: 'clock', mesh: clock.children[0], puzzle: 'final' });

    const cupboard = new THREE.Group();
    cupboard.position.set(3.18, 0, -0.55);
    root.add(cupboard);
    box(cupboard, mats.wood, 0, 1.05, 0, 0.42, 1.7, 1.05, true);
    const doorL = box(cupboard, mats.woodDark, -0.22, 1.05, -0.24, 0.05, 1.5, 0.48, true);
    const doorR = box(cupboard, mats.woodDark, -0.22, 1.05, 0.24, 0.05, 1.5, 0.48, true);
    const plate = box(cupboard, mats.brass, -0.26, 1.95, 0, 0.04, 0.12, 0.7, false);
    part(plate, 'cupboard', 'note');
    const d0 = makeDial(cupboard, 'cupboard', 0, -0.28, 1.15, -0.22, -Math.PI / 2);
    const d1 = makeDial(cupboard, 'cupboard', 1, -0.28, 1.15, 0, -Math.PI / 2);
    const d2 = makeDial(cupboard, 'cupboard', 2, -0.28, 1.15, 0.22, -Math.PI / 2);
    const tryPlate = box(cupboard, mats.brass, -0.28, 0.82, 0, 0.04, 0.1, 0.28, false);
    part(tryPlate, 'cupboard', 'try');
    const padBtn = box(cupboard, mats.iron, -0.28, 0.62, 0, 0.04, 0.08, 0.22, false);
    part(padBtn, 'cupboard', 'pad');
    hitVolume(root, 'cupboard', 2.95, 1.15, -0.55, 0.7, 1.9, 1.2);
    glowTargets.push({ id: 'cupboard', mesh: doorL, puzzle: 'cupboard' });

    const hearth = new THREE.Group();
    hearth.position.set(3.15, 0, 1.55);
    root.add(hearth);
    box(hearth, mats.iron, 0, 0.85, 0, 0.4, 1.5, 1.15, true);
    box(hearth, mats.cavity, -0.18, 0.7, 0, 0.14, 0.9, 0.82, false);
    const ash = box(hearth, mats.woodDark, -0.12, 0.45, 0, 0.18, 0.2, 0.7, false);
    const fire = box(hearth, mats.ember, -0.12, 0.55, 0, 0.16, 0.28, 0.4, false);
    fire.visible = false;
    const soot = box(hearth, mats.paper, -0.22, 1.15, 0, 0.02, 0.28, 0.5, false);
    soot.visible = false;
    part(ash, 'hearth', 'ash');
    part(soot, 'hearth', 'note');
    hitVolume(root, 'hearth', 2.95, 0.95, 1.55, 0.7, 1.7, 1.3);
    glowTargets.push({ id: 'hearth', mesh: ash, puzzle: 'hearth' });

    const mat = box(root, mats.cloth2, 0.1, 0.03, 2.35, 1.1, 0.04, 0.7, false);
    part(mat, 'mat', 'note');
    hitVolume(root, 'mat', 0.1, 0.2, 2.35, 1.2, 0.4, 0.85);
    glowTargets.push({ id: 'mat', mesh: mat, puzzle: 'cupboard' });

    const door = new THREE.Group();
    door.position.set(2.15, 0, -3.4);
    root.add(door);
    const leaf = box(door, mats.woodDark, 0, 1.2, 0.04, 0.9, 2.3, 0.08, true);
    box(door, mats.brass, -0.32, 1.15, 0.1, 0.06, 0.06, 0.06, false);
    hitVolume(root, 'study-door', 2.15, 1.2, -3.2, 1.05, 2.4, 0.45);
    glowTargets.push({ id: 'study-door', mesh: leaf, puzzle: 'sconces' });

    const sconcePos = {
      star: [-2.3, 2.72, -3.28],
      moon: [-0.75, 2.72, -3.28],
      wave: [0.8, 2.72, -3.28],
      bell: [2.35, 2.72, 3.28]
    };
    const sconceMeshes = {};
    Object.keys(sconcePos).forEach(name => {
      const p = sconcePos[name];
      const g = new THREE.Group();
      g.position.set(p[0], p[1], p[2]);
      root.add(g);
      box(g, mats.woodDark, 0, 0, 0, 0.28, 0.18, 0.12, false);
      const bulb = cyl(g, mats.glow, 0, -0.02, p[2] > 0 ? -0.08 : 0.08, 0.1, 0.1, 0.1, false);
      part(bulb, 'sconce:' + name, 'sconce', { sconce: name });
      hitVolume(root, 'sconce:' + name, p[0], p[1], p[2] + (p[2] > 0 ? -0.15 : 0.15), 0.45, 0.4, 0.4);
      sconceMeshes[name] = bulb;
      glowTargets.push({ id: 'sconce:' + name, mesh: bulb, puzzle: 'sconces' });
    });

    rooms.foyer = {
      root,
      cupboard: { doorL, doorR, dials: [d0, d1, d2] },
      hearth: { ash, fire, soot },
      door: leaf,
      sconces: sconceMeshes
    };
    scene.add(root);
    hotspots.foyer = {
      coat: { pos: [-2.15, 1.4, -0.7], target: [-3.15, 1.4, -0.7] },
      hook: { pos: [-2.15, 1.55, 0.55], target: [-3.15, 1.6, 0.55] },
      mat: { pos: [0.1, 1.15, 1.35], target: [0.1, 0.05, 2.35] },
      clock: { pos: [0.15, 1.9, -2.25], target: [0.15, 2.15, -3.35] },
      book: { pos: [-1.45, 1.15, 1.85], target: [-2.15, 0.5, 1.85] },
      cupboard: { pos: [1.55, 1.22, -0.55], target: [3.05, 1.15, -0.55] },
      hearth: { pos: [1.35, 1.2, 1.55], target: [3.0, 0.85, 1.55] },
      'study-door': { pos: [2.15, 1.35, -2.25], target: [2.15, 1.2, -3.35] },
      'sconce:star': { pos: [-2.3, 2.15, -2.35], target: [-2.3, 2.72, -3.28] },
      'sconce:moon': { pos: [-0.75, 2.15, -2.35], target: [-0.75, 2.72, -3.28] },
      'sconce:wave': { pos: [0.8, 2.15, -2.35], target: [0.8, 2.72, -3.28] },
      'sconce:bell': { pos: [2.35, 2.15, 2.35], target: [2.35, 2.72, 3.28] }
    };
  }

  function buildStudy() {
    const root = new THREE.Group();
    root.visible = false;
    roomShell(root, mats.wall2);
    for (let i = 0; i < 5; i++) {
      box(root, [mats.bookR, mats.bookG, mats.bookY, mats.bookB, mats.wood][i], -2.4 + i * 0.28, 1.85, -3.28, 0.22, 0.7, 0.28, true);
    }
    box(root, mats.wood, -1.85, 1.45, -3.28, 1.6, 0.08, 0.36, true);
    hitVolume(root, 'shelf', -1.85, 1.8, -3.15, 1.7, 0.9, 0.5);
    glowTargets.push({ id: 'shelf', mesh: root.children[root.children.length - 2], puzzle: 'cipher' });

    const desk = new THREE.Group();
    desk.position.set(0.1, 0, -0.4);
    root.add(desk);
    box(desk, mats.wood, 0, 0.72, 0, 1.6, 0.08, 0.8, true);
    box(desk, mats.woodDark, -0.7, 0.36, 0.3, 0.08, 0.72, 0.08, true);
    box(desk, mats.woodDark, 0.7, 0.36, 0.3, 0.08, 0.72, 0.08, true);
    const drawer = box(desk, mats.wood, 0, 0.52, 0.38, 0.7, 0.22, 0.08, true);
    const lock = box(desk, mats.brass, 0, 0.52, 0.44, 0.08, 0.08, 0.04, false);
    part(drawer, 'desk', 'drawer');
    part(lock, 'desk', 'lock');
    const lamp = cyl(desk, mats.leaf, 0.45, 0.95, -0.1, 0.22, 0.08, 0.22, false);
    lamp.material = mats.glow;
    hitVolume(root, 'desk', 0.1, 0.7, -0.3, 1.8, 1.1, 1.0);
    glowTargets.push({ id: 'desk', mesh: drawer, puzzle: 'drawer' });

    const portrait = box(root, mats.frame, 2.2, 1.85, -3.28, 0.9, 1.15, 0.08, true);
    box(root, mats.paper, 2.2, 1.9, -3.22, 0.7, 0.85, 0.04, false);
    box(root, mats.brass, 2.2, 1.55, -3.18, 0.12, 0.12, 0.04, false);
    hitVolume(root, 'portrait', 2.2, 1.85, -3.15, 1.05, 1.3, 0.45);
    glowTargets.push({ id: 'portrait', mesh: portrait, puzzle: 'safe' });

    const plaque = box(root, mats.brass, 2.2, 1.15, -3.28, 0.5, 0.18, 0.05, false);
    part(plaque, 'plaque', 'note');
    hitVolume(root, 'plaque', 2.2, 1.15, -3.15, 0.65, 0.35, 0.4);
    glowTargets.push({ id: 'plaque', mesh: plaque, puzzle: 'safe' });

    const safe = new THREE.Group();
    safe.position.set(-2.7, 0, 0.4);
    root.add(safe);
    box(safe, mats.safe, 0, 0.7, 0, 0.7, 1.1, 0.7, true);
    const safeDoor = box(safe, mats.iron, 0.36, 0.7, 0, 0.06, 0.95, 0.6, true);
    const s0 = makeDial(safe, 'safe', 0, 0.42, 0.78, -0.14, Math.PI / 2);
    const s1 = makeDial(safe, 'safe', 1, 0.42, 0.78, 0, Math.PI / 2);
    const s2 = makeDial(safe, 'safe', 2, 0.42, 0.78, 0.14, Math.PI / 2);
    const safeTry = box(safe, mats.brass, 0.42, 0.5, 0, 0.04, 0.08, 0.22, false);
    part(safeTry, 'safe', 'try');
    hitVolume(root, 'safe', -2.45, 0.75, 0.4, 0.9, 1.3, 0.9);
    glowTargets.push({ id: 'safe', mesh: safeDoor, puzzle: 'safe' });

    const gdoor = box(root, mats.woodDark, 0.2, 1.2, 3.4, 0.9, 2.3, 0.08, true);
    hitVolume(root, 'gallery-door', 0.2, 1.2, 3.2, 1.05, 2.4, 0.45);
    glowTargets.push({ id: 'gallery-door', mesh: gdoor, puzzle: 'safe' });

    const back = box(root, mats.wood, -2.2, 1.2, 3.4, 0.8, 2.2, 0.08, true);
    hitVolume(root, 'back-foyer', -2.2, 1.2, 3.2, 0.95, 2.3, 0.45);

    rooms.study = { root, drawer, safeDoor, dials: [s0, s1, s2], lamp };
    scene.add(root);
    hotspots.study = {
      shelf: { pos: [-1.85, 1.7, -2.2], target: [-1.85, 1.85, -3.25] },
      desk: { pos: [0.1, 1.25, 0.55], target: [0.1, 0.6, -0.3] },
      portrait: { pos: [2.2, 1.7, -2.2], target: [2.2, 1.85, -3.25] },
      plaque: { pos: [2.2, 1.25, -2.25], target: [2.2, 1.15, -3.25] },
      safe: { pos: [-1.45, 1.05, 0.4], target: [-2.55, 0.75, 0.4] },
      'gallery-door': { pos: [0.2, 1.35, 2.25], target: [0.2, 1.2, 3.35] },
      'back-foyer': { pos: [-2.2, 1.35, 2.25], target: [-2.2, 1.2, 3.35] }
    };
  }

  function buildGallery() {
    const root = new THREE.Group();
    root.visible = false;
    roomShell(root, mats.wall2);
    const canvases = [];
    const xs = [-2.3, -0.8, 0.7, 2.15];
    for (let i = 0; i < 4; i++) {
      const id = 'canvas-' + (i + 1);
      const frame = box(root, mats.frame, xs[i], 1.7, -3.28, 1.05 - i * 0.08, 1.25 - i * 0.08, 0.08, true);
      const paint = box(root, mats.canvas, xs[i], 1.7, -3.22, 0.9 - i * 0.08, 1.1 - i * 0.08, 0.04, false);
      const digit = new THREE.Mesh(geo.plane, digitMats[0]);
      digit.position.set(xs[i], 1.7, -3.18);
      digit.scale.set(0.28, 0.28, 1);
      digit.visible = false;
      root.add(digit);
      canvases.push({ id, paint, digit });
      hitVolume(root, id, xs[i], 1.7, -3.1, 1.15, 1.4, 0.45);
      glowTargets.push({ id, mesh: paint, puzzle: 'stair' });
    }
    const stair = new THREE.Group();
    stair.position.set(2.5, 0, 2.4);
    root.add(stair);
    for (let s = 0; s < 5; s++) {
      box(stair, mats.wood, 0, 0.12 + s * 0.18, -s * 0.22, 0.9, 0.08, 0.28, true);
    }
    // Close-up looks toward +Z, so larger local X is screen-left. Index 0 is the first digit.
    const st0 = makeDial(stair, 'stair', 0, 0.64, 0.85, 0.35, Math.PI);
    const st1 = makeDial(stair, 'stair', 1, 0.46, 0.85, 0.35, Math.PI);
    const st2 = makeDial(stair, 'stair', 2, 0.28, 0.85, 0.35, Math.PI);
    const st3 = makeDial(stair, 'stair', 3, 0.1, 0.85, 0.35, Math.PI);
    const stTry = box(stair, mats.brass, 0.37, 0.62, 0.38, 0.28, 0.08, 0.04, false);
    part(stTry, 'stair', 'try');
    hitVolume(root, 'stair', 2.5, 0.9, 2.3, 1.2, 1.6, 1.2);
    glowTargets.push({ id: 'stair', mesh: stTry, puzzle: 'stair' });

    box(root, mats.wood, -2.4, 1.2, 3.4, 0.8, 2.2, 0.08, true);
    hitVolume(root, 'back-study', -2.4, 1.2, 3.2, 0.95, 2.3, 0.45);

    rooms.gallery = { root, canvases, dials: [st0, st1, st2, st3] };
    scene.add(root);
    hotspots.gallery = {
      'canvas-1': { pos: [-2.3, 1.6, -2.15], target: [-2.3, 1.7, -3.25] },
      'canvas-2': { pos: [-0.8, 1.6, -2.15], target: [-0.8, 1.7, -3.25] },
      'canvas-3': { pos: [0.7, 1.6, -2.15], target: [0.7, 1.7, -3.25] },
      'canvas-4': { pos: [2.15, 1.6, -2.15], target: [2.15, 1.7, -3.25] },
      stair: { pos: [1.55, 1.2, 1.55], target: [2.5, 0.85, 2.4] },
      'back-study': { pos: [-2.4, 1.35, 2.25], target: [-2.4, 1.2, 3.35] }
    };
  }

  function buildLantern() {
    const root = new THREE.Group();
    root.visible = false;
    roomShell(root, mats.ceil);
    const plate = box(root, mats.brass, -1.6, 1.55, -3.28, 0.9, 0.55, 0.06, true);
    part(plate, 'plate', 'note');
    hitVolume(root, 'plate', -1.6, 1.55, -3.1, 1.05, 0.7, 0.45);
    glowTargets.push({ id: 'plate', mesh: plate, puzzle: 'final' });

    const lantern = new THREE.Group();
    lantern.position.set(0, 0, -1.55);
    root.add(lantern);
    cyl(lantern, mats.iron, 0, 2.62, 0, 0.05, 0.55, 0.05, false);
    box(lantern, mats.iron, 0, 2.28, 0, 0.42, 0.08, 0.42, true);
    box(lantern, mats.brass, 0, 1.92, 0, 0.62, 0.62, 0.5, true);
    const glass = box(lantern, mats.glass, 0, 1.92, 0.02, 0.46, 0.42, 0.46, false);
    glass.material = mats.glow.clone();
    glass.material.emissive.setHex(0xffe2a8);
    glass.material.emissiveIntensity = 1.4;
    box(lantern, mats.brass, 0, 1.58, 0, 0.7, 0.08, 0.56, true);
    box(lantern, mats.woodDark, 0, 1.22, 0.02, 0.78, 0.62, 0.42, true);
    box(lantern, mats.iron, -0.28, 1.22, 0.24, 0.06, 0.5, 0.04, false);
    box(lantern, mats.iron, 0.28, 1.22, 0.24, 0.06, 0.5, 0.04, false);
    box(lantern, mats.wood, 0, 0.78, 0, 0.84, 0.16, 0.5, true);
    const l0 = makeDial(lantern, 'lantern', 0, -0.3, 1.34, 0.26, 0);
    const l1 = makeDial(lantern, 'lantern', 1, -0.18, 1.34, 0.26, 0);
    const l2 = makeDial(lantern, 'lantern', 2, -0.06, 1.34, 0.26, 0);
    const l3 = makeDial(lantern, 'lantern', 3, 0.06, 1.34, 0.26, 0);
    const l4 = makeDial(lantern, 'lantern', 4, 0.18, 1.34, 0.26, 0);
    const l5 = makeDial(lantern, 'lantern', 5, 0.3, 1.34, 0.26, 0);
    const lTry = box(lantern, mats.brass, 0, 1.08, 0.26, 0.28, 0.08, 0.04, false);
    part(lTry, 'lantern', 'try');
    hitVolume(root, 'lantern', 0, 1.55, -1.55, 1.0, 1.9, 0.9);
    glowTargets.push({ id: 'lantern', mesh: glass, puzzle: 'final' });

    box(root, mats.wood, -2.4, 1.2, 3.4, 0.8, 2.2, 0.08, true);
    hitVolume(root, 'back-gallery', -2.4, 1.2, 3.2, 0.95, 2.3, 0.45);

    rooms.lantern = { root, dials: [l0, l1, l2, l3, l4, l5] };
    scene.add(root);
    hotspots.lantern = {
      plate: { pos: [-1.6, 1.5, -2.2], target: [-1.6, 1.55, -3.25] },
      lantern: { pos: [0, 1.42, -0.35], target: [0, 1.38, -1.45] },
      'back-gallery': { pos: [-2.4, 1.35, 2.25], target: [-2.4, 1.2, 3.35] }
    };
  }

  buildFoyer();
  buildStudy();
  buildGallery();
  buildLantern();

  const hemi = new THREE.HemisphereLight(0xf0d2a0, 0x2a1c12, 0.85);
  scene.add(hemi);
  const lamp = new THREE.PointLight(0xffc078, 36, 14, 1.35);
  lamp.position.set(0.35, 2.45, 0.15);
  lamp.castShadow = true;
  lamp.shadow.mapSize.set(TUNE.shadowSize, TUNE.shadowSize);
  lamp.shadow.camera.near = 0.2;
  lamp.shadow.camera.far = 12;
  lamp.shadow.bias = -0.004;
  scene.add(lamp);
  const fill = new THREE.PointLight(0x9ec4e0, 8, 10, 1.8);
  fill.position.set(-2.2, 2.1, -2.4);
  scene.add(fill);
  const bounce = new THREE.PointLight(0xffb060, 10, 8, 1.8);
  bounce.position.set(2.2, 1.6, 1.2);
  scene.add(bounce);
  const lanternGlow = new THREE.PointLight(0xffe2a8, 16, 5.5, 1.4);
  lanternGlow.position.set(0, 1.95, -1.45);
  scene.add(lanternGlow);
  const bulb = cyl(scene, mats.ember, 0.35, 2.42, 0.15, 0.16, 0.18, 0.16, false);
  cyl(scene, mats.iron, 0.35, 2.78, 0.15, 0.04, 0.55, 0.04, false);

  const sparkGeo = geo.sph;
  const sparkMat = new THREE.MeshBasicMaterial({ color: 0xffe2a0 });
  const sparks = [];
  for (let i = 0; i < TUNE.sparkCount; i++) {
    const m = new THREE.Mesh(sparkGeo, sparkMat);
    m.visible = false;
    m.scale.setScalar(0.03);
    scene.add(m);
    sparks.push({ mesh: m, life: 0, vx: 0, vy: 0, vz: 0 });
  }
  let sparkCursor = 0;
  const pulseLight = new THREE.PointLight(0xffc078, 0, 3.2, 2);
  scene.add(pulseLight);

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const look = { yaw: 0.35, pitch: -0.04 };
  const cam = {
    mode: 'look',
    zoomId: null,
    t: 1,
    fromPos: new THREE.Vector3(),
    toPos: new THREE.Vector3(),
    fromTarget: new THREE.Vector3(),
    toTarget: new THREE.Vector3(),
    target: new THREE.Vector3(0, 1.5, -1)
  };
  const dialState = {
    cupboard: [0, 0, 0],
    safe: [0, 0, 0],
    stair: [0, 0, 0, 0],
    lantern: [0, 0, 0, 0, 0, 0]
  };
  let builtRoom = '';
  let raf = 0;
  let last = 0;
  let needs = true;
  let pulse = 0;
  let dragging = false;
  let moved = false;
  let downX = 0;
  let downY = 0;
  let lastX = 0;
  let lastY = 0;
  let idleGlow = false;
  const perf = { js: [], raf: [], lastRaf: 0 };

  function resize() {
    const host = stage || canvas.parentElement;
    const w = Math.max(1, host.clientWidth);
    const h = Math.max(1, host.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    needs = true;
    kick();
  }

  function applyLook() {
    const cp = Math.cos(look.pitch);
    cam.target.set(
      LOOK.x + Math.sin(look.yaw) * cp,
      LOOK.y + Math.sin(look.pitch),
      LOOK.z - Math.cos(look.yaw) * cp
    );
    camera.position.set(LOOK.x, LOOK.y, LOOK.z);
    camera.lookAt(cam.target);
  }

  function poseFor(id) {
    const g = game();
    const room = g ? g.room() : 'foyer';
    return (hotspots[room] && hotspots[room][id]) || null;
  }

  function setFade(on) {
    if (!fadeEl) return;
    fadeEl.hidden = false;
    fadeEl.classList.toggle('is-on', on);
    if (!on) {
      window.setTimeout(() => { if (!fadeEl.classList.contains('is-on')) fadeEl.hidden = true; }, 200);
    }
  }

  function goZoom(id) {
    const pose = poseFor(id);
    if (!pose) return;
    cam.zoomId = id;
    cam.fromPos.copy(camera.position);
    cam.fromTarget.copy(cam.target);
    cam.toPos.set(pose.pos[0], pose.pos[1], pose.pos[2]);
    cam.toTarget.set(pose.target[0], pose.target[1], pose.target[2]);
    if (reduced()) {
      setFade(true);
      camera.position.copy(cam.toPos);
      cam.target.copy(cam.toTarget);
      camera.lookAt(cam.target);
      cam.mode = 'zoom';
      cam.t = 1;
      window.setTimeout(() => setFade(false), 40);
    } else {
      cam.mode = 'lerp';
      cam.t = 0;
    }
    if (backBtn) backBtn.hidden = false;
    needs = true;
    kick();
  }

  function goLook() {
    cam.fromPos.copy(camera.position);
    cam.fromTarget.copy(cam.target);
    applyLook();
    cam.toPos.copy(camera.position);
    cam.toTarget.copy(cam.target);
    camera.position.copy(cam.fromPos);
    cam.target.copy(cam.fromTarget);
    cam.zoomId = null;
    if (reduced()) {
      setFade(true);
      applyLook();
      cam.mode = 'look';
      cam.t = 1;
      window.setTimeout(() => setFade(false), 40);
    } else {
      cam.mode = 'lerp';
      cam.t = 0;
    }
    if (backBtn) backBtn.hidden = true;
    needs = true;
    kick();
  }

  function burst(at) {
    if (reduced()) return;
    pulseLight.position.copy(at);
    pulse = TUNE.pulseLife;
    lamp.intensity = 48;
    for (let i = 0; i < 10; i++) {
      const s = sparks[sparkCursor++ % sparks.length];
      s.life = TUNE.sparkLife;
      s.mesh.visible = true;
      s.mesh.position.copy(at);
      s.vx = (Math.random() - 0.5) * 1.4;
      s.vy = 0.4 + Math.random() * 1.1;
      s.vz = (Math.random() - 0.5) * 1.4;
    }
    needs = true;
    kick();
  }

  function setDial(mesh, value) {
    const data = mesh.userData.body ? mesh.userData.body.userData : mesh.userData;
    data.value = value;
    const face = data.face || mesh.userData.face;
    if (face) face.material = digitMats[value];
    const group = data.group || mesh.userData.group;
    if (group && !reduced()) data.spin = TUNE.dialStep;
    else if (group) group.rotation.z = -value * TUNE.dialStep;
  }

  function dialKey(hot) {
    if (hot === 'stair') return 'stair';
    if (hot === 'lantern') return 'lantern';
    return hot;
  }
  function lockPuzzle(hot) {
    if (hot === 'stair') return 'gallery';
    if (hot === 'lantern') return 'final';
    return hot;
  }

  function interact(hit) {
    const g = game();
    if (!g) return;
    const hot = hit.userData.hot;
    const kind = hit.userData.part;
    if (!hot) return;
    if (hot.indexOf('sconce:') === 0) {
      g.tapSconce(hot.slice(7));
      return;
    }
    const selected = g.selected();
    if (selected && cam.mode !== 'zoom') {
      g.useItem(selected, hot);
      return;
    }
    if (cam.mode !== 'zoom' && cam.mode !== 'lerp') {
      goZoom(hot);
      return;
    }
    if (kind === 'dial') {
      const key = dialKey(hot);
      const idx = hit.userData.index;
      const next = (dialState[key][idx] + 1) % 10;
      dialState[key][idx] = next;
      setDial(hit, next);
      try {
        if (window.MONDO_JUICE && MONDO_JUICE.play) MONDO_JUICE.play('click');
      } catch (e) { /* sound is optional */ }
      needs = true;
      kick();
      return;
    }
    if (kind === 'try') {
      const key = dialKey(hot);
      g.submitLock(lockPuzzle(hot), dialState[key].join(''));
      return;
    }
    if (kind === 'pad') {
      g.examine(hot);
      return;
    }
    if (selected) {
      g.useItem(selected, hot);
      return;
    }
    if (hot === 'desk' && kind === 'drawer' && g.has('drawer')) {
      g.examine('desk');
      return;
    }
    g.examine(hot);
  }

  function pick(ev) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const room = game() ? game().room() : 'foyer';
    const root = rooms[room] && rooms[room].root;
    const list = pickables.filter(m => {
      let p = m;
      while (p) {
        if (p === root) return m.visible !== false;
        p = p.parent;
      }
      return false;
    });
    const hits = raycaster.intersectObjects(list, false);
    if (!hits.length) return null;
    if (cam.mode === 'zoom' || cam.zoomId) {
      const partHit = hits.find(h => h.object.userData.part);
      if (partHit) return partHit.object;
    }
    const hotHit = hits.find(h => h.object.userData.hot);
    return hotHit ? hotHit.object : hits[0].object;
  }

  function syncRoom() {
    const g = game();
    if (!g) return;
    resize();
    const room = g.room();
    Object.keys(rooms).forEach(id => {
      rooms[id].root.visible = id === room;
    });
    lanternGlow.intensity = room === 'lantern' ? 16 : 0;
    if (builtRoom !== room) {
      builtRoom = room;
      look.yaw = room === 'gallery' ? 3.14 : room === 'study' ? 0.05 : room === 'lantern' ? 0 : 0.55;
      look.pitch = room === 'study' ? -0.22 : room === 'lantern' ? -0.08 : -0.06;
      cam.mode = 'look';
      cam.zoomId = null;
      applyLook();
      if (backBtn) backBtn.hidden = true;
    }
    const foyer = rooms.foyer;
    if (foyer) {
      const open = g.has('cupboard');
      foyer.cupboard.doorL.position.z = open ? -0.62 : -0.24;
      foyer.cupboard.doorR.position.z = open ? 0.62 : 0.24;
      foyer.hearth.fire.visible = g.has('hearth');
      foyer.hearth.soot.visible = g.has('hearth');
      foyer.hearth.ash.visible = !g.has('hearth');
      foyer.door.rotation.y = g.has('sconces') ? -0.7 : 0;
      const seq = g.getSeq();
      Object.keys(foyer.sconces).forEach(name => {
        const on = g.has('sconces') || seq.indexOf(name) !== -1;
        foyer.sconces[name].material = on ? mats.ember : mats.glow;
      });
    }
    const study = rooms.study;
    if (study) {
      study.drawer.position.z = g.has('drawer') ? 0.38 + TUNE.drawerSlide : 0.38;
      study.safeDoor.rotation.y = g.has('safe') ? -1.1 : 0;
    }
    const gallery = rooms.gallery;
    if (gallery) {
      const shown = { 'canvas-1': 3, 'canvas-2': 8, 'canvas-3': 1, 'canvas-4': 5 };
      gallery.canvases.forEach(c => {
        const on = !!(g.paintings() && g.paintings()[c.id]);
        c.digit.visible = on;
        if (on) c.digit.material = digitMats[shown[c.id]];
      });
    }
    needs = true;
    kick();
  }

  function updateGlow(dt) {
    const g = game();
    if (!g) return;
    const play = document.getElementById('play');
    const idle = g.idleMs ? g.idleMs() : 0;
    idleGlow = !!(play && !play.hidden && idle >= TUNE.hintGlowMs && g.currentPuzzle());
    const puzzle = g.currentPuzzle();
    const wave = reduced() ? 0.55 : 0.35 + 0.35 * (0.5 + 0.5 * Math.sin(performance.now() / 280));
    if (idleGlow) needs = true;
    glowTargets.forEach(item => {
      if (!item.mesh || !item.mesh.material) return;
      const on = idleGlow && item.puzzle === puzzle;
      if (!item.mesh.material.emissive) return;
      if (!item.cloned) {
        item.mesh.material = item.mesh.material.clone();
        item.cloned = true;
      }
      if (on) {
        item.mesh.material.emissive.setHex(0xf0c36a);
        item.mesh.material.emissiveIntensity = wave;
      } else {
        item.mesh.material.emissiveIntensity = item.mesh.material.emissiveIntensity > 0.2
          ? 0.08
          : item.mesh.material.emissiveIntensity;
      }
    });
  }

  function update(dt) {
    if (cam.mode === 'lerp') {
      cam.t = Math.min(1, cam.t + dt * TUNE.camLerp);
      const k = cam.t * cam.t * (3 - 2 * cam.t);
      camera.position.lerpVectors(cam.fromPos, cam.toPos, k);
      cam.target.lerpVectors(cam.fromTarget, cam.toTarget, k);
      camera.lookAt(cam.target);
      if (cam.t >= 1) cam.mode = cam.zoomId ? 'zoom' : 'look';
      needs = true;
    } else if (cam.mode === 'look') {
      applyLook();
    } else if (cam.mode === 'zoom') {
      camera.lookAt(cam.target);
    }

    ['foyer', 'study', 'gallery', 'lantern'].forEach(room => {
      const pack = rooms[room];
      if (!pack || !pack.dials) return;
      pack.dials.forEach(d => {
        const data = d.userData;
        if (data.spin) {
          data.group.rotation.z -= Math.min(data.spin, dt * 10);
          data.spin = Math.max(0, data.spin - dt * 10);
          if (data.spin === 0) data.group.rotation.z = -data.value * TUNE.dialStep;
          needs = true;
        }
      });
    });

    if (pulse > 0) {
      pulse = Math.max(0, pulse - dt);
      pulseLight.intensity = reduced() ? 0 : 10 * (pulse / TUNE.pulseLife);
      lamp.intensity = 36 + (reduced() ? 0 : 10 * (pulse / TUNE.pulseLife));
      needs = true;
    } else {
      pulseLight.intensity = 0;
    }

    sparks.forEach(s => {
      if (s.life <= 0) return;
      s.life -= dt;
      s.mesh.position.x += s.vx * dt;
      s.mesh.position.y += s.vy * dt;
      s.mesh.position.z += s.vz * dt;
      s.vy -= 2.2 * dt;
      if (s.life <= 0) s.mesh.visible = false;
      else needs = true;
    });

    updateGlow(dt);
  }

  function frame(now) {
    raf = 0;
    if (document.hidden) return;
    const play = document.getElementById('play');
    if (!play || play.hidden) return;
    const t = now || performance.now();
    if (perf.lastRaf) perf.raf.push(t - perf.lastRaf);
    perf.lastRaf = t;
    const js0 = performance.now();
    const dt = Math.min(TUNE.maxDt, last ? (t - last) / 1000 : 0.016);
    last = t;
    const moving = cam.mode === 'lerp' || pulse > 0 || idleGlow || dragging;
    update(dt);
    renderer.render(scene, camera);
    perf.js.push(performance.now() - js0);
    if (perf.raf.length > 2400) perf.raf.splice(0, perf.raf.length - 2400);
    if (perf.js.length > 2400) perf.js.splice(0, perf.js.length - 2400);
    needs = false;
    if (moving || cam.mode === 'lerp' || pulse > 0 || idleGlow) kick();
  }

  function kick() {
    if (raf || document.hidden) return;
    const play = document.getElementById('play');
    if (!play || play.hidden) return;
    raf = requestAnimationFrame(frame);
  }

  canvas.addEventListener('pointerdown', ev => {
    dragging = true;
    moved = false;
    downX = lastX = ev.clientX;
    downY = lastY = ev.clientY;
    canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener('pointermove', ev => {
    if (!dragging) return;
    const dx = ev.clientX - lastX;
    const dy = ev.clientY - lastY;
    lastX = ev.clientX;
    lastY = ev.clientY;
    if (Math.hypot(ev.clientX - downX, ev.clientY - downY) > TUNE.tapSlop) moved = true;
    if (!moved) return;
    if (cam.mode === 'look') {
      look.yaw -= dx * TUNE.lookSens;
      look.pitch -= dy * TUNE.lookSens;
      look.pitch = Math.max(TUNE.pitchMin, Math.min(TUNE.pitchMax, look.pitch));
    } else if (cam.mode === 'zoom' && !reduced()) {
      look.yaw -= dx * TUNE.lookSens * 0.35;
    }
    needs = true;
    kick();
  });
  canvas.addEventListener('pointerup', ev => {
    dragging = false;
    if (moved) return;
    const hit = pick(ev);
    if (hit) interact(hit);
  });
  canvas.addEventListener('pointercancel', () => { dragging = false; });

  if (backBtn) {
    backBtn.addEventListener('click', ev => {
      ev.stopPropagation();
      goLook();
    });
  }

  if (window.ResizeObserver) {
    const ro = new ResizeObserver(() => resize());
    ro.observe(stage || canvas);
  }
  resize();

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
      return;
    }
    last = 0;
    kick();
  });

  window.CINDERLATCH3D = {
    sync: syncRoom,
    zoomed: () => !!cam.zoomId,
    zoom: goZoom,
    back: goLook,
    lockOpened(puzzle) {
      const at = camera.position.clone();
      burst(at);
      syncRoom();
    },
    screenOf(id) {
      const pose = poseFor(id);
      if (!pose) return null;
      const v = new THREE.Vector3(pose.target[0], pose.target[1], pose.target[2]);
      v.project(camera);
      const rect = canvas.getBoundingClientRect();
      return {
        x: rect.left + (v.x * 0.5 + 0.5) * rect.width,
        y: rect.top + (-v.y * 0.5 + 0.5) * rect.height
      };
    },
    stats: () => ({ room: builtRoom, zoom: cam.zoomId, mode: cam.mode }),
    setWheel(hot, index, value) {
      const key = dialKey(hot);
      if (!dialState[key] || index < 0 || index >= dialState[key].length) return;
      dialState[key][index] = ((value % 10) + 10) % 10;
      const pack = rooms[game() ? game().room() : ''];
      const dial = pack && pack.dials && pack.dials[index];
      if (dial) setDial(dial, dialState[key][index]);
      needs = true;
      kick();
    },
    wheelSubmit(hot) {
      const key = dialKey(hot);
      return (dialState[key] || []).join('');
    },
    screenOrder(hot) {
      const pack = rooms[game() ? game().room() : ''];
      if (!pack || !pack.dials) return [];
      return pack.dials.map((dial, index) => {
        const world = new THREE.Vector3();
        dial.getWorldPosition(world);
        world.project(camera);
        return { index: index, x: world.x };
      }).sort((a, b) => a.x - b.x).map(item => item.index);
    },
    resetPerf() { perf.js.length = 0; perf.raf.length = 0; perf.lastRaf = 0; },
    perf() {
      const pct = (arr, p) => {
        if (!arr.length) return 0;
        const s = arr.slice().sort((a, b) => a - b);
        return s[Math.min(s.length - 1, Math.floor((p / 100) * s.length))];
      };
      return {
        frames: perf.raf.length,
        rafP50: pct(perf.raf, 50),
        rafP95: pct(perf.raf, 95),
        rafMax: perf.raf.length ? Math.max.apply(null, perf.raf) : 0,
        jsP50: pct(perf.js, 50),
        jsP95: pct(perf.js, 95),
        jsMax: perf.js.length ? Math.max.apply(null, perf.js) : 0
      };
    }
  };

  const wait = () => {
    if (!game()) {
      window.setTimeout(wait, 30);
      return;
    }
    syncRoom();
    kick();
  };
  wait();
}
