/* Tide Pool. Swap neighbors, match three, clear a short level. */
(function (root) {
  'use strict';

  var COLS = 6;
  var ROWS = 6;
  var TYPES = ['star', 'crab', 'shell', 'urchin', 'anemone', 'snail'];
  var CREATURES = {
    star: { name: 'starfish', plural: 'starfish' },
    crab: { name: 'crab', plural: 'crabs' },
    shell: { name: 'shell', plural: 'shells' },
    urchin: { name: 'urchin', plural: 'urchins' },
    anemone: { name: 'anemone', plural: 'anemones' },
    snail: { name: 'snail', plural: 'snails' }
  };

  /* Targets are the low end of measured play, so a careful swap clears the
     level and a clean run has moves left for extra stars. */
  var LEVELS = [
    { id: 1, kind: 'score', target: 480, moves: 12, types: 4, star2: 3, star3: 6 },
    { id: 2, kind: 'clear', creature: 'star', target: 10, moves: 12, types: 4, star2: 3, star3: 6 },
    { id: 3, kind: 'score', target: 650, moves: 15, types: 4, star2: 3, star3: 6 },
    { id: 4, kind: 'clear', creature: 'crab', target: 14, moves: 14, types: 4, star2: 3, star3: 6 },
    { id: 5, kind: 'score', target: 560, moves: 14, types: 5, star2: 3, star3: 5 },
    { id: 6, kind: 'clear', creature: 'shell', target: 10, moves: 14, types: 5, star2: 2, star3: 5 },
    { id: 7, kind: 'clear', creature: 'urchin', target: 11, moves: 15, types: 5, star2: 2, star3: 5 },
    { id: 8, kind: 'score', target: 640, moves: 15, types: 5, star2: 2, star3: 5 },
    { id: 9, kind: 'clear', creature: 'anemone', target: 8, moves: 15, types: 6, star2: 2, star3: 5 },
    { id: 10, kind: 'score', target: 620, moves: 15, types: 6, star2: 2, star3: 5 },
    { id: 11, kind: 'clear', creature: 'snail', target: 8, moves: 16, types: 6, star2: 2, star3: 4 },
    { id: 12, kind: 'clear', creature: 'star', target: 8, moves: 16, types: 6, star2: 2, star3: 4 },
    { id: 13, kind: 'score', target: 660, moves: 16, types: 6, star2: 2, star3: 4 },
    { id: 14, kind: 'clear', creature: 'crab', target: 8, moves: 16, types: 6, star2: 2, star3: 4 },
    { id: 15, kind: 'score', target: 720, moves: 18, types: 6, star2: 2, star3: 4 }
  ];

  var SVG = {
    star: '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M16 1.2 19.6 11l10.2-.4-8 6.4 3 9.8L16 21.2 7.2 26.8l3-9.8-8-6.4 10.2.4z"/></svg>',
    crab: '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="6.4" cy="11" r="3.3" fill="currentColor"/><circle cx="25.6" cy="11" r="3.3" fill="currentColor"/><circle cx="5.5" cy="10.2" r="1.05" fill="var(--eye)"/><circle cx="24.7" cy="10.2" r="1.05" fill="var(--eye)"/><ellipse cx="16" cy="17.6" rx="7.2" ry="5.4" fill="currentColor"/><circle cx="13.3" cy="16.6" r="1.2" fill="var(--eye)"/><circle cx="18.7" cy="16.6" r="1.2" fill="var(--eye)"/><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M10 22.2 8 27M13.2 23v4.2M18.8 23v4.2M22 22.2 24 27"/></svg>',
    shell: '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M4 20.5C4 11 9 5.5 16 5.5S28 11 28 20.5H4z"/><path fill="none" stroke="var(--eye)" stroke-width="1.35" stroke-linecap="round" d="M16 8v12M9.5 14c1.8 2.4 4 4.6 6.5 6M22.5 14c-1.8 2.4-4 4.6-6.5 6M7.2 17.5c2.4 2 5.2 3.6 8.8 4.6M24.8 17.5c-2.4 2-5.2 3.6-8.8 4.6"/><path fill="currentColor" d="M5 21.2h22v3.6c0 1.2-1 2.2-2.2 2.2H7.2c-1.2 0-2.2-1-2.2-2.2z"/></svg>',
    urchin: '<svg viewBox="0 0 32 32" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M16 1.2v5.2M16 25.6v5.2M1.2 16h5.2M25.6 16h5.2M5.2 5.2l3.8 3.8M23 23l3.8 3.8M26.8 5.2 23 9M9 23l-3.8 3.8M16 3.2 13.2 8M16 3.2 18.8 8"/></g><circle cx="16" cy="16" r="7" fill="currentColor"/></svg>',
    anemone: '<svg viewBox="0 0 32 32" aria-hidden="true"><g fill="currentColor"><rect x="3.2" y="12" width="3.4" height="12" rx="1.7"/><rect x="8.2" y="7" width="3.4" height="17" rx="1.7"/><rect x="13.3" y="3.2" width="3.4" height="20.8" rx="1.7"/><rect x="18.4" y="7" width="3.4" height="17" rx="1.7"/><rect x="23.4" y="12" width="3.4" height="12" rx="1.7"/><ellipse cx="15" cy="25.4" rx="12" ry="4"/></g></svg>',
    snail: '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M3 24.2c2-.6 5.4-1.2 9-.2 0-1.6 1.4-4.6 4.2-5.6 3.2 2.2 7.4 2.4 9.2 5.8H3z"/><circle cx="20.5" cy="13" r="6.6" fill="currentColor"/><circle cx="20.5" cy="13" r="3.1" fill="var(--eye)"/><circle cx="20.5" cy="13" r="1.3" fill="currentColor"/><path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" d="M8 22.4V16.2M11.4 22.4V15"/><circle cx="8" cy="15.2" r="1.3" fill="currentColor"/><circle cx="11.4" cy="14" r="1.3" fill="currentColor"/></svg>'
  };

  function makeRng(seed) {
    var s = (seed >>> 0) || 1;
    return {
      next: function () {
        s = (Math.imul(1664525, s) + 1013904223) >>> 0;
        return s / 4294967296;
      },
      fork: function () {
        return makeRng(s);
      }
    };
  }

  function clone(board) {
    var out = [];
    for (var r = 0; r < ROWS; r++) out.push(board[r].slice());
    return out;
  }

  function typesOf(typeCount) {
    return TYPES.slice(0, typeCount);
  }

  function matchesAt(board, r, c, type) {
    if (c >= 2 && board[r][c - 1] === type && board[r][c - 2] === type) return true;
    if (r >= 2 && board[r - 1][c] === type && board[r - 2][c] === type) return true;
    return false;
  }

  function pick(rng, types, board, r, c) {
    var order = types.slice();
    for (var i = order.length - 1; i > 0; i--) {
      var j = Math.floor(rng.next() * (i + 1));
      var tmp = order[i];
      order[i] = order[j];
      order[j] = tmp;
    }
    for (var k = 0; k < order.length; k++) {
      if (!matchesAt(board, r, c, order[k])) return order[k];
    }
    return order[0];
  }

  function spawn(rng, types) {
    return types[Math.floor(rng.next() * types.length)];
  }

  function findMatches(board) {
    var groups = [];
    var r, c, start, type;
    for (r = 0; r < ROWS; r++) {
      c = 0;
      while (c < COLS) {
        type = board[r][c];
        start = c;
        while (c < COLS && board[r][c] === type) c++;
        if (type && c - start >= 3) {
          var rowGroup = [];
          for (var k = start; k < c; k++) rowGroup.push({ r: r, c: k });
          groups.push(rowGroup);
        }
      }
    }
    for (c = 0; c < COLS; c++) {
      r = 0;
      while (r < ROWS) {
        type = board[r][c];
        start = r;
        while (r < ROWS && board[r][c] === type) r++;
        if (type && r - start >= 3) {
          var colGroup = [];
          for (var n = start; n < r; n++) colGroup.push({ r: n, c: c });
          groups.push(colGroup);
        }
      }
    }
    return groups;
  }

  function swap(board, a, b) {
    var tmp = board[a.r][a.c];
    board[a.r][a.c] = board[b.r][b.c];
    board[b.r][b.c] = tmp;
  }

  function adjacent(a, b) {
    if (!a || !b) return false;
    return Math.abs(a.r - b.r) + Math.abs(a.c - b.c) === 1;
  }

  function inBounds(cell) {
    return cell.r >= 0 && cell.c >= 0 && cell.r < ROWS && cell.c < COLS;
  }

  function wouldMatch(board, a, b) {
    swap(board, a, b);
    var yes = findMatches(board).length > 0;
    swap(board, a, b);
    return yes;
  }

  function firstMove(board) {
    for (var r = 0; r < ROWS; r++) {
      for (var c = 0; c < COLS; c++) {
        var right = { r: r, c: c + 1 };
        var down = { r: r + 1, c: c };
        var here = { r: r, c: c };
        if (right.c < COLS && wouldMatch(board, here, right)) return [here, right];
        if (down.r < ROWS && wouldMatch(board, here, down)) return [here, down];
      }
    }
    return null;
  }

  function hasMove(board) {
    return firstMove(board) !== null;
  }

  function gravity(board, rng, types) {
    var r, c;
    for (c = 0; c < COLS; c++) {
      var stack = [];
      for (r = ROWS - 1; r >= 0; r--) {
        if (board[r][c]) stack.push(board[r][c]);
      }
      for (r = ROWS - 1; r >= 0; r--) {
        board[r][c] = stack.length ? stack.shift() : null;
      }
    }
    for (r = 0; r < ROWS; r++) {
      for (c = 0; c < COLS; c++) {
        if (!board[r][c]) board[r][c] = spawn(rng, types);
      }
    }
  }

  function reshuffle(board, rng, types) {
    var flat = [];
    var r, c, i;
    for (r = 0; r < ROWS; r++) {
      for (c = 0; c < COLS; c++) flat.push(board[r][c]);
    }
    for (var attempt = 0; attempt < 50; attempt++) {
      for (i = flat.length - 1; i > 0; i--) {
        var j = Math.floor(rng.next() * (i + 1));
        var tmp = flat[i];
        flat[i] = flat[j];
        flat[j] = tmp;
      }
      i = 0;
      for (r = 0; r < ROWS; r++) {
        for (c = 0; c < COLS; c++) board[r][c] = flat[i++];
      }
      if (!findMatches(board).length && hasMove(board)) return;
    }
    for (r = 0; r < ROWS; r++) {
      for (c = 0; c < COLS; c++) board[r][c] = pick(rng, types, board, r, c);
    }
    if (!hasMove(board)) {
      board[0][0] = types[0];
      board[0][1] = types[0];
      board[0][2] = types[1];
      board[1][2] = types[0];
    }
  }

  function settle(board, rng, typeCount) {
    var types = typesOf(typeCount);
    var out = { score: 0, cleared: {}, chain: 0, steps: [], reshuffled: false };
    var guard = 0;
    while (guard++ < 16) {
      var groups = findMatches(board);
      if (!groups.length) {
        if (!hasMove(board)) {
          reshuffle(board, rng, types);
          out.reshuffled = true;
          out.steps.push({ kind: 'reshuffle', board: clone(board) });
          if (findMatches(board).length) continue;
        }
        break;
      }
      out.chain += 1;
      var seen = {};
      var cells = [];
      var longest = 0;
      groups.forEach(function (group) {
        if (group.length > longest) longest = group.length;
        group.forEach(function (cell) {
          var key = cell.r + ',' + cell.c;
          if (seen[key]) return;
          seen[key] = 1;
          cells.push({ r: cell.r, c: cell.c, type: board[cell.r][cell.c] });
        });
      });
      var gained = cells.length * 10;
      if (out.chain > 1) gained += 8 * (out.chain - 1);
      if (longest >= 4) gained += 20;
      if (longest >= 5) gained += 30;
      out.score += gained;
      cells.forEach(function (cell) {
        out.cleared[cell.type] = (out.cleared[cell.type] || 0) + 1;
        board[cell.r][cell.c] = null;
      });
      gravity(board, rng, types);
      out.steps.push({
        kind: 'clear',
        cells: cells,
        gained: gained,
        chain: out.chain,
        board: clone(board)
      });
    }
    return out;
  }

  function fill(rng, typeCount) {
    var types = typesOf(typeCount);
    var board = [];
    for (var r = 0; r < ROWS; r++) {
      board[r] = [];
      for (var c = 0; c < COLS; c++) board[r][c] = pick(rng, types, board, r, c);
    }
    if (!hasMove(board)) reshuffle(board, rng, types);
    return board;
  }

  function eachPair(fn) {
    for (var r = 0; r < ROWS; r++) {
      for (var c = 0; c < COLS; c++) {
        if (c + 1 < COLS) fn({ r: r, c: c }, { r: r, c: c + 1 });
        if (r + 1 < ROWS) fn({ r: r, c: c }, { r: r + 1, c: c });
      }
    }
  }

  function bestMove(board, rng, level) {
    var best = null;
    var bestRank = -1;
    eachPair(function (a, b) {
      if (!wouldMatch(board, a, b)) return;
      var copy = clone(board);
      var trial = rng.fork();
      swap(copy, a, b);
      var settled = settle(copy, trial, level.types);
      var goal = level.kind === 'clear' ? (settled.cleared[level.creature] || 0) : settled.score;
      var rank = goal * 100000 + settled.score + settled.chain * 10;
      if (rank > bestRank) {
        bestRank = rank;
        best = [{ r: a.r, c: a.c }, { r: b.r, c: b.c }];
      }
    });
    return best;
  }

  function firstPolicy(board) {
    var move = firstMove(board);
    if (!move) return null;
    return [{ r: move[0].r, c: move[0].c }, { r: move[1].r, c: move[1].c }];
  }

  function bestPolicy(board, rng, level) {
    return bestMove(board, rng, level);
  }

  function simulate(level, seed, policy) {
    var rng = makeRng(seed);
    var board = fill(rng, level.types);
    var score = 0;
    var cleared = 0;
    var movesLeft = level.moves;
    var timeline = [];
    var guard = 0;
    while (movesLeft > 0 && guard++ < 40) {
      if (!hasMove(board)) reshuffle(board, rng, typesOf(level.types));
      var move = policy(board, rng, level);
      if (!move) break;
      swap(board, move[0], move[1]);
      var settled = settle(board, rng, level.types);
      score += settled.score;
      cleared += settled.cleared[level.creature] || 0;
      movesLeft -= 1;
      timeline.push({ score: score, cleared: cleared, movesLeft: movesLeft });
    }
    return { score: score, cleared: cleared, movesLeft: movesLeft, timeline: timeline };
  }

  function judge(level, sim) {
    var key = level.kind === 'score' ? 'score' : 'cleared';
    var hit = null;
    for (var i = 0; i < sim.timeline.length; i++) {
      if (sim.timeline[i][key] >= level.target) {
        hit = sim.timeline[i];
        break;
      }
    }
    var won = !!hit;
    var movesLeft = won ? hit.movesLeft : 0;
    var stars = 0;
    if (won) {
      stars = 1;
      if (movesLeft >= level.star2) stars = 2;
      if (movesLeft >= level.star3) stars = 3;
    }
    return {
      won: won,
      stars: stars,
      movesLeft: movesLeft,
      score: sim.score,
      cleared: sim.cleared
    };
  }

  function deal(level, randomFn) {
    var roll = randomFn || Math.random;
    var base = (roll() * 0x100000000) >>> 0;
    var tries = level.id <= 3 ? 10 : 18;
    var fallback = (base || 1);
    for (var i = 0; i < tries; i++) {
      var seed = (base + i * 7919) >>> 0 || 1;
      var judged = judge(level, simulate(level, seed, bestPolicy));
      if (judged.won) return seed;
      fallback = seed;
    }
    return fallback;
  }

  function blurb(level) {
    if (level.kind === 'score') {
      return 'Score ' + level.target.toLocaleString('en-US') + ' in ' + level.moves + ' moves';
    }
    var creature = CREATURES[level.creature];
    var noun = level.target === 1 ? creature.name : creature.plural;
    return 'Clear ' + level.target + ' ' + noun;
  }

  var api = {
    COLS: COLS,
    ROWS: ROWS,
    TYPES: TYPES,
    CREATURES: CREATURES,
    LEVELS: LEVELS,
    SVG: SVG,
    makeRng: makeRng,
    clone: clone,
    fill: fill,
    findMatches: findMatches,
    swap: swap,
    adjacent: adjacent,
    inBounds: inBounds,
    wouldMatch: wouldMatch,
    hasMove: hasMove,
    settle: settle,
    reshuffle: reshuffle,
    simulate: simulate,
    judge: judge,
    deal: deal,
    firstPolicy: firstPolicy,
    bestPolicy: bestPolicy,
    blurb: blurb
  };
  root.TidePool = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof document === 'undefined') return;

  var KEY = 'mondosupreme.tidepool.v1';
  var save = loadSave();
  var run = null;
  var busy = false;
  function setBusy(value) {
    busy = value;
    document.documentElement.dataset.tideBusy = value ? '1' : '0';
  }
  var drag = null;
  var lastPointerTap = 0;
  var cursor = { r: 0, c: 0 };
  var HINT_MS = 6000;
  var hintTimer = 0;

  var mapEl = document.getElementById('map');
  var playEl = document.getElementById('play');
  var levelsEl = document.getElementById('levels');
  var boardEl = document.getElementById('board');
  var goalEl = document.getElementById('goal');
  var movesEl = document.getElementById('moves');
  var scoreEl = document.getElementById('score');
  var starEl = document.getElementById('starLine');
  var noteEl = document.getElementById('note');
  var floatEl = document.getElementById('float');
  var statusEl = document.getElementById('status');
  var soundBtn = document.getElementById('soundBtn');
  var backBtn = document.getElementById('backBtn');
  var retryBtn = document.getElementById('retryBtn');
  var nextBtn = document.getElementById('nextBtn');
  var yearEl = document.getElementById('yr');

  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  function loadSave() {
    var data = { unlocked: 1, stars: {}, best: {}, sound: false };
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) return data;
      var parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        data.unlocked = Math.max(1, Math.min(LEVELS.length, parsed.unlocked || 1));
        data.stars = parsed.stars && typeof parsed.stars === 'object' ? parsed.stars : {};
        data.best = parsed.best && typeof parsed.best === 'object' ? parsed.best : {};
        data.sound = !!parsed.sound;
      }
    } catch (err) { /* keep the empty save */ }
    return data;
  }

  function writeSave() {
    try { localStorage.setItem(KEY, JSON.stringify(save)); } catch (err) { /* private mode */ }
  }

  function reduced() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function after(ms, fn) {
    if (reduced() || ms <= 0) fn();
    else window.setTimeout(fn, ms);
  }

  function say(text) {
    if (statusEl) statusEl.textContent = text;
  }

  function setNote(text) {
    noteEl.textContent = text || '';
  }

  function showFloat(text) {
    floatEl.textContent = text || '';
    floatEl.classList.remove('is-on');
    if (!text || reduced()) return;
    void floatEl.offsetWidth;
    floatEl.classList.add('is-on');
  }

  function blip(chain, win) {
    if (!save.sound || !window.MONDO_JUICE) return;
    window.MONDO_JUICE.play(win ? 'win' : 'coin', {
      localOn: true,
      pitch: win ? 660 : 460 + (chain || 1) * 80,
      dur: win ? 0.12 : 0.05,
      vol: 0.04
    });
  }

  function paintSound() {
    soundBtn.setAttribute('aria-pressed', save.sound ? 'true' : 'false');
    soundBtn.setAttribute('aria-label', save.sound ? 'Sound on' : 'Sound off');
    soundBtn.classList.toggle('is-on', save.sound);
  }

  function starMarks(count) {
    var html = '';
    for (var i = 0; i < 3; i++) {
      var on = i < count;
      var mark = on
        ? '<path fill="currentColor" d="M8 1.4 9.7 5l4 .5-2.9 2.7.8 3.9L8 10.2 4.4 12.1l.8-3.9L2.3 5.5l4-.5z"/>'
        : '<path fill="none" stroke="currentColor" stroke-width="1.2" d="M8 2.1 9.5 5.1l3.4.4-2.5 2.3.7 3.4L8 9.6 4.9 11.2l.7-3.4L3.1 5.5l3.4-.4z"/>';
      html += '<span class="star' + (on ? ' is-on' : '') + '" aria-hidden="true"><svg viewBox="0 0 16 16">' + mark + '</svg></span>';
    }
    return html;
  }

  function showMap() {
    clearHint();
    run = null;
    setBusy(false);
    mapEl.hidden = false;
    playEl.hidden = true;
    nextBtn.hidden = true;
    levelsEl.replaceChildren();
    LEVELS.forEach(function (level) {
      var open = level.id <= save.unlocked;
      var earned = save.stars[String(level.id)] || 0;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'level-btn';
      if (level.id === save.unlocked) btn.classList.add('is-current');
      btn.disabled = !open;
      var label = 'Level ' + level.id + ', ' + blurb(level);
      label += open ? ', ' + earned + (earned === 1 ? ' star' : ' stars') : ', locked';
      btn.setAttribute('aria-label', label);
      var num = document.createElement('span');
      num.className = 'level-num';
      num.textContent = String(level.id);
      var stars = document.createElement('span');
      stars.className = 'star-row';
      stars.innerHTML = starMarks(open ? earned : 0);
      btn.appendChild(num);
      btn.appendChild(stars);
      btn.addEventListener('click', function () {
        if (open) startLevel(level.id);
      });
      levelsEl.appendChild(btn);
    });
    var current = levelsEl.querySelector('.is-current') || levelsEl.querySelector('button');
    if (current) current.focus();
  }

  function tileButton(type, r, c) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tile';
    btn.dataset.kind = type;
    btn.dataset.r = String(r);
    btn.dataset.c = String(c);
    btn.setAttribute('role', 'gridcell');
    btn.setAttribute('aria-label', CREATURES[type].name + ', row ' + (r + 1) + ', column ' + (c + 1));
    btn.innerHTML = SVG[type];
    btn.tabIndex = cursor.r === r && cursor.c === c ? 0 : -1;
    if (run && run.selected && run.selected.r === r && run.selected.c === c) {
      btn.classList.add('is-selected');
      btn.setAttribute('aria-pressed', 'true');
    }
    return btn;
  }

  function renderBoard(board) {
    var focusTile = document.activeElement && boardEl.contains(document.activeElement);
    boardEl.replaceChildren();
    for (var r = 0; r < ROWS; r++) {
      var row = document.createElement('div');
      row.className = 'board-row';
      row.setAttribute('role', 'row');
      for (var c = 0; c < COLS; c++) row.appendChild(tileButton(board[r][c], r, c));
      boardEl.appendChild(row);
    }
    if (focusTile) {
      var next = tileEl(cursor.r, cursor.c);
      if (next) next.focus();
    }
  }

  function tileEl(r, c) {
    return boardEl.querySelector('[data-r="' + r + '"][data-c="' + c + '"]');
  }

  function playingIdle() {
    return !!(run && !run.over && !busy && playEl && !playEl.hidden && !document.hidden);
  }

  function clearHint() {
    if (hintTimer) {
      window.clearTimeout(hintTimer);
      hintTimer = 0;
    }
    if (!boardEl) return;
    var hinted = boardEl.querySelectorAll('.tile.is-hint');
    for (var i = 0; i < hinted.length; i++) hinted[i].classList.remove('is-hint');
  }

  function showHint() {
    hintTimer = 0;
    if (!playingIdle()) return;
    var move = firstMove(run.board);
    if (!move) return;
    var a = tileEl(move[0].r, move[0].c);
    var b = tileEl(move[1].r, move[1].c);
    if (a) a.classList.add('is-hint');
    if (b) b.classList.add('is-hint');
  }

  function armHint() {
    clearHint();
    if (!playingIdle()) return;
    if (!firstMove(run.board)) return;
    hintTimer = window.setTimeout(showHint, HINT_MS);
  }

  function render() {
    if (run) renderBoard(run.board);
  }

  function updateHud() {
    var level = run.level;
    goalEl.textContent = 'Level ' + level.id + ' · ' + blurb(level);
    movesEl.textContent = run.movesLeft === 1 ? '1 move' : run.movesLeft + ' moves';
    if (level.kind === 'score') {
      scoreEl.textContent = 'Score ' + run.score.toLocaleString('en-US') + ' / ' + level.target.toLocaleString('en-US');
    } else {
      var noun = CREATURES[level.creature];
      scoreEl.textContent = run.cleared + ' / ' + level.target + ' ' + (level.target === 1 ? noun.name : noun.plural);
    }
    var best = save.stars[String(level.id)] || 0;
    starEl.innerHTML = starMarks(run.over ? run.stars : best);
    starEl.setAttribute('aria-label', run.over ? (run.stars + (run.stars === 1 ? ' star' : ' stars')) : ('Best ' + best + (best === 1 ? ' star' : ' stars')));
  }

  function startLevel(id) {
    var level = LEVELS[id - 1];
    var seed = deal(level);
    var rng = makeRng(seed);
    run = {
      level: level,
      rng: rng,
      board: fill(rng, level.types),
      score: 0,
      cleared: 0,
      movesLeft: level.moves,
      selected: null,
      over: false,
      stars: 0,
      token: {}
    };
    cursor = { r: 0, c: 0 };
    setBusy(false);
    mapEl.hidden = true;
    playEl.hidden = false;
    nextBtn.hidden = true;
    retryBtn.hidden = false;
    render();
    updateHud();
    setNote('Tap two neighbors, or swipe.');
    say(blurb(level) + '. ' + level.moves + ' moves.');
    var first = tileEl(0, 0);
    if (first) first.focus();
    armHint();
  }

  function metric() {
    return run.level.kind === 'score' ? run.score : run.cleared;
  }

  function wonNow() {
    return metric() >= run.level.target;
  }

  function finish(didWin) {
    clearHint();
    run.over = true;
    setBusy(false);
    run.selected = null;
    if (didWin) {
      var left = run.movesLeft;
      var stars = 1;
      if (left >= run.level.star2) stars = 2;
      if (left >= run.level.star3) stars = 3;
      run.stars = stars;
      var id = String(run.level.id);
      save.stars[id] = Math.max(save.stars[id] || 0, stars);
      save.best[id] = Math.max(save.best[id] || 0, metric());
      save.unlocked = Math.max(save.unlocked, Math.min(LEVELS.length, run.level.id + 1));
      writeSave();
      var starWord = stars === 1 ? '1 star' : stars + ' stars';
      setNote(starWord + '. The pool clears.');
      say(starWord + '. Level ' + run.level.id + ' cleared.');
      blip(1, true);
      nextBtn.hidden = false;
      nextBtn.textContent = run.level.id < LEVELS.length ? 'Next' : 'Levels';
      nextBtn.focus();
    } else {
      var short = run.level.target - metric();
      var loss = 'Out of moves, ' + short + ' short. Try again.';
      setNote(loss);
      say(loss + ' Level ' + run.level.id + ' is still open.');
      retryBtn.focus();
    }
    updateHud();
    render();
  }

  function markPop(cells) {
    cells.forEach(function (cell) {
      var el = tileEl(cell.r, cell.c);
      if (el) el.classList.add('is-pop');
    });
  }

  function playSteps(result, token, done) {
    if (reduced()) {
      if (!run || run.token !== token) return;
      render();
      updateHud();
      if (result.reshuffled) setNote('No swaps left. The pool stirs.');
      else if (result.chain > 1) setNote('Chain ' + result.chain + ' · +' + result.score);
      else if (result.score) setNote('+' + result.score);
      done();
      return;
    }
    var index = 0;
    function step() {
      if (!run || run.token !== token) return;
      if (index >= result.steps.length) {
        render();
        updateHud();
        done();
        return;
      }
      var frame = result.steps[index++];
      if (frame.kind === 'clear') {
        markPop(frame.cells);
        var label = '+' + frame.gained;
        if (frame.chain > 1) label = 'Chain ' + frame.chain + ' · ' + label;
        showFloat(label);
        blip(frame.chain, false);
        after(160, function () {
          if (!run || run.token !== token) return;
          renderBoard(frame.board);
          after(70, step);
        });
      } else {
        renderBoard(frame.board);
        showFloat('The pool stirs');
        setNote('No swaps left. The pool stirs.');
        after(240, step);
      }
    }
    step();
  }

  function summarize(result) {
    var bits = [];
    if (result.score) bits.push('+' + result.score);
    if (result.chain > 1) bits.push('chain ' + result.chain);
    if (result.reshuffled) bits.push('the pool stirred');
    var line = bits.join(', ');
    if (line) say(line + '. ' + movesEl.textContent + '.');
  }

  function commit(a, b) {
    var token = run.token;
    var beforeOk = wouldMatch(run.board, a, b);
    animateExchange(a, b, beforeOk, function () {
      if (!run || run.token !== token) return;
      if (!beforeOk) {
        setBusy(false);
        armHint();
        setNote('Those neighbors do not line up.');
        say('Those neighbors do not line up.');
        return;
      }
      swap(run.board, a, b);
      var swapped = clone(run.board);
      var result = settle(run.board, run.rng, run.level.types);
      run.movesLeft -= 1;
      run.score += result.score;
      if (run.level.kind === 'clear') run.cleared += result.cleared[run.level.creature] || 0;
      run.selected = null;
      renderBoard(swapped);
      updateHud();
      playSteps(result, token, function () {
        if (!run || run.token !== token) return;
        summarize(result);
        if (wonNow()) finish(true);
        else if (run.movesLeft <= 0) finish(false);
        else {
          setBusy(false);
          armHint();
          if (!reduced()) {
            if (result.reshuffled) setNote('No swaps left. The pool stirs.');
            else if (result.chain > 1) setNote('Chain ' + result.chain + '.');
            else setNote('');
          }
        }
      });
    });
  }

  function animateExchange(a, b, valid, done) {
    if (reduced()) {
      done();
      return;
    }
    var elA = tileEl(a.r, a.c);
    var elB = tileEl(b.r, b.c);
    if (!elA || !elB) {
      done();
      return;
    }
    var ra = elA.getBoundingClientRect();
    var rb = elB.getBoundingClientRect();
    var dx = rb.left - ra.left;
    var dy = rb.top - ra.top;
    elA.style.transform = 'translate(' + dx + 'px,' + dy + 'px)';
    elB.style.transform = 'translate(' + (-dx) + 'px,' + (-dy) + 'px)';
    after(140, function () {
      if (valid) {
        done();
        return;
      }
      elA.style.transform = '';
      elB.style.transform = '';
      after(140, done);
    });
  }

  function select(cell) {
    if (run.selected && run.selected.r === cell.r && run.selected.c === cell.c) {
      run.selected = null;
      render();
      armHint();
      return;
    }
    if (run.selected && adjacent(run.selected, cell)) {
      var from = run.selected;
      run.selected = null;
      setBusy(true);
      commit(from, cell);
      return;
    }
    run.selected = { r: cell.r, c: cell.c };
    cursor = { r: cell.r, c: cell.c };
    render();
    var el = tileEl(cell.r, cell.c);
    if (el) el.focus();
    armHint();
  }

  function cellFromEvent(event) {
    var el = event.target && event.target.closest ? event.target.closest('.tile') : null;
    if (!el || !boardEl.contains(el)) return null;
    return { r: Number(el.dataset.r), c: Number(el.dataset.c) };
  }

  boardEl.addEventListener('pointerdown', function (event) {
    clearHint();
    if (busy || !run || run.over || event.button > 0) return;
    var cell = cellFromEvent(event);
    if (!cell) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, cell: cell, fired: false };
    if (boardEl.setPointerCapture) {
      try { boardEl.setPointerCapture(event.pointerId); } catch (err) { /* already gone */ }
    }
  });

  boardEl.addEventListener('pointermove', function (event) {
    if (!drag || drag.id !== event.pointerId || drag.fired || busy || !run || run.over) return;
    var dx = event.clientX - drag.x;
    var dy = event.clientY - drag.y;
    if (Math.abs(dx) < 18 && Math.abs(dy) < 18) return;
    drag.fired = true;
    var target = Math.abs(dx) > Math.abs(dy)
      ? { r: drag.cell.r, c: drag.cell.c + (dx > 0 ? 1 : -1) }
      : { r: drag.cell.r + (dy > 0 ? 1 : -1), c: drag.cell.c };
    if (!inBounds(target)) return;
    setBusy(true);
    run.selected = null;
    commit(drag.cell, target);
  });

  function endDrag(event) {
    if (!drag || drag.id !== event.pointerId) return;
    var info = drag;
    drag = null;
    if (info.fired || busy || !run || run.over) {
      if (!busy && run && !run.over) armHint();
      return;
    }
    lastPointerTap = Date.now();
    select(info.cell);
  }

  boardEl.addEventListener('pointerup', endDrag);
  boardEl.addEventListener('pointercancel', function () {
    drag = null;
    if (!busy && run && !run.over) armHint();
  });

  boardEl.addEventListener('click', function (event) {
    var cell = cellFromEvent(event);
    if (!cell) return;
    clearHint();
    if (Date.now() - lastPointerTap < 500) return;
    if (busy || !run || run.over) return;
    select(cell);
  });

  document.addEventListener('pointerdown', function () {
    if (!run || playEl.hidden) return;
    clearHint();
  });

  document.addEventListener('keydown', function (event) {
    if (!run || playEl.hidden) return;
    clearHint();
    if (busy || run.over) return;
    var key = event.key;
    var step = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[key];
    if (!step) {
      if (!busy && !run.over) armHint();
      return;
    }
    event.preventDefault();
    var next = { r: cursor.r + step[0], c: cursor.c + step[1] };
    if (!inBounds(next)) {
      armHint();
      return;
    }
    cursor = next;
    render();
    var el = tileEl(cursor.r, cursor.c);
    if (el) el.focus();
    armHint();
  });

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) clearHint();
    else armHint();
  });

  soundBtn.addEventListener('click', function () {
    save.sound = !save.sound;
    writeSave();
    paintSound();
    if (save.sound && window.MONDO_JUICE) window.MONDO_JUICE.unlock();
    blip(1, false);
    if (run && !run.over && !busy && !playEl.hidden) armHint();
  });

  backBtn.addEventListener('click', showMap);
  retryBtn.addEventListener('click', function () {
    if (run) startLevel(run.level.id);
  });
  nextBtn.addEventListener('click', function () {
    if (!run) return;
    if (run.level.id < LEVELS.length) startLevel(run.level.id + 1);
    else showMap();
  });

  paintSound();
  showMap();
})(typeof window !== 'undefined' ? window : globalThis);
