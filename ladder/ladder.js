(function () {
  'use strict';
  var KEY = 'mondosupreme.ladder.v1';
  var words = window.LADDER_WORDS || [];
  var puzzles = window.LADDER_PUZZLES || [];
  var dict = Object.create(null);
  words.forEach(function (word) { dict[word] = 1; });

  function $(id) { return document.getElementById(id); }
  function eastern(date) {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(date);
  }
  function hash(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  function shift(dateStr, days) {
    var p = dateStr.split('-').map(Number);
    return new Date(Date.UTC(p[0], p[1] - 1, p[2]) + days * 86400000).toISOString().slice(0, 10);
  }
  function differ(a, b) {
    var n = 0;
    for (var i = 0; i < 4; i++) if (a.charAt(i) !== b.charAt(i)) n += 1;
    return n;
  }
  function neighbors(word) {
    var out = [];
    for (var i = 0; i < 4; i++) {
      for (var c = 97; c <= 122; c++) {
        var ch = String.fromCharCode(c);
        if (ch === word.charAt(i)) continue;
        var next = word.slice(0, i) + ch + word.slice(i + 1);
        if (dict[next]) out.push(next);
      }
    }
    return out;
  }
  function shortest(start, goal, banned) {
    if (!dict[start] || !dict[goal]) return null;
    var q = [start];
    var prev = Object.create(null);
    prev[start] = '';
    var qi = 0;
    while (qi < q.length) {
      var cur = q[qi++];
      if (cur === goal) {
        var path = [];
        while (cur) {
          path.push(cur);
          cur = prev[cur];
        }
        path.reverse();
        return path;
      }
      var nexts = neighbors(cur);
      for (var i = 0; i < nexts.length; i++) {
        var step = nexts[i];
        if (prev[step] != null || (banned && banned[step])) continue;
        prev[step] = cur;
        q.push(step);
      }
    }
    return null;
  }

  var today = eastern(new Date());
  var puzzle = puzzles.length ? puzzles[hash(today) % puzzles.length] : ['best', 'deal', 4];
  var start = puzzle[0];
  var goal = puzzle[1];
  var solution = shortest(start, goal, null);
  var par = solution ? solution.length - 1 : puzzle[2];
  var armed = false;
  var fresh = false;
  var focusKind = '';
  var state = load();

  function blankDay() {
    return { date: today, chain: [start], hints: 0, status: 'play', slot: 0, reveal: null };
  }
  function chainOk(chain) {
    if (!chain || !chain.length || chain[0] !== start) return false;
    for (var i = 1; i < chain.length; i++) {
      if (!dict[chain[i]] || differ(chain[i], chain[i - 1]) !== 1) return false;
    }
    return true;
  }
  function load() {
    var data = { streak: 0, last: '', day: blankDay() };
    try {
      var saved = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (saved && typeof saved === 'object') {
        if (typeof saved.streak === 'number' && saved.streak >= 0) data.streak = saved.streak;
        if (typeof saved.last === 'string') data.last = saved.last;
        if (saved.day && saved.day.date === today && chainOk(saved.day.chain)) {
          data.day = saved.day;
          data.day.hints = saved.day.hints || 0;
          data.day.slot = saved.day.slot || 0;
          if (data.day.status !== 'solved' && data.day.status !== 'revealed') data.day.status = 'play';
        }
      }
    } catch (e) { /* new ladder */ }
    if (data.day.slot < 0 || data.day.slot > 3) data.day.slot = 0;
    return data;
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* private mode */ }
  }
  function day() { return state.day; }
  function chain() { return day().chain; }
  function current() { return chain()[chain().length - 1]; }
  function done() { return day().status === 'solved' || day().status === 'revealed'; }
  function steps() { return Math.max(0, chain().length - 1); }
  function liveStreak() {
    if (state.last === today || state.last === shift(today, -1)) return state.streak;
    return 0;
  }
  function say(text) {
    var node = $('msg');
    if (node && node.textContent !== text) node.textContent = text;
  }
  function disarm() { armed = false; }

  function win() {
    if (day().status === 'solved') return;
    var prev = shift(today, -1);
    if (state.last !== today) state.streak = state.last === prev ? state.streak + 1 : 1;
    state.last = today;
    day().status = 'solved';
    var h = day().hints ? ' ' + day().hints + (day().hints === 1 ? ' hint' : ' hints') + ' used.' : '';
    say((steps() === par ? 'On par.' : 'Solved in ' + steps() + ' steps. Par is ' + par + '.') + h);
  }
  function playLetter(ch) {
    if (done()) return;
    var word = current();
    var next = word.slice(0, day().slot) + ch + word.slice(day().slot + 1);
    if (next === word) return;
    if (!dict[next]) { say('Not a word.'); disarm(); paint(); return; }
    if (chain().indexOf(next) >= 0) { say('Already on the ladder.'); disarm(); paint(); return; }
    chain().push(next);
    fresh = true;
    disarm();
    if (next === goal) win();
    else say(steps() + (steps() === 1 ? ' step' : ' steps') + '. Par is ' + par + '.');
    save();
    paint();
  }
  function undo() {
    if (done() || chain().length < 2) return;
    chain().pop();
    fresh = false;
    disarm();
    say('Last step removed.');
    save();
    paint();
  }
  function hint() {
    if (done()) return;
    var banned = Object.create(null);
    chain().forEach(function (word) { if (word !== current()) banned[word] = 1; });
    var path = shortest(current(), goal, banned);
    if (!path || path.length < 2) { say('No open path from here. Undo a step.'); disarm(); paint(); return; }
    var next = path[1];
    for (var i = 0; i < 4; i++) if (next.charAt(i) !== current().charAt(i)) day().slot = i;
    chain().push(next);
    day().hints += 1;
    fresh = true;
    disarm();
    if (next === goal) win();
    else say('Hint: ' + next.toUpperCase() + '.');
    save();
    paint();
  }
  function giveUp() {
    if (done()) return;
    if (!armed) {
      armed = true;
      say('Tap Show path to reveal a solution. The streak ends.');
      paint();
      return;
    }
    day().reveal = solution ? solution.slice() : [start, goal];
    day().status = 'revealed';
    state.streak = 0;
    state.last = '';
    disarm();
    say('A shortest path is on the ladder.');
    save();
    paint();
  }
  function summaryText() {
    var lines = ['Word Ladder', today];
    if (day().status === 'revealed') {
      lines.push('Revealed');
      lines.push('Streak ' + liveStreak());
    } else {
      lines.push(steps() + ' steps · par ' + par);
      lines.push('Hints ' + day().hints);
      lines.push('Streak ' + liveStreak());
    }
    return lines.join('\n');
  }
  function letter(ch, changed, match) {
    var span = document.createElement('span');
    span.className = 'ladder-letter' + (changed ? ' is-changed' : '') + (match ? ' is-match' : '');
    span.textContent = ch.toUpperCase();
    if (match) span.setAttribute('aria-label', ch.toUpperCase() + ', matches goal');
    return span;
  }
  function addRung(list, tag, word, prev, opts) {
    var row = document.createElement('li');
    row.className = 'rung' + (opts.placeholder ? ' is-goal' : '') + (opts.fresh ? ' is-new' : '');
    var name = document.createElement('span');
    name.className = 'rung-tag';
    name.textContent = tag;
    var letters = document.createElement('span');
    letters.className = 'rung-letters';
    var changedAt = -1;
    if (prev) {
      for (var i = 0; i < 4; i++) if (word.charAt(i) !== prev.charAt(i)) changedAt = i;
    }
    if (opts.live) {
      for (var s = 0; s < 4; s++) {
        var btn = document.createElement('button');
        var liveChar = word.charAt(s);
        var liveMatch = !opts.placeholder && liveChar === goal.charAt(s);
        btn.type = 'button';
        btn.className = 'ladder-slot' + (liveMatch ? ' is-match' : '');
        btn.textContent = liveChar.toUpperCase();
        btn.setAttribute('aria-pressed', s === day().slot ? 'true' : 'false');
        btn.setAttribute('aria-label', liveChar.toUpperCase() + ', letter ' + (s + 1) + ' of 4' + (liveMatch ? ', matches goal' : ''));
        (function (index) {
          btn.addEventListener('click', function () {
            if (done()) return;
            day().slot = index;
            focusKind = 'slot';
            disarm();
            save();
            paint();
          });
        })(s);
        letters.appendChild(btn);
      }
      row.setAttribute('aria-label', 'Current word ' + word.toUpperCase());
    } else {
      for (var n = 0; n < 4; n++) {
        var tileChar = word.charAt(n);
        letters.appendChild(letter(tileChar, n === changedAt, !opts.placeholder && tileChar === goal.charAt(n)));
      }
      var label = tag + ' ' + word.toUpperCase();
      if (changedAt >= 0) label += ', letter ' + (changedAt + 1) + ' changed';
      row.setAttribute('aria-label', label);
    }
    row.appendChild(name);
    row.appendChild(letters);
    list.appendChild(row);
  }
  function paint() {
    var list = $('rungs');
    var board = document.querySelector('main.ladder');
    if (board) board.classList.toggle('is-done', done());
    list.textContent = '';
    var shown = day().status === 'revealed' && day().reveal && day().reveal.length ? day().reveal : chain();
    shown.forEach(function (word, index) {
      var last = index === shown.length - 1;
      var live = last && day().status === 'play';
      var reached = last && word === goal && !live;
      var tag = index === 0 ? 'Start' : (live ? 'Now' : (reached ? 'Goal' : String(index)));
      addRung(list, tag, word, index ? shown[index - 1] : '', {
        live: live,
        fresh: fresh && last && !reached
      });
    });
    if (day().status === 'play' && current() !== goal) {
      addRung(list, 'Goal', goal, '', { placeholder: true });
    }
    if (!done()) list.scrollTop = list.scrollHeight;
    fresh = false;

    var pad = $('pad');
    var label = $('padLabel');
    pad.textContent = '';
    if (day().status !== 'play') {
      label.hidden = true;
      pad.hidden = true;
    } else {
      label.hidden = false;
      pad.hidden = false;
      var skip = current().charAt(day().slot);
      var choices = [];
      for (var c = 97; c <= 122; c++) {
        var ch = String.fromCharCode(c);
        if (ch !== skip) choices.push(ch);
      }
      choices.forEach(function (ch) {
        var key = document.createElement('button');
        key.type = 'button';
        key.className = 'ladder-key';
        key.textContent = ch.toUpperCase();
        key.setAttribute('aria-label', 'Replace with ' + ch.toUpperCase());
        key.addEventListener('click', function () { focusKind = 'key'; playLetter(ch); });
        pad.appendChild(key);
      });
    }

    $('when').textContent = today + ' · ' + start.toUpperCase() + ' to ' + goal.toUpperCase();
    $('score').textContent = (day().status === 'revealed' ? 'Revealed' : steps() + (steps() === 1 ? ' step' : ' steps')) + ' · par ' + par;
    $('streak').textContent = 'Streak ' + liveStreak();
    if (focusKind === 'slot' || focusKind === 'key') {
      var slots = list.querySelectorAll('.ladder-slot');
      var hold = slots[day().slot];
      if (focusKind === 'key') {
        var keys = pad.querySelectorAll('.ladder-key');
        for (var k = 0; k < keys.length; k++) {
          if (keys[k].textContent === current().charAt(day().slot).toUpperCase()) hold = keys[k];
        }
      }
      if (hold) hold.focus();
      focusKind = '';
    }
    $('undo').disabled = done() || chain().length < 2;
    $('hint').disabled = done();
    $('give').disabled = done();
    $('give').textContent = armed ? 'Show path' : 'Give up';
    $('give').setAttribute('aria-pressed', armed ? 'true' : 'false');

    var result = $('result');
    if (done()) {
      result.hidden = false;
      $('sumBody').textContent = summaryText();
    } else result.hidden = true;
  }
  function copySummary() {
    var text = summaryText();
    var doneCopy = function () { say('Summary copied.'); };
    var fail = function () { say('The summary stays on the page.'); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(doneCopy, fail);
    } else fail();
  }

  var year = $('yr');
  if (year) year.textContent = String(new Date().getFullYear());
  if (!words.length || !puzzles.length) {
    say('The word list did not load.');
    return;
  }
  if (day().status === 'play' && current() === goal) win();
  $('undo').addEventListener('click', undo);
  $('hint').addEventListener('click', hint);
  $('give').addEventListener('click', giveUp);
  $('copy').addEventListener('click', copySummary);
  document.addEventListener('keydown', function (event) {
    var tag = event.target && event.target.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      if (done()) return;
      day().slot = (day().slot + (event.key === 'ArrowLeft' ? 3 : 1)) % 4;
      disarm();
      save();
      paint();
      event.preventDefault();
    } else if (event.key === 'Backspace') {
      undo();
      event.preventDefault();
    } else if (/^[a-zA-Z]$/.test(event.key)) {
      playLetter(event.key.toLowerCase());
      event.preventDefault();
    }
  });
  if (!done() && steps() === 0) say('Tap a letter in the word, then the letter that replaces it.');
  save();
  paint();
})();
