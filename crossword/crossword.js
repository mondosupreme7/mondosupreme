(() => {
'use strict';
const KEY = 'mondosupreme.crossword.v1';
const FULL_MSG = 'Every square is filled, but something is off. Try Check.';
const PUZZLES = [
  {
    id: 'cook', title: 'Culinary',
    grid: ['PASTA', '#R#O#', 'NORTH', '#M#A#', 'MAPLE'],
    across: [[1, 'Long noodles tossed with sauce'], [4, 'A compass point, and a cold direction'], [5, 'Syrup tree, or a leaf on the Canadian flag']],
    down: [[2, 'A smell that fills the kitchen'], [3, 'The whole amount']]
  },
  {
    id: 'space', title: 'Space Coast',
    grid: ['ORBIT', '#A#N#', 'ADAPT', '#I#U#', 'MONTH'],
    across: [[1, 'The path a rocket rides around Earth'], [4, 'To change the plan when the weather slips'], [5, 'About thirty days, or a page on a calendar']],
    down: [[2, 'The box that plays Radio'], [3, 'What you type into a computer']]
  },
  {
    id: 'cruise', title: 'Cruise & Travel',
    grid: ['SHIPS', '#A#I#', 'OVALS', '#E#O#', 'KNOTS'],
    across: [[1, 'Cruise-line rides'], [4, 'Egg-shaped windows, or racetrack laps'], [5, 'Sailor speed, and what you tie in a rope']],
    down: [[2, 'A safe harbor'], [3, 'The person at the helm']]
  },
  {
    id: 'retro', title: '90s Culture',
    grid: ['PAGER', '#U#M#', 'IDEAS', '#I#I#', 'TOOLS'],
    across: [[1, 'A belt beeper that buzzed in the 90s'], [4, 'Lightbulbs over a cartoon head'], [5, 'Hammers, wrenches, and the Geocities toolbox']],
    down: [[2, 'Sound you can hear'], [3, 'Electronic mail, shortened']]
  }
];
const TRIVIA = [
  ['Which port does Mondosupreme watch for the cruise-line ships?', ['Port Canaveral', 'Port Miami', 'Port of Seattle', 'Port of Galveston'], 0],
  ['A 56k modem was famous for which sound?', ['A handshake of squeals and static', 'A cruise ship horn', 'A vinyl scratch', 'A dial tone only'], 0],
  ['What does LCD stand for on a 90s gadget?', ['Liquid crystal display', 'Long cruise day', 'Laser compact disc', 'Local cocoa doppler'], 0],
  ['Cocoa, Florida, sits in which ZIP used on this site?', ['32927', '90210', '10001', '02139'], 0],
  ['Which breakfast recipe is a Mondosupreme sample?', ['Fluffy Buttermilk Pancakes', 'Beef Wellington', 'Lobster Thermidor', 'Peking Duck'], 0],
  ['GeoCities pages were famous for which warning?', ['Under construction GIFs', 'Mandatory login walls', 'Only one font', 'No pictures allowed'], 0],
  ['Kennedy Space Center launches sit on which Florida coast?', ['The Space Coast', 'The Gold Coast', 'The Forgotten Coast', 'The Emerald Coast'], 0],
  ['A Win98 taskbar usually sat where?', ['Along the bottom of the screen', 'Only in the system tray', 'Inside the recycle bin', 'On the mouse cord'], 0],
  ['Which ship class includes Oasis of the Seas?', ['Oasis class', 'Voyager class', 'Vision class', 'Freedom class'], 0],
  ['ICQ buddies announced themselves with which feeling?', ['Uh-oh', 'You have won', 'Mail call', 'All systems go'], 0],
  ['CocoCay is a private stop for which cruise line on this site?', ['The cruise line on this site', 'A cargo barge', 'A river ferry', 'A fishing charter'], 0],
  ['What is a Tamagotchi?', ['A keychain virtual pet', 'A search engine', 'A stock ticker', 'A cruise terminal'], 0],
  ['SLC-40 and SLC-41 are pads at which range?', ['Cape Canaveral Space Force Station', 'Vandenberg only', 'Wallops only', 'Baikonur'], 0],
  ['Which pasta shape is in the sample tomato recipe?', ['Spaghetti', 'Orzo', 'Ditalini', 'Stelline'], 0],
  ['A mini crossword clue that reads Across means the word goes…', ['Left to right', 'Bottom to top', 'In a circle', 'Only on black squares'], 0],
  ['Netscape Navigator was a famous 90s…', ['Web browser', 'Cruise ship', 'Weather radar', 'Stock exchange'], 0],
  ['Port Canaveral Terminal 1 on this site is the tip sheet for…', ['The cruise-line sailings', 'Cargo containers only', 'A space shuttle', 'A fishing tournament'], 0],
  ['The Virtual Pet egg hatches into a pet you can…', ['Feed, bathe, and dress', 'Trade on the stock board', 'File as a tax form', 'Use as a modem'], 0],
  ['An eastbound rocket from the Cape is watched from Cocoa by looking…', ['East and northeast', 'Due west inland', 'Straight down', 'South toward the Keys'], 0],
  ['Chickpea coconut curry in the sample box is which style of dinner?', ['A one-pot plant dinner', 'A raw dessert', 'A frozen pizza', 'A cheese plate only'], 0]
];
const $ = s => document.querySelector(s);
let puzzle, letters, started = 0, clockTimer = 0, active = 0, uid = '', saveState;
let dir = 'across', gridDone = false, gridRevealed = false;

function todayKey() {
  const d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}
function dayNumber() {
  const d = new Date();
  return Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000);
}
function loadState() {
  try { return JSON.parse(localStorage.getItem(KEY)) || {}; }
  catch { return {}; }
}
function writeState() {
  try { localStorage.setItem(KEY, JSON.stringify(saveState)); } catch { /* full */ }
}
function numbers() {
  const nums = Array.from({ length: 5 }, () => Array(5).fill(0));
  let n = 1;
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) {
      if (puzzle.grid[r][c] === '#') continue;
      const across = (c === 0 || puzzle.grid[r][c - 1] === '#') && c < 4 && puzzle.grid[r][c + 1] !== '#';
      const down = (r === 0 || puzzle.grid[r - 1][c] === '#') && r < 4 && puzzle.grid[r + 1][c] !== '#';
      if (across || down) nums[r][c] = n++;
    }
  }
  return nums;
}
function paintGrid() {
  const host = $('#grid');
  const nums = numbers();
  host.replaceChildren();
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) {
      const wrap = document.createElement('div');
      const ch = puzzle.grid[r][c];
      wrap.className = 'cell' + (ch === '#' ? ' black' : '');
      if (ch !== '#') {
        if (nums[r][c]) {
          const num = document.createElement('span');
          num.className = 'num';
          num.textContent = String(nums[r][c]);
          wrap.appendChild(num);
        }
        const input = document.createElement('input');
        input.maxLength = 1;
        input.inputMode = 'text';
        input.autocomplete = 'off';
        input.setAttribute('aria-label', 'Row ' + (r + 1) + ' column ' + (c + 1));
        input.dataset.i = String(r * 5 + c);
        input.value = letters[r * 5 + c] || '';
        input.addEventListener('focus', () => { active = r * 5 + c; markWord(); input.select(); });
        // WebKit places the caret after the tap finishes, undoing the focus selection.
        input.addEventListener('click', () => setTimeout(() => {
          if (document.activeElement === input) input.select();
        }, 0));
        input.addEventListener('pointerdown', () => { if (document.activeElement === input) toggleDir(); });
        input.addEventListener('beforeinput', e => openForLetter(e, input));
        input.addEventListener('input', () => onType(input));
        input.addEventListener('keydown', e => onKey(e, input));
        wrap.appendChild(input);
      }
      host.appendChild(wrap);
    }
  }
}
function focusIndex(index) {
  active = index;
  const input = document.querySelector('#grid input[data-i="' + index + '"]');
  if (input) input.focus();
  markWord();
}
function wordCells(index, direction) {
  const r = Math.floor(index / 5);
  const c = index % 5;
  const out = [];
  if (puzzle.grid[r][c] === '#') return out;
  if (direction === 'down') {
    let y = r;
    while (y > 0 && puzzle.grid[y - 1][c] !== '#') y--;
    for (; y < 5 && puzzle.grid[y][c] !== '#'; y++) out.push(y * 5 + c);
  } else {
    let x = c;
    while (x > 0 && puzzle.grid[r][x - 1] !== '#') x--;
    for (; x < 5 && puzzle.grid[r][x] !== '#'; x++) out.push(r * 5 + x);
  }
  return out;
}
function moveCell(index, dr, dc) {
  let r = Math.floor(index / 5) + dr;
  let c = (index % 5) + dc;
  while (r >= 0 && r < 5 && c >= 0 && c < 5) {
    if (puzzle.grid[r][c] !== '#') return r * 5 + c;
    r += dr;
    c += dc;
  }
  return index;
}
function toggleDir() {
  dir = dir === 'down' ? 'across' : 'down';
  markWord();
}
function clueText(index, direction) {
  const span = wordCells(index, direction);
  if (!span.length) return '';
  const start = span[0];
  const nums = numbers();
  const n = nums[Math.floor(start / 5)][start % 5];
  const list = direction === 'down' ? puzzle.down : puzzle.across;
  const found = list.filter(clue => clue[0] === n)[0];
  const label = direction === 'down' ? 'Down' : 'Across';
  return found ? label + ' ' + found[0] + '. ' + found[1] : label;
}
function markWord() {
  document.querySelectorAll('#grid .cell').forEach(cell => cell.classList.remove('is-word', 'is-active'));
  if (!puzzle) return;
  const span = wordCells(active, dir);
  span.forEach(i => {
    const input = document.querySelector('#grid input[data-i="' + i + '"]');
    if (input) input.parentNode.classList.add('is-word');
  });
  const current = document.querySelector('#grid input[data-i="' + active + '"]');
  if (current) current.parentNode.classList.add('is-active');
  const bar = $('#clueBar');
  if (bar) bar.textContent = clueText(active, dir);
  const btn = $('#dirBtn');
  if (btn) {
    const down = dir === 'down';
    btn.textContent = down ? 'Down' : 'Across';
    btn.setAttribute('aria-pressed', down ? 'true' : 'false');
  }
  document.querySelectorAll('.clues button').forEach(node => node.removeAttribute('aria-current'));
  if (!span.length) return;
  const nums = numbers();
  const n = nums[Math.floor(span[0] / 5)][span[0] % 5];
  const host = dir === 'down' ? $('#down') : $('#across');
  if (!host) return;
  host.querySelectorAll('button').forEach(node => {
    if (node.dataset.n === String(n)) node.setAttribute('aria-current', 'true');
  });
}
function stopClock() {
  if (clockTimer) clearInterval(clockTimer);
  clockTimer = 0;
}
function dayStamp() { return todayKey() + ':' + (puzzle ? puzzle.id : ''); }
function ensureClock() {
  if (started || gridDone || gridRevealed) return;
  started = Date.now();
  tickClock();
  clockTimer = setInterval(tickClock, 250);
}
function clueRun() {
  const run = [];
  puzzle.across.forEach(clue => run.push([clue[0], 'across']));
  puzzle.down.forEach(clue => run.push([clue[0], 'down']));
  return run;
}
function clueStart(nums, n) {
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) if (nums[r][c] === n) return r * 5 + c;
  }
  return -1;
}
function nextHole(index) {
  const run = clueRun();
  if (!run.length) return null;
  const nums = numbers();
  const span = wordCells(index, dir);
  const origin = span.length ? span[0] : index;
  const n = nums[Math.floor(origin / 5)][origin % 5];
  let at = -1;
  for (let i = 0; i < run.length; i++) {
    if (run[i][0] === n && run[i][1] === dir) { at = i; break; }
  }
  for (let step = 1; step <= run.length; step++) {
    const clue = run[(at + step) % run.length];
    const start = clueStart(nums, clue[0]);
    if (start < 0) continue;
    const cells = wordCells(start, clue[1]);
    for (let k = 0; k < cells.length; k++) {
      if (!letters[cells[k]]) return { index: cells[k], dir: clue[1] };
    }
  }
  return null;
}
function advanceTyped(index) {
  const span = wordCells(index, dir);
  const pos = span.indexOf(index);
  if (pos < 0) return;
  for (let k = pos + 1; k < span.length; k++) {
    if (!letters[span[k]]) { focusIndex(span[k]); return; }
  }
  const next = nextHole(index);
  if (!next) return;
  dir = next.dir;
  focusIndex(next.index);
}
function gridFull() {
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) {
      if (puzzle.grid[r][c] === '#') continue;
      if (!letters[r * 5 + c]) return false;
    }
  }
  return true;
}
function noteFill() {
  const el = $('#msg');
  if (!el || gridDone) return;
  if (!solved() && gridFull()) {
    el.textContent = FULL_MSG;
    return;
  }
  if (el.textContent !== FULL_MSG) return;
  el.textContent = gridRevealed ? 'Revealed. The streak stays with a solve you typed.' : '';
}
function openForLetter(e, input) {
  if (gridDone || e.isComposing) return;
  if (e.inputType !== 'insertText' && e.inputType !== 'insertReplacementText') return;
  if (!e.data || !/^[a-zA-Z]$/.test(e.data)) return;
  // Select rather than clear: clearing the value here drops the insertion in WebKit.
  if (input.value) input.select();
}
function onType(input) {
  if (gridDone) return;
  ensureClock();
  const i = Number(input.dataset.i);
  letters[i] = (input.value || '').toUpperCase().replace(/[^A-Z]/g, '').slice(0, 1);
  input.value = letters[i];
  input.parentNode.classList.remove('bad', 'good');
  if (letters[i]) advanceTyped(i);
  saveState.letters = letters;
  saveState.puzzle = puzzle.id;
  writeState();
  if (!gridRevealed && saveState.revealed !== dayStamp() && solved()) finishGrid();
  noteFill();
}
function onKey(e, input) {
  const i = Number(input.dataset.i);
  if (e.key === ' ') { e.preventDefault(); toggleDir(); return; }
  if (/^[a-zA-Z]$/.test(e.key)) ensureClock();
  const span = wordCells(i, dir);
  const pos = span.indexOf(i);
  if (e.key === 'Backspace' && !input.value && pos > 0) {
    const prev = span[pos - 1];
    letters[prev] = '';
    focusIndex(prev);
    const node = document.querySelector('#grid input[data-i="' + prev + '"]');
    if (node) {
      node.value = '';
      node.parentNode.classList.remove('bad', 'good');
    }
    saveState.letters = letters;
    saveState.puzzle = puzzle.id;
    writeState();
    noteFill();
    e.preventDefault();
  } else if (e.key === 'Backspace' && input.value && !gridDone) {
    e.preventDefault();
    input.value = '';
    onType(input);
  } else if (e.key === 'ArrowRight') { dir = 'across'; focusIndex(moveCell(i, 0, 1)); e.preventDefault(); }
  else if (e.key === 'ArrowLeft') { dir = 'across'; focusIndex(moveCell(i, 0, -1)); e.preventDefault(); }
  else if (e.key === 'ArrowDown') { dir = 'down'; focusIndex(moveCell(i, 1, 0)); e.preventDefault(); }
  else if (e.key === 'ArrowUp') { dir = 'down'; focusIndex(moveCell(i, -1, 0)); e.preventDefault(); }
}
function solved() {
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) {
      if (puzzle.grid[r][c] === '#') continue;
      if ((letters[r * 5 + c] || '') !== puzzle.grid[r][c]) return false;
    }
  }
  return true;
}
function tickClock() {
  const el = $('#clock');
  if (!el) return;
  const ms = started ? Date.now() - started : 0;
  const s = Math.floor(ms / 1000);
  el.textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
}
function markStreak(kind) {
  const day = todayKey();
  const prev = saveState.streakDay;
  if (saveState[kind] === day) return saveState.streak || 1;
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);
  const y = yesterday.getFullYear() + '-' + String(yesterday.getMonth() + 1).padStart(2, '0') + '-' + String(yesterday.getDate()).padStart(2, '0');
  saveState.streak = prev === y || prev === day ? (saveState.streak || 0) + (prev === day ? 0 : 1) : 1;
  if (prev !== day) saveState.streakDay = day;
  saveState[kind] = day;
  writeState();
  return saveState.streak;
}
function finishGrid() {
  if (gridDone || gridRevealed || saveState.revealed === dayStamp()) return;
  gridDone = true;
  saveState.gridDone = dayStamp();
  writeState();
  stopClock();
  document.querySelectorAll('#grid .cell:not(.black)').forEach(cell => cell.classList.add('good'));
  const streak = markStreak('gridDay');
  const ms = started ? Date.now() - started : 0;
  $('#msg').textContent = 'Filled. Streak ' + streak + '.';
  postScore('grid', 100, streak, ms);
}
function checkGrid() {
  let wrong = 0;
  document.querySelectorAll('#grid input').forEach(input => {
    const i = Number(input.dataset.i);
    const r = Math.floor(i / 5), c = i % 5;
    const ok = letters[i] && letters[i] === puzzle.grid[r][c];
    input.parentNode.classList.toggle('bad', !!(letters[i] && !ok));
    input.parentNode.classList.toggle('good', !!ok);
    if (letters[i] && !ok) wrong++;
  });
  $('#msg').textContent = wrong ? wrong + (wrong === 1 ? ' letter' : ' letters') + ' to rethink.' : (solved() ? 'That is the grid.' : 'Keep going.');
}
function revealGrid() {
  if (gridDone) return;
  for (let r = 0; r < 5; r++) {
    for (let c = 0; c < 5; c++) if (puzzle.grid[r][c] !== '#') letters[r * 5 + c] = puzzle.grid[r][c];
  }
  gridRevealed = true;
  saveState.letters = letters;
  saveState.puzzle = puzzle.id;
  saveState.revealed = dayStamp();
  writeState();
  stopClock();
  paintGrid();
  markWord();
  $('#msg').textContent = 'Revealed. The streak stays with a solve you typed.';
}
function paintClues() {
  const across = $('#across');
  const down = $('#down');
  across.replaceChildren();
  down.replaceChildren();
  puzzle.across.forEach(clue => across.appendChild(clueButton(clue, 'across')));
  puzzle.down.forEach(clue => down.appendChild(clueButton(clue, 'down')));
}
function clueButton(clue, direction) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.dataset.n = String(clue[0]);
  btn.dataset.dir = direction;
  btn.textContent = clue[0] + '. ' + clue[1];
  btn.addEventListener('click', () => {
    dir = direction;
    const nums = numbers();
    for (let r = 0; r < 5; r++) for (let c = 0; c < 5; c++) if (nums[r][c] === clue[0]) { focusIndex(r * 5 + c); return; }
  });
  return btn;
}
function setPuzzle(next, keep) {
  puzzle = next;
  const saved = saveState.puzzle === next.id && Array.isArray(saveState.letters) ? saveState.letters : [];
  letters = keep && saved.length === 25 ? saved.slice() : Array(25).fill('');
  const mark = todayKey() + ':' + next.id;
  gridDone = !!(keep && saveState.gridDone === mark);
  gridRevealed = !!(keep && saveState.revealed === mark);
  dir = 'across';
  active = 0;
  started = 0;
  stopClock();
  tickClock();
  $('#puzzleName').textContent = next.title + ' · ' + todayKey();
  paintGrid();
  if (gridDone) document.querySelectorAll('#grid .cell:not(.black)').forEach(cell => cell.classList.add('good'));
  paintClues();
  markWord();
  let status = 'Type a letter. The highlight shows the Across or Down word.';
  if (gridDone) status = 'Filled.';
  else if (gridRevealed) status = 'Revealed. The streak stays with a solve you typed.';
  else if (gridFull() && !solved()) status = FULL_MSG;
  $('#msg').textContent = status;
}
function paintArchives() {
  const host = $('#archives');
  host.replaceChildren();
  PUZZLES.forEach(item => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn';
    btn.textContent = item.title;
    btn.addEventListener('click', () => setPuzzle(item, false));
    host.appendChild(btn);
  });
}
function triviaSet() {
  const rand = mulberry(dayNumber());
  const bag = TRIVIA.slice();
  for (let i = bag.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    const swap = bag[i]; bag[i] = bag[j]; bag[j] = swap;
  }
  return bag.slice(0, 5).map(q => {
    const choices = q[1].map((text, i) => ({ text, ok: i === q[2] }));
    for (let i = choices.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      const swap = choices[i]; choices[i] = choices[j]; choices[j] = swap;
    }
    return [q[0], choices];
  });
}
function mulberry(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function paintTrivia() {
  const host = $('#trivia');
  const quiz = triviaSet();
  let score = 0, answered = 0;
  host.replaceChildren();
  quiz.forEach((q, qi) => {
    const box = document.createElement('article');
    box.className = 'q';
    const p = document.createElement('p');
    p.textContent = (qi + 1) + '. ' + q[0];
    box.appendChild(p);
    q[1].forEach(choice => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn choice';
      btn.textContent = choice.text;
      if (choice.ok) btn.dataset.ok = '1';
      btn.addEventListener('click', () => {
        if (box.dataset.done) return;
        box.dataset.done = '1';
        answered++;
        if (choice.ok) {
          score++;
          btn.classList.add('is-right');
          btn.textContent = choice.text + ' ✓';
        } else {
          btn.classList.add('is-wrong');
          btn.textContent = choice.text + ' ×';
          const right = box.querySelector('[data-ok="1"]');
          if (right) right.classList.add('is-right');
        }
        if (answered === quiz.length) {
          const streak = markStreak('triviaDay');
          $('#triviaMsg').textContent = score + ' / 5. Streak ' + streak + '.';
          postScore('trivia', score * 20, streak, 0);
        }
      });
      box.appendChild(btn);
    });
    host.appendChild(box);
  });
}
/* Firebase loads later (firebase-boot.js). Run fn once it is ready, without starting the load early.
   Pages that still load Firebase directly run fn immediately. */
function whenFirebaseReady(fn) {
  if (typeof window.mondoLoadFirebase !== 'function') { fn(); return; }
  var start = function () { window.mondoLoadFirebase().then(function () { fn() }, function () {}) }
  if (window.__mondoFirebaseReady) start()
  else document.addEventListener('mondo-firebase', start, { once: true })
}
function bootFirebase() {
  if (typeof window.mondoLoadFirebase === 'function' && !window.__mondoFirebaseReady) {
    whenFirebaseReady(bootFirebase);
    return;
  }
  const c = window.MONDO_BOARD_CONFIG;
  if (typeof firebase === 'undefined' || !c) return;
  try { if (!firebase.apps.length) firebase.initializeApp(c); } catch { return; }
  firebase.auth().onAuthStateChanged(async user => {
    if (!user) {
      try { await firebase.auth().signInAnonymously(); } catch { /* local scores remain */ }
      return;
    }
    uid = user.uid;
    listenBoard();
  });
}
function listenBoard() {
  const day = todayKey();
  firebase.database().ref('crossword/scores/' + day).on('value', snap => {
    const val = snap.val() || {};
    const rows = Object.keys(val).map(id => Object.assign({ id }, val[id]));
    paintBoard($('#gridBoard'), rows.filter(r => r.kind === 'grid'));
    paintBoard($('#triviaBoard'), rows.filter(r => r.kind === 'trivia'));
    const banner = $('#syncBanner');
    if (banner) banner.hidden = true;
  }, () => {
    const banner = $('#syncBanner');
    if (banner) banner.hidden = false;
  });
}
function paintBoard(el, rows) {
  if (!el) return;
  el.replaceChildren();
  rows.sort((a, b) => (b.score || 0) - (a.score || 0) || (a.ms || 0) - (b.ms || 0));
  if (!rows.length) {
    const li = document.createElement('li');
    li.textContent = 'No scores posted yet today.';
    el.appendChild(li);
    return;
  }
  rows.slice(0, 12).forEach(row => {
    const li = document.createElement('li');
    li.textContent = (row.name || 'Guest') + ' · ' + (row.score || 0) + ' · streak ' + (row.streak || 0);
    el.appendChild(li);
  });
}
const pendingScores = [];
let pendingScoresArmed = false;
function flushPendingScores() {
  if (!pendingScoresArmed) return;
  pendingScoresArmed = false;
  const rows = pendingScores.splice(0);
  rows.forEach(row => postScore(row[0], row[1], row[2], row[3]));
}
async function postScore(kind, score, streak, ms) {
  if ((!uid || typeof firebase === 'undefined' || !firebase.apps.length) && typeof window.mondoLoadFirebase === 'function' && (typeof firebase === 'undefined' || !uid)) {
    pendingScores.push([kind, score, streak, ms]);
    if (!pendingScoresArmed) {
      pendingScoresArmed = true;
      whenFirebaseReady(() => setTimeout(flushPendingScores, uid ? 0 : 1500));
    }
    return;
  }
  if (!uid || typeof firebase === 'undefined' || !firebase.apps.length) return;
  const name = (($('#playerName') && $('#playerName').value) || 'Guest').replace(/[^A-Za-z0-9 ]/g, '').trim().slice(0, 16) || 'Guest';
  if (!/^[A-Za-z]/.test(name)) return;
  const day = todayKey();
  try {
    await firebase.database().ref('crossword/scores/' + day + '/' + uid + kind).set({
      name, kind, score, streak, ms: Math.max(0, ms | 0), date: day, at: firebase.database.ServerValue.TIMESTAMP
    });
  } catch { const banner = $('#syncBanner'); if (banner) banner.hidden = false; }
}
function init() {
  const year = $('#yr');
  if (year) year.textContent = String(new Date().getFullYear());
  saveState = loadState();
  const daily = PUZZLES[dayNumber() % PUZZLES.length];
  setPuzzle(daily, true);
  paintArchives();
  paintTrivia();
  $('#checkBtn').onclick = checkGrid;
  $('#revealBtn').onclick = revealGrid;
  const dirBtn = $('#dirBtn');
  if (dirBtn) dirBtn.onclick = toggleDir;
  bootFirebase();
}
document.addEventListener('DOMContentLoaded', init);
})();
