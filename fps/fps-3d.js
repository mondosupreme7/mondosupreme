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

function api() {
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

function pushBox(pos, nrm, col, x, y, z, sx, sy, sz, color, shade) {
  const hx = sx * 0.5;
  const hy = sy * 0.5;
  const hz = sz * 0.5;
  const faces = [
    { n: [1, 0, 0], v: [[hx, -hy, -hz], [hx, -hy, hz], [hx, hy, hz], [hx, hy, -hz]], s: 0.82 },
    { n: [-1, 0, 0], v: [[-hx, -hy, hz], [-hx, -hy, -hz], [-hx, hy, -hz], [-hx, hy, hz]], s: 0.7 },
    { n: [0, 1, 0], v: [[-hx, hy, -hz], [hx, hy, -hz], [hx, hy, hz], [-hx, hy, hz]], s: 1 },
    { n: [0, -1, 0], v: [[-hx, -hy, hz], [hx, -hy, hz], [hx, -hy, -hz], [-hx, -hy, -hz]], s: 0.45 },
    { n: [0, 0, 1], v: [[-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]], s: 0.9 },
    { n: [0, 0, -1], v: [[hx, -hy, -hz], [-hx, -hy, -hz], [-hx, hy, -hz], [hx, hy, -hz]], s: 0.62 }
  ];
  _c.setHex(color);
  for (let f = 0; f < faces.length; f++) {
    const face = faces[f];
    const shadeMul = shade ? face.s : 1;
    const r = _c.r * shadeMul;
    const g = _c.g * shadeMul;
    const b = _c.b * shadeMul;
    const idx = [0, 1, 2, 0, 2, 3];
    for (let i = 0; i < 6; i++) {
      const p = face.v[idx[i]];
      pos.push(x + p[0], y + p[1], z + p[2]);
      nrm.push(face.n[0], face.n[1], face.n[2]);
      col.push(r, g, b);
    }
  }
}

function teamColor(ent) {
  if (!ent) return 0x4ade80;
  if (ent.kind === 'headcrab') return 0xeab308;
  if (ent.kind === 'turret' || ent.kind === 'sentry') return 0x94a3b8;
  if (ent.kind === 'shock') return 0x4ade80;
  if (ent.team === 'ct') return 0x3a74c4;
  if (ent.team === 't') return 0xd0843a;
  if (ent.team === 'red') return 0xd02828;
  if (ent.team === 'blue') return 0x2a62d0;
  return 0x4ade80;
}

function setInstance(mesh, i, x, y, z, sx, sy, sz, yaw) {
  _p.set(x, y, z);
  _e.set(0, yaw, 0);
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
  renderer.autoClear = true;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(72, 1, 0.08, 48);
  camera.rotation.order = 'YXZ';
  scene.add(camera);

  const worldMat = new THREE.MeshBasicMaterial({ vertexColors: true });
  let worldMesh = null;
  let worldKey = '';

  const doorGeo = new THREE.BoxGeometry(0.92, WALL_H, 0.12);
  const doorMat = new THREE.MeshBasicMaterial({ color: 0x6a5430 });
  const doorMesh = new THREE.InstancedMesh(doorGeo, doorMat, 8);
  doorMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  doorMesh.frustumCulled = false;
  scene.add(doorMesh);

  const bodyGeo = new THREE.BoxGeometry(0.42, 0.7, 0.28);
  const headGeo = new THREE.BoxGeometry(0.28, 0.28, 0.28);
  const gunGeo = new THREE.BoxGeometry(0.08, 0.08, 0.42);
  const enemyMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const bodyMesh = new THREE.InstancedMesh(bodyGeo, enemyMat, ENEMY_N);
  const headMesh = new THREE.InstancedMesh(headGeo, enemyMat, ENEMY_N);
  const gunMat = new THREE.MeshBasicMaterial({ color: 0x1f2937 });
  const gunMesh = new THREE.InstancedMesh(gunGeo, gunMat, ENEMY_N);
  bodyMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  headMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  gunMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  bodyMesh.frustumCulled = false;
  headMesh.frustumCulled = false;
  gunMesh.frustumCulled = false;
  scene.add(bodyMesh, headMesh, gunMesh);
  const bodyColors = new Float32Array(ENEMY_N * 3);
  const headColors = new Float32Array(ENEMY_N * 3);
  bodyMesh.instanceColor = new THREE.InstancedBufferAttribute(bodyColors, 3);
  headMesh.instanceColor = new THREE.InstancedBufferAttribute(headColors, 3);

  const propGeo = new THREE.BoxGeometry(0.28, 0.28, 0.28);
  const propMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const propMesh = new THREE.InstancedMesh(propGeo, propMat, PROP_N);
  propMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  propMesh.frustumCulled = false;
  propMesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(PROP_N * 3), 3);
  scene.add(propMesh);

  const sparkGeo = new THREE.SphereGeometry(0.045, 4, 3);
  const sparkMat = new THREE.MeshBasicMaterial({ color: 0xfff1a8 });
  const sparkMesh = new THREE.InstancedMesh(sparkGeo, sparkMat, SPARK_N);
  sparkMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  sparkMesh.frustumCulled = false;
  scene.add(sparkMesh);
  const sparks = [];
  for (let i = 0; i < SPARK_N; i++) sparks.push({ life: 0, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0 });
  let sparkAt = 0;

  const decalGeo = new THREE.PlaneGeometry(0.18, 0.18);
  const decalMat = new THREE.MeshBasicMaterial({ color: 0x1c1917, depthWrite: false });
  const decalMesh = new THREE.InstancedMesh(decalGeo, decalMat, DECAL_N);
  decalMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  decalMesh.frustumCulled = false;
  scene.add(decalMesh);
  const decals = [];
  for (let i = 0; i < DECAL_N; i++) decals.push({ life: 0, x: 0, y: 0, z: 0 });
  let decalAt = 0;
  let lastImpactN = 0;

  const shadowGeo = new THREE.CircleGeometry(0.28, 8);
  const shadowMat = new THREE.MeshBasicMaterial({ color: 0x020617, transparent: true, opacity: 0.35, depthWrite: false });
  const shadowMesh = new THREE.InstancedMesh(shadowGeo, shadowMat, SHADOW_N);
  shadowMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  shadowMesh.frustumCulled = false;
  scene.add(shadowMesh);

  const flashMat = new THREE.SpriteMaterial({ color: 0xfff7d6, transparent: true, opacity: 0, depthWrite: false });
  const flashSprite = new THREE.Sprite(flashMat);
  flashSprite.scale.set(0.28, 0.28, 0.28);
  flashSprite.position.set(0.22, -0.16, -0.72);
  camera.add(flashSprite);

  const gunGroup = new THREE.Group();
  const gunBodyMat = new THREE.MeshBasicMaterial({ color: 0x334155 });
  const gunBarrelMat = new THREE.MeshBasicMaterial({ color: 0x94a3b8 });
  const gunBody = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.1, 0.42), gunBodyMat);
  const gunBarrel = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.28), gunBarrelMat);
  gunBarrel.position.set(0, 0.03, -0.28);
  gunGroup.add(gunBody, gunBarrel);
  gunGroup.position.set(0.26, -0.24, -0.48);
  camera.add(gunGroup);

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
    const h = grid.length;
    const w = grid[0].length;
    pushBox(pos, nrm, col, w * 0.5, -0.04, h * 0.5, w, 0.08, h, pal.floor, true);
    pushBox(pos, nrm, col, w * 0.5, WALL_H + 0.04, h * 0.5, w, 0.08, h, pal.ceil, true);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const ch = grid[y][x];
        if (ch === 'D') continue;
        if (!solidChar(ch, view.doors, x, y) && ch !== 'C') continue;
        const color = ch === 'C' ? 0x8a5a30 : ch === '=' ? 0x8ea0b0 : ((x + y) & 1 ? pal.wall : pal.wall2);
        pushBox(pos, nrm, col, x + 0.5, WALL_H * 0.5, y + 0.5, 1, WALL_H, 1, color, true);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(nrm, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    if (worldMesh) {
      scene.remove(worldMesh);
      worldMesh.geometry.dispose();
    }
    worldMesh = new THREE.Mesh(geo, worldMat);
    scene.add(worldMesh);
    scene.fog = new THREE.Fog(pal.fog, 8, 22);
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

  function hideRest(mesh, from, total) {
    for (let i = from; i < total; i++) setInstance(mesh, i, 0, -20, 0, 0, 0, 0, 0);
    mesh.count = total;
    mesh.instanceMatrix.needsUpdate = true;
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
    for (let i = 0; i < n; i++) {
      const ent = _enemyList[i];
      const hurt = ent.hurtUntil && now < ent.hurtUntil;
      const flash = hurt && !view.reduceMotion;
      _c.setHex(flash ? 0xffffff : teamColor(ent));
      bodyColors[i * 3] = _c.r;
      bodyColors[i * 3 + 1] = _c.g;
      bodyColors[i * 3 + 2] = _c.b;
      _c.setHex(flash ? 0xffffff : (ent.kind === 'headcrab' ? 0xfacc15 : 0xe7c2a0));
      headColors[i * 3] = _c.r;
      headColors[i * 3 + 1] = _c.g;
      headColors[i * 3 + 2] = _c.b;
      let ox = 0;
      let oz = 0;
      if (hurt && view.player) {
        const dx = ent.x - view.player.x;
        const dz = ent.y - view.player.y;
        const m = Math.hypot(dx, dz) || 1;
        ox = (dx / m) * 0.08;
        oz = (dz / m) * 0.08;
      }
      let sx = 1;
      let sy = 1;
      let sz = 1;
      if (ent.kind === 'headcrab') { sx = 1.15; sy = 0.45; sz = 1.15; }
      else if (ent.kind === 'turret' || ent.kind === 'sentry') { sx = 0.9; sy = 0.7; sz = 0.9; }
      const yaw = view.player ? Math.atan2(view.player.x - ent.x, view.player.y - ent.y) : 0;
      const yOff = ent.hp <= 0 ? -0.2 : 0;
      setInstance(bodyMesh, i, ent.x + ox, yOff + 0.7 * sy, ent.y + oz, sx, sy, sz, yaw);
      setInstance(headMesh, i, ent.x + ox, yOff + 1.18 * sy, ent.y + oz, sx, sy, sz, yaw);
      setInstance(gunMesh, i, ent.x + ox + 0.18, yOff + 0.78 * sy, ent.y + oz + 0.22, sx, sy, sz, yaw);
      setFlat(shadowMesh, i, ent.x + ox, 0.02, ent.y + oz, sx, sz);
    }
    hideRest(bodyMesh, n, ENEMY_N);
    hideRest(headMesh, n, ENEMY_N);
    hideRest(gunMesh, n, ENEMY_N);
    hideRest(shadowMesh, n, SHADOW_N);
    bodyMesh.instanceColor.needsUpdate = true;
    headMesh.instanceColor.needsUpdate = true;
    bodyMesh.count = ENEMY_N;
    headMesh.count = ENEMY_N;
    gunMesh.count = ENEMY_N;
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

    const fov = view.scopeLevel === 2 ? 28 : view.scopeLevel === 1 ? 42 : 72;
    if (camera.fov !== fov) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }

    const bob = view.reduceMotion ? 0 : Math.sin(view.walkPhase) * 0.018;
    const kick = view.reduceMotion ? 0 : view.recoil * 0.05;
    gunGroup.position.set(0.26, -0.24 + bob - kick, -0.48 + kick);
    gunGroup.rotation.x = view.swing * 0.4;
    gunBodyMat.color.setHex(view.gunId === 'tau' ? 0xf59e0b : 0x334155);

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
    info: function () { return lastInfo; }
  };
}
