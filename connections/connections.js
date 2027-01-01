(function () {
  'use strict';
  var KEY = 'mondosupreme.puzzles.v1';
  var PUZZLES = [
    { groups: [
      { name: 'Citrus', words: ['Orange', 'Lemon', 'Lime', 'Grapefruit'] },
      { name: 'On the pad', words: ['Countdown', 'Booster', 'Fairing', 'Gantry'] },
      { name: 'In the lineup', words: ['Swell', 'Break', 'Leash', 'Wax'] },
      { name: 'Utensils', words: ['Whisk', 'Ladle', 'Sieve', 'Zester'] }
    ]},
    { groups: [
      { name: 'Harbor birds', words: ['Pelican', 'Heron', 'Osprey', 'Ibis'] },
      { name: 'Cruise day', words: ['Gangway', 'Muster', 'Balcony', 'Embark'] },
      { name: 'Pantry cans', words: ['Tomatoes', 'Chickpeas', 'Coconut', 'Broth'] },
      { name: 'Sky at dusk', words: ['Coral', 'Amber', 'Violet', 'Indigo'] }
    ]},
    { groups: [
      { name: 'Beach kit', words: ['Towel', 'Sunscreen', 'Cooler', 'Chair'] },
      { name: 'Pasta night', words: ['Spaghetti', 'Basil', 'Garlic', 'Parmesan'] },
      { name: 'Bridge words', words: ['Span', 'Piling', 'Draw', 'Causeway'] },
      { name: 'Quiet verbs', words: ['Listen', 'Wait', 'Breathe', 'Notice'] }
    ]},
    { groups: [
      { name: 'Shells', words: ['Conch', 'Olive', 'Cockle', 'Whelk'] },
      { name: 'Breakfast', words: ['Pancake', 'Syrup', 'Butter', 'Buttermilk'] },
      { name: 'Storm talk', words: ['Squall', 'Gust', 'Band', 'Eye'] },
      { name: 'Card suits', words: ['Hearts', 'Clubs', 'Diamonds', 'Spades'] }
    ]},
    { groups: [
      { name: 'Canaveral water', words: ['Inlet', 'Jetty', 'Basin', 'Channel'] },
      { name: 'Curry pot', words: ['Onion', 'Ginger', 'Spinach', 'Rice'] },
      { name: 'Map words', words: ['Legend', 'Scale', 'Compass', 'Grid'] },
      { name: 'Soft sounds', words: ['Hush', 'Murmur', 'Rustle', 'Sigh'] }
    ]},
    { groups: [
      { name: 'Pier snacks', words: ['Fries', 'Cone', 'Slaw', 'Tartar'] },
      { name: 'Garden', words: ['Mulch', 'Trellis', 'Hose', 'Trowel'] },
      { name: 'Night lights', words: ['Beacon', 'Porch', 'Buoy', 'Lantern'] },
      { name: 'Four-letter seas', words: ['Wave', 'Tide', 'Surf', 'Foam'] }
    ]},
    { groups: [
      { name: 'Kitchen heat', words: ['Simmer', 'Broil', 'Roast', 'Sear'] },
      { name: 'Boardwalk', words: ['Arcade', 'Railing', 'Kiosk', 'Bench'] },
      { name: 'Cloud kinds', words: ['Cirrus', 'Stratus', 'Cumulus', 'Nimbus'] },
      { name: 'Holding on', words: ['Clip', 'Knot', 'Latch', 'Strap'] }
    ]},
    { groups: [
      { name: 'Market bags', words: ['Tote', 'Crate', 'Basket', 'Cart'] },
      { name: 'Launch viewers', words: ['Blanket', 'Radio', 'Camera', 'Chair'] },
      { name: 'River bends', words: ['Oxbow', 'Shoal', 'Marsh', 'Creek'] },
      { name: 'Gold tones', words: ['Honey', 'Wheat', 'Sand', 'Brass'] }
    ]}
  ];
  function $(id) { return document.getElementById(id); }
  function eastern(date) {
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(date);
  }
  function hash(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function rng(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function shuffle(list, rand) {
    var copy = list.slice();
    for (var i = copy.length - 1; i > 0; i--) {
      var j = Math.floor(rand() * (i + 1));
      var tmp = copy[i]; copy[i] = copy[j]; copy[j] = tmp;
    }
    return copy;
  }
  function load() {
    try { return JSON.parse(localStorage.getItem(KEY) || 'null') || {}; } catch (e) { return {}; }
  }
  function save(data) { try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (e) {} }
  var today = eastern(new Date());
  var data = load();
  data.connections = data.connections || {};
  data.sudoku = data.sudoku || {};
  var conn = data.connections[today] || { solved: [], mistakes: 0, selected: [], done: false, streak: data.connStreak || 0, guesses: [] };
  if (!Array.isArray(conn.guesses)) conn.guesses = [];
  var size = 6;
  var sudo = null;
  var timerId = 0;

  function puzzle() { return PUZZLES[hash(today) % PUZZLES.length]; }
  function paintConn() {
    var box = $('connGroups');
    var grid = $('connGrid');
    box.textContent = '';
    grid.textContent = '';
    var bank = puzzle();
    var catalog = [];
    bank.groups.forEach(function (group) {
      group.words.forEach(function (word) { catalog.push(word); });
    });
    if (conn.order && conn.order.some(function (word) { return catalog.indexOf(word) < 0; })) conn.order = null;
    if (!conn.selected) conn.selected = [];
    conn.selected = conn.selected.filter(function (word) { return catalog.indexOf(word) >= 0; });
    conn.solved.forEach(function (name) {
      var group = bank.groups.filter(function (g) { return g.name === name; })[0];
      if (!group) return;
      var tier = bank.groups.indexOf(group);
      var row = document.createElement('div');
      row.className = 'conn-group';
      row.dataset.tier = String(tier);
      row.textContent = 'Group ' + (tier + 1) + ' · ' + group.name + ' — ' + group.words.join(', ');
      box.appendChild(row);
    });
    var open = [];
    bank.groups.forEach(function (group) {
      if (conn.solved.indexOf(group.name) >= 0) return;
      group.words.forEach(function (word) { open.push({ word: word, name: group.name }); });
    });
    if (!conn.order) conn.order = shuffle(open.map(function (item) { return item.word; }), rng(hash(today + ':mix')));
    conn.order.forEach(function (word) {
      if (conn.solved.some(function (name) {
        return bank.groups.some(function (g) { return g.name === name && g.words.indexOf(word) >= 0; });
      })) return;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'conn-tile' + (conn.selected.indexOf(word) >= 0 ? ' is-on' : '');
      btn.textContent = word;
      btn.addEventListener('click', function () { toggle(word); });
      grid.appendChild(btn);
    });
    $('connLives').textContent = 'Mistakes ' + conn.mistakes + ' of 4';
    $('connStreak').textContent = 'Streak ' + (data.connStreak || 0);
    $('connSubmit').disabled = conn.done || conn.selected.length !== 4;
  }
  function toggle(word) {
    if (conn.done) return;
    var i = conn.selected.indexOf(word);
    if (i >= 0) conn.selected.splice(i, 1);
    else if (conn.selected.length < 4) conn.selected.push(word);
    persistConn();
    paintConn();
  }
  function persistConn() {
    data.connections[today] = conn;
    save(data);
  }
  function openWords() {
    var bank = puzzle();
    var open = [];
    bank.groups.forEach(function (group) {
      if (conn.solved.indexOf(group.name) >= 0) return;
      group.words.forEach(function (word) { open.push(word); });
    });
    return open;
  }
  function openOrder() {
    var open = openWords();
    var seen = {};
    var order = [];
    (conn.order || []).forEach(function (word) {
      if (open.indexOf(word) >= 0 && !seen[word]) {
        seen[word] = 1;
        order.push(word);
      }
    });
    open.forEach(function (word) {
      if (!seen[word]) order.push(word);
    });
    return order;
  }
  function shuffleOpen() {
    if (conn.done) return;
    var prev = openOrder();
    if (prev.length < 2) return;
    var next = prev.slice();
    var guard = 0;
    do {
      next = shuffle(prev, Math.random);
      guard += 1;
    } while (next.join('\0') === prev.join('\0') && guard < 16);
    if (next.join('\0') === prev.join('\0')) {
      var swap = next[0];
      next[0] = next[1];
      next[1] = swap;
    }
    conn.order = next;
    persistConn();
    paintConn();
  }
  function submitConn() {
    if (conn.selected.length !== 4 || conn.done) return;
    var bank = puzzle();
    var hit = bank.groups.filter(function (group) {
      return group.words.every(function (word) { return conn.selected.indexOf(word) >= 0; });
    })[0];
    if (hit) {
      conn.solved.push(hit.name);
      conn.selected = [];
      if (conn.solved.length === 4) {
        conn.done = true;
        var prev = eastern(new Date(Date.now() - 86400000));
        data.connStreak = data.connLast === prev ? (data.connStreak || 0) + 1 : 1;
        data.connLast = today;
        conn.streak = data.connStreak;
        postScore('connections/' + today, { mistakes: conn.mistakes, streak: data.connStreak });
        $('connMsg').textContent = 'Solved. Share the color grid, not the words.';
      } else $('connMsg').textContent = hit.name + '.';
    } else {
      var key = conn.selected.slice().sort().join();
      if (conn.guesses.indexOf(key) >= 0) {
        $('connMsg').textContent = 'Already guessed.';
      } else {
        conn.guesses.push(key);
        conn.mistakes += 1;
        var one = bank.groups.some(function (group) {
          var n = group.words.filter(function (word) { return conn.selected.indexOf(word) >= 0; }).length;
          return n === 3;
        });
        $('connMsg').textContent = one ? 'One away.' : 'Those four are not a group.';
        if (conn.mistakes >= 4) {
          conn.done = true;
          data.connStreak = 0;
          $('connMsg').textContent = 'Out of mistakes. The groups are saved on this device.';
          bank.groups.forEach(function (group) { if (conn.solved.indexOf(group.name) < 0) conn.solved.push(group.name); });
        }
      }
    }
    persistConn();
    paintConn();
  }
  function shareConn() {
    var bank = puzzle();
    var marks = ['🟨', '🟩', '🟦', '🟪'];
    var rows = [];
    conn.solved.forEach(function (name) {
      var group = bank.groups.filter(function (g) { return g.name === name; })[0];
      if (!group) return;
      rows.push(marks[bank.groups.indexOf(group)].repeat(4));
    });
    var text = 'Mondosupreme Connections ' + today + '\n' + (rows.join('\n') || 'In progress');
    copy(text);
  }

  function buildSudoku(n, seed) {
    var rand = rng(seed);
    var boxR = n === 6 ? 2 : 3;
    var boxC = n === 6 ? 3 : 3;
    var grid = [];
    for (var r = 0; r < n; r++) grid.push(new Array(n).fill(0));
    function ok(r, c, v) {
      for (var i = 0; i < n; i++) if (grid[r][i] === v || grid[i][c] === v) return false;
      var br = Math.floor(r / boxR) * boxR;
      var bc = Math.floor(c / boxC) * boxC;
      for (var rr = 0; rr < boxR; rr++) for (var cc = 0; cc < boxC; cc++) if (grid[br + rr][bc + cc] === v) return false;
      return true;
    }
    function fill(pos) {
      if (pos >= n * n) return true;
      var r = Math.floor(pos / n);
      var c = pos % n;
      var digits = shuffle(Array.apply(null, { length: n }).map(function (_, i) { return i + 1; }), rand);
      for (var k = 0; k < digits.length; k++) {
        if (!ok(r, c, digits[k])) continue;
        grid[r][c] = digits[k];
        if (fill(pos + 1)) return true;
        grid[r][c] = 0;
      }
      return false;
    }
    fill(0);
    var solved = grid.map(function (row) { return row.slice(); });
    if (n === 6) {
      var cells = [];
      for (var r2 = 0; r2 < n; r2++) for (var c2 = 0; c2 < n; c2++) cells.push([r2, c2]);
      cells = shuffle(cells, rand);
      var keep = 18;
      var removed = 0;
      cells.forEach(function (cell) {
        if (n * n - removed <= keep) return;
        var prev = grid[cell[0]][cell[1]];
        grid[cell[0]][cell[1]] = 0;
        if (countSolutions(grid, boxR, boxC) !== 1) grid[cell[0]][cell[1]] = prev;
        else removed += 1;
      });
    } else {
      var cells9 = [];
      var r9, c9, i9, cell9, prev9;
      for (r9 = 0; r9 < n; r9++) for (c9 = 0; c9 < n; c9++) cells9.push([r9, c9]);
      cells9 = shuffle(cells9, rand);
      var target9 = Math.round(n * n * 0.58);
      var removed9 = 0;
      var started9 = Date.now();
      for (i9 = 0; i9 < cells9.length; i9++) {
        if (removed9 >= target9 || Date.now() - started9 > 70) break;
        cell9 = cells9[i9];
        prev9 = grid[cell9[0]][cell9[1]];
        grid[cell9[0]][cell9[1]] = 0;
        if (countSolutions(grid, boxR, boxC, 2048) > 1) grid[cell9[0]][cell9[1]] = prev9;
        else removed9 += 1;
      }
    }
    return { given: grid, solved: solved, values: grid.map(function (row) { return row.slice(); }), notes: {} };
  }
  function countSolutions(source, boxR, boxC, nodeCap) {
    var n = source.length;
    var boxCols = (n / boxC) | 0;
    var boxes = ((n / boxR) | 0) * boxCols;
    var rowMask = [];
    var colMask = [];
    var boxMask = [];
    var empty = [];
    var boxAt = [];
    var r, c, v, pos, bi, bit;
    for (r = 0; r < n; r++) { rowMask.push(0); colMask.push(0); }
    for (bi = 0; bi < boxes; bi++) boxMask.push(0);
    for (r = 0; r < n; r++) {
      for (c = 0; c < n; c++) {
        pos = r * n + c;
        bi = ((r / boxR) | 0) * boxCols + ((c / boxC) | 0);
        boxAt[pos] = bi;
        v = source[r][c];
        if (!v) { empty.push(pos); continue; }
        bit = 1 << v;
        rowMask[r] |= bit;
        colMask[c] |= bit;
        boxMask[bi] |= bit;
      }
    }
    var full = (1 << (n + 1)) - 2;
    var found = 0;
    var nodes = 0;
    var cap = nodeCap || 100000;
    var deadline = nodeCap ? Date.now() + 40 : 0;
    function bitCount(mask) {
      var count = 0;
      while (mask) { mask &= mask - 1; count += 1; }
      return count;
    }
    function search() {
      if (found > 1) return;
      nodes += 1;
      if (nodes > cap || (deadline && (nodes & 63) === 0 && Date.now() > deadline)) { found = 2; return; }
      var bestI = -1;
      var bestMask = 0;
      var bestCount = n + 1;
      var len = empty.length;
      var ei, p, rr, cc, avail, count;
      for (ei = 0; ei < len; ei++) {
        p = empty[ei];
        rr = (p / n) | 0;
        cc = p - rr * n;
        avail = full & ~(rowMask[rr] | colMask[cc] | boxMask[boxAt[p]]);
        count = bitCount(avail);
        if (count === 0) return;
        if (count < bestCount) {
          bestCount = count;
          bestI = ei;
          bestMask = avail;
          if (count === 1) break;
        }
      }
      if (bestI < 0) { found += 1; return; }
      var chosen = empty[bestI];
      var last = empty[len - 1];
      empty[bestI] = last;
      empty.pop();
      var cr = (chosen / n) | 0;
      var cc2 = chosen - cr * n;
      var cbox = boxAt[chosen];
      var mask = bestMask;
      var digit = 1;
      var place;
      while (mask) {
        place = 1 << digit;
        if (mask & place) {
          rowMask[cr] |= place;
          colMask[cc2] |= place;
          boxMask[cbox] |= place;
          search();
          rowMask[cr] ^= place;
          colMask[cc2] ^= place;
          boxMask[cbox] ^= place;
          if (found > 1) break;
          mask ^= place;
        }
        digit += 1;
      }
      empty.push(chosen);
      if (bestI !== empty.length - 1) {
        empty[empty.length - 1] = last;
        empty[bestI] = chosen;
      }
    }
    search();
    return found;
  }
  function ensureSudo() {
    var slot = data.sudoku[size + ':' + today];
    if (!slot) {
      slot = buildSudoku(size, hash(today + ':' + size));
      slot.started = 0;
      slot.ended = 0;
      slot.notesOn = false;
      slot.selected = 0;
      data.sudoku[size + ':' + today] = slot;
      save(data);
    }
    sudo = slot;
  }
  function paintSudo() {
    ensureSudo();
    finishSudo();
    var n = size;
    var host = $('sudo');
    host.textContent = '';
    host.classList.toggle('sudo-6', n === 6);
    host.classList.toggle('sudo-9', n === 9);
    var boxR = n === 6 ? 2 : 3;
    var boxC = 3;
    for (var i = 0; i < n * n; i++) {
      var r = Math.floor(i / n);
      var c = i % n;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'sudo-cell';
      if (sudo.given[r][c]) btn.classList.add('is-given');
      if (sudo.selected === i) btn.classList.add('is-on');
      var value = sudo.values[r][c];
      if (clashes(r, c)) btn.classList.add('is-bad');
      if (value) btn.textContent = String(value);
      else if (sudo.notes[i]) {
        var small = document.createElement('span');
        small.className = 'sudo-notes';
        small.textContent = sudo.notes[i];
        btn.appendChild(small);
      }
      var thick = (c + 1) % boxC === 0 && c !== n - 1;
      if ((r + 1) % boxR === 0 && r !== n - 1) btn.classList.add('box-edge-bottom');
      if (thick) btn.classList.add('box-edge-right');
      (function (index) {
        btn.addEventListener('click', function () { selectCell(index); });
      })(i);
      host.appendChild(btn);
    }
    var elapsed = sudo.ended ? sudo.ended - sudo.started : (sudo.started ? Date.now() - sudo.started : 0);
    $('sudoTime').textContent = format(elapsed);
    $('sudoStreak').textContent = 'Streak ' + (data.sudoStreak || 0);
    var msg = $('sudoMsg');
    if (msg) msg.textContent = sudo.ended ? ('Solved in ' + format(sudo.ended - sudo.started) + '.') : '';
  }
  function format(ms) {
    var s = Math.max(0, Math.round(ms / 1000));
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }
  function selectCell(index) {
    sudo.selected = index;
    save(data);
    paintSudo();
  }
  function enterDigit(digit) {
    ensureSudo();
    var n = size;
    var r = Math.floor(sudo.selected / n);
    var c = sudo.selected % n;
    if (sudo.given[r][c] || sudo.ended) return;
    if (!sudo.started) sudo.started = Date.now();
    if (sudo.notesOn && digit) {
      var cur = sudo.notes[sudo.selected] || '';
      var ch = String(digit);
      sudo.notes[sudo.selected] = cur.indexOf(ch) >= 0 ? cur.replace(ch, '') : (cur + ch).split('').sort().join('');
      sudo.values[r][c] = 0;
    } else {
      sudo.values[r][c] = digit;
      delete sudo.notes[sudo.selected];
    }
    finishSudo();
    save(data);
    paintSudo();
  }
  function rulesHold() {
    var n = size;
    var boxR = n === 6 ? 2 : 3;
    var boxC = 3;
    var r, c, br, bc, rr, cc, row, col, box;
    for (r = 0; r < n; r++) {
      for (c = 0; c < n; c++) {
        if (sudo.given[r][c] && sudo.values[r][c] !== sudo.given[r][c]) return false;
      }
    }
    function unique(cells) {
      var seen = {};
      var i, v;
      if (cells.length !== n) return false;
      for (i = 0; i < cells.length; i++) {
        v = cells[i];
        if (v < 1 || v > n || seen[v]) return false;
        seen[v] = true;
      }
      return true;
    }
    for (r = 0; r < n; r++) {
      row = [];
      for (c = 0; c < n; c++) row.push(sudo.values[r][c]);
      if (!unique(row)) return false;
    }
    for (c = 0; c < n; c++) {
      col = [];
      for (r = 0; r < n; r++) col.push(sudo.values[r][c]);
      if (!unique(col)) return false;
    }
    for (br = 0; br < n; br += boxR) {
      for (bc = 0; bc < n; bc += boxC) {
        box = [];
        for (rr = 0; rr < boxR; rr++) for (cc = 0; cc < boxC; cc++) box.push(sudo.values[br + rr][bc + cc]);
        if (!unique(box)) return false;
      }
    }
    return true;
  }
  function clashes(r, c) {
    var v = sudo.values[r][c];
    if (!v || sudo.given[r][c]) return false;
    var n = size;
    var boxR = n === 6 ? 2 : 3;
    var boxC = 3;
    var i, br, bc, rr, cc;
    for (i = 0; i < n; i++) {
      if (i !== c && sudo.values[r][i] === v) return true;
      if (i !== r && sudo.values[i][c] === v) return true;
    }
    br = Math.floor(r / boxR) * boxR;
    bc = Math.floor(c / boxC) * boxC;
    for (rr = 0; rr < boxR; rr++) {
      for (cc = 0; cc < boxC; cc++) {
        if (br + rr === r && bc + cc === c) continue;
        if (sudo.values[br + rr][bc + cc] === v) return true;
      }
    }
    return false;
  }
  function finishSudo() {
    if (!sudo || sudo.ended || !rulesHold()) return;
    sudo.ended = Date.now();
    if (!sudo.started) sudo.started = sudo.ended;
    var prev = eastern(new Date(Date.now() - 86400000));
    data.sudoStreak = data.sudoLast === prev ? (data.sudoStreak || 0) + 1 : 1;
    data.sudoLast = today;
    postScore('sudoku/' + size + '/' + today, { ms: sudo.ended - sudo.started, streak: data.sudoStreak });
    save(data);
  }
  function shareSudo() {
    var text = 'Mondosupreme Sudoku ' + size + '×' + size + ' ' + today + '\n' + (sudo.ended ? format(sudo.ended - sudo.started) : 'In progress') + ' · streak ' + (data.sudoStreak || 0);
    copy(text);
  }
  function copy(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).catch(function () {});
    $('shareOut').textContent = text;
  }
  /* Firebase loads later (firebase-boot.js). Run fn once it is ready, without starting the load early.
     Pages that still load Firebase directly run fn immediately. */
  function whenFirebaseReady(fn) {
    if (typeof window.mondoLoadFirebase !== 'function') { fn(); return; }
    var start = function () { window.mondoLoadFirebase().then(function () { fn(); }, function () {}); };
    if (window.__mondoFirebaseReady) start();
    else document.addEventListener('mondo-firebase', start, { once: true });
  }
  /* Scores finished before Firebase and auth are ready wait here until
     mondoWhenAuthed() resolves (no timeout). Each row is written once; the
     path is puzzles/<path>/<uid>, so a repeat write lands on the same record. */
  var pendingScores = [];
  var pendingScoresWaiting = false;
  function armPendingScores() {
    if (pendingScoresWaiting || !pendingScores.length) return;
    if (typeof window.mondoWhenAuthed !== 'function') return;
    pendingScoresWaiting = true;
    window.mondoWhenAuthed().then(function (user) {
      pendingScoresWaiting = false;
      var rows = pendingScores;
      pendingScores = [];
      rows.forEach(function (row) {
        if (row.sent) return;
        row.sent = true;
        try {
          firebase.database().ref('puzzles/' + row.path + '/' + user.uid).set(Object.assign({ t: Date.now(), name: 'Guest' }, row.extra)).catch(function () {});
        } catch (e) {}
      });
      if (pendingScores.length) armPendingScores();
    }, function () {
      // Loader failed: keep the queue. Flush again once Firebase is ready (Retry or next trigger).
      pendingScoresWaiting = false;
      document.addEventListener('mondo-firebase', armPendingScores, { once: true });
    });
  }
  function postScore(path, extra) {
    try {
      var earlyUser = null;
      try { earlyUser = window.firebase && firebase.auth && firebase.apps.length ? firebase.auth().currentUser : null; } catch (e) { earlyUser = null; }
      if (typeof window.mondoWhenAuthed === 'function' && (!window.__mondoFirebaseReady || !earlyUser)) {
        pendingScores.push({ path: path, extra: extra, sent: false });
        armPendingScores();
        return;
      }
      if (!window.firebase || !firebase.auth || !firebase.database) return;
      var user = firebase.auth().currentUser;
      if (!user) return;
      firebase.database().ref('puzzles/' + path + '/' + user.uid).set(Object.assign({ t: Date.now(), name: 'Guest' }, extra)).catch(function () {});
    } catch (e) {}
  }
  function puzzleFromHash() {
    var hash = '';
    try { hash = String(location.hash || '').replace(/^#/, '').toLowerCase(); } catch (e) { return null; }
    if (hash === 'sudoku' || hash === 'sudo') return 'sudo';
    if (hash === 'connections' || hash === 'conn') return 'conn';
    return null;
  }
  function showPuzzle(which, syncHash) {
    var connPanel = $('connPanel');
    var sudoPanel = $('sudoPanel');
    if (!connPanel || !sudoPanel) return;
    var sudoku = which === 'sudo';
    connPanel.hidden = sudoku;
    sudoPanel.hidden = !sudoku;
    var tabConn = $('tabConn');
    var tabSudo = $('tabSudo');
    if (tabConn) tabConn.setAttribute('aria-selected', sudoku ? 'false' : 'true');
    if (tabSudo) tabSudo.setAttribute('aria-selected', sudoku ? 'true' : 'false');
    try { sessionStorage.setItem('mondosupreme.puzzle-tab', sudoku ? 'sudo' : 'conn'); } catch (e) {}
    if (syncHash) {
      try { history.replaceState(null, '', sudoku ? '#sudoku' : '#connections'); } catch (e) {}
    }
  }
  function boot() {
    var hashed = puzzleFromHash();
    var stored = '';
    try { stored = sessionStorage.getItem('mondosupreme.puzzle-tab') || ''; } catch (e) {}
    showPuzzle(hashed || (stored === 'sudo' ? 'sudo' : 'conn'));
    if ($('tabConn')) $('tabConn').addEventListener('click', function () { showPuzzle('conn', true); });
    if ($('tabSudo')) $('tabSudo').addEventListener('click', function () { showPuzzle('sudo', true); });
    window.addEventListener('hashchange', function () {
      var next = puzzleFromHash();
      if (next) showPuzzle(next);
    });
    $('connDate').textContent = today;
    $('connSubmit').addEventListener('click', submitConn);
    $('connShare').addEventListener('click', shareConn);
    $('connShuffle').addEventListener('click', function () {
      shuffleOpen();
    });
    paintConn();
    $('size6').addEventListener('click', function () { size = 6; paintSudo(); });
    $('size9').addEventListener('click', function () { size = 9; paintSudo(); });
    $('noteMode').addEventListener('click', function () {
      ensureSudo();
      sudo.notesOn = !sudo.notesOn;
      $('noteMode').setAttribute('aria-pressed', sudo.notesOn ? 'true' : 'false');
    });
    $('sudoClear').addEventListener('click', function () { enterDigit(0); });
    $('sudoShare').addEventListener('click', shareSudo);
    var pad = $('digits');
    for (var d = 1; d <= 9; d++) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'btn';
      b.textContent = String(d);
      (function (digit) { b.addEventListener('click', function () { if (digit <= size) enterDigit(digit); }); })(d);
      pad.appendChild(b);
    }
    document.addEventListener('keydown', function (event) {
      if (event.target && /input|textarea|select/i.test(event.target.tagName)) return;
      if (event.key === 'Backspace') enterDigit(0);
      else if (/^[1-9]$/.test(event.key)) enterDigit(Number(event.key));
    });
    paintSudo();
    timerId = setInterval(function () {
      if (sudo && sudo.started && !sudo.ended) $('sudoTime').textContent = format(Date.now() - sudo.started);
    }, 1000);
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
