(function () {
  'use strict';

/* Firebase loads later (firebase-boot.js). Run fn once it is ready, without starting the load early.
   Pages that still load Firebase directly run fn immediately. */
function whenFirebaseReady(fn) {
  if (typeof window.mondoLoadFirebase !== 'function') { fn(); return; }
  var start = function () { window.mondoLoadFirebase().then(function () { fn(); }, function () {}); };
  if (window.__mondoFirebaseReady) start();
  else document.addEventListener('mondo-firebase', start, { once: true });
}
function firebaseStillPending() {
  return typeof window.mondoLoadFirebase === 'function' && !window.__mondoFirebaseReady && !window.__mondoFirebaseFailed;
}

  var KEY = 'mondosupreme.stocks.v1';
  var TICKER = /^[A-Z]{1,5}(?:-[A-Z])?$/;
  var rows = [];
  var fetchedAt = '';
  var snapshotStale = false;
  var snapshotStaleReason = '';
  var universeCount = 0;
  var pricedCount = 0;
  var watch = {};
  var selected = '';
  var uid = '';
  var member = false;
  var pendingPrice = Object.create(null);
  var removedPins = Object.create(null);
  var PAGE = 25;
  var LIST_CAP = 5;
  var WATCH_CAP = 100;
  var watchShown = PAGE;
  var researchShown = PAGE;
  var thinShown = PAGE;
  var thinRows = [];
  var thinUniverse = 0;
  var thinTracked = false;
  var trackHistory = { picks: [] };
  var market = null;
  var PROMOTED_DOLLAR = 20000000;
  var MIN_CUSHION = 5;
  var MAX_PULLBACK = -15;
  var SHOCK_PCT = -9;
  var SHOCK_LOOKBACK = 8;
  var MIN_SWING = 36;
  var MIN_CLOSED = 20;
  var ACCOUNT_KEY = 'mondosupreme.stocks.account';
  var pendingSwot = '';

  document.getElementById('yr').textContent = String(new Date().getFullYear());

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function readWatch() {
    try {
      var parsed = JSON.parse(localStorage.getItem(KEY) || '{}');
      return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
    } catch (e) {
      return {};
    }
  }

  function writeWatch() {
    var clean = {};
    Object.keys(watch).sort().forEach(function (symbol) {
      var pin = watch[symbol];
      if (!TICKER.test(symbol) || !pin) return;
      clean[symbol] = {
        note: String(pin.note || '').replace(/[\r\n]/g, ' ').slice(0, 140),
        target: typeof pin.target === 'number' && pin.target > 0 ? pin.target : null,
        updatedAt: pin.updatedAt || Date.now(),
        addedAt: typeof pin.addedAt === 'string' ? pin.addedAt : '',
        addedPrice: loggedPrice(pin.addedPrice)
      };
    });
    watch = clean;
    try { localStorage.setItem(KEY, JSON.stringify(clean)); } catch (e) { /* private mode */ }
  }

  function money(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    return '$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function loggedPrice(value) {
    return typeof value === 'number' && isFinite(value) && value > 0 && value < 1000000
      ? Math.round(value * 100) / 100
      : null;
  }

  function priceNow(symbol) {
    var row = bySymbol(symbol);
    return loggedPrice(row && row.price);
  }

  function addedDateLabel(iso) {
    var time = Date.parse(iso || '');
    if (!Number.isFinite(time)) return '—';
    return new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    }).format(new Date(time));
  }

  function deltaText(value, suffix) {
    var abs = suffix ? Math.abs(value).toFixed(1) + suffix : money(Math.abs(value));
    if (value > 0) return '+' + abs;
    if (value < 0) return '−' + abs;
    return abs;
  }

  function signed(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    var text = (value > 0 ? '+' : '') + value.toFixed(1) + '%';
    return text;
  }

  function localTime(iso) {
    var time = Date.parse(iso);
    if (!Number.isFinite(time)) return 'an unknown time';
    return new Date(time).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }

  function isAdminNow() {
  return !!(window.MONDO_MEMBER && window.MONDO_MEMBER.isOwner && window.MONDO_MEMBER.isOwner());
}

  function bootFirebase() {
    if (!window.firebase || !window.MONDO_BOARD_CONFIG) return false;
    try {
      if (!firebase.apps.length) firebase.initializeApp(window.MONDO_BOARD_CONFIG);
    } catch (e) { return false; }
    return !!(firebase.apps && firebase.apps.length && firebase.database);
  }

  function bySymbol(symbol) {
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].symbol === symbol) return rows[i];
    }
    return null;
  }

  function shockFromSeries(row) {
    if (!row) return false;
    if (row.shock) return true;
    if ((row.flags || []).indexOf('Falling knife') !== -1) return true;
    if (typeof row.dayChange === 'number' && row.dayChange <= SHOCK_PCT) return true;
    var closes = row.series && row.series.c;
    if (!closes || closes.length < 2) return false;
    var start = Math.max(1, closes.length - SHOCK_LOOKBACK);
    for (var i = start; i < closes.length; i++) {
      if (!(closes[i - 1] > 0)) continue;
      if ((closes[i] / closes[i - 1] - 1) * 100 <= SHOCK_PCT) return true;
    }
    return false;
  }
  function displayActionable(row) {
    if (!row || row.swingEligible !== true) return false;
    if (typeof row.swingScore !== 'number' || row.swingScore < MIN_SWING) return false;
    if (row.above200 !== true || row.sma200Rising === false) return false;
    if (typeof row.vsSma200 !== 'number' || row.vsSma200 < MIN_CUSHION) return false;
    if (typeof row.drop21 === 'number' && row.drop21 <= MAX_PULLBACK) return false;
    if (typeof row.avgDollarVolume !== 'number' || row.avgDollarVolume < PROMOTED_DOLLAR) return false;
    if (earningsSoon(row) || shockFromSeries(row) || row.planStyle === 'none') return false;
    if (typeof row.rewardRisk !== 'number' || row.rewardRisk < 2) return false;
    var signals = confirmingSignals(row);
    return signals.indexOf('Volume reversal') !== -1 && signals.length >= 2;
  }
  function bySwingScore(a, b) {
    var score = (b.swingScore || 0) - (a.swingScore || 0);
    if (score) return score;
    return a.symbol.localeCompare(b.symbol);
  }
  function actionableRows() {
    return rows.filter(displayActionable).sort(bySwingScore);
  }
  function visibleRows() {
    var list = actionableRows().slice(0, LIST_CAP);
    if (document.getElementById('sort').value === 'ticker') {
      list.sort(function (a, b) { return a.symbol.localeCompare(b.symbol); });
    }
    return list;
  }

  function sma200Known(row) {
    return typeof row.vsSma200 === 'number';
  }
  function visibleFlags(row) {
    var flags = row.flags || [];
    if (sma200Known(row)) return flags;
    return flags.filter(function (flag) {
      return flag !== 'Below the 200-day' && flag !== 'Downtrend';
    });
  }
  function visibleChipText(row, text) {
    if (!text || sma200Known(row)) return text;
    return String(text)
      .replace(/\s*·\s*(above|below) 200-day/g, '')
      .replace(/(above|below) 200-day\s*·\s*/g, '')
      .replace(/\s*·\s*Below the 200-day/g, '')
      .replace(/Below the 200-day\s*·\s*/g, '')
      .replace(/\s*·\s*Downtrend/g, '')
      .replace(/Downtrend\s*·\s*/g, '')
      .replace(/^(above|below) 200-day$/, '')
      .replace(/^Below the 200-day$/, '')
      .replace(/^Downtrend$/, '');
  }
  function visibleWhy(row) {
    var text = row.why || why(row);
    if (!text || sma200Known(row)) return text;
    return String(text)
      .replace(/ and [0-9.]+% (under|above) the 200-day average/g, '')
      .replace(/Price is [0-9.]+% (under|above) the 200-day average\.\s*/g, '')
      .replace(/ Still above the 200-day average\./g, '')
      .replace(/ Under the 200-day average\./g, '')
      .replace(/Caution: Below the 200-day; /g, 'Caution: ')
      .replace(/ Caution: Below the 200-day\./g, '')
      .replace(/Caution: Downtrend; /g, 'Caution: ')
      .replace(/; Downtrend\./g, '.')
      .replace(/ Caution: Downtrend\./g, '');
  }
  function badges(row) {
    var box = el('span', null, 'badge-row');
    visibleFlags(row).slice(0, 2).forEach(function (flag) {
      box.appendChild(el('span', flag, 'qbadge is-caution'));
    });
    return box.childNodes.length ? box : null;
  }

  function numCell(value, digits, suffix, color) {
    var text = value == null || !isFinite(value) ? '—' : value.toFixed(digits) + (suffix || '');
    var node = el('td', text);
    if (color && typeof value === 'number' && value < 0) { node.className = 'num-down'; node.textContent = '▼ ' + text; }
    else if (color && typeof value === 'number' && value > 0) { node.className = 'num-up'; node.textContent = '▲ ' + text; }
    return node;
  }

  function rowScore(row) {
    var value = typeof row.swingScore === 'number' ? row.swingScore : row.score;
    return value == null || !isFinite(value) ? '—' : String(value);
  }
  function dayText(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    var magnitude = Math.abs(value).toFixed(1).replace(/\.0$/, '') + '%';
    if (value > 0) return '+' + magnitude;
    if (value < 0) return '−' + magnitude;
    return magnitude;
  }
  function changeCell(value) {
    var node = el('td', dayText(value), 'num');
    if (typeof value === 'number' && value < 0) node.classList.add('num-down');
    else if (typeof value === 'number' && value > 0) node.classList.add('num-up');
    return node;
  }
  function renderTable() {
    var body = document.getElementById('rows');
    var list = visibleRows();
    var shown = list;
    var frag = document.createDocumentFragment();
    shown.forEach(function (row) {
      var tr = document.createElement('tr');
      tr.className = row.symbol === selected ? 'is-open' : '';
      tr.tabIndex = 0;
      var cell = document.createElement('td');
      cell.className = 'quote-ticker';
      var saved = !!watch[row.symbol];
      var pinBtn = el('button', saved ? 'Saved' : 'Watch', 'watch-btn' + (saved ? ' is-on' : ''));
      pinBtn.type = 'button';
      pinBtn.setAttribute('aria-pressed', saved ? 'true' : 'false');
      pinBtn.setAttribute('aria-label', saved ? row.symbol + ' saved' : 'Watch ' + row.symbol);
      pinBtn.addEventListener('click', function (event) {
        event.preventDefault();
        event.stopPropagation();
        if (watch[row.symbol]) {
          removePin(row.symbol);
          watchToast('Removed from watchlist');
        } else if (savePin(row.symbol, '', null)) {
          watchToast('Added to watchlist');
          renderTable();
        } else {
          watchToast(document.getElementById('addStatus').textContent || 'Could not add that ticker.');
        }
      });
      var line = document.createElement('div');
      line.className = 'ticker-cell';
      line.appendChild(pinBtn);
      line.appendChild(el('span', row.symbol, 'tick'));
      cell.appendChild(line);
      tr.appendChild(cell);
      tr.appendChild(el('td', row.price == null ? '—' : money(row.price), 'num'));
      tr.appendChild(el('td', typeof row.rsi === 'number' ? row.rsi.toFixed(1) : '—', 'num'));
      tr.appendChild(changeCell(row.bbDistancePct));
      tr.appendChild(changeCell(row.vsSma200));
      tr.appendChild(changeCell(row.drop5));
      tr.appendChild(changeCell(row.drop21));
      tr.appendChild(el('td', typeof row.range52 === 'number' ? row.range52.toFixed(1) + '%' : '—', 'num'));
      tr.appendChild(el('td', rowScore(row), 'num'));
      if (window.MONDO_SWOT) {
        var swotSlot = document.createElement('div');
        swotSlot.className = 'swot-slot';
        cell.appendChild(swotSlot);
        window.MONDO_SWOT.mount(swotSlot, row.symbol, { stateKey: 'setup:' + row.symbol });
      }
      tr.addEventListener('click', function (event) {
        if (event.target.closest('.watch-btn') || event.target.closest('.swot-block')) return;
        openDetail(row.symbol);
      });
      tr.addEventListener('keydown', function (event) {
        if (event.target.closest('.watch-btn') || event.target.closest('.swot-block')) return;
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          openDetail(row.symbol);
        }
      });
      frag.appendChild(tr);
    });
    body.replaceChildren(frag);
    var empty = document.getElementById('empty');
    if (!rows.length) {
      empty.hidden = false;
      empty.textContent = 'No stocks in this snapshot.';
    } else if (!list.length) {
      empty.hidden = false;
      empty.textContent = 'No name passes the swing rules on this pass. The research list below is not a set of swing candidates.';
    } else {
      empty.hidden = true;
    }
    document.getElementById('count').textContent = list.length
      ? 'Swing screen: ' + list.length + '.'
      : '';
    var tools = document.querySelector('.quote-tools');
    if (tools) tools.hidden = list.length === 0;
    paintTradeAlerts();
    renderResearch();
    paintDesk();
  }

  function fillWhy(row) {
    var box = document.getElementById('detailWhy');
    box.replaceChildren();
    if (row.chips) {
      var chips = el('div', null, 'why-chips');
      [['Value', row.chips.value], ['Setup', visibleChipText(row, row.chips.setup)], ['Risk', visibleChipText(row, row.chips.risk)]].forEach(function (pair) {
        if (!pair[1]) return;
        var chip = el('span', null, 'why-chip');
        chip.appendChild(el('b', pair[0]));
        chip.appendChild(document.createTextNode(pair[1]));
        chips.appendChild(chip);
      });
      if (chips.childNodes.length) box.appendChild(chips);
    }
    var marks = badges(row);
    if (marks) box.appendChild(marks);
    var notes = ruleNotes(row);
    if (notes.length) {
      var flags = el('div', null, 'why-flags');
      notes.forEach(function (note) {
        if (!note.href) {
          flags.appendChild(el('span', note.text, 'qbadge is-caution'));
          return;
        }
        var link = document.createElement('a');
        link.className = 'qbadge is-caution rule-chip';
        link.href = note.href;
        link.textContent = note.text;
        flags.appendChild(link);
      });
      box.appendChild(flags);
    }
    box.appendChild(el('p', visibleWhy(row), 'why-note'));
  }

  function ruleNotes(row) {
    var notes = [];
    var flags = visibleFlags(row);
    if (typeof row.vsSma200 === 'number' && (row.above200 === false || flags.indexOf('Below the 200-day') !== -1)) {
      notes.push({ href: '#rule-1', text: 'Below the 200-day · Rule 1' });
    }
    if (row.shock || flags.indexOf('Falling knife') !== -1) {
      notes.push({ href: '#rule-1', text: 'Shock bar · not a pullback' });
    }
    if (flags.indexOf('Earnings within 7 days') !== -1) {
      notes.push({ href: '#rule-3', text: 'Earnings within 7 days · Rule 3' });
    }
    if (typeof row.rewardRisk === 'number' && row.rewardRisk < 2) {
      notes.push({ href: '#rule-5', text: 'Reward:risk under 2:1 · Rule 5' });
    }
    flags.forEach(function (flag) {
      if (flag === 'Below the 200-day' || flag === 'Earnings within 7 days' || flag === 'Falling knife') return;
      notes.push({ href: '', text: flag });
    });
    return notes;
  }

  var SWING_CONTEXT = { 'Near 52w low': 1, 'Pullback from high': 1, 'Uptrend pullback': 1 };
  function confirmingSignals(row) {
    return (row.swingSignals || []).filter(function (label) { return !SWING_CONTEXT[label]; });
  }
  function fundamentalsKnown(row) {
    var value = row.chips && row.chips.value;
    if (!value) return false;
    return value.indexOf('missing') === -1 && value.indexOf('Fundamentals sheet') === -1;
  }
  function earningsSoon(row) {
    return (row.flags || []).indexOf('Earnings within 7 days') !== -1;
  }
  function closeDefinedZone(row) {
    if (!row || row.planStyle === 'limit' || row.planStyle === 'confirm') return false;
    return typeof row.price === 'number' && typeof row.entryHigh === 'number' && Math.abs(row.entryHigh - row.price) < 0.02;
  }
  function planState(row) {
    if (!row) return '';
    if (row.planStyle === 'none' || row.shock) return 'No plan after a shock bar';
    if (closeDefinedZone(row)) return 'Wait for a planned entry';
    var price = row.price;
    var low = row.entryLow;
    var high = row.entryHigh;
    var stop = row.stop;
    var target = row.target;
    if (typeof price !== 'number' || typeof low !== 'number' || typeof high !== 'number') return '';
    if (row.planStyle === 'confirm') {
      if (typeof stop === 'number' && price < stop) return 'Stop hit';
      if (typeof target === 'number' && price >= target) return 'Target hit';
      if (price + 0.0001 < high) return 'Wait for confirmation';
      return 'Confirmation price traded';
    }
    if (typeof stop === 'number' && price < stop) return 'Stop hit';
    if (typeof target === 'number' && price >= target) return 'Target hit';
    if (price > high) return 'Above the entry zone';
    if (price + 0.0001 < low) return 'Below the entry zone';
    return 'Inside the entry zone';
  }
  function tradeFlag(row) {
    var state = planState(row);
    if (state === 'Inside the entry zone') return { kind: 'buy', label: 'Entry zone' };
    if (state === 'Confirmation price traded') return { kind: 'buy', label: 'Confirmation' };
    if (state === 'Stop hit') return { kind: 'stop', label: 'Stop hit' };
    if (state === 'Target hit') return { kind: 'target', label: 'Target hit' };
    return null;
  }
  function flaggedNames() {
    var top = {};
    actionableRows().slice(0, LIST_CAP).forEach(function (row) { top[row.symbol] = true; });
    var names = [];
    rows.forEach(function (row) {
      if (!top[row.symbol] && !watch[row.symbol]) return;
      var flag = tradeFlag(row);
      if (!flag) return;
      names.push({ symbol: row.symbol, flag: flag, top: !!top[row.symbol] });
    });
    Object.keys(watch).forEach(function (symbol) {
      if (names.some(function (item) { return item.symbol === symbol; })) return;
      var row = bySymbol(symbol);
      if (!row) return;
      var flag = tradeFlag(row);
      if (flag) names.push({ symbol: symbol, flag: flag, top: false });
    });
    return names;
  }
  function paintTradeAlerts() {
    var box = document.getElementById('tradeAlerts');
    if (!box) return;
    var names = flaggedNames();
    if (!names.length) {
      box.hidden = true;
      box.textContent = '';
      return;
    }
    var groups = {};
    names.forEach(function (item) {
      var key = item.flag.label;
      if (!groups[key]) groups[key] = [];
      groups[key].push(item.symbol);
    });
    var bits = Object.keys(groups).map(function (key) { return key + ': ' + groups[key].join(', '); });
    box.hidden = false;
    box.textContent = bits.join(' · ');
  }
  function verdict(row) {
    if (row.pinnedOnly) return 'This ticker is on your watchlist and was not in the latest scan.';
    var lead;
    if (displayActionable(row)) lead = 'On the swing screen. Not financial advice.';
    else if (row.shock || shockFromSeries(row)) lead = 'Shock bar, not a pullback.';
    else lead = 'Research list only. Not a swing setup.';
    var bits = [];
    if (row.above200 === true && typeof row.vsSma200 === 'number') bits.push(Math.abs(row.vsSma200).toFixed(1).replace(/\.0$/, '') + '% above the 200-day');
    else if (row.above200 === false && typeof row.vsSma200 === 'number') bits.push(Math.abs(row.vsSma200).toFixed(1).replace(/\.0$/, '') + '% under the 200-day');
    var signals = confirmingSignals(row);
    if (signals.length) bits.push(signals.slice(0, 3).join(', '));
    if (earningsSoon(row)) bits.push('earnings inside 7 days');
    var sentence = lead;
    if (bits.length) sentence += ' ' + bits.join('; ') + '.';
    if (typeof row.rewardRisk === 'number') {
      var ratio = row.rewardRisk.toFixed(1).replace(/\.0$/, '');
      sentence += ' Reward to risk is ' + ratio + ':1' + (row.rewardRisk < 2 ? ', under 2:1' : '') + '.';
    }
    return sentence;
  }
  function factRow(state, label, detail) {
    var li = el('li', null, 'fact-row');
    var mark = state === true ? 'Pass' : state === false ? 'Fail' : '—';
    var klass = state === true ? 'is-pass' : state === false ? 'is-fail' : 'is-na';
    li.appendChild(el('span', mark, 'fact-mark ' + klass));
    var text = el('span', null, 'fact-text');
    text.appendChild(el('b', label));
    if (detail) text.appendChild(document.createTextNode(' ' + detail));
    li.appendChild(text);
    return li;
  }
  function factBlock(title, rows) {
    var block = el('section', null, 'stat-block');
    block.appendChild(el('h3', title));
    var list = el('ul', null, 'fact-list');
    rows.forEach(function (row) { if (row) list.appendChild(row); });
    block.appendChild(list);
    return block;
  }
  function paintPlan(row) {
    var box = document.getElementById('detailPlan');
    box.replaceChildren();
    var state = planState(row);
    var low = row.entryLow;
    var high = row.entryHigh;
    var stop = row.stop;
    var target = row.target;
    var price = row.price;
    if (row.swingEligible !== true) {
      box.replaceChildren();
      var sizeBox = document.getElementById('sizeHelper');
      var sizeOut = document.getElementById('sizeOut');
      if (sizeBox) sizeBox.hidden = true;
      if (sizeOut) sizeOut.textContent = '';
      return;
    }
    if (!state || state === 'No plan after a shock bar' || typeof stop !== 'number' || typeof target !== 'number' || typeof low !== 'number' || typeof high !== 'number') {
      box.appendChild(el('p', row.planNote || 'No entry, stop, and target for this ticker.', 'plan-missing'));
      paintSize(row);
      return;
    }
    var banner = el('p', state, 'plan-state');
    if (state === 'Inside the entry zone' || state === 'Confirmation price traded') banner.classList.add('is-in');
    else if (state === 'Stop hit') banner.classList.add('is-stop');
    else if (state === 'Target hit') banner.classList.add('is-target');
    else banner.classList.add('is-wait');
    box.appendChild(banner);
    var spanMin = Math.min(stop, price, low);
    var spanMax = Math.max(target, price, high);
    var pad = (spanMax - spanMin) * 0.06 || 1;
    spanMin -= pad;
    spanMax += pad;
    function at(value) {
      return Math.max(0, Math.min(100, ((value - spanMin) / (spanMax - spanMin)) * 100));
    }
    var ladder = el('div', null, 'ladder');
    ladder.setAttribute('role', 'img');
    ladder.setAttribute('aria-label', 'Last ' + money(price) + ', ' + state.toLowerCase() + '. Entry ' + money(low) + ' to ' + money(high) + '. Stop ' + money(stop) + '. Target ' + money(target) + '.');
    var track = el('div', null, 'ladder-track');
    var zone = el('span', null, 'ladder-zone');
    var zoneLeft = at(Math.min(low, high));
    var zoneRight = at(Math.max(low, high));
    zone.style.left = zoneLeft + '%';
    zone.style.width = Math.max(1.5, zoneRight - zoneLeft) + '%';
    var stopMark = el('span', null, 'ladder-stop');
    stopMark.style.left = at(stop) + '%';
    var targetMark = el('span', null, 'ladder-target');
    targetMark.style.left = at(target) + '%';
    var now = el('span', null, 'ladder-now');
    now.style.left = at(price) + '%';
    track.append(zone, stopMark, targetMark, now);
    var labels = el('div', null, 'ladder-labels');
    labels.appendChild(el('span', 'Stop ' + money(stop), 'is-stop'));
    labels.appendChild(el('span', 'Now ' + money(price)));
    labels.appendChild(el('span', 'Target ' + money(target), 'is-target'));
    ladder.append(track, labels);
    box.appendChild(ladder);
    var grid = el('div', null, 'plan-grid');
    var buy = el('div', null, 'plan-tile plan-buy');
    var entryLabel = row.planStyle === 'confirm' ? 'Confirmation' : (closeDefinedZone(row) ? 'Signal close' : 'Entry zone');
    buy.appendChild(el('span', entryLabel, 'plan-k'));
    buy.appendChild(el('strong', money(low) + (low === high ? '' : '–' + money(high)), 'plan-v'));
    var stopTile = el('div', null, 'plan-tile plan-stop');
    stopTile.appendChild(el('span', 'Stop', 'plan-k'));
    stopTile.appendChild(el('strong', money(stop), 'plan-v'));
    stopTile.appendChild(el('span', 'Sell if it breaks', 'plan-hint'));
    var goal = el('div', null, 'plan-tile plan-target');
    goal.appendChild(el('span', 'Target', 'plan-k'));
    var goalText = money(target);
    if (row.targetLabel) goalText += ' · ' + row.targetLabel;
    if (typeof row.target2 === 'number' && row.target2 > target) goalText += ' · next ' + money(row.target2);
    goal.appendChild(el('strong', goalText, 'plan-v'));
    var reward = el('div', null, 'plan-tile plan-rr' + (typeof row.rewardRisk === 'number' && row.rewardRisk < 2 ? ' is-fail' : ''));
    reward.appendChild(el('span', 'Reward:risk', 'plan-k'));
    reward.appendChild(el('strong', typeof row.rewardRisk === 'number' ? row.rewardRisk.toFixed(1).replace(/\.0$/, '') + ':1' : '—', 'plan-v'));
    grid.append(buy, stopTile, goal, reward);
    box.appendChild(grid);
    paintSize(row);
  }
  function readAccount() {
    var raw = '';
    try { raw = localStorage.getItem(ACCOUNT_KEY) || ''; } catch (e) { raw = ''; }
    var value = Number(String(raw).replace(/[$,\s]/g, ''));
    return value > 0 && value < 1e12 ? value : null;
  }
  function paintSize(row) {
    var box = document.getElementById('sizeHelper');
    var out = document.getElementById('sizeOut');
    if (!box || !out) return;
    var entry = row && typeof row.entryHigh === 'number' ? row.entryHigh : null;
    var stop = row && typeof row.stop === 'number' ? row.stop : null;
    var planned = row && row.swingEligible === true && row.planStyle !== 'none' && !row.shock && !closeDefinedZone(row) && entry != null && stop != null && entry > stop;
    box.hidden = !planned;
    if (!planned) {
      out.textContent = '';
      return;
    }
    var account = readAccount();
    var distance = entry - stop;
    if (!(account > 0)) {
      out.textContent = 'Enter paper equity to sketch the share count.';
      return;
    }
    var sizer = window.PAPER_LEDGER && window.PAPER_LEDGER.sizePaperOrder;
    if (!sizer) {
      out.textContent = 'The paper sizing sketch is not available.';
      return;
    }
    var low = sizer({ equity: account, cash: account, entry: entry, stop: stop, strength: 0 });
    var high = sizer({ equity: account, cash: account, entry: entry, stop: stop, strength: 1 });
    if (!low.shares && !high.shares) {
      out.textContent = (low.reason || 'No shares.') + ' Cash only. No margin.';
      return;
    }
    if (low.shares === high.shares && low.riskTargetPct === high.riskTargetPct) {
      out.textContent = low.shares + ' shares at ' + low.riskTargetPct + '% of equity ('
        + money(low.riskUsd) + ' at risk, ' + low.bookPct + '% of the book). '
        + 'Sized by the stop distance and capped by available cash. Cash only. A sketch, not a recommendation.';
      return;
    }
    out.textContent = low.shares + ' shares at the ' + low.riskTargetPct + '% minimum ('
      + money(low.riskUsd) + ' at risk, ' + low.bookPct + '% of the book). '
      + high.shares + ' shares at the ' + high.riskTargetPct + '% maximum for the strongest setup ('
      + money(high.riskUsd) + ' at risk, ' + high.bookPct + '% of the book). '
      + 'Sized by the stop distance and capped by cash.';
  }
  function paintFacts(row) {
    var box = document.getElementById('detailFacts');
    box.replaceChildren();
    if (row.pinnedOnly) return;
    var signals = confirmingSignals(row);
    var known = fundamentalsKnown(row);
    var rules = el('div', null, 'rule-strip');
    [
      ['Rule 1', typeof row.vsSma200 === 'number' ? row.above200 === true : null, 'Trend'],
      ['Rule 2', signals.length >= 2, 'Setup'],
      ['Rule 3', earningsSoon(row) ? false : (known ? true : null), 'Earnings'],
      ['Rule 5', typeof row.rewardRisk === 'number' ? row.rewardRisk >= 2 : null, '2:1']
    ].forEach(function (item) {
      var pill = el('span', item[0] + ' ' + (item[1] === true ? 'Pass' : item[1] === false ? 'Fail' : '—'), 'rule-pill ' + (item[1] === true ? 'is-pass' : item[1] === false ? 'is-fail' : 'is-na'));
      pill.title = item[2];
      rules.appendChild(pill);
    });
    box.appendChild(rules);
    var trend = [
      typeof row.vsSma200 === 'number' ? factRow(row.above200 === true, '200-day', row.above200 === true ? 'Above ' + pctSigned(row.vsSma200) : 'Below ' + pctSigned(row.vsSma200)) : null,
      typeof row.vsSma50 === 'number' ? factRow(row.above200 === true && row.vsSma50 < 0, '50-day', (row.vsSma50 < 0 ? 'Pullback ' : 'Above ') + pctSigned(row.vsSma50)) : null,
      typeof row.drop5 === 'number' ? factRow(null, '5-day', pctSigned(row.drop5)) : null,
      typeof row.drop21 === 'number' ? factRow(null, '1-month', pctSigned(row.drop21)) : null
    ];
    var momentum = [
      typeof row.rsi === 'number' ? factRow(row.rsi <= 40, 'RSI-14', row.rsi.toFixed(1)) : null,
      factRow(!!(row.uptick || row.hammer || signals.indexOf('RSI turning up') !== -1), 'Turn', row.uptick ? 'Last close turned up' : (row.hammer ? 'Hammer' : 'Last close did not turn up')),
      factRow(signals.length >= 2, 'Signals', signals.length ? signals.join(', ') : 'No confirming signal')
    ];
    var volumePass = signals.indexOf('Volume reversal') !== -1;
    var volume = [
      typeof row.volumeRatio === 'number' ? factRow(volumePass, 'Volume', row.volumeRatio.toFixed(1).replace(/\.0$/, '') + '× the prior 20 sessions') : factRow(null, 'Volume', 'Not in this snapshot')
    ];
    var earnState = earningsSoon(row) ? false : (known ? true : null);
    var earnDetail = earningsSoon(row) ? 'Inside 7 days' : (known ? 'Not inside 7 days' : 'Date not in this pass');
    var fundRows = [factRow(earnState, 'Earnings', earnDetail)];
    if (row.chips && row.chips.value) fundRows.push(factRow(null, 'Sheet', row.chips.value));
    visibleFlags(row).forEach(function (flag) {
      if (flag === 'Earnings within 7 days' || flag === 'Below the 200-day') return;
      fundRows.push(factRow(false, 'Flag', flag));
    });
    box.appendChild(factBlock('Trend', trend));
    box.appendChild(factBlock('Momentum', momentum));
    box.appendChild(factBlock('Volume', volume));
    box.appendChild(factBlock('Fundamentals', fundRows));
  }
  function pctSigned(value) {
    var magnitude = Math.abs(value).toFixed(1).replace(/\.0$/, '') + '%';
    if (value > 0) return '+' + magnitude;
    if (value < 0) return '−' + magnitude;
    return magnitude;
  }
  function why(row) {
    if (row.pinnedOnly) return 'This ticker is on your watchlist and was not in the latest scan.';
    var parts = ['RSI(14) at ' + row.rsi.toFixed(1)];
    if (row.bbDistancePct < 0) parts.push('trading ' + Math.abs(row.bbDistancePct).toFixed(1) + '% below the lower Bollinger Band');
    else parts.push('trading ' + row.bbDistancePct.toFixed(1) + '% above the lower Bollinger Band');
    if (row.uptick) parts.push('curling up' + (row.volumeRatio ? ' on ' + row.volumeRatio.toFixed(1) + 'x volume' : ''));
    else if (row.hammer) parts.push('printing a hammer off support' + (row.volumeRatio ? ' on ' + row.volumeRatio.toFixed(1) + 'x volume' : ''));
    else parts.push('last close did not turn up');
    var sentence = parts[0] + ', ' + parts[1] + ', ' + parts.slice(2).join(', ') + '.';
    if (row.above200) sentence += ' Still above the 200-day average.';
    else if (row.sma200) sentence += ' Under the 200-day average.';
    if (displayActionable(row)) sentence += ' Informational only, not financial advice.';
    else sentence += ' Research list only, not a swing setup.';
    return sentence;
  }

  function chartCssHeight() {
    var canvas = document.getElementById('chart');
    if (!canvas) return 256;
    var inline = canvas.style.height;
    canvas.style.height = '';
    var style = window.getComputedStyle(canvas);
    var fromCss = parseFloat(style.height);
    if (style.boxSizing === 'border-box') {
      fromCss -= (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0);
    }
    canvas.style.height = inline;
    if (fromCss >= 152 && fromCss <= 320) return Math.round(fromCss);
    return 256;
  }
  function chartBox(canvas) {
    var details = canvas.parentElement;
    var width = details && details.clientWidth ? details.clientWidth : 0;
    if (width < 80) {
      var card = canvas.closest('.quote-card');
      if (card && card.clientWidth) {
        var cardStyle = window.getComputedStyle(card);
        width = card.clientWidth - (parseFloat(cardStyle.paddingLeft) || 0) - (parseFloat(cardStyle.paddingRight) || 0);
      }
    }
    var style = window.getComputedStyle(canvas);
    var borderX = (parseFloat(style.borderLeftWidth) || 0) + (parseFloat(style.borderRightWidth) || 0);
    var borderY = (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0);
    return {
      width: Math.max(260, Math.round((width || 320) - borderX)),
      borderY: borderY,
      borderBox: style.boxSizing === 'border-box'
    };
  }
  function drawChart(row) {
    var canvas = document.getElementById('chart');
    var series = row.series;
    if (!series || !series.c || !series.c.length) {
      canvas.hidden = true;
      canvas.style.height = '';
      chartWidth = 0;
      return;
    }
    canvas.hidden = false;
    var box = chartBox(canvas);
    var width = box.width;
    chartWidth = width;
    var height = chartCssHeight();
    var cssHeight = box.borderBox ? height + box.borderY : height;
    canvas.style.height = cssHeight + 'px';
    var ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    var ctx = canvas.getContext('2d');
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.fillStyle = '#020802';
    ctx.fillRect(0, 0, width, height);
    var compact = height <= 210;
    var padL = compact ? 58 : 28;
    var padR = 8;
    var padTop = compact ? 16 : 28;
    var padBot = compact ? 12 : 28;
    var gap = compact ? 16 : 16;
    var priceH = Math.round((height - padTop - padBot - gap) * (compact ? 0.7 : 0.68));
    var rsiTop = padTop + priceH + gap;
    var rsiH = height - rsiTop - padBot;
    var closes = series.c;
    var lows = series.l.filter(function (n) { return typeof n === 'number'; }).concat(closes);
    var highs = series.u.filter(function (n) { return typeof n === 'number'; }).concat(closes);
    var min = Math.min.apply(null, lows);
    var max = Math.max.apply(null, highs);
    if (!(max > min)) { max = min + 1; }
    function xAt(index) {
      return padL + (index / Math.max(1, closes.length - 1)) * (width - padL - padR);
    }
    function yPrice(value) {
      return padTop + (1 - (value - min) / (max - min)) * priceH;
    }
    function line(values, color, mapY) {
      ctx.beginPath();
      var started = false;
      values.forEach(function (value, index) {
        if (typeof value !== 'number') { started = false; return; }
        var x = xAt(index);
        var y = mapY(value);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.4;
      ctx.stroke();
    }
    ctx.strokeStyle = '#0a3';
    ctx.strokeRect(padL, padTop, width - padL - padR, priceH);
    ctx.strokeRect(padL, rsiTop, width - padL - padR, rsiH);
    line(series.u, '#c90', yPrice);
    line(series.m, '#888', yPrice);
    line(series.l, '#c90', yPrice);
    line(closes, '#39ff14', yPrice);
    ctx.fillStyle = '#9f9';
    ctx.font = '11px "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace';
    ctx.fillText(money(max), 4, padTop + 10);
    ctx.fillText(money(min), 4, padTop + priceH);
    function yRsi(value) {
      return rsiTop + (1 - value / 100) * rsiH;
    }
    ctx.setLineDash([3, 3]);
    [30, 70].forEach(function (level) {
      ctx.beginPath();
      ctx.moveTo(padL, yRsi(level));
      ctx.lineTo(width - padR, yRsi(level));
      ctx.strokeStyle = level === 30 ? '#ff4444' : '#39ff14';
      ctx.stroke();
      ctx.fillStyle = '#fff';
      if (compact) {
        ctx.textAlign = 'right';
        ctx.fillText(String(level), width - padR, yRsi(level) - 2);
        ctx.textAlign = 'left';
      } else ctx.fillText(String(level), 4, yRsi(level) + 4);
    });
    ctx.setLineDash([]);
    line(series.r, '#7fdfff', yRsi);
    ctx.fillStyle = '#ffcc33';
    if (compact) {
      ctx.textAlign = 'right';
      ctx.fillText('RSI(14)', width - padR, Math.max(12, rsiTop - 4));
      ctx.textAlign = 'left';
    } else ctx.fillText('RSI(14)', padL, rsiTop - 2);
    ctx.fillText('Price + Bollinger 20, 2σ', compact ? 4 : padL, compact ? 12 : 14);
  }

  function openDetail(symbol, scroll) {
    var row = bySymbol(symbol) || {
      symbol: symbol,
      name: 'Pinned ticker',
      pinnedOnly: true,
      yahoo: 'https://finance.yahoo.com/quote/' + encodeURIComponent(symbol),
      tradingview: 'https://www.tradingview.com/chart/?symbol=' + encodeURIComponent(symbol)
    };
    selected = symbol;
    var card = document.getElementById('detail');
    card.hidden = false;
    document.getElementById('detailTitle').textContent = symbol;
    document.getElementById('detailSub').textContent = row.name && row.name !== symbol ? row.name : '';
    var priceLine = document.getElementById('detailPrice');
    priceLine.replaceChildren();
    priceLine.appendChild(el('span', row.price == null ? '—' : money(row.price), 'quote-last'));
    if (typeof row.dayChange === 'number') {
      var change = el('span', dayText(row.dayChange), 'quote-day');
      if (row.dayChange > 0) change.classList.add('num-up');
      else if (row.dayChange < 0) change.classList.add('num-down');
      priceLine.appendChild(change);
    }
    document.getElementById('detailVerdict').textContent = verdict(row);
    var swotSlot = document.getElementById('detailSwot');
    if (swotSlot && window.MONDO_SWOT) {
      if (pendingSwot === symbol) window.MONDO_SWOT.preferOpen('quote:' + symbol);
      window.MONDO_SWOT.mount(swotSlot, symbol, {
        id: 'swot-' + symbol,
        stateKey: 'quote:' + symbol,
        onReady: function (node) {
          if (pendingSwot !== symbol) return;
          pendingSwot = '';
          node.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      });
    }
    paintPlan(row);
    paintFacts(row);
    document.getElementById('detailMore').open = false;
    fillWhy(row);
    var extra = document.getElementById('detailWhy');
    var moreBits = [];
    if (row.sma20) moreBits.push('SMA20 ' + money(row.sma20));
    if (row.sma50) moreBits.push('SMA50 ' + money(row.sma50));
    if (row.sma200) moreBits.push('SMA200 ' + money(row.sma200));
    if (row.bbDistancePct != null) moreBits.push('Lower BB ' + (row.bbDistancePct > 0 ? '+' : '') + row.bbDistancePct.toFixed(1) + '%');
    if (row.range52 != null) moreBits.push('52-wk ' + row.range52.toFixed(0) + '%');
    if (row.swingScore != null) moreBits.push('Swing score ' + row.swingScore);
    if (row.score != null) moreBits.push('Oversold score ' + row.score);
    if (moreBits.length) {
      var metrics = el('p', moreBits.join(' · '), 'more-metrics');
      var note = extra.querySelector('.why-note');
      if (note) extra.insertBefore(metrics, note);
      else extra.appendChild(metrics);
    }
    var links = document.getElementById('detailLinks');
    links.replaceChildren();
    var yahoo = document.createElement('a');
    yahoo.href = row.yahoo || ('https://finance.yahoo.com/quote/' + encodeURIComponent(symbol));
    yahoo.target = '_blank';
    yahoo.rel = 'noopener noreferrer';
    yahoo.textContent = 'Yahoo Finance';
    var tv = document.createElement('a');
    tv.href = row.tradingview || ('https://www.tradingview.com/chart/?symbol=' + encodeURIComponent(symbol));
    tv.target = '_blank';
    tv.rel = 'noopener noreferrer';
    tv.textContent = 'TradingView';
    links.append(yahoo, tv);
    var pin = watch[symbol] || {};
    document.getElementById('pinNote').value = pin.note || '';
    document.getElementById('pinTarget').value = pin.target ? String(pin.target) : '';
    document.getElementById('pinStatus').textContent = watch[symbol] ? 'Pinned on your watchlist.' : '';
    drawChart(row);
    renderTable();
    if (scroll !== false) card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function renderWatch() {
    var list = document.getElementById('watchList');
    var symbols = Object.keys(watch).sort();
    var page = symbols.length > PAGE ? symbols.slice(0, watchShown) : symbols;
    var more = document.getElementById('watchMore');
    var frag = document.createDocumentFragment();
    page.forEach(function (symbol) {
      var pin = watch[symbol];
      var item = document.createElement('li');
      var button = el('button', symbol, 'btn watch-symbol');
      button.type = 'button';
      button.addEventListener('click', function () { openDetail(symbol); });
      item.appendChild(button);
      var meta = el('span', null, 'watch-meta');
      var when = el('span', null, 'watch-when');
      var addedWhen = pin.addedAt ? addedDateLabel(pin.addedAt) : '—';
      var inScan = !!bySymbol(symbol);
      var addedMissing = !!(pin.addedAt && pin.addedPrice == null);
      var addedPx = !pin.addedAt ? '—' : (pin.addedPrice == null ? '' : money(pin.addedPrice));
      when.textContent = addedWhen;
      if (pin.note) when.textContent += ' · ' + pin.note;
      if (pin.target) when.textContent += ' · target ' + money(pin.target);
      if (addedMissing && inScan) when.textContent += ' · price unavailable';
      var at = addedPx ? el('span', addedPx, 'watch-at') : null;
      var now = el('span', null, 'watch-now');
      var current = priceNow(symbol);
      now.appendChild(document.createTextNode(current == null ? '—' : money(current) + ' '));
      var change = el('span', '—');
      if (typeof pin.addedPrice === 'number' && current != null) {
        var dollars = current - pin.addedPrice;
        var pct = pin.addedPrice ? (dollars / pin.addedPrice) * 100 : 0;
        change.textContent = deltaText(dollars) + ' ' + deltaText(pct, '%');
        change.className = dollars > 0 ? 'watch-up' : (dollars < 0 ? 'watch-down' : '');
      }
      now.appendChild(change);
      var row = bySymbol(symbol);
      var flag = row ? tradeFlag(row) : null;
      if (flag) now.appendChild(el('span', flag.label, 'trade-flag watch-flag is-' + flag.kind));
      meta.append(when);
      if (at) meta.append(at);
      if (!inScan) meta.append(el('span', 'not in today\'s scan', 'watch-scan'));
      meta.append(now);
      item.appendChild(meta);
      var remove = el('button', 'Remove', 'btn ghost watch-remove');
      remove.type = 'button';
      remove.setAttribute('aria-label', 'Remove ' + symbol);
      item.appendChild(remove);
      remove.addEventListener('click', function () {
        removePin(symbol);
        var addStatus = document.getElementById('addStatus');
        if (addStatus) {
          var text = addStatus.textContent || '';
          var mentions = text.indexOf(symbol) !== -1;
          var listed = /on the watchlist/i.test(text);
          if (mentions || (!Object.keys(watch).length && listed)) addStatus.textContent = 'Removed ' + symbol + '.';
        }
        if (selected === symbol) {
          var status = document.getElementById('pinStatus');
          if (status) status.textContent = 'Removed from the watchlist.';
        }
      });
      frag.appendChild(item);
    });
    if (!symbols.length) frag.appendChild(el('li', 'No pins yet.', 'watch-empty'));
    list.replaceChildren(frag);
    var count = document.getElementById('watchCount');
    if (count) {
      count.hidden = symbols.length === 0 || page.length >= symbols.length;
      count.textContent = symbols.length ? 'Showing ' + page.length + ' of ' + symbols.length : '';
    }
    if (more) {
      more.hidden = symbols.length <= PAGE || page.length >= symbols.length;
      more.textContent = 'Show ' + PAGE + ' more';
    }
  }

  function paintRegime(data) {
    var node = document.getElementById('paperRegime');
    if (!node) return;
    var text = window.PAPER_LEDGER && window.PAPER_LEDGER.regimeNote
      ? window.PAPER_LEDGER.regimeNote(data)
      : '';
    node.textContent = text;
    if (text) node.removeAttribute('hidden');
    else node.setAttribute('hidden', '');
    paintSwingGate(data);
  }
  function paintSwingGate(data) {
    var chip = document.getElementById('swingGateChip');
    if (!chip) return;
    var regime = data && data.regime && typeof data.regime === 'object' ? data.regime : null;
    var paused = !!(regime && regime.newEntriesBlocked === true);
    chip.textContent = paused ? 'Entries paused' : '';
    chip.hidden = !paused;
  }
  function paintFresh() {
    var box = document.getElementById('fresh');
    box.removeAttribute('aria-busy');
    box.classList.remove('is-stale');
    if (!rows.length) {
      box.textContent = 'The screener snapshot has not been fetched yet.';
      return;
    }
    var when = pricesAsOf(fetchedAt);
    var ledger = window.PAPER_LEDGER;
    var today = ledger && ledger.etParts ? ledger.etParts(new Date().toISOString()) : null;
    var session = ledger && ledger.sessionOf ? ledger.sessionOf(fetchedAt) : '';
    var age = session && today && ledger.sessionsAfter ? ledger.sessionsAfter(session, today.date) : 0;
    var mismatch = rows.some(function (row) {
      var closes = row && row.series && row.series.c;
      if (!closes || !closes.length || typeof row.price !== 'number') return false;
      var last = closes[closes.length - 1];
      return typeof last === 'number' && last !== 0 && Math.abs(row.price - last) / Math.abs(last) > 0.001;
    });
    var stale = snapshotStale || age > 1 || mismatch;
    if (stale) box.classList.add('is-stale');
    box.textContent = (stale ? 'Stale · ' : '') + 'As of ' + when + (snapshotStaleReason ? ' · ' + snapshotStaleReason : '');
  }
  function pricesAsOf(iso) {
    var time = Date.parse(iso);
    if (!Number.isFinite(time)) return 'an unknown time';
    var parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hourCycle: 'h12'
    }).formatToParts(new Date(time));
    var bit = {};
    parts.forEach(function (part) {
      if (part.type !== 'literal') bit[part.type] = part.value;
    });
    if (!bit.weekday || !bit.month || !bit.day || !bit.hour || !bit.minute) return 'an unknown time';
    var period = bit.dayPeriod ? bit.dayPeriod.toUpperCase() : '';
    return bit.weekday + ' ' + bit.month + ' ' + bit.day + ', ' + bit.hour + ':' + bit.minute + (period ? ' ' + period : '') + ' ET';
  }
  function outcomeLabel(pick) {
    if (pick.outcome === 'target hit') return 'Target';
    if (pick.outcome === 'stopped out') return 'Stopped';
    if (pick.outcome === 'never filled') return 'No fill';
    if (pick.outcome === 'time stop') return 'Time stop';
    if (pick.outcome === 'expired') return 'Expired';
    if (pick.outcome === 'skipped' || pick.status === 'skipped') return 'Skipped';
    return 'Open';
  }
  function resultedPick(pick) {
    return pick.outcome === 'target hit' || pick.outcome === 'stopped out' || pick.outcome === 'time stop';
  }
  function pctTone(value) {
    if (typeof value !== 'number' || !isFinite(value) || value === 0) return '';
    return value > 0 ? 'is-up' : 'is-down';
  }
  function trackItem(pick) {
    var item = document.createElement('li');
    item.className = 'track-row';
    item.appendChild(el('span', pick.pickedOn || '—', 'track-when'));
    item.appendChild(el('span', pick.symbol || '—', 'track-name'));
    var hasReturn = typeof pick.returnPct === 'number' && isFinite(pick.returnPct);
    var tone = hasReturn ? pctTone(pick.returnPct) : '';
    item.appendChild(el('span', hasReturn ? signed(pick.returnPct) : outcomeLabel(pick), 'track-return' + (tone ? ' ' + tone : '')));
    return item;
  }
  function renderTrack(history) {
    if (history) trackHistory = history;
    var summary = document.getElementById('trackSummary');
    var list = document.getElementById('trackList');
    var fold = document.getElementById('trackFold');
    var toggle = document.getElementById('trackToggle');
    if (!summary || !list) return;
    var source = trackHistory && Array.isArray(trackHistory.picks) ? trackHistory.picks : [];
    var picks = source.filter(function (pick) { return pick && pick.symbol; });
    if (history && history.unavailable) {
      summary.textContent = 'The scanner journal is unavailable.';
      list.replaceChildren();
      if (fold) fold.hidden = true;
      return;
    }
    if (!picks.length) {
      summary.textContent = 'No tracked picks yet. The after-close scan records official setups that pass the swing rules.';
      list.replaceChildren();
      if (fold) fold.hidden = true;
      return;
    }
    if (fold) fold.hidden = false;
    var versions = {};
    picks.forEach(function (pick) {
      var version = pick.paramVersion || 'unversioned';
      if (!versions[version]) versions[version] = [];
      versions[version].push(pick);
    });
    var bits = [picks.length + (picks.length === 1 ? ' trade' : ' trades')];
    Object.keys(versions).forEach(function (version) {
      var closed = versions[version].filter(resultedPick);
      if (closed.length < MIN_CLOSED) return;
      var wins = closed.filter(function (pick) { return pick.outcome === 'target hit'; }).length;
      var rate = 'win rate ' + Math.round((wins / closed.length) * 100) + '%';
      var returns = closed.map(function (pick) { return pick.returnPct; }).filter(function (value) {
        return typeof value === 'number' && isFinite(value);
      });
      if (returns.length) {
        var average = returns.reduce(function (sum, value) { return sum + value; }, 0) / returns.length;
        rate += ' · avg ' + (average > 0 ? '+' : '') + average.toFixed(1) + '%';
      }
      bits.push(Object.keys(versions).length > 1 ? version + ' ' + rate : rate);
    });
    summary.textContent = bits.join(' · ');
    if (toggle) toggle.textContent = 'Scanner journal, not the paper book';
    picks.sort(function (a, b) {
      return String(b.pickedOn || '').localeCompare(String(a.pickedOn || '')) || (a.rank || 0) - (b.rank || 0);
    });
    var frag = document.createDocumentFragment();
    picks.forEach(function (pick) { frag.appendChild(trackItem(pick)); });
    list.replaceChildren(frag);
  }
  function loadPicks() {
    return fetch('picks-history.json?t=' + Date.now(), { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('picks');
      return response.json();
    }).then(function (history) {
      var y = window.scrollY;
      renderTrack(history);
      if (window.scrollY !== y) window.scrollTo(window.scrollX, y);
    }, function () {
      var y = window.scrollY;
      renderTrack({ unavailable: true, picks: [] });
      if (window.scrollY !== y) window.scrollTo(window.scrollX, y);
    });
  }

  function setLiveText(id, text) {
    var node = document.getElementById(id);
    if (node) node.textContent = text;
  }
  function paintScreenerUnavailable() {
    setLiveText('deskWhy', 'The screener is unavailable.');
    setLiveText('trackSummary', 'The scanner journal is unavailable.');
  }
  function paintScreenerLoading() {
    setLiveText('deskWhy', 'Loading the screener…');
    setLiveText('trackSummary', 'Loading picks…');
  }
  function paintPaperBookNote(book) {
    var node = document.getElementById('paperBookNote');
    if (!node) return;
    var open = book && Array.isArray(book.openPositions) ? book.openPositions : [];
    var closed = book && Array.isArray(book.closedTrades) ? book.closedTrades : [];
    var empty = !open.length && !closed.length;
    node.textContent = 'No trades yet, regime gate waiting';
    node.hidden = !empty;
    node.setAttribute('aria-busy', 'false');
  }
  function retryFocus(target) {
    var helper = window.PAPER_LEDGER && window.PAPER_LEDGER.retryFocus;
    if (helper) {
      helper(target);
      return;
    }
    if (!target) return;
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  }
  function showLedgerLoadError(node) {
    var helper = window.PAPER_LEDGER && window.PAPER_LEDGER.showLoadError;
    if (helper) {
      helper(node, 'The paper book could not be loaded.', 'Retry loading the paper book', loadPaperBookNote);
      return;
    }
    var focused = !!node.querySelector('.paper-retry') && node.contains(document.activeElement);
    node.textContent = '';
    node.setAttribute('aria-live', 'polite');
    var message = document.createElement('span');
    message.className = 'paper-load-message';
    message.textContent = 'The paper book could not be loaded.';
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn paper-retry';
    button.textContent = 'Retry';
    button.setAttribute('aria-label', 'Retry loading the paper book');
    button.addEventListener('click', function () {
      if (button.getAttribute('aria-disabled') === 'true') return;
      button.setAttribute('aria-disabled', 'true');
      button.textContent = 'Retrying…';
      loadPaperBookNote(button);
    });
    node.appendChild(message);
    node.appendChild(button);
    if (focused) button.focus({ preventScroll: true });
  }
  var ledgerBusy = false;
  function loadPaperBookNote(button) {
    var node = document.getElementById('paperBookNote');
    if (ledgerBusy) return;
    ledgerBusy = true;
    if (node) {
      node.hidden = false;
      node.setAttribute('aria-busy', 'true');
      if (!button) node.textContent = 'Loading the paper book…';
    }
    return fetch('paper/ledger.json?t=' + Date.now(), { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('ledger');
      return response.json();
    }).then(function (book) {
      if (!book || typeof book !== 'object' || Array.isArray(book)) throw new Error('ledger');
      var focused = !!button && document.activeElement === button;
      ledgerBusy = false;
      paintPaperBookNote(book);
      if (focused) retryFocus(node && !node.hidden ? node : document.getElementById('setupTitle'));
    }).catch(function () {
      ledgerBusy = false;
      if (!node) return;
      node.hidden = false;
      node.setAttribute('aria-busy', 'false');
      showLedgerLoadError(node);
    });
  }

  function savePin(symbol, note, target) {
    if (!TICKER.test(symbol)) return false;
    if (Object.keys(watch).length >= WATCH_CAP && !watch[symbol]) {
      document.getElementById('addStatus').textContent = 'The watchlist holds ' + WATCH_CAP + ' tickers.';
      return false;
    }
    var prior = watch[symbol];
    var fresh = !prior;
    var addedAt = prior && prior.addedAt ? prior.addedAt : '';
    var addedPrice = prior ? loggedPrice(prior.addedPrice) : null;
    if (fresh) {
      addedAt = new Date().toISOString();
      addedPrice = priceNow(symbol);
      if (addedPrice == null) pendingPrice[symbol] = rows.length ? 'once' : 'wait';
    }
    watch[symbol] = {
      note: String(note || '').replace(/[\r\n]/g, ' ').slice(0, 140),
      target: typeof target === 'number' && target > 0 && target <= 1000000 ? Math.round(target * 100) / 100 : null,
      updatedAt: Date.now(),
      addedAt: addedAt,
      addedPrice: addedPrice
    };
    writeWatch();
    renderWatch();
    pushCloud(symbol);
    return true;
  }

  function retryPrices() {
    var changed = false;
    Object.keys(pendingPrice).forEach(function (symbol) {
      var mode = pendingPrice[symbol];
      var pin = watch[symbol];
      if (!mode || !pin || !pin.addedAt || pin.addedPrice != null) {
        delete pendingPrice[symbol];
        return;
      }
      var price = priceNow(symbol);
      if (price != null) {
        pin.addedPrice = price;
        delete pendingPrice[symbol];
        changed = true;
        pushCloud(symbol);
        return;
      }
      if (mode === 'wait' && rows.length) pendingPrice[symbol] = 'once';
      else if (mode === 'once' && rows.length) delete pendingPrice[symbol];
    });
    if (changed) {
      writeWatch();
      renderWatch();
    }
  }

  function removePin(symbol) {
    removedPins[symbol] = Date.now();
    delete watch[symbol];
    writeWatch();
    renderWatch();
    renderTable();
    if (member && uid && bootFirebase()) {
      firebase.database().ref('stocks/watchlist/' + uid + '/' + symbol).remove().catch(function () {});
    }
  }

  function watchToast(message) {
    if (window.mondoToast) window.mondoToast(message, 2000);
    else (window.mondoToastQueue || (window.mondoToastQueue = [])).push([message, 2000]);
  }
  function pushCloud(symbol) {
    var pin = watch[symbol];
    if (!pin) return;
    if (!member || !uid || !bootFirebase()) {
      if (member) watchToast('Signed in, but this pin stayed on this phone only.');
      return;
    }
    var payload = { note: pin.note || '', updatedAt: firebase.database.ServerValue.TIMESTAMP };
    if (pin.target) payload.target = pin.target;
    if (pin.addedAt) payload.addedAt = pin.addedAt;
    if (typeof pin.addedPrice === 'number') payload.addedPrice = pin.addedPrice;
    firebase.database().ref('stocks/watchlist/' + uid + '/' + symbol).set(payload).then(function () {
      var status = document.getElementById('pinStatus');
      if (status && selected === symbol) status.textContent = 'Pinned and synced to your account.';
    }).catch(function () {
      watchToast('Could not save the watchlist to your account.');
      var status = document.getElementById('pinStatus');
      if (status && selected === symbol) status.textContent = 'Pinned in this browser. The account copy did not update.';
    });
  }

  function pinStamp(pin) {
    return pin && typeof pin.updatedAt === 'number' ? pin.updatedAt : 0;
  }
  function addedStamp(pin) {
    if (!pin) return '';
    if (typeof pin.addedAt === 'string' && Number.isFinite(Date.parse(pin.addedAt))) return pin.addedAt;
    if (typeof pin.addedAt === 'number' && pin.addedAt > 0) return new Date(pin.addedAt).toISOString();
    return '';
  }
  function applyCloud(value) {
    if (!value || typeof value !== 'object') return;
    var merged = {};
    Object.keys(watch).forEach(function (symbol) {
      if (TICKER.test(symbol) && watch[symbol]) merged[symbol] = watch[symbol];
    });
    Object.keys(value).forEach(function (symbol) {
      if (!TICKER.test(symbol) || !value[symbol] || typeof value[symbol] !== 'object') return;
      if (removedPins[symbol] && !watch[symbol]) return;
      var pin = value[symbol];
      var prior = merged[symbol];
      var cloudAt = pinStamp(pin);
      var localAt = pinStamp(prior);
      var cloudNewer = !prior || cloudAt >= localAt;
      var cloudAdded = addedStamp(pin);
      var localAdded = prior ? addedStamp(prior) : '';
      var addedAt = cloudAdded && localAdded
        ? (Date.parse(cloudAdded) <= Date.parse(localAdded) ? cloudAdded : localAdded)
        : (cloudAdded || localAdded);
      var cloudPrice = loggedPrice(pin.addedPrice);
      var localPrice = prior ? loggedPrice(prior.addedPrice) : null;
      var addedPrice = cloudPrice == null ? localPrice : (localPrice == null ? cloudPrice : (addedAt && localAdded === addedAt ? localPrice : cloudPrice));
      merged[symbol] = {
        note: String((cloudNewer ? pin.note : (prior && prior.note)) || pin.note || (prior && prior.note) || '').slice(0, 140),
        target: cloudNewer
          ? (typeof pin.target === 'number' ? pin.target : (prior && typeof prior.target === 'number' ? prior.target : null))
          : (prior && typeof prior.target === 'number' ? prior.target : (typeof pin.target === 'number' ? pin.target : null)),
        updatedAt: Math.max(cloudAt, localAt),
        addedAt: addedAt,
        addedPrice: addedPrice
      };
    });
    var localSymbols = Object.keys(watch).filter(function (symbol) {
      return TICKER.test(symbol) && watch[symbol];
    });
    watch = merged;
    writeWatch();
    renderWatch();
    renderTable();
    localSymbols.forEach(function (symbol) { pushCloud(symbol); });
  }

  function watchAuth() {
    if (!bootFirebase() || !firebase.auth) return;
    firebase.auth().onAuthStateChanged(function (user) {
      member = !!(user && user.email);
      uid = user ? user.uid : '';
      var lead = document.getElementById('watchLead');
      if (member) {
        var who = isAdminNow() ? 'Webmaster pins sync with this account.' : 'Signed-in pins sync to this account.';
        if (!watchAuth.ownerListen) { watchAuth.ownerListen = true; document.addEventListener('mondo-owner', function () { if (member && lead) lead.textContent = isAdminNow() ? 'Webmaster pins sync with this account.' : 'Signed-in pins sync to this account.'; }); }
        lead.textContent = who;
        var current = uid;
        firebase.database().ref('stocks/watchlist/' + current).once('value').then(function (snap) {
          if (uid !== current || !member) return;
          applyCloud(snap.val());
        }).catch(function () {});
      } else {
        lead.textContent = 'Pins stay in this browser. Sign in to sync them to your account.';
      }
    });
  }

  function regimeBlocksOfficial() {
    return !!(market && typeof market.vsSma200 === 'number' && market.vsSma200 < 0);
  }
  function swingPick() {
    if (regimeBlocksOfficial()) return null;
    return actionableRows()[0] || null;
  }
  function researchPool() {
    var taken = {};
    actionableRows().forEach(function (row) { taken[row.symbol] = true; });
    return rows.filter(function (row) { return row && !taken[row.symbol]; }).sort(function (a, b) {
      var shock = (shockFromSeries(a) ? 1 : 0) - (shockFromSeries(b) ? 1 : 0);
      if (shock) return shock;
      var trend = (b.above200 === true ? 1 : 0) - (a.above200 === true ? 1 : 0);
      if (trend) return trend;
      var dropA = typeof a.drop21 === 'number' ? a.drop21 : -100;
      var dropB = typeof b.drop21 === 'number' ? b.drop21 : -100;
      if (dropA !== dropB) return dropB - dropA;
      return a.symbol.localeCompare(b.symbol);
    });
  }
  function renderResearch() {
    var list = document.getElementById('researchRows');
    var note = document.getElementById('researchNote');
    var more = document.getElementById('researchMore');
    if (!list) return;
    var pool = researchPool();
    var page = pool.slice(0, researchShown);
    var countEl = document.getElementById('researchCount');
    if (countEl) {
      var countLabel = pool.length === 1 ? ' name' : ' names';
      countEl.textContent = pool.length + countLabel;
    }
    if (note) {
      note.textContent = pool.length
        ? pool.length + ' names on the oversold research list. These are not swing candidates.'
        : 'No extra research names in this snapshot.';
    }
    var frag = document.createDocumentFragment();
    page.forEach(function (row) {
      var item = document.createElement('li');
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'research-row';
      button.appendChild(el('span', row.symbol, 'research-name'));
      var meta = el('span', null, 'research-meta');
      var bits = [row.price == null ? '—' : money(row.price)];
      if (typeof row.dayChange === 'number') bits.push(dayText(row.dayChange));
      if (typeof row.vsSma200 === 'number') bits.push(row.above200 === true ? 'above 200-day' : 'below 200-day');
      meta.textContent = bits.join(' · ');
      button.appendChild(meta);
      button.addEventListener('click', function () { openDetail(row.symbol); });
      item.appendChild(button);
      frag.appendChild(item);
    });
    list.replaceChildren(frag);
    if (more) {
      more.hidden = page.length >= pool.length;
      more.textContent = 'Show ' + PAGE + ' more';
    }
  }

  function keepThin(row) {
    if (!row || row.swingEligible === true) return false;
    if (!TICKER.test(row.symbol || '') || row.symbol === 'RCL') return false;
    var blob = String(row.name || '') + ' ' + String(row.symbol || '');
    if (/e\*trade|royal caribbean/i.test(blob)) return false;
    return row.reason === 'under $3' || row.reason === 'under $2M ADV' || row.reason === 'both';
  }
  function thinReasonLabel(reason) {
    if (reason === 'both') return 'under $3 and under $2M ADV';
    if (reason === 'under $3' || reason === 'under $2M ADV') return reason;
    return '';
  }
  function dollarVolume(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '';
    if (value >= 1e6) {
      var millions = value / 1e6;
      var text = millions >= 10 ? String(Math.round(millions)) : millions.toFixed(1).replace(/\.0$/, '');
      return '$' + text + 'M/day';
    }
    if (value >= 1e3) return '$' + Math.round(value / 1e3) + 'K/day';
    return money(value) + '/day';
  }
  function paintThinCount() {
    var countEl = document.getElementById('thinCount');
    if (!countEl) return;
    var countLabel = thinRows.length === 1 ? ' name' : ' names';
    countEl.textContent = thinRows.length + countLabel;
  }
  function renderThin() {
    var card = document.getElementById('thinCard');
    var list = document.getElementById('thinRows');
    var note = document.getElementById('thinNote');
    var more = document.getElementById('thinMore');
    if (!card || !list || !card.open) return;
    var page = thinRows.slice(0, thinShown);
    if (note) {
      note.textContent = thinRows.length
        ? thinRows.length + ' names on the same oversold screen (low RSI, lower Bollinger, or a pullback), ranked by research score. '
          + (thinTracked ? thinUniverse + ' priced names were under $3 or under $2M a day and still at least $0.50 and $250K a day. ' : '')
          + 'Not swing candidates.'
        : 'No names from this screen are in the snapshot yet.';
    }
    var frag = document.createDocumentFragment();
    page.forEach(function (row) {
      var item = document.createElement('li');
      item.className = 'thin-row';
      item.appendChild(el('span', row.symbol, 'research-name'));
      var bits = [];
      if (typeof row.price === 'number') bits.push(money(row.price));
      if (typeof row.dayChange === 'number') bits.push(dayText(row.dayChange));
      if (typeof row.rsi === 'number') bits.push('RSI ' + row.rsi.toFixed(1));
      if (typeof row.score === 'number') bits.push('score ' + row.score);
      var reason = thinReasonLabel(row.reason);
      if (reason) bits.push(reason);
      var adv = dollarVolume(row.avgDollarVolume);
      if (adv) bits.push(adv);
      item.appendChild(el('span', bits.join(' · '), 'research-meta'));
      frag.appendChild(item);
    });
    list.replaceChildren(frag);
    if (more) {
      more.hidden = page.length >= thinRows.length;
      more.textContent = 'Show ' + PAGE + ' more';
    }
  }
  function onThinToggle() {
    var card = document.getElementById('thinCard');
    var list = document.getElementById('thinRows');
    var more = document.getElementById('thinMore');
    if (!card) return;
    if (!card.open) {
      thinShown = PAGE;
      if (list) list.replaceChildren();
      if (more) more.hidden = true;
      return;
    }
    renderThin();
  }

  function shortSwingName(name) {
    return String(name || '').replace(/\s+/g, ' ').trim()
      .replace(/\s+\(The$/i, '')
      .replace(/,?\s+(Inc\.?|Incorporated|Corp\.?|Corporation|Company|Co\.?|Ltd\.?|Limited|PLC|LLC)\.?$/i, '')
      .replace(/,\s*$/, '')
      .trim();
  }

  function noPickLine() {
    return regimeBlocksOfficial()
      ? 'This pass does not name a top stock to watch.'
      : 'No name passes the swing rules on this pass.';
  }
  function foldNoPick() {
    var node = document.getElementById('paperRegime');
    if (!node) return;
    var line = noPickLine();
    var text = node.textContent || '';
    if (text.indexOf(line) !== -1) return;
    node.textContent = text ? text.replace(/\s+$/, '') + ' ' + line : line;
    node.removeAttribute('hidden');
  }
  function tapeStat(label, value, tone) {
    var node = el('div', null, 'desk-stat' + (tone ? ' is-' + tone : ''));
    node.appendChild(el('span', label, 'desk-stat-label'));
    node.appendChild(el('strong', value, 'desk-stat-value'));
    return node;
  }
  function marketLine() {
    if (!market || typeof market.vsSma200 !== 'number') return '';
    var pct = Math.abs(market.vsSma200).toFixed(1).replace(/\.0$/, '');
    var symbol = market.symbol || 'SPY';
    if (market.vsSma200 < 0) return 'No new trades: ' + symbol + ' is ' + pct + '% under its 200-day.';
    if (market.vsSma200 > 0) return symbol + ' is ' + pct + '% above its 200-day.';
    return symbol + ' is even with its 200-day.';
  }
  function toneOf(value) {
    if (typeof value !== 'number' || !isFinite(value) || value === 0) return '';
    return value < 0 ? 'down' : 'up';
  }
  function missLine(row) {
    if (typeof row.vsSma200 === 'number' && row.above200 !== true) return 'Under the 200-day';
    if (row.shock || shockFromSeries(row)) return 'Shock bar';
    if (earningsSoon(row)) return 'Earnings inside 7 days';
    if (typeof row.avgDollarVolume === 'number' && row.avgDollarVolume < PROMOTED_DOLLAR) return 'Under $20M a day';
    if (typeof row.rewardRisk === 'number' && row.rewardRisk < 2) return 'Under 2:1';
    if (typeof row.swingScore === 'number' && row.swingScore < MIN_SWING) return 'Score under ' + MIN_SWING;
    if (typeof row.vsSma200 === 'number' && row.vsSma200 < MIN_CUSHION) return 'Too close to the 200-day';
    if (typeof row.drop21 === 'number' && row.drop21 <= MAX_PULLBACK) return 'Pullback deeper than 15%';
    if (regimeBlocksOfficial()) return 'Market gate is closed';
    return 'Did not clear the gates';
  }
  function nearNames() {
    return researchPool().filter(function (row) { return !shockFromSeries(row); }).sort(function (a, b) {
      var trend = (b.above200 === true ? 1 : 0) - (a.above200 === true ? 1 : 0);
      if (trend) return trend;
      var score = (b.swingScore || 0) - (a.swingScore || 0);
      if (score) return score;
      return a.symbol.localeCompare(b.symbol);
    }).slice(0, LIST_CAP);
  }
  function nameCard(row, extra) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'name-card';
    var top = document.createElement('span');
    top.className = 'name-card-top';
    top.appendChild(el('span', row.symbol, 'name-card-symbol'));
    top.appendChild(el('span', row.price == null ? '—' : money(row.price), 'name-card-px'));
    if (typeof row.dayChange === 'number') {
      var change = el('span', dayText(row.dayChange), 'name-card-chg');
      if (row.dayChange < 0) change.classList.add('num-down');
      else if (row.dayChange > 0) change.classList.add('num-up');
      top.appendChild(change);
    }
    button.appendChild(top);
    var bits = [];
    var company = shortSwingName(row.name);
    if (company) bits.push(company);
    if (typeof row.rsi === 'number') bits.push('RSI ' + row.rsi.toFixed(1));
    if (extra) bits.push(extra);
    button.appendChild(el('span', bits.join(' · '), 'name-card-sub'));
    button.addEventListener('click', function () { openDetail(row.symbol, true); });
    return button;
  }
  function paintNear() {
    var board = document.getElementById('nearBoard');
    var host = document.getElementById('nearRows');
    if (!board || !host) return;
    var swing = visibleRows();
    if (swing.length || !rows.length) {
      board.hidden = true;
      host.replaceChildren();
      return;
    }
    var list = nearNames();
    board.hidden = !list.length;
    var frag = document.createDocumentFragment();
    list.forEach(function (row) {
      var extra = missLine(row);
      if (typeof row.swingScore === 'number') extra += ' · score ' + row.swingScore;
      frag.appendChild(nameCard(row, extra));
    });
    host.replaceChildren(frag);
  }
  function paintSwingBoard() {
    var host = document.getElementById('swingBoard');
    if (!host) return;
    var list = visibleRows();
    host.hidden = !list.length;
    var frag = document.createDocumentFragment();
    list.forEach(function (row) {
      var bits = [];
      if (typeof row.vsSma200 === 'number') bits.push(dayText(row.vsSma200) + ' vs 200-day');
      if (typeof row.rewardRisk === 'number') bits.push(row.rewardRisk.toFixed(1).replace(/\.0$/, '') + ':1');
      frag.appendChild(nameCard(row, bits.join(' · ')));
    });
    host.replaceChildren(frag);
  }
  function paintDesk() {
    var why = document.getElementById('deskWhy');
    var tape = document.getElementById('deskTape');
    var regime = document.getElementById('paperRegime');
    var list = [];
    try { list = visibleRows(); } catch (err) { list = []; }
    if (why) {
      if (!rows.length) why.textContent = 'The screener snapshot has not been fetched yet.';
      else if (list.length === 1) why.textContent = 'One name cleared the swing rules.';
      else if (list.length) why.textContent = list.length + ' names cleared the swing rules.';
      else {
        var cleaned = regime && regime.textContent
          ? regime.textContent
            .replace(/This pass does not name a top stock to watch\.?/g, '')
            .replace(/No name passes the swing rules on this pass\.?/g, '')
            .replace(/\s+/g, ' ')
            .trim()
          : '';
        why.textContent = cleaned || marketLine() || noPickLine();
      }
    }
    if (tape) {
      if (!market || typeof market.price !== 'number') {
        tape.hidden = true;
        tape.replaceChildren();
      } else {
        tape.hidden = false;
        tape.replaceChildren(
          tapeStat('SPY', money(market.price), ''),
          tapeStat('vs 200-day', dayText(market.vsSma200), toneOf(market.vsSma200)),
          tapeStat('vs 50-day', dayText(market.vsSma50), toneOf(market.vsSma50)),
          tapeStat('Setups', list.length ? String(list.length) : 'None', '')
        );
      }
    }
    if (regime && why) regime.hidden = true;
    paintNear();
    paintSwingBoard();
  }
  function paintSwing() {
    var card = document.getElementById('swingWatch');
    var button = document.getElementById('swingOpen');
    var row = swingPick();
    if (!card) return;
    if (!row) {
      card.hidden = true;
      if (button) button.hidden = true;
      var swingSwot = document.getElementById('swingSwot');
      if (swingSwot) swingSwot.replaceChildren();
      foldNoPick();
      paintDesk();
      return;
    }
    card.hidden = false;
    if (button) button.hidden = false;
    var company = shortSwingName(row.name);
    document.getElementById('swingSymbol').textContent = row.symbol + (company ? ' ' + company : '');
    document.getElementById('swingPrice').textContent = money(row.price);
    var change = document.getElementById('swingChange');
    if (typeof row.dayChange === 'number') {
      var magnitude = Math.abs(row.dayChange).toFixed(1).replace(/\.0$/, '') + '%';
      change.textContent = row.dayChange > 0 ? '+' + magnitude : (row.dayChange < 0 ? '−' + magnitude : magnitude);
      change.className = 'swing-change ' + (row.dayChange < 0 ? 'num-down' : (row.dayChange > 0 ? 'num-up' : ''));
    } else {
      change.textContent = '';
      change.className = 'swing-change';
    }
    document.getElementById('swingScore').textContent = rowScore(row);
    var chips = document.getElementById('swingChips');
    chips.replaceChildren();
    var flag = tradeFlag(row);
    if (flag) chips.appendChild(el('span', flag.label, 'trade-flag is-' + flag.kind));
    (row.swingSignals || []).slice(0, 3).forEach(function (label) {
      chips.appendChild(el('span', label, 'swing-chip'));
    });
    var plan = document.getElementById('swingPlan');
    if (plan) {
      plan.textContent = typeof row.entryLow === 'number' && typeof row.stop === 'number' && typeof row.target === 'number'
        ? 'Entry ' + money(row.entryLow) + ' · Stop ' + money(row.stop) + ' · Target ' + money(row.target)
        : '';
    }
    var summary = document.getElementById('swingVerdict');
    if (summary) {
      var text = verdict(row);
      var cut = text.indexOf('. ');
      summary.textContent = cut === -1 ? text : text.slice(0, cut + 1);
    }
    var button = document.getElementById('swingOpen');
    button.dataset.symbol = row.symbol;
    button.setAttribute('aria-label', 'Top stock to watch ' + row.symbol + ', best score ' + rowScore(row));
    var swingSwot = document.getElementById('swingSwot');
    if (swingSwot && window.MONDO_SWOT) {
      window.MONDO_SWOT.mount(swingSwot, row.symbol, { stateKey: 'swing:' + row.symbol });
    }
    paintDesk();
  }

  function loadSnapshot() {
    return fetch('oversold.json?t=' + Date.now(), { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('snapshot');
      return response.json();
    }).then(function (data) {
      var y = window.scrollY;
      rows = data && Array.isArray(data.stocks) ? data.stocks.filter(function (row) {
        return row && TICKER.test(row.symbol || '') && typeof row.rsi === 'number';
      }) : [];
      fetchedAt = data && data.fetchedAt || '';
      snapshotStale = !!(data && data.stale);
      snapshotStaleReason = data && typeof data.staleReason === 'string' ? data.staleReason : '';
      universeCount = data && data.universeCount || 0;
      pricedCount = data && data.priced || 0;
      thinTracked = !!(data && Object.prototype.hasOwnProperty.call(data, 'lowPriceThinUniverse'));
      thinUniverse = thinTracked && typeof data.lowPriceThinUniverse === 'number' ? data.lowPriceThinUniverse : 0;
      thinRows = data && Array.isArray(data.lowPriceThin) ? data.lowPriceThin.filter(keepThin) : [];
      thinShown = PAGE;
      paintThinCount();
      onThinToggle();
      market = data && data.market && typeof data.market === 'object' ? data.market : null;
      paintRegime(data);
      paintFresh();
      loadPicks();
      paintSwing();
      retryPrices();
      renderWatch();
      renderTable();
      if (selected) openDetail(selected, false);
      else if (swotHashSymbol()) openSwotHash();
      else if (rows.length) {
        var first = visibleRows()[0];
        if (first) openDetail(first.symbol, false);
        else document.getElementById('detail').hidden = true;
      }
      if (window.scrollY !== y) window.scrollTo(window.scrollX, y);
    }).catch(function () {
      var fresh = document.getElementById('fresh');
      fresh.removeAttribute('aria-busy');
      fresh.textContent = 'The screener did not load. ';
      var retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'btn';
      retry.textContent = 'Retry';
      retry.addEventListener('click', function () {
        fresh.textContent = 'Loading the screener…';
        fresh.setAttribute('aria-busy', 'true');
        paintScreenerLoading();
        loadSnapshot();
      });
      fresh.appendChild(retry);
      paintScreenerUnavailable();
    });
  }

  var rulesCard = document.getElementById('swingRules');
  document.getElementById('detailWhy').addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a.rule-chip') : null;
    if (!link || !rulesCard) return;
    rulesCard.open = true;
  });

  function swotHashSymbol() {
    var match = /^#swot-([A-Z]{1,5}(?:-[A-Z])?)$/.exec(location.hash || '');
    return match && TICKER.test(match[1]) ? match[1] : '';
  }
  function openSwotHash() {
    var symbol = swotHashSymbol();
    if (!symbol) return false;
    pendingSwot = symbol;
    openDetail(symbol, false);
    return true;
  }
  window.addEventListener('hashchange', openSwotHash);

  document.getElementById('swingOpen').addEventListener('click', function () {
    var symbol = document.getElementById('swingOpen').dataset.symbol;
    if (symbol) openDetail(symbol);
  });
  document.getElementById('sort').addEventListener('change', function () { renderTable(); });
  document.getElementById('watchMore').addEventListener('click', function () { watchShown += PAGE; renderWatch(); });
  var researchMore = document.getElementById('researchMore');
  if (researchMore) researchMore.addEventListener('click', function () { researchShown += PAGE; renderResearch(); });
  var thinCard = document.getElementById('thinCard');
  if (thinCard) {
    thinCard.addEventListener('toggle', onThinToggle);
    var thinSummary = thinCard.querySelector('summary');
    if (thinSummary) thinSummary.addEventListener('click', function () { setTimeout(onThinToggle, 0); });
  }
  var thinMore = document.getElementById('thinMore');
  if (thinMore) thinMore.addEventListener('click', function () { thinShown += PAGE; renderThin(); });
  var accountInput = document.getElementById('accountSize');
  if (accountInput) {
    var savedAccount = '';
    try { savedAccount = localStorage.getItem(ACCOUNT_KEY) || ''; } catch (e) { savedAccount = ''; }
    if (savedAccount) accountInput.value = savedAccount;
    accountInput.addEventListener('input', function () {
      var raw = accountInput.value.replace(/[$,\s]/g, '');
      accountInput.removeAttribute('aria-invalid');
      if (raw === '') {
        try { localStorage.removeItem(ACCOUNT_KEY); } catch (e) { /* private mode */ }
      } else if (/^\d+(\.\d{0,2})?$/.test(raw)) {
        try { localStorage.setItem(ACCOUNT_KEY, raw); } catch (e) { /* private mode */ }
      }
      if (selected) {
        var current = bySymbol(selected);
        if (current) paintSize(current);
      }
    });
    accountInput.addEventListener('blur', function () {
      var raw = accountInput.value.replace(/[$,\s]/g, '');
      var out = document.getElementById('sizeOut');
      if (raw !== '' && !/^\d+(\.\d+)?$/.test(raw)) {
        accountInput.setAttribute('aria-invalid', 'true');
        if (out) out.textContent = 'Use a dollar amount like 25000.';
        return;
      }
      if (selected) {
        var current = bySymbol(selected);
        if (current) paintSize(current);
      }
    });
  }
  document.getElementById('detailClose').addEventListener('click', function () {
    selected = '';
    document.getElementById('detail').hidden = true;
    renderTable();
  });
  document.getElementById('pinForm').addEventListener('submit', function (event) {
    event.preventDefault();
    if (!selected) return;
    var target = document.getElementById('pinTarget').value.trim();
    var number = target === '' ? null : Number(target);
    if (savePin(selected, document.getElementById('pinNote').value, number)) {
      document.getElementById('pinStatus').textContent = member ? 'Saving the pin…' : 'Pinned in this browser.';
      renderTable();
    }
  });
  document.getElementById('pinRemove').addEventListener('click', function () {
    if (!selected) return;
    removePin(selected);
    document.getElementById('pinStatus').textContent = 'Removed from the watchlist.';
  });
  document.getElementById('addForm').addEventListener('submit', function (event) {
    event.preventDefault();
    var symbol = document.getElementById('addTicker').value.trim().toUpperCase();
    var status = document.getElementById('addStatus');
    if (!TICKER.test(symbol)) {
      status.textContent = 'Use a ticker like AAPL or BRK-B.';
      return;
    }
    if (savePin(symbol, '', null)) {
      status.textContent = symbol + ' is on the watchlist.';
      document.getElementById('addTicker').value = '';
      renderTable();
      openDetail(symbol);
    }
  });
  var chartFrame = 0;
  var chartWidth = 0;
  function redrawOpenChart() {
    if (chartFrame) return;
    chartFrame = window.requestAnimationFrame(function () {
      chartFrame = 0;
      var canvas = document.getElementById('chart');
      if (!canvas || !selected) return;
      var width = chartBox(canvas).width;
      if (width === chartWidth) return;
      var row = bySymbol(selected);
      if (row) drawChart(row);
    });
  }
  window.addEventListener('orientationchange', redrawOpenChart);
  var detailMore = document.getElementById('detailMore');
  if (detailMore) {
    detailMore.addEventListener('toggle', function () {
      if (detailMore.open) redrawOpenChart();
    });
  }

  function tonePaperStrip() {
    var meta = document.getElementById('paperMeta');
    if (!meta) return;
    var text = meta.textContent || '';
    if (meta.getAttribute('data-tone-src') === text) return;
    meta.setAttribute('data-tone-src', text);
    var lead = text.match(/^([+-]\$[0-9,]+\.\d{2})/);
    var closed = text.match(/closed ([+-]\$[0-9,]+\.\d{2})/);
    meta.replaceChildren();
    var cursor = 0;
    if (lead) {
      meta.appendChild(el('span', lead[1], lead[1].charAt(0) === '+' ? 'is-up' : 'is-down'));
      cursor = lead[1].length;
    }
    if (closed) {
      var at = text.indexOf(closed[0], cursor);
      if (at >= cursor) {
        meta.appendChild(document.createTextNode(text.slice(cursor, at + 'closed '.length)));
        meta.appendChild(el('span', closed[1], closed[1].charAt(0) === '+' ? 'is-up' : 'is-down'));
        cursor = at + closed[0].length;
      }
    }
    meta.appendChild(document.createTextNode(text.slice(cursor)));
  }
  function watchPaperStrip() {
    var meta = document.getElementById('paperMeta');
    if (!meta || meta.getAttribute('data-tone-watch') === '1') return;
    meta.setAttribute('data-tone-watch', '1');
    var painting = false;
    new MutationObserver(function () {
      if (painting) return;
      painting = true;
      tonePaperStrip();
      painting = false;
    }).observe(meta, { childList: true, characterData: true, subtree: true });
    tonePaperStrip();
  }

  watch = readWatch();
  renderWatch();
  whenFirebaseReady(watchAuth);
  watchPaperStrip();
  loadPaperBookNote();
  loadSnapshot();
  setInterval(function () {
    if (!document.hidden) loadSnapshot();
  }, 120000);
})();
