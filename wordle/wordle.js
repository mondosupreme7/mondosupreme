(function () {
  'use strict';
  var KEY = 'mondosupreme.wordle.v1';
  var HARD_KEY = 'mondosupreme.wordle.hard';
  var EPOCH = Date.UTC(1998, 9, 1);
  var AVATARS = { alien: 1, cat: 1, captain: 1, chef: 1, wizard: 1, skater: 1, smiley: 1, flame: 1, guest: 1 };
  var ROWS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];
  var lists = window.MONDO_WORDS || { solutions: [], extra: [], themed: [] };
  var valid = Object.create(null);
  lists.solutions.forEach(function (word) { valid[word] = 1; });
  lists.extra.forEach(function (word) { valid[word] = 1; });
  lists.themed.forEach(function (word) { valid[word] = 1; });

  var state = blank();
  var today = easternDate(new Date());
  var owner = false;
  var remoteRows = null;
  var revealToken = 0;
  var revealing = false;
  var hardPref = false;
  var hardRounds = { daily: null, free: null, theme: null };

  function $(id) { return document.getElementById(id); }
  function blank() {
    return {
      name: 'Guest',
      mode: 'daily',
      stats: { played: 0, wins: 0, streak: 0, max: 0, dist: [0, 0, 0, 0, 0, 0], lastWin: '' },
      daily: freshDaily(today),
      free: freshBonus(),
      theme: freshBonus(),
      localScores: []
    };
  }
  function freshDaily(date) {
    return { date: date, guesses: [], draft: '', status: 'play', started: 0, ended: 0, recorded: false, posted: false };
  }
  function freshBonus() {
    return { answer: '', guesses: [], draft: '', status: 'play', started: 0, ended: 0 };
  }
  function easternDate(date) {
    var fmt = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'
    });
    return fmt.format(date);
  }
  function puzzleNo(dateStr) {
    var parts = dateStr.split('-').map(Number);
    var day = Date.UTC(parts[0], parts[1] - 1, parts[2]);
    return Math.round((day - EPOCH) / 86400000) + 1;
  }
  function prevDate(dateStr) {
    var parts = dateStr.split('-').map(Number);
    var day = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    day.setUTCDate(day.getUTCDate() - 1);
    return day.toISOString().slice(0, 10);
  }
  function hash(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  /* Dates before this keep the original hash, so already published days stay put.
     From this date on, a blocked proper noun or brand is re-picked with hash(date + '#' + n). */
  var DAILY_FILTER_FROM = '2026-11-18';
  var DAILY_BLOCK = ('aaron adams adobe alice allan allen annie april barry betty blair blake brian bruce carol chris cindy cisco david diana diane ellen emily frank helen henry honda india intel italy jacob james janet japan jason jenny jesse jesus jimmy jones joyce julie karen kathy keith kelly kerry kevin kodak larry laura lewis linda logan louis maria marie mario miami moses nancy oscar paris perry peter ralph randy roger sally sarah scott simon smith steve susan terry texas tokyo tommy tracy tyler wayne wendy xerox yahoo').split(' ').reduce(function (map, word) {
    map[word] = 1;
    return map;
  }, Object.create(null));
  function dailyWord(dateStr) {
    if (!lists.solutions.length) return 'crane';
    function pickIndex(key) { return lists.solutions[hash(key) % lists.solutions.length]; }
    var word = pickIndex(dateStr);
    if (dateStr < DAILY_FILTER_FROM || !DAILY_BLOCK[word]) return word;
    for (var n = 1; n <= 12; n++) {
      word = pickIndex(dateStr + '#' + n);
      if (!DAILY_BLOCK[word]) return word;
    }
    return word;
  }
  function pick(list, avoid) {
    if (!list.length) return 'crane';
    var index = Math.floor(Math.random() * list.length);
    if (list[index] === avoid && list.length > 1) index = (index + 1) % list.length;
    return list[index];
  }
  function secret() {
    if (state.mode === 'daily') return dailyWord(today);
    var game = current();
    if (!valid[game.answer]) game.answer = state.mode === 'theme' ? pick(lists.themed) : pick(lists.solutions, dailyWord(today));
    return game.answer;
  }
  function current() {
    if (state.mode === 'free') return state.free;
    if (state.mode === 'theme') return state.theme;
    return state.daily;
  }
  function load() {
    try {
      var data = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (!data || typeof data !== 'object') return;
      if (data.stats && Array.isArray(data.stats.dist) && data.stats.dist.length === 6) state.stats = data.stats;
      if (typeof data.name === 'string') state.name = cleanName(data.name);
      if (data.mode === 'free' || data.mode === 'theme' || data.mode === 'daily') state.mode = data.mode;
      if (data.daily && data.daily.date === today) state.daily = data.daily;
      if (data.free && typeof data.free.answer === 'string') state.free = data.free;
      if (data.theme && typeof data.theme.answer === 'string') state.theme = data.theme;
      if (Array.isArray(data.localScores)) {
        state.localScores = data.localScores.filter(function (row) { return row && row.date === today; });
      }
    } catch (e) { /* fresh stats */ }
    state.daily.draft = state.daily.draft || '';
    state.free.draft = state.free.draft || '';
    state.theme.draft = state.theme.draft || '';
    state.daily.guesses = state.daily.guesses || [];
    state.free.guesses = state.free.guesses || [];
    state.theme.guesses = state.theme.guesses || [];
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {}
  }
  function loadHard() {
    hardPref = false;
    hardRounds = { daily: null, free: null, theme: null };
    try {
      var raw = localStorage.getItem(HARD_KEY);
      if (!raw) return;
      var data = JSON.parse(raw);
      if (!data || typeof data !== 'object') return;
      hardPref = data.on === true;
      ['daily', 'free', 'theme'].forEach(function (mode) {
        var row = data.rounds && data.rounds[mode];
        if (row && typeof row.id === 'string' && (row.on === true || row.on === false)) {
          hardRounds[mode] = { id: row.id, on: row.on === true };
        }
      });
    } catch (e) { /* preference stays off */ }
  }
  function saveHard() {
    var rounds = {};
    ['daily', 'free', 'theme'].forEach(function (mode) {
      if (hardRounds[mode]) rounds[mode] = { id: hardRounds[mode].id, on: hardRounds[mode].on === true };
    });
    try { localStorage.setItem(HARD_KEY, JSON.stringify({ on: hardPref === true, rounds: rounds })); } catch (e) {}
  }
  function roundId() {
    if (state.mode === 'daily') return today;
    return current().answer || '';
  }
  /* Once guess 1 is in, the round keeps the hard-mode flag it started with. */
  function hardActive() {
    var game = current();
    var saved = hardRounds[state.mode];
    if (game.guesses.length && saved && saved.id === roundId()) return saved.on === true;
    if (game.guesses.length) return false;
    return hardPref === true;
  }
  function lockHardRound(on) {
    secret();
    hardRounds[state.mode] = { id: roundId(), on: on === true };
    saveHard();
  }
  function cleanName(value) {
    var name = String(value || '').replace(/[^A-Za-z0-9 ]/g, '').replace(/\s+/g, ' ').trim().slice(0, 16);
    if (!/^[A-Za-z]/.test(name)) return 'Guest';
    return name;
  }
  function score(guess, answer) {
    var marks = ['absent', 'absent', 'absent', 'absent', 'absent'];
    var left = Object.create(null);
    var i;
    for (i = 0; i < 5; i++) {
      if (guess.charAt(i) === answer.charAt(i)) marks[i] = 'correct';
      else left[answer.charAt(i)] = (left[answer.charAt(i)] || 0) + 1;
    }
    for (i = 0; i < 5; i++) {
      if (marks[i] === 'correct') continue;
      var ch = guess.charAt(i);
      if (left[ch]) {
        marks[i] = 'present';
        left[ch] -= 1;
      }
    }
    return marks;
  }
  function better(next, prev) {
    var rank = { correct: 3, present: 2, absent: 1 };
    return (rank[next] || 0) >= (rank[prev] || 0);
  }
  function setMsg(text) { $('wordMsg').textContent = text; }
  function clock(ms) {
    var seconds = Math.max(0, Math.round(ms / 1000));
    var minutes = Math.floor(seconds / 60);
    seconds = seconds % 60;
    return minutes + ':' + (seconds < 10 ? '0' : '') + seconds;
  }

  function buildGrid() {
    var grid = $('wordGrid');
    grid.textContent = '';
    for (var r = 0; r < 6; r++) {
      for (var c = 0; c < 5; c++) {
        var tile = document.createElement('div');
        tile.className = 'tile';
        tile.setAttribute('role', 'img');
        tile.dataset.row = String(r);
        tile.dataset.col = String(c);
        grid.appendChild(tile);
      }
    }
  }
  function buildKeys() {
    var box = $('wordKeys');
    box.textContent = '';
    function row(keys, wide) {
      var line = document.createElement('div');
      line.className = 'kb-row';
      keys.forEach(function (key) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'key' + (wide && wide[key] ? ' wide' : '');
        btn.dataset.key = key;
        btn.textContent = key === 'enter' ? 'ENTER' : key === 'del' ? 'DEL' : key;
        btn.addEventListener('click', function () { onKey(key); });
        line.appendChild(btn);
      });
      box.appendChild(line);
    }
    row(ROWS[0].split(''));
    row(ROWS[1].split(''));
    row(['enter'].concat(ROWS[2].split(''), ['del']), { enter: 1, del: 1 });
  }
  function tile(row, col) {
    return document.querySelector('.tile[data-row="' + row + '"][data-col="' + col + '"]');
  }
  function prefersReduced() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }
  function paint(animate) {
    var token = ++revealToken;
    var game = current();
    var answer = secret();
    var reduce = prefersReduced();
    var r, c, guess, marks, cell;
    for (r = 0; r < 6; r++) {
      guess = game.guesses[r] || (r === game.guesses.length ? game.draft : '');
      marks = game.guesses[r] ? score(game.guesses[r], answer) : null;
      for (c = 0; c < 5; c++) {
        cell = tile(r, c);
        cell.classList.remove('flip', 'is-filled');
        var letter = guess.charAt(c) || '';
        cell.textContent = letter;
        if (marks) {
          if (animate && !reduce && r === game.guesses.length - 1) {
            cell.removeAttribute('data-state');
            (function (node, delay, mark) {
              setTimeout(function () {
                if (token !== revealToken) return;
                node.classList.add('flip');
                setTimeout(function () {
                  if (token !== revealToken) return;
                  node.dataset.state = mark;
                  node.setAttribute('aria-label', (node.textContent || 'empty') + ' ' + mark);
                }, 225);
              }, delay);
            })(cell, c * 160, marks[c]);
          } else cell.dataset.state = marks[c];
        } else {
          cell.removeAttribute('data-state');
          if (letter) cell.classList.add('is-filled');
        }
        var holdMark = marks && animate && !reduce && r === game.guesses.length - 1;
        cell.setAttribute('aria-label', (letter || 'empty') + (marks && !holdMark ? ' ' + marks[c] : ''));
      }
    }
    var delayKeys = animate && !reduce;
    paintKeys(delayKeys);
    paintChrome();
    if (delayKeys) {
      setTimeout(function () {
        if (token !== revealToken) return;
        paintKeys(false);
        if (!revealing) return;
        revealing = false;
        paintChrome();
        if (current().status === 'won') celebrate();
      }, 4 * 160 + 450);
    }
  }
  function paintKeys(skipNewest) {
    var best = Object.create(null);
    var game = current();
    var answer = secret();
    var guesses = game.guesses || [];
    if (skipNewest && guesses.length) guesses = guesses.slice(0, -1);
    guesses.forEach(function (guess) {
      var marks = score(guess, answer);
      for (var i = 0; i < 5; i++) {
        var ch = guess.charAt(i);
        if (!best[ch] || better(marks[i], best[ch])) best[ch] = marks[i];
      }
    });
    Array.prototype.forEach.call(document.querySelectorAll('.key'), function (key) {
      var ch = key.dataset.key;
      if (best[ch]) key.dataset.state = best[ch];
      else key.removeAttribute('data-state');
    });
  }
  function paintHard() {
    var input = $('wordHard');
    var lock = $('wordHardLock');
    if (!input) return;
    var locked = current().guesses.length > 0;
    input.checked = hardActive();
    input.disabled = locked;
    if (lock) lock.hidden = !locked;
    input.setAttribute('aria-describedby', locked ? 'wordHardNote wordHardLock' : 'wordHardNote');
  }
  function paintChrome() {
    paintHard();
    var game = current();
    var number = puzzleNo(today);
    var kicker = $('wordKicker');
    if (state.mode === 'daily') kicker.textContent = 'Daily · ' + today + ' · Word Game #' + number + ' · flips at midnight Eastern';
    else if (state.mode === 'free') kicker.textContent = 'Free Play · unlimited random 5-letter words';
    else kicker.textContent = 'Bonus · the harbor, the kitchen, and classic culture';
    $('modeDaily').setAttribute('aria-pressed', state.mode === 'daily' ? 'true' : 'false');
    $('modeFree').setAttribute('aria-pressed', state.mode === 'free' ? 'true' : 'false');
    $('modeTheme').setAttribute('aria-pressed', state.mode === 'theme' ? 'true' : 'false');
    $('wordNew').hidden = state.mode === 'daily';
    $('wordShare').disabled = game.status === 'play';
    if (revealing) return paintStats();
    if (game.status === 'won') setMsg(state.mode === 'daily' ? 'Solved in ' + game.guesses.length + '/6.' : 'Got it in ' + game.guesses.length + '/6.');
    else if (game.status === 'lost') setMsg('The word was ' + secret().toUpperCase() + '.');
    else if (!$('wordMsg').dataset.lock) setMsg('Six tries. Green is the right spot. Gold is in the word. Gray tiles are out, and those keys turn red.');
    paintStats();
  }
  function paintStats() {
    var stats = state.stats;
    var played = stats.played || 0;
    var rate = played ? Math.round(100 * stats.wins / played) : 0;
    var box = $('wordStats');
    box.textContent = '';
    [['Played', played], ['Win %', rate], ['Streak', stats.streak || 0], ['Max', stats.max || 0]].forEach(function (pair) {
      var cell = document.createElement('div');
      var num = document.createElement('b');
      num.textContent = String(pair[1]);
      var label = document.createElement('span');
      label.textContent = pair[0];
      cell.appendChild(num);
      cell.appendChild(label);
      box.appendChild(cell);
    });
    var dist = $('wordDist');
    dist.textContent = '';
    var max = 1;
    stats.dist.forEach(function (n) { if (n > max) max = n; });
    stats.dist.forEach(function (n, i) {
      var row = document.createElement('div');
      row.className = 'dist-row';
      var label = document.createElement('i');
      label.textContent = String(i + 1);
      var bar = document.createElement('div');
      bar.className = 'dist-bar';
      bar.style.width = Math.max(8, Math.round(100 * n / max)) + '%';
      bar.textContent = String(n);
      row.appendChild(label);
      row.appendChild(bar);
      dist.appendChild(row);
    });
  }
  function shake() {
    var row = current().guesses.length;
    for (var c = 0; c < 5; c++) tile(row, c).classList.add('row-shake');
    setTimeout(function () {
      for (var i = 0; i < 5; i++) tile(row, i).classList.remove('row-shake');
    }, 360);
  }
  function celebrate() {
    if (window.MONDO_JUICE) window.MONDO_JUICE.confetti();
  }
  function onKey(key) {
    var game = current();
    $('wordMsg').dataset.lock = '';
    if (game.status !== 'play') return;
    if (key === 'enter') {
      submit();
      return;
    }
    if (key === 'del') {
      game.draft = game.draft.slice(0, -1);
      save();
      paint(false);
      return;
    }
    if (!/^[a-z]$/.test(key) || game.draft.length >= 5) return;
    if (!game.started) game.started = Date.now();
    game.draft += key;
    save();
    paint(false);
  }
  function submit() {
    var game = current();
    var word = game.draft;
    if (word.length < 5) {
      $('wordMsg').dataset.lock = '1';
      setMsg('Not enough letters.');
      shake();
      return;
    }
    if (!valid[word]) {
      $('wordMsg').dataset.lock = '1';
      setMsg('Not in the word list.');
      shake();
      return;
    }
    var useHard = hardActive();
    if (useHard) {
      var why = hardReason(word, game.guesses, secret());
      if (why) {
        $('wordMsg').dataset.lock = '1';
        setMsg(why);
        shake();
        return;
      }
    }
    var firstGuess = game.guesses.length === 0;
    game.guesses.push(word);
    game.draft = '';
    if (firstGuess) lockHardRound(useHard);
    var answer = secret();
    var won = word === answer;
    var lost = !won && game.guesses.length >= 6;
    var reduce = prefersReduced();
    if (won) {
      game.status = 'won';
      game.ended = Date.now();
      if (state.mode === 'daily') recordDaily(true);
    } else if (lost) {
      game.status = 'lost';
      game.ended = Date.now();
      if (state.mode === 'daily') recordDaily(false);
    }
    revealing = (won || lost) && !reduce;
    save();
    paint(true);
    if (won && reduce) celebrate();
  }
  var HARD_ORDINAL = ['1st', '2nd', '3rd', '4th', '5th'];
  /* Required count of a letter is the max, over earlier guesses, of that guess's greens plus yellows. */
  function hardReason(guess, prior, answer) {
    var slot = [null, null, null, null, null];
    var need = Object.create(null);
    var order = [];
    var n;
    var ch;
    prior.forEach(function (prev) {
      var marks = score(prev, answer);
      var counts = Object.create(null);
      var i;
      for (i = 0; i < 5; i++) {
        var mark = marks[i];
        if (mark !== 'correct' && mark !== 'present') continue;
        var letter = prev.charAt(i);
        if (mark === 'correct') slot[i] = letter;
        counts[letter] = (counts[letter] || 0) + 1;
        if (order.indexOf(letter) < 0) order.push(letter);
      }
      Object.keys(counts).forEach(function (letter) {
        if (!need[letter] || counts[letter] > need[letter]) need[letter] = counts[letter];
      });
    });
    for (n = 0; n < 5; n++) {
      if (slot[n] && guess.charAt(n) !== slot[n]) return HARD_ORDINAL[n] + ' letter must be ' + slot[n].toUpperCase();
    }
    var have = Object.create(null);
    for (n = 0; n < 5; n++) {
      ch = guess.charAt(n);
      have[ch] = (have[ch] || 0) + 1;
    }
    for (n = 0; n < order.length; n++) {
      ch = order[n];
      if ((have[ch] || 0) < need[ch]) return 'Guess must contain ' + ch.toUpperCase();
    }
    return '';
  }
  function recordDaily(won) {
    var game = state.daily;
    if (game.recorded) return;
    game.recorded = true;
    var stats = state.stats;
    stats.played += 1;
    if (won) {
      stats.wins += 1;
      stats.streak = stats.lastWin === prevDate(today) ? stats.streak + 1 : 1;
      stats.lastWin = today;
      if (stats.streak > stats.max) stats.max = stats.streak;
      stats.dist[game.guesses.length - 1] += 1;
    } else {
      stats.streak = 0;
    }
    save();
    postScore();
  }
  function shareText() {
    var game = current();
    var answer = secret();
    var title;
    if (state.mode === 'daily') title = "Word Game #" + puzzleNo(today) + ' ' + (game.status === 'won' ? game.guesses.length : 'X') + '/6';
    else if (state.mode === 'free') title = "Word Game Free Play " + (game.status === 'won' ? game.guesses.length : 'X') + '/6';
    else title = "Word Game Bonus " + (game.status === 'won' ? game.guesses.length : 'X') + '/6';
    if (hardActive()) title += '*';
    var rows = game.guesses.map(function (guess) {
      return score(guess, answer).map(function (mark) {
        if (mark === 'correct') return '🟩';
        if (mark === 'present') return '🟨';
        return '⬛';
      }).join('');
    }).join('\n');
    return title + '\n' + rows;
  }
  function copyShare() {
    var text = shareText();
    function done() {
      $('wordMsg').dataset.lock = '1';
      setMsg('Score grid copied.');
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else fallbackCopy(text, done);
  }
  function fallbackCopy(text, done) {
    var area = document.createElement('textarea');
    area.value = text;
    document.body.appendChild(area);
    area.select();
    try { document.execCommand('copy'); done(); } catch (e) { setMsg(text); }
    area.remove();
  }
  function newBonus() {
    if (state.mode === 'daily') return;
    var game = current();
    game.answer = state.mode === 'theme' ? pick(lists.themed) : pick(lists.solutions, dailyWord(today));
    game.guesses = [];
    game.draft = '';
    game.status = 'play';
    game.started = 0;
    game.ended = 0;
    $('wordMsg').dataset.lock = '';
    save();
    paint(false);
    setMsg('New word. Six tries.');
  }
  function setMode(mode) {
    revealing = false;
    revealToken += 1;
    state.mode = mode;
    $('wordMsg').dataset.lock = '';
    if (mode !== 'daily' && !valid[current().answer]) newBonus();
    else {
      save();
      paint(false);
    }
  }

  function playerName() {
    if (window.MONDO_MEMBER && MONDO_MEMBER.isMember() && MONDO_MEMBER.handle()) return cleanName(MONDO_MEMBER.handle());
    return cleanName($('wordName').value || state.name);
  }
  function playerAvatar() {
    var avatar = window.MONDO_MEMBER && MONDO_MEMBER.isMember() ? MONDO_MEMBER.avatar() : 'guest';
    return AVATARS[avatar] ? avatar : 'guest';
  }
  /* Firebase loads later (firebase-boot.js). Run fn once it is ready, without starting the load early.
     Pages that still load Firebase directly run fn immediately. */
  function whenFirebaseReady(fn) {
    if (typeof window.mondoLoadFirebase !== 'function') { fn(); return; }
    var start = function () { window.mondoLoadFirebase().then(function () { fn(); }, function () {}); };
    if (window.__mondoFirebaseReady) start();
    else document.addEventListener('mondo-firebase', start, { once: true });
  }
  function database() {
    if (typeof firebase === 'undefined' || !window.MONDO_BOARD_CONFIG || !window.MONDO_BOARD_CONFIG.apiKey) return null;
    try {
      if (!firebase.apps.length) firebase.initializeApp(window.MONDO_BOARD_CONFIG);
      return firebase.database();
    } catch (e) { return null; }
  }
  function scorePayload() {
    var game = state.daily;
    return {
      name: playerName(),
      avatar: playerAvatar(),
      guesses: game.status === 'won' ? game.guesses.length : 6,
      won: game.status === 'won',
      ms: Math.max(0, Math.min(172800000, (game.ended || Date.now()) - (game.started || game.ended || Date.now()))),
      date: today,
      at: firebase.database.ServerValue.TIMESTAMP
    };
  }
  function rememberLocal(row) {
    state.localScores = state.localScores.filter(function (item) { return item.name !== row.name; });
    state.localScores.push(row);
    save();
    renderBoard(remoteRows || state.localScores.map(function (item, index) {
      return { id: 'local-' + index, name: item.name, avatar: item.avatar, guesses: item.guesses, won: item.won, ms: item.ms, local: true };
    }), true);
  }
  function postScore() {
    var row = {
      name: playerName(),
      avatar: playerAvatar(),
      guesses: state.daily.status === 'won' ? state.daily.guesses.length : 6,
      won: state.daily.status === 'won',
      ms: Math.max(0, (state.daily.ended || Date.now()) - (state.daily.started || state.daily.ended || Date.now())),
      date: today
    };
    var db = database();
    var uid = window.MONDO_MEMBER && MONDO_MEMBER.uid();
    if (!db || !uid || typeof firebase.auth !== 'function' || !firebase.auth().currentUser) {
      state.daily.posted = false;
      rememberLocal(row);
      return;
    }
    var payload = scorePayload();
    db.ref('wordle/scores/' + today + '/' + uid).set(payload).then(function () {
      state.daily.posted = true;
      save();
    }).catch(function () {
      state.daily.posted = false;
      rememberLocal(row);
    });
  }
  function renderBoard(rows, local) {
    var box = $('wordBoard');
    box.textContent = '';
    var list = (rows || []).slice().sort(function (a, b) {
      if (a.won !== b.won) return a.won ? -1 : 1;
      if (a.guesses !== b.guesses) return a.guesses - b.guesses;
      return (a.ms || 0) - (b.ms || 0);
    });
    if (!list.length) {
      var empty = document.createElement('p');
      empty.textContent = local ? 'Saved on this computer until the live board answers.' : 'No solvers yet today. Finish the daily word to sign the board.';
      box.appendChild(empty);
      return;
    }
    if (local) {
      var note = document.createElement('p');
      note.className = 'word-fine';
      note.textContent = 'Showing this computer’s result. The live board updates when Firebase accepts the score.';
      box.appendChild(note);
    }
    list.forEach(function (row) {
      var line = document.createElement('div');
      line.className = 'solver';
      var name = document.createElement('b');
      name.textContent = row.name || 'Guest';
      var meta = document.createElement('span');
      meta.textContent = (row.avatar || 'guest') + ' · ' + (row.won ? row.guesses : 'X') + '/6 · ' + clock(row.ms || 0);
      line.appendChild(name);
      line.appendChild(meta);
      if (owner && row.id && String(row.id).indexOf('local-') !== 0) {
        var remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'btn';
        remove.textContent = 'Remove';
        remove.addEventListener('click', function () {
          var db = database();
          if (db) db.ref('wordle/scores/' + today + '/' + row.id).remove();
        });
        line.appendChild(remove);
      }
      box.appendChild(line);
    });
  }
  function watchBoard() {
    var db = database();
    if (!db) {
      renderBoard(state.localScores.map(function (item, index) {
        return { id: 'local-' + index, name: item.name, avatar: item.avatar, guesses: item.guesses, won: item.won, ms: item.ms, local: true };
      }), true);
      return;
    }
    db.ref('wordle/scores/' + today).on('value', function (snap) {
      var rows = [];
      snap.forEach(function (child) {
        var value = child.val() || {};
        if (typeof value.name !== 'string' || typeof value.guesses !== 'number') return;
        rows.push({
          id: child.key,
          name: cleanName(value.name),
          avatar: AVATARS[value.avatar] ? value.avatar : 'guest',
          guesses: value.guesses,
          won: value.won === true,
          ms: value.ms || 0
        });
      });
      remoteRows = rows;
      renderBoard(rows, false);
    }, function () {
      renderBoard(state.localScores.map(function (item, index) {
        return { id: 'local-' + index, name: item.name, avatar: item.avatar, guesses: item.guesses, won: item.won, ms: item.ms };
      }), true);
    });
  }

  function unitHeight(unit) {
    var probe = document.getElementById('wordViewportProbe');
    if (!probe) {
      probe = document.createElement('div');
      probe.id = 'wordViewportProbe';
      probe.setAttribute('aria-hidden', 'true');
      probe.style.cssText = 'position:fixed;left:0;top:0;width:0;pointer-events:none;visibility:hidden';
      document.documentElement.appendChild(probe);
    }
    probe.style.height = unit;
    return Math.round(probe.getBoundingClientRect().height);
  }
  function visibleHeight() {
    var svh = unitHeight('100svh');
    var dvh = unitHeight('100dvh');
    var inner = Math.round(window.innerHeight || 0);
    var view = window.visualViewport;
    var seen = view && view.height ? Math.round(view.offsetTop + view.height) : 0;
    var height = dvh || svh || inner || seen;
    [svh, inner, seen].forEach(function (value) {
      if (value > 0) height = Math.min(height, value);
    });
    return height > 0 ? height : 0;
  }
  function fitPlay() {
    var height = visibleHeight();
    if (height) {
      var cssPx = window.MONDO_PAGE && window.MONDO_PAGE.cssPx ? window.MONDO_PAGE.cssPx : Math.round;
      document.documentElement.style.setProperty('--app-h', cssPx(height) + 'px');
    }
  }
  function watchViewport() {
    fitPlay();
    window.addEventListener('resize', fitPlay);
    window.addEventListener('orientationchange', fitPlay);
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', fitPlay);
      window.visualViewport.addEventListener('scroll', fitPlay);
    }
  }

  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    load();
    loadHard();
    if (state.daily.date !== today) state.daily = freshDaily(today);
    $('wordName').value = state.name === 'Guest' ? '' : state.name;
    buildGrid();
    buildKeys();
    if (state.mode !== 'daily' && !valid[current().answer]) {
      current().answer = state.mode === 'theme' ? pick(lists.themed) : pick(lists.solutions, dailyWord(today));
    }
    paint(false);
    if (state.daily.status !== 'play' && !state.daily.posted) postScore();
    watchBoard();
    if (typeof window.mondoLoadFirebase === 'function' && !window.__mondoFirebaseReady) {
      whenFirebaseReady(function () {
        watchBoard();
        setTimeout(function () {
          if (state.daily.status !== 'play' && !state.daily.posted) postScore();
        }, 1500);
      });
    }
    $('modeDaily').addEventListener('click', function () { setMode('daily'); });
    $('modeFree').addEventListener('click', function () { setMode('free'); });
    $('modeTheme').addEventListener('click', function () { setMode('theme'); });
    $('wordNew').addEventListener('click', newBonus);
    $('wordShare').addEventListener('click', copyShare);
    $('wordName').addEventListener('change', function () {
      state.name = cleanName($('wordName').value);
      $('wordName').value = state.name === 'Guest' ? '' : state.name;
      save();
    });
    $('wordInfo').addEventListener('click', function () { $('wordInfoDialog').showModal(); });
    $('wordInfoClose').addEventListener('click', function () { $('wordInfoDialog').close(); });
    $('wordHard').addEventListener('change', function () {
      if (current().guesses.length) {
        paintHard();
        return;
      }
      hardPref = $('wordHard').checked === true;
      saveHard();
    });
    document.addEventListener('keydown', function (event) {
      if ($('wordInfoDialog').open) return;
      var tag = event.target && event.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      // Buttons and links (for example the sign-in Retry button) keep their own Enter/Space activation.
      if (event.target && event.target.closest && event.target.closest('button, a[href], summary, [role="button"]')) return;
      var key = event.key;
      if (key === 'Enter') { event.preventDefault(); onKey('enter'); }
      else if (key === 'Backspace') { event.preventDefault(); onKey('del'); }
      else if (/^[a-zA-Z]$/.test(key)) { event.preventDefault(); onKey(key.toLowerCase()); }
    });
    document.addEventListener('mondo-owner', function (event) {
      owner = !!(event.detail && event.detail.on);
      if (remoteRows) renderBoard(remoteRows, false);
    });
    document.addEventListener('mondo-member', function () {
      if (window.MONDO_MEMBER && MONDO_MEMBER.isMember() && MONDO_MEMBER.handle()) {
        $('wordName').value = MONDO_MEMBER.handle();
      }
      if (state.daily.status !== 'play' && !state.daily.posted) postScore();
    });
    if (window.MONDO_MEMBER && MONDO_MEMBER.isOwner && MONDO_MEMBER.isOwner()) owner = true;
    watchViewport();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
