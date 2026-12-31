/* Tiny Town. One tile a day, or as many as you like in Sandbox. Saved on this device. */
(function (factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (typeof document !== 'undefined') api.boot();
})(function () {
  'use strict';

  var KEY = 'mondosupreme.town.v1';
  var N = 7;
  var LOTS = N * N;
  var TYPES = ['house', 'park', 'shop', 'road', 'farm', 'well'];
  var NAME = { house: 'House', park: 'Park', shop: 'Shop', road: 'Road', farm: 'Farm', well: 'Well' };
  var WEIGHT = { house: 5, road: 5, park: 3, farm: 3, shop: 2, well: 2 };
  var BLURB = {
    house: 'Houses like a park, a well, and a road. Three other houses on the block feel crowded.',
    park: 'A park raises every house it touches. After a day it fills in and helps a little more.',
    shop: 'A shop stays shut until a house and a road both touch it.',
    road: 'A road scores when it touches a home, a shop, or a farm. It scores again when it joins a home to a shop or a farm. Linking roads builds a lane.',
    farm: 'Farms want empty lots beside them, and a well. A house or shop against a farm cuts the harvest. Fields ripen over a few days.',
    well: 'A well cheers a house beside it and waters a farm.'
  };
  var MILESTONES = [
    { id: 'roof', name: 'First roof', test: function (s) { return s.houses >= 1; } },
    { id: 'green', name: 'A green neighbor', test: function (s) { return s.green; } },
    { id: 'lane', name: 'A lane', test: function (s) { return s.roadLinks >= 1; } },
    { id: 'open', name: 'Open for business', test: function (s) { return s.openShops >= 1; } },
    { id: 'water', name: 'Water on the row', test: function (s) { return s.watered; } },
    { id: 'dozen', name: 'A dozen neighbors', test: function (s) { return s.pop >= 12; } },
    { id: 'fed', name: 'The town is fed', test: function (s) { return s.pop >= 8 && s.food >= s.pop; } },
    { id: 'content', name: 'A content town', test: function (s) { return s.houses >= 3 && s.happy >= 75; } },
    { id: 'market', name: 'Market street', test: function (s) { return s.openShops >= 2; } },
    { id: 'full', name: 'Every lot taken', test: function (s) { return s.filled >= LOTS; } }
  ];

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function clamp(n, a, b) { return Math.max(a, Math.min(b, n)); }
  function hashStr(str) {
    var h = 2166136261;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0;
      a = a + 0x6D2B79F5 | 0;
      var t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function daysBetween(a, b) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(a || '') || !/^\d{4}-\d{2}-\d{2}$/.test(b || '')) return 0;
    var da = Date.UTC(+a.slice(0, 4), +a.slice(5, 7) - 1, +a.slice(8, 10));
    var db = Date.UTC(+b.slice(0, 4), +b.slice(5, 7) - 1, +b.slice(8, 10));
    return Math.round((db - da) / 86400000);
  }
  function blankCells() {
    var cells = [];
    for (var i = 0; i < LOTS; i++) cells.push(null);
    return cells;
  }
  function knownType(type) { return TYPES.indexOf(type) >= 0; }

  function around(i) {
    var x = i % N;
    var y = (i / N) | 0;
    var dirs = [{ dx: -1, dy: 0, name: 'west' }, { dx: 1, dy: 0, name: 'east' }, { dx: 0, dy: -1, name: 'north' }, { dx: 0, dy: 1, name: 'south' }];
    var list = [];
    for (var d = 0; d < dirs.length; d++) {
      var nx = x + dirs[d].dx;
      var ny = y + dirs[d].dy;
      if (nx < 0 || ny < 0 || nx >= N || ny >= N) continue;
      list.push({ i: ny * N + nx, dir: dirs[d].name });
    }
    return list;
  }
  function adjOf(cells, i) {
    var counts = { house: 0, park: 0, shop: 0, road: 0, farm: 0, well: 0, empty: 0, list: [] };
    var near = around(i);
    for (var k = 0; k < near.length; k++) {
      var cell = cells[near[k].i];
      var type = cell && knownType(cell.type) ? cell.type : '';
      counts.list.push({ i: near[k].i, dir: near[k].dir, type: type });
      if (!type) counts.empty += 1;
      else counts[type] += 1;
    }
    return counts;
  }
  function seasonFor(cell, ctx) {
    if (!cell) return 0;
    /* Sandbox turn is the number of tiles already placed, so a new tile stays in season 0. */
    if (ctx && ctx.sandbox) return clamp((ctx.turn || 0) - (cell.turn || 0) - 1, 0, 3);
    if (!cell.placed || !ctx || !ctx.today) return 0;
    return clamp(daysBetween(cell.placed, ctx.today), 0, 3);
  }
  function lotName(i) {
    var x = i % N;
    var y = (i / N) | 0;
    var ns = y <= 1 ? 'north' : y >= 5 ? 'south' : '';
    var ew = x <= 1 ? 'west' : x >= 5 ? 'east' : '';
    if (ns && ew) return 'in the ' + ns + ew;
    if (ns) return 'on the ' + ns + ' side';
    if (ew) return 'on the ' + ew + ' side';
    return 'in the middle';
  }

  function scoreTown(cells, ctx) {
    ctx = ctx || {};
    var pop = 0;
    var food = 0;
    var coins = 0;
    var houses = 0;
    var parks = 0;
    var shops = 0;
    var roads = 0;
    var farms = 0;
    var wells = 0;
    var filled = 0;
    var openShops = 0;
    var green = false;
    var watered = false;
    var roadLinks = 0;
    var houseHappy = [];
    var per = new Array(LOTS);

    for (var i = 0; i < LOTS; i++) {
      var cell = cells[i];
      if (!cell || !knownType(cell.type)) continue;
      filled += 1;
      var adj = adjOf(cells, i);
      var season = seasonFor(cell, ctx);
      var row = { type: cell.type, season: season, happy: 0, food: 0, coins: 0, open: false };
      if (cell.type === 'house') {
        houses += 1;
        pop += 4;
        var happy = 48;
        if (adj.park >= 1) happy += 16;
        if (adj.park >= 2) happy += 8;
        var filledPark = false;
        for (var p = 0; p < adj.list.length; p++) {
          if (adj.list[p].type === 'park' && seasonFor(cells[adj.list[p].i], ctx) >= 1) filledPark = true;
        }
        if (filledPark) happy += 6;
        if (adj.well) happy += 10;
        if (adj.road) happy += 6;
        var openShop = false;
        for (var s = 0; s < adj.list.length; s++) {
          if (adj.list[s].type === 'shop' && adjOf(cells, adj.list[s].i).road && adjOf(cells, adj.list[s].i).house) openShop = true;
        }
        if (openShop) happy += 4;
        if (adj.house >= 3) happy -= 12;
        happy = clamp(happy, 0, 100);
        row.happy = happy;
        houseHappy.push(happy);
        if (adj.park) green = true;
      } else if (cell.type === 'farm') {
        farms += 1;
        var yieldFood = 3 + season + adj.empty * 2;
        if (adj.well) yieldFood += 3;
        if (adj.road) yieldFood += 1;
        yieldFood -= adj.house + adj.shop;
        yieldFood = Math.max(0, yieldFood);
        row.food = yieldFood;
        food += yieldFood;
        if (adj.well) watered = true;
      } else if (cell.type === 'shop') {
        shops += 1;
        if (adj.house && adj.road) {
          row.open = true;
          row.coins = 3 + Math.min(2, adj.house) * 2;
          coins += row.coins;
          openShops += 1;
        }
      } else if (cell.type === 'road') {
        roads += 1;
        var gain = 0;
        if (adj.house || adj.shop || adj.farm) gain += 1;
        if (adj.house && (adj.shop || adj.farm)) gain += 1;
        row.coins = gain;
        coins += gain;
        if (adj.road) roadLinks += 1;
      } else if (cell.type === 'park') {
        parks += 1;
      } else if (cell.type === 'well') {
        wells += 1;
      }
      per[i] = row;
    }

    var happy = 0;
    if (houseHappy.length) {
      var sum = 0;
      for (var h = 0; h < houseHappy.length; h++) sum += houseHappy[h];
      happy = Math.round(sum / houseHappy.length);
      if (pop > food) happy -= Math.min(10, pop - food);
      else if (pop >= 4 && food >= pop) happy += 4;
      happy = clamp(happy, 0, 100);
    }
    var settled = Math.min(pop, food);
    var report = {
      pop: pop,
      food: food,
      happy: happy,
      coins: coins,
      score: settled + happy + coins,
      settled: settled,
      houses: houses,
      parks: parks,
      shops: shops,
      roads: roads,
      farms: farms,
      wells: wells,
      filled: filled,
      openShops: openShops,
      green: green,
      watered: watered,
      roadLinks: roadLinks,
      per: per
    };
    report.earned = earnedIds(report);
    return report;
  }
  function earnedIds(report) {
    var ids = [];
    for (var i = 0; i < MILESTONES.length; i++) {
      if (MILESTONES[i].test(report)) ids.push(MILESTONES[i].id);
    }
    return ids;
  }
  function milestoneName(id) {
    for (var i = 0; i < MILESTONES.length; i++) {
      if (MILESTONES[i].id === id) return MILESTONES[i].name;
    }
    return '';
  }

  function deal(seed, needHouse) {
    var rng = mulberry32(seed >>> 0);
    var bag = [];
    for (var t = 0; t < TYPES.length; t++) {
      for (var n = 0; n < WEIGHT[TYPES[t]]; n++) bag.push(TYPES[t]);
    }
    var hand = [];
    var guard = 0;
    while (hand.length < 3 && guard < 60) {
      guard += 1;
      var pick = bag[(rng() * bag.length) | 0];
      if (hand.indexOf(pick) < 0) hand.push(pick);
    }
    if (needHouse && hand.indexOf('house') < 0) hand[2] = 'house';
    return hand;
  }
  function boardKey(cells) {
    var key = '';
    for (var i = 0; i < cells.length; i++) key += cells[i] && knownType(cells[i].type) ? cells[i].type.charAt(0) : '.';
    return key;
  }
  function dailyHand(cells, today) {
    var seed = hashStr('tiny-town|' + today + '|' + boardKey(cells));
    var empty = true;
    for (var i = 0; i < cells.length; i++) if (cells[i]) empty = false;
    return deal(seed, empty);
  }

  function dirsPhrase(adj, type) {
    var names = [];
    for (var i = 0; i < adj.list.length; i++) {
      if (adj.list[i].type === type) names.push(adj.list[i].dir);
    }
    if (!names.length) return '';
    if (names.length === 1) return 'to the ' + names[0];
    return 'to the ' + names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1];
  }

  function preview(cells, i, type, ctx) {
    var before = scoreTown(cells, ctx);
    var next = cells.map(function (c) { return c ? { type: c.type, placed: c.placed, turn: c.turn } : null; });
    next[i] = { type: type, placed: ctx.today || '', turn: ctx.turn || 0 };
    var after = scoreTown(next, ctx);
    var adj = adjOf(cells, i);
    var bits = [];
    if (type === 'house') {
      if (adj.park) bits.push(adj.park > 1 ? 'Parks shade this house on two sides.' : 'A park ' + dirsPhrase(adj, 'park') + ' shades this house.');
      else bits.push('No park touches this lot.');
      if (adj.well) bits.push('A well would cheer it.');
      if (adj.road) bits.push('A road reaches the door.');
      if (adj.house >= 3) bits.push('Houses already crowd this block.');
    } else if (type === 'park') {
      if (adj.house) bits.push(adj.house === 1 ? 'The house ' + dirsPhrase(adj, 'house') + ' would gain a green edge.' : adj.house + ' houses would gain a green edge.');
      else bits.push('No house is beside it yet. The park would wait.');
    } else if (type === 'shop') {
      if (adj.road && adj.house) bits.push('A road and a house meet here, so the shop would open.');
      else if (!adj.road && adj.house) bits.push('A house is beside it, and the shop stays shut until a road arrives.');
      else if (adj.road && !adj.house) bits.push('A road is beside it, and the shop stays shut until a house arrives.');
      else bits.push('The shop would stay shut until a house and a road both arrive.');
    } else if (type === 'road') {
      bits.push(adj.road ? 'It meets a road already down.' : 'This starts a lane.');
      if (adj.house && (adj.shop || adj.farm)) bits.push('It links a home to a shop or a farm.');
      else if (adj.house || adj.shop || adj.farm) bits.push('It serves the lot beside it.');
      else bits.push('It does not serve a home, shop, or farm yet.');
    } else if (type === 'farm') {
      bits.push(adj.empty === 1 ? '1 open lot beside it.' : adj.empty + ' open lots beside it.');
      if (adj.well) bits.push('The well would water the field.');
      if (adj.house || adj.shop) bits.push('A building against the field cuts the harvest.');
    } else if (type === 'well') {
      if (adj.farm && adj.house) bits.push('It would water a farm and cheer a house.');
      else if (adj.farm) bits.push('It would water the farm ' + dirsPhrase(adj, 'farm') + '.');
      else if (adj.house) bits.push('It would cheer the house ' + dirsPhrase(adj, 'house') + '.');
      else bits.push('Nothing beside it needs water yet.');
    }
    if (after.food !== before.food) bits.push('Harvest ' + before.food + ' → ' + after.food + '.');
    if (after.houses && after.happy !== before.happy) bits.push('Happiness ' + before.happy + ' → ' + after.happy + '.');
    if (after.pop !== before.pop) bits.push('People ' + before.pop + ' → ' + after.pop + '.');
    bits.push('Town score ' + before.score + ' → ' + after.score + '.');
    if (after.pop > after.food) bits.push('The harvest would still come up short.');
    else if (after.pop >= 4 && before.pop > before.food && after.food >= after.pop) bits.push('The harvest would cover everyone.');
    return { text: bits.join(' '), before: before, after: after };
  }

  function inspect(cells, i, ctx) {
    var cell = cells[i];
    if (!cell || !knownType(cell.type)) return 'Empty meadow.';
    var adj = adjOf(cells, i);
    var report = scoreTown(cells, ctx);
    var row = report.per[i];
    var bits = [NAME[cell.type] + ' ' + lotName(i) + '.'];
    if (cell.type === 'house') {
      bits.push('This roof feels like ' + row.happy + '.');
      if (adj.park) bits.push('A park sits ' + dirsPhrase(adj, 'park') + '.');
      else bits.push('No park touches it.');
      if (adj.house >= 3) bits.push('The block is crowded.');
    } else if (cell.type === 'shop') {
      bits.push(row.open ? 'Open, bringing ' + row.coins + ' trade.' : 'Shut. It needs a house and a road.');
    } else if (cell.type === 'farm') {
      bits.push('Harvest ' + row.food + '. Season ' + row.season + ' of 3.');
      bits.push(adj.empty ? adj.empty + ' open lots remain.' : 'Buildings press in on every side.');
    } else if (cell.type === 'park') {
      bits.push(row.season >= 1 ? 'Filled in.' : 'Still new. It fills in after a day.');
      bits.push(adj.house ? 'Houses use it.' : 'Waiting for a house.');
    } else if (cell.type === 'road') {
      bits.push(row.coins ? 'Carrying ' + row.coins + ' trade.' : 'Quiet for now.');
    } else if (cell.type === 'well') {
      bits.push(adj.farm || adj.house ? 'In use.' : 'Waiting for a house or a farm.');
    }
    return bits.join(' ');
  }

  /* --- drawing --- */
  function svgOpen() { return '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">'; }
  function meadowSvg(i, night) {
    var a = hashStr('lot' + i);
    var ground = night ? ((i + (i >> 2)) % 2 ? '#243228' : '#1d2b22') : ((i + (i >> 2)) % 2 ? '#c5d98b' : '#d5e6a4');
    var tuft = night ? '#3c5a42' : '#6f9a3e';
    var parts = '<rect width="64" height="64" fill="' + ground + '"/>';
    parts += '<path d="M' + (10 + (a % 7)) + ' 46 l2 -8 M' + (28 + (a % 5)) + ' 50 l1 -7 M' + (46 + (a % 6)) + ' 44 l2 -9" stroke="' + tuft + '" stroke-width="2" fill="none" stroke-linecap="round"/>';
    if (!night && a % 6 === 0) parts += '<circle cx="' + (16 + (a % 20)) + '" cy="' + (18 + (a % 12)) + '" r="2" fill="#d45d7a"/>';
    if (night && a % 4 === 0) parts += '<circle cx="' + (12 + (a % 36)) + '" cy="' + (10 + (a % 16)) + '" r="1.2" fill="#f4e7c1"/>';
    return svgOpen() + parts + '</svg>';
  }
  function puff(cx, cy, cls) {
    return '<circle class="puff ' + cls + '" cx="' + cx + '" cy="' + cy + '" r="2.2" fill="#f4f7fb"/>';
  }
  function tileSvg(type, season, night) {
    var s = svgOpen();
    if (type === 'house') {
      s += '<rect width="64" height="64" fill="' + (night ? '#243028' : '#c5d98b') + '"/>';
      s += '<rect x="40" y="16" width="6" height="12" fill="#7a4b3a"/>';
      s += puff(43, 14, 'a') + puff(46, 11, 'b') + puff(40, 10, 'c');
      s += '<polygon points="10,32 32,12 54,32" fill="#c44932"/>';
      s += '<polygon points="14,31 32,16 36,20 20,32" fill="#e07a62"/>';
      s += '<rect x="16" y="30" width="32" height="24" fill="' + (night ? '#3a342c' : '#f3e2c4') + '"/>';
      s += '<rect x="40" y="30" width="8" height="24" fill="' + (night ? '#2a241c' : '#d9c4a4') + '"/>';
      s += '<rect x="28" y="40" width="8" height="14" fill="#6b3a2a"/>';
      var pane = night ? '#ffd27a' : '#c9e4f2';
      s += '<rect class="lit" x="18" y="34" width="8" height="8" fill="' + pane + '"/>';
      s += '<rect class="lit" x="38" y="34" width="8" height="8" fill="' + pane + '"/>';
    } else if (type === 'park') {
      s += '<rect width="64" height="64" fill="' + (night ? '#1e3324' : '#8fbf5a') + '"/>';
      s += '<rect x="8" y="40" width="14" height="4" rx="1" fill="#8a5a32"/>';
      s += '<rect x="10" y="44" width="2" height="6" fill="#6b4428"/><rect x="18" y="44" width="2" height="6" fill="#6b4428"/>';
      s += '<rect x="14" y="30" width="4" height="14" fill="#6b4428"/>';
      s += '<circle cx="16" cy="26" r="10" fill="' + (night ? '#1d4d32' : '#2f7a3e') + '"/>';
      s += '<rect x="42" y="34" width="3" height="12" fill="#6b4428"/>';
      s += '<circle cx="43" cy="28" r="8" fill="' + (night ? '#245c3c' : '#3e8f4c') + '"/>';
      if (season >= 1) {
        s += '<circle cx="30" cy="48" r="2" fill="#e45d78"/>';
        s += '<circle cx="36" cy="50" r="2" fill="#f0c84a"/>';
        s += '<circle cx="26" cy="52" r="1.6" fill="#f7f2ea"/>';
      }
    } else if (type === 'shop') {
      s += '<rect width="64" height="64" fill="' + (night ? '#2a2824' : '#d7c39a') + '"/>';
      s += '<rect x="12" y="28" width="40" height="26" fill="' + (night ? '#3c342c' : '#f7f1e4') + '"/>';
      s += '<rect x="12" y="22" width="40" height="10" fill="#d4544a"/>';
      s += '<rect x="12" y="22" width="8" height="10" fill="#f4efe4"/><rect x="28" y="22" width="8" height="10" fill="#f4efe4"/><rect x="44" y="22" width="8" height="10" fill="#f4efe4"/>';
      s += '<rect class="lit" x="18" y="34" width="16" height="12" fill="' + (night ? '#ffd27a' : '#b9d7ea') + '"/>';
      s += '<rect x="38" y="36" width="8" height="18" fill="#6b3a2a"/>';
    } else if (type === 'road') {
      s += '<rect width="64" height="64" fill="' + (night ? '#3a342c' : '#cbb892') + '"/>';
      s += '<rect x="6" y="6" width="52" height="52" fill="none" stroke="' + (night ? '#2a241e' : '#a89472') + '" stroke-width="4"/>';
      s += '<rect x="18" y="18" width="10" height="7" fill="' + (night ? '#4a433a' : '#e6d7b8') + '"/>';
      s += '<rect x="34" y="20" width="12" height="6" fill="' + (night ? '#4a433a' : '#e6d7b8') + '"/>';
      s += '<rect x="16" y="36" width="12" height="7" fill="' + (night ? '#4a433a' : '#e6d7b8') + '"/>';
      s += '<rect x="34" y="38" width="11" height="6" fill="' + (night ? '#4a433a' : '#e6d7b8') + '"/>';
    } else if (type === 'farm') {
      var crop = season >= 3 ? '#e2b43a' : season >= 2 ? '#c6b84a' : season >= 1 ? '#7dae4e' : '#6a9a44';
      var h = 4 + season * 2;
      s += '<rect width="64" height="64" fill="#a67c52"/>';
      s += '<rect x="8" y="' + (46 - h) + '" width="28" height="' + h + '" fill="' + crop + '"/>';
      s += '<rect x="8" y="' + (36 - h) + '" width="28" height="' + h + '" fill="' + crop + '"/>';
      s += '<rect x="8" y="' + (26 - Math.min(4, h)) + '" width="28" height="' + Math.min(h, 6) + '" fill="' + crop + '"/>';
      s += '<polygon points="40,28 52,18 64,28" fill="#8c3d32"/>';
      s += '<rect x="42" y="28" width="18" height="18" fill="' + (night ? '#6e332c' : '#a34b3a') + '"/>';
      s += '<rect class="lit" x="48" y="34" width="6" height="6" fill="' + (night ? '#ffd27a' : '#f0d8a8') + '"/>';
    } else if (type === 'well') {
      s += '<rect width="64" height="64" fill="' + (night ? '#243028' : '#c5d98b') + '"/>';
      s += '<rect x="30" y="14" width="3" height="22" fill="#6b5344"/><rect x="46" y="14" width="3" height="22" fill="#6b5344"/>';
      s += '<polygon points="26,18 40,8 54,18" fill="#6d7e8a"/>';
      s += '<ellipse cx="32" cy="40" rx="16" ry="10" fill="#b7b1a6"/>';
      s += '<ellipse cx="32" cy="40" rx="10" ry="6" fill="#7eb6c9"/>';
      s += '<rect x="44" y="36" width="6" height="5" fill="#8a5a32"/>';
    }
    return s + '</svg>';
  }

  /* --- page --- */
  function $(id) { return document.getElementById(id); }

  function readQueryDate(now) {
    var params;
    try { params = new URLSearchParams(window.location.search); } catch (e) { params = null; }
    var asof = params && params.get('asof');
    if (asof && /^\d{4}-\d{2}-\d{2}$/.test(asof)) return asof;
    return now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
  }
  function readHour(now) {
    var params;
    try { params = new URLSearchParams(window.location.search); } catch (e) { params = null; }
    var hour = params && params.get('hour');
    if (hour != null && /^([01]?\d|2[0-3])$/.test(hour)) return +hour;
    return now.getHours();
  }

  function freshSandbox() {
    return { cells: blankCells(), turn: 0, salt: (Math.random() * 1e9) >>> 0, hand: [], milestones: [] };
  }
  function freshDaily() {
    return { cells: blankCells(), placedOn: '', lastSeen: '', snapshot: null, milestones: [], lastPick: '' };
  }
  function cleanCells(raw) {
    var cells = blankCells();
    if (!raw || raw.length !== LOTS) return cells;
    for (var i = 0; i < LOTS; i++) {
      var item = raw[i];
      if (!item || !knownType(item.type)) continue;
      cells[i] = {
        type: item.type,
        placed: /^\d{4}-\d{2}-\d{2}$/.test(item.placed || '') ? item.placed : '',
        turn: typeof item.turn === 'number' ? item.turn : 0
      };
    }
    return cells;
  }
  function cleanIds(list) {
    var out = [];
    if (!list || !list.length) return out;
    for (var i = 0; i < list.length; i++) {
      if (typeof list[i] === 'string' && milestoneName(list[i]) && out.indexOf(list[i]) < 0) out.push(list[i]);
    }
    return out;
  }
  function load() {
    var data = null;
    try { data = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { data = null; }
    var state = { v: 1, mode: 'daily', still: false, daily: freshDaily(), sandbox: freshSandbox() };
    if (!data || typeof data !== 'object') return state;
    if (data.mode === 'sandbox') state.mode = 'sandbox';
    if (data.still === true) state.still = true;
    if (data.daily && typeof data.daily === 'object') {
      state.daily.cells = cleanCells(data.daily.cells);
      state.daily.placedOn = /^\d{4}-\d{2}-\d{2}$/.test(data.daily.placedOn || '') ? data.daily.placedOn : '';
      state.daily.lastSeen = /^\d{4}-\d{2}-\d{2}$/.test(data.daily.lastSeen || '') ? data.daily.lastSeen : '';
      state.daily.milestones = cleanIds(data.daily.milestones);
      state.daily.lastPick = knownType(data.daily.lastPick) ? data.daily.lastPick : '';
      if (data.daily.snapshot && typeof data.daily.snapshot === 'object') state.daily.snapshot = data.daily.snapshot;
    }
    if (data.sandbox && typeof data.sandbox === 'object') {
      state.sandbox.cells = cleanCells(data.sandbox.cells);
      state.sandbox.turn = data.sandbox.turn > 0 ? data.sandbox.turn | 0 : 0;
      state.sandbox.salt = data.sandbox.salt >>> 0;
      state.sandbox.milestones = cleanIds(data.sandbox.milestones);
      if (data.sandbox.hand && data.sandbox.hand.length === 3 && data.sandbox.hand.every(knownType)) state.sandbox.hand = data.sandbox.hand.slice();
    }
    if (!state.sandbox.hand.length) state.sandbox.hand = deal(hashStr('sandbox|' + state.sandbox.salt + '|0'), true);
    return state;
  }
  function save(state) {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* private mode */ }
  }

  function boot() {
    var now = new Date();
    var today = readQueryDate(now);
    var hour = readHour(now);
    var night = hour >= 19 || hour < 6;
    var state = load();
    var ui = { picked: '', ghost: -1, look: -1, focus: 0, cardOn: false, confirmClear: false, note: '' };
    var reduced = false;
    try { reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { reduced = false; }

    var year = $('yr');
    if (year) year.textContent = String(now.getFullYear());
    if (state.still) document.body.classList.add('is-still');

    function ctxFor(boardName) {
      if (boardName === 'sandbox') return { sandbox: true, turn: state.sandbox.turn, today: today };
      return { sandbox: false, today: today, turn: 0 };
    }
    function board() { return state.mode === 'sandbox' ? state.sandbox : state.daily; }
    function cells() { return board().cells; }
    function hand() {
      if (state.mode === 'sandbox') {
        if (!emptyLots(state.sandbox.cells)) return [];
        return state.sandbox.hand;
      }
      if (state.daily.placedOn === today) return [];
      if (!emptyLots(state.daily.cells)) return [];
      return dailyHand(state.daily.cells, today);
    }
    function emptyLots(list) {
      for (var i = 0; i < list.length; i++) if (!list[i]) return true;
      return false;
    }
    function syncMilestones(report) {
      var owned = board().milestones;
      var fresh = [];
      for (var i = 0; i < report.earned.length; i++) {
        if (owned.indexOf(report.earned[i]) < 0) fresh.push(report.earned[i]);
      }
      if (fresh.length) board().milestones = owned.concat(fresh);
      return fresh;
    }
    function snapshot(report) {
      var seasons = {};
      var list = state.daily.cells;
      for (var i = 0; i < list.length; i++) {
        if (!list[i]) continue;
        if (list[i].type === 'farm' || list[i].type === 'park') seasons[i] = seasonFor(list[i], ctxFor('daily'));
      }
      return {
        date: today,
        pop: report.pop,
        happy: report.happy,
        food: report.food,
        coins: report.coins,
        score: report.score,
        milestones: state.daily.milestones.slice(),
        seasons: seasons
      };
    }
    function remember() {
      if (ui.cardOn) return;
      var report = scoreTown(state.daily.cells, ctxFor('daily'));
      state.daily.milestones = report.earned.slice();
      state.daily.lastSeen = today;
      state.daily.snapshot = snapshot(report);
    }

    function growthNotes() {
      var snap = state.daily.snapshot || {};
      var prev = snap.seasons || {};
      var notes = [];
      var list = state.daily.cells;
      for (var i = 0; i < list.length; i++) {
        var cell = list[i];
        if (!cell || (cell.type !== 'farm' && cell.type !== 'park')) continue;
        var nowSeason = seasonFor(cell, ctxFor('daily'));
        var was = typeof prev[i] === 'number' ? prev[i] : (typeof prev[String(i)] === 'number' ? prev[String(i)] : 0);
        if (nowSeason > was) notes.push({ type: cell.type, to: nowSeason, where: lotName(i) });
      }
      return notes;
    }
    function buildCard() {
      var days = daysBetween(state.daily.lastSeen, today);
      if (days < 1) return null;
      var any = false;
      for (var i = 0; i < state.daily.cells.length; i++) if (state.daily.cells[i]) any = true;
      if (!any) return null;
      var report = scoreTown(state.daily.cells, ctxFor('daily'));
      var snap = state.daily.snapshot || {};
      var lines = [];
      lines.push(days === 1 ? 'A day passed.' : days + ' quiet days passed.');
      var grown = growthNotes();
      var shown = grown.slice(0, 3);
      for (var g = 0; g < shown.length; g++) {
        var item = shown[g];
        if (item.type === 'farm') {
          lines.push(item.to === 1 ? 'The farm ' + item.where + ' came into its first season.' : 'The farm ' + item.where + ' moved into season ' + item.to + '.');
        } else {
          lines.push('The park ' + item.where + ' filled in.');
        }
      }
      if (grown.length > shown.length) lines.push((grown.length - shown.length) + ' more lots filled in.');
      if (!grown.length) lines.push('The lots held where you left them.');
      function delta(label, key) {
        if (typeof snap[key] !== 'number') return label + ' ' + report[key] + '.';
        if (snap[key] === report[key]) return label + ' held at ' + report[key] + '.';
        var word = report[key] > snap[key] ? 'up from ' : 'down from ';
        return label + ' ' + report[key] + ', ' + word + snap[key] + '.';
      }
      lines.push(delta('People', 'pop').replace(/\.$/, '') + '. ' + delta('Happiness', 'happy') + ' ' + delta('Town score', 'score'));
      var prevMiles = snap.milestones || [];
      var fresh = [];
      for (var m = 0; m < state.daily.milestones.length; m++) {
        if (prevMiles.indexOf(state.daily.milestones[m]) < 0) fresh.push(milestoneName(state.daily.milestones[m]));
      }
      if (fresh.length) lines.push('New: ' + fresh.join(', ') + '.');
      if (state.daily.placedOn === today) lines.push('Today’s tile is already set.');
      else lines.push('A new hand is waiting.');
      return lines;
    }

    if (state.mode === 'daily' && state.daily.lastSeen && state.daily.lastSeen < today) {
      var cardLines = buildCard();
      if (cardLines) ui.cardOn = true;
    }
    if (!ui.cardOn) remember();

    function setNote(text) {
      ui.note = text || '';
      var live = $('townLive');
      if (live) live.textContent = ui.note;
    }

    function render() {
      var mode = state.mode;
      var ctx = ctxFor(mode);
      var report = scoreTown(cells(), ctx);
      syncMilestones(report);
      document.body.classList.toggle('is-night', night);
      var boardEl = $('townBoard');
      if (boardEl) boardEl.classList.toggle('is-night', night);
      var sky = $('townSky');
      if (sky) sky.textContent = night ? 'Night' : 'Day';

      $('modeDaily').setAttribute('aria-pressed', mode === 'daily' ? 'true' : 'false');
      $('modeSandbox').setAttribute('aria-pressed', mode === 'sandbox' ? 'true' : 'false');
      var motion = $('motionBtn');
      if (motion) motion.textContent = state.still ? 'Play motion' : 'Pause motion';

      var lede = $('townLede');
      if (mode === 'sandbox') {
        lede.textContent = emptyLots(cells()) ? 'Sandbox. Place one tile, then draw another. Turn ' + (state.sandbox.turn + 1) + '.' : 'Every lot is taken. A new town starts the meadow over.';
      } else if (state.daily.placedOn === today) {
        lede.textContent = 'You placed ' + (state.daily.lastPick ? 'the ' + NAME[state.daily.lastPick].toLowerCase() : 'a tile') + ' today. The next hand arrives tomorrow. Sandbox stays open.';
      } else if (!emptyLots(cells())) {
        lede.textContent = 'Every lot in the daily town is taken.';
      } else if (!state.daily.cells.some(function (c) { return !!c; })) {
        lede.textContent = 'One tile today. A house gives the meadow its first neighbors.';
      } else {
        lede.textContent = night ? 'Night in the town. One tile today.' : 'One tile today. Neighbors decide whether it thrives.';
      }

      $('statPop').textContent = String(report.pop);
      $('statPopNote').textContent = !report.pop ? 'Nobody lives here yet' : (report.food >= report.pop ? 'The harvest covers them' : 'The harvest is short');
      $('statHappy').textContent = report.houses ? String(report.happy) : '—';
      $('statFood').textContent = String(report.food);
      $('statScore').textContent = String(report.score);
      $('statTrade').textContent = String(report.coins);

      var card = $('townCard');
      if (ui.cardOn) {
        var lines = buildCard() || [];
        card.hidden = false;
        var copy = $('townCardCopy');
        copy.textContent = '';
        for (var li = 0; li < lines.length; li++) {
          var p = document.createElement('p');
          p.textContent = lines[li];
          copy.appendChild(p);
        }
      } else card.hidden = true;

      paintGrid(report, ctx);
      paintHand();
      paintPreview(ctx);
      paintMiles();
      paintSandboxTools();
      save(state);
    }

    function paintGrid(report, ctx) {
      var grid = $('townGrid');
      var active = document.activeElement;
      var keep = active && grid.contains(active) ? +active.getAttribute('data-i') : null;
      grid.textContent = '';
      var list = cells();
      var currentHand = hand();
      var canPlace = currentHand.length > 0 && ui.picked && currentHand.indexOf(ui.picked) >= 0;
      var rowEl = null;
      for (var i = 0; i < LOTS; i++) {
        if (i % N === 0) {
          rowEl = document.createElement('div');
          rowEl.className = 'town-row';
          rowEl.setAttribute('role', 'row');
          grid.appendChild(rowEl);
        }
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'lot';
        btn.setAttribute('role', 'gridcell');
        btn.setAttribute('data-i', String(i));
        btn.setAttribute('aria-rowindex', String(((i / N) | 0) + 1));
        btn.setAttribute('aria-colindex', String((i % N) + 1));
        btn.tabIndex = (keep == null ? i === ui.focus : i === keep) ? 0 : -1;
        var cell = list[i];
        var label;
        if (!cell) {
          btn.innerHTML = meadowSvg(i, night);
          if (ui.ghost === i && canPlace) {
            btn.classList.add('is-pick');
            btn.insertAdjacentHTML('beforeend', '<span class="ghost">' + tileSvg(ui.picked, 0, night) + '</span>');
            label = 'Row ' + (((i / N) | 0) + 1) + ', column ' + ((i % N) + 1) + ', chosen for a ' + NAME[ui.picked].toLowerCase();
          } else {
            label = 'Row ' + (((i / N) | 0) + 1) + ', column ' + ((i % N) + 1) + ', empty meadow';
          }
        } else {
          var season = seasonFor(cell, ctx);
          btn.innerHTML = tileSvg(cell.type, season, night);
          btn.classList.add('is-filled');
          label = NAME[cell.type] + ', row ' + (((i / N) | 0) + 1) + ', column ' + ((i % N) + 1);
        }
        btn.setAttribute('aria-label', label);
        rowEl.appendChild(btn);
      }
      if (keep != null) {
        var again = grid.querySelector('[data-i="' + keep + '"]');
        if (again) again.focus();
      }
    }

    function paintHand() {
      var box = $('townHand');
      var current = hand();
      box.textContent = '';
      var heading = $('handLabel');
      if (!current.length) {
        heading.textContent = state.mode === 'daily' && state.daily.placedOn === today ? 'Today’s tile is set' : 'No tiles left to place';
        return;
      }
      heading.textContent = state.mode === 'sandbox' ? 'Choose one of three' : 'Today’s three. Place one.';
      for (var i = 0; i < current.length; i++) {
        var type = current[i];
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'hand-btn';
        btn.setAttribute('data-type', type);
        var on = ui.picked === type;
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.innerHTML = '<span class="hand-art" aria-hidden="true">' + tileSvg(type, 1, night) + '</span><span class="hand-name">' + NAME[type] + '</span>';
        box.appendChild(btn);
      }
      if (ui.picked && current.indexOf(ui.picked) < 0) ui.picked = '';
    }

    function paintPreview(ctx) {
      var node = $('townPreview');
      var place = $('placeBtn');
      var list = cells();
      var current = hand();
      var ready = ui.picked && current.indexOf(ui.picked) >= 0 && ui.ghost >= 0 && !list[ui.ghost];
      place.hidden = !ready;
      place.disabled = !ready;
      if (ui.look >= 0 && list[ui.look] && ui.ghost < 0) {
        node.textContent = inspect(list, ui.look, ctx);
        return;
      }
      if (!current.length) {
        node.textContent = state.mode === 'sandbox' ? 'The sandbox meadow is full.' : (state.daily.placedOn === today ? 'Come back tomorrow, or keep building in Sandbox.' : 'The daily meadow is full.');
        return;
      }
      if (!ui.picked) {
        node.textContent = 'Pick a tile. ' + (state.mode === 'daily' && !list.some(Boolean) ? 'A house is a steady first roof.' : '');
        return;
      }
      if (ui.ghost < 0 || list[ui.ghost]) {
        node.textContent = BLURB[ui.picked];
        return;
      }
      var view = preview(list, ui.ghost, ui.picked, ctx);
      node.textContent = view.text + ' Tap the lot again, or Place this tile.';
    }

    function paintMiles() {
      var list = $('townMiles');
      var owned = board().milestones;
      list.textContent = '';
      for (var i = 0; i < MILESTONES.length; i++) {
        var item = MILESTONES[i];
        var li = document.createElement('li');
        var done = owned.indexOf(item.id) >= 0;
        if (done) li.className = 'is-done';
        var mark = document.createElement('span');
        mark.className = 'mark';
        mark.textContent = done ? 'Done' : 'Yet';
        var name = document.createElement('span');
        name.textContent = item.name;
        li.appendChild(mark);
        li.appendChild(name);
        list.appendChild(li);
      }
    }

    function paintSandboxTools() {
      var tools = $('sandboxTools');
      var on = state.mode === 'sandbox';
      tools.hidden = !on;
      $('clearAsk').hidden = !ui.confirmClear;
      $('clearGo').hidden = ui.confirmClear;
    }

    function chooseType(type) {
      ui.picked = type;
      ui.look = -1;
      ui.confirmClear = false;
      render();
      setNote($('townPreview').textContent);
    }
    function chooseLot(i) {
      var list = cells();
      ui.focus = i;
      if (list[i]) {
        ui.ghost = -1;
        ui.look = i;
        render();
        setNote($('townPreview').textContent);
        return;
      }
      ui.look = -1;
      var current = hand();
      if (!ui.picked || current.indexOf(ui.picked) < 0) {
        ui.ghost = -1;
        render();
        setNote('Pick a tile from the hand first.');
        return;
      }
      if (ui.ghost === i) {
        commit(i);
        return;
      }
      ui.ghost = i;
      render();
      setNote($('townPreview').textContent);
    }
    function commit(i) {
      var list = cells();
      var current = hand();
      if (!ui.picked || current.indexOf(ui.picked) < 0 || list[i]) return;
      var ctx = ctxFor(state.mode);
      var before = scoreTown(list, ctx);
      var freshBefore = before.earned.slice();
      list[i] = { type: ui.picked, placed: today, turn: ctx.turn || 0 };
      if (state.mode === 'sandbox') {
        state.sandbox.turn += 1;
        var grown = ripened(list, state.sandbox.turn);
        state.sandbox.hand = emptyLots(list) ? deal(hashStr('sandbox|' + state.sandbox.salt + '|' + state.sandbox.turn), false) : [];
        var after = scoreTown(list, ctxFor('sandbox'));
        var news = newly(freshBefore, after.earned);
        state.sandbox.milestones = after.earned.slice();
        var msg = 'Placed a ' + NAME[ui.picked].toLowerCase() + '. Town score ' + after.score + '.';
        if (after.pop > after.food) msg += ' Harvest covers ' + after.food + ' of ' + after.pop + ' people.';
        if (grown) msg += ' ' + grown;
        if (news.length) msg += ' Milestone: ' + news.map(milestoneName).join(', ') + '.';
      } else {
        state.daily.placedOn = today;
        state.daily.lastPick = ui.picked;
        var afterDaily = scoreTown(list, ctxFor('daily'));
        var newsDaily = newly(freshBefore, afterDaily.earned);
        state.daily.milestones = afterDaily.earned.slice();
        msg = 'Placed a ' + NAME[ui.picked].toLowerCase() + '. Town score ' + afterDaily.score + '. Come back tomorrow for the next tile.';
        if (newsDaily.length) msg += ' Milestone: ' + newsDaily.map(milestoneName).join(', ') + '.';
        if (!ui.cardOn) remember();
      }
      ui.picked = '';
      ui.ghost = -1;
      ui.look = -1;
      render();
      settlePlaced(i);
      setNote(msg);
    }
    function motionQuiet() {
      if (state.still) return true;
      try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return !!reduced; }
    }
    function dropSettleMarks(grid) {
      if (!grid) return;
      var lots = grid.querySelectorAll('.lot.is-settle, .lot.is-pulse');
      for (var m = 0; m < lots.length; m++) {
        lots[m].classList.remove('is-settle');
        lots[m].classList.remove('is-pulse');
      }
    }
    var settleWait = 0;
    function settlePlaced(i) {
      var grid = $('townGrid');
      if (!grid || motionQuiet()) return;
      if (settleWait) {
        clearTimeout(settleWait);
        settleWait = 0;
        grid.removeEventListener('animationend', onSettleEnd);
        dropSettleMarks(grid);
      }
      var placed = grid.querySelector('[data-i="' + i + '"]');
      if (placed) placed.classList.add('is-settle');
      var list = cells();
      var x = i % N;
      var y = (i / N) | 0;
      var west = x > 0 ? i - 1 : -1;
      var east = x < N - 1 ? i + 1 : -1;
      var north = y > 0 ? i - N : -1;
      var south = y < N - 1 ? i + N : -1;
      if (west >= 0 && list[west]) {
        var westEl = grid.querySelector('[data-i="' + west + '"]');
        if (westEl) westEl.classList.add('is-pulse');
      }
      if (east >= 0 && list[east]) {
        var eastEl = grid.querySelector('[data-i="' + east + '"]');
        if (eastEl) eastEl.classList.add('is-pulse');
      }
      if (north >= 0 && list[north]) {
        var northEl = grid.querySelector('[data-i="' + north + '"]');
        if (northEl) northEl.classList.add('is-pulse');
      }
      if (south >= 0 && list[south]) {
        var southEl = grid.querySelector('[data-i="' + south + '"]');
        if (southEl) southEl.classList.add('is-pulse');
      }
      grid.addEventListener('animationend', onSettleEnd);
      settleWait = setTimeout(function () {
        settleWait = 0;
        grid.removeEventListener('animationend', onSettleEnd);
        dropSettleMarks(grid);
      }, 320);
    }
    function onSettleEnd(ev) {
      var name = ev.animationName;
      if (name !== 'town-settle' && name !== 'town-pulse') return;
      var lot = ev.target;
      if (lot && lot.closest) lot = lot.closest('.lot');
      if (!lot || !lot.classList) return;
      if (name === 'town-settle') lot.classList.remove('is-settle');
      else lot.classList.remove('is-pulse');
    }
    function ripened(list, turn) {
      var farms = 0;
      var parks = 0;
      for (var i = 0; i < list.length; i++) {
        var cell = list[i];
        if (!cell) continue;
        var season = clamp(turn - (cell.turn || 0) - 1, 0, 3);
        var prev = clamp((turn - 1) - (cell.turn || 0) - 1, 0, 3);
        if (season > prev && cell.type === 'farm') farms += 1;
        if (season > prev && cell.type === 'park') parks += 1;
      }
      if (farms && parks) return 'Older farms and parks put on a little growth.';
      if (farms) return farms === 1 ? 'A farm ripened.' : 'Farms ripened.';
      if (parks) return parks === 1 ? 'A park filled in a little more.' : 'Parks filled in a little more.';
      return '';
    }
    function newly(before, after) {
      var out = [];
      for (var i = 0; i < after.length; i++) if (before.indexOf(after[i]) < 0) out.push(after[i]);
      return out;
    }

    $('modeDaily').addEventListener('click', function () {
      state.mode = 'daily';
      ui.picked = '';
      ui.ghost = -1;
      ui.confirmClear = false;
      render();
    });
    $('modeSandbox').addEventListener('click', function () {
      state.mode = 'sandbox';
      ui.picked = '';
      ui.ghost = -1;
      ui.confirmClear = false;
      if (!state.sandbox.hand.length) state.sandbox.hand = deal(hashStr('sandbox|' + state.sandbox.salt + '|' + state.sandbox.turn), !state.sandbox.cells.some(Boolean));
      render();
    });
    $('townHand').addEventListener('click', function (event) {
      var btn = event.target.closest('button');
      if (!btn) return;
      chooseType(btn.getAttribute('data-type'));
    });
    $('townGrid').addEventListener('click', function (event) {
      var btn = event.target.closest('button');
      if (!btn) return;
      chooseLot(+btn.getAttribute('data-i'));
    });
    $('townGrid').addEventListener('keydown', function (event) {
      var btn = event.target.closest('button');
      if (!btn) return;
      var i = +btn.getAttribute('data-i');
      var x = i % N;
      var y = (i / N) | 0;
      var next = null;
      if (event.key === 'ArrowLeft' && x > 0) next = i - 1;
      else if (event.key === 'ArrowRight' && x < N - 1) next = i + 1;
      else if (event.key === 'ArrowUp' && y > 0) next = i - N;
      else if (event.key === 'ArrowDown' && y < N - 1) next = i + N;
      else return;
      event.preventDefault();
      ui.focus = next;
      var grid = $('townGrid');
      var buttons = grid.querySelectorAll('button');
      for (var b = 0; b < buttons.length; b++) buttons[b].tabIndex = -1;
      var target = grid.querySelector('[data-i="' + next + '"]');
      if (target) {
        target.tabIndex = 0;
        target.focus();
      }
    });
    $('placeBtn').addEventListener('click', function () {
      if (ui.ghost >= 0) commit(ui.ghost);
    });
    $('cardDismiss').addEventListener('click', function () {
      ui.cardOn = false;
      remember();
      render();
    });
    $('clearGo').addEventListener('click', function () {
      ui.confirmClear = true;
      render();
    });
    $('clearYes').addEventListener('click', function () {
      state.sandbox = freshSandbox();
      state.sandbox.hand = deal(hashStr('sandbox|' + state.sandbox.salt + '|0'), true);
      ui.confirmClear = false;
      ui.picked = '';
      ui.ghost = -1;
      setNote('A new meadow. The first hand includes a house.');
      render();
    });
    $('clearNo').addEventListener('click', function () {
      ui.confirmClear = false;
      render();
    });
    var motionBtn = $('motionBtn');
    if (motionBtn) {
      motionBtn.addEventListener('click', function () {
        state.still = !state.still;
        document.body.classList.toggle('is-still', state.still);
        setNote(state.still ? 'Town motion paused.' : 'Town motion playing.');
        render();
      });
    }

    render();
    if (ui.cardOn) {
      var live = $('townLive');
      var lines = buildCard();
      if (live && lines) live.textContent = 'Welcome back. ' + lines[0];
    }
  }

  return {
    boot: boot,
    scoreTown: scoreTown,
    deal: deal,
    dailyHand: dailyHand,
    preview: preview,
    blankCells: blankCells,
    daysBetween: daysBetween,
    hashStr: hashStr,
    LOTS: LOTS,
    N: N,
    TYPES: TYPES,
    MILESTONES: MILESTONES
  };
});
