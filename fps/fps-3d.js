import * as THREE from '/vendor/three/r170/three.module.min.js?v=1';

const WALL_H = 2.4;
const EYE = 1.52;
const CROUCH_EYE = 1.08;
const SPARK_N = 32;
const DECAL_N = 24;
const ENEMY_N = 24;
const PROP_N = 32;

const _c = new THREE.Color();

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

function makeEnemyMesh() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(0.42, 0.7, 0.28),
    new THREE.MeshLambertMaterial({ color: 0x4ade80 })
  );
  body.position.y = 0.7;
  const head = new THREE.Mesh(
    new THREE.BoxGeometry(0.28, 0.28, 0.28),
    new THREE.MeshLambertMaterial({ color: 0xe7c2a0 })
  );
  head.position.y = 1.18;
  const gun = new THREE.Mesh(
    new THREE.BoxGeometry(0.08, 0.08, 0.42),
    new THREE.MeshLambertMaterial({ color: 0x1f2937 })
  );
  gun.position.set(0.18, 0.78, 0.22);
  g.add(body, head, gun);
  g.userData.body = body;
  g.userData.head = head;
  g.userData.gun = gun;
  g.visible = false;
  return g;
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

export function start() {
  const canvas = document.getElementById('view');
  if (!canvas) return;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: false, alpha: false, powerPreference: 'high-performance' });
  } catch (err) {
    window.MONDO_FPS_3D = { active: false, fallback: true };
    return;
  }
  if (!renderer.getContext()) {
    window.MONDO_FPS_3D = { active: false, fallback: true };
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = false;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(72, 1, 0.08, 48);
  camera.rotation.order = 'YXZ';
  scene.add(camera);

  const hemi = new THREE.HemisphereLight(0xdbeafe, 0x334155, 1.15);
  const sun = new THREE.DirectionalLight(0xfff4d6, 0.95);
  sun.position.set(4, 8, 2);
  const muzzleLight = new THREE.PointLight(0xffe0a0, 0, 6, 2);
  camera.add(hemi, sun, muzzleLight);
  muzzleLight.position.set(0.2, -0.1, -0.6);

  const worldMat = new THREE.MeshLambertMaterial({ vertexColors: true });
  let worldMesh = null;
  let worldKey = '';
  const doorMeshes = [];

  const enemyPool = [];
  for (let i = 0; i < ENEMY_N; i++) {
    const mesh = makeEnemyMesh();
    scene.add(mesh);
    enemyPool.push(mesh);
  }

  const propGeo = new THREE.BoxGeometry(0.28, 0.28, 0.28);
  const propPool = [];
  for (let i = 0; i < PROP_N; i++) {
    const mesh = new THREE.Mesh(propGeo, new THREE.MeshLambertMaterial({ color: 0xffffff }));
    mesh.visible = false;
    scene.add(mesh);
    propPool.push(mesh);
  }

  const sparkGeo = new THREE.SphereGeometry(0.045, 4, 4);
  const sparks = [];
  for (let i = 0; i < SPARK_N; i++) {
    const mesh = new THREE.Mesh(sparkGeo, new THREE.MeshBasicMaterial({ color: 0xfff1a8 }));
    mesh.visible = false;
    scene.add(mesh);
    sparks.push({ mesh: mesh, life: 0, vx: 0, vy: 0, vz: 0 });
  }
  let sparkAt = 0;

  const decalGeo = new THREE.PlaneGeometry(0.18, 0.18);
  const decals = [];
  for (let i = 0; i < DECAL_N; i++) {
    const mesh = new THREE.Mesh(decalGeo, new THREE.MeshBasicMaterial({ color: 0x1c1917, depthWrite: false }));
    mesh.visible = false;
    scene.add(mesh);
    decals.push({ mesh: mesh, life: 0 });
  }
  let decalAt = 0;
  let lastImpactN = 0;

  const flashMat = new THREE.SpriteMaterial({ color: 0xfff7d6, transparent: true, opacity: 0, depthWrite: false });
  const flashSprite = new THREE.Sprite(flashMat);
  flashSprite.scale.set(0.28, 0.28, 0.28);
  flashSprite.position.set(0.22, -0.16, -0.72);
  camera.add(flashSprite);

  const gunGroup = new THREE.Group();
  const gunBody = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.1, 0.42), new THREE.MeshLambertMaterial({ color: 0x334155 }));
  const gunBarrel = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.28), new THREE.MeshLambertMaterial({ color: 0x94a3b8 }));
  gunBarrel.position.set(0, 0.03, -0.28);
  gunGroup.add(gunBody, gunBarrel);
  gunGroup.position.set(0.26, -0.24, -0.48);
  camera.add(gunGroup);

  let lastFlash = 0;
  let lastMode = '';
  let lastDt = 0.016;
  let lastNow = 0;

  function resize() {
    const stage = document.getElementById('stage');
    if (!stage) return;
    const box = stage.getBoundingClientRect();
    const w = Math.max(2, Math.round(box.width));
    const h = Math.max(2, Math.round(box.height));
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

    while (doorMeshes.length) {
      const d = doorMeshes.pop();
      scene.remove(d);
      d.geometry.dispose();
      d.material.dispose();
    }
    for (let i = 0; i < view.doors.length; i++) {
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.92, WALL_H, 0.12),
        new THREE.MeshLambertMaterial({ color: 0x6a5430 })
      );
      scene.add(mesh);
      doorMeshes.push(mesh);
    }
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
      s.mesh.position.set(x, y, z);
      s.mesh.visible = true;
    }
  }

  function placeDecal(x, y, z) {
    const d = decals[decalAt++ % DECAL_N];
    d.life = 6;
    d.mesh.position.set(x, y, z);
    d.mesh.visible = true;
  }

  function syncEnemies(view) {
    const list = [];
    const now = Date.now();
    function take(ent) {
      if (!ent) return;
      if (ent.hp <= 0 && !(ent.deadAt && now - ent.deadAt < 650)) return;
      list.push(ent);
    }
    view.monsters.forEach(take);
    view.bots.forEach(take);
    view.remotes.forEach(take);
    view.sentries.forEach(take);
    for (let i = 0; i < enemyPool.length; i++) {
      const mesh = enemyPool[i];
      const ent = list[i];
      if (!ent) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;
      const hurt = ent.hurtUntil && now < ent.hurtUntil;
      const flash = hurt && !view.reduceMotion;
      const col = flash ? 0xffffff : teamColor(ent);
      mesh.userData.body.material.color.setHex(col);
      mesh.userData.head.material.color.setHex(flash ? 0xffffff : (ent.kind === 'headcrab' ? 0xfacc15 : 0xe7c2a0));
      let ox = 0;
      let oz = 0;
      if (hurt && view.player) {
        const dx = ent.x - view.player.x;
        const dz = ent.y - view.player.y;
        const m = Math.hypot(dx, dz) || 1;
        ox = (dx / m) * 0.08;
        oz = (dz / m) * 0.08;
      }
      if (ent.kind === 'headcrab') mesh.scale.set(1.15, 0.45, 1.15);
      else if (ent.kind === 'turret' || ent.kind === 'sentry') mesh.scale.set(0.9, 0.7, 0.9);
      else mesh.scale.set(1, 1, 1);
      mesh.position.set(ent.x + ox, ent.hp <= 0 ? -0.2 : 0, ent.y + oz);
      if (view.player) mesh.lookAt(view.player.x, mesh.position.y, view.player.y);
    }
  }

  function syncProps(view) {
    let n = 0;
    function put(x, y, color, sy) {
      if (n >= propPool.length) return;
      const mesh = propPool[n++];
      mesh.visible = true;
      mesh.material.color.setHex(color);
      mesh.position.set(x, sy || 0.2, y);
    }
    view.decals.forEach(function (d) {
      put(d.x, d.y, d.kind === 'health' ? 0x3ddc6a : d.kind === 'suit' ? 0x4ab0ff : 0xcc3333, 0.18);
    });
    view.sites.forEach(function (s) { put(s.x, s.y, 0xff9900, 0.08); });
    view.rockets.forEach(function (r) { put(r.x, r.y, 0xf0e080, 0.35); });
    if (view.bomb && (view.bomb.planted || !view.bomb.carrier)) put(view.bomb.x, view.bomb.y, 0xff6600, 0.16);
    if (view.flags.red) put(view.flags.red.x, view.flags.red.y, 0xe02020, 0.55);
    if (view.flags.blue) put(view.flags.blue.x, view.flags.blue.y, 0x2060e8, 0.55);
    for (let i = n; i < propPool.length; i++) propPool[i].visible = false;
  }

  function render() {
    const view = api();
    if (!view || !view.player || !view.grid.length) return;
    const now = performance.now();
    const dt = lastNow ? Math.min(0.05, (now - lastNow) / 1000) : 0.016;
    lastNow = now;
    lastDt = dt;

    const key = view.state.mode + ':' + view.grid.length + 'x' + view.grid[0].length + ':' + view.doors.length;
    if (key !== worldKey || lastMode !== view.state.mode) rebuildWorld(view);

    for (let i = 0; i < view.doors.length; i++) {
      const door = view.doors[i];
      const mesh = doorMeshes[i];
      if (!mesh) continue;
      mesh.visible = !door.open;
      mesh.position.set(door.x + 0.5, WALL_H * 0.5, door.y + 0.5);
    }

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
    gunBody.material.color.setHex(view.gunId === 'tau' ? 0xf59e0b : 0x334155);

    if (view.flash > lastFlash && !view.reduceMotion) {
      flashMat.opacity = 1;
      muzzleLight.intensity = 2.4;
      burstSparks(p.x + Math.cos(p.ang) * 0.7, eye - 0.1, p.y + Math.sin(p.ang) * 0.7, 4);
    }
    lastFlash = view.flash;
    flashMat.opacity = Math.max(0, flashMat.opacity - dt * 8);
    muzzleLight.intensity = Math.max(0, muzzleLight.intensity - dt * 10);

    if (view.impacts.length > lastImpactN) {
      const mark = view.impacts[view.impacts.length - 1];
      burstSparks(mark.x, 1.1, mark.y, view.reduceMotion ? 2 : 6);
      placeDecal(mark.x, 0.03, mark.y);
    }
    lastImpactN = view.impacts.length;

    for (let i = 0; i < SPARK_N; i++) {
      const s = sparks[i];
      if (s.life <= 0) {
        s.mesh.visible = false;
        continue;
      }
      s.life -= dt;
      s.mesh.position.x += s.vx * dt;
      s.mesh.position.y += s.vy * dt;
      s.mesh.position.z += s.vz * dt;
      s.vy -= 4 * dt;
    }
    for (let i = 0; i < DECAL_N; i++) {
      const d = decals[i];
      if (d.life <= 0) {
        d.mesh.visible = false;
        continue;
      }
      d.life -= dt;
      d.mesh.rotation.x = -Math.PI / 2;
    }

    syncEnemies(view);
    syncProps(view);
    renderer.render(scene, camera);
  }

  resize();
  window.MONDO_FPS_3D = {
    active: true,
    fallback: false,
    render: render,
    resize: resize
  };
}
