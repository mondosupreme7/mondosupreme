/* Klondike rules for Pocket Solitaire. No DOM. */
(function (root, factory) {
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PocketSolitaire = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var RANKS = 'A23456789TJQK';
  var SUITS = 'SHDC';
  var RANK_NAME = ['ace', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'jack', 'queen', 'king'];
  var SUIT_NAME = ['spades', 'hearts', 'clubs', 'diamonds'];
  /* Draw-1 seeds. Each was dealt with mulberry32 and replayed to a full foundation. */
  var SEEDS = [2, 8, 10, 13, 14, 18, 19, 23, 24, 25, 31, 33];

  function idOf(card) { return card & 63; }
  function isUp(card) { return card >= 64; }
  function rank(card) { return idOf(card) % 13; }
  function suit(card) { return (idOf(card) / 13) | 0; }
  function color(card) { return suit(card) & 1; }
  function face(card, up) { return idOf(card) | (up ? 64 : 0); }
  function top(list) { return list.length ? list[list.length - 1] : null; }

  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function shuffle(seed) {
    var cards = [];
    var i;
    for (i = 0; i < 52; i++) cards.push(i);
    var rnd = mulberry32(seed >>> 0);
    for (i = 51; i > 0; i--) {
      var j = Math.floor(rnd() * (i + 1));
      var swap = cards[i];
      cards[i] = cards[j];
      cards[j] = swap;
    }
    return cards;
  }

  function deal(seed, draw) {
    var deck = shuffle(seed >>> 0);
    var n = 0;
    var t = [[], [], [], [], [], [], []];
    var row;
    var col;
    for (row = 0; row < 7; row++) {
      for (col = row; col < 7; col++) {
        var card = deck[n++];
        t[col].push(row === col ? face(card, true) : face(card, false));
      }
    }
    var stock = [];
    for (var s = deck.length - 1; s >= n; s--) stock.push(deck[s]);
    return {
      draw: draw === 3 ? 3 : 1,
      f: [0, 0, 0, 0],
      t: t,
      stock: stock,
      waste: []
    };
  }

  function clone(state) {
    return {
      draw: state.draw,
      f: state.f.slice(),
      t: state.t.map(function (col) { return col.slice(); }),
      stock: state.stock.slice(),
      waste: state.waste.slice()
    };
  }

  function won(state) {
    return state.f[0] + state.f[1] + state.f[2] + state.f[3] === 52;
  }

  function allFaceUp(state) {
    if (state.stock.length) return false;
    for (var c = 0; c < 7; c++) {
      var col = state.t[c];
      for (var i = 0; i < col.length; i++) if (!isUp(col[i])) return false;
    }
    return true;
  }

  function canFoundation(state, card) {
    return state.f[suit(card)] === rank(card);
  }

  function isSafe(state, card) {
    var r = rank(card);
    var s = suit(card);
    if (state.f[s] !== r) return false;
    var opp = (s & 1) ? [0, 2] : [1, 3];
    return state.f[opp[0]] >= r && state.f[opp[1]] >= r;
  }

  function canTableau(state, card, col) {
    var pile = state.t[col];
    if (!pile.length) return rank(card) === 12;
    var pileTop = top(pile);
    if (!isUp(pileTop)) return false;
    return rank(card) + 1 === rank(pileTop) && color(card) !== color(pileTop);
  }

  function movableFrom(state, col, index) {
    var pile = state.t[col];
    if (index < 0 || index >= pile.length || !isUp(pile[index])) return false;
    for (var k = index; k < pile.length - 1; k++) {
      if (!isUp(pile[k + 1])) return false;
      if (rank(pile[k + 1]) + 1 !== rank(pile[k])) return false;
      if (color(pile[k + 1]) === color(pile[k])) return false;
    }
    return true;
  }

  function apply(state, move) {
    var token = { t: move.t };
    var card;
    var i;
    if (move.t === 'draw') {
      var n = Math.min(state.draw, state.stock.length);
      token.cards = [];
      for (i = 0; i < n; i++) token.cards.push(state.stock.pop());
      for (i = 0; i < token.cards.length; i++) state.waste.push(idOf(token.cards[i]));
      return token;
    }
    if (move.t === 'recycle') {
      token.waste = state.waste.slice();
      state.stock = state.waste.slice().reverse();
      state.waste = [];
      return token;
    }
    if (move.t === 'wf') {
      card = state.waste.pop();
      state.f[suit(card)]++;
      token.card = card;
      return token;
    }
    if (move.t === 'wt') {
      card = state.waste.pop();
      state.t[move.col].push(face(card, true));
      token.card = card;
      token.col = move.col;
      return token;
    }
    if (move.t === 'tf') {
      card = state.t[move.col].pop();
      state.f[suit(card)]++;
      token.card = idOf(card);
      token.col = move.col;
      token.flipped = flipTop(state, move.col);
      return token;
    }
    if (move.t === 'tt') {
      token.cards = state.t[move.from].splice(move.index);
      token.from = move.from;
      token.to = move.to;
      token.index = move.index;
      token.flipped = flipTop(state, move.from);
      for (i = 0; i < token.cards.length; i++) state.t[move.to].push(face(token.cards[i], true));
      return token;
    }
    if (move.t === 'ft') {
      var r = state.f[move.suit] - 1;
      card = move.suit * 13 + r;
      state.f[move.suit]--;
      state.t[move.col].push(face(card, true));
      token.suit = move.suit;
      token.col = move.col;
      token.card = card;
      return token;
    }
    return token;
  }

  function flipTop(state, col) {
    var pile = state.t[col];
    if (!pile.length || isUp(top(pile))) return false;
    pile[pile.length - 1] = face(top(pile), true);
    return true;
  }

  function revert(state, token) {
    var i;
    if (token.t === 'draw') {
      for (i = token.cards.length - 1; i >= 0; i--) {
        state.waste.pop();
        state.stock.push(token.cards[i]);
      }
      return;
    }
    if (token.t === 'recycle') {
      state.waste = token.waste.slice();
      state.stock = [];
      return;
    }
    if (token.t === 'wf') {
      state.f[suit(token.card)]--;
      state.waste.push(token.card);
      return;
    }
    if (token.t === 'wt') {
      state.t[token.col].pop();
      state.waste.push(token.card);
      return;
    }
    if (token.t === 'tf') {
      if (token.flipped) state.t[token.col][state.t[token.col].length - 1] = face(top(state.t[token.col]), false);
      state.f[suit(token.card)]--;
      state.t[token.col].push(face(token.card, true));
      return;
    }
    if (token.t === 'tt') {
      for (i = 0; i < token.cards.length; i++) state.t[token.to].pop();
      if (token.flipped) state.t[token.from][state.t[token.from].length - 1] = face(top(state.t[token.from]), false);
      for (i = 0; i < token.cards.length; i++) state.t[token.from].push(token.cards[i]);
      return;
    }
    if (token.t === 'ft') {
      state.t[token.col].pop();
      state.f[token.suit]++;
    }
  }

  function origins(state) {
    var list = [];
    if (state.waste.length) list.push({ t: 'waste' });
    var c;
    var i;
    for (c = 0; c < 7; c++) {
      var pile = state.t[c];
      for (i = 0; i < pile.length; i++) {
        if (isUp(pile[i]) && movableFrom(state, c, i)) list.push({ t: 'tab', col: c, index: i });
      }
    }
    for (i = 0; i < 4; i++) if (state.f[i] > 0) list.push({ t: 'found', suit: i });
    return list;
  }

  function movesFrom(state, origin, solver) {
    var moves = [];
    var c;
    var card;
    if (origin.t === 'waste') {
      card = top(state.waste);
      if (canFoundation(state, card)) moves.push({ t: 'wf' });
      for (c = 0; c < 7; c++) if (canTableau(state, card, c)) moves.push({ t: 'wt', col: c });
      return moves;
    }
    if (origin.t === 'tab') {
      if (!movableFrom(state, origin.col, origin.index)) return moves;
      card = state.t[origin.col][origin.index];
      if (origin.index === state.t[origin.col].length - 1 && canFoundation(state, card)) {
        moves.push({ t: 'tf', col: origin.col });
      }
      for (c = 0; c < 7; c++) {
        if (c === origin.col) continue;
        if (!canTableau(state, card, c)) continue;
        if (solver && origin.index === 0 && state.t[c].length === 0) continue;
        moves.push({ t: 'tt', from: origin.col, index: origin.index, to: c });
      }
      return moves;
    }
    if (origin.t === 'found' && !solver) {
      if (state.f[origin.suit] <= 0) return moves;
      card = origin.suit * 13 + (state.f[origin.suit] - 1);
      for (c = 0; c < 7; c++) if (canTableau(state, card, c)) moves.push({ t: 'ft', suit: origin.suit, col: c });
    }
    return moves;
  }

  function legalMoves(state, solver) {
    var moves = [];
    var list = origins(state);
    var i;
    var j;
    for (i = 0; i < list.length; i++) {
      if (solver && list[i].t === 'found') continue;
      var from = movesFrom(state, list[i], solver);
      for (j = 0; j < from.length; j++) moves.push(from[j]);
    }
    if (state.stock.length) moves.push({ t: 'draw' });
    else if (state.waste.length) moves.push({ t: 'recycle' });
    return moves;
  }

  /* Waste tops you can turn up by drawing and recycling, without playing a card. */
  function cycleTops(state) {
    var cards = [];
    var i;
    if (!state.stock.length && !state.waste.length) return cards;
    if (state.draw !== 3) {
      for (i = 0; i < state.waste.length; i++) cards.push(idOf(state.waste[i]));
      for (i = 0; i < state.stock.length; i++) cards.push(idOf(state.stock[i]));
      return cards;
    }
    var sim = clone(state);
    var seen = {};
    var guard = 0;
    while (guard++ < 512) {
      var key = sim.stock.join('.') + '/' + sim.waste.join('.');
      if (seen[key]) break;
      seen[key] = 1;
      if (sim.waste.length) cards.push(idOf(top(sim.waste)));
      if (sim.stock.length) apply(sim, { t: 'draw' });
      else if (sim.waste.length) apply(sim, { t: 'recycle' });
      else break;
    }
    return cards;
  }

  function cardCanLand(state, card) {
    if (canFoundation(state, card)) return true;
    for (var c = 0; c < 7; c++) if (canTableau(state, card, c)) return true;
    return false;
  }

  /* A move that turns a card, frees a column for a king, builds a foundation, or plays the waste. */
  function isProductive(state, move) {
    var pile;
    if (move.t === 'wf' || move.t === 'tf' || move.t === 'wt') return true;
    if (move.t !== 'tt') return false;
    pile = state.t[move.from];
    if (move.index > 0 && !isUp(pile[move.index - 1])) return true;
    return move.index === 0 && state.t[move.to].length > 0;
  }

  function sameMove(a, b) {
    if (!a || !b || a.t !== b.t) return false;
    if (a.t === 'tt') return a.from === b.from && a.index === b.index && a.to === b.to;
    if (a.t === 'tf' || a.t === 'wt') return a.col === b.col;
    if (a.t === 'ft') return a.suit === b.suit && a.col === b.col;
    return a.t === 'wf';
  }

  /* The move that puts the same card straight back where it just came from. */
  function straightBack(state, move) {
    if (move.t === 'ft') return { t: 'tf', col: move.col };
    if (move.t === 'tt') return { t: 'tt', from: move.to, index: state.t[move.to].length, to: move.from };
    return null;
  }

  function turnsCard(state, move) {
    return move.t === 'tt' && move.index > 0 && !isUp(state.t[move.from][move.index - 1]);
  }

  /* A wf, tf, wt, or reveal in this position, or a stock/waste card the cycle can land. Skips one undo. */
  function hasDirect(state, back) {
    var moves = legalMoves(state, false);
    var i;
    for (i = 0; i < moves.length; i++) {
      var move = moves[i];
      if (sameMove(move, back)) continue;
      if (move.t === 'wf' || move.t === 'tf' || move.t === 'wt') return true;
      if (turnsCard(state, move)) return true;
    }
    var tops = cycleTops(state);
    for (i = 0; i < tops.length; i++) if (cardCanLand(state, tops[i])) return true;
    return false;
  }

  function hasProductiveMove(state) {
    var moves = legalMoves(state, false);
    var i;
    for (i = 0; i < moves.length; i++) {
      if (isProductive(state, moves[i])) return true;
    }
    var tops = cycleTops(state);
    for (i = 0; i < tops.length; i++) if (cardCanLand(state, tops[i])) return true;
    for (i = 0; i < moves.length; i++) {
      var move = moves[i];
      if (move.t !== 'tt' && move.t !== 'ft') continue;
      if (isProductive(state, move)) continue;
      var next = clone(state);
      apply(next, move);
      if (hasDirect(next, straightBack(state, move))) return true;
    }
    return false;
  }

  function scoreMove(state, move) {
    var card;
    var reveal;
    var empty;
    if (move.t === 'wf') {
      return isSafe(state, top(state.waste)) ? 500 : 120;
    }
    if (move.t === 'tf') {
      return isSafe(state, top(state.t[move.col])) ? 500 : 120;
    }
    if (move.t === 'wt') {
      empty = state.t[move.col].length === 0;
      return (empty ? 200 : 360) - state.t[move.col].length;
    }
    if (move.t === 'tt') {
      if (move.index === 0 && state.t[move.to].length === 0) return -1;
      reveal = move.index > 0 && !isUp(state.t[move.from][move.index - 1]);
      empty = state.t[move.to].length === 0;
      if (reveal && !empty) return 460 - state.t[move.to].length;
      if (reveal) return 440;
      if (!empty) return 200 - state.t[move.to].length;
      return 80;
    }
    if (move.t === 'ft') {
      empty = state.t[move.col].length === 0;
      return (empty ? 70 : 160) - state.t[move.col].length;
    }
    return 0;
  }

  function bestMove(state, origin) {
    var moves = movesFrom(state, origin, false);
    var best = null;
    var bestScore = 0;
    for (var i = 0; i < moves.length; i++) {
      var value = scoreMove(state, moves[i]);
      if (value > bestScore) {
        bestScore = value;
        best = moves[i];
      }
    }
    return best;
  }

  function cardName(card) {
    return RANK_NAME[rank(card)] + ' of ' + SUIT_NAME[suit(card)];
  }

  function moveLabel(state, move) {
    var card;
    if (move.t === 'draw') return state.draw === 3 ? 'Drew three' : 'Drew a card';
    if (move.t === 'recycle') return 'Turned the waste over';
    if (move.t === 'wf') return 'Moved the ' + cardName(top(state.waste)) + ' to its foundation';
    if (move.t === 'wt') return 'Moved the ' + cardName(top(state.waste)) + ' to column ' + (move.col + 1);
    if (move.t === 'tf') return 'Moved the ' + cardName(top(state.t[move.col])) + ' to its foundation';
    if (move.t === 'tt') {
      card = state.t[move.from][move.index];
      return 'Moved the ' + cardName(card) + ' to column ' + (move.to + 1);
    }
    if (move.t === 'ft') {
      card = move.suit * 13 + (state.f[move.suit] - 1);
      return 'Moved the ' + cardName(card) + ' to column ' + (move.col + 1);
    }
    return 'Moved';
  }

  function hash(state) {
    var parts = [state.f.join(',')];
    var c;
    var i;
    for (c = 0; c < 7; c++) {
      var col = state.t[c];
      var text = '';
      for (i = 0; i < col.length; i++) text += col[i].toString(36);
      parts.push(text);
    }
    var stock = '';
    for (i = 0; i < state.stock.length; i++) stock += state.stock[i].toString(36);
    var waste = '';
    for (i = 0; i < state.waste.length; i++) waste += state.waste[i].toString(36);
    parts.push(stock, waste);
    return parts.join('|');
  }

  function packCard(card) {
    var bare = idOf(card);
    var mark = SUITS[suit(bare)];
    if (!isUp(card)) mark = mark.toLowerCase();
    return RANKS[rank(bare)] + mark;
  }

  function unpackCard(text) {
    var r = RANKS.indexOf(text.charAt(0));
    var mark = text.charAt(1);
    var s = SUITS.indexOf(mark.toUpperCase());
    if (r < 0 || s < 0) return null;
    return face(s * 13 + r, mark === mark.toUpperCase());
  }

  function packRun(list, bare) {
    var text = '';
    for (var i = 0; i < list.length; i++) {
      text += bare ? packCard(face(list[i], true)) : packCard(list[i]);
    }
    return text;
  }

  function unpackRun(text, bare) {
    if (text.length % 2) return null;
    var list = [];
    for (var i = 0; i < text.length; i += 2) {
      var card = unpackCard(text.slice(i, i + 2));
      if (card == null) return null;
      list.push(bare ? idOf(card) : card);
    }
    return list;
  }

  function pack(state) {
    var cols = [];
    for (var c = 0; c < 7; c++) cols.push(packRun(state.t[c], false));
    return [
      String(state.draw === 3 ? 3 : 1),
      state.f.join(','),
      packRun(state.stock, true),
      packRun(state.waste, true)
    ].concat(cols).join('#');
  }

  function unpack(text) {
    var parts = String(text || '').split('#');
    if (parts.length !== 11) return null;
    var draw = parts[0] === '3' ? 3 : (parts[0] === '1' ? 1 : 0);
    if (!draw) return null;
    var f = parts[1].split(',');
    if (f.length !== 4) return null;
    var foundations = [];
    for (var i = 0; i < 4; i++) {
      var n = Number(f[i]);
      if (n !== (n | 0) || n < 0 || n > 13) return null;
      foundations.push(n);
    }
    var stock = unpackRun(parts[2], true);
    var waste = unpackRun(parts[3], true);
    if (!stock || !waste) return null;
    var t = [];
    var seen = {};
    var count = 0;
    function take(card) {
      var bare = idOf(card);
      if (seen[bare]) return false;
      seen[bare] = 1;
      count++;
      return true;
    }
    for (var s = 0; s < 4; s++) {
      for (var r = 0; r < foundations[s]; r++) if (!take(s * 13 + r)) return null;
    }
    for (var k = 0; k < stock.length; k++) if (!take(stock[k])) return null;
    for (var w = 0; w < waste.length; w++) if (!take(waste[w])) return null;
    for (var c = 0; c < 7; c++) {
      var col = unpackRun(parts[4 + c], false);
      if (!col) return null;
      for (var j = 0; j < col.length; j++) if (!take(col[j])) return null;
      t.push(col);
    }
    if (count !== 52) return null;
    return { draw: draw, f: foundations, t: t, stock: stock, waste: waste };
  }

  function sameState(a, b) {
    return pack(a) === pack(b);
  }

  function foundations(state) {
    return state.f[0] + state.f[1] + state.f[2] + state.f[3];
  }

  function planAuto(state) {
    if (!allFaceUp(state) || won(state)) return null;
    var heap = [{ s: clone(state), path: [], f: foundations(state), n: 0 }];
    var seen = {};
    var nodes = 0;
    function better(a, b) {
      if (a.f !== b.f) return a.f > b.f;
      return a.n < b.n;
    }
    function push(node) {
      heap.push(node);
      var i = heap.length - 1;
      while (i > 0) {
        var parent = (i - 1) >> 1;
        if (!better(heap[i], heap[parent])) break;
        var swap = heap[i];
        heap[i] = heap[parent];
        heap[parent] = swap;
        i = parent;
      }
    }
    function pop() {
      var best = heap[0];
      var last = heap.pop();
      if (!heap.length || best === last) return best;
      heap[0] = last;
      var i = 0;
      for (;;) {
        var left = i * 2 + 1;
        var right = left + 1;
        var pick = i;
        if (left < heap.length && better(heap[left], heap[pick])) pick = left;
        if (right < heap.length && better(heap[right], heap[pick])) pick = right;
        if (pick === i) break;
        var swap = heap[i];
        heap[i] = heap[pick];
        heap[pick] = swap;
        i = pick;
      }
      return best;
    }
    while (heap.length && nodes < 4000) {
      var node = pop();
      var key = hash(node.s);
      if (seen[key]) continue;
      seen[key] = 1;
      nodes++;
      if (won(node.s)) return node.path;
      var moves = legalMoves(node.s, true);
      for (var m = 0; m < moves.length; m++) {
        var next = clone(node.s);
        apply(next, moves[m]);
        push({ s: next, path: node.path.concat([moves[m]]), f: foundations(next), n: node.n + 1 });
      }
    }
    return null;
  }

  function setSeeds(list) {
    SEEDS = list.slice();
  }

  return {
    RANKS: RANKS,
    SUITS: SUITS,
    RANK_NAME: RANK_NAME,
    SUIT_NAME: SUIT_NAME,
    get SEEDS() { return SEEDS; },
    setSeeds: setSeeds,
    idOf: idOf,
    isUp: isUp,
    rank: rank,
    suit: suit,
    color: color,
    face: face,
    deal: deal,
    clone: clone,
    won: won,
    allFaceUp: allFaceUp,
    canFoundation: canFoundation,
    isSafe: isSafe,
    canTableau: canTableau,
    movableFrom: movableFrom,
    apply: apply,
    revert: revert,
    legalMoves: legalMoves,
    hasProductiveMove: hasProductiveMove,
    movesFrom: movesFrom,
    bestMove: bestMove,
    scoreMove: scoreMove,
    cardName: cardName,
    moveLabel: moveLabel,
    hash: hash,
    pack: pack,
    unpack: unpack,
    sameState: sameState,
    planAuto: planAuto
  };
});
