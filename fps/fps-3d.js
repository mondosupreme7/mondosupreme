import * as THREE from '/vendor/three/r170/three.module.min.js?v=1';

const WALL_H = 2.4;
const EYE = 1.52;
const CROUCH_EYE = 1.08;
const SPARK_N = 32;
const DECAL_N = 24;
const ENEMY_N = 24;
const PROP_N = 32;
const SHADOW_N = 24;

const _c = new THREE.Color();
const _m = new THREE.Matrix4();
const _p = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _s = new THREE.Vector3();
const _e = new THREE.Euler();
const _enemyList = [];
const _proj = new THREE.Vector3();
const _camQ = new THREE.Quaternion();

function api() {
  if (window.MONDO_FPS_VIEW && window.MONDO_FPS_VIEW.view) return window.MONDO_FPS_VIEW.view();
  return window.MONDO_FPS && window.MONDO_FPS.view ? window.MONDO_FPS.view() : null;
}

function solidChar(ch, doors, x, y) {
  if (ch === '#' || ch === '=' || ch === 'C') return true;
  if (ch === 'D') {
    for (let i = 0; i < doors.length; i++) {
      if (doors[i].x === x && doors[i].y === y) return !doors[i].open;
    }
    return true;
  }
  return false;
}

function palette(mode) {
  if (mode === 'cs') {
    return { wall: 0xc4a06a, wall2: 0x8a6240, floor: 0xb08958, ceil: 0xe7d2ae, trim: 0x6b4423, fog: 0xc9844a };
  }
  if (mode === 'tfc') {
    return { wall: 0xb85a4c, wall2: 0x6a3030, floor: 0x5a4038, ceil: 0x8ec6ef, trim: 0x3a2020, fog: 0x9ec8e8 };
  }
  return { wall: 0x4d7380, wall2: 0x1f3a44, floor: 0x2a3338, ceil: 0x16324a, trim: 0x8aa0aa, fog: 0x0b1722 };
}

function pushBox(pos, nrm, col, uv, x, y, z, sx, sy, sz, color, shade, uvScale) {
  const hx = sx * 0.5;
  const hy = sy * 0.5;
  const hz = sz * 0.5;
  const faces = [
    { n: [1, 0, 0], v: [[hx, -hy, -hz], [hx, -hy, hz], [hx, hy, hz], [hx, hy, -hz]], s: 0.78, uw: sz, vh: sy },
    { n: [-1, 0, 0], v: [[-hx, -hy, hz], [-hx, -hy, -hz], [-hx, hy, -hz], [-hx, hy, hz]], s: 0.66, uw: sz, vh: sy },
    { n: [0, 1, 0], v: [[-hx, hy, -hz], [hx, hy, -hz], [hx, hy, hz], [-hx, hy, hz]], s: 1, uw: sx, vh: sz },
    { n: [0, -1, 0], v: [[-hx, -hy, hz], [hx, -hy, hz], [hx, -hy, -hz], [-hx, -hy, -hz]], s: 0.42, uw: sx, vh: sz },
    { n: [0, 0, 1], v: [[-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]], s: 0.92, uw: sx, vh: sy },
    { n: [0, 0, -1], v: [[hx, -hy, -hz], [-hx, -hy, -hz], [-hx, hy, -hz], [hx, hy, -hz]], s: 0.58, uw: sx, vh: sy }
  ];
  const scale = uvScale == null ? 1 : uvScale;
  _c.setHex(color);
  const tri = [0, 1, 2, 0, 2, 3];
  for (let f = 0; f < faces.length; f++) {
    const face = faces[f];
    const shadeMul = shade ? face.s : 1;
    const r = _c.r * shadeMul;
    const gch = _c.g * shadeMul;
    const b = _c.b * shadeMul;
    const u1 = face.uw * scale;
    const v1 = face.vh * scale;
    const faceUv = [0, 0, u1, 0, u1, v1, 0, v1];
    for (let i = 0; i < 6; i++) {
      const vi = tri[i];
      const pt = face.v[vi];
      pos.push(x + pt[0], y + pt[1], z + pt[2]);
      nrm.push(face.n[0], face.n[1], face.n[2]);
      col.push(r, gch, b);
      uv.push(faceUv[vi * 2], faceUv[vi * 2 + 1]);
    }
  }
}

function makeWallTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const g = c.getContext('2d');
  const grd = g.createLinearGradient(0, 0, 0, 128);
  grd.addColorStop(0, '#f4f7fb');
  grd.addColorStop(0.45, '#d5dee8');
  grd.addColorStop(1, '#9aabba');
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  g.fillStyle = '#1e293b';
  g.fillRect(0, 0, 128, 6);
  g.fillRect(0, 122, 128, 6);
  g.fillRect(0, 60, 128, 8);
  g.fillRect(60, 0, 8, 128);
  g.fillStyle = '#64748b';
  g.fillRect(0, 8, 128, 3);
  g.fillRect(0, 117, 128, 3);
  g.fillStyle = '#f8fafc';
  const rivets = [];
  for (let y = 18; y <= 110; y += 23) {
    for (let x = 16; x <= 112; x += 24) rivets.push([x, y]);
  }
  for (let i = 0; i < rivets.length; i++) {
    g.beginPath();
    g.arc(rivets[i][0], rivets[i][1], 4.2, 0, Math.PI * 2);
    g.fillStyle = '#0f172a';
    g.fill();
    g.beginPath();
    g.arc(rivets[i][0] - 0.6, rivets[i][1] - 0.6, 2.6, 0, Math.PI * 2);
    g.fillStyle = '#f8fafc';
    g.fill();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeGlowTexture() {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 2, 32, 32, 30);
  grd.addColorStop(0, 'rgba(255,255,230,1)');
  grd.addColorStop(0.35, 'rgba(255,236,160,0.7)');
  grd.addColorStop(1, 'rgba(255,220,120,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makePoolTexture() {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 2, 32, 32, 30);
  grd.addColorStop(0, 'rgba(255,244,196,0.95)');
  grd.addColorStop(0.45, 'rgba(255,220,140,0.38)');
  grd.addColorStop(1, 'rgba(255,210,120,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function teamColor(ent) {
  if (!ent) return 0xd9f99d;
  if (ent.kind === 'headcrab') return 0xfde047;
  if (ent.kind === 'turret' || ent.kind === 'sentry') return 0xf8fafc;
  if (ent.kind === 'shock') return 0xd9f99d;
  if (ent.team === 'ct') return 0x7dd3fc;
  if (ent.team === 't') return 0xfdba74;
  if (ent.team === 'red') return 0xff6b6b;
  if (ent.team === 'blue') return 0x93c5fd;
  return 0xd9f99d;
}

function limbColor(ent) {
  if (!ent) return 0x86efac;
  if (ent.kind === 'headcrab') return 0xf59e0b;
  if (ent.kind === 'shock') return 0x86efac;
  if (ent.team === 'ct') return 0x1d4ed8;
  if (ent.team === 't') return 0xc2410c;
  if (ent.team === 'red') return 0xb91c1c;
  if (ent.team === 'blue') return 0x1d4ed8;
  return 0x86efac;
}

function setInstance(mesh, i, x, y, z, sx, sy, sz, yaw) {
  _p.set(x, y, z);
  _e.set(0, yaw, 0);
  _q.setFromEuler(_e);
  _s.set(sx, sy, sz);
  _m.compose(_p, _q, _s);
  mesh.setMatrixAt(i, _m);
}

function setTilt(mesh, i, x, y, z, sx, sy, sz, yaw, pitch, roll) {
  _p.set(x, y, z);
  _e.set(pitch, yaw, roll);
  _q.setFromEuler(_e);
  _s.set(sx, sy, sz);
  _m.compose(_p, _q, _s);
  mesh.setMatrixAt(i, _m);
}

function setFlat(mesh, i, x, y, z, sx, sz) {
  _p.set(x, y, z);
  _e.set(-Math.PI / 2, 0, 0);
  _q.setFromEuler(_e);
  _s.set(sx, sz, 1);
  _m.compose(_p, _q, _s);
  mesh.setMatrixAt(i, _m);
}

function makeInstanced(geo, mat, n) {
  const mesh = new THREE.InstancedMesh(geo, mat, n);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.frustumCulled = false;
  return mesh;
}

function hideRest(mesh, from, total) {
  mesh.count = Math.max(0, Math.min(from, total));
  mesh.instanceMatrix.needsUpdate = true;
}

function addBox(group, mat, w, h, d, x, y, z) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  mesh.position.set(x, y, z);
  group.add(mesh);
  return mesh;
}

function yawOffset(x, z, lx, lz, yaw) {
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  return { x: x + lx * c + lz * s, z: z - lx * s + lz * c };
}

export function start() {
  const canvas = document.getElementById('view');
  if (!canvas) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: dpr < 2,
      alpha: false,
      powerPreference: 'high-performance',
      stencil: false,
      depth: true
    });
  } catch (err) {
    window.MONDO_FPS_3D = { active: false, fallback: true };
    return;
  }
  if (!renderer.getContext()) {
    window.MONDO_FPS_3D = { active: false, fallback: true };
    return;
  }

  renderer.setPixelRatio(dpr);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = false;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(72, 1, 0.08, 48);
  camera.rotation.order = 'YXZ';
  scene.add(camera);

  const wallTex = makeWallTexture();
  const worldMat = new THREE.MeshBasicMaterial({ vertexColors: true, map: wallTex });
  let worldMesh = null;
  let worldKey = '';

  const doorMesh = makeInstanced(new THREE.BoxGeometry(0.92, WALL_H, 0.12), new THREE.MeshBasicMaterial({ color: 0xc4a574 }), 8);
  scene.add(doorMesh);

  const enemyMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const limbMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const visorMat = new THREE.MeshBasicMaterial({ color: 0x0f172a });
  const torsoMesh = makeInstanced(new THREE.BoxGeometry(0.46, 0.58, 0.28), enemyMat, ENEMY_N);
  const headMesh = makeInstanced(new THREE.SphereGeometry(0.18, 7, 6), enemyMat, ENEMY_N);
  const visorMesh = makeInstanced(new THREE.BoxGeometry(0.22, 0.07, 0.08), visorMat, ENEMY_N);
  const armMesh = makeInstanced(new THREE.BoxGeometry(0.13, 0.5, 0.13), limbMat, ENEMY_N * 2);
  const legMesh = makeInstanced(new THREE.BoxGeometry(0.15, 0.52, 0.15), limbMat, ENEMY_N * 2);
  const crabBody = makeInstanced(new THREE.SphereGeometry(0.36, 8, 6), enemyMat, ENEMY_N);
  const crabLeg = makeInstanced(new THREE.BoxGeometry(0.09, 0.42, 0.09), limbMat, ENEMY_N * 4);
  const turretBase = makeInstanced(new THREE.CylinderGeometry(0.26, 0.32, 0.32, 7), enemyMat, ENEMY_N);
  const turretGun = makeInstanced(new THREE.BoxGeometry(0.1, 0.1, 0.52), limbMat, ENEMY_N);
  scene.add(torsoMesh, headMesh, visorMesh, armMesh, legMesh, crabBody, crabLeg, turretBase, turretGun);
  const torsoColors = new Float32Array(ENEMY_N * 3);
  const headColors = new Float32Array(ENEMY_N * 3);
  const armColors = new Float32Array(ENEMY_N * 6);
  const legColors = new Float32Array(ENEMY_N * 6);
  const crabColors = new Float32Array(ENEMY_N * 3);
  const crabLegColors = new Float32Array(ENEMY_N * 12);
  const turretColors = new Float32Array(ENEMY_N * 3);
  const turretGunColors = new Float32Array(ENEMY_N * 3);
  torsoMesh.instanceColor = new THREE.InstancedBufferAttribute(torsoColors, 3);
  headMesh.instanceColor = new THREE.InstancedBufferAttribute(headColors, 3);
  armMesh.instanceColor = new THREE.InstancedBufferAttribute(armColors, 3);
  legMesh.instanceColor = new THREE.InstancedBufferAttribute(legColors, 3);
  crabBody.instanceColor = new THREE.InstancedBufferAttribute(crabColors, 3);
  crabLeg.instanceColor = new THREE.InstancedBufferAttribute(crabLegColors, 3);
  turretBase.instanceColor = new THREE.InstancedBufferAttribute(turretColors, 3);
  turretGun.instanceColor = new THREE.InstancedBufferAttribute(turretGunColors, 3);

  const propMesh = makeInstanced(new THREE.BoxGeometry(0.28, 0.28, 0.28), new THREE.MeshBasicMaterial({ color: 0xffffff }), PROP_N);
  propMesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(PROP_N * 3), 3);
  scene.add(propMesh);

  const sparkMesh = makeInstanced(new THREE.SphereGeometry(0.045, 4, 3), new THREE.MeshBasicMaterial({ color: 0xfff1a8 }), SPARK_N);
  scene.add(sparkMesh);
  const sparks = [];
  for (let i = 0; i < SPARK_N; i++) sparks.push({ life: 0, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0 });
  let sparkAt = 0;

  const decalMesh = makeInstanced(new THREE.PlaneGeometry(0.18, 0.18), new THREE.MeshBasicMaterial({ color: 0x1c1917, depthWrite: false }), DECAL_N);
  scene.add(decalMesh);
  const decals = [];
  for (let i = 0; i < DECAL_N; i++) decals.push({ life: 0, x: 0, y: 0, z: 0 });
  let decalAt = 0;
  let lastImpactN = 0;

  const shadowMesh = makeInstanced(new THREE.CircleGeometry(0.32, 8), new THREE.MeshBasicMaterial({ color: 0x020617, transparent: true, opacity: 0.4, depthWrite: false }), SHADOW_N);
  scene.add(shadowMesh);

  const glowTex = makeGlowTexture();
  const glowMesh = makeInstanced(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ map: glowTex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.95 }),
    ENEMY_N
  );
  glowMesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(ENEMY_N * 3), 3);
  scene.add(glowMesh);

  const lightPool = new THREE.Mesh(
    new THREE.CircleGeometry(1.7, 20),
    new THREE.MeshBasicMaterial({ map: makePoolTexture(), transparent: true, opacity: 0.85, depthWrite: false })
  );
  lightPool.rotation.x = -Math.PI / 2;
  scene.add(lightPool);

  const flashMat = new THREE.SpriteMaterial({ color: 0xfff7d6, transparent: true, opacity: 0, depthWrite: false });
  const flashSprite = new THREE.Sprite(flashMat);
  flashSprite.scale.set(0.28, 0.28, 0.28);
  flashSprite.position.set(0.22, -0.16, -0.72);
  camera.add(flashSprite);

  const metal = new THREE.MeshBasicMaterial({ color: 0xe2e8f0 });
  const steel = new THREE.MeshBasicMaterial({ color: 0x94a3b8 });
  const dark = new THREE.MeshBasicMaterial({ color: 0x1f2937 });
  const wood = new THREE.MeshBasicMaterial({ color: 0x7c2d12 });
  const grip = new THREE.MeshBasicMaterial({ color: 0xb91c1c });
  const glow = new THREE.MeshBasicMaterial({ color: 0xf59e0b });
  const weapons = {};
  function weaponGroup(id) {
    const g = new THREE.Group();
    if (id === 'crowbar') {
      addBox(g, steel, 0.07, 0.07, 0.78, 0, 0, -0.18);
      addBox(g, metal, 0.05, 0.05, 0.7, 0.012, 0.012, -0.16);
      addBox(g, steel, 0.07, 0.22, 0.07, 0, 0.1, -0.58);
      addBox(g, metal, 0.2, 0.07, 0.07, 0.08, 0.2, -0.58);
      addBox(g, steel, 0.07, 0.12, 0.07, 0.16, 0.12, -0.58);
      addBox(g, grip, 0.09, 0.09, 0.24, 0, 0, 0.28);
      addBox(g, dark, 0.1, 0.1, 0.05, 0, 0, 0.16);
      g.rotation.z = -0.72;
      g.rotation.x = 0.18;
    } else if (id === 'knife' || id === 'wrench') {
      addBox(g, metal, 0.04, 0.1, 0.48, 0, 0.02, -0.18);
      addBox(g, dark, 0.06, 0.06, 0.16, 0, 0, 0.14);
      g.rotation.z = -0.55;
    } else if (id === 'tau') {
      addBox(g, dark, 0.12, 0.14, 0.42, 0, 0, -0.08);
      addBox(g, glow, 0.07, 0.07, 0.32, 0, 0.04, -0.38);
      addBox(g, steel, 0.05, 0.16, 0.1, 0, -0.12, 0.08);
    } else if (id === 'shot' || id === 'rocket' || id === 'mini') {
      addBox(g, dark, 0.14, 0.14, 0.56, 0, 0, -0.12);
      addBox(g, metal, 0.06, 0.06, 0.4, 0, 0.05, -0.48);
      addBox(g, wood, 0.1, 0.2, 0.14, 0, -0.12, 0.1);
      addBox(g, steel, 0.08, 0.08, 0.12, 0, 0.1, -0.02);
    } else if (id === 'pistol' || id === 'deagle') {
      addBox(g, dark, 0.09, 0.12, 0.28, 0, 0.02, -0.08);
      addBox(g, metal, 0.05, 0.05, 0.22, 0, 0.05, -0.3);
      addBox(g, wood, 0.07, 0.18, 0.1, 0, -0.12, 0.04);
    } else {
      addBox(g, dark, 0.1, 0.12, 0.46, 0, 0, -0.1);
      addBox(g, metal, 0.05, 0.05, 0.34, 0, 0.04, -0.42);
      addBox(g, wood, 0.08, 0.18, 0.12, 0, -0.12, 0.08);
      addBox(g, steel, 0.04, 0.08, 0.08, 0, 0.1, -0.04);
    }
    g.visible = false;
    camera.add(g);
    weapons[id] = g;
    return g;
  }
  ['crowbar', 'knife', 'wrench', 'pistol', 'deagle', 'mp5', 'mp5n', 'shot', 'tau', 'ak', 'm4', 'awp', 'rocket', 'mini'].forEach(weaponGroup);
  let shownWeapon = '';

  let lastFlash = 0;
  let lastMode = '';
  let lastNow = 0;
  let lastInfo = { calls: 0, triangles: 0, geometries: 0, textures: 0, programs: 0 };
  let lastW = 0;
  let lastH = 0;

  function resize() {
    const stage = document.getElementById('stage');
    if (!stage) return;
    const box = stage.getBoundingClientRect();
    const w = Math.max(2, Math.round(box.width));
    const h = Math.max(2, Math.round(box.height));
    if (w === lastW && h === lastH) return;
    lastW = w;
    lastH = h;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function rebuildWorld(view) {
    const grid = view.grid;
    if (!grid || !grid.length) return;
    const pal = palette(view.state.mode);
    const pos = [];
    const nrm = [];
    const col = [];
    const uv = [];
    const h = grid.length;
    const w = grid[0].length;
    pushBox(pos, nrm, col, uv, w * 0.5, -0.04, h * 0.5, w, 0.08, h, pal.floor, true, 0.55);
    pushBox(pos, nrm, col, uv, w * 0.5, WALL_H + 0.04, h * 0.5, w, 0.08, h, pal.ceil, true, 0.4);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const ch = grid[y][x];
        if (ch === 'D') continue;
        if (!solidChar(ch, view.doors, x, y) && ch !== 'C') continue;
        const color = ch === 'C' ? 0x8a5a30 : ch === '=' ? 0x8ea0b0 : ((x + y) & 1 ? pal.wall : pal.wall2);
        pushBox(pos, nrm, col, uv, x + 0.5, WALL_H * 0.5, y + 0.5, 1, WALL_H, 1, color, true, 1.15);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    if (worldMesh) {
      scene.remove(worldMesh);
      worldMesh.geometry.dispose();
    }
    worldMesh = new THREE.Mesh(geo, worldMat);
    scene.add(worldMesh);
    scene.fog = new THREE.Fog(pal.fog, 16, 34);
    scene.background = new THREE.Color(pal.fog);
    worldKey = view.state.mode + ':' + h + 'x' + w + ':' + view.doors.length;
    lastMode = view.state.mode;
  }

  function burstSparks(x, y, z, n) {
    for (let i = 0; i < n; i++) {
      const s = sparks[sparkAt++ % SPARK_N];
      s.life = 0.22;
      s.vx = (Math.random() - 0.5) * 2.4;
      s.vy = 0.6 + Math.random() * 1.6;
      s.vz = (Math.random() - 0.5) * 2.4;
      s.x = x;
      s.y = y;
      s.z = z;
    }
  }

  function placeDecal(x, y, z) {
    const d = decals[decalAt++ % DECAL_N];
    d.life = 6;
    d.x = x;
    d.y = y;
    d.z = z;
  }

  function syncDoors(view) {
    let n = 0;
    for (let i = 0; i < view.doors.length && n < 8; i++) {
      const door = view.doors[i];
      if (door.open) continue;
      setInstance(doorMesh, n++, door.x + 0.5, WALL_H * 0.5, door.y + 0.5, 1, 1, 1, 0);
    }
    hideRest(doorMesh, n, 8);
    doorMesh.count = Math.max(n, 0);
  }

  function paint(colors, i, hex) {
    _c.setHex(hex);
    colors[i * 3] = _c.r;
    colors[i * 3 + 1] = _c.g;
    colors[i * 3 + 2] = _c.b;
  }

  function syncEnemies(view) {
    _enemyList.length = 0;
    const now = Date.now();
    function take(ent) {
      if (!ent) return;
      if (ent.hp <= 0 && !(ent.deadAt && now - ent.deadAt < 650)) return;
      _enemyList.push(ent);
    }
    for (let i = 0; i < view.monsters.length; i++) take(view.monsters[i]);
    for (let i = 0; i < view.bots.length; i++) take(view.bots[i]);
    for (let i = 0; i < view.remotes.length; i++) take(view.remotes[i]);
    for (let i = 0; i < view.sentries.length; i++) take(view.sentries[i]);
    const n = Math.min(_enemyList.length, ENEMY_N);
    let arms = 0;
    let legs = 0;
    let crabLegs = 0;
    let humans = 0;
    let crabs = 0;
    let turrets = 0;
    camera.getWorldQuaternion(_camQ);
    for (let i = 0; i < n; i++) {
      const ent = _enemyList[i];
      const hurt = ent.hurtUntil && now < ent.hurtUntil;
      const flash = hurt && !view.reduceMotion;
      const col = flash ? 0xffffff : teamColor(ent);
      const limbs = flash ? 0xffffff : limbColor(ent);
      let ox = 0;
      let oz = 0;
      if (hurt && view.player) {
        const dx = ent.x - view.player.x;
        const dz = ent.y - view.player.y;
        const m = Math.hypot(dx, dz) || 1;
        ox = (dx / m) * 0.08;
        oz = (dz / m) * 0.08;
      }
      const yaw = view.player ? Math.atan2(view.player.x - ent.x, view.player.y - ent.y) : 0;
      const yOff = ent.hp <= 0 ? -0.2 : 0;
      const x = ent.x + ox;
      const z = ent.y + oz;
      const scale = 1.28;
      setFlat(shadowMesh, i, x, 0.02, z, 1.15, 1.15);
      _p.set(x, yOff + (ent.kind === 'headcrab' ? 0.42 : 1.05), z);
      _s.set(ent.kind === 'headcrab' ? 1.15 : 1.7, ent.kind === 'headcrab' ? 0.82 : 2.05, 1);
      _m.compose(_p, _camQ, _s);
      glowMesh.setMatrixAt(i, _m);
      paint(glowMesh.instanceColor.array, i, flash ? 0xffffff : col);
      if (ent.kind === 'headcrab') {
        paint(crabColors, crabs, col);
        setInstance(crabBody, crabs, x, yOff + 0.36, z, 0.92, 0.7, 0.92, yaw);
        const offs = [[0.46, 0.24, 0.95], [-0.46, 0.24, -0.95], [0.46, -0.24, 0.95], [-0.46, -0.24, -0.95]];
        for (let k = 0; k < 4; k++) {
          const p = yawOffset(x, z, offs[k][0], offs[k][1], yaw);
          paint(crabLegColors, crabLegs, limbs);
          setTilt(crabLeg, crabLegs++, p.x, yOff + 0.2, p.z, 1.2, 1.45, 1.2, yaw, 0.62, offs[k][2]);
        }
        crabs += 1;
      } else if (ent.kind === 'turret' || ent.kind === 'sentry') {
        paint(turretColors, turrets, col);
        paint(turretGunColors, turrets, 0x334155);
        setInstance(turretBase, turrets, x, yOff + 0.2, z, 1.15, 1.15, 1.15, yaw);
        const gun = yawOffset(x, z, 0, 0.22, yaw);
        setInstance(turretGun, turrets, gun.x, yOff + 0.4, gun.z, 1.15, 1.15, 1.15, yaw);
        turrets += 1;
      } else {
        paint(torsoColors, humans, col);
        paint(headColors, humans, flash ? 0xffffff : 0xffe0bd);
        setInstance(torsoMesh, humans, x, yOff + 0.92, z, scale, scale, scale, yaw);
        setInstance(headMesh, humans, x, yOff + 1.46, z, scale, scale, scale, yaw);
        const vis = yawOffset(x, z, 0, 0.16, yaw);
        setInstance(visorMesh, humans, vis.x, yOff + 1.46, vis.z, scale, scale, scale, yaw);
        const la = yawOffset(x, z, 0.34, 0, yaw);
        const ra = yawOffset(x, z, -0.34, 0, yaw);
        paint(armColors, arms, limbs);
        setInstance(armMesh, arms++, la.x, yOff + 0.88, la.z, scale, scale, scale, yaw);
        paint(armColors, arms, limbs);
        setInstance(armMesh, arms++, ra.x, yOff + 0.88, ra.z, scale, scale, scale, yaw);
        const ll = yawOffset(x, z, 0.13, 0, yaw);
        const rl = yawOffset(x, z, -0.13, 0, yaw);
        paint(legColors, legs, limbs);
        setInstance(legMesh, legs++, ll.x, yOff + 0.32, ll.z, scale, scale, scale, yaw);
        paint(legColors, legs, limbs);
        setInstance(legMesh, legs++, rl.x, yOff + 0.32, rl.z, scale, scale, scale, yaw);
        humans += 1;
      }
    }
    hideRest(shadowMesh, n, SHADOW_N);
    hideRest(glowMesh, n, ENEMY_N);
    glowMesh.instanceColor.needsUpdate = true;
    hideRest(torsoMesh, humans, ENEMY_N);
    hideRest(headMesh, humans, ENEMY_N);
    hideRest(visorMesh, humans, ENEMY_N);
    hideRest(armMesh, arms, ENEMY_N * 2);
    hideRest(legMesh, legs, ENEMY_N * 2);
    hideRest(crabBody, crabs, ENEMY_N);
    hideRest(crabLeg, crabLegs, ENEMY_N * 4);
    hideRest(turretBase, turrets, ENEMY_N);
    hideRest(turretGun, turrets, ENEMY_N);
    torsoMesh.instanceColor.needsUpdate = true;
    headMesh.instanceColor.needsUpdate = true;
    armMesh.instanceColor.needsUpdate = true;
    legMesh.instanceColor.needsUpdate = true;
    crabBody.instanceColor.needsUpdate = true;
    crabLeg.instanceColor.needsUpdate = true;
    turretBase.instanceColor.needsUpdate = true;
    turretGun.instanceColor.needsUpdate = true;
  }

  function syncProps(view) {
    let n = 0;
    function put(x, y, color, sy) {
      if (n >= PROP_N) return;
      _c.setHex(color);
      propMesh.instanceColor.setXYZ(n, _c.r, _c.g, _c.b);
      setInstance(propMesh, n, x, sy || 0.2, y, 1, 1, 1, 0);
      n += 1;
    }
    for (let i = 0; i < view.decals.length; i++) {
      const d = view.decals[i];
      put(d.x, d.y, d.kind === 'health' ? 0x3ddc6a : d.kind === 'suit' ? 0x4ab0ff : 0xcc3333, 0.18);
    }
    for (let i = 0; i < view.sites.length; i++) put(view.sites[i].x, view.sites[i].y, 0xff9900, 0.08);
    for (let i = 0; i < view.rockets.length; i++) put(view.rockets[i].x, view.rockets[i].y, 0xf0e080, 0.35);
    if (view.bomb && (view.bomb.planted || !view.bomb.carrier)) put(view.bomb.x, view.bomb.y, 0xff6600, 0.16);
    if (view.flags.red) put(view.flags.red.x, view.flags.red.y, 0xe02020, 0.55);
    if (view.flags.blue) put(view.flags.blue.x, view.flags.blue.y, 0x2060e8, 0.55);
    hideRest(propMesh, n, PROP_N);
    propMesh.instanceColor.needsUpdate = true;
  }

  function syncFx(dt) {
    for (let i = 0; i < SPARK_N; i++) {
      const s = sparks[i];
      if (s.life <= 0) {
        setInstance(sparkMesh, i, 0, -20, 0, 0, 0, 0, 0);
        continue;
      }
      s.life -= dt;
      s.x += s.vx * dt;
      s.y += s.vy * dt;
      s.z += s.vz * dt;
      s.vy -= 4 * dt;
      setInstance(sparkMesh, i, s.x, s.y, s.z, 1, 1, 1, 0);
    }
    sparkMesh.instanceMatrix.needsUpdate = true;
    for (let i = 0; i < DECAL_N; i++) {
      const d = decals[i];
      if (d.life <= 0) {
        setInstance(decalMesh, i, 0, -20, 0, 0, 0, 0, 0);
        continue;
      }
      d.life -= dt;
      setFlat(decalMesh, i, d.x, d.y, d.z, 1, 1);
    }
    decalMesh.instanceMatrix.needsUpdate = true;
  }

  function showWeapon(id) {
    if (shownWeapon === id) return;
    if (weapons[shownWeapon]) weapons[shownWeapon].visible = false;
    const next = weapons[id] || weapons.pistol;
    next.visible = true;
    shownWeapon = id;
  }

  function project(wx, wy, height) {
    const dx = wx - camera.position.x;
    const dz = wy - camera.position.z;
    if (dx * dx + dz * dz < 0.16) return null;
    _proj.set(wx, height == null ? 1.25 : height, wy);
    _proj.project(camera);
    if (_proj.z < -1 || _proj.z > 1) return null;
    const stage = document.getElementById('stage');
    const box = stage ? stage.getBoundingClientRect() : { width: lastW, height: lastH };
    return {
      x: (box.width * 0.5) * (_proj.x + 1),
      y: (box.height * 0.5) * (1 - _proj.y)
    };
  }

  function render() {
    if (document.hidden) return;
    const view = api();
    if (!view || !view.player || !view.grid.length) return;
    const now = performance.now();
    const dt = lastNow ? Math.min(0.05, (now - lastNow) / 1000) : 0.016;
    lastNow = now;

    const key = view.state.mode + ':' + view.grid.length + 'x' + view.grid[0].length + ':' + view.doors.length;
    if (key !== worldKey || lastMode !== view.state.mode) rebuildWorld(view);

    syncDoors(view);

    const p = view.player;
    let eye = view.crouch ? CROUCH_EYE : EYE;
    if (!view.reduceMotion) {
      eye += Math.sin(view.walkPhase) * 0.035;
      if (view.jumpT > 0) eye += 0.12 * (view.jumpT / 0.32);
    }
    camera.position.set(p.x, eye, p.y);
    camera.rotation.y = -p.ang - Math.PI / 2;
    let pitch = (view.pitch || 0) * Math.PI / 180;
    if (!view.reduceMotion) pitch -= view.recoil * 0.045;
    camera.rotation.x = pitch;
    camera.rotation.z = 0;
    lightPool.position.set(p.x, 0.03, p.y);

    const fov = view.scopeLevel === 2 ? 28 : view.scopeLevel === 1 ? 42 : 72;
    if (camera.fov !== fov) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }

    const bob = view.reduceMotion ? 0 : Math.sin(view.walkPhase) * 0.018;
    const kick = view.reduceMotion ? 0 : view.recoil * 0.05;
    showWeapon(view.gunId);
    const held = weapons[view.gunId] || weapons.pistol;
    held.position.set(0.34, -0.28 + bob - kick, -0.58 + kick);
    held.rotation.x = (view.gunId === 'crowbar' ? 0.18 : 0) + view.swing * 0.55;
    held.rotation.z = view.gunId === 'crowbar' ? -0.72 : 0;

    if (view.flash > lastFlash && !view.reduceMotion) {
      flashMat.opacity = 1;
      burstSparks(p.x + Math.cos(p.ang) * 0.7, eye - 0.1, p.y + Math.sin(p.ang) * 0.7, 4);
    }
    lastFlash = view.flash;
    flashMat.opacity = Math.max(0, flashMat.opacity - dt * 8);

    if (view.impacts.length > lastImpactN) {
      const mark = view.impacts[view.impacts.length - 1];
      burstSparks(mark.x, 1.1, mark.y, view.reduceMotion ? 2 : 6);
      placeDecal(mark.x, 0.03, mark.y);
    }
    lastImpactN = view.impacts.length;

    syncFx(dt);
    syncEnemies(view);
    syncProps(view);
    renderer.render(scene, camera);
    lastInfo = {
      calls: renderer.info.render.calls,
      triangles: renderer.info.render.triangles,
      geometries: renderer.info.memory.geometries,
      textures: renderer.info.memory.textures,
      programs: renderer.info.programs ? renderer.info.programs.length : 0
    };
  }

  resize();
  window.MONDO_FPS_3D = {
    active: true,
    fallback: false,
    render: render,
    resize: resize,
    project: project,
    info: function () { return lastInfo; }
  };
}
