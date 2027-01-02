[... earlier output omitted: 769 lines, 29301 characters dropped from the start ...]
    if (b.x < 10) b.x = W - 10;
    if (b.x > W - 10) b.x = 10;
  });
  visitors.forEach(v => {
    v.x += v.dir * 22 * sec;
    if (v.x < 30 || v.x > W - 30) v.dir *= -1;
    v.step = (v.step || 0) + dt;
  });
  balls.forEach(b => {
    b.vy += 280 * sec;
    b.x += b.vx * sec;
    b.y += b.vy * sec;
    if (b.y > FLOOR - b.r) { b.y = FLOOR - b.r; b.vy *= -0.62; b.vx *= 0.985; }
    if (b.x < b.r || b.x > W - b.r) { b.vx *= -1; b.x = clamp(b.x, b.r, W - b.r); }
  });
  snacks.forEach(s => {
    s.vy += 260 * sec;
    s.x += s.vx * sec;
    s.y += s.vy * sec;
    if (s.y > FLOOR - s.r) { s.y = FLOOR - s.r; s.vy *= -0.35; s.vx *= 0.8; }
    if (s.x < 8 || s.x > W - 8) s.vx *= -1;
  });
  if (play && play.type === 'catch') return stepCatch(dt);
  if (play && play.type === 'jump') return stepJump(dt);
  if (!pet || pet.gone || pet.vacation) return;
  const napping = pet.stage !== 'egg' && !pet.light && (pet.sleepy || nightNow());
  let goal = targetX;
  let speed = 46;
  if (alive() && !napping) {
    if (snacks.length) { goal = snacks[0].x; speed = 110; }
    else if (balls.length) { goal = balls[0].x; speed = 100; }
    else if (pet.happy > 60 && bugs.length && Math.random() < 0.01) goal = bugs[0].x;
    else if (clock > nextWander) {
      targetX = 40 + Math.random() * (W - 80);
      nextWander = clock + 1800 + Math.random() * 2200;
      goal = targetX;
    }
  }
  if (pet.stage === 'egg') {
    petX += Math.sin(clock / 180) * (reduceMotion ? 0 : 8) * sec;
    petY = FLOOR;
  } else if (napping) {
    petVy = 0;
    petY = FLOOR + 6;
    if (Math.random() < 0.02) bits.push({ x: petX + 16, y: petY - 50, vx: 8, vy: -18, life: 1.4, kind: 'zzz' });
  } else {
    const dir = Math.sign(goal - petX);
    if (Math.abs(goal - petX) > 6) {
      petX += dir * speed * sec;
      face = dir || face;
    }
    if (pet.happy > 72 && petY >= FLOOR - 1 && Math.floor(clock / 2400) !== Math.floor((clock - dt) / 2400)) petVy = -6.4;
    petVy += 18 * sec;
    petY += petVy * 42 * sec;
    if (petY > FLOOR) { petY = FLOOR; petVy = 0; }
  }
  petX = clamp(petX, 24, W - 24);
  if (lookUntil > performance.now()) face = lookX < petX ? -1 : 1;
  if (clock > nextBlink) { blinkUntil = clock + 140; nextBlink = clock + 2200 + Math.random() * 2000; }
  if (alive()) {
    snacks = snacks.filter(s => {
      if (Math.abs(s.x - petX) < 16 && Math.abs(s.y - (petY - 8)) < 20) {
        pet.hunger = Math.min(100, pet.hunger + 8);
        pet.happy = Math.min(100, pet.happy + 4);
        burst(s.x, s.y, 4, 'heart');
        tone(760, 0.05, 'square');
        if (performance.now() - careToastAt >= 1500) say('NOM');
        return false;
      }
      return true;
    });
    if (balls.length && Math.abs(balls[0].x - petX) < 18 && clock - lastCatch > 900) {
      lastCatch = clock;
      const ball = balls.shift();
      pet.happy = Math.min(100, pet.happy + 5);
      burst(ball.x, ball.y, 3, 'note');
      tone(640, 0.04);
      setTimeout(() => balls.push({ x: 60 + Math.random() * 80, y: 30, vx: 70, vy: 0, r: 9 }), 700);
    }
  }
}
function stepCatch(dt) {
  play.left -= dt;
  play.spawn -= dt;
  play.basket = clamp(play.basket, 20, W - 20);
  petX = play.basket;
  petY = FLOOR;
  if (play.spawn <= 0) {
    play.spawn = 700;
    play.items.push({ x: 20 + Math.random() * (W - 40), y: -10, vy: 70 + Math.random() * 40, kind: Math.random() < 0.5 ? 'pizza' : 'burger' });
  }
  play.items.forEach(it => { it.y += it.vy * dt / 1000; });
  play.items = play.items.filter(it => {
    if (it.y > FLOOR - 16 && Math.abs(it.x - play.basket) < 28) { play.score += 1; tone(800, 0.04); return false; }
    return it.y < H + 10;
  });
  if (play.left <= 0) finishPlay(play.score > 0, play.score);
}
function stepJump(dt) {
  play.run += dt;
  play.vy += 16 * dt / 1000;
  play.y += play.vy * 46 * dt / 1000;
  if (play.y > FLOOR) { play.y = FLOOR; play.vy = 0; }
  petX = 90;
  petY = play.y;
  play.spawn -= dt;
  if (play.spawn <= 0) {
    play.spawn = 1100;
    play.obs.push({ x: W + 10, kind: Math.random() < 0.5 ? 'wave' : 'bird', y: Math.random() < 0.5 ? FLOOR - 8 : FLOOR - 54 });
  }
  play.obs.forEach(o => { o.x -= 120 * dt / 1000; });
  play.obs = play.obs.filter(o => {
    const hit = o.x < petX + 18 && o.x > petX - 10 && Math.abs((o.y) - (petY - 16)) < 22;
    if (hit) { play.over = true; return false; }
    if (o.x < petX - 20 && !o.scored) { o.scored = true; play.passed += 1; }
    return o.x > -30;
  });
  if (play.over) finishPlay(false, play.passed);
  else if (play.passed >= 8) finishPlay(true, play.passed);
}
function sky() {
  const h = new Date().getHours();
  if (h >= 21 || h < 5) return ['#070b18', '#18244a'];
  if (h < 7 || h >= 18) return ['#ff8a3d', '#3558a6'];
  return ['#79c6ff', '#dff4ff'];
}
function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
function drawSky(x, y, w, h) {
  const colors = sky();
  const g = ctx.createLinearGradient(0, y, 0, y + h);
  g.addColorStop(0, colors[0]);
  g.addColorStop(1, colors[1]);
  ctx.fillStyle = g;
  ctx.fillRect(x, y, w, h);
  const hour = new Date().getHours();
  const night = hour >= 21 || hour < 5;
  ctx.fillStyle = night ? '#f4f1c8' : '#ffe14a';
  const sx = x + (night ? 18 : w - 28);
  const sy = y + 16;
  ctx.beginPath();
  ctx.arc(sx, sy, 10, 0, Math.PI * 2);
  ctx.fill();
  if (!night) {
    ctx.fillStyle = 'rgba(255,255,255,.85)';
    const drift = (clock / 40) % (w + 40);
    ctx.fillRect(x + drift - 20, y + 18, 26, 8);
    ctx.fillRect(x + drift - 10, y + 14, 16, 8);
  }
}
function drawRoom() {
  const room = pet.room || 'bedroom';
  if (room === 'matrix') {
    ctx.fillStyle = '#031006';
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = 'rgba(57,255,20,.25)';
    ctx.lineWidth = 1;
    for (let x = 0; x < W; x += 24) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = 0; y < H; y += 24) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.fillStyle = '#39ff14';
    ctx.font = '12px monospace';
    for (let i = 0; i < 18; i++) {
      const gy = ((clock / 8) + i * 36) % (H + 20) - 10;
      ctx.fillText(String.fromCharCode(48 + ((i + Math.floor(clock / 80)) % 10)), 12 + (i % 9) * 48, gy);
    }
    ctx.fillStyle = '#04200c';
    ctx.fillRect(0, FLOOR, W, H - FLOOR);
    return;
  }
  if (room === 'beach') {
    drawSky(0, 0, W, 150);
    const sea = ctx.createLinearGradient(0, 140, 0, 230);
    sea.addColorStop(0, '#7dd3fc');
    sea.addColorStop(1, '#0c4a6e');
    ctx.fillStyle = sea;
    ctx.fillRect(0, 140, W, 80);
    ctx.strokeStyle = 'rgba(255,255,255,.55)';
    ctx.lineWidth = 2;
    for (let i = 0; i < 5; i++) {
      const wx = (clock / 10 + i * 110) % (W + 60) - 30;
      const wy = 168 + Math.sin(clock / 180 + i) * 5;
      ctx.beginPath();
      ctx.moveTo(wx, wy);
      ctx.quadraticCurveTo(wx + 18, wy - 6, wx + 36, wy);
      ctx.stroke();
    }
    const sand = ctx.createLinearGradient(0, 210, 0, H);
    sand.addColorStop(0, '#fde68a');
    sand.addColorStop(1, '#d6b07a');
    ctx.fillStyle = sand;
    ctx.fillRect(0, 214, W, H - 214);
    const shipX = 280 + Math.sin(clock / 900) * 10;
    ctx.fillStyle = '#f8fafc';
    ctx.beginPath();
    ctx.moveTo(shipX, 148);
    ctx.lineTo(shipX + 86, 148);
    ctx.lineTo(shipX + 74, 164);
    ctx.lineTo(shipX + 12, 164);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = '#1e3a8a';
    ctx.fillRect(shipX + 28, 128, 22, 20);
    for (let win = 0; win < 5; win++) {
      ctx.fillStyle = '#fde68a';
      ctx.fillRect(shipX + 16 + win * 12, 152, 6, 4);
    }
    ctx.fillStyle = '#c2a06a';
    ctx.fillRect(0, FLOOR, W, H - FLOOR);
    return;
  }
  if (room === 'garden') {
    drawSky(0, 0, W, 150);
    ctx.fillStyle = '#2f6f4e';
    ctx.fillRect(0, 150, W, H - 150);
    ctx.fillStyle = '#6b3a1f';
    ctx.fillRect(0, 146, W, 6);
    for (let i = 0; i < 6; i++) {
      ctx.fillStyle = ['#ff4d6d', '#ffe14a', '#c86bff'][i % 3];
      ctx.beginPath();
      ctx.arc(30 + i * 78, 168, 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#246b32';
      ctx.fillRect(27 + i * 78, 174, 4, 16);
    }
    if ((new Date().getMinutes() % 20) < 8) {
      ctx.strokeStyle = 'rgba(180,220,255,.7)';
      for (let i = 0; i < 20; i++) {
        const rx = (i * 37 + clock / 3) % W;
        const ry = (i * 53 + clock / 2) % 200;
        ctx.beginPath();
        ctx.moveTo(rx, ry);
        ctx.lineTo(rx - 3, ry + 10);
        ctx.stroke();
      }
    }
    ctx.fillStyle = '#1d5a32';
    ctx.fillRect(0, FLOOR, W, H - FLOOR);
    return;
  }
  const wall = ctx.createLinearGradient(0, 0, 0, FLOOR);
  wall.addColorStop(0, '#3b0764');
  wall.addColorStop(1, '#6b4a86');
  ctx.fillStyle = wall;
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#c2a06a';
  ctx.fillRect(0, FLOOR - 8, W, H - FLOOR + 8);
  ctx.fillStyle = '#a16207';
  ctx.fillRect(0, FLOOR - 8, W, 4);
  ctx.fillStyle = '#7f1d1d';
  ctx.beginPath();
  ctx.ellipse(W / 2, FLOOR + 16, 78, 14, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#d7d0c4';
  ctx.fillRect(18, 150, 54, 28);
  ctx.fillStyle = '#9a3030';
  ctx.fillRect(18, 146, 54, 8);
  drawSky(300, 18, 150, 86);
  ctx.strokeStyle = '#f4f1c8';
  ctx.lineWidth = 4;
  ctx.strokeRect(300, 18, 150, 86);
  ctx.lineWidth = 1;
  ctx.fillStyle = '#202020';
  ctx.fillRect(16, 78, 78, 58);
  ctx.fillStyle = Math.floor(clock / 180) % 2 ? '#39ff14' : '#143d18';
  ctx.fillRect(22, 84, 66, 40);
  ctx.fillStyle = '#808080';
  ctx.fillRect(40, 136, 22, 8);
}
const ACCENT = {
  egg: '#e4c56a', eggCrack: '#e4c56a', blob: '#e8ff9a', kidchi: '#fff3a8', teenchi: '#dff6ff',
  chefchi: '#fffdf6', captainchi: '#ffd100', cyberchi: '#7af6ff', phantomchi: '#f4f4f4'
};
function spriteKey() {
  if (pet.species === 'egg' && (Date.now() - pet.eggStarted > HATCH_MS * 0.66)) return 'eggCrack';
  return SPRITES[pet.species] ? pet.species : 'blob';
}
function spriteRows(species) {
  return SPRITES[species] || SPRITES.blob;
}
function inkAt(rows, r, c) {
  return r >= 0 && c >= 0 && r < rows.length && c < rows[r].length && rows[r][c] !== ' ';
}
function headBox(rows) {
  let top = 0;
  while (top < rows.length && rows[top].indexOf('#') < 0 && rows[top].indexOf('+') < 0 && rows[top].indexOf('o') < 0) top++;
  if (top >= rows.length) top = 0;
  const line = rows[top] || '';
  let left = 0;
  let right = line.length - 1;
  while (left <= right && line[left] === ' ') left++;
  while (right >= left && line[right] === ' ') right--;
  if (right < left) { left = 0; right = Math.max(0, line.length - 1); }
  let eye = top;
  for (let r = 0; r < rows.length; r++) if (rows[r].indexOf('o') >= 0) { eye = r; break; }
  return { top, left, right, eye };
}
function drawSpritePixels(rows, scale, species, blink) {
  const fur = FUR[species] || FUR[species === 'eggCrack' ? 'egg' : 'blob'] || '#86efac';
  const accent = ACCENT[species] || '#fff8dc';
  const outline = species === 'egg' || species === 'eggCrack' ? '#6d5428' : '#10240f';
  let r, c, dy, dx;
  for (r = 0; r < rows.length; r++) {
    for (c = 0; c < rows[r].length; c++) {
      if (!inkAt(rows, r, c)) continue;
      for (dy = -1; dy <= 1; dy++) {
        for (dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          if (inkAt(rows, r + dy, c + dx)) continue;
          ctx.fillStyle = outline;
          ctx.fillRect((c + dx) * scale, (r + dy) * scale, scale, scale);
        }
      }
    }
  }
  for (r = 0; r < rows.length; r++) {
    for (c = 0; c < rows[r].length; c++) {
      const ch = rows[r][c];
      if (ch === ' ') continue;
      const px = c * scale;
      const py = r * scale;
      if (ch === 'o') {
        ctx.fillStyle = fur;
        ctx.fillRect(px, py, scale, scale);
        if (blink) {
          ctx.fillStyle = '#1a1208';
          ctx.fillRect(px, py + Math.floor(scale / 2), scale, Math.max(1, Math.floor(scale / 4)));
        } else {
          ctx.fillStyle = '#f7f3df';
          ctx.fillRect(px + 1, py + 1, scale - 2, scale - 2);
          const pupil = Math.max(1, Math.floor(scale * 0.4));
          ctx.fillStyle = '#1a1208';
          ctx.fillRect(px + Math.floor((scale - pupil) / 2), py + Math.floor((scale - pupil) / 2), pupil, pupil);
        }
      } else {
        ctx.fillStyle = ch === '+' ? accent : fur;
        ctx.fillRect(px, py, scale, scale);
      }
    }
  }
}
function drawCreature(x, y, scale, species, hat, flip, shiverOn) {
  const rows = spriteRows(species);
  const w = rows[0].length * scale;
  const h = rows.length * scale;
  const blink = !reduceMotion && clock < blinkUntil;
  const bob = reduceMotion ? 0 : ((Math.floor(clock / 280) % 2) ? -scale : 0);
  const shiver = !reduceMotion && shiverOn && species !== 'egg' && species !== 'eggCrack'
    ? ((Math.floor(clock / 40) % 2) ? scale : -scale) : 0;
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.translate(Math.round(x + shiver), Math.round(y + bob));
  ctx.scale(flip < 0 ? -1 : 1, 1);
  ctx.translate(-w / 2, -h);
  ctx.fillStyle = 'rgba(16,24,16,.28)';
  ctx.fillRect(Math.floor(w * 0.22), h - Math.max(2, Math.floor(scale / 2)), Math.floor(w * 0.56), Math.max(2, Math.floor(scale / 2)));
  drawSpritePixels(rows, scale, species, blink);
  drawHat(rows, scale, hat);
  ctx.restore();
}
function drawHat(rows, scale, hat) {
  if (!hat) return;
  const head = headBox(rows);
  const s = scale;
  const x = head.left * s;
  const y = head.top * s;
  const w = (head.right - head.left + 1) * s;
  if (hat === 'captain') {
    ctx.fillStyle = '#0b1d5e';
    ctx.fillRect(x, y - s, w, s);
    ctx.fillStyle = '#ffd100';
    ctx.fillRect(x - s, y, w + s * 2, Math.max(2, Math.floor(s * 0.7)));
  } else if (hat === 'chef') {
    ctx.fillStyle = '#fffdf6';
    ctx.fillRect(x + Math.floor(w / 2) - s, y - s * 3, s * 2, s * 2);
    ctx.fillRect(x, y - s, w, s);
  } else if (hat === 'shades') {
    ctx.fillStyle = '#141414';
    ctx.fillRect(x, head.eye * s + Math.floor(s * 0.2), w, Math.max(2, Math.floor(s * 0.7)));
  } else if (hat === 'party') {
    ctx.fillStyle = '#ff4d6d';
    ctx.fillRect(x + Math.floor(w / 2) - Math.floor(s / 2), y - s * 3, s, s);
    ctx.fillRect(x + s, y - s * 2, Math.max(s, w - s * 2), s);
    ctx.fillRect(x, y - s, w, s);
  } else if (hat === 'wizard') {
    ctx.fillStyle = '#5b2d9e';
    ctx.fillRect(x + Math.floor(w / 2) - Math.floor(s / 2), y - s * 4, s, s);
    ctx.fillRect(x + s, y - s * 3, Math.max(s, w - s * 2), s);
    ctx.fillRect(x, y - s * 2, w, s * 2);
    ctx.fillStyle = '#ffe14a';
    ctx.fillRect(x + Math.floor(w / 2), y - s * 3, Math.max(2, Math.floor(s * 0.4)), Math.max(2, Math.floor(s * 0.4)));
  } else if (hat === 'crown') {
    ctx.fillStyle = '#ffd100';
    ctx.fillRect(x, y - s, w, s);
    const points = 3;
    for (let i = 0; i < points; i++) {
      const px = x + Math.floor(i * (w - s) / (points - 1));
      ctx.fillRect(px, y - s * 2, s, s);
    }
  }
}
function drawBits() {
  bits.forEach(b => {
    ctx.globalAlpha = Math.max(0, b.life);
    if (b.kind === 'heart') {
      ctx.fillStyle = '#ff3b6b';
      ctx.font = '16px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
      ctx.fillText('♥', b.x, b.y);
    } else if (b.kind === 'note') {
      ctx.fillStyle = '#24185a';
      ctx.font = '16px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
      ctx.fillText('♪', b.x, b.y);
    } else if (b.kind === 'zzz') {
      ctx.fillStyle = '#24185a';
      ctx.font = 'bold 14px monospace';
      ctx.fillText('Zzz', b.x, b.y);
    } else if (b.kind === 'bubble') {
      ctx.strokeStyle = '#7fdfff';
      ctx.beginPath();
      ctx.arc(b.x, b.y, 5, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  });
}
function drawFood(s) {
  if (s.kind === 'burger') {
    ctx.fillStyle = '#c47a2c';
    ctx.fillRect(s.x - 7, s.y - 3, 14, 5);
    ctx.fillStyle = '#6b8f3a';
    ctx.fillRect(s.x - 6, s.y - 6, 12, 3);
    ctx.fillStyle = '#e0b060';
    ctx.fillRect(s.x - 7, s.y - 9, 14, 3);
  } else if (s.kind === 'cone') {
    ctx.fillStyle = '#f4d2e8';
    ctx.beginPath();
    ctx.arc(s.x, s.y - 4, 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#e0b060';
    ctx.fillRect(s.x - 3, s.y, 6, 7);
  } else {
    ctx.fillStyle = '#e23b3b';
    ctx.beginPath();
    ctx.arc(s.x, s.y, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffe14a';
    ctx.fillRect(s.x - 2, s.y - 2, 2, 2);
  }
}
function drawBubble(text, x, y) {
  ctx.fillStyle = '#fff';
  ctx.strokeStyle = '#1c2410';
  roundRect(x, y, text.length * 8 + 12, 18, 4);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#1c2410';
  ctx.font = '12px monospace';
  ctx.textAlign = 'left';
  ctx.fillText(text, x + 6, y + 13);
}
function drawScene() {
  drawRoom();
  if (!pet.light && pet.room === 'bedroom') {
    ctx.fillStyle = 'rgba(0,0,12,.45)';
    ctx.fillRect(0, 0, W, H);
  }
  visitors.forEach(v => {
    drawCreature(v.x, FLOOR - 8, 3, v.species || 'blob', '', v.dir);
    ctx.fillStyle = '#fff';
    ctx.font = '10px monospace';
    ctx.textAlign = 'center';
    ctx.fillText(String(v.name || '').slice(0, 8), v.x, FLOOR - 48);
  });
  bugs.forEach(b => {
    ctx.fillStyle = '#7a4bff';
    ctx.fillRect(b.x, b.y, 4, 3);
    ctx.fillStyle = 'rgba(180,220,255,.8)';
    const wing = Math.sin(b.t / 40) * 3;
    ctx.fillRect(b.x - 3, b.y - wing, 3, 2);
    ctx.fillRect(b.x + 4, b.y + wing, 3, 2);
  });
  balls.forEach(b => {
    ctx.fillStyle = '#ff4d6d';
    ctx.beginPath();
    ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fff';
    ctx.fillRect(b.x - 2, b.y - 3, 3, 3);
  });
  snacks.forEach(drawFood);
  if (pet.poops && pet.stage !== 'egg') {
    ctx.fillStyle = '#6b3e1e';
    for (let i = 0; i < pet.poops; i++) ctx.fillRect(16 + i * 16, FLOOR - 10, 8, 6);
  }
  const species = spriteKey();
  drawCreature(petX, petY, 5, species, pet.hat, face, !!(pet.sick || pet.clean < 32));
  if (alive() && pet.hunger < 34 && !(play && play.type)) {
    drawBubble(Math.floor(clock / 800) % 2 ? 'BURGER?' : 'PIZZA?', petX + 18, petY - 78);
  }
  if (note && performance.now() < noteUntil) drawBubble(note.slice(0, 16), 8, 8);
  drawBits();
  if (mode === 'stats') {
    ctx.fillStyle = 'rgba(248,244,216,.92)';
    ctx.fillRect(70, 40, 340, 150);
    ctx.strokeStyle = '#1c2410';
    ctx.strokeRect(70, 40, 340, 150);
    ctx.fillStyle = '#1c2410';
    ctx.font = '14px monospace';
    ctx.textAlign = 'left';
    const lines = [
      pet.name + ' the ' + (LABELS[pet.species] || pet.stage),
      ageText(pet) + '  ' + pet.weight + ' oz',
      'Hunger ' + pet.hunger + '%   Happy ' + pet.happy + '%',
      'Clean ' + pet.clean + '%' + (pet.sick ? '  SICK' : '  OK') + (pet.vacation ? '  SITTER' : ''),
      'B closes this card'
    ];
    lines.forEach((line, i) => ctx.fillText(line, 84, 68 + i * 22));
  }
  if (mode === 'feed') {
    drawBubble(feedPick === 'meal' ? 'MEAL  B OK' : 'TREAT  B OK', 160, 40);
  }
  if (play && play.type === 'catch') {
    ctx.fillStyle = '#24185a';
    ctx.fillRect(play.basket - 24, FLOOR - 6, 48, 6);
    play.items.forEach(drawFood);
    ctx.fillStyle = '#fff';
    ctx.font = '14px monospace';
    ctx.textAlign = 'left';
    ctx.fillText('SNACKS ' + play.score + '  ' + Math.ceil(play.left / 1000) + 's', 8, 24);
  }
  if (play && play.type === 'jump') {
    play.obs.forEach(o => {
      if (o.kind === 'wave') {
        ctx.fillStyle = '#1c6b9a';
        ctx.beginPath();
        ctx.arc(o.x, FLOOR - 4, 16, Math.PI, 0);
        ctx.fill();
      } else {
        ctx.fillStyle = '#f4f7fb';
        ctx.fillRect(o.x, o.y, 18, 8);
        ctx.fillRect(o.x + 14, o.y - 6, 8, 4);
      }
    });
    ctx.fillStyle = '#fff';
    ctx.font = '14px monospace';
    ctx.fillText('JUMP ' + play.passed + '/8', 8, 24);
  }
  if (play && play.type === 'mind') {
    drawBubble('IS IT ' + play.mid + '?', petX - 20, petY - 86);
    ctx.fillStyle = '#fff';
    ctx.font = '14px monospace';
    ctx.fillText(play.low + ' – ' + play.high + '   tries ' + play.guesses, 8, 24);
  }
  ctx.fillStyle = 'rgba(0,0,0,.55)';
  ctx.fillRect(0, H - 16, W, 16);
  ctx.fillStyle = '#ffe14a';
  ctx.font = '10px monospace';
  ctx.textAlign = 'left';
  MENU.forEach((id, i) => {
    ctx.fillStyle = i === sel && mode === 'pet' ? '#39ff14' : '#ffe14a';
    ctx.fillText(id.slice(0, 4).toUpperCase(), 6 + i * 42, H - 4);
  });
}
function paintBars() {
  const rows = [
    ['mHunger', pet.hunger, false],
    ['mHappy', pet.happy, false],
    ['mClean', pet.clean, false]
  ];
  rows.forEach(row => {
    const el = document.getElementById(row[0]);
    const num = document.getElementById(row[0] + 'N');
    if (!el) return;
    const value = clamp(row[1] | 0, 0, 100);
    el.style.width = value + '%';
    el.style.background = value < 30 ? '#c0392b' : value < 60 ? '#e0a106' : '#2f8f3a';
    if (num) num.textContent = value + '%';
  });
}
function moodPhrase(mood) {
  return ({
    joy: 'happy',
    nap: 'napping',
    shiver: 'shivering',
    hungry: 'hungry',
    chase: 'chasing',
    wander: 'wandering',
    sitter: 'with the sitter',
    catch: 'catching snacks',
    jump: 'jumping',
    mind: 'guessing',
    egg: 'an egg',
    gone: 'gone'
  })[mood] || mood;
}
function paintStatus() {
  const el = $('#status');
  if (canvas) {
    canvas.dataset.stage = pet.stage;
    canvas.dataset.species = pet.species;
    canvas.dataset.hunger = String(pet.hunger);
    canvas.dataset.happy = String(pet.happy);
    canvas.dataset.clean = String(pet.clean);
    canvas.dataset.room = pet.room;
    canvas.dataset.hat = pet.hat || 'none';
    canvas.dataset.mood = moodName();
    canvas.dataset.screen = play ? play.type : mode;
    canvas.dataset.fps = String(fps);
    canvas.dataset.light = pet.light ? 'on' : 'off';
    canvas.dataset.vacation = pet.vacation ? 'on' : 'off';
  }
  paintBars();
  const shell = $('#keychain');
  if (shell) shell.dataset.shell = pet.shell;
  if (!el) return;
  if (pet.gone) { el.textContent = pet.name + ' has gone. Press B for a new egg.'; return; }
  if (pet.stage === 'egg') {
    const left = Math.max(0, Math.ceil((HATCH_MS - (Date.now() - pet.eggStarted)) / 1000));
    el.textContent = 'An egg is warming up. About ' + left + ' seconds. Rub the egg to cheer it on.';
    return;
  }
  el.textContent = pet.name + ' the ' + (LABELS[pet.species] || pet.stage) + ' is ' + moodPhrase(moodName()) + '. Hunger ' + pet.hunger + '%. Happiness ' + pet.happy + '%. Clean ' + pet.clean + '%. ' + ageText(pet) + '.' + (pet.sick ? ' Sick.' : '') + (pet.vacation ? ' With the sitter.' : '');
}
let petTimer = 0, petDrawing = false, lastFrame = 0;
function frame(ts) {
  if (!petDrawing || document.hidden) { petDrawing = false; return; }
  const dt = Math.min(40, lastFrame ? ts - lastFrame : 16);
  lastFrame = ts;
  frames += 1;
  if (ts - fpsStamp > 1000) { fps = frames; frames = 0; fpsStamp = ts; }
  stepWorld(reduceMotion ? dt * 0.65 : dt);
  if (ctx && canvas) {
    if (window.MONDO_JUICE) window.MONDO_JUICE.sharpCanvas(canvas, W, H);
    else {
      var petDpr = 1;
      var petW = Math.round(W * petDpr);
      var petH = Math.round(H * petDpr);
      if (canvas.width !== petW || canvas.height !== petH) {
        canvas.width = petW;
        canvas.height = petH;
      }
      ctx.setTransform(petDpr, 0, 0, petDpr, 0, 0);
    }
    ctx.clearRect(0, 0, W, H);
    drawScene();
  }
  requestAnimationFrame(frame);
}
function startPetLoops() {
  if (document.hidden) {
    petDrawing = false;
    if (petTimer) { clearInterval(petTimer); petTimer = 0; }
    if (audioCtx && audioCtx.suspend) audioCtx.suspend();
    return;
  }
  if (!petTimer) petTimer = setInterval(tick, 400);
  if (!petDrawing) { petDrawing = true; lastFrame = 0; requestAnimationFrame(frame); }
}
function syncBanner() {
  const el = $('#syncBanner');
  if (el) el.hidden = !rulesBlocked;
}
function showBanner() { rulesBlocked = true; serverLive = false; syncBanner(); }
function hideBanner() { rulesBlocked = false; syncBanner(); }
function isDenied(err) {
  return /PERMISSION_DENIED|permission[-_ ]denied/i.test(String((err && err.code) || '') + ' ' + String((err && err.message) || ''));
}
function isAdminNow() { return !!(window.MONDO_MEMBER && window.MONDO_MEMBER.isOwner && window.MONDO_MEMBER.isOwner()); }
function syncVisitors() {
  const rows = Object.keys(remote).map(id => Object.assign({ id }, remote[id])).filter(r => r && r.name && r.id !== myUid);
  visitors = rows.slice(0, 4).map((r, i) => {
    const prev = visitors.filter(v => v.id === r.id)[0];
    return prev || { id: r.id, name: r.name, species: r.species || 'blob', x: 40 + i * 70, dir: i % 2 ? -1 : 1, step: 0 };
  });
}
function renderPark() {
  const list = $('#parkList');
  if (!list) return;
  let rows = [];
  if (serverLive && !rulesBlocked) {
    rows = Object.keys(remote).map(id => Object.assign({ id }, remote[id])).filter(r => r && r.name);
  } else {
    try {
      const mine = JSON.parse(localStorage.getItem(KEY + '.park'));
      if (mine && mine.name) rows = [mine];
    } catch { /* none */ }
  }
  rows.sort((a, b) => (b.t || 0) - (a.t || 0));
  syncVisitors();
  list.replaceChildren();
  if (!rows.length) {
    const empty = document.createElement('li');
    const span = document.createElement('span');
    span.textContent = 'No pets in the park yet.';
    empty.appendChild(span);
    list.appendChild(empty);
    return;
  }
  rows.forEach(r => {
    const li = document.createElement('li');
    const span = document.createElement('span');
    span.textContent = r.name + ' · ' + (LABELS[r.species] || r.stage || '') + ' · ' + (r.owner || '') + ' · ' + (r.age | 0) + 'd';
    if (window.MONDO_MEMBER && r.id) window.MONDO_MEMBER.adorn(span, r.id);
    li.appendChild(span);
    const actions = document.createElement('span');
    actions.className = 'park-actions';
    if (r.id && r.id !== myUid) {
      const wave = document.createElement('button');
      wave.type = 'button';
      wave.dataset.wave = r.id;
      wave.dataset.pname = r.name || 'Pet';
      wave.textContent = '👋 Wave';
      const treat = document.createElement('button');
      treat.type = 'button';
      treat.dataset.treat = r.id;
      treat.dataset.pname = r.name || 'Pet';
      treat.textContent = '🍓 Send Treat';
      actions.appendChild(wave);
      actions.appendChild(treat);
    }
    if (isOwner && r.id) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.remove = r.id;
      btn.textContent = 'Remove';
      actions.appendChild(btn);
    }
    li.appendChild(actions);
    list.appendChild(li);
  });
}
function listenPark() {
  if (listening || typeof firebase === 'undefined') return;
  listening = true;
  firebase.database().ref('pet/park').on('value', snap => {
    serverLive = true;
    hideBanner();
    remote = snap.val() || {};
    renderPark();
  }, err => {
    serverLive = false;
    if (isDenied(err)) showBanner();
    renderPark();
  });
  firebase.database().ref('pet/pings').limitToLast(20).on('child_added', snap => {
    if (!pingsReady) return;
    const v = snap.val() || {};
    if (!v || seenPing[snap.key]) return;
    seenPing[snap.key] = 1;
    if (v.to !== myUid) return;
    if (v.kind === 'treat') {
      pet.hunger = Math.min(100, pet.hunger + 12);
      pet.happy = Math.min(100, pet.happy + 8);
      dropSnack(80 + Math.random() * 200, 40, 'cone');
      say((v.name || 'A friend') + ' TREAT');
    } else {
      pet.happy = Math.min(100, pet.happy + 6);
      burst(petX, petY - 40, 6, 'heart');
      say((v.name || 'A friend') + ' WAVED');
    }
    save();
  });
  setTimeout(() => { pingsReady = true; }, 1600);
}
let parkPostQueued = false;
function flushParkPost() {
  if (!parkPostQueued) return;
  if (!myUid && !window.__mondoFirebaseFailed && firebaseStillPending()) return;
  if (!myUid && typeof window.mondoLoadFirebase === 'function' && !window.__mondoFirebaseFailed && !myUid) {
    // Auth listener has not stored the uid yet. Try again shortly, once.
    if (!flushParkPost.tries) flushParkPost.tries = 0;
    if (flushParkPost.tries < 20 && !myUid) {
      flushParkPost.tries += 1;
      setTimeout(flushParkPost, 150);
      return;
    }
  }
  parkPostQueued = false;
  flushParkPost.tries = 0;
  postPark();
}
function connectPet() {
  const c = window.MONDO_BOARD_CONFIG;
  if (typeof firebase === 'undefined' || !c || !c.apiKey || !c.databaseURL) return;
  try { if (!firebase.apps.length) firebase.initializeApp(c); } catch { return; }
  firebase.auth().onAuthStateChanged(async user => {
    if (!user) {
      isOwner = false;
      myUid = '';
      if (!window.MONDO_MEMBER) $('#ownerBtn').textContent = 'Owner sign in';
      try { await firebase.auth().signInAnonymously(); } catch { /* local pet still works */ }
      return;
    }
    myUid = user.uid;
    isOwner = isAdminNow();
    if (!connectPet.ownerListen) { connectPet.ownerListen = true; document.addEventListener('mondo-owner', function () { var on = isAdminNow(); if (on === isOwner) return; isOwner = on; if (!window.MONDO_MEMBER) $('#ownerBtn').textContent = isOwner ? 'Sign out' : 'Owner sign in'; renderPark(); }); }
    if (!window.MONDO_MEMBER) $('#ownerBtn').textContent = isOwner ? 'Sign out' : 'Owner sign in';
    listenPark();
    renderPark();
    flushParkPost();
  });
}
async function postPark() {
  const name = cleanName($('#petName').value) || pet.name;
  const owner = cleanName($('#ownerName').value) || pet.owner;
  if (!/^[A-Za-z0-9]/.test(name) || !/^[A-Za-z0-9]/.test(owner)) { toast('Use a name that starts with a letter or number'); return; }
  pet.name = name;
  pet.owner = owner;
  save();
  const snap = { name, owner, stage: pet.stage, species: pet.species, age: ageDays(pet), shell: pet.shell, t: Date.now() };
  try { localStorage.setItem(KEY + '.park', JSON.stringify(snap)); } catch { /* ignore */ }
  if (!serverLive || rulesBlocked) renderPark();
  if (firebaseStillPending() || (typeof window.mondoLoadFirebase === 'function' && window.__mondoFirebaseReady && !myUid && !window.__mondoFirebaseFailed)) {
    parkPostQueued = true;
    toast('Saving to the Pet Park…');
    if (typeof window.mondoWhenAuthed === 'function') {
      window.mondoWhenAuthed().then(function () { flushParkPost(); }, function () {
        window.__mondoFirebaseFailed = true;
        flushParkPost();
      });
    }
    return;
  }
  if (!myUid || typeof firebase === 'undefined' || !firebase.apps.length) {
    toast('Saved on this device. The Pet Park opens when Firebase rules are published.');
    renderPark();
    return;
  }
  const wait = 8200 - (Date.now() - lastPost);
  if (lastPost && wait > 0) await new Promise(r => setTimeout(r, wait));
  const updates = {};
  updates['pet/park/' + myUid] = {
    name, owner, stage: pet.stage, species: pet.species, age: ageDays(pet), shell: pet.shell,
    author: myUid, t: firebase.database.ServerValue.TIMESTAMP
  };
  updates['pet/rate/' + myUid] = firebase.database.ServerValue.TIMESTAMP;
  try {
    await firebase.database().ref().update(updates);
    lastPost = Date.now();
    toast('Shown in the Pet Park');
  } catch (err) {
    if (isDenied(err)) { showBanner(); toast('Saved on this device. The Pet Park opens when Firebase rules are published.'); }
    else toast('Could not update the park. Your pet is still saved here.');
    renderPark();
  }
}
async function postPing(to, kind, theirName) {
  unlockSound();
  const label = theirName || 'that pet';
  if (kind === 'wave') {
    burst(120, 80, 5, 'heart');
    say('WAVED');
    toast('You waved at ' + label);
  } else {
    dropSnack(160, 50, 'cone');
    say('TREAT SENT');
    toast('Treat sent to ' + label);
  }
  if (!myUid || typeof firebase === 'undefined' || !firebase.apps.length || rulesBlocked) return;
  const wait = 8200 - (Date.now() - lastPost);
  if (lastPost && wait > 0) await new Promise(r => setTimeout(r, wait));
  const name = cleanName(pet.name) || 'Pip';
  if (!/^[A-Za-z0-9]/.test(name)) return;
  const ref = firebase.database().ref('pet/pings').push();
  const updates = {};
  updates['pet/pings/' + ref.key] = {
    kind, from: myUid, to, name, at: firebase.database.ServerValue.TIMESTAMP
  };
  updates['pet/rate/' + myUid] = firebase.database.ServerValue.TIMESTAMP;
  try {
    await firebase.database().ref().update(updates);
    lastPost = Date.now();
  } catch (err) {
    if (isDenied(err)) showBanner();
  }
}
function setShell(id) {
  if (!/^(purple|blue|pink|green|yellow)$/.test(id)) return;
  pet.shell = id;
  document.querySelectorAll('.shells [data-shell]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.shell === id)));
  save();
  paintStatus();
}
function bootWorld() {
  balls = [{ x: 70, y: 40, vx: 90, vy: 10, r: 9 }];
  bugs = [
    { x: 80, y: 70, vx: 12, t: 0 },
    { x: 200, y: 50, vx: -8, t: 40 },
    { x: 360, y: 90, vx: 10, t: 80 }
  ];
}
function init() {
  canvas = $('#lcd');
  ctx = canvas.getContext('2d', { alpha: false });
  reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  pet = load();
  bindAwayDialog();
  catchUp();
  save();
  bootWorld();
  const year = $('#yr');
  if (year) year.textContent = String(new Date().getFullYear());
  $('#petName').value = pet.name;
  $('#ownerName').value = pet.owner;
  setShell(pet.shell);
  setRoom(pet.room);
  document.querySelectorAll('button[data-hat]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.hat === pet.hat)));
  $('#btnA').onclick = onA;
  $('#btnB').onclick = onB;
  $('#btnC').onclick = onC;
  document.querySelectorAll('[data-act]').forEach(b => b.addEventListener('click', () => act(b.dataset.act)));
  document.querySelectorAll('.shells [data-shell]').forEach(b => b.addEventListener('click', () => setShell(b.dataset.shell)));
  document.querySelectorAll('button[data-room]').forEach(b => b.addEventListener('click', () => setRoom(b.dataset.room)));
  document.querySelectorAll('button[data-hat]').forEach(b => b.addEventListener('click', () => setHat(b.dataset.hat)));
  document.querySelectorAll('[data-game]').forEach(b => b.addEventListener('click', () => startPlay(b.dataset.game)));
  const exit = $('#gameExit');
  if (exit) exit.onclick = () => { const pick = $('#gamePick'); if (pick) pick.hidden = true; };
  $('#padLeft').onclick = () => {
    if (play && play.type === 'mind') mindAnswer('lower');
    else if (play && play.type === 'catch') play.basket -= 28;
    else onA();
  };
  $('#padRight').onclick = () => {
    if (play && play.type === 'mind') mindAnswer('higher');
    else if (play && play.type === 'catch') play.basket += 28;
    else onB();
  };
  const jump = $('#padJump');
  if (jump) jump.onclick = () => {
    if (play && play.type === 'mind') mindAnswer('same');
    else jumpPet();
  };
  canvas.addEventListener('pointerdown', onPointerDown);
  canvas.addEventListener('pointermove', onPointerMove);
  $('#nameForm').addEventListener('submit', e => { e.preventDefault(); postPark(); });
  $('#petName').addEventListener('change', () => { const n = cleanName($('#petName').value); if (n) { pet.name = n; save(); paintStatus(); } });
  $('#ownerName').addEventListener('change', () => { const n = cleanName($('#ownerName').value); if (n) { pet.owner = n; save(); } });
  $('#soundBtn').onclick = () => {
    userMuted = soundOn;
    soundOn = !soundOn;
    userMuted = !soundOn;
    $('#soundBtn').textContent = soundOn ? 'Mute' : 'Sound';
    $('#soundBtn').setAttribute('aria-pressed', soundOn ? 'true' : 'false');
    if (soundOn) { unlockSound(); tone(660, 0.06); }
  };
  $('#ownerBtn').onclick = () => {
    if (typeof firebase === 'undefined' || !firebase.apps || !firebase.apps.length) { toast('Shared sign-in is not available yet'); return; }
    const user = firebase.auth().currentUser;
    if (isAdminNow()) { firebase.auth().signOut(); return; }
    $('#ownerError').hidden = true;
    $('#ownerPass').value = '';
        $('#ownerDialog').showModal();
  };
  $('#ownerCancel').onclick = () => $('#ownerDialog').close();
  $('#ownerForm').addEventListener('submit', async e => {
    e.preventDefault();
    $('#ownerError').hidden = true;
    try {
      await firebase.auth().signInWithEmailAndPassword($('#ownerEmail').value.trim(), $('#ownerPass').value);
      $('#ownerPass').value = '';
      $('#ownerDialog').close();
    } catch (err) {
      $('#ownerPass').value = '';
      const code = String(err && err.code || '');
      $('#ownerError').textContent = /invalid-credential|wrong-password|user-not-found/.test(code) ? 'That email or password is wrong.' : 'Could not sign in.';
      $('#ownerError').hidden = false;
    }
  });
  $('#parkList').addEventListener('click', async e => {
    const wave = e.target.closest('[data-wave]');
    const treat = e.target.closest('[data-treat]');
    const remove = e.target.closest('[data-remove]');
    if (wave) return postPing(wave.dataset.wave, 'wave', wave.dataset.pname);
    if (treat) return postPing(treat.dataset.treat, 'treat', treat.dataset.pname);
    if (!remove || !isOwner) return;
    const id = remove.dataset.remove;
    if (!id || !confirm('Remove this pet from the park?')) return;
    try { await firebase.database().ref('pet/park/' + id).remove(); toast('Removed'); }
    catch (err) { if (isDenied(err)) showBanner(); toast('Could not remove that pet'); }
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { startPetLoops(); return; }
    catchUp();
    if (soundOn && audioCtx && audioCtx.resume) audioCtx.resume();
    startPetLoops();
  });
  whenFirebaseReady(connectPet);
  renderPark();
  paintStatus();
  startPetLoops();
}
if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', init);
})();
