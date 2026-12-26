import * as THREE from '../vendor/three/r170/three.module.min.js?v=2';

const W = 360;
const H = 520;
const MAX_BRICKS = 48;
const CHUNK_CAP = 64;
const TRAIL_CAP = 36;
const BALL_CAP = 4;
const DROP_CAP = 12;
const SHOT_CAP = 8;
const FADE_MS = 220;
export const BOARD_TILT = 0.06;
export const CAM_LEAN = 0.02;

export const TUNE = {
  camFov: 46,
  camY: 640,
  camZ: 500,
  lookY: 0,
  lookZ: -6,
  brickH: 13,
  brickBevel: 1.6,
  paddleH: 10,
  ballR: 6,
  trailLife: 0.28,
  chunkLife: 0.72,
  shakeScale: 1.15
};

export function applyBreakerCamera(camera, aspect) {
  camera.fov = TUNE.camFov;
  camera.aspect = aspect;
  camera.near = 8;
  camera.far = 1800;
  camera.position.set(0, TUNE.camY, TUNE.camZ);
  camera.lookAt(0, TUNE.lookY, TUNE.lookZ);
  camera.rotateX(-CAM_LEAN);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  return camera;
}

export function projectBreakerPlayfield(width, height) {
  const camera = applyBreakerCamera(new THREE.PerspectiveCamera(), width / height);
  const board = new THREE.Group();
  board.rotation.x = BOARD_TILT;
  board.updateMatrixWorld(true);
  const points = {
    backLeft: [-W * 0.5, 0, -H * 0.5],
    backRight: [W * 0.5, 0, -H * 0.5],
    nearLeft: [-W * 0.5, 0, H * 0.5],
    nearRight: [W * 0.5, 0, H * 0.5],
    paddleLeftOuter: [-W * 0.5 + 4, TUNE.paddleH, H * 0.5 - 36 + 12],
    paddleLeftInner: [-W * 0.5 + 4 + 64, TUNE.paddleH, H * 0.5 - 36 + 12],
    paddleRightInner: [W * 0.5 - 4 - 64, TUNE.paddleH, H * 0.5 - 36 + 12],
    paddleRightOuter: [W * 0.5 - 4, TUNE.paddleH, H * 0.5 - 36 + 12]
  };
  const projected = {};
  Object.keys(points).forEach(key => {
    const p = points[key];
    const v = new THREE.Vector3(p[0], p[1], p[2]);
    board.localToWorld(v);
    v.project(camera);
    projected[key] = {
      x: (v.x * 0.5 + 0.5) * width,
      y: (-v.y * 0.5 + 0.5) * height
    };
  });
  return projected;
}

function hexColor(hex) {
  return new THREE.Color(hex || '#ffffff');
}

const BAR_TRACK = '#020617';
const BAR_WARN_FILL = '#f8fafc';
// Same mix the 2D bars use for the reduced-motion warning outline:
// mixHex('#e0f2fe', '#ffffff', 0.35).
export const BAR_WARN_OUTLINE = '#ebf7fe';
// 2.4 flashes per second stays under the 3-per-second limit.
export const BAR_PULSE_HZ = 2.4;
export const PADDLE_GLOW = 0.7;
export const PADDLE_GLOW_PULSE = 0.85;

export function breakerWarnWave(remain, motion, last) {
  if (!(remain > 0 && remain <= 2) || !motion) return 0;
  return 0.5 + 0.5 * Math.sin(((last || 0) / 1000) * BAR_PULSE_HZ * Math.PI * 2);
}

export function breakerPaddleGlow(wide, laser, motion, last) {
  const remain = wide > 0 && laser > 0 ? Math.min(wide, laser) : (wide > 0 ? wide : laser);
  const wave = breakerWarnWave(remain, motion, last);
  return PADDLE_GLOW + PADDLE_GLOW_PULSE * wave;
}

function mixHex(a, b, t) {
  const pa = parseInt(a.slice(1), 16);
  const pb = parseInt(b.slice(1), 16);
  const ch = s => Math.round(((pa >> s) & 255) + ((((pb >> s) & 255) - ((pa >> s) & 255)) * t));
  return '#' + [16, 8, 0].map(s => ch(s).toString(16).padStart(2, '0')).join('');
}

export function breakerBarStyle(remain, motion, last, base) {
  const warn = remain > 0 && remain <= 2;
  const wave = breakerWarnWave(remain, motion, last);
  const tall = 1 + (warn && motion ? 0.28 + 0.42 * wave : 0);
  let fill = base;
  let track = BAR_TRACK;
  if (warn && motion) fill = mixHex(base, BAR_WARN_FILL, 0.28 + 0.5 * wave);
  else if (warn) track = BAR_WARN_OUTLINE;
  return { warn: warn, wave: wave, tall: tall, fill: fill, track: track };
}

function makeBevelBrick(w, h, d, bevel) {
  const shape = new THREE.Shape();
  const hw = Math.max(0.05, w * 0.5 - bevel);
  const hd = Math.max(0.05, d * 0.5 - bevel);
  const r = Math.min(bevel, hw * 0.35, hd * 0.35);
  shape.moveTo(-hw + r, -hd);
  shape.lineTo(hw - r, -hd);
  shape.quadraticCurveTo(hw, -hd, hw, -hd + r);
  shape.lineTo(hw, hd - r);
  shape.quadraticCurveTo(hw, hd, hw - r, hd);
  shape.lineTo(-hw + r, hd);
  shape.quadraticCurveTo(-hw, hd, -hw, hd - r);
  shape.lineTo(-hw, -hd + r);
  shape.quadraticCurveTo(-hw, -hd, -hw + r, -hd);
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.2, h - bevel * 2),
    bevelEnabled: true,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelSegments: 1,
    curveSegments: 1
  });
  geo.rotateX(-Math.PI / 2);
  geo.computeVertexNormals();
  geo.center();
  return geo;
}

function makeBoardTexture() {
  const c = document.createElement('canvas');
  c.width = 360;
  c.height = 520;
  const g = c.getContext('2d');
  const bg = g.createLinearGradient(0, 0, 0, 520);
  bg.addColorStop(0, '#020617');
  bg.addColorStop(1, '#1e1b4b');
  g.fillStyle = bg;
  g.fillRect(0, 0, 360, 520);
  g.strokeStyle = 'rgba(99,102,241,.22)';
  g.lineWidth = 1;
  g.beginPath();
  for (let gx = 0; gx <= 360; gx += 20) {
    g.moveTo(gx + 0.5, 0);
    g.lineTo(gx + 0.5, 520);
  }
  for (let gy = 0; gy <= 520; gy += 22) {
    g.moveTo(0, gy + 0.5);
    g.lineTo(360, gy + 0.5);
  }
  g.stroke();
  for (let i = 0; i < 28; i++) {
    const sx = (i * 97) % 360;
    const sy = (i * 53) % 364;
    g.fillStyle = i % 4 === 0 ? '#e0e7ff' : '#312e81';
    g.fillRect(sx, sy, i % 4 === 0 ? 2 : 1, i % 4 === 0 ? 2 : 1);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 1;
  tex.needsUpdate = true;
  return tex;
}

function worldX(gx) { return gx - W * 0.5; }
function worldZ(gy) { return gy - H * 0.5; }

function detectWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl'));
  } catch {
    return false;
  }
}

export function webglAvailable() {
  return detectWebGL();
}

export function createBreaker3D(opts) {
  const host = opts && opts.host;
  const canvas2d = opts && opts.canvas2d;
  if (!host || !canvas2d || !detectWebGL()) return null;

  let renderer;
  const glCanvas = (opts && opts.glCanvas) || document.getElementById('screen3d');
  if (!glCanvas) return null;
  glCanvas.hidden = false;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: glCanvas,
      antialias: false,
      alpha: false,
      powerPreference: 'high-performance',
      stencil: false,
      depth: true
    });
  } catch {
    return null;
  }
  if (!renderer || !renderer.getContext()) {
    try { renderer && renderer.dispose(); } catch { /* ignore */ }
    return null;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.shadowMap.enabled = false;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#050010');
  scene.fog = new THREE.Fog('#050010', 980, 1500);

  const camera = applyBreakerCamera(new THREE.PerspectiveCamera(), 360 / 520);

  const board = new THREE.Group();
  board.rotation.x = BOARD_TILT;
  scene.add(board);

  const hemi = new THREE.HemisphereLight('#c7d2fe', '#0f172a', 0.72);
  const key = new THREE.DirectionalLight('#f8fafc', 0.85);
  key.position.set(-80, 220, 140);
  const rim = new THREE.DirectionalLight('#67e8f9', 0.35);
  rim.position.set(120, 80, -160);
  scene.add(hemi, key, rim);

  const boardTex = makeBoardTexture();
  const boardMat = new THREE.MeshStandardMaterial({
    map: boardTex,
    roughness: 0.82,
    metalness: 0.08,
    emissive: '#0b1228',
    emissiveIntensity: 0.35
  });
  const boardMesh = new THREE.Mesh(new THREE.BoxGeometry(W + 10, 6, H + 10), boardMat);
  boardMesh.position.y = -4;
  board.add(boardMesh);

  const wallMat = new THREE.MeshStandardMaterial({
    color: '#1e1b4b',
    emissive: '#312e81',
    emissiveIntensity: 0.45,
    roughness: 0.5,
    metalness: 0.2
  });
  const wallGeo = new THREE.BoxGeometry(6, 16, H + 10);
  const wallL = new THREE.Mesh(wallGeo, wallMat);
  const wallR = new THREE.Mesh(wallGeo, wallMat);
  wallL.position.set(-W * 0.5 - 4, 6, 0);
  wallR.position.set(W * 0.5 + 4, 6, 0);
  const backWall = new THREE.Mesh(new THREE.BoxGeometry(W + 16, 16, 6), wallMat);
  backWall.position.set(0, 6, -H * 0.5 - 4);
  board.add(wallL, wallR, backWall);

  const brickGeo = makeBevelBrick(1, 1, 1, 0.12);
  const brickMeshes = Object.create(null);
  const brickColors = ['#ff2bd6', '#39ff14', '#00e5ff', '#ffe14a', '#ff6a00', '#9b5cff'];
  const dummy = new THREE.Object3D();
  const hiddenScale = 0.0001;

  brickColors.forEach(color => {
    const mat = new THREE.MeshStandardMaterial({
      color: color,
      emissive: color,
      emissiveIntensity: 0.72,
      roughness: 0.28,
      metalness: 0.18
    });
    const mesh = new THREE.InstancedMesh(brickGeo, mat, MAX_BRICKS);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.frustumCulled = false;
    mesh.count = MAX_BRICKS;
    board.add(mesh);
    brickMeshes[color] = { mesh: mesh, used: 0 };
  });

  const paddleMat = new THREE.MeshStandardMaterial({
    color: '#38bdf8',
    emissive: '#0ea5e9',
    emissiveIntensity: 0.7,
    roughness: 0.25,
    metalness: 0.22
  });
  const paddleLaserMat = paddleMat.clone();
  paddleLaserMat.color = hexColor('#e879f9');
  paddleLaserMat.emissive = hexColor('#d946ef');
  const paddle = new THREE.Mesh(makeBevelBrick(1, 1, 1, 0.18), paddleMat);
  board.add(paddle);

  const wideTrackMat = new THREE.MeshBasicMaterial({ color: BAR_TRACK });
  const laserTrackMat = new THREE.MeshBasicMaterial({ color: BAR_TRACK });
  const wideMat = new THREE.MeshBasicMaterial({ color: '#4ade80' });
  const laserBarMat = new THREE.MeshBasicMaterial({ color: '#f0abfc' });
  const barGeo = new THREE.BoxGeometry(1, 3.4, 3.2);
  const wideTrack = new THREE.Mesh(barGeo, wideTrackMat);
  const wideFill = new THREE.Mesh(barGeo, wideMat);
  const laserTrack = new THREE.Mesh(barGeo, laserTrackMat);
  const laserFill = new THREE.Mesh(barGeo, laserBarMat);
  board.add(wideTrack, wideFill, laserTrack, laserFill);

  const ballGeo = new THREE.SphereGeometry(1, 12, 10);
  const ballMat = new THREE.MeshStandardMaterial({
    color: '#e0f2fe',
    emissive: '#7dd3fc',
    emissiveIntensity: 1.15,
    roughness: 0.18,
    metalness: 0.05
  });
  const balls = [];
  for (let i = 0; i < BALL_CAP; i++) {
    const mesh = new THREE.Mesh(ballGeo, ballMat);
    mesh.visible = false;
    board.add(mesh);
    balls.push(mesh);
  }

  const trailGeo = new THREE.SphereGeometry(1, 6, 5);
  const trailMat = new THREE.MeshBasicMaterial({
    color: '#93c5fd',
    transparent: true,
    opacity: 0.55,
    depthWrite: false
  });
  const trails = [];
  const trailState = [];
  for (let i = 0; i < TRAIL_CAP; i++) {
    const mesh = new THREE.Mesh(trailGeo, trailMat);
    mesh.visible = false;
    board.add(mesh);
    trails.push(mesh);
    trailState.push({ x: 0, y: 0, a: 0, r: 6 });
  }
  let trailHead = 0;

  const dropGeo = makeBevelBrick(16, 8, 16, 1.4);
  const dropMats = {
    wide: new THREE.MeshStandardMaterial({ color: '#4ade80', emissive: '#22c55e', emissiveIntensity: 0.8, roughness: 0.3 }),
    laser: new THREE.MeshStandardMaterial({ color: '#f0abfc', emissive: '#e879f9', emissiveIntensity: 0.8, roughness: 0.3 }),
    multi: new THREE.MeshStandardMaterial({ color: '#fde047', emissive: '#facc15', emissiveIntensity: 0.8, roughness: 0.3 })
  };
  const drops = [];
  for (let i = 0; i < DROP_CAP; i++) {
    const mesh = new THREE.Mesh(dropGeo, dropMats.multi);
    mesh.visible = false;
    board.add(mesh);
    drops.push(mesh);
  }

  const shotGeo = new THREE.BoxGeometry(3, 4, 14);
  const shotMat = new THREE.MeshBasicMaterial({ color: '#f0abfc' });
  const shots = [];
  for (let i = 0; i < SHOT_CAP; i++) {
    const mesh = new THREE.Mesh(shotGeo, shotMat);
    mesh.visible = false;
    board.add(mesh);
    shots.push(mesh);
  }

  const chunkGeo = new THREE.TetrahedronGeometry(3.2, 0);
  const chunkMeshes = [];
  const chunks = [];
  for (let i = 0; i < CHUNK_CAP; i++) {
    const mat = new THREE.MeshStandardMaterial({
      color: '#ffffff',
      emissive: '#ffffff',
      emissiveIntensity: 0.55,
      roughness: 0.35,
      metalness: 0.1
    });
    const mesh = new THREE.Mesh(chunkGeo, mat);
    mesh.visible = false;
    board.add(mesh);
    chunkMeshes.push(mesh);
    chunks.push({
      alive: false, x: 0, y: 0, z: 0,
      vx: 0, vy: 0, vz: 0,
      rx: 0, ry: 0, rz: 0,
      wx: 0, wy: 0, wz: 0,
      life: 0, max: 1
    });
  }
  let chunkCursor = 0;

  const fade = new Float32Array(MAX_BRICKS);
  const wasAlive = new Uint8Array(MAX_BRICKS);
  let lastLevel = -1;
  let lastBrickCount = 0;
  let trailAcc = 0;
  let cssW = 0;
  let cssH = 0;
  let disposed = false;
  const camBase = camera.position.clone();
  const look = new THREE.Vector3(0, TUNE.lookY, TUNE.lookZ);

  function hideBrickSlots() {
    brickColors.forEach(color => {
      const slot = brickMeshes[color];
      slot.used = 0;
      dummy.position.set(0, -999, 0);
      dummy.scale.set(hiddenScale, hiddenScale, hiddenScale);
      dummy.rotation.set(0, 0, 0);
      dummy.updateMatrix();
      for (let i = 0; i < MAX_BRICKS; i++) slot.mesh.setMatrixAt(i, dummy.matrix);
      slot.mesh.instanceMatrix.needsUpdate = true;
    });
  }
  hideBrickSlots();

  function spawnChunks(gx, gy, color, motion) {
    if (!motion) return;
    const n = 4;
    for (let i = 0; i < n; i++) {
      const c = chunks[chunkCursor];
      const mesh = chunkMeshes[chunkCursor];
      chunkCursor = (chunkCursor + 1) % CHUNK_CAP;
      const a = (i / n) * Math.PI * 2 + i * 0.37;
      c.alive = true;
      c.x = worldX(gx);
      c.y = TUNE.brickH * 0.6;
      c.z = worldZ(gy);
      c.vx = Math.cos(a) * (46 + i * 8);
      c.vy = 70 + i * 10;
      c.vz = Math.sin(a) * (46 + i * 8) + 28;
      c.rx = a;
      c.ry = a * 0.7;
      c.rz = a * 1.1;
      c.wx = 6 + i;
      c.wy = 8 - i;
      c.wz = 5 + i * 0.5;
      c.life = TUNE.chunkLife;
      c.max = TUNE.chunkLife;
      mesh.material.color.set(color || '#fff');
      mesh.material.emissive.set(color || '#fff');
      mesh.visible = true;
    }
  }

  function stepChunks(dt, motion) {
    for (let i = 0; i < CHUNK_CAP; i++) {
      const c = chunks[i];
      const mesh = chunkMeshes[i];
      if (!c.alive) {
        mesh.visible = false;
        continue;
      }
      c.life -= dt;
      if (c.life <= 0) {
        c.alive = false;
        mesh.visible = false;
        continue;
      }
      if (motion) {
        c.vy -= 280 * dt;
        c.x += c.vx * dt;
        c.y += c.vy * dt;
        c.z += c.vz * dt;
        c.rx += c.wx * dt;
        c.ry += c.wy * dt;
        c.rz += c.wz * dt;
        if (c.y < 2 && c.vy < 0) {
          c.y = 2;
          c.vy *= -0.28;
          c.vx *= 0.82;
          c.vz *= 0.82;
        }
      }
      mesh.visible = true;
      mesh.position.set(c.x, c.y, c.z);
      if (motion) mesh.rotation.set(c.rx, c.ry, c.rz);
      const s = Math.max(0.15, c.life / c.max);
      mesh.scale.setScalar(s);
    }
  }

  function syncBricks(bricks, motion, dt) {
    hideBrickSlots();
    const count = Math.min(MAX_BRICKS, bricks.length);
    if (count !== lastBrickCount) {
      for (let i = 0; i < MAX_BRICKS; i++) {
        wasAlive[i] = 0;
        fade[i] = 0;
      }
      lastBrickCount = count;
    }
    for (let i = 0; i < count; i++) {
      const b = bricks[i];
      const alive = !!b.alive;
      if (wasAlive[i] && !alive) {
        if (motion) spawnChunks(b.x + b.w * 0.5, b.y + b.h * 0.5, b.color, true);
        fade[i] = 1;
      }
      wasAlive[i] = alive ? 1 : 0;
      if (!alive && fade[i] > 0) {
        fade[i] = Math.max(0, fade[i] - dt / (FADE_MS / 1000));
      } else if (alive) {
        fade[i] = 0;
      }
      const show = alive || (!motion && fade[i] > 0);
      if (!show) continue;
      const slot = brickMeshes[b.color] || brickMeshes[brickColors[0]];
      const idx = slot.used++;
      if (idx >= MAX_BRICKS) continue;
      const fadeS = alive ? 1 : fade[i];
      dummy.position.set(worldX(b.x + b.w * 0.5), TUNE.brickH * 0.5, worldZ(b.y + b.h * 0.5));
      dummy.scale.set(b.w * fadeS, TUNE.brickH * fadeS, b.h * fadeS);
      dummy.rotation.set(0, 0, 0);
      dummy.updateMatrix();
      slot.mesh.setMatrixAt(idx, dummy.matrix);
    }
    brickColors.forEach(color => {
      brickMeshes[color].mesh.instanceMatrix.needsUpdate = true;
    });
  }

  function setBar(track, fill, px, py, pw, remain, yOff, last, motion, base) {
    const on = remain > 0;
    track.visible = on;
    fill.visible = on;
    if (!on) return;
    const frac = Math.max(0, Math.min(1, remain / 8));
    const style = breakerBarStyle(remain, motion, last, base);
    const z = worldZ(py + 20 + yOff);
    track.scale.set(pw, style.tall, 1);
    track.position.set(worldX(px + pw * 0.5), TUNE.paddleH + 3.4 + yOff, z);
    fill.scale.set(Math.max(0.04, pw * frac), style.tall * 1.04, 1.04);
    fill.position.set(worldX(px + (pw * frac) * 0.5), TUNE.paddleH + 3.4 + yOff, z);
    fill.material.color.set(style.fill);
    track.material.color.set(style.track);
  }

  function resize() {
    if (disposed) return;
    const rect = canvas2d.getBoundingClientRect();
    const w = Math.max(1, Math.round(rect.width || canvas2d.clientWidth || W));
    const h = Math.max(1, Math.round(rect.height || canvas2d.clientHeight || H));
    if (w === cssW && h === cssH) return;
    cssW = w;
    cssH = h;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    applyBreakerCamera(camera, w / h);
  }

  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => resize()) : null;
  if (ro) ro.observe(host);

  function setVisible(on) {
    glCanvas.hidden = !on;
    host.classList.toggle('breaker-3d', !!on);
    canvas2d.classList.toggle('breaker-hud', !!on);
    if (on) resize();
  }

  function render(view) {
    if (disposed) return;
    resize();
    camBase.set(0, TUNE.camY, TUNE.camZ);
    const motion = !!(view && view.motion);
    const dt = Math.min(0.033, (view && view.dt) || 0.016);
    const run = view && view.run;
    const phase = (view && view.phase) || 'attract';
    const last = (view && view.last) || 0;
    const bricks = run ? run.bricks : (view && view.attractBricks) || [];
    const level = run ? run.level : 1;
    if (level !== lastLevel) {
      lastLevel = level;
      lastBrickCount = 0;
    }
    syncBricks(bricks, motion, dt);
    stepChunks(dt, motion);

    const p = run ? run.paddle : {
      x: W / 2 - 32 + Math.sin(last / 450) * 50,
      y: H - 36,
      w: 64,
      laser: 0,
      wide: 0
    };
    paddle.material = p.laser > 0 ? paddleLaserMat : paddleMat;
    paddle.material.emissiveIntensity = breakerPaddleGlow(p.wide, p.laser, motion, last);
    paddle.scale.set(p.w, TUNE.paddleH, 12);
    paddle.position.set(worldX(p.x + p.w * 0.5), TUNE.paddleH * 0.5, worldZ(p.y + 6));
    if (run) {
      setBar(wideTrack, wideFill, p.x, p.y, p.w, p.wide, 0, last, motion, '#4ade80');
      setBar(laserTrack, laserFill, p.x, p.y, p.w, p.laser, p.wide > 0 ? 4.2 : 0, last, motion, '#f0abfc');
    } else {
      wideTrack.visible = wideFill.visible = laserTrack.visible = laserFill.visible = false;
    }

    const ballList = run ? run.balls : [{ x: W / 2, y: H - 100, r: 6, stuck: true }];
    for (let i = 0; i < BALL_CAP; i++) {
      const mesh = balls[i];
      const b = ballList[i];
      if (!b) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;
      mesh.position.set(worldX(b.x), TUNE.ballR + 1, worldZ(b.y));
      mesh.scale.setScalar(b.r || TUNE.ballR);
    }

    if (motion && run && phase === 'play') {
      trailAcc += dt;
      if (trailAcc >= 0.016) {
        trailAcc = 0;
        for (let bi = 0; bi < ballList.length; bi++) {
          const b = ballList[bi];
          if (!b || b.stuck) continue;
          const t = trailState[trailHead];
          trailHead = (trailHead + 1) % TRAIL_CAP;
          t.x = b.x;
          t.y = b.y;
          t.a = 1;
          t.r = b.r || 6;
        }
      }
    }
    for (let i = 0; i < TRAIL_CAP; i++) {
      const t = trailState[i];
      const mesh = trails[i];
      if (!motion || t.a <= 0) {
        t.a = 0;
        mesh.visible = false;
        continue;
      }
      t.a -= dt / TUNE.trailLife;
      mesh.visible = t.a > 0;
      mesh.position.set(worldX(t.x), TUNE.ballR, worldZ(t.y));
      mesh.scale.setScalar((t.r || 6) * 0.55 * Math.max(0.15, t.a));
    }

    const dropList = run ? run.drops : [];
    for (let i = 0; i < DROP_CAP; i++) {
      const mesh = drops[i];
      const d = dropList[i];
      if (!d) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;
      mesh.material = dropMats[d.type] || dropMats.multi;
      mesh.position.set(worldX(d.x), 8, worldZ(d.y));
      if (motion) mesh.rotation.y += dt * 2.4;
    }

    const shotList = run ? run.shots : [];
    for (let i = 0; i < SHOT_CAP; i++) {
      const mesh = shots[i];
      const s = shotList[i];
      if (!s) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;
      mesh.position.set(worldX(s.x), 8, worldZ(s.y - 7));
    }

    const shake = view && view.shake;
    if (motion && shake && (shake.x || shake.y)) {
      camera.position.set(
        camBase.x + shake.x * TUNE.shakeScale,
        camBase.y,
        camBase.z + shake.y * TUNE.shakeScale
      );
    } else {
      camera.position.copy(camBase);
    }
    camera.lookAt(look);
    camera.rotateX(-CAM_LEAN);

    renderer.render(scene, camera);
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    if (ro) ro.disconnect();
    host.classList.remove('breaker-3d');
    canvas2d.classList.remove('breaker-hud');
    renderer.dispose();
    boardTex.dispose();
    glCanvas.hidden = true;
  }

  setVisible(true);
  resize();

  return {
    canvas: glCanvas,
    render: render,
    resize: resize,
    setVisible: setVisible,
    dispose: dispose
  };
}
