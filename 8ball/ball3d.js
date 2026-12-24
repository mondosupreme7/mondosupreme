/* 3D Mystic 8-Ball. Falls back silently when WebGL or Three.js is unavailable. */
const THREE_URL = '/vendor/three/r170/three.module.min.js?v=3';

const TUNE = {
  pixelRatioCap: 2,
  sphereSegs: 36,
  sphereRings: 28,
  particleCount: 28,
  shakeMs: 780,
  turnMs: 620,
  riseMs: 820,
  fadeMs: 280,
  bobAmp: 0.028,
  bobHz: 0.55,
  swirlIdle: 0.35,
  swirlShake: 2.4,
  inertiaDamp: 3.4,
  dragScale: 0.0085,
  swipeShakePx: 42,
  tapSlopPx: 10,
  maxDt: 0.05
};

function reduceMotion() {
  return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

function webglAvailable() {
  try {
    var canvas = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
  } catch (e) {
    return false;
  }
}

function wrapAnswer(ctx, text, maxWidth) {
  var words = String(text || '').split(/\s+/);
  var lines = [];
  var cur = '';
  for (var i = 0; i < words.length; i++) {
    var word = words[i];
    if (!word) continue;
    var next = cur ? cur + ' ' + word : word;
    if (ctx.measureText(next).width > maxWidth && cur) {
      lines.push(cur);
      cur = word;
    } else {
      cur = next;
    }
  }
  if (cur) lines.push(cur);
  return lines.slice(0, 4);
}

function makeEightTexture(THREE) {
  var canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  var ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, 512, 512);
  ctx.fillStyle = '#f3f4f6';
  ctx.beginPath();
  ctx.arc(256, 256, 236, 0, Math.PI * 2);
  ctx.fill();
  ctx.lineWidth = 18;
  ctx.strokeStyle = '#111827';
  ctx.stroke();
  ctx.fillStyle = '#111111';
  ctx.font = '700 280px Inter, "Segoe UI", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('8', 256, 272);
  var tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

function makeAnswerTexture(THREE) {
  var canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  var ctx = canvas.getContext('2d');
  var tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  function paint(text, tone) {
    ctx.clearRect(0, 0, 512, 512);
    ctx.fillStyle = tone === 'no' ? '#1e3a8a' : tone === 'maybe' ? '#1d4ed8' : '#1e40af';
    ctx.beginPath();
    ctx.moveTo(256, 28);
    ctx.lineTo(492, 484);
    ctx.lineTo(20, 484);
    ctx.closePath();
    ctx.fill();
    ctx.lineWidth = 18;
    ctx.strokeStyle = '#bfdbfe';
    ctx.stroke();
    ctx.fillStyle = '#f8fbff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    var size = 92;
    var lines;
    do {
      ctx.font = '700 ' + size + 'px Inter, "Segoe UI", sans-serif';
      lines = wrapAnswer(ctx, String(text || '').toUpperCase(), 250);
      size -= 4;
    } while (size > 64 && lines.length > 3);
    var start = 292 - (lines.length - 1) * (size + 16) * 0.5;
    for (var i = 0; i < lines.length; i++) {
      ctx.fillText(lines[i], 256, start + i * (size + 14), 300);
    }
    tex.needsUpdate = true;
  }
  paint('', 'yes');
  return { texture: tex, paint: paint, canvas: canvas };
}

function makeEnvScene(THREE) {
  var env = new THREE.Scene();
  var hemi = new THREE.HemisphereLight(0xf8fafc, 0x0b1220, 1.1);
  env.add(hemi);
  var key = new THREE.Mesh(
    new THREE.SphereGeometry(1.4, 12, 10),
    new THREE.MeshBasicMaterial({ color: 0xffffff })
  );
  key.position.set(-4, 5, 3);
  env.add(key);
  var fill = new THREE.Mesh(
    new THREE.SphereGeometry(1.1, 12, 10),
    new THREE.MeshBasicMaterial({ color: 0x93c5fd })
  );
  fill.position.set(5, 1, 2);
  env.add(fill);
  var rim = new THREE.Mesh(
    new THREE.SphereGeometry(0.9, 10, 8),
    new THREE.MeshBasicMaterial({ color: 0xfde68a })
  );
  rim.position.set(0, 3, -5);
  env.add(rim);
  var floor = new THREE.Mesh(
    new THREE.CircleGeometry(12, 20),
    new THREE.MeshBasicMaterial({ color: 0x1e293b })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -3;
  env.add(floor);
  return env;
}

function Ball3D(THREE, canvas, stage) {
  this.THREE = THREE;
  this.canvas = canvas;
  this.stage = stage;
  this.reduce = reduceMotion();
  this.running = false;
  this.raf = 0;
  this.lastNow = 0;
  this.needsFrame = true;
  this.mode = 'idle';
  this.modeT = 0;
  this.answerText = '';
  this.tone = 'yes';
  this.revealed = false;
  this.yaw = 0;
  this.pitch = 0.12;
  this.yawVel = 0;
  this.pitchVel = 0;
  this.dragging = false;
  this.pointerId = null;
  this.lastX = 0;
  this.lastY = 0;
  this.downX = 0;
  this.downY = 0;
  this.travel = 0;
  this.shakeQueued = false;
  this.hintOn = true;
  this.swirl = TUNE.swirlIdle;
  this.dieY = -0.42;
  this.dieOpacity = 0;
  this.liquidMix = 0;
  this._tmp = new THREE.Vector3();
  this._initRenderer();
  this._initScene();
  this._bind();
  this.resize();
  this.requestFrame();
}

Ball3D.prototype._initRenderer = function () {
  var THREE = this.THREE;
  this.renderer = new THREE.WebGLRenderer({
    canvas: this.canvas,
    antialias: true,
    alpha: true,
    stencil: true,
    powerPreference: 'high-performance'
  });
  this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, TUNE.pixelRatioCap));
  this.renderer.outputColorSpace = THREE.SRGBColorSpace;
  this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
  this.renderer.toneMappingExposure = 1.05;
  this.renderer.setClearColor(0x000000, 0);
};

Ball3D.prototype._initScene = function () {
  var THREE = this.THREE;
  this.scene = new THREE.Scene();
  this.camera = new THREE.PerspectiveCamera(32, 1, 0.1, 40);
  this.camera.position.set(0, 0.08, 4.15);
  this.camera.lookAt(0, 0, 0);

  var pmrem = new THREE.PMREMGenerator(this.renderer);
  var envScene = makeEnvScene(THREE);
  this.envRT = pmrem.fromScene(envScene, 0.04);
  this.scene.environment = this.envRT.texture;
  pmrem.dispose();

  this.scene.add(new THREE.AmbientLight(0x9fb4d0, 0.28));
  var key = new THREE.DirectionalLight(0xfff7ed, 1.35);
  key.position.set(-2.4, 3.2, 3.4);
  this.scene.add(key);
  var fill = new THREE.DirectionalLight(0xbfdbfe, 0.45);
  fill.position.set(3.2, 0.4, 2.2);
  this.scene.add(fill);
  var rim = new THREE.DirectionalLight(0xffffff, 0.7);
  rim.position.set(0.2, 1.6, -3.4);
  this.scene.add(rim);

  this.ball = new THREE.Group();
  this.scene.add(this.ball);

  var ballMat = new THREE.MeshPhysicalMaterial({
    color: 0x07090d,
    metalness: 0.18,
    roughness: 0.16,
    clearcoat: 1,
    clearcoatRoughness: 0.08,
    envMapIntensity: 1.35,
    reflectivity: 0.7
  });
  this.ballMat = ballMat;
  var sphere = new THREE.Mesh(new THREE.SphereGeometry(1, TUNE.sphereSegs, TUNE.sphereRings), ballMat);
  this.ball.add(sphere);

  this.eightTex = makeEightTexture(THREE);
  var eight = new THREE.Mesh(
    new THREE.CircleGeometry(0.38, 36),
    new THREE.MeshStandardMaterial({
      map: this.eightTex,
      roughness: 0.42,
      metalness: 0.02,
      envMapIntensity: 0.35
    })
  );
  eight.position.z = 1.004;
  this.eight = eight;
  this.ball.add(eight);

  this.windowGroup = new THREE.Group();
  this.windowGroup.position.z = -1.02;
  this.windowGroup.rotation.y = Math.PI;
  this.ball.add(this.windowGroup);

  var stencilMask = new THREE.MeshBasicMaterial({
    colorWrite: false,
    depthWrite: false,
    side: THREE.DoubleSide,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.AlwaysStencilFunc,
    stencilZPass: THREE.ReplaceStencilOp
  });
  this.mask = new THREE.Mesh(new THREE.CircleGeometry(0.5, 36), stencilMask);
  this.mask.position.z = 0.002;
  this.mask.renderOrder = 1;
  this.windowGroup.add(this.mask);

  var liquidMat = new THREE.MeshBasicMaterial({
    color: 0x08204a,
    transparent: true,
    opacity: 0.94,
    side: THREE.DoubleSide,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.EqualStencilFunc
  });
  this.liquidMat = liquidMat;
  this.liquid = new THREE.Mesh(new THREE.CircleGeometry(0.5, 36), liquidMat);
  this.liquid.position.z = 0.006;
  this.liquid.renderOrder = 2;
  this.windowGroup.add(this.liquid);

  this.answer = makeAnswerTexture(THREE);
  var dieMat = new THREE.MeshStandardMaterial({
    color: 0x2563eb,
    roughness: 0.28,
    metalness: 0.12,
    envMapIntensity: 0.8,
    transparent: true,
    opacity: 0,
    side: THREE.DoubleSide,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.EqualStencilFunc
  });
  this.dieMat = dieMat;
  this.die = new THREE.Mesh(new THREE.IcosahedronGeometry(0.28, 0), dieMat);
  this.die.position.set(0, -0.42, 0.02);
  this.die.renderOrder = 3;
  this.windowGroup.add(this.die);

  var faceMat = new THREE.MeshBasicMaterial({
    map: this.answer.texture,
    transparent: true,
    opacity: 0,
    depthWrite: false,
    side: THREE.DoubleSide,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.EqualStencilFunc
  });
  this.faceMat = faceMat;
  this.face = new THREE.Mesh(new THREE.PlaneGeometry(0.62, 0.62), faceMat);
  this.face.position.set(0, 0.0, 0.31);
  this.face.renderOrder = 4;
  this.windowGroup.add(this.face);

  var glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x93c5fd,
    metalness: 0,
    roughness: 0.06,
    transparent: true,
    opacity: 0.16,
    envMapIntensity: 1.1,
    side: THREE.DoubleSide,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.EqualStencilFunc
  });
  this.glass = new THREE.Mesh(new THREE.CircleGeometry(0.5, 36), glassMat);
  this.glass.position.z = 0.014;
  this.glass.renderOrder = 5;
  this.windowGroup.add(this.glass);

  var rimMesh = new THREE.Mesh(
    new THREE.RingGeometry(0.49, 0.58, 36),
    new THREE.MeshStandardMaterial({ color: 0x1f2937, roughness: 0.35, metalness: 0.4, side: THREE.DoubleSide })
  );
  rimMesh.position.z = 0.01;
  this.windowGroup.add(rimMesh);

  this._initParticles();

  var shadow = new THREE.Mesh(
    new THREE.CircleGeometry(0.92, 28),
    new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.28 })
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -1.18;
  this.shadow = shadow;
  this.scene.add(shadow);
};

Ball3D.prototype._initParticles = function () {
  var THREE = this.THREE;
  var count = TUNE.particleCount;
  this.pCount = count;
  this.pSeed = new Float32Array(count);
  this.pPos = new Float32Array(count * 3);
  for (var i = 0; i < count; i++) {
    this.pSeed[i] = i / count;
    this.pPos[i * 3] = 0;
    this.pPos[i * 3 + 1] = 0;
    this.pPos[i * 3 + 2] = 0.04;
  }
  var geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(this.pPos, 3));
  var mat = new THREE.PointsMaterial({
    color: 0x93c5fd,
    size: 0.028,
    transparent: true,
    opacity: 0.0,
    depthWrite: false,
    stencilWrite: true,
    stencilRef: 1,
    stencilFunc: THREE.EqualStencilFunc
  });
  this.pointsMat = mat;
  this.points = new THREE.Points(geo, mat);
  this.points.renderOrder = 3;
  this.windowGroup.add(this.points);
};

Ball3D.prototype._bind = function () {
  var self = this;
  this._onResize = function () { self.resize(); };
  this.ro = new ResizeObserver(this._onResize);
  this.ro.observe(this.stage);
  this.canvas.addEventListener('pointerdown', function (e) { self.onPointerDown(e); });
  this.canvas.addEventListener('pointermove', function (e) { self.onPointerMove(e); });
  this.canvas.addEventListener('pointerup', function (e) { self.onPointerUp(e); });
  this.canvas.addEventListener('pointercancel', function (e) { self.onPointerUp(e); });
  this.canvas.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      self.requestShake();
    }
  });
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) self.stopLoop();
    else self.requestFrame();
  });
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    var onMq = function () {
      self.reduce = mq.matches;
      self.requestFrame();
    };
    if (mq.addEventListener) mq.addEventListener('change', onMq);
  }
};

Ball3D.prototype.resize = function () {
  var w = Math.max(1, this.stage.clientWidth);
  var h = Math.max(1, this.stage.clientHeight);
  this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, TUNE.pixelRatioCap));
  this.renderer.setSize(w, h, false);
  this.camera.aspect = w / h;
  this.camera.updateProjectionMatrix();
  this.requestFrame();
};

Ball3D.prototype.hideHint = function () {
  if (!this.hintOn) return;
  this.hintOn = false;
  var hint = document.getElementById('swipeHint');
  if (hint) hint.classList.add('is-gone');
};

Ball3D.prototype.onPointerDown = function (event) {
  if (event.button != null && event.button !== 0) return;
  this.dragging = true;
  this.pointerId = event.pointerId;
  this.lastX = event.clientX;
  this.lastY = event.clientY;
  this.downX = event.clientX;
  this.downY = event.clientY;
  this.travel = 0;
  this.yawVel = 0;
  this.pitchVel = 0;
  try { this.canvas.setPointerCapture(event.pointerId); } catch (e) { /* capture optional */ }
  this.hideHint();
  this.requestFrame();
};

Ball3D.prototype.onPointerMove = function (event) {
  if (!this.dragging || event.pointerId !== this.pointerId) return;
  var dx = event.clientX - this.lastX;
  var dy = event.clientY - this.lastY;
  this.lastX = event.clientX;
  this.lastY = event.clientY;
  this.travel += Math.abs(dx) + Math.abs(dy);
  if (this.mode === 'shake' || this.mode === 'turn' || this.mode === 'rise') return;
  this.yaw += dx * TUNE.dragScale;
  this.pitch += dy * TUNE.dragScale;
  if (this.pitch > 0.7) this.pitch = 0.7;
  if (this.pitch < -0.55) this.pitch = -0.55;
  this.yawVel = dx * TUNE.dragScale * 18;
  this.pitchVel = dy * TUNE.dragScale * 18;
  this.requestFrame();
};

Ball3D.prototype.onPointerUp = function (event) {
  if (!this.dragging || (event && event.pointerId !== this.pointerId)) return;
  this.dragging = false;
  this.pointerId = null;
  var dist = Math.hypot((event ? event.clientX : this.lastX) - this.downX, (event ? event.clientY : this.lastY) - this.downY);
  if (dist >= TUNE.swipeShakePx || this.travel >= TUNE.swipeShakePx || dist <= TUNE.tapSlopPx) {
    this.requestShake();
  }
  this.requestFrame();
};

Ball3D.prototype.requestShake = function () {
  this.hideHint();
  this.yawVel = 0;
  this.pitchVel = 0;
  if (window.MONDO_BALL && typeof window.MONDO_BALL.shake === 'function') {
    window.MONDO_BALL.shake();
  }
};

Ball3D.prototype.showAnswer = function (text, tone, instant) {
  this.yawVel = 0;
  this.pitchVel = 0;
  this.answerText = text || '';
  this.tone = tone === 'no' || tone === 'maybe' ? tone : 'yes';
  this.answer.paint(this.answerText, this.tone);
  this.revealed = true;
  if (instant || this.reduce) {
    this.yaw = Math.PI;
    this.pitch = 0.04;
    this.dieY = -0.02;
    this.dieOpacity = 1;
    this.liquidMix = 1;
    this.mode = 'shown';
  } else {
    this.mode = 'turn';
    this.modeT = 0;
  }
  this.requestFrame();
};

Ball3D.prototype.playReveal = function (text, tone) {
  var self = this;
  this.yawVel = 0;
  this.pitchVel = 0;
  this.answerText = text || '';
  this.tone = tone === 'no' || tone === 'maybe' ? tone : 'yes';
  this.answer.paint(this.answerText, this.tone);
  this.revealed = false;
  this.dieOpacity = 0;
  this.dieY = -0.42;
  this.liquidMix = 0.2;
  if (this.reduce) {
    this.mode = 'fade';
    this.modeT = 0;
    this.yaw = Math.PI;
    this.pitch = 0.04;
  } else {
    this.mode = 'shake';
    this.modeT = 0;
    this.swirl = TUNE.swirlShake;
  }
  this.requestFrame();
  return new Promise(function (resolve) {
    self._revealResolve = resolve;
  });
};

Ball3D.prototype._finishReveal = function () {
  this.mode = 'shown';
  this.revealed = true;
  this.dieOpacity = 1;
  this.liquidMix = 1;
  if (this._revealResolve) {
    var done = this._revealResolve;
    this._revealResolve = null;
    done();
  }
};

Ball3D.prototype._updateParticles = function (dt, time) {
  var swirl = this.swirl;
  var mix = this.liquidMix;
  for (var i = 0; i < this.pCount; i++) {
    var seed = this.pSeed[i];
    var ang = seed * Math.PI * 2 + time * swirl * (0.6 + seed);
    var rad = 0.08 + (seed * 0.28);
    var y = -0.28 + ((seed * 1.7 + time * 0.12 * swirl) % 0.62);
    this.pPos[i * 3] = Math.cos(ang) * rad;
    this.pPos[i * 3 + 1] = y;
    this.pPos[i * 3 + 2] = 0.03 + Math.sin(ang * 1.3) * 0.01;
  }
  this.points.geometry.attributes.position.needsUpdate = true;
  this.pointsMat.opacity = mix * (this.reduce ? 0.18 : 0.55);
};

Ball3D.prototype.update = function (dt, now) {
  var t = now * 0.001;
  this.modeT += dt * 1000;
  var answering = this.mode === 'rise' || this.mode === 'fade' || this.mode === 'shown';
  if (answering) {
    this.yawVel = 0;
    this.pitchVel = 0;
    this.yaw += (Math.PI - this.yaw) * Math.min(1, dt * 10);
    if (Math.abs(this.yaw - Math.PI) < 0.002) this.yaw = Math.PI;
    this.pitch += (0.04 - this.pitch) * Math.min(1, dt * 10);
  } else if (!this.dragging && this.mode !== 'shake' && this.mode !== 'turn') {
    this.yaw += this.yawVel * dt;
    this.pitch += this.pitchVel * dt;
    var damp = Math.exp(-TUNE.inertiaDamp * dt);
    this.yawVel *= damp;
    this.pitchVel *= damp;
    if (this.pitch > 0.7) this.pitch = 0.7;
    if (this.pitch < -0.55) this.pitch = -0.55;
  }

  var wobbleX = 0;
  var wobbleY = 0;
  if (this.mode === 'shake' && !this.reduce) {
    var p = Math.min(1, this.modeT / TUNE.shakeMs);
    var mag = (1 - p) * 0.22;
    wobbleY = Math.sin(this.modeT * 0.045) * mag;
    wobbleX = Math.cos(this.modeT * 0.038) * mag * 0.55;
    this.swirl = TUNE.swirlShake * (1 - p) + TUNE.swirlIdle;
    if (p >= 1) {
      this.mode = 'turn';
      this.modeT = 0;
    }
  } else if (this.mode === 'turn') {
    var u = this.reduce ? 1 : Math.min(1, this.modeT / TUNE.turnMs);
    var ease = 1 - Math.pow(1 - u, 3);
    var target = Math.PI;
    var diff = target - this.yaw;
    while (diff > Math.PI) diff -= Math.PI * 2;
    while (diff < -Math.PI) diff += Math.PI * 2;
    this.yaw += diff * Math.min(1, ease * 0.18 + 0.08);
    this.pitch += (0.04 - this.pitch) * 0.12;
    this.liquidMix = Math.max(this.liquidMix, ease);
    if (u >= 1) {
      this.yaw = Math.PI;
      this.mode = this.reduce ? 'fade' : 'rise';
      this.modeT = 0;
    }
  } else if (this.mode === 'rise') {
    var r = Math.min(1, this.modeT / TUNE.riseMs);
    var er = 1 - Math.pow(1 - r, 3);
    this.dieY = -0.42 + er * 0.4;
    this.dieOpacity = er;
    this.liquidMix = 1;
    this.swirl = TUNE.swirlIdle + (1 - er) * 1.2;
    if (r >= 1) this._finishReveal();
  } else if (this.mode === 'fade') {
    var f = Math.min(1, this.modeT / TUNE.fadeMs);
    this.dieY = -0.02;
    this.dieOpacity = f;
    this.liquidMix = 1;
    this.yaw = Math.PI;
    if (f >= 1) this._finishReveal();
  } else if (this.mode === 'shown' && !this.reduce) {
    this.dieY = -0.02 + Math.sin(t * Math.PI * 2 * TUNE.bobHz) * TUNE.bobAmp;
    this.swirl += (TUNE.swirlIdle - this.swirl) * Math.min(1, dt * 2);
  } else {
    this.swirl += (TUNE.swirlIdle - this.swirl) * Math.min(1, dt * 2);
  }

  this.ball.rotation.y = this.yaw + wobbleY;
  this.ball.rotation.x = this.pitch + wobbleX;
  this.die.position.y = this.dieY;
  this.face.position.y = this.dieY + 0.06;
  this.die.rotation.y = t * (this.reduce ? 0 : 0.15);
  this.dieMat.opacity = this.dieOpacity;
  this.faceMat.opacity = this.dieOpacity;
  this.liquidMat.opacity = 0.55 + this.liquidMix * 0.37;
  this.eight.visible = this.liquidMix < 0.85;
  this._updateParticles(dt, t);

  var moving = this.dragging || Math.abs(this.yawVel) > 0.002 || Math.abs(this.pitchVel) > 0.002;
  var animating = this.mode === 'shake' || this.mode === 'turn' || this.mode === 'rise' || this.mode === 'fade';
  var bobbing = this.mode === 'shown' && !this.reduce;
  this.needsFrame = moving || animating || bobbing || this.liquidMix > 0.05;
};

Ball3D.prototype.render = function () {
  this.renderer.render(this.scene, this.camera);
};

Ball3D.prototype.tick = function (now) {
  var self = this;
  this.raf = 0;
  if (document.hidden) {
    this.running = false;
    return;
  }
  var dt = this.lastNow ? Math.min(TUNE.maxDt, (now - this.lastNow) / 1000) : 0.016;
  this.lastNow = now;
  this.update(dt, now);
  this.render();
  if (this.needsFrame) {
    this.raf = requestAnimationFrame(function (n) { self.tick(n); });
  } else {
    this.running = false;
  }
};

Ball3D.prototype.requestFrame = function () {
  var self = this;
  this.needsFrame = true;
  if (this.running || document.hidden) return;
  this.running = true;
  this.lastNow = 0;
  this.raf = requestAnimationFrame(function (n) { self.tick(n); });
};

Ball3D.prototype.stopLoop = function () {
  if (this.raf) cancelAnimationFrame(this.raf);
  this.raf = 0;
  this.running = false;
};

Ball3D.prototype.dispose = function () {
  this.stopLoop();
  if (this.ro) this.ro.disconnect();
  this.renderer.dispose();
};

async function start() {
  var stage = document.getElementById('ballStage');
  var canvas = document.getElementById('ballCanvas');
  var sphere = document.getElementById('sphere');
  if (!stage || !canvas) return;
  if (!webglAvailable()) return;
  var THREE;
  try {
    THREE = await import(THREE_URL);
  } catch (e) {
    return;
  }
  stage.hidden = false;
  document.body.classList.add('ball-webgl');
  if (sphere) sphere.hidden = true;
  var app;
  try {
    app = new Ball3D(THREE, canvas, stage);
  } catch (e) {
    stage.hidden = true;
    document.body.classList.remove('ball-webgl');
    if (sphere) sphere.hidden = false;
    return;
  }
  var shakeBall = document.getElementById('shakeBall');
  if (shakeBall) {
    shakeBall.addEventListener('click', function () {
      app.hideHint();
      app.requestShake();
    });
  }
  window.MONDO_BALL3D = {
    active: true,
    playReveal: function (text, tone) { return app.playReveal(text, tone); },
    showAnswer: function (text, tone, instant) { app.showAnswer(text, tone, instant); },
    app: app
  };
  document.dispatchEvent(new CustomEvent('mondo-ball3d-ready'));
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
else start();
