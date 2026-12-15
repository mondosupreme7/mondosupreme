/* Pocket Solitaire. Tap moves a card to its best spot. Drag picks the spot. */
(function () {
  'use strict';
  var E = window.PocketSolitaire;
  var KEY = 'mondosupreme.solitaire.v1';
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var SUIT_SVG = [
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2.2C12 2.2 3.1 8.6 3.1 13.4c0 2.7 2 4.6 4.4 4.6 1.2 0 2.2-.5 3-1.4v3.2l-1.6 2H15l-1.6-2v-3.2c.8.9 1.8 1.4 3 1.4 2.4 0 4.4-1.9 4.4-4.6C20.8 8.6 12 2.2 12 2.2z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 20.6C12 20.6 3.2 14.2 3.2 9.3 3.2 6.4 5.3 4.4 7.8 4.4c1.6 0 2.9.8 4.2 2.5C13.3 5.2 14.6 4.4 16.2 4.4c2.5 0 4.6 2 4.6 4.9 0 4.9-8.8 11.3-8.8 11.3z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.2" r="4" fill="currentColor"/><circle cx="7.3" cy="14.2" r="4" fill="currentColor"/><circle cx="16.7" cy="14.2" r="4" fill="currentColor"/><path fill="currentColor" d="M10.6 15.2h2.8l.7 6.2h-4.2z"/></svg>',
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 1.8 21.4 12 12 22.2 2.6 12z"/></svg>'
  ];
  var FOUND_ORDER = [1, 3, 2, 0];

  var board = null;
  var meta = null;
  var prefs = { draw: 1, winnable: false };
  var stats = { wins: 0, played: 0, streak: 0, bestStreak: 0, bestTime: 0, bestMoves: 0, cursor: 0 };
  var undo = [];
  var statsAtWin = null;
  var busy = false;
  var autoTimer = 0;
  var clockTimer = 0;
  var pointerHandled = false;
  var drag = null;

  var live = document.getElementById('live');
  var statusEl = document.getElementById('status');
  var topEl = document.getElementById('top');
  var tabEl = document.getElementById('tableau');
  var tableEl = document.getElementById('table');
  var undoBtn = document.getElementById('undo');
  var howDlg = document.getElementById('howDlg');
  var winDlg = document.getElementById('winDlg');
  var winText = document.getElementById('winText');
  var stuckEl = document.getElementById('stuck');

  function $(id) { return document.getElementById(id); }
  function fmt(sec) {
    sec = Math.max(0, sec | 0);
    var m = Math.floor(sec / 60);
    var s = sec % 60;
    return m + ':' + (s < 10 ? '0' : '') + s;
  }
  function elapsed() {
    if (!meta || !meta.started) return 0;
    if (meta.won) return meta.elapsed | 0;
    return Date.now() - meta.t0;
  }
  function say(text) {
    live.textContent = '';
    window.setTimeout(function () { live.textContent = text; }, 20);
  }
  function readStore() {
    try { return JSON.parse(localStorage.getItem(KEY) || 'null'); }
    catch (e) { return null; }
  }
  function writeStore(data) {
    try { localStorage.setItem(KEY, JSON.stringify(data)); }
    catch (e) { /* private mode or a full disk */ }
  }
  function blankMeta(seed, draw, winnable) {
    return { seed: seed, winnable: !!winnable, moves: 0, won: false, started: false, elapsed: 0, t0: 0 };
  }
  function save() {
    if (meta && meta.started && !meta.won) meta.elapsed = elapsed();
    var packUndo = undo.slice(-400);
    writeStore({
      stats: stats,
      prefs: prefs,
      meta: {
        seed: meta.seed,
        winnable: meta.winnable,
        moves: meta.moves,
        won: meta.won,
        started: meta.started,
        elapsed: meta.started ? elapsed() : 0
      },
      table: E.pack(board),
      undo: packUndo,
      statsAtWin: statsAtWin
    });
  }
  function load() {
    var data = readStore();
    if (!data) return;
    if (data.stats) stats = data.stats;
    if (data.prefs && (data.prefs.draw === 1 || data.prefs.draw === 3)) prefs = data.prefs;
    statsAtWin = data.statsAtWin || null;
    if (!data.table || !data.meta) return;
    var next = E.unpack(data.table);
    if (!next) return;
    board = next;
    meta = data.meta;
    undo = Array.isArray(data.undo) ? data.undo : [];
    if (meta.started && !meta.won) meta.t0 = Date.now() - (meta.elapsed || 0);
  }
  function paintPresses() {
    $('draw1').setAttribute('aria-pressed', prefs.draw === 1 ? 'true' : 'false');
    $('draw3').setAttribute('aria-pressed', prefs.draw === 3 ? 'true' : 'false');
    $('winnable').setAttribute('aria-pressed', prefs.winnable ? 'true' : 'false');
    undoBtn.disabled = !undo.length;
    $('stuckUndo').disabled = !undo.length;
  }
  function paintStatus() {
    var drawLabel = board.draw === 3 ? 'Draw 3' : 'Draw 1';
    var bits = [drawLabel];
    if (meta.winnable) bits.push('Winnable');
    bits.push(meta.moves + ' moves');
    bits.push(fmt(Math.floor(elapsed() / 1000)));
    bits.push('streak ' + (stats.streak || 0));
    var next = '';
    var nextDraw = prefs.winnable ? 1 : prefs.draw;
    if (nextDraw !== board.draw || !!prefs.winnable !== !!meta.winnable) {
      next = ' Next deal: ' + (prefs.winnable ? 'Winnable' : ('Draw ' + prefs.draw)) + '.';
    }
    statusEl.textContent = bits.join(' · ') + '.' + next;
    paintPresses();
  }
  function suitNode(suit, cls) {
    var span = document.createElement('span');
    span.className = cls;
    span.innerHTML = SUIT_SVG[suit];
    return span;
  }
  function faceNode(card, playable) {
    var node = document.createElement(playable ? 'button' : 'div');
    if (playable) node.type = 'button';
    var court = E.rank(card) >= 10;
    node.className = 'card ' + (E.color(card) ? 'red' : 'black') + (court ? ' is-face' : '') + (playable ? ' playable' : '');
    node.setAttribute('data-id', String(E.idOf(card)));
    var rank = document.createElement('span');
    rank.className = 'rank' + (E.rank(card) === 9 ? ' ten' : '');
    rank.textContent = E.rank(card) === 9 ? '10' : E.RANKS[E.rank(card)];
    node.appendChild(rank);
    node.appendChild(suitNode(E.suit(card), 'mini'));
    if (court) {
      var letter = document.createElement('span');
      letter.className = 'court';
      letter.textContent = E.RANKS[E.rank(card)];
      node.appendChild(letter);
    } else {
      node.appendChild(suitNode(E.suit(card), 'pip'));
    }
    if (!playable) node.setAttribute('aria-hidden', 'true');
    return node;
  }
  function backNode() {
    var node = document.createElement('div');
    node.className = 'back';
    node.setAttribute('aria-hidden', 'true');
    return node;
  }
  function slotNode(kind) {
    var node = document.createElement('div');
    node.className = 'slot';
    if (kind === 'king') node.textContent = 'K';
    else node.appendChild(suitNode(kind, 'pip'));
    return node;
  }
  function render() {
    topEl.replaceChildren();
    tabEl.replaceChildren();
    var stock = document.createElement('button');
    stock.type = 'button';
    stock.id = 'stock';
    stock.className = 'stock-slot';
    if (board.stock.length) {
      stock.appendChild(backNode());
      stock.setAttribute('aria-label', 'Draw, ' + board.stock.length + ' left');
    } else if (board.waste.length) {
      var recycle = slotNode('king');
      recycle.textContent = 'Turn';
      stock.appendChild(recycle);
      stock.setAttribute('aria-label', 'Turn the waste over');
    } else {
      var emptyStock = document.createElement('div');
      emptyStock.className = 'slot';
      emptyStock.setAttribute('aria-hidden', 'true');
      stock.appendChild(emptyStock);
      stock.setAttribute('aria-label', 'Stock is empty');
    }
    topEl.appendChild(stock);

    var waste = document.createElement('div');
    waste.className = 'waste';
    waste.id = 'waste';
    var show = board.waste.slice(-3);
    var offset = Math.max(10, Math.round(parseFloat(getComputedStyle(tableEl).getPropertyValue('--cw')) * 0.32) || 14);
    show.forEach(function (card, i) {
      var playable = i === show.length - 1;
      var node = faceNode(card, playable);
      node.style.left = (i * offset) + 'px';
      node.style.zIndex = String(i + 1);
      if (playable) {
        node.setAttribute('data-origin', 'waste');
        node.setAttribute('aria-label', E.cardName(card) + ', waste');
      }
      waste.appendChild(node);
    });
    if (!show.length) {
      var emptyWaste = document.createElement('div');
      emptyWaste.className = 'slot';
      emptyWaste.setAttribute('aria-hidden', 'true');
      waste.appendChild(emptyWaste);
    }
    topEl.appendChild(waste);

    FOUND_ORDER.forEach(function (suit) {
      var cell = document.createElement('div');
      cell.className = 'found';
      cell.setAttribute('data-drop', 'f');
      cell.setAttribute('data-suit', String(suit));
      if (board.f[suit] > 0) {
        var card = suit * 13 + board.f[suit] - 1;
        var node = faceNode(card, true);
        node.setAttribute('data-origin', 'found');
        node.setAttribute('data-suit', String(suit));
        node.setAttribute('aria-label', E.cardName(card) + ', foundation');
        cell.appendChild(node);
      } else {
        var empty = slotNode(suit);
        empty.setAttribute('aria-hidden', 'true');
        cell.appendChild(empty);
      }
      topEl.appendChild(cell);
    });

    for (var c = 0; c < 7; c++) {
      var col = document.createElement('div');
      col.className = 'col';
      col.setAttribute('data-drop', 't');
      col.setAttribute('data-col', String(c));
      var pile = board.t[c];
      if (!pile.length) col.appendChild(slotNode('king'));
      pile.forEach(function (card, index) {
        var node = E.isUp(card) ? faceNode(card, true) : backNode();
        node.setAttribute('data-id', String(E.idOf(card)));
        if (E.isUp(card)) {
          node.setAttribute('data-origin', 'tab');
          node.setAttribute('data-col', String(c));
          node.setAttribute('data-index', String(index));
          node.setAttribute('aria-label', E.cardName(card) + ', column ' + (c + 1));
        }
        col.appendChild(node);
      });
      tabEl.appendChild(col);
    }
    placeFans();
    placeFans();
    paintStatus();
  }
  function placeFans() {
    var cols = tabEl.querySelectorAll('.col');
    if (!cols.length) return;
    var colH = cols[0].clientHeight;
    var cw = cols[0].clientWidth;
    if (!cw || !colH) return;
    var ch = Math.round(cw * 1.38);
    if (ch > colH * 0.7) ch = Math.max(48, Math.floor(colH * 0.62));
    tableEl.style.setProperty('--cw', cw + 'px');
    tableEl.style.setProperty('--ch', ch + 'px');
    var slack = Math.max(0, colH - ch - 2);
    for (var c = 0; c < 7; c++) {
      var pile = board.t[c];
      var ups = 0;
      var downs = 0;
      var i;
      for (i = 0; i < pile.length - 1; i++) {
        if (E.isUp(pile[i])) ups++;
        else downs++;
      }
      var up = 44;
      var down = 12;
      var need = ups * up + downs * down;
      if (need > 0 && need < slack * 0.5) {
        var grow = Math.min(1.6, (slack * 0.42) / need);
        up = Math.min(52, up * grow);
        down = Math.min(16, down * grow);
        need = ups * up + downs * down;
      }
      if (need > slack && (ups || downs)) {
        var scale = slack / need;
        up *= scale;
        down *= scale;
        if (ups && up < 15) {
          down = Math.min(down, downs ? Math.max(3, (slack - ups * 15) / downs) : 0);
          up = (slack - downs * down) / ups;
        }
      }
      var nodes = cols[c].querySelectorAll('.card, .back');
      var y = 0;
      for (i = 0; i < nodes.length; i++) {
        nodes[i].style.top = y + 'px';
        nodes[i].style.zIndex = String(i + 1);
        if (i < pile.length - 1) y += E.isUp(pile[i]) ? up : down;
      }
    }
  }

  function originOf(node) {
    var kind = node.getAttribute('data-origin');
    if (kind === 'waste') return { t: 'waste' };
    if (kind === 'tab') return { t: 'tab', col: Number(node.getAttribute('data-col')), index: Number(node.getAttribute('data-index')) };
    if (kind === 'found') return { t: 'found', suit: Number(node.getAttribute('data-suit')) };
    return null;
  }
  function idsFor(move) {
    var ids = [];
    if (move.t === 'wf' || move.t === 'wt') ids.push(E.idOf(board.waste[board.waste.length - 1]));
    else if (move.t === 'tf') ids.push(E.idOf(board.t[move.col][board.t[move.col].length - 1]));
    else if (move.t === 'tt') {
      var pile = board.t[move.from];
      for (var i = move.index; i < pile.length; i++) ids.push(E.idOf(pile[i]));
    } else if (move.t === 'ft') ids.push(board.f[move.suit] > 0 ? move.suit * 13 + board.f[move.suit] - 1 : -1);
    return ids.filter(function (id) { return id >= 0; });
  }
  function capture(ids) {
    var map = {};
    ids.forEach(function (id) {
      var node = tableEl.querySelector('[data-id="' + id + '"]');
      if (node) map[id] = node.getBoundingClientRect();
    });
    return map;
  }
  function fly(before) {
    if (reduce) return;
    Object.keys(before).forEach(function (id) {
      var node = tableEl.querySelector('[data-id="' + id + '"]');
      if (!node) return;
      var next = node.getBoundingClientRect();
      var prev = before[id];
      if (Math.abs(prev.left - next.left) < 1 && Math.abs(prev.top - next.top) < 1) return;
      node.classList.add('in-flight');
      var ghost = node.cloneNode(true);
      ghost.classList.remove('in-flight');
      ghost.classList.add('sol-ghost');
      ghost.style.position = 'fixed';
      ghost.style.left = next.left + 'px';
      ghost.style.top = next.top + 'px';
      ghost.style.width = next.width + 'px';
      ghost.style.height = next.height + 'px';
      ghost.style.margin = '0';
      ghost.style.transform = 'translate(' + (prev.left - next.left) + 'px,' + (prev.top - next.top) + 'px)';
      ghost.style.transition = 'transform 160ms cubic-bezier(.2,.7,.2,1)';
      ghost.style.pointerEvents = 'none';
      document.body.appendChild(ghost);
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(function () { ghost.style.transform = 'translate(0,0)'; });
      });
      window.setTimeout(function () {
        if (ghost.parentNode) ghost.parentNode.removeChild(ghost);
        node.classList.remove('in-flight');
      }, 180);
    });
  }
  function setStuck(on) {
    stuckEl.hidden = !on;
  }
  function commit(move, auto) {
    var label = E.moveLabel(board, move);
    var ids = idsFor(move);
    undo.push((auto ? '*' : '') + E.pack(board) + '@' + meta.moves);
    if (undo.length > 400) undo = undo.slice(-400);
    E.apply(board, move);
    meta.moves++;
    if (!meta.started) {
      meta.started = true;
      meta.t0 = Date.now();
      armClock();
    }
    var plan = null;
    var stuck = false;
    if (!auto && !E.won(board)) {
      if (E.allFaceUp(board)) plan = E.planAuto(board);
      if (!(plan && plan.length)) stuck = !E.hasProductiveMove(board);
    }
    setStuck(stuck);
    var before = capture(ids);
    render();
    fly(before);
    if (!auto) say(stuck ? 'No moves left' : label);
    save();
    if (E.won(board)) {
      onWon();
      return;
    }
    if (plan && plan.length) beginAuto(plan);
  }
  function beginAuto(plan) {
    busy = true;
    say('Finishing the table');
    var i = 0;
    function step() {
      if (!busy) return;
      if (i >= plan.length) {
        busy = false;
        if (E.won(board)) onWon();
        return;
      }
      commit(plan[i++], true);
      if (E.won(board)) {
        busy = false;
        return;
      }
      if (reduce) step();
      else autoTimer = window.setTimeout(step, 130);
    }
    if (reduce) step();
    else autoTimer = window.setTimeout(step, 130);
  }
  function restore(raw) {
    var text = raw.charAt(0) === '*' ? raw.slice(1) : raw;
    var at = text.lastIndexOf('@');
    var packed = text.slice(0, at);
    var moves = Number(text.slice(at + 1));
    var next = E.unpack(packed);
    if (!next) return;
    board = next;
    meta.moves = moves;
    meta.won = false;
    if (statsAtWin) {
      stats = statsAtWin;
      statsAtWin = null;
    }
    if (winDlg.open) winDlg.close();
    setStuck(false);
    render();
    save();
    say('Undid the last move');
  }
  function undoMove() {
    if (!undo.length) return;
    busy = false;
    window.clearTimeout(autoTimer);
    var raw = undo[undo.length - 1];
    if (raw.charAt(0) === '*') {
      while (undo.length && undo[undo.length - 1].charAt(0) === '*') raw = undo.pop();
    } else raw = undo.pop();
    restore(raw);
  }
  function abandon() {
    if (meta && meta.moves > 0 && !meta.won) {
      stats.played = (stats.played || 0) + 1;
      stats.streak = 0;
      statsAtWin = null;
    }
  }
  function begin(seed, draw, winnable) {
    busy = false;
    window.clearTimeout(autoTimer);
    board = E.deal(seed, draw);
    meta = blankMeta(seed, draw, winnable);
    undo = [];
    statsAtWin = null;
    if (winDlg.open) winDlg.close();
    setStuck(false);
    render();
    save();
    say(winnable ? 'Winnable deal' : (draw === 3 ? 'Draw 3 deal' : 'Draw 1 deal'));
  }
  function randomSeed() {
    var seed = (Math.random() * 0x100000000) >>> 0;
    if (seed === 0) seed = 1;
    return seed;
  }
  function newGame() {
    abandon();
    if (prefs.winnable) {
      var seed = E.SEEDS[stats.cursor % E.SEEDS.length];
      stats.cursor = (stats.cursor || 0) + 1;
      begin(seed, 1, true);
    } else begin(randomSeed(), prefs.draw === 3 ? 3 : 1, false);
  }
  function setDraw(draw) {
    prefs.draw = draw;
    prefs.winnable = false;
    if (meta && meta.moves === 0 && !meta.won) {
      begin(randomSeed(), draw, false);
      return;
    }
    paintStatus();
    save();
  }
  function setWinnable(on) {
    prefs.winnable = on;
    if (on) prefs.draw = 1;
    if (meta && meta.moves === 0 && !meta.won) {
      newGame();
      return;
    }
    paintStatus();
    save();
  }
  function legal(origin, move) {
    if (!move) return false;
    var list = E.movesFrom(board, origin, false);
    for (var i = 0; i < list.length; i++) {
      if (JSON.stringify(list[i]) === JSON.stringify(move)) return true;
    }
    return false;
  }
  function refuse(node) {
    if (!node) return;
    say('No move for that card');
    if (reduce) return;
    node.classList.add('nope');
    window.setTimeout(function () { node.classList.remove('nope'); }, 200);
  }
  function playOrigin(origin, node) {
    if (busy || !origin) return;
    var move = E.bestMove(board, origin);
    if (!move) {
      refuse(node);
      return;
    }
    commit(move, false);
  }
  function dropMove(origin, el) {
    if (!el) return null;
    var kind = el.getAttribute('data-drop');
    if (kind === 'f') {
      if (origin.t === 'waste') return { t: 'wf' };
      if (origin.t === 'tab' && origin.index === board.t[origin.col].length - 1) return { t: 'tf', col: origin.col };
      return null;
    }
    if (kind === 't') {
      var col = Number(el.getAttribute('data-col'));
      if (origin.t === 'waste') return { t: 'wt', col: col };
      if (origin.t === 'tab') {
        if (col === origin.col) return null;
        return { t: 'tt', from: origin.col, index: origin.index, to: col };
      }
      if (origin.t === 'found') return { t: 'ft', suit: origin.suit, col: col };
    }
    return null;
  }
  function slotAt(x, y) {
    var nodes = tableEl.querySelectorAll('[data-drop]');
    var found = null;
    var best = Infinity;
    for (var i = 0; i < nodes.length; i++) {
      var rect = nodes[i].getBoundingClientRect();
      var left = rect.left;
      var right = rect.right;
      var top = rect.top;
      var bottom = rect.bottom;
      if (rect.width < 44) right = left + 44;
      if (rect.height < 44) bottom = top + 44;
      if (x < left || x > right || y < top || y > bottom) continue;
      var dx = x - (left + rect.width / 2);
      var dy = y - (top + Math.min(rect.height, 80) / 2);
      var dist = dx * dx + dy * dy;
      if (dist < best) {
        best = dist;
        found = nodes[i];
      }
    }
    return found;
  }
  function clearDrag() {
    document.body.classList.remove('sol-dragging');
    tableEl.querySelectorAll('.hot').forEach(function (node) { node.classList.remove('hot'); });
    if (drag && drag.ghost && drag.ghost.parentNode) drag.ghost.parentNode.removeChild(drag.ghost);
    drag = null;
  }
  function onDown(event) {
    if (event.button !== 0 || busy || drag) return;
    var stock = event.target.closest('#stock');
    var card = event.target.closest('.card.playable');
    if (!stock && !card) return;
    drag = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      ox: event.clientX,
      oy: event.clientY,
      stock: !!stock,
      card: card,
      origin: card ? originOf(card) : null,
      moved: false,
      ghost: null
    };
    tableEl.setPointerCapture(event.pointerId);
  }
  function onMove(event) {
    if (!drag || event.pointerId !== drag.id) return;
    var dx = event.clientX - drag.x;
    var dy = event.clientY - drag.y;
    if (!drag.moved && (dx * dx + dy * dy) > 36 && drag.card) {
      drag.moved = true;
      document.body.classList.add('sol-dragging');
      var ghost = document.createElement('div');
      ghost.className = 'sol-ghost';
      var rect = drag.card.getBoundingClientRect();
      drag.ox = event.clientX - rect.left;
      drag.oy = event.clientY - rect.top;
      if (drag.origin && drag.origin.t === 'tab') {
        var pile = board.t[drag.origin.col];
        var peek = 18;
        for (var i = drag.origin.index; i < pile.length; i++) {
          var bit = faceNode(pile[i], false);
          bit.style.top = ((i - drag.origin.index) * peek) + 'px';
          bit.style.position = 'absolute';
          ghost.appendChild(bit);
        }
        ghost.style.height = (rect.height + (pile.length - drag.origin.index - 1) * peek) + 'px';
      } else {
        ghost.appendChild(drag.card.cloneNode(true));
      }
      ghost.style.width = rect.width + 'px';
      document.body.appendChild(ghost);
      drag.ghost = ghost;
      event.preventDefault();
    }
    if (!drag.moved || !drag.ghost) return;
    event.preventDefault();
    drag.ghost.style.left = (event.clientX - drag.ox) + 'px';
    drag.ghost.style.top = (event.clientY - drag.oy) + 'px';
    tableEl.querySelectorAll('.hot').forEach(function (node) { node.classList.remove('hot'); });
    var slot = slotAt(event.clientX, event.clientY);
    if (slot) slot.classList.add('hot');
  }
  function onUp(event) {
    if (!drag || event.pointerId !== drag.id) return;
    pointerHandled = true;
    var info = drag;
    var slot = info.moved ? slotAt(event.clientX, event.clientY) : null;
    clearDrag();
    if (info.stock && !info.moved) {
      if (board.stock.length) commit({ t: 'draw' }, false);
      else if (board.waste.length) commit({ t: 'recycle' }, false);
      else say('The stock is empty');
      return;
    }
    if (!info.origin) return;
    if (!info.moved) {
      playOrigin(info.origin, info.card);
      return;
    }
    var move = dropMove(info.origin, slot);
    if (move && legal(info.origin, move)) commit(move, false);
    else if (slot) refuse(info.card);
  }
  function onKey(event) {
    var card = event.target.closest && event.target.closest('.card.playable');
    if (!card || busy) return;
    var origin = originOf(card);
    var key = event.key;
    if (key >= '1' && key <= '7') {
      event.preventDefault();
      var move = dropMove(origin, tabEl.querySelector('.col[data-col="' + (Number(key) - 1) + '"]'));
      if (move && legal(origin, move)) commit(move, false);
      else refuse(card);
    } else if (key === 'f' || key === 'F') {
      event.preventDefault();
      var found = null;
      if (origin.t === 'waste') found = { t: 'wf' };
      else if (origin.t === 'tab') found = { t: 'tf', col: origin.col };
      if (found && legal(origin, found)) commit(found, false);
      else refuse(card);
    }
  }
  function onWon() {
    if (meta.won) return;
    meta.won = true;
    meta.elapsed = elapsed();
    window.clearInterval(clockTimer);
    statsAtWin = JSON.parse(JSON.stringify(stats));
    stats.wins = (stats.wins || 0) + 1;
    stats.played = (stats.played || 0) + 1;
    stats.streak = (stats.streak || 0) + 1;
    if (stats.streak > (stats.bestStreak || 0)) stats.bestStreak = stats.streak;
    var secs = Math.floor(meta.elapsed / 1000);
    if (!stats.bestTime || secs < stats.bestTime) stats.bestTime = secs;
    if (!stats.bestMoves || meta.moves < stats.bestMoves) stats.bestMoves = meta.moves;
    var line = 'Cleared in ' + fmt(secs) + ', ' + meta.moves + ' moves. Streak ' + stats.streak + '.';
    if (stats.bestStreak > stats.streak) line += ' Best streak ' + stats.bestStreak + '.';
    winText.textContent = line;
    save();
    paintStatus();
    say(line);
    if (!winDlg.open) winDlg.showModal();
    $('winNew').focus();
  }
  function armClock() {
    window.clearInterval(clockTimer);
    if (!meta || !meta.started || meta.won) return;
    clockTimer = window.setInterval(paintStatus, 500);
  }
  function forceSeed(seed) {
    prefs.winnable = true;
    prefs.draw = 1;
    begin(seed, 1, true);
  }

  var year = $('yr');
  if (year) year.textContent = String(new Date().getFullYear());
  load();
  var params = new URLSearchParams(location.search);
  var asked = Number(params.get('deal'));
  if (asked === (asked | 0) && E.SEEDS.indexOf(asked) >= 0) forceSeed(asked);
  else if (!board) begin(randomSeed(), 1, false);
  else {
    var stuckOnLoad = !meta.won && !E.hasProductiveMove(board);
    setStuck(stuckOnLoad);
    render();
    if (meta.won) {
      winText.textContent = 'This deal is already cleared. Streak ' + (stats.streak || 0) + '.';
      if (!winDlg.open) winDlg.showModal();
    } else {
      armClock();
      if (stuckOnLoad) say('No moves left');
    }
  }
  window.addEventListener('resize', placeFans);
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      if (meta && meta.started && !meta.won) meta.elapsed = elapsed();
      save();
      window.clearInterval(clockTimer);
    } else if (meta && meta.started && !meta.won) {
      meta.t0 = Date.now() - (meta.elapsed || 0);
      armClock();
    }
  });
  window.addEventListener('pagehide', save);
  tableEl.addEventListener('pointerdown', onDown);
  tableEl.addEventListener('pointermove', onMove);
  tableEl.addEventListener('pointerup', onUp);
  tableEl.addEventListener('pointercancel', onUp);
  tableEl.addEventListener('click', function (event) {
    if (pointerHandled) {
      pointerHandled = false;
      event.preventDefault();
      return;
    }
    var stock = event.target.closest('#stock');
    if (stock) {
      if (board.stock.length) commit({ t: 'draw' }, false);
      else if (board.waste.length) commit({ t: 'recycle' }, false);
      else say('The stock is empty');
      return;
    }
    var card = event.target.closest('.card.playable');
    if (card) playOrigin(originOf(card), card);
  });
  tableEl.addEventListener('keydown', onKey);
  tableEl.addEventListener('touchmove', function (event) {
    if (drag && drag.moved) event.preventDefault();
  }, { passive: false });
  $('stuckUndo').addEventListener('click', undoMove);
  $('stuckNew').addEventListener('click', newGame);
  $('newDeal').addEventListener('click', newGame);
  $('draw1').addEventListener('click', function () { setDraw(1); });
  $('draw3').addEventListener('click', function () { setDraw(3); });
  $('winnable').addEventListener('click', function () { setWinnable(!prefs.winnable); });
  undoBtn.addEventListener('click', undoMove);
  $('howBtn').addEventListener('click', function () { howDlg.showModal(); });
  $('howClose').addEventListener('click', function () { howDlg.close(); });
  $('winNew').addEventListener('click', newGame);
  document.addEventListener('keydown', function (event) {
    var tag = (event.target && event.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return;
    if ((event.key === 'z' || event.key === 'Z') && !event.altKey) {
      if (event.target.closest && event.target.closest('.card')) return;
      event.preventDefault();
      undoMove();
    } else if ((event.key === 'n' || event.key === 'N') && !event.ctrlKey && !event.metaKey && !event.altKey) {
      if (howDlg.open) return;
      newGame();
    }
  });
})();
