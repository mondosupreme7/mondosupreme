[... earlier output omitted: 1203 lines, 46282 characters dropped from the start ...]
      return frame === 'walk'
        ? ['..hh....', 'oeeh....', '.ggggg..', 'g.g..g..']
        : ['..hh....', 'oeeh....', '.ggggg..', '.g.g.g..'];
    }
    if (kind === 'boar') {
      return frame === 'walk'
        ? ['.tttt.', 'oggggo', '.gggg.', 'g....g']
        : ['.tttt.', 'oggggo', '.gggg.', '.g..g.'];
    }
    if (kind === 'raptor') {
      return frame === 'atk'
        ? ['...hh.', '..eeee', '.ggggw', '..g.g.', 'g.....']
        : ['...hh.', '..eeee', '.gggg.', '..g.g.', '.g....'];
    }
    if (kind === 'kobold') {
      return ['c.....', '.hhhh.', '.eeee.', '.yyyy.', frame === 'walk' ? 'y....y' : '.y..y.'];
    }
    if (kind === 'defias') {
      return ['.mmmm.', '.meem.', '.rrrr.', frame === 'walk' ? 'r....r' : '.r..r.'];
    }
    if (kind === 'boss') {
      return ['.ffff.', 'ffooof', '.oooo.', 'o.oo.o', '.o..o.'];
    }
    if (kind === 'warchief') {
      return ['.rrrr.', '.eeee.', '.oooo.', '.o..o.', 'f....f'];
    }
    if (kind === 'npc') {
      return ['.yyyy.', '.eeee.', '.bbbb.', '.b..b.', 'o....o'];
    }
    return hero;
  }
  function palFor(kind, faction, cls) {
    var shirt = faction === 'horde' ? '#c2410c' : '#2563eb';
    if (cls === 'mage' || kind === 'mage') shirt = '#6d28d9';
    if (cls === 'paladin' || kind === 'paladin') shirt = '#ca8a04';
    if (cls === 'rogue' || kind === 'rogue') shirt = '#166534';
    if (cls === 'warrior' || kind === 'warrior') shirt = faction === 'horde' ? '#9a3412' : '#1d4ed8';
    if (kind === 'kobold') shirt = '#eab308';
    if (kind === 'wolf') shirt = '#d1d5db';
    if (kind === 'defias') shirt = '#b91c1c';
    if (kind === 'raptor') shirt = '#22c55e';
    if (kind === 'boar') shirt = '#a16207';
    if (kind === 'boss') shirt = '#fb923c';
    if (kind === 'warchief') shirt = '#9a3412';
    if (kind === 'npc') shirt = '#1e3a8a';
    var outline = faction === 'horde' ? '#fb923c' : faction === 'alliance' ? '#93c5fd' : '#0b1220';
    return {
      h: '#3b2414', e: '#0f172a', s: '#f3c7a1', b: shirt, w: '#f8fafc',
      o: outline, t: '#7c3aed', y: '#fde047', m: '#1f2937', g: shirt,
      f: '#fdba74', c: '#f97316', r: '#991b1b', '.': ''
    };
  }
  function drawActor(x, y, kind, faction, cls, anim) {
    anim = anim || {};
    var sx = x;
    var sy = y;
    var frame = anim.attacking ? 'atk' : (anim.moving && !motionOff() ? 'walk' : 'idle');
    var rows = rowsFor(kind, cls, frame);
    var pal = palFor(kind, faction, cls);
    var flash = anim.flash;
    ctx.save();
    ctx.translate(Math.round(sx), Math.round(sy));
    ctx.imageSmoothingEnabled = false;
    if ((anim.face || 1) < 0) ctx.scale(-1, 1);
    ctx.fillStyle = 'rgba(0,0,0,.3)';
    ctx.fillRect(-7, 1, 14, 3);
    var s = kind === 'boss' ? 4 : 3;
    var h = rows.length * s;
    var w = rows[0].length * s;
    ctx.translate(-Math.floor(w / 2), -h);
    var r, c, ch, col;
    ctx.fillStyle = '#0b1220';
    for (r = 0; r < rows.length; r++) {
      for (c = 0; c < rows[r].length; c++) {
        ch = rows[r].charAt(c);
        if (ch === '.' || !pal[ch]) continue;
        ctx.fillRect(c * s - 1, r * s, s + 2, s);
        ctx.fillRect(c * s, r * s - 1, s, s + 2);
      }
    }
    for (r = 0; r < rows.length; r++) {
      for (c = 0; c < rows[r].length; c++) {
        ch = rows[r].charAt(c);
        if (ch === '.') continue;
        col = flash ? '#f8fafc' : pal[ch];
        if (!col) continue;
        ctx.fillStyle = col;
        ctx.fillRect(c * s, r * s, s, s);
      }
    }
    ctx.restore();
  }
  function taggedName(uid, name) {
    var badge = window.MONDO_MEMBER ? window.MONDO_MEMBER.badgeText(uid) : '';
    return badge ? (name + ' ' + badge) : name;
  }
  function drawName(x, y, text, color, lift) {
    ctx.font = '700 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = '#000';
    var px = Math.round(x * viewScale - cam.x);
    var py = Math.round(y * viewScale - cam.y) - Math.round((26 + (lift || 0)) * viewScale);
    ctx.fillText(text, px + 1, py + 1);
    ctx.fillStyle = color;
    ctx.fillText(text, px, py);
  }
  function tileAt(tx, ty) {
    if (!world || ty < 0 || tx < 0 || ty >= world.h || tx >= world.w) return '';
    return world.tiles[ty][tx];
  }
  function nightShade() {
    var hour = new Date().getHours();
    if (hour >= 20 || hour < 5) return 0.28;
    if (hour >= 18 || hour < 7) return 0.14;
    return 0;
  }
  function paintTile(tile, px, py, tx, ty) {
    var molten = zoneId === 'molten';
    var dry = zoneId === 'crossroads';
    var still = motionOff();
    var wave = still ? 0 : Math.sin(tx * 0.8 + ty * 0.5 + Date.now() / 280) * 3;
    if (tile === 'liquid') {
      ctx.fillStyle = molten ? '#9a3412' : '#1d4ed8';
      ctx.fillRect(px, py, TILE + 1, TILE + 1);
      ctx.fillStyle = molten ? '#fb923c' : '#93c5fd';
      ctx.fillRect(px + 4, py + 8 + wave, 6, 2);
      ctx.fillRect(px + 18, py + 18 - wave, 8, 2);
      ctx.fillStyle = molten ? '#fde68a' : '#e0f2fe';
      ctx.fillRect(px + 12, py + 12, 3, 2);
      return;
    }
    if (tile === 'path') {
      ctx.fillStyle = molten ? '#6b5344' : '#c4a574';
      ctx.fillRect(px, py, TILE, TILE);
      ctx.fillStyle = molten ? '#44403c' : '#efe2c4';
      ctx.fillRect(px + 3, py + 4, 8, 6);
      ctx.fillRect(px + 16, py + 14, 10, 7);
      ctx.fillRect(px + 8, py + 22, 7, 5);
      return;
    }
    if (tile === 'block') {
      var roof = tileAt(tx, ty - 1) !== 'block';
      ctx.fillStyle = molten ? '#1c1917' : (roof ? '#7c2d12' : '#57534e');
      ctx.fillRect(px, py, TILE, TILE);
      if (roof) {
        ctx.fillStyle = molten ? '#44403c' : '#a8a29e';
        ctx.fillRect(px, py + 10, TILE, TILE - 10);
        ctx.fillStyle = (tx + ty) % 2 ? '#fde68a' : '#1c1917';
        ctx.fillRect(px + 12, py + 16, 7, 7);
        if (zoneId !== 'molten' && (tx % 3 === 0)) {
          ctx.fillStyle = '#78350f';
          ctx.fillRect(px + 22, py + 8, 3, 8);
          ctx.fillStyle = still ? '#fb923c' : (Math.sin(Date.now() / 90 + tx) > 0 ? '#fde68a' : '#f97316');
          ctx.fillRect(px + 21, py + 4, 5, 4);
        }
      } else {
        ctx.fillStyle = '#292524';
        ctx.fillRect(px, py, TILE, 3);
      }
      return;
    }
    var grass = molten ? ((tx + ty) % 2 ? '#3f2a22' : '#2c1b16') : dry ? ((tx + ty) % 2 ? '#c4a574' : '#b8956a') : ((tx * 5 + ty * 3) % 4 === 0 ? '#3d9a48' : '#348640');
    ctx.fillStyle = grass;
    ctx.fillRect(px, py, TILE + 1, TILE + 1);
    if (tile === 'tree') {
      ctx.fillStyle = 'rgba(0,0,0,.25)';
      ctx.fillRect(px + 10, py + 24, 14, 3);
      ctx.fillStyle = '#5c3a1e';
      ctx.fillRect(px + 14, py + 16, 5, 12);
      ctx.fillStyle = molten ? '#7f1d1d' : '#166534';
      ctx.beginPath();
      ctx.ellipse(px + 16, py + 12, 12, 9, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = molten ? '#fb923c' : '#4ade80';
      ctx.fillRect(px + 8, py + 8, 4, 3);
      return;
    }
    if (tile === 'portal') {
      ctx.fillStyle = '#4c1d95';
      ctx.fillRect(px, py, TILE, TILE);
      ctx.fillStyle = still ? '#c4b5fd' : (Math.sin(Date.now() / 200) > 0 ? '#ddd6fe' : '#a78bfa');
      ctx.fillRect(px + 12, py + 4, 8, 24);
      ctx.fillStyle = '#fde68a';
      ctx.fillRect(px + 14, py + 12, 4, 6);
      return;
    }
    if (!molten && (tx * 3 + ty) % 5 === 0) {
      ctx.fillStyle = dry ? '#a16207' : '#166534';
      ctx.fillRect(px + 8, py + 18, 2, 5);
      ctx.fillRect(px + 12, py + 16, 2, 6);
    }
    if (!molten && !dry && (tx * 7 + ty) % 11 === 0) {
      ctx.fillStyle = '#fde68a';
      ctx.fillRect(px + 20, py + 22, 2, 2);
      ctx.fillStyle = '#f9a8d4';
      ctx.fillRect(px + 23, py + 21, 2, 2);
    }
  }
  function paintBirds() {
    birds.forEach(function (b) {
      var flap = motionOff() ? 0 : (Math.sin(Date.now() / 140 + b.flap) > 0 ? -2 : 1);
      var x = Math.round(b.x);
      var y = Math.round(b.y);
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(x, y, 6, 2);
      ctx.fillRect(x - 3, y + flap, 3, 2);
      ctx.fillRect(x + 6, y + flap, 3, 2);
    });
  }
  function cameraZoom() {
    var narrow = Math.min(viewW, viewH) <= 520;
    var tilesX = narrow ? 6 : 12;
    var tilesY = narrow ? 7 : 9;
    var zx = viewW / (tilesX * TILE);
    var zy = viewH / (tilesY * TILE);
    var zoom = Math.max(1, Math.round(Math.max(zx, zy)));
    if (narrow) zoom = Math.max(2, zoom);
    return zoom;
  }
  function render() {
    if (!ctx || !world || !player) return;
    if (window.MONDO_JUICE) window.MONDO_JUICE.sharpCanvas(canvas, viewW, viewH);
    var w = viewW;
    var h = viewH;
    ctx.imageSmoothingEnabled = false;
    var sh = (window.MONDO_JUICE && MONDO_JUICE.shakeOffset) ? MONDO_JUICE.shakeOffset() : { x: 0, y: 0 };
    ctx.save();
    ctx.translate(Math.round(sh.x), Math.round(sh.y));
    var tNow = now();
    viewScale = cameraZoom();
    var mapW = world.w * TILE * viewScale;
    var mapH = world.h * TILE * viewScale;
    cam.x = Math.round(clamp(player.x * viewScale - w / 2, 0, Math.max(0, mapW - w)));
    cam.y = Math.round(clamp(player.y * viewScale - h / 2, 0, Math.max(0, mapH - h)));
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, w, h);
    ctx.save();
    ctx.translate(-cam.x, -cam.y);
    ctx.scale(viewScale, viewScale);
    var x0 = Math.floor(cam.x / (TILE * viewScale));
    var y0 = Math.floor(cam.y / (TILE * viewScale));
    var x1 = Math.ceil((cam.x + w) / (TILE * viewScale));
    var y1 = Math.ceil((cam.y + h) / (TILE * viewScale));
    for (var ty = y0; ty < y1; ty++) {
      for (var tx = x0; tx < x1; tx++) {
        if (ty < 0 || tx < 0 || ty >= world.h || tx >= world.w) continue;
        var tile = world.tiles[ty][tx];
        paintTile(tile, tx * TILE, ty * TILE, tx, ty);
      }
    }
    fires.forEach(function (f) {
      var fx = Math.round(f.x);
      var fy = Math.round(f.y);
      ctx.fillStyle = '#7c2d12';
      ctx.fillRect(fx - 6, fy - 2, 12, 6);
      ctx.fillStyle = '#f97316';
      ctx.fillRect(fx - 4, fy - 12, 8, 10);
      ctx.fillStyle = '#fde68a';
      ctx.fillRect(fx - 2, fy - 16, 4, 4);
    });
    ents.forEach(function (ent) {
      if (ent.dead) return;
      drawActor(ent.x, ent.y, ent.giver === 'warchief' ? 'warchief' : ent.kind, ent.giver === 'warchief' ? 'horde' : (ent.giver ? 'alliance' : ''), ent.giver ? 'paladin' : '', {
        moving: ent.moving, face: ent.face || 1, flash: ent.hitUntil > tNow, attacking: ent.attackUntil > tNow
      });
    });
    bots.forEach(function (b) {
      drawActor(b.x, b.y, b.cls, b.faction, b.cls, { moving: dist(b, player) > 36, face: player.x < b.x ? -1 : 1 });
    });
    remoteAll.forEach(function (o) {
      if (o.zone !== zoneId) return;
      drawActor(o.x, o.y, o.cls, o.faction, o.cls, {
        moving: Math.hypot(o.tx - o.x, o.ty - o.y) > 2,
        face: o.tx < o.x ? -1 : 1
      });
    });
    drawActor(player.x, player.y, player.cls, player.faction, player.cls, {
      moving: player.moving, face: player.face || 1, attacking: player.attackUntil > tNow, flash: player.hitUntil > tNow
    });
    paintBirds();
    ctx.restore();
    ents.forEach(function (ent) {
      if (ent.dead) return;
      if (ent.hostile) {
        var hx = ent.x * viewScale - cam.x;
        var hy = ent.y * viewScale - cam.y - Math.round(28 * viewScale);
        ctx.fillStyle = '#300';
        ctx.fillRect(hx - 14, hy, 28, 3);
        ctx.fillStyle = ent.boss ? '#ff6a00' : '#2e8b22';
        ctx.fillRect(hx - 14, hy, 28 * clamp(ent.hp / ent.maxHp, 0, 1), 3);
      }
      var showName = !ent.hostile || ent.id === targetId || ent.hp < ent.maxHp || ent.boss;
      if (showName) {
        var lift = player && dist(ent, player) < 48 ? 16 : 0;
        drawName(ent.x, ent.y, ent.name, ent.hostile ? '#ffd100' : '#fff', lift);
      }
      if (ent.giver) {
        var mark = markerFor(ent.giver);
        if (mark) {
          ctx.font = '700 18px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
          ctx.fillStyle = '#ffd100';
          ctx.textAlign = 'center';
          ctx.fillText(mark, ent.x * viewScale - cam.x, ent.y * viewScale - cam.y - Math.round(34 * viewScale));
        }
      }
      if (ent.id === targetId) {
        ctx.strokeStyle = '#ffd100';
        var tw = Math.round(18 * viewScale);
        var th = Math.round(26 * viewScale);
        ctx.strokeRect(ent.x * viewScale - cam.x - tw / 2, ent.y * viewScale - cam.y - th, tw, th);
      }
    });
    bots.forEach(function (b) {
      drawName(b.x, b.y, b.name, b.faction === 'horde' ? '#ff4d4d' : '#6ea8ff');
    });
    remoteAll.forEach(function (o) {
      if (o.zone !== zoneId) return;
      drawName(o.x, o.y, taggedName(o.uid, o.name), o.faction === 'horde' ? '#ff4d4d' : '#6ea8ff');
      if (o.bubble) {
        ctx.font = '700 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
        ctx.fillStyle = '#fff';
        ctx.textAlign = 'center';
        ctx.fillText(o.bubble, o.x * viewScale - cam.x, o.y * viewScale - cam.y - Math.round(36 * viewScale));
      }
    });
    drawName(player.x, player.y, taggedName(myUid, player.name), player.faction === 'horde' ? '#ff4d4d' : '#6ea8ff');
    if (player.bubbleUntil > now() && player.bubble) {
      ctx.font = '700 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
      ctx.fillStyle = '#fff';
      ctx.textAlign = 'center';
      ctx.fillText(player.bubble, player.x * viewScale - cam.x, player.y * viewScale - cam.y - Math.round(36 * viewScale));
    }
    sparks.forEach(function (s) {
      ctx.globalAlpha = Math.max(0, s.life * 2);
      ctx.fillStyle = s.color;
      ctx.fillRect(Math.round(s.x * viewScale - cam.x), Math.round(s.y * viewScale - cam.y), 3, 3);
    });
    ctx.globalAlpha = 1;
    var shade = nightShade();
    if (shade > 0 && zoneId !== 'molten') {
      ctx.fillStyle = 'rgba(10,16,40,' + shade + ')';
      ctx.fillRect(-8, -8, w + 16, h + 16);
    }
    var t = tNow;
    floats.forEach(function (f) {
      var age = (t - f.born) / 900;
      if (age >= 1) return;
      ctx.font = '700 16px -apple-system, BlinkMacSystemFont, "Segoe UI", Tahoma, Verdana, Roboto, Helvetica, Arial, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillStyle = f.color;
      ctx.fillText(f.text, f.x * viewScale - cam.x, f.y * viewScale - cam.y - 20 - age * 26);
    });
    for (var i = floats.length - 1; i >= 0; i--) if (t - floats[i].born > 900) floats.splice(i, 1);
    if (joyCanvas && joyCtx && joyCanvas.offsetParent !== null) {
      if (window.MONDO_JUICE) window.MONDO_JUICE.sharpCanvas(joyCanvas, 128, 128);
      joyCtx.clearRect(0, 0, 128, 128);
      joyCtx.strokeStyle = '#c9a227';
      joyCtx.lineWidth = 3;
      joyCtx.beginPath();
      joyCtx.arc(64, 64, 48, 0, Math.PI * 2);
      joyCtx.stroke();
      joyCtx.fillStyle = '#d4d0c8';
      joyCtx.beginPath();
      joyCtx.arc(64 + joy.x * 28, 64 + joy.y * 28, 16, 0, Math.PI * 2);
      joyCtx.fill();
    }
    ctx.restore();
  }
  function setFill(el, pct, extra) {
    var n = clamp(Math.round(pct), 0, 100);
    el.className = 'fill p' + n + (extra ? ' ' + extra : '');
  }
  function ui() {
    if (!player) return;
    $('playerName').textContent = player.name;
    $('playerLevel').textContent = 'Lv ' + player.level + ' ' + CLASSES[player.cls].label;
    setFill($('playerHp'), player.hp / maxHp() * 100, player.hp / maxHp() < 0.3 ? 'low' : '');
    var res = resName();
    setFill($('playerRes'), player.res, res);
    setFill($('xpFill'), (player.xp / xpNeed()) * 100, 'xp');
    var target = targeted();
    if (!target) {
      $('targetName').textContent = 'No target';
      $('targetLevel').textContent = '';
      $('targetMeta').textContent = 'Tap a foe.';
      setFill($('targetHp'), 0, '');
    } else {
      $('targetName').textContent = target.name;
      $('targetLevel').textContent = target.level ? 'Lv ' + target.level : '';
      var max = target.maxHp || target.hp || 1;
      setFill($('targetHp'), (target.hp / max) * 100, target.hp / max < 0.3 ? 'low' : '');
      $('targetMeta').textContent = target.hostile ? (target.boss ? 'Raid boss' : 'Hostile') : (target.giver ? 'Quest giver' : 'Ally');
    }
    var abs = CLASSES[player.cls].abilities;
    var hostile = !!(target && target.hostile && !target.dead);
    for (var i = 0; i < 4; i++) {
      var btn = $('ab' + i);
      var ab = abs[i];
      btn.querySelector('.nm').textContent = ab.name;
      var left = (cd[ab.id] || 0) - now();
      var overlay = btn.querySelector('.cd');
      if (left <= 0) overlay.className = 'cd p0';
      else overlay.className = 'cd p' + clamp(Math.ceil(left / ab.cd * 100), 1, 100);
      var needsTarget = !ab.heal && !ab.buff && !ab.aoe;
      var noTarget = needsTarget && !hostile;
      var oor = needsTarget && hostile && ab.range && dist(target, player) > ab.range;
      var lowRes = player.res < ab.cost;
      btn.classList.toggle('is-oor', !!oor);
      btn.classList.toggle('is-low-res', !!lowRes);
      btn.classList.toggle('is-no-target', !!noTarget);
    }
    var pleft = potionAt - now();
    $('potionBtn').querySelector('.nm').textContent = 'Potion ' + player.potions;
    $('potionBtn').querySelector('.cd').className = pleft <= 0 ? 'cd p0' : 'cd p' + clamp(Math.ceil(pleft / 10000 * 100), 1, 100);
    $('autoBtn').classList.toggle('on', autoOn);
    drawPortrait($('playerPortrait'), player.cls, player.faction);
    drawPortrait($('targetPortrait'), target ? (target.kind || target.cls || 'npc') : '', target && target.faction);
    paintQuestChrome();
  }
  function drawPortrait(cv, kind, faction) {
    if (!cv) return;
    if (window.MONDO_JUICE) window.MONDO_JUICE.sharpCanvas(cv, 40, 40);
    var c = cv.getContext('2d');
    c.imageSmoothingEnabled = false;
    c.fillStyle = '#1a120c';
    c.fillRect(0, 0, 40, 40);
    if (!kind) return;
    var rows = rowsFor(kind, kind, 'idle');
    var pal = palFor(kind, faction || 'alliance', kind);
    var s = 3;
    var ox = Math.floor((40 - rows[0].length * s) / 2);
    var oy = Math.floor((40 - rows.length * s) / 2) + 2;
    var r, col, ch;
    for (r = 0; r < rows.length; r++) {
      for (col = 0; col < rows[r].length; col++) {
        ch = rows[r].charAt(col);
        if (ch === '.' || !pal[ch]) continue;
        c.fillStyle = pal[ch];
        c.fillRect(ox + col * s, oy + r * s, s, s);
      }
    }
  }
  function renderQuestLog() {
    var box = $('questList');
    box.textContent = '';
    QORDER.forEach(function (id) {
      var st = player.quests[id];
      if (st.s === 'l') return;
      var p = document.createElement('p');
      var label = Q[id].title + ' — ';
      if (st.s === 'a') label += 'available';
      else if (st.s === 'p') label += questProgress(id);
      else if (st.s === 'r') label += 'ready to turn in';
      else label += 'complete';
      p.textContent = label;
      box.appendChild(p);
    });
    if (!box.children.length) {
      var empty = document.createElement('p');
      empty.textContent = 'Your quest log is empty.';
      box.appendChild(empty);
    }
  }
  function renderChar() {
    if (!player) return;
    var box = $('charBody');
    box.textContent = '';
    function line(text, rarity) {
      var p = document.createElement('p');
      if (rarity) p.className = 'r-' + rarity;
      p.textContent = text;
      box.appendChild(p);
    }
    line(player.name + ' — Lv ' + player.level + ' ' + CLASSES[player.cls].label + ' — ' + (player.faction === 'horde' ? 'Crimson Horde' : 'Grand Alliance'));
    line('Gold: ' + player.gold + ' · Gear score: ' + gearScore());
    ['weapon', 'chest'].forEach(function (slot) {
      var id = player.equip[slot];
      var it = ITEMS[id];
      if (it) line(slot.charAt(0).toUpperCase() + slot.slice(1) + ': [' + it.name + ']', it.rarity);
      else line(slot.charAt(0).toUpperCase() + slot.slice(1) + ': empty');
    });
    if (!player.bag.length) line('Bags are empty.');
    player.bag.forEach(function (id) {
      var it = ITEMS[id];
      if (it) line('Bag: [' + it.name + ']', it.rarity);
    });
  }
  function renderHall() {
    var rows = [];
    Object.keys(hall).forEach(function (k) {
      var v = hall[k];
      if (v && v.name) rows.push(v);
    });
    if (player && !rows.some(function (r) { return r.name === player.name && r.cls === player.cls; })) {
      rows.push({ name: player.name, faction: player.faction, cls: player.cls, level: player.level, gear: gearScore(), local: true });
    }
    rows.sort(function (a, b) { return (b.level - a.level) || (b.gear - a.gear); });
    var box = $('hallList');
    box.textContent = '';
    rows.slice(0, 10).forEach(function (r, i) {
      var p = document.createElement('p');
      p.textContent = (i + 1) + '. ' + r.name + ' — Lv ' + r.level + ' ' + (CLASSES[r.cls] ? CLASSES[r.cls].label : r.cls) + ' · GS ' + (r.gear || 0) + ' · ' + (r.faction === 'horde' ? 'Horde' : 'Alliance');
      box.appendChild(p);
    });
    if (!box.children.length) {
      var empty = document.createElement('p');
      empty.textContent = 'The hall is empty. Level up and it will remember you.';
      box.appendChild(empty);
    }
  }
  function togglePanel(id) {
    var el = $(id);
    var wasHidden = el.hidden;
    ['panelQuest', 'panelChar', 'panelChat', 'panelHall'].forEach(function (k) { $(k).hidden = true; });
    el.hidden = !wasHidden;
    if (!el.hidden) {
      renderQuestLog();
      renderChar();
      renderHall();
    }
  }

  function worldPoint(ev) {
    var rect = canvas.getBoundingClientRect();
    return {
      x: ((ev.clientX - rect.left) * (viewW / rect.width) + cam.x) / viewScale,
      y: ((ev.clientY - rect.top) * (viewH / rect.height) + cam.y) / viewScale
    };
  }
  function pickWorld(ev) {
    if (!playing) return;
    var p = worldPoint(ev);
    var best = null;
    var bd = 30;
    ents.concat(bots).concat(remoteAll.filter(function (o) { return o.zone === zoneId; })).forEach(function (e) {
      if (e.dead) return;
      var d = Math.hypot(e.x - p.x, e.y - p.y);
      if (d < bd) { bd = d; best = e; }
    });
    if (best) {
      targetId = best.id;
      if (best.hostile && !best.dead) {
        chase = true;
        autoOn = true;
        $('questDialog').hidden = true;
      } else {
        chase = false;
        dest = { x: best.x, y: best.y - 18 };
        if (best.giver && dist(best, player) < 90) openQuest(best);
      }
      return;
    }
    chase = false;
    if (!solid(p.x, p.y)) dest = p;
  }

  function enterWorld(data, fromRemote) {
    player = data;
    player.combo = player.combo || 0;
    player.bag = player.bag || [];
    player.equip = player.equip || { weapon: '', chest: '' };
    player.quests = player.quests || freshQuests();
    if (!player.hp) player.hp = maxHp();
    if (resName() === 'rage' && !fromRemote) player.res = 0;
    if (resName() !== 'rage' && player.res == null) player.res = 100;
    playing = true;
    document.body.classList.add('is-playing');
    syncRealmChrome();
    $('create').hidden = true;
    $('play').hidden = false;
    loadZone(player.zone || 'goldhaven');
    if (Number.isFinite(player.x) && Number.isFinite(player.y) && player.x > 0) {
      player.x = player.x;
      player.y = player.y;
    } else {
      var marshal = null;
      var si;
      for (si = 0; si < ents.length; si++) {
        if (ents[si].giver === 'marshal') { marshal = ents[si]; break; }
      }
      player.x = world.start.x;
      player.y = world.start.y;
      if (marshal && !solid(marshal.x - TILE, marshal.y)) {
        player.x = marshal.x - TILE;
        player.y = marshal.y;
      }
    }
    if (!realmLive) placeBots();
    syncViewport();
    ui();
    saveLocal();
    log('travel', 'Welcome to ' + ZONES[zoneId].name + ', ' + player.name + '.');
  }
  function newHero() {
    var name = $('heroName').value.replace(/\s+/g, ' ').trim();
    if (!NAME_RE.test(name)) {
      $('createError').hidden = false;
      $('createError').textContent = 'Use a name of letters, numbers, and spaces, up to 16 characters.';
      return;
    }
    if (factionPick !== 'alliance' && factionPick !== 'horde') {
      $('createError').hidden = false;
      $('createError').textContent = 'Choose Grand Alliance or Crimson Horde.';
      return;
    }
    if (!CLASSES[classPick]) {
      $('createError').hidden = false;
      $('createError').textContent = 'Choose a class.';
      return;
    }
    $('createError').hidden = true;
    var hero = {
      name: name,
      faction: factionPick,
      cls: classPick,
      level: 1,
      xp: 0,
      gold: 0,
      zone: 'goldhaven',
      hp: 0,
      res: classPick === 'warrior' ? 0 : 100,
      potions: 5,
      quests: freshQuests(),
      bag: [],
      equip: { weapon: '', chest: '' },
      x: null,
      y: null
    };
    enterWorld(hero, false);
    saveBoth();
  }

  var queuedRealmChat = [];
  function flushRealmChat() {
    if (!queuedRealmChat.length || !realmLive || !myUid || typeof firebase === 'undefined') return;
    var batch = queuedRealmChat.splice(0);
    batch.forEach(function (text) {
      var id = firebase.database().ref().push().key;
      var updates = {};
      updates['mmo/chat/' + id] = {
        name: player.name,
        faction: player.faction,
        zone: zoneId,
        text: text,
        author: myUid,
        t: firebase.database.ServerValue.TIMESTAMP
      };
      updates['mmo/crate/' + myUid] = firebase.database.ServerValue.TIMESTAMP;
      firebase.database().ref().update(updates).catch(function (err) {
        if (isDenied(err) && !heardPlayers) realmDown();
      });
    });
  }
  function bootAuth() {
    if (typeof firebase === 'undefined' || !window.MONDO_BOARD_CONFIG) { realmDown(); return; }
    try {
      if (!firebase.apps.length) firebase.initializeApp(window.MONDO_BOARD_CONFIG);
    } catch (e) { realmDown(); return; }
    firebase.auth().onAuthStateChanged(function (user) {
      if (!user) {
        firebase.auth().signInAnonymously().catch(function () { realmDown(); });
        return;
      }
      myUser = user;
      myUid = user.uid;
      var owner = isAdminNow();
      if (!bootAuth.ownerListen) { bootAuth.ownerListen = true; document.addEventListener('mondo-owner', function () { var on = isAdminNow(); $('ownerTools').hidden = !on; if (!window.MONDO_MEMBER) $('ownerBtn').textContent = on ? 'Owner sign out' : 'Owner sign in'; }); }
      $('ownerTools').hidden = !owner;
      if (!window.MONDO_MEMBER) $('ownerBtn').textContent = owner ? 'Owner sign out' : 'Owner sign in';
      listenRealm();
      firebase.database().ref('mmo/saves/' + myUid).once('value').then(function (snap) {
        var remote = snap.val();
        var local = loadLocal();
        if (remote && (!local || Number(remote.updatedAt) > Number(local.savedAt || 0) + 4000)) applyRemote(remote);
      }).catch(function (err) { if (isDenied(err)) realmDown(); });
    });
  }
  function listenRealm() {
    if (listenRealm.done || !myUid) return;
    listenRealm.done = true;
    var db = firebase.database();
    db.ref('mmo/players/' + myUid).onDisconnect().remove();
    db.ref('mmo/players').on('value', function (snap) {
      realmUp();
      var list = [];
      var clock = Date.now();
      snap.forEach(function (ch) {
        if (ch.key === myUid) return;
        var v = ch.val() || {};
        if (!v.name || !v.updatedAt || clock - Number(v.updatedAt) > 15000) return;
        list.push({
          id: 'p' + ch.key,
          uid: ch.key,
          name: String(v.name).slice(0, 16),
          faction: v.faction === 'horde' ? 'horde' : 'alliance',
          cls: CLASSES[v.cls] ? v.cls : 'warrior',
          level: v.level | 0,
          zone: v.zone,
          tx: Number(v.x) || 0,
          ty: Number(v.y) || 0,
          x: Number(v.x) || 0,
          y: Number(v.y) || 0,
          hp: Number(v.hp) || 1,
          maxHp: Number(v.maxHp) || 1,
          bubble: v.bubble || ''
        });
      });
      list.forEach(function (n) {
        var prev = remoteAll.filter(function (o) { return o.id === n.id; })[0];
        if (prev) { n.x = prev.x; n.y = prev.y; }
      });
      remoteAll = list;
    }, function (err) { if (isDenied(err)) realmDown(); });
    db.ref('mmo/leaderboard').on('value', function (snap) {
      hall = snap.val() || {};
      if (!$('panelHall').hidden) renderHall();
    }, function (err) { if (isDenied(err)) realmDown(); });
    db.ref('mmo/chat').limitToLast(30).on('child_added', function (snap) {
      if (seenChat[snap.key]) return;
      seenChat[snap.key] = true;
      var v = snap.val() || {};
      if (!v.text || v.author === myUid) return;
      log('chat', String(v.name || 'Hero') + ': ' + String(v.text).slice(0, 80));
    }, function () { /* chat can fail closed */ });
    db.ref('mmo/raid/boss').on('value', function (snap) {
      var v = snap.val();
      var boss = ents.filter(function (e) { return e.boss; })[0];
      if (v && boss && realmLive && !boss.dead) {
        boss.hp = Number(v.hp);
        boss.maxHp = BOSS_MAX;
        if (boss.hp <= 0) killMob(boss);
      }
    }, function () { /* local boss still fights */ });
  }
  async function ownerMutate(path) {
    if (!isAdminNow()) return;
    var snap = await firebase.database().ref(path).once('value');
    var updates = {};
    snap.forEach(function (ch) { updates[path + '/' + ch.key] = null; });
    if (Object.keys(updates).length) await firebase.database().ref().update(updates);
  }

  var loopQueued = false;
  function queueLoop() {
    if (loopQueued || document.hidden) return;
    loopQueued = true;
    loopOn = true;
    requestAnimationFrame(loop);
  }
  function loop(ts) {
    loopQueued = false;
    if (document.hidden) { loopOn = false; return; }
    var dt = Math.min(0.05, (ts - (loop.last || ts)) / 1000);
    loop.last = ts;
    update(dt || 0);
    render();
    if (playing) ui();
    queueLoop();
  }
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { loopOn = false; return; }
    queueLoop();
  });

  function boot() {
    canvas = $('world');
    ctx = canvas.getContext('2d');
    joyCanvas = $('joy');
    joyCtx = joyCanvas.getContext('2d');
    var yr = $('yr');
    if (yr) yr.textContent = String(new Date().getFullYear());
    document.querySelectorAll('[data-faction]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        factionPick = btn.getAttribute('data-faction');
        document.querySelectorAll('[data-faction]').forEach(function (b) { b.classList.toggle('on', b === btn); });
      });
    });
    document.querySelectorAll('[data-class]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        classPick = btn.getAttribute('data-class');
        document.querySelectorAll('[data-class]').forEach(function (b) { b.classList.toggle('on', b === btn); });
        $('classBlurb').textContent = BLURB[classPick] || '';
      });
    });
    $('enterWorld').addEventListener('click', newHero);
    $('menuBtn').addEventListener('click', function () {
      var sheet = $('menuSheet');
      sheet.hidden = !sheet.hidden;
      $('menuBtn').setAttribute('aria-expanded', sheet.hidden ? 'false' : 'true');
      syncRealmChrome();
      syncViewport();
    });
    $('menuClose').addEventListener('click', function () {
      $('menuSheet').hidden = true;
      $('menuBtn').setAttribute('aria-expanded', 'false');
      syncRealmChrome();
      syncViewport();
    });
    $('actBtn').addEventListener('click', doAct);
    $('heroName').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); newHero(); } });
    for (var i = 0; i < 4; i++) (function (n) { $('ab' + n).addEventListener('click', function () { cast(n); }); })(i);
    $('autoBtn').addEventListener('click', toggleAuto);
    $('potionBtn').addEventListener('click', potion);
    $('talkBtn').addEventListener('click', talkNearest);
    $('questBtn').addEventListener('click', function () { togglePanel('panelQuest'); });
    $('charBtn').addEventListener('click', function () { togglePanel('panelChar'); });
    $('chatBtn').addEventListener('click', function () { togglePanel('panelChat'); });
    $('hallBtn').addEventListener('click', function () { togglePanel('panelHall'); });
    $('questAccept').addEventListener('click', acceptQuest);
    $('questComplete').addEventListener('click', completeQuest);
    $('questClose').addEventListener('click', function () { $('questDialog').hidden = true; });
    $('reroll').addEventListener('click', function () {
      if (!window.confirm('Retire this hero and create a new one on this device?')) return;
      playing = false;
      document.body.classList.remove('is-playing');
      $('menuSheet').hidden = true;
      syncRealmChrome();
      try { localStorage.removeItem(KEY); } catch (e) { /* ignore */ }
      location.reload();
    });
    $('sayForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var text = $('sayInput').value.replace(/[\r\n]/g, ' ').trim().slice(0, 80);
      $('sayInput').value = '';
      if (!text || !player) return;
      if (Date.now() - lastSay < 1500) { log('chat', 'You speak too quickly.'); return; }
      lastSay = Date.now();
      log('chat', player.name + ': ' + text);
      player.bubble = text;
      player.bubbleUntil = now() + 6000;
      if (firebaseStillPending()) {
        queuedRealmChat.push(text);
        return;
      }
      if (!realmLive || !myUid || typeof firebase === 'undefined') return;
      var id = firebase.database().ref().push().key;
      var updates = {};
      updates['mmo/chat/' + id] = {
        name: player.name,
        faction: player.faction,
        zone: zoneId,
        text: text,
        author: myUid,
        t: firebase.database.ServerValue.TIMESTAMP
      };
      updates['mmo/crate/' + myUid] = firebase.database.ServerValue.TIMESTAMP;
      firebase.database().ref().update(updates).catch(function (err) {
        if (isDenied(err) && !heardPlayers) realmDown();
      });
    });
    canvas.addEventListener('pointerdown', pickWorld);
    joyCanvas.addEventListener('pointerdown', function (e) {
      joy.on = true;
      joyCanvas.setPointerCapture(e.pointerId);
      aimJoy(e);
    });
    joyCanvas.addEventListener('pointermove', function (e) { if (joy.on) aimJoy(e); });
    function endJoy(e) {
      joy.on = false;
      joy.x = 0;
      joy.y = 0;
      try { joyCanvas.releasePointerCapture(e.pointerId); } catch (err) { /* already released */ }
    }
    joyCanvas.addEventListener('pointerup', endJoy);
    joyCanvas.addEventListener('pointercancel', endJoy);
    window.addEventListener('keydown', function (e) {
      var tag = e.target && e.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      keys[e.key.toLowerCase()] = true;
      if (e.key >= '1' && e.key <= '4') { e.preventDefault(); cast(Number(e.key) - 1); }
      if (e.key === '5') { e.preventDefault(); potion(); }
      if (e.key === 'Tab') { e.preventDefault(); tabTarget(); }
      if (e.key === 'f' || e.key === 'F') { e.preventDefault(); if (playing) talkNearest(); }
      if (e.key === ' ') { e.preventDefault(); if (playing) toggleAuto(); }
      if (/^arrow/i.test(e.key)) e.preventDefault();
    });
    window.addEventListener('keyup', function (e) { keys[e.key.toLowerCase()] = false; });
    window.addEventListener('resize', syncViewport);
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', syncViewport);
      window.visualViewport.addEventListener('scroll', syncViewport);
    }
    $('ownerBtn').addEventListener('click', function () {
      if (typeof firebase === 'undefined' || !firebase.apps.length) { toast('Shared sign-in is not available yet'); return; }
      var current = firebase.auth().currentUser;
      if (isAdminNow()) {
        firebase.auth().signOut();
        return;
      }
      $('ownerError').hidden = true;
      $('ownerPass').value = '';
            $('ownerDialog').showModal();
    });
    $('ownerCancel').addEventListener('click', function () { $('ownerDialog').close(); });
    $('ownerForm').addEventListener('submit', function (e) {
      e.preventDefault();
      $('ownerError').hidden = true;
      firebase.auth().signInWithEmailAndPassword($('ownerEmail').value.trim(), $('ownerPass').value).then(function () {
        $('ownerPass').value = '';
        $('ownerDialog').close();
      }).catch(function () {
        $('ownerPass').value = '';
        $('ownerError').textContent = 'Could not sign in.';
        $('ownerError').hidden = false;
      });
    });
    $('resetRaid').addEventListener('click', function () {
      firebase.database().ref('mmo/raid/boss').set({
        hp: BOSS_MAX,
        maxHp: BOSS_MAX,
        updatedAt: firebase.database.ServerValue.TIMESTAMP
      }).then(function () { toast('Raid boss reset'); }).catch(function () { toast('Could not reset the raid'); });
    });
    $('clearHall').addEventListener('click', function () {
      ownerMutate('mmo/leaderboard').then(function () { toast('Hall of fame cleared'); }).catch(function () { toast('Could not clear the hall'); });
    });
    $('clearPlayers').addEventListener('click', function () {
      ownerMutate('mmo/players').then(function () { toast('Realm presence cleared'); }).catch(function () { toast('Could not clear players'); });
    });

    var saved = loadLocal();
    if (saved && saved.name && CLASSES[saved.cls]) {
      enterWorld({
        name: saved.name,
        faction: saved.faction === 'horde' ? 'horde' : 'alliance',
        cls: saved.cls,
        level: clamp(saved.level | 0, 1, 12),
        xp: saved.xp | 0,
        gold: saved.gold | 0,
        zone: ZONES[saved.zone] ? saved.zone : 'goldhaven',
        x: Number(saved.x),
        y: Number(saved.y),
        hp: Number(saved.hp) || 0,
        res: Number(saved.res) || 0,
        potions: clamp(saved.potions | 0, 0, 99),
        quests: saved.quests || freshQuests(),
        bag: unpackBag((saved.bag || []).join ? saved.bag.join(',') : saved.bag),
        equip: {
          weapon: saved.equip && ITEMS[saved.equip.weapon] ? saved.equip.weapon : '',
          chest: saved.equip && ITEMS[saved.equip.chest] ? saved.equip.chest : ''
        }
      }, true);
    }
    whenFirebaseReady(bootAuth);
    syncViewport();
    resize();
    queueLoop();

    window.MONDO_MMO = {
      player: function () {
        return {
          name: player && player.name,
          level: player && player.level,
          xp: player && player.xp,
          gold: player && player.gold,
          zone: zoneId,
          x: player && player.x,
          y: player && player.y,
          hp: player && player.hp,
          cls: player && player.cls,
          faction: player && player.faction,
          bag: player ? player.bag.slice() : [],
          equip: player ? { weapon: player.equip.weapon, chest: player.equip.chest } : {},
          quests: player ? JSON.parse(JSON.stringify(player.quests)) : {}
        };
      },
      nearest: function (kind) {
        var best = null;
        var bd = 1e9;
        ents.forEach(function (e) {
          if (e.dead || e.kind !== kind) return;
          var d = dist(e, player);
          if (d < bd) { bd = d; best = e; }
        });
        return best ? { id: best.id, x: best.x, y: best.y, hp: best.hp, name: best.name } : null;
      },
      quest: function (id) { return player && player.quests[id]; },
      inWorld: function () { return playing; },
      realm: function () { return realmLive ? 'live' : 'solo'; },
      bots: function () { return bots.length; },
      logText: function () { return logs.map(function (l) { return l.text; }).join('\n'); }
    };
    if (/[?&]debug=1(?:&|$)/.test(location.search)) {
      window.MONDO_MMO.goto = function (x, y) { if (player) { player.x = x; player.y = y; dest = null; } };
      window.MONDO_MMO.targetId = function (id) { targetId = id; };
    }
  }
  function aimJoy(e) {
    var rect = joyCanvas.getBoundingClientRect();
    var x = ((e.clientX - rect.left) / rect.width) * 128 - 64;
    var y = ((e.clientY - rect.top) / rect.height) * 128 - 64;
    var m = Math.hypot(x, y) || 1;
    if (m > 40) { x = x / m * 40; y = y / m * 40; }
    joy.x = x / 40;
    joy.y = y / 40;
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
