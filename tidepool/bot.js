/* Beginner bot for Tide Pool. Not loaded by the page.
   node tidepool/bot.js
   TUNE=1 node tidepool/bot.js
*/
'use strict';

var Tide = require('./tidepool.js');

function percentile(sorted, p) {
  if (!sorted.length) return 0;
  var i = Math.min(sorted.length - 1, Math.max(0, Math.ceil(p * sorted.length) - 1));
  return sorted[i];
}

function sample(level, policy, n) {
  var finals = [];
  var left = [];
  var wins = 0;
  for (var i = 0; i < n; i++) {
    var seed = ((i + 1) * 7919 + level.id * 104729) >>> 0 || 1;
    var sim = Tide.simulate(level, seed, policy);
    var judged = Tide.judge(level, sim);
    var metric = level.kind === 'score' ? sim.score : sim.cleared;
    finals.push(metric);
    if (judged.won) {
      wins++;
      left.push(judged.movesLeft);
    }
  }
  finals.sort(function (a, b) { return a - b; });
  left.sort(function (a, b) { return a - b; });
  return { wins: wins, n: n, finals: finals, left: left };
}

function tune() {
  Tide.LEVELS.forEach(function (level) {
    var policy = level.id <= 3 ? Tide.firstPolicy : Tide.bestPolicy;
    var run = sample(level, policy, 40);
    var loose = level.id <= 3 ? run : sample(Object.assign({}, level, { target: 1, star2: 99, star3: 99 }), policy, 30);
    var metric = level.id <= 3 ? run.finals : sample(level, Tide.bestPolicy, 24).finals;
    console.log(
      'L' + level.id,
      level.kind,
      level.creature || '',
      'types', level.types,
      'moves', level.moves,
      'now', level.target,
      'win', run.wins + '/' + run.n,
      'p15', percentile(metric, 0.15),
      'p25', percentile(metric, 0.25),
      'p50', percentile(metric, 0.5),
      'left p30', percentile(run.left, 0.3),
      'left p60', percentile(run.left, 0.6)
    );
    if (loose) { /* placeholder to keep the sample call obvious */ }
  });
}

function assert(cond, message) {
  if (!cond) throw new Error(message);
}

function rules() {
  var board = [
    ['star', 'star', 'crab', 'shell', 'urchin', 'snail'],
    ['shell', 'shell', 'star', 'urchin', 'crab', 'snail'],
    ['crab', 'urchin', 'shell', 'snail', 'star', 'crab'],
    ['urchin', 'snail', 'crab', 'star', 'shell', 'urchin'],
    ['snail', 'crab', 'urchin', 'shell', 'star', 'shell'],
    ['star', 'shell', 'snail', 'crab', 'urchin', 'star']
  ];
  var before = Tide.clone(board);
  assert(Tide.wouldMatch(board, { r: 0, c: 2 }, { r: 1, c: 2 }), 'swap should match');
  assert(JSON.stringify(board) === JSON.stringify(before), 'wouldMatch must not change the board');
  Tide.swap(board, { r: 0, c: 2 }, { r: 1, c: 2 });
  var rng = Tide.makeRng(3);
  var settled = Tide.settle(board, rng, 6);
  assert(settled.score >= 30, 'a match scores');
  assert((settled.cleared.star || 0) >= 3, 'three starfish clear');
  assert(Tide.findMatches(board).length === 0, 'board settles with no leftover match');

  var fall = [
    ['star', 'shell', 'urchin', 'snail', 'crab', 'shell'],
    ['star', 'urchin', 'snail', 'crab', 'shell', 'urchin'],
    ['crab', 'crab', 'crab', 'star', 'urchin', 'snail'],
    ['star', 'shell', 'snail', 'urchin', 'crab', 'star'],
    ['shell', 'urchin', 'star', 'snail', 'shell', 'crab'],
    ['snail', 'star', 'shell', 'crab', 'urchin', 'star']
  ];
  var fell = Tide.settle(fall, Tide.makeRng(9), 6);
  assert(fell.chain >= 2, 'a falling line should chain, got ' + fell.chain);
  assert(fell.score > 60, 'a chain should score more than one match');
}

function dealtFirst(level, n) {
  var wins = 0;
  for (var i = 0; i < n; i++) {
    var seed = Tide.deal(level, function () {
      return ((i + 1) * 0.173 + level.id * 0.01) % 1;
    });
    var judged = Tide.judge(level, Tide.simulate(level, seed, Tide.firstPolicy));
    if (judged.won) wins++;
  }
  return wins;
}

function dealtBest(level, n) {
  var wins = 0;
  for (var i = 0; i < n; i++) {
    var seed = Tide.deal(level, function () {
      return ((i + 3) * 0.131 + level.id * 0.02) % 1;
    });
    var judged = Tide.judge(level, Tide.simulate(level, seed, Tide.bestPolicy));
    if (judged.won) wins++;
  }
  return wins;
}

function naturalFirst(level, n) {
  var wins = 0;
  for (var i = 0; i < n; i++) {
    var seed = ((i + 11) * 3571 + level.id * 97) >>> 0 || 1;
    var judged = Tide.judge(level, Tide.simulate(level, seed, Tide.firstPolicy));
    if (judged.won) wins++;
  }
  return wins;
}

function main() {
  if (process.env.TUNE) {
    tune();
    return;
  }
  rules();
  var failed = false;
  Tide.LEVELS.forEach(function (level) {
    if (level.id <= 3) {
      var natural = naturalFirst(level, 10);
      var dealt = dealtFirst(level, 10);
      console.log('level ' + level.id + ' first-found natural ' + natural + '/10, dealt ' + dealt + '/10');
      if (dealt < 7 || natural < 7) failed = true;
    } else {
      var best = dealtBest(level, 8);
      console.log('level ' + level.id + ' best-greedy dealt ' + best + '/8');
      if (best < 8) failed = true;
    }
  });
  if (failed) {
    console.error('FAIL');
    process.exit(1);
  }
  console.log('PASS');
}

main();
