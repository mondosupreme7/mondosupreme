/* Public paper-book view. Reads stocks/paper/ledger.json. Does not write the ledger. */
(function () {
  'use strict';

  var ET = 'America/New_York';
  var dayFormat = new Intl.DateTimeFormat('en-US', {
    timeZone: ET,
    month: 'short',
    day: 'numeric',
    year: 'numeric'
  });
  var whenFormat = new Intl.DateTimeFormat('en-US', {
    timeZone: ET,
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short'
  });
  var TERMINAL = { filled: 1, partial: 1, canceled: 1, cancelled: 1, expired: 1, rejected: 1, closed: 1 };

  function num(value) {
    if (typeof value === 'number' && isFinite(value)) return value;
    if (typeof value === 'string' && value.trim() && isFinite(Number(value))) return Number(value);
    return null;
  }

  function money(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    var body = Math.abs(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return (value < 0 ? '-$' : '$') + body;
  }

  function signedMoney(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    if (value > 0) return '+' + money(value);
    return money(value);
  }

  function signedPct(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    var body = Math.abs(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + '%';
    if (value > 0) return '+' + body;
    if (value < 0) return '-' + body;
    return body;
  }

  function plainPct(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    return value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + '%';
  }

  function formatDay(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
    if (!match) return '';
    /* 16:00 UTC is still the same calendar date in Eastern time. */
    return dayFormat.format(new Date(Date.UTC(+match[1], +match[2] - 1, +match[3], 16, 0, 0)));
  }

  function formatWhen(value) {
    if (!value) return '—';
    var text = String(value);
    if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return formatDay(text);
    var time = Date.parse(text);
    if (!isFinite(time)) return text;
    return whenFormat.format(new Date(time));
  }

  function sharesLabel(value) {
    var count = num(value);
    if (count == null) return '—';
    var text = count.toLocaleString('en-US', { maximumFractionDigits: 4 });
    return text + (count === 1 ? ' share' : ' shares');
  }

  function sideLabel(value) {
    var side = String(value || 'buy').toLowerCase();
    if (side === 'buy' || side === 'long') return 'Buy';
    if (side === 'sell') return 'Sell';
    if (side === 'short') return 'Short';
    if (side === 'cover') return 'Cover';
    return side.charAt(0).toUpperCase() + side.slice(1);
  }

  function sideDown(value) {
    var side = String(value || 'buy').toLowerCase();
    return side === 'sell' || side === 'short';
  }

  function rangeText(low, high, price) {
    if (low != null && high != null) return money(low) + '\u2013' + money(high);
    if (price != null) return money(price);
    return '—';
  }

  function isWorking(order) {
    if (!order || typeof order !== 'object') return false;
    if (num(order.fillPrice) != null || order.filledAt || order.filled === true) return false;
    var status = String(order.status || 'working').toLowerCase();
    return !TERMINAL[status];
  }

  function lastMarkedSession(book) {
    var found = '';
    var events = book && Array.isArray(book.events) ? book.events : [];
    events.forEach(function (event) {
      if (!event || event.type !== 'mark' || !event.session) return;
      var session = String(event.session);
      if (session > found) found = session;
    });
    return found;
  }

  /* Same rule as settlement's is_effectively_working: a cancel stays working
     until its cancelSession has been settled. */
  function isEffectivelyWorking(order, book) {
    if (isWorking(order)) return true;
    if (!order || typeof order !== 'object') return false;
    var status = String(order.status || '').toLowerCase();
    if (status !== 'canceled' && status !== 'cancelled') return false;
    if (!order.cancelSession) return false;
    var marked = lastMarkedSession(book);
    return !marked || marked < String(order.cancelSession);
  }

  function workingLabel(order) {
    var status = String(order.status || 'working').toLowerCase();
    if (!status || status === 'working' || status === 'open' || status === 'pending' || status === 'unfilled' || status === 'live' || status === 'new') {
      return 'Working · unfilled';
    }
    return 'Unfilled · ' + status;
  }

  function recordLabel(order) {
    if (isWorking(order)) return workingLabel(order);
    var status = String(order.status || '').toLowerCase();
    if (status === 'partial') return 'Partial fill';
    if (status === 'canceled' || status === 'cancelled') return 'Canceled · not a fill';
    if (status === 'expired') return 'Expired · not a fill';
    if (status === 'rejected') return 'Rejected · not a fill';
    if (status === 'filled' || num(order.fillPrice) != null || order.filledAt) return 'Filled';
    return status || 'Recorded';
  }

  function orderLog(book) {
    var list = [];
    if (Array.isArray(book.workingOrders)) list = list.concat(book.workingOrders);
    if (Array.isArray(book.orders)) list = list.concat(book.orders);
    var seen = Object.create(null);
    return list.filter(function (order) {
      if (!order || typeof order !== 'object') return false;
      var key = [order.id || '', order.placedAt || order.at || '', order.status || '', order.symbol || '', order.limitPrice || ''].join('|');
      if (seen[key]) return false;
      seen[key] = 1;
      return true;
    });
  }

  function groupOrders(list) {
    var groups = [];
    var index = Object.create(null);
    list.forEach(function (order, i) {
      var id = order.id ? String(order.id) : String(order.symbol || 'order') + '@' + String(order.placedAt || order.at || i);
      if (index[id] == null) {
        index[id] = groups.length;
        groups.push({ id: id, records: [order] });
      } else groups[index[id]].records.push(order);
    });
    return groups;
  }

  /* The ledger is append-only. The last record for an id is the latest status. */
  function latestOrder(group) {
    return group.records[group.records.length - 1];
  }

  function latestOrders(book) {
    return groupOrders(orderLog(book || {})).map(latestOrder);
  }

  function orderOpenRisk(order, book) {
    if (!isEffectivelyWorking(order, book)) return 0;
    var recorded = num(order.riskUsdAtLimit);
    if (recorded != null) return recorded;
    var limit = num(order.limitPrice);
    var stop = num(order.stop);
    var shares = num(order.shares);
    if (limit == null || stop == null || shares == null) return 0;
    var distance = limit - stop;
    if (distance < 0) distance = 0;
    return distance * shares;
  }

  function positionOpenRisk(position) {
    var entry = num(position && position.entryPrice);
    var stop = num(position && position.stop);
    var shares = num(position && position.shares);
    if (entry == null || stop == null || shares == null) return 0;
    var distance = entry - stop;
    if (distance < 0) distance = 0;
    return distance * shares;
  }

  function openRiskOf(book) {
    var total = 0;
    latestOrders(book).forEach(function (order) {
      total += orderOpenRisk(order, book);
    });
    var positions = book && Array.isArray(book.openPositions) ? book.openPositions : [];
    positions.forEach(function (position) {
      total += positionOpenRisk(position);
    });
    return total;
  }

  function tradePnl(trade) {
    var direct = num(trade.realizedPnlUsd);
    if (direct == null) direct = num(trade.pnlUsd);
    if (direct == null) direct = num(trade.realizedPnl);
    if (direct == null) direct = num(trade.pnl);
    if (direct != null) return direct;
    var exit = num(trade.exitPrice);
    var entry = num(trade.entryPrice);
    var shares = num(trade.shares);
    if (exit == null || entry == null || shares == null) return null;
    var diff = sideDown(trade.side) ? entry - exit : exit - entry;
    return diff * shares;
  }

  function tradePct(trade) {
    var direct = num(trade.realizedPnlPct);
    if (direct == null) direct = num(trade.pnlPct);
    if (direct != null) return direct;
    var pnl = tradePnl(trade);
    var entry = num(trade.entryPrice);
    var shares = num(trade.shares);
    if (pnl == null || !entry || !shares) return null;
    return pnl / (entry * shares) * 100;
  }

  function positionPnl(position) {
    var direct = num(position.unrealizedPnlUsd);
    if (direct == null) direct = num(position.unrealizedPnl);
    if (direct != null) return direct;
    var mark = num(position.mark != null ? position.mark : position.last);
    var entry = num(position.entryPrice);
    var shares = num(position.shares);
    if (mark == null || entry == null || shares == null) return null;
    var diff = sideDown(position.side) ? entry - mark : mark - entry;
    return diff * shares;
  }

  function positionPct(position) {
    var direct = num(position.unrealizedPnlPct);
    if (direct != null) return direct;
    var pnl = positionPnl(position);
    var entry = num(position.entryPrice);
    var shares = num(position.shares);
    if (pnl == null || !entry || !shares) return null;
    return pnl / (entry * shares) * 100;
  }

  function resultKind(pnl, reason) {
    var name = String(reason || '').toLowerCase();
    if (name === 'scratch' || pnl === 0) return 'scratch';
    if (pnl != null && pnl < 0) return 'loss';
    if (pnl != null && pnl > 0) return 'win';
    if (name === 'stop' || name === 'stopped') return 'loss';
    if (name === 'target') return 'win';
    return 'scratch';
  }

  function resultLabel(pnl, reason) {
    var name = String(reason || '').toLowerCase();
    if (name === 'scratch' || (pnl === 0 && !name)) return 'Scratch';
    if (name === 'stop' || name === 'stopped') return 'Stopped out';
    if (name === 'target') return 'Target hit';
    if (name === 'time') return 'Time stop';
    if (pnl != null && pnl < 0) return 'Loss';
    if (pnl != null && pnl > 0) return 'Gain';
    if (pnl === 0) return 'Scratch';
    return name ? name.charAt(0).toUpperCase() + name.slice(1) : 'Closed';
  }

  function summarize(book) {
    var account = book && book.account || {};
    var balances = book && book.balances || {};
    var start = num(account.startingCash);
    if (start == null) start = 1000;
    var goal = num(account.goalEquity);
    if (goal == null) goal = 1000000;
    var cash = num(balances.cash);
    var reserved = num(balances.cashReserved);
    var available = num(balances.cashAvailable);
    var marketValue = num(balances.marketValue);
    if (marketValue == null) marketValue = 0;
    var closed = book && Array.isArray(book.closedTrades) ? book.closedTrades : [];
    var realized = 0;
    var wins = 0;
    var losses = 0;
    var scratches = 0;
    var unknown = 0;
    closed.forEach(function (trade) {
      var pnl = tradePnl(trade || {});
      if (pnl == null) {
        unknown += 1;
        return;
      }
      realized += pnl;
      var kind = resultKind(pnl, trade && (trade.exitReason || trade.result));
      if (kind === 'loss') losses += 1;
      else if (kind === 'win') wins += 1;
      else scratches += 1;
    });
    var positions = book && Array.isArray(book.openPositions) ? book.openPositions : [];
    var unrealized = 0;
    positions.forEach(function (position) {
      var pnl = positionPnl(position || {});
      if (pnl != null) unrealized += pnl;
    });
    var equity = num(balances.equity);
    if (equity == null) equity = (cash == null ? start : cash) + marketValue;
    var ordersNow = latestOrders(book || {});
    var workingCount = 0;
    var slotIds = Object.create(null);
    var slotCount = 0;
    positions.forEach(function (position) {
      if (position && position.id) slotIds[String(position.id)] = 1;
      slotCount += 1;
    });
    ordersNow.forEach(function (order) {
      if (!isEffectivelyWorking(order, book)) return;
      workingCount += 1;
      if (order.id && slotIds[String(order.id)]) return;
      if (order.id) slotIds[String(order.id)] = 1;
      slotCount += 1;
    });
    /* Latest status, not balances.openRiskUsd. A stale snapshot still says
       $19.50 after the order has expired. */
    var openRisk = openRiskOf(book || {});
    return {
      start: start,
      goal: goal,
      equity: equity,
      cash: cash == null ? start : cash,
      reserved: reserved == null ? 0 : reserved,
      available: available == null ? (cash == null ? start : cash) : available,
      marketValue: marketValue,
      realized: realized,
      wins: wins,
      losses: losses,
      scratches: scratches,
      unknown: unknown,
      closedCount: closed.length,
      unrealized: unrealized,
      positionCount: positions.length,
      workingCount: workingCount,
      slotCount: slotCount,
      openRisk: openRisk,
      asOf: balances.asOf || account.openedAt || '',
      openedAt: account.openedAt || '',
      markSource: balances.markSource || ''
    };
  }

  function closedBlurb(summary) {
    if (!summary.closedCount) return signedMoney(0) + ' · none yet';
    var bits = [];
    if (summary.wins) bits.push(summary.wins + (summary.wins === 1 ? ' winner' : ' winners'));
    if (summary.losses) bits.push(summary.losses + (summary.losses === 1 ? ' loser' : ' losers'));
    if (summary.scratches) bits.push(summary.scratches + (summary.scratches === 1 ? ' scratch' : ' scratches'));
    if (summary.unknown) bits.push(summary.unknown + ' with P&L missing');
    return signedMoney(summary.realized) + (bits.length ? ' · ' + bits.join(', ') : '');
  }

  function stripMeta(summary) {
    var versus = summary.equity - summary.start;
    var versusText = versus === 0
      ? 'Flat vs ' + money(summary.start) + ' start'
      : signedMoney(versus) + ' vs ' + money(summary.start) + ' start';
    var orders = summary.workingCount === 1
      ? '1 working order'
      : summary.workingCount + ' working orders';
    var fills = summary.positionCount === 0 && summary.closedCount === 0 ? ', no fills' : '';
    var closed = summary.closedCount ? ' · closed ' + signedMoney(summary.realized) : '';
    return versusText + ' · risk ' + money(summary.openRisk) + ' · ' + orders + fills + closed;
  }

  function tone(value) {
    if (typeof value !== 'number' || !isFinite(value) || value === 0) return '';
    return value > 0 ? 'is-up' : 'is-down';
  }

  /* NYSE sessions, matching scripts/paper_settlement.py. Weekdays except full-day
     closures. A shortened session still counts. The baseline date is not a step. */
  var SESSION_CLOSE_MINUTES = 16 * 60 + 30;

  function utcDate(year, month, day) {
    return new Date(Date.UTC(year, month - 1, day));
  }

  function isoDate(date) {
    var month = date.getUTCMonth() + 1;
    var day = date.getUTCDate();
    return date.getUTCFullYear() + '-' + (month < 10 ? '0' : '') + month + '-' + (day < 10 ? '0' : '') + day;
  }

  function addUtcDays(date, days) {
    return new Date(date.getTime() + days * 86400000);
  }

  function parseISODate(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
    if (!match) return null;
    return utcDate(+match[1], +match[2], +match[3]);
  }

  function pyWeekday(date) {
    return (date.getUTCDay() + 6) % 7;
  }

  function nthWeekday(year, month, weekday, n) {
    var first = utcDate(year, month, 1);
    var offset = (weekday - pyWeekday(first) + 7) % 7;
    return addUtcDays(first, offset + 7 * (n - 1));
  }

  function lastWeekday(year, month, weekday) {
    var probe = month === 12 ? utcDate(year + 1, 1, 1) : utcDate(year, month + 1, 1);
    probe = addUtcDays(probe, -1);
    return addUtcDays(probe, -((pyWeekday(probe) - weekday + 7) % 7));
  }

  function easterSunday(year) {
    var a = year % 19;
    var b = Math.floor(year / 100);
    var c = year % 100;
    var d = Math.floor(b / 4);
    var e = b % 4;
    var f = Math.floor((b + 8) / 25);
    var g = Math.floor((b - f + 1) / 3);
    var h = (19 * a + b - d - g + 15) % 30;
    var i = Math.floor(c / 4);
    var k = c % 4;
    var ell = (32 + 2 * e + 2 * i - h - k) % 7;
    var m = Math.floor((a + 11 * h + 22 * ell) / 451);
    var month = Math.floor((h + ell - 7 * m + 114) / 31);
    var day = ((h + ell - 7 * m + 114) % 31) + 1;
    return utcDate(year, month, day);
  }

  function observedFixed(year, month, day) {
    var raw = utcDate(year, month, day);
    var weekday = pyWeekday(raw);
    if (weekday === 5) return addUtcDays(raw, -1);
    if (weekday === 6) return addUtcDays(raw, 1);
    return raw;
  }

  function nyseClosureSet(year) {
    var closed = Object.create(null);
    function add(date) { closed[isoDate(date)] = 1; }
    var newYear = utcDate(year, 1, 1);
    if (pyWeekday(newYear) !== 5) add(observedFixed(year, 1, 1));
    add(nthWeekday(year, 1, 0, 3));
    add(nthWeekday(year, 2, 0, 3));
    add(addUtcDays(easterSunday(year), -2));
    add(lastWeekday(year, 5, 0));
    add(observedFixed(year, 6, 19));
    add(observedFixed(year, 7, 4));
    add(nthWeekday(year, 9, 0, 1));
    add(nthWeekday(year, 11, 3, 4));
    add(observedFixed(year, 12, 25));
    return closed;
  }

  var closureCache = Object.create(null);

  function nyseClosures(year) {
    return Object.keys(nyseClosureSet(year)).sort();
  }

  function isNyseSession(date) {
    if (pyWeekday(date) >= 5) return false;
    var year = date.getUTCFullYear();
    if (!closureCache[year]) closureCache[year] = nyseClosureSet(year);
    return !closureCache[year][isoDate(date)];
  }

  function isEarlyClose(date) {
    if (!isNyseSession(date)) return false;
    var year = date.getUTCFullYear();
    var friday = addUtcDays(nthWeekday(year, 11, 3, 4), 1);
    var key = isoDate(date);
    return key === isoDate(friday) || key === isoDate(utcDate(year, 7, 3)) || key === isoDate(utcDate(year, 12, 24));
  }

  function etParts(iso) {
    var time = Date.parse(iso || '');
    if (!Number.isFinite(time)) return null;
    var bit = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    }).formatToParts(new Date(time)).forEach(function (part) {
      if (part.type !== 'literal') bit[part.type] = part.value;
    });
    if (!bit.year || !bit.month || !bit.day || bit.hour == null || bit.minute == null) return null;
    return { date: bit.year + '-' + bit.month + '-' + bit.day, minutes: (+bit.hour) * 60 + (+bit.minute) };
  }

  /* Last NYSE session whose close is at or before the timestamp. Weekends and full-day closures are not sessions. */
  function sessionOf(iso) {
    var stamp = etParts(iso);
    var date = stamp && parseISODate(stamp.date);
    var guard = 0;
    while (date && guard < 12) {
      if (isNyseSession(date)) {
        var key = isoDate(date);
        var closeAt = isEarlyClose(date) ? 13 * 60 : 16 * 60;
        if (key !== stamp.date || stamp.minutes >= closeAt) return key;
      }
      date = addUtcDays(date, -1);
      guard += 1;
    }
    return '';
  }

  /* Sessions strictly after the price session, through today. One session is still current. */
  function sessionsAfter(sessionIso, todayIso) {
    var start = parseISODate(sessionIso);
    var end = parseISODate(todayIso);
    if (!start || !end) return 0;
    var count = 0;
    var probe = addUtcDays(start, 1);
    var guard = 0;
    while (probe.getTime() <= end.getTime() && guard < 30) {
      if (isNyseSession(probe)) count += 1;
      probe = addUtcDays(probe, 1);
      guard += 1;
    }
    return count;
  }

  function stretchSessionDates(startDate, targetDate) {
    var start = parseISODate(startDate);
    var end = parseISODate(targetDate);
    if (!start || !end) return [];
    var days = [];
    var probe = addUtcDays(start, 1);
    while (probe.getTime() <= end.getTime()) {
      if (isNyseSession(probe)) days.push(isoDate(probe));
      probe = addUtcDays(probe, 1);
    }
    return days;
  }

  function readGoal(book) {
    var goal = book && book.goal;
    if (!goal || typeof goal !== 'object') return null;
    var startDate = String(goal.startDate || '');
    var targetDate = String(goal.targetDate || '');
    var baseline = num(goal.baselineEquity);
    if (!(baseline > 0)) baseline = num(goal.startEquity);
    var target = num(goal.target);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(startDate) || !/^\d{4}-\d{2}-\d{2}$/.test(targetDate)) return null;
    if (!(baseline > 0) || !(target > baseline)) return null;
    return {
      startDate: startDate,
      targetDate: targetDate,
      baseline: baseline,
      target: target,
      note: goal.note ? String(goal.note) : ''
    };
  }

  function goalPending(book) {
    var goal = book && book.goal;
    if (!goal || typeof goal !== 'object' || readGoal(book)) return null;
    var target = num(goal.target);
    if (!(target > 0)) return null;
    if (String(goal.status || '') === 'pending' || (!goal.startDate && !goal.targetDate)) {
      return { target: target };
    }
    return null;
  }

  function pendingStretchLine(target) {
    var amount = Math.round(Number(target));
    if (!isFinite(amount) || amount <= 0) amount = 1000000;
    return 'Stretch goal: $' + amount.toLocaleString('en-US') + ', starts at first trade';
  }

  function easternClock(now) {
    var fmt = new Intl.DateTimeFormat('en-US', {
      timeZone: ET,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23'
    });
    var bag = {};
    fmt.formatToParts(now).forEach(function (part) {
      bag[part.type] = part.value;
    });
    return {
      date: bag.year + '-' + bag.month + '-' + bag.day,
      minutes: (Number(bag.hour) * 60) + Number(bag.minute)
    };
  }

  function formatMultiple(value) {
    if (typeof value !== 'number' || !isFinite(value) || value <= 0) return '\u2014';
    var rounded = Math.round(value * 1000) / 1000;
    return rounded.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 }) + '\u00d7';
  }

  function formatGainPct(multiple) {
    if (typeof multiple !== 'number' || !isFinite(multiple)) return '\u2014';
    var pct = Math.round((multiple - 1) * 1000) / 10;
    return pct.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
  }

  function stretchPace(goal, equity, now) {
    var normalized = goal && goal.startDate && num(goal.baseline) > 0 && num(goal.target) > num(goal.baseline);
    var spec = normalized ? goal : readGoal({ goal: goal });
    if (!spec) return null;
    var sessions = stretchSessionDates(spec.startDate, spec.targetDate);
    var total = sessions.length;
    var multiple = total > 0 ? Math.pow(spec.target / spec.baseline, 1 / total) : null;
    var clock = easternClock(now instanceof Date ? now : new Date());
    var today = clock.date;
    var elapsed = 0;
    var due = 0;
    var dueSession = '';
    sessions.forEach(function (day) {
      if (day < today || (day === today && clock.minutes >= SESSION_CLOSE_MINUTES)) elapsed += 1;
      if (day <= today) {
        due += 1;
        dueSession = day;
      }
    });
    var left = total - elapsed;
    var paceEquity = spec.baseline;
    if (multiple != null && due > 0) {
      paceEquity = due >= total ? spec.target : spec.baseline * Math.pow(spec.target / spec.baseline, due / total);
    }
    var gapUsd = typeof equity === 'number' && isFinite(equity) ? equity - paceEquity : null;
    var gapPct = gapUsd != null && paceEquity ? (gapUsd / paceEquity) * 100 : null;
    var required = null;
    if (left > 0 && typeof equity === 'number' && equity > 0 && spec.target > 0) {
      required = Math.pow(spec.target / equity, 1 / left);
    }
    var paceNote = 'Pace line for the baseline.';
    if (today <= spec.startDate) {
      paceNote = 'Today is the baseline. The pace line stays at the starting equity until the next session.';
    } else if (dueSession && dueSession === today && clock.minutes < SESSION_CLOSE_MINUTES) {
      paceNote = 'Due by the ' + formatDay(today) + ' close.';
    } else if (dueSession) {
      paceNote = 'Through the ' + formatDay(dueSession) + ' close.';
    }
    return {
      startDate: spec.startDate,
      targetDate: spec.targetDate,
      baseline: spec.baseline,
      target: spec.target,
      sessions: sessions,
      sessionCount: total,
      multiple: multiple,
      elapsed: elapsed,
      left: left,
      due: due,
      dueSession: dueSession,
      today: today,
      paceEquity: paceEquity,
      gapUsd: gapUsd,
      gapPct: gapPct,
      requiredMultiple: required,
      paceNote: paceNote
    };
  }

  function stretchWarning(pace) {
    var tail = ' Paper trading only. Informational, not financial advice, and not a performance claim. Swing rules are not loosened to chase it.';
    if (!pace || !(pace.sessionCount > 0) || !(pace.multiple > 0)) {
      return 'This is an extreme stretch goal. It is very unlikely to be reached.' + tail;
    }
    var about = Math.round((pace.multiple - 1) * 100);
    return 'This is an extreme stretch goal. It is very unlikely to be reached. It needs about '
      + about + '% compounded every trading session ('
      + formatMultiple(pace.multiple) + ' a session) across '
      + pace.sessionCount + ' NYSE sessions after '
      + formatDay(pace.startDate) + ' through '
      + formatDay(pace.targetDate)
      + '. The pace uses those sessions, not calendar days.'
      + tail;
  }

  function reasonFromExit(reason) {
    var name = String(reason || '').toLowerCase();
    if (name === 'stop' || name === 'stopped') return 'Stop.';
    if (name === 'target') return 'Target.';
    if (name === 'time') return 'Time stop. Not a stop and not a target.';
    if (name === 'scratch') return 'Scratch.';
    if (!name) return 'Closed.';
    return name.charAt(0).toUpperCase() + name.slice(1) + '.';
  }

  function centsOf(value) {
    var number = Number(value);
    if (!isFinite(number)) return 0;
    return Math.round(number * 100 + (number >= 0 ? 1e-8 : -1e-8));
  }

  function pctNumber(partCents, wholeCents) {
    if (!wholeCents) return 0;
    return Math.round((partCents / wholeCents) * 10000) / 100;
  }

  function bandNumber(value, fallback) {
    var number = Number(value);
    if (!isFinite(number) || number <= 0) return fallback;
    return number;
  }

  function sessionDay(session) {
    if (session == null || session === '') return null;
    return String(session).slice(0, 10);
  }

  function usePriorRisk(rules, session) {
    var day = sessionDay(session);
    var start = rules && rules.sizingEffectiveFrom ? String(rules.sizingEffectiveFrom).slice(0, 10) : '';
    return !!(day && start && day < start);
  }

  function paperRiskBand(rules, session) {
    rules = rules && typeof rules === 'object' ? rules : {};
    var prior = usePriorRisk(rules, session);
    var minimum = prior
      ? (rules.priorMinRiskPerTradePct != null ? bandNumber(rules.priorMinRiskPerTradePct, null) : null)
      : (rules.minRiskPerTradePct != null ? bandNumber(rules.minRiskPerTradePct, null) : null);
    if (minimum == null) minimum = bandNumber(prior ? rules.priorRiskPerTradePct : rules.riskPerTradePct, null);
    var maximum = bandNumber(prior ? rules.priorMaxRiskPerTradePct : rules.maxRiskPerTradePct, minimum);
    if (minimum == null) minimum = 0;
    if (maximum == null) maximum = minimum;
    if (maximum < minimum) maximum = minimum;
    if (minimum > 100) minimum = 100;
    if (maximum > 100) maximum = 100;
    return { min: minimum, max: maximum };
  }

  function swingStrength(score) {
    var value = Number(score);
    if (!isFinite(value)) return 0;
    if (value <= 36) return 0;
    if (value >= 100) return 1;
    return (value - 36) / 64;
  }

  function roundPct(value) {
    return Math.round(Number(value) * 100) / 100;
  }

  function sizeReason(sized) {
    if (!sized.shares) {
      if (sized.cappedByCash) {
        return 'No shares. One share would cost more than the available cash. Cash only, no leverage.';
      }
      return 'No shares. The risk budget does not buy one share at this stop distance.';
    }
    var text = 'Paper size. Target risk '
      + Number(sized.riskTargetPct).toFixed(2) + '% of equity, '
      + sized.shares + ' shares, '
      + Number(sized.riskPct).toFixed(2) + '% actually at risk, '
      + Number(sized.bookPct).toFixed(2) + '% of the book.';
    if (sized.cappedByBook) text += ' Capped at 100% of the book. No margin.';
    else if (sized.cappedByCash) text += ' Capped by available cash.';
    return text;
  }

  function sizePaperOrder(options) {
    options = options || {};
    var rules = options.rules;
    if (!rules && root.PAPER_LEDGER && root.PAPER_LEDGER.rules) rules = root.PAPER_LEDGER.rules;
    var band;
    if (options.minPct != null || options.maxPct != null) {
      band = paperRiskBand({
        minRiskPerTradePct: options.minPct,
        maxRiskPerTradePct: options.maxPct,
        riskPerTradePct: options.minPct
      });
    } else if (rules) {
      band = paperRiskBand(rules, options.session);
    } else if (!options.session && root.PAPER_LEDGER && root.PAPER_LEDGER.riskBand) {
      band = root.PAPER_LEDGER.riskBand;
    } else {
      band = paperRiskBand({});
    }
    var strength = options.strength;
    if (strength == null && options.score != null) strength = swingStrength(options.score);
    if (strength == null || !isFinite(Number(strength))) strength = 0;
    strength = Math.min(1, Math.max(0, Number(strength)));
    var target = roundPct(band.min + (band.max - band.min) * strength);
    var entryCents = centsOf(options.entry);
    var stopCents = centsOf(options.stop);
    var equityCents = centsOf(options.equity);
    var cashCents = centsOf(options.cash == null ? 0 : options.cash);
    var distance = entryCents - stopCents;
    var sized = {
      shares: 0,
      riskTargetPct: target,
      riskPct: 0,
      riskUsd: 0,
      bookPct: 0,
      notional: 0,
      cappedByCash: false,
      cappedByBook: false
    };
    if (entryCents <= 0 || distance <= 0 || equityCents <= 0) {
      sized.reason = 'No shares. The entry has to be above the stop, and the book has to have equity.';
      return sized;
    }
    var riskBudget = Math.round(equityCents * target / 100);
    var rawShares = Math.floor(riskBudget / distance);
    var cashShares = cashCents > 0 ? Math.floor(cashCents / entryCents) : 0;
    var bookShares = Math.floor(equityCents / entryCents);
    var shares = rawShares;
    var cappedCash = shares > cashShares;
    if (cappedCash) shares = cashShares;
    var cappedBook = shares >= bookShares && rawShares >= bookShares && bookShares > 0;
    if (shares > bookShares) shares = bookShares;
    if (shares < 0) shares = 0;
    var riskCents = shares * distance;
    var notional = shares * entryCents;
    sized.shares = shares;
    sized.riskPct = shares ? pctNumber(riskCents, equityCents) : 0;
    sized.riskUsd = riskCents / 100;
    sized.bookPct = shares ? pctNumber(notional, equityCents) : 0;
    sized.notional = notional / 100;
    sized.cappedByCash = cappedCash;
    sized.cappedByBook = cappedBook;
    sized.reason = sizeReason(sized);
    return sized;
  }

  function regimePct(value) {
    var rounded = Math.round(Math.abs(Number(value)) * 10) / 10;
    var text = rounded.toFixed(1);
    if (text.slice(-2) === '.0') text = text.slice(0, -2);
    return text;
  }

  function regimeBuilt(symbol, vs, blocked) {
    var name = symbol || 'SPY';
    var sentence = vs < 0
      ? name + ' is ' + regimePct(vs) + '% under its 200-day.'
      : (vs > 0
        ? name + ' is ' + regimePct(vs) + '% above its 200-day.'
        : name + ' is even with its 200-day.');
    return blocked ? 'No new trades: ' + sentence : sentence;
  }

  function regimeNumber(value) {
    return typeof value === 'number' && isFinite(value) ? value : null;
  }

  /* A published count wins. One close at or under the average means none of
     the two required closes are in hand. A close above, with no earlier
     closes in the snapshot, is not turned into a count. */
  function closesTowardUnlock(regime, vs) {
    var keys = ['closesAbove200', 'closesAbove', 'aboveCloses', 'closesDone'];
    var i;
    for (i = 0; i < keys.length; i++) {
      var count = regime ? regimeNumber(regime[keys[i]]) : null;
      if (count != null && count >= 0) return Math.min(2, Math.floor(count));
    }
    if (vs != null && vs <= 0) return 0;
    return null;
  }

  function unlockLine(name, vs, price, done) {
    var level = null;
    var gap = null;
    if (price != null && price > 0) {
      var denom = 1 + vs / 100;
      if (denom) {
        level = price / denom;
        gap = price - level;
      }
    }
    var place = name + ' is ';
    if (gap != null && level != null) {
      place += money(Math.abs(gap)) + ' (' + regimePct(vs) + '%) '
        + (vs < 0 ? 'under' : (vs > 0 ? 'above' : 'from'))
        + ' its 200-day at ' + money(level);
    } else if (vs < 0) {
      place += regimePct(vs) + '% under its 200-day';
    } else if (vs > 0) {
      place += regimePct(vs) + '% above its 200-day';
    } else {
      place += 'even with its 200-day';
    }
    var line = 'No new trades: ' + place + '. Two closes above it, with credit spreads and RSP confirming.';
    if (done != null) line += ' ' + done + ' of 2 closes.';
    return line;
  }

  /* The stored note stays the fallback. While new trades are blocked, the
     banner is rebuilt from the snapshot's price and 200-day distance. */
  function regimeNote(snapshot) {
    var regime = snapshot && snapshot.regime && typeof snapshot.regime === 'object' && !Array.isArray(snapshot.regime)
      ? snapshot.regime
      : null;
    var market = snapshot && snapshot.market && typeof snapshot.market === 'object' ? snapshot.market : null;
    var vs = regime ? regimeNumber(regime.vsSma200) : null;
    if (vs == null && market) vs = regimeNumber(market.vsSma200);
    var price = market ? regimeNumber(market.price) : null;
    if (price == null && regime) price = regimeNumber(regime.price);
    var symbol = (regime && regime.symbol) || (market && market.symbol) || 'SPY';
    var blocked = !!(regime && (regime.newEntriesBlocked === true || (regime.newEntriesBlocked == null && vs != null && vs < 0)));
    if (blocked && vs != null) return unlockLine(symbol, vs, price, closesTowardUnlock(regime, vs));
    if (regime) {
      var note = typeof regime.note === 'string' ? regime.note.trim() : '';
      if (note) return note;
      if (vs != null) return regimeBuilt(symbol, vs, false);
      if (regime.newEntriesBlocked === true) return 'No new trades.';
    }
    if (vs == null) return '';
    if (vs < 0) return symbol + ' is under its 200-day, so this pass does not name a top stock to watch.';
    var signed = (vs > 0 ? '+' : '') + vs.toFixed(1) + '%';
    return symbol + ' is ' + signed + ' versus its 200-day.';
  }

  function sizingWarning(band) {
    if (!band || band.min == null || band.max == null) {
      return 'Each new paper trade risks the percent stored on the paper book, sized by the stop distance and capped by available cash. Cash only. Paper only. Informational, not financial advice.';
    }
    if (Number(band.min) === Number(band.max)) {
      return 'Each new paper trade risks ' + Number(band.min) + '% of equity, sized by the stop distance and capped by available cash. Cash only. No leverage. Paper only. Informational, not financial advice.';
    }
    var minText = Number(band.min).toString();
    var maxText = Number(band.max).toString();
    return 'Each new trade risks ' + minText + '% or more of the paper book, sized by the stop distance and capped by cash. Stronger setups may risk up to '
      + maxText + '%. This is a very aggressive, high-variance setting for a stretch goal. A few losses in a row can cut the book sharply. Paper only. Informational, not financial advice.';
  }

  function recordRiskPct(record) {
    if (!record) return null;
    if (num(record.riskPctAtLimit) != null) return num(record.riskPctAtLimit);
    if (num(record.riskPct) != null) return num(record.riskPct);
    return null;
  }

  function recordRiskUsd(record) {
    if (!record) return null;
    if (num(record.riskUsdAtLimit) != null) return num(record.riskUsdAtLimit);
    if (num(record.riskUsd) != null) return num(record.riskUsd);
    return null;
  }

  function recordBookPct(record) {
    if (!record) return null;
    if (num(record.bookPctAtEntry) != null) return num(record.bookPctAtEntry);
    if (num(record.bookPct) != null) return num(record.bookPct);
    return null;
  }

  function orderById(book, id) {
    var found = null;
    groupOrders(orderLog(book || {})).forEach(function (group) {
      if (group.id === String(id || '')) found = latestOrder(group);
    });
    return found;
  }

  function tradeLogRows(book) {
    var rows = [];
    var seen = Object.create(null);
    var closed = book && Array.isArray(book.closedTrades) ? book.closedTrades : [];
    closed.forEach(function (trade) {
      if (!trade || typeof trade !== 'object') return;
      if (trade.id) seen[String(trade.id)] = 1;
      var pnl = tradePnl(trade);
      var prior = orderById(book, trade.id);
      rows.push({
        id: trade.id ? String(trade.id) : '',
        symbol: trade.symbol || '',
        state: 'closed',
        tone: pnl == null || pnl === 0 ? 'neutral' : (pnl > 0 ? 'up' : 'down'),
        status: pnl == null ? 'Closed' : (pnl > 0 ? 'Gain' : (pnl < 0 ? 'Loss' : 'Scratch')),
        entryAt: trade.entryAt || '',
        exitAt: trade.exitAt || trade.closedAt || '',
        shares: num(trade.shares),
        bookPct: recordBookPct(trade),
        riskPct: recordRiskPct(trade) != null ? recordRiskPct(trade) : recordRiskPct(prior),
        riskUsd: recordRiskUsd(trade) != null ? recordRiskUsd(trade) : recordRiskUsd(prior),
        fill: num(trade.entryPrice),
        stop: num(trade.stop),
        target: num(trade.target),
        resultUsd: pnl,
        resultPct: tradePct(trade),
        balanceAfter: num(trade.balanceAfter != null ? trade.balanceAfter : trade.equityAfter),
        reason: trade.reason ? String(trade.reason) : reasonFromExit(trade.exitReason || trade.result)
      });
    });
    var positions = book && Array.isArray(book.openPositions) ? book.openPositions : [];
    positions.forEach(function (position) {
      if (!position || typeof position !== 'object') return;
      if (position.id) seen[String(position.id)] = 1;
      var openedFrom = orderById(book, position.id);
      rows.push({
        id: position.id ? String(position.id) : '',
        symbol: position.symbol || '',
        state: 'open',
        tone: 'neutral',
        status: 'Open',
        entryAt: position.entryAt || position.filledAt || '',
        exitAt: '',
        shares: num(position.shares),
        bookPct: recordBookPct(position),
        riskPct: recordRiskPct(position) != null ? recordRiskPct(position) : recordRiskPct(openedFrom),
        riskUsd: recordRiskUsd(position) != null ? recordRiskUsd(position) : recordRiskUsd(openedFrom),
        fill: num(position.entryPrice),
        stop: num(position.stop),
        target: num(position.target),
        resultUsd: null,
        resultPct: null,
        balanceAfter: null,
        reason: 'Open. No result until the position exits.'
      });
    });
    groupOrders(orderLog(book || {})).forEach(function (group) {
      if (seen[group.id]) return;
      var order = latestOrder(group);
      var status = String(order.status || 'working').toLowerCase();
      var working = isEffectivelyWorking(order, book);
      var label = working ? 'Working \u00b7 unfilled' : recordLabel(order);
      var ended = '';
      var reason = order.reason ? String(order.reason) : '';
      if (working) {
        reason = reason || 'Working order. Not a fill, and no shares are held.';
      } else if (status === 'expired') {
        ended = order.at || order.expiredOn || '';
        reason = reason || 'Expired unfilled. Not a fill.';
      } else if (status === 'canceled' || status === 'cancelled') {
        ended = order.at || '';
        reason = reason || 'Canceled. Not a fill.';
      } else if (status === 'rejected') {
        ended = order.at || '';
        reason = reason || 'Rejected. Not a fill.';
      } else {
        reason = reason || label;
      }
      rows.push({
        id: group.id,
        symbol: order.symbol || '',
        state: working ? 'working' : 'order',
        tone: 'neutral',
        status: label,
        entryAt: order.placedAt || order.at || '',
        exitAt: ended,
        shares: num(order.shares),
        bookPct: recordBookPct(order),
        riskPct: recordRiskPct(order),
        riskUsd: recordRiskUsd(order),
        fill: null,
        limit: num(order.limitPrice),
        entryLow: num(order.entryLow),
        entryHigh: num(order.entryHigh),
        entryPrice: num(order.entryPrice),
        stop: num(order.stop),
        target: num(order.target),
        resultUsd: null,
        resultPct: null,
        balanceAfter: null,
        reason: reason
      });
    });
    rows.sort(function (a, b) {
      var ae = String(a.entryAt || '');
      var be = String(b.entryAt || '');
      if (ae < be) return -1;
      if (ae > be) return 1;
      return String(a.symbol).localeCompare(String(b.symbol));
    });
    return rows;
  }

  /* Expired-order ledger rows are recognized only from fields already on the
     entry: type expiry/expired, status expired, or a non-empty expiredOn.
     A placement line or a daily mark stays in the main ledger. */
  function isExpiredLedgerEntry(event) {
    if (!event || typeof event !== 'object') return false;
    var type = String(event.type || '').toLowerCase();
    if (type === 'expiry' || type === 'expired') return true;
    var status = String(event.status || '').toLowerCase();
    if (status === 'expired') return true;
    return event.expiredOn != null && String(event.expiredOn).trim() !== '';
  }

  function partitionLedger(events) {
    if (!Array.isArray(events)) return null;
    var main = [];
    var expired = [];
    events.forEach(function (event) {
      if (isExpiredLedgerEntry(event)) expired.push(event);
      else main.push(event);
    });
    return { main: main, expired: expired };
  }

  function ledgerHeading(events) {
    var parts = partitionLedger(events);
    if (!parts) return 'Ledger';
    var count = parts.main.length;
    return 'Ledger (' + count + (count === 1 ? ' entry)' : ' entries)');
  }

  function expiredOrderHeading(events) {
    var parts = partitionLedger(events);
    if (!parts || !parts.expired.length) return '';
    var count = parts.expired.length;
    return (count === 1 ? 'Expired order' : 'Expired orders') + ' (' + count + ')';
  }

  /* Order cards outside the expired disclosure. Expired and canceled orders
     stay out of that list. Open positions, closed trades, and working orders stay in. */
  function hidesOrderCard(record) {
    if (!record || typeof record !== 'object') return false;
    if (record.state === 'open' || record.state === 'closed' || record.state === 'working') return false;
    var status = String(record.status || '').toLowerCase();
    if (status === 'expired' || status === 'canceled' || status === 'cancelled') return true;
    if (status.indexOf('expired') === 0 || status.indexOf('canceled') === 0 || status.indexOf('cancelled') === 0) return true;
    return record.expiredOn != null && String(record.expiredOn).trim() !== '';
  }

  var root = typeof globalThis !== 'undefined' ? globalThis : this;
  root.PAPER_LEDGER = {
    summarize: summarize,
    stripMeta: stripMeta,
    closedBlurb: closedBlurb,
    isWorking: isWorking,
    isEffectivelyWorking: isEffectivelyWorking,
    workingLabel: workingLabel,
    formatWhen: formatWhen,
    formatDay: formatDay,
    money: money,
    signedMoney: signedMoney,
    tradePnl: tradePnl,
    positionPnl: positionPnl,
    orderLog: orderLog,
    groupOrders: groupOrders,
    readGoal: readGoal,
    goalPending: goalPending,
    pendingStretchLine: pendingStretchLine,
    nyseClosures: nyseClosures,
    sessionOf: sessionOf,
    sessionsAfter: sessionsAfter,
    etParts: etParts,
    stretchSessionDates: stretchSessionDates,
    stretchPace: stretchPace,
    stretchWarning: stretchWarning,
    regimeNote: regimeNote,
    formatMultiple: formatMultiple,
    formatGainPct: formatGainPct,
    tradeLogRows: tradeLogRows,
    isExpiredLedgerEntry: isExpiredLedgerEntry,
    ledgerHeading: ledgerHeading,
    expiredOrderHeading: expiredOrderHeading,
    hidesOrderCard: hidesOrderCard,
    paperRiskBand: paperRiskBand,
    swingStrength: swingStrength,
    sizePaperOrder: sizePaperOrder,
    sizingWarning: sizingWarning
  };

  if (typeof document === 'undefined') return;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  var swotSerial = Object.create(null);

  function resetSwotIds() {
    swotSerial = Object.create(null);
  }

  function swotDomId(symbol, scope) {
    var key = (scope || 'card') + ':' + symbol;
    var seen = swotSerial[key] || 0;
    swotSerial[key] = seen + 1;
    var id = 'swot-' + (scope ? scope + '-' : '') + symbol;
    return id + (seen ? '-' + (seen + 1) : '');
  }

  function addSwot(card, title, symbol, scope) {
    if (!symbol || !title || !window.MONDO_SWOT) return;
    var swotId = swotDomId(symbol, scope);
    var jump = document.createElement('a');
    jump.className = 'paper-swot-link';
    jump.href = '#' + swotId;
    jump.textContent = 'SWOT';
    jump.hidden = true;
    title.appendChild(jump);
    var slot = el('div', 'swot-slot');
    card.appendChild(slot);
    window.MONDO_SWOT.mount(slot, symbol, {
      id: swotId,
      stateKey: 'paper:' + swotId,
      level: 4,
      onReady: function (node) {
        jump.hidden = false;
        jump.addEventListener('click', function () {
          var details = node.querySelector('.swot-card');
          if (details) details.open = true;
        });
      }
    });
  }

  function timeNode(value) {
    var node = el('time', '', formatWhen(value));
    if (value) node.setAttribute('datetime', String(value));
    return node;
  }

  function levelClass(label) {
    var name = String(label || '').replace(/\s+/g, ' ').trim().toLowerCase();
    if (name === 'entry' || name === 'buy zone' || name === 'limit' || name === 'entry/limit') return 'is-entry';
    if (name === 'stop') return 'is-stop';
    if (name === 'target') return 'is-target';
    return '';
  }

  function dl(rows) {
    var list = el('dl', 'paper-dl');
    rows.forEach(function (row) {
      if (!row) return;
      var wrap = el('div');
      var kind = levelClass(row[0]);
      if (kind) wrap.classList.add(kind);
      wrap.appendChild(el('dt', '', row[0]));
      var dd = el('dd', row[2] || '');
      if (row[1] && row[1].nodeType) dd.appendChild(row[1]);
      else dd.textContent = row[1] == null || row[1] === '' ? '—' : String(row[1]);
      wrap.appendChild(dd);
      list.appendChild(wrap);
    });
    return list;
  }

  function badge(text, kind) {
    return el('span', 'paper-badge is-' + kind, text);
  }

  function stat(label, value, className) {
    var node = el('p', 'paper-stat' + (className ? ' ' + className : ''));
    node.appendChild(el('span', '', label));
    node.appendChild(el('b', '', value));
    return node;
  }

  function orderRows(order) {
    var zone = rangeText(num(order.buyZoneLow), num(order.buyZoneHigh), null);
    var limit = num(order.limitPrice);
    var entry = limit != null ? money(limit) : rangeText(num(order.entryLow), num(order.entryHigh), num(order.entryPrice));
    var target = money(num(order.target));
    if (order.targetLabel) target += ' (' + order.targetLabel + ')';
    var rows = [
      ['Side', sideLabel(order.side)],
      ['Shares', sharesLabel(order.shares)],
      [limit != null ? 'Limit' : 'Entry', entry],
      zone !== '—' ? ['Buy zone', zone] : null,
      ['Stop', money(num(order.stop))],
      ['Target', target],
      ['Reserved cash', money(num(order.reservedCash))],
      ['Risk if filled at the limit', order.riskUsdAtLimit != null
        ? money(num(order.riskUsdAtLimit)) + (order.riskPctAtLimit != null ? ' (' + plainPct(num(order.riskPctAtLimit)) + ')' : '')
        : '—'],
      ['Placed', timeNode(order.placedAt || order.at)],
      ['First eligible session', formatDay(order.firstEligibleSession) || '—']
    ];
    return rows;
  }

  function renderOrder(group, book) {
    var current = latestOrder(group);
    var working = isEffectivelyWorking(current, book);
    var card = el('article', 'paper-card');
    var title = el('h3');
    title.appendChild(document.createTextNode(current.symbol || 'Order'));
    var label = working ? workingLabel(current) : recordLabel(current);
    var kind = working ? 'working' : (label.indexOf('Filled') !== -1 || label.indexOf('Partial') === 0 ? 'filled' : 'scratch');
    title.appendChild(badge(label, kind));
    card.appendChild(title);
    if (current.name) card.appendChild(el('p', 'paper-sub', current.name));
    card.appendChild(dl(orderRows(current)));
    var callout = el('p', 'paper-callout');
    if (working) {
      var close = num(current.signalClose);
      callout.textContent = 'Working order. Not a fill. No shares are held.'
        + (close != null ? ' Last close was ' + money(close) + ', so this limit is still working.' : '');
    } else {
      callout.textContent = recordLabel(current) + '.';
    }
    card.appendChild(callout);
    if (group.records.length > 1) {
      var history = el('ol', 'paper-history');
      group.records.forEach(function (record) {
        var item = el('li');
        item.appendChild(timeNode(record.placedAt || record.at || record.filledAt));
        item.appendChild(document.createTextNode(' · ' + recordLabel(record)));
        history.appendChild(item);
      });
      card.appendChild(history);
    }
    var extra = [];
    if (current.rewardRisk != null) extra.push(['Reward to risk', Number(current.rewardRisk).toLocaleString('en-US', { maximumFractionDigits: 2 }) + ' to 1']);
    if (current.swingScore != null) extra.push(['Swing score', String(current.swingScore)]);
    if (current.paramVersion) extra.push(['Parameter version', String(current.paramVersion)]);
    if (current.signalDate) extra.push(['Signal date', formatDay(current.signalDate) || String(current.signalDate)]);
    if (current.sector) extra.push(['Sector', String(current.sector)]);
    if (current.note) extra.push(['Note', String(current.note)]);
    if (extra.length) {
      var details = el('details', 'paper-details');
      details.appendChild(el('summary', '', 'Setup notes'));
      details.appendChild(dl(extra));
      card.appendChild(details);
    }
    addSwot(card, title, current.symbol);
    return card;
  }

  function renderPosition(position) {
    var pnl = positionPnl(position);
    var pct = positionPct(position);
    var card = el('article', 'paper-card');
    var title = el('h3');
    title.appendChild(document.createTextNode(position.symbol || 'Position'));
    title.appendChild(badge('Open', 'working'));
    card.appendChild(title);
    var entry = rangeText(num(position.entryLow), num(position.entryHigh), num(position.entryPrice));
    card.appendChild(dl([
      ['When', timeNode(position.entryAt || position.openedAt || position.at)],
      ['Side', sideLabel(position.side)],
      ['Shares', sharesLabel(position.shares)],
      ['Entry', entry],
      ['Stop', money(num(position.stop))],
      ['Target', money(num(position.target))],
      ['Mark', money(num(position.mark != null ? position.mark : position.last))],
      ['Marked', timeNode(position.markedAt)],
      ['Unrealized P&L', (pnl == null ? '—' : signedMoney(pnl)) + (pct == null ? '' : ' (' + signedPct(pct) + ')'), tone(pnl)]
    ]));
    addSwot(card, title, position.symbol);
    return card;
  }

  function renderTrade(trade) {
    var pnl = tradePnl(trade);
    var pct = tradePct(trade);
    var reason = trade.exitReason || trade.result;
    var kind = resultKind(pnl, reason);
    var card = el('article', 'paper-card');
    var title = el('h3');
    title.appendChild(document.createTextNode(trade.symbol || 'Trade'));
    title.appendChild(badge(resultLabel(pnl, reason), kind));
    card.appendChild(title);
    var entry = rangeText(num(trade.entryLow), num(trade.entryHigh), num(trade.entryPrice));
    var exitPrice = num(trade.exitPrice);
    var exit = exitPrice == null ? '—' : money(exitPrice);
    card.appendChild(dl([
      ['Entry time', timeNode(trade.entryAt || trade.openedAt || trade.at)],
      ['Side', sideLabel(trade.side)],
      ['Shares', sharesLabel(trade.shares)],
      ['Entry', entry],
      ['Stop', money(num(trade.stop))],
      ['Target', money(num(trade.target))],
      ['Exit time', timeNode(trade.exitAt || trade.closedAt)],
      ['Exit price', exit],
      ['Realized P&L', pnl == null ? '—' : signedMoney(pnl), tone(pnl)],
      ['Realized P&L %', pct == null ? '—' : signedPct(pct), tone(pnl)],
      ['Running cash', money(num(trade.cashAfter))],
      ['Equity after', money(num(trade.equityAfter))]
    ]));
    addSwot(card, title, trade.symbol);
    return card;
  }

  function latestMarkSession(book) {
    var found = '';
    (book && Array.isArray(book.events) ? book.events : []).forEach(function (event) {
      if (!event || event.type !== 'mark' || !event.session) return;
      if (!found || String(event.session) > found) found = String(event.session);
    });
    return found;
  }

  function logShare(equity, baseline, target) {
    if (!(equity > 0) || !(baseline > 0) || !(target > baseline)) return 0;
    var share = Math.log(equity / baseline) / Math.log(target / baseline);
    if (share < 0) return 0;
    if (share > 1) return 1;
    return share;
  }

  function stretchStat(label, value, note, valueClass) {
    var wrap = document.createElement('div');
    wrap.appendChild(el('dt', '', label));
    var dd = el('dd');
    dd.appendChild(el('strong', valueClass || '', value));
    if (note) dd.appendChild(el('small', '', note));
    wrap.appendChild(dd);
    return wrap;
  }

  function legalNote(text) {
    var details = el('details', 'legal-note');
    details.appendChild(el('summary', '', 'Paper only · not advice'));
    if (text) details.appendChild(el('p', 'stretch-warn', text));
    return details;
  }

  function attachLegal(text, mount) {
    var pageNote = document.querySelector('.paper-book > .legal-note');
    if (pageNote && pageNote.id === 'paperDisclaimer') return;
    if (pageNote && mount && !mount.contains(pageNote)) {
      var warn = pageNote.querySelector('.stretch-warn');
      if (!warn) {
        warn = el('p', 'stretch-warn', '');
        pageNote.appendChild(warn);
      }
      warn.textContent = text;
      return;
    }
    mount.appendChild(legalNote(text));
  }

  function stretchLineText(book) {
    var pending = goalPending(book);
    if (pending) return pendingStretchLine(pending.target) + '. Very unlikely, not a forecast.';
    var spec = readGoal(book);
    if (spec) return 'Stretch goal: ' + money(spec.target) + '. Very unlikely, not a forecast.';
    return 'Stretch goal. Very unlikely, not a forecast.';
  }

  function renderStretchLine(book, mount) {
    mount.textContent = '';
    mount.classList.add('stretch-goal', 'stretch-line');
    mount.setAttribute('aria-busy', 'false');
    var titleId = (mount.id || 'stretchGoal') + 'Title';
    mount.setAttribute('aria-labelledby', titleId);
    var title = el('p', 'stretch-line-text', stretchLineText(book));
    title.id = titleId;
    mount.appendChild(title);
    return null;
  }

  function challengeClock(pace, pending) {
    if (pending) return 'Starts at first trade.';
    if (!pace) return 'The stretch clock has not started.';
    var count = pace.elapsed + ' sessions elapsed, ' + pace.left + ' left.';
    return pace.paceNote ? count + ' ' + pace.paceNote : count;
  }

  function renderChallengeStretch(book, mount, now) {
    var summary = summarize(book);
    var spec = readGoal(book);
    var pending = goalPending(book);
    var pace = spec ? stretchPace(spec, summary.equity, now) : null;
    var prior = priorStretchLine(book);
    var mark = latestMarkSession(book);
    mount.textContent = '';
    mount.classList.add('stretch-goal');
    mount.setAttribute('aria-busy', 'false');
    var titleId = (mount.id || 'stretchGoal') + 'Title';
    mount.setAttribute('aria-labelledby', titleId);
    var head = pending
      ? pendingStretchLine(pending.target).replace(', starts at first trade', '. Very unlikely, not a forecast.')
      : (spec
        ? 'Stretch goal: ' + money(spec.target) + '. Very unlikely, not a forecast.'
        : 'Stretch goal. Very unlikely, not a forecast.');
    var title = el('h2', '', head);
    title.id = titleId;
    mount.appendChild(title);
    mount.appendChild(el('p', 'stretch-clock', challengeClock(pace, pending)));
    if (pace) {
      var detail = el('details', 'challenge-fold');
      detail.appendChild(el('summary', '', 'Stretch detail'));
      var gapClass = '';
      var gapText = '\u2014';
      if (pace.gapUsd != null && pace.gapPct != null) {
        if (Math.abs(pace.gapUsd) < 0.005) {
          gapText = 'Even with the pace line \u00b7 ' + signedMoney(0) + ' (' + signedPct(0) + ')';
        } else if (pace.gapUsd > 0) {
          gapClass = 'num-up';
          gapText = 'Ahead by ' + money(pace.gapUsd) + ' (' + signedPct(pace.gapPct) + ')';
        } else {
          gapClass = 'num-down';
          gapText = 'Behind by ' + money(Math.abs(pace.gapUsd)) + ' (' + signedPct(pace.gapPct) + ')';
        }
      }
      var need = '\u2014';
      var needNote = '';
      if (!(pace.sessionCount > 0)) {
        need = 'No sessions';
        needNote = 'The ledger dates do not contain an NYSE session.';
      } else if (pace.left <= 0) {
        need = summary.equity >= pace.target ? 'Goal reached' : 'No sessions left';
        needNote = summary.equity >= pace.target
          ? 'The book is at the target.'
          : 'The window is over and the book is short of the target.';
      } else if (!(summary.equity > 0)) {
        need = 'Not reachable';
        needNote = 'A flat or negative book cannot compound to the target.';
      } else {
        need = formatMultiple(pace.requiredMultiple) + ' per remaining session';
        needNote = 'About ' + formatGainPct(pace.requiredMultiple) + ' each remaining session';
        if (pace.multiple && Math.abs(pace.requiredMultiple - pace.multiple) >= 0.0005) {
          needNote += '. The original pace was ' + formatMultiple(pace.multiple) + '.';
        }
      }
      var stats = el('dl', 'stretch-stats');
      stats.appendChild(stretchStat('Paper equity', money(summary.equity), mark ? 'Latest daily mark ' + formatDay(mark) : 'Latest daily mark'));
      stats.appendChild(stretchStat('Pace line for today', money(pace.paceEquity), pace.paceNote));
      stats.appendChild(stretchStat('Versus the pace line', gapText, '', gapClass));
      stats.appendChild(stretchStat(
        'Sessions',
        pace.elapsed + ' elapsed \u00b7 ' + pace.left + ' left',
        formatDay(pace.startDate) + ' baseline through ' + formatDay(pace.targetDate)
      ));
      stats.appendChild(stretchStat('Still required', need, needNote));
      detail.appendChild(stats);
      var scale = el('div', 'stretch-scale');
      var progress = document.createElement('progress');
      progress.className = 'stretch-meter';
      progress.max = 1000;
      progress.value = Math.round(logShare(summary.equity, pace.baseline, pace.target) * 1000);
      progress.setAttribute('aria-label', 'Paper equity on the log path from the baseline to the stretch goal');
      progress.setAttribute('aria-valuetext', money(summary.equity) + ' paper equity. Pace line ' + money(pace.paceEquity) + '. ' + gapText);
      scale.appendChild(progress);
      if (pace.sessionCount > 0) {
        var tick = el('span', 'stretch-tick');
        tick.setAttribute('aria-hidden', 'true');
        var pct = (pace.due / pace.sessionCount) * 100;
        tick.style.left = pct + '%';
        tick.style.transform = 'translateX(' + (pace.due <= 0 ? '0' : (pace.due >= pace.sessionCount ? '-100%' : '-50%')) + ')';
        scale.appendChild(tick);
      }
      detail.appendChild(scale);
      detail.appendChild(el('p', 'stretch-fine',
        'Log scale from ' + money(pace.baseline) + ' to ' + money(pace.target)
        + '. The mark on the bar is the pace line. '
        + pace.sessionCount + ' sessions, about ' + formatGainPct(pace.multiple)
        + ' each (' + formatMultiple(pace.multiple) + ').'));
      mount.appendChild(detail);
    }
    if (prior) {
      var earlier = el('details', 'challenge-fold');
      earlier.appendChild(el('summary', '', 'Earlier stretch dates'));
      earlier.appendChild(el('p', 'stretch-fine', prior));
      mount.appendChild(earlier);
    }
    return pace;
  }

  function renderStretch(book, mount, now) {
    if (!mount) return null;
    if (mount.classList.contains('stretch-line')) return renderStretchLine(book, mount);
    if (document.documentElement.classList.contains('challenge-page')) return renderChallengeStretch(book, mount, now);
    var summary = summarize(book);
    var spec = readGoal(book);
    var pending = goalPending(book);
    var pace = spec ? stretchPace(spec, summary.equity, now) : null;
    var mark = latestMarkSession(book);
    mount.textContent = '';
    mount.classList.add('stretch-goal');
    mount.setAttribute('aria-busy', 'false');
    var titleId = (mount.id || 'stretchGoal') + 'Title';
    mount.setAttribute('aria-labelledby', titleId);
    var title = el('h2', '', pending ? pendingStretchLine(pending.target) : 'Stretch goal');
    title.id = titleId;
    mount.appendChild(title);
    attachLegal(pace
      ? stretchWarning(pace)
      : (pending
        ? 'This stretch has not started. It starts at the first filled official paper order. No start date and no deadline until then. It is extreme and very unlikely. Paper trading only. Informational, not financial advice, and not a performance claim. Swing rules are not loosened to chase it.'
        : 'This book has no stretch goal on the ledger. Paper trading only. Informational, not financial advice. Swing rules are not loosened to chase a target.'), mount);
    var prior = priorStretchLine(book);
    if (!pace) {
      if (prior) mount.appendChild(el('p', 'stretch-fine', prior));
      return pace;
    }

    var gapClass = '';
    var gapText = '\u2014';
    if (pace.gapUsd != null && pace.gapPct != null) {
      if (Math.abs(pace.gapUsd) < 0.005) {
        gapText = 'Even with the pace line \u00b7 ' + signedMoney(0) + ' (' + signedPct(0) + ')';
      } else if (pace.gapUsd > 0) {
        gapClass = 'num-up';
        gapText = 'Ahead by ' + money(pace.gapUsd) + ' (' + signedPct(pace.gapPct) + ')';
      } else {
        gapClass = 'num-down';
        gapText = 'Behind by ' + money(Math.abs(pace.gapUsd)) + ' (' + signedPct(pace.gapPct) + ')';
      }
    }
    var need = '\u2014';
    var needNote = '';
    if (!(pace.sessionCount > 0)) {
      need = 'No sessions';
      needNote = 'The ledger dates do not contain an NYSE session.';
    } else if (pace.left <= 0) {
      need = summary.equity >= pace.target ? 'Goal reached' : 'No sessions left';
      needNote = summary.equity >= pace.target
        ? 'The book is at the target.'
        : 'The window is over and the book is short of the target.';
    } else if (!(summary.equity > 0)) {
      need = 'Not reachable';
      needNote = 'A flat or negative book cannot compound to the target.';
    } else {
      need = formatMultiple(pace.requiredMultiple) + ' per remaining session';
      needNote = 'About ' + formatGainPct(pace.requiredMultiple) + ' each remaining session';
      if (pace.multiple && Math.abs(pace.requiredMultiple - pace.multiple) >= 0.0005) {
        needNote += '. The original pace was ' + formatMultiple(pace.multiple) + '.';
      }
    }
    var stats = el('dl', 'stretch-stats');
    stats.appendChild(stretchStat('Paper equity', money(summary.equity), mark ? 'Latest daily mark ' + formatDay(mark) : 'Latest daily mark'));
    stats.appendChild(stretchStat('Pace line for today', money(pace.paceEquity), pace.paceNote));
    stats.appendChild(stretchStat('Versus the pace line', gapText, '', gapClass));
    stats.appendChild(stretchStat(
      'Sessions',
      pace.elapsed + ' elapsed \u00b7 ' + pace.left + ' left',
      formatDay(pace.startDate) + ' baseline through ' + formatDay(pace.targetDate)
    ));
    stats.appendChild(stretchStat('Still required', need, needNote));
    mount.appendChild(stats);

    var scale = el('div', 'stretch-scale');
    var progress = document.createElement('progress');
    progress.className = 'stretch-meter';
    progress.max = 1000;
    progress.value = Math.round(logShare(summary.equity, pace.baseline, pace.target) * 1000);
    progress.setAttribute('aria-label', 'Paper equity on the log path from the baseline to the stretch goal');
    progress.setAttribute('aria-valuetext', money(summary.equity) + ' paper equity. Pace line ' + money(pace.paceEquity) + '. ' + gapText);
    scale.appendChild(progress);
    if (pace.sessionCount > 0) {
      var tick = el('span', 'stretch-tick');
      tick.setAttribute('aria-hidden', 'true');
      var pct = (pace.due / pace.sessionCount) * 100;
      tick.style.left = pct + '%';
      tick.style.transform = 'translateX(' + (pace.due <= 0 ? '0' : (pace.due >= pace.sessionCount ? '-100%' : '-50%')) + ')';
      scale.appendChild(tick);
    }
    mount.appendChild(scale);
    mount.appendChild(el('p', 'stretch-fine',
      'Log scale from ' + money(pace.baseline) + ' to ' + money(pace.target)
      + '. The mark on the bar is the pace line. '
      + pace.sessionCount + ' sessions, about ' + formatGainPct(pace.multiple)
      + ' each (' + formatMultiple(pace.multiple) + ').'));
    if (prior) mount.appendChild(el('p', 'stretch-fine', prior));
    return pace;
  }

  function priorStretchLine(book) {
    var history = book && Array.isArray(book.goalHistory) ? book.goalHistory : [];
    var lines = [];
    history.forEach(function (run) {
      if (!run || typeof run !== 'object') return;
      var start = formatDay(run.startDate);
      var target = formatDay(run.targetDate);
      if (!start || !target) return;
      var ended = formatDay(run.endedOn || run.restartedOn);
      var equity = num(run.endingEquity);
      var text = 'Prior stretch ' + start + ' through ' + target + (run.reason ? ' ended' : ' ended and was restarted');
      if (ended) text += ' on ' + ended;
      if (equity != null) text += ' at ' + money(equity);
      text += '.';
      if (run.reason) text += ' ' + String(run.reason) + '.';
      if (run.outcome === 'flat') text += ' Flat.';
      if (run.closedTrades === 0) text += ' No closed trades.';
      lines.push(text);
    });
    return lines.join(' ');
  }

  function levelFact(row) {
    if (!row) return null;
    if (row.limit != null) return { label: 'Limit', value: money(row.limit) };
    if (row.entryLow == null && row.entryHigh == null && row.entryPrice == null) return null;
    var text = rangeText(row.entryLow, row.entryHigh, row.entryPrice);
    if (!text || text === '\u2014') return null;
    return { label: 'Entry', value: text };
  }

  function logFact(label, value, wide, valueClass) {
    var wrap = document.createElement('div');
    var kind = levelClass(label);
    wrap.className = [wide ? 'is-wide' : '', kind].filter(Boolean).join(' ');
    wrap.appendChild(el('dt', '', label));
    var dd = el('dd', valueClass || '');
    if (value && value.nodeType) dd.appendChild(value);
    else dd.textContent = value == null || value === '' ? '\u2014' : String(value);
    wrap.appendChild(dd);
    return wrap;
  }

  function riskFact(row) {
    if (row.riskPct == null && row.riskUsd == null) return '\u2014';
    if (row.riskPct == null) return money(row.riskUsd);
    var text = plainPct(row.riskPct) + ' of the book';
    if (row.riskUsd == null) return text;
    return money(row.riskUsd) + ' \u00b7 ' + text;
  }

  function sharesAndBook(row) {
    var shares = sharesLabel(row.shares);
    if (row.bookPct == null) return shares;
    return shares + ' \u00b7 ' + plainPct(row.bookPct) + ' of the book';
  }

  function resultText(row) {
    if (row.state === 'open') return 'Open';
    if (row.state !== 'closed' || row.resultUsd == null) return '\u2014';
    var pct = row.resultPct == null ? '' : ' (' + signedPct(row.resultPct) + ')';
    return signedMoney(row.resultUsd) + pct;
  }

  function orderForRow(book, id) {
    var found = null;
    groupOrders(orderLog(book || {})).forEach(function (group) {
      if (group.id === String(id)) found = latestOrder(group);
    });
    return found;
  }

  function setupDetails(book, row) {
    var order = orderForRow(book, row.id);
    if (!order) return null;
    var extra = [];
    if (order.name) extra.push(['Name', String(order.name)]);
    if (num(order.buyZoneLow) != null && num(order.buyZoneHigh) != null) {
      extra.push(['Buy zone', money(num(order.buyZoneLow)) + '\u2013' + money(num(order.buyZoneHigh))]);
    }
    if (row.fill == null && num(order.limitPrice) != null) extra.push(['Limit', money(num(order.limitPrice))]);
    if (num(order.reservedCash) != null) extra.push(['Reserved cash', money(num(order.reservedCash))]);
    if (num(order.riskUsdAtLimit) != null) {
      var risk = money(num(order.riskUsdAtLimit));
      if (num(order.riskPctAtLimit) != null) risk += ' (' + plainPct(num(order.riskPctAtLimit)) + ')';
      extra.push(['Risk if filled at the limit', risk]);
    }
    if (order.firstEligibleSession) extra.push(['First eligible session', formatDay(order.firstEligibleSession) || String(order.firstEligibleSession)]);
    if (order.rewardRisk != null) extra.push(['Reward to risk', Number(order.rewardRisk).toLocaleString('en-US', { maximumFractionDigits: 2 }) + ' to 1']);
    if (order.targetLabel) extra.push(['Target note', String(order.targetLabel)]);
    if (order.note) extra.push(['Note', String(order.note)]);
    if (!extra.length) return null;
    var details = el('details', 'paper-details');
    details.appendChild(el('summary', '', 'Setup notes'));
    details.appendChild(dl(extra));
    return details;
  }

  function logLead(rows) {
    if (!rows.length) return '';
    var closed = 0;
    var open = 0;
    var working = 0;
    var other = 0;
    rows.forEach(function (row) {
      if (row.state === 'closed') closed += 1;
      else if (row.state === 'open') open += 1;
      else if (row.state === 'working') working += 1;
      else other += 1;
    });
    var bits = [];
    if (working) bits.push(working + (working === 1 ? ' working order' : ' working orders'));
    if (open) bits.push(open + (open === 1 ? ' open trade' : ' open trades'));
    if (closed) bits.push(closed + (closed === 1 ? ' closed trade' : ' closed trades'));
    if (other) bits.push(other + (other === 1 ? ' other order' : ' other orders'));
    var sentence = bits.join(', ') + '.';
    if (!closed) sentence += ' No closed trades yet.';
    sentence += ' A working order is not a fill.';
    return sentence;
  }

  function renderTradeLog(book, mount, options) {
    if (!mount) return;
    options = options || {};
    var challenge = document.documentElement.classList.contains('challenge-page');
    resetSwotIds();
    var rows = tradeLogRows(book).filter(function (row) {
      if (options.tradesOnly) return row && (row.state === 'open' || row.state === 'closed');
      return !hidesOrderCard(row);
    });
    var spec = readGoal(book);
    var pending = goalPending(book);
    mount.textContent = '';
    mount.classList.add('paper-log');
    mount.setAttribute('aria-busy', 'false');
    var titleId = (mount.id || 'paperLog') + 'Title';
    mount.setAttribute('aria-labelledby', titleId);
    var title = el('h2', challenge ? 'visually-hidden' : '', challenge ? 'Challenge trade log' : 'Paper trade log');
    title.id = titleId;
    mount.appendChild(title);
    var host = mount;
    if (challenge) {
      var rules = el('details', 'challenge-fold');
      rules.appendChild(el('summary', '', 'Rules'));
      rules.appendChild(el('p', 'paper-lead', sizingWarning(root.PAPER_LEDGER && root.PAPER_LEDGER.riskBand)));
      mount.appendChild(rules);
      host = el('details', 'challenge-fold');
      host.appendChild(el('summary', '', 'History'));
    } else if (!options.skipLegal) {
      var legal = legalNote('');
      legal.appendChild(el('p', 'paper-banner', 'Paper / simulated trading. Not a live brokerage account, and not real money. Informational only, not financial advice, and not a performance claim.'));
      legal.appendChild(el('p', 'stretch-warn', sizingWarning(root.PAPER_LEDGER && root.PAPER_LEDGER.riskBand)));
      mount.appendChild(legal);
    }
    var from = spec ? formatDay(spec.startDate) : '';
    var through = spec ? formatDay(spec.targetDate) : '';
    var windowCopy = pending
      ? 'The stretch goal starts at the first trade. '
      : (from && through
        ? 'This stretch runs from ' + from + ' through ' + through + '. '
        : '');
    var prior = priorStretchLine(book);
    host.appendChild(el('p', 'paper-fine', challenge
      ? 'Entry and exit times are America/New_York. A fill or exit from the daily bar is recorded at 4:05 p.m. Eastern on that session.'
      : windowCopy
        + (options.tradesOnly
          ? 'Open positions and closed trades are listed here. '
          : 'Working orders, open positions, and closed trades are listed here. ')
        + (prior ? prior + ' ' : '')
        + 'Entry and exit times are America/New_York. A fill or exit from the daily bar is recorded at 4:05 p.m. Eastern on that session.'));
    if (!rows.length) {
      host.appendChild(el('p', 'paper-log-empty', options.tradesOnly
        ? 'No open positions or closed trades.'
        : 'No working orders.'));
    } else {
      host.appendChild(el('p', 'paper-lead', logLead(rows)));
      rows.forEach(function (row) {
        var toneClass = row.tone === 'up' ? 'is-up' : (row.tone === 'down' ? 'is-down' : 'is-neutral');
        var card = el('article', 'paper-log-card ' + toneClass);
        var heading = el('h3');
        heading.appendChild(document.createTextNode(row.symbol || 'Order'));
        var badgeKind = row.tone === 'up' ? 'win' : (row.tone === 'down' ? 'loss' : 'neutral');
        heading.appendChild(badge(row.status, badgeKind));
        card.appendChild(heading);
        card.appendChild(el('p', 'paper-log-reason', row.reason || ''));
        var facts = el('dl', 'paper-log-facts');
        var placed = row.state === 'working' || row.state === 'order';
        facts.appendChild(logFact(placed ? 'Placed' : 'Entry', row.entryAt ? timeNode(row.entryAt) : '\u2014', true));
        var exitLabel = row.status.indexOf('Expired') === 0 ? 'Expired' : 'Exit';
        facts.appendChild(logFact(exitLabel, row.exitAt ? timeNode(row.exitAt) : '\u2014', true));
        facts.appendChild(logFact('Shares', sharesAndBook(row), false));
        facts.appendChild(logFact('Book', row.bookPct == null ? '\u2014' : plainPct(row.bookPct) + ' of the book', false));
        facts.appendChild(logFact('Risk', riskFact(row), false));
        facts.appendChild(logFact('Fill', row.fill == null ? '\u2014' : money(row.fill), false));
        var level = levelFact(row);
        if (level) facts.appendChild(logFact(level.label, level.value, false));
        facts.appendChild(logFact('Stop', money(row.stop), false));
        facts.appendChild(logFact('Target', money(row.target), false));
        var resultClass = row.tone === 'up' ? 'num-up' : (row.tone === 'down' ? 'num-down' : '');
        facts.appendChild(logFact('Result', resultText(row), true, resultClass));
        facts.appendChild(logFact('Balance after', row.balanceAfter == null ? '\u2014' : money(row.balanceAfter), false));
        card.appendChild(facts);
        var notes = setupDetails(book, row);
        if (notes) card.appendChild(notes);
        addSwot(card, heading, row.symbol, 'log');
        host.appendChild(card);
      });
    }
    if (options.linked !== false) {
      var more = el('p', 'paper-log-more');
      var link = el('a', '', 'Open the full paper trade log');
      link.href = '/stocks/paper/';
      more.appendChild(link);
      host.appendChild(more);
    }
    if (challenge) mount.appendChild(host);
  }

  function renderEventItem(event) {
    var record = event && typeof event === 'object' ? event : {};
    var item = el('li');
    item.appendChild(timeNode(record.at));
    var detail = el('p', '', record.detail || record.type || '');
    if (record.symbol && String(record.detail || '').indexOf(record.symbol) === -1) {
      var name = el('b', '', record.symbol + ' ');
      detail.insertBefore(name, detail.firstChild);
    }
    item.appendChild(detail);
    return item;
  }

  function renderOrdersSection(book) {
    var section = el('section', 'paper-section');
    section.id = 'paperOrders';
    section.appendChild(el('h2', '', 'Orders'));
    var groups = groupOrders(orderLog(book || {})).filter(function (group) {
      return isEffectivelyWorking(latestOrder(group), book);
    });
    if (!groups.length) {
      section.appendChild(el('p', 'paper-lead', 'No working orders.'));
    } else {
      section.appendChild(el('p', 'paper-lead', 'Only orders that are still working are listed here.'));
      groups.forEach(function (group) {
        section.appendChild(renderOrder(group, book));
      });
    }
    return section;
  }

  function renderBook(book, mount) {
    mount.setAttribute('aria-busy', 'false');
    var summary = summarize(book);
    var versus = summary.equity - summary.start;
    var versusPct = summary.start ? (versus / summary.start) * 100 : 0;
    var progress = summary.goal ? (summary.equity / summary.goal) * 100 : 0;
    var remaining = summary.goal - summary.equity;
    mount.textContent = '';
    resetSwotIds();
    var spec = readGoal(book);
    var pending = goalPending(book);

    var pnl = el('section', 'paper-summary');
    pnl.id = 'paperPnl';
    pnl.setAttribute('aria-labelledby', 'paperPnlTitle');
    pnl.appendChild(el('h2', 'visually-hidden', 'P&L summary'));
    pnl.lastChild.id = 'paperPnlTitle';
    var grid = el('div', 'paper-stats');
    grid.appendChild(stat('Running equity', money(summary.equity)));
    grid.appendChild(stat('Versus ' + money(summary.start) + ' start', signedMoney(versus) + ' · ' + signedPct(versusPct), tone(versus)));
    grid.appendChild(stat('Open risk', money(summary.openRisk)));
    grid.appendChild(stat('Cash available', money(summary.available)));
    pnl.appendChild(grid);
    var detail = el('details', 'paper-fold');
    detail.appendChild(el('summary', '', 'P&L detail'));
    var moreGrid = el('div', 'paper-stats');
    moreGrid.appendChild(stat('Closed-trade results', closedBlurb(summary), tone(summary.closedCount ? summary.realized : 0)));
    moreGrid.appendChild(stat('Unrealized P&L', signedMoney(summary.unrealized), tone(summary.unrealized)));
    if (!pending) moreGrid.appendChild(stat('Share of ' + money(summary.goal), plainPct(progress)));
    detail.appendChild(moreGrid);
    detail.appendChild(el('p', 'paper-line',
      'Running cash ' + money(summary.cash) + ' · reserved ' + money(summary.reserved)));
    if (pending) {
      detail.appendChild(el('p', 'paper-fine', 'Market value ' + money(summary.marketValue) + '. The stretch clock has not started.'));
    } else {
      detail.appendChild(el('p', 'paper-fine',
        'Market value ' + money(summary.marketValue)
        + (remaining > 0 ? ' · ' + money(remaining) + ' still to go' : ' · goal reached')));
      var meter = document.createElement('meter');
      meter.className = 'paper-meter';
      meter.min = 0;
      meter.max = summary.goal > 0 ? summary.goal : 1;
      meter.value = Math.max(0, Math.min(summary.equity, meter.max));
      meter.setAttribute('aria-label', 'Running equity versus the goal');
      meter.setAttribute('value', String(meter.value));
      detail.appendChild(meter);
    }
    if (summary.asOf || summary.markSource) {
      var asOf = summary.asOf ? 'As of ' + formatWhen(summary.asOf) + '. ' : '';
      var source = summary.markSource ? summary.markSource.charAt(0).toUpperCase() + summary.markSource.slice(1) + '.' : '';
      detail.appendChild(el('p', 'paper-fine', asOf + source));
    }
    pnl.appendChild(detail);
    mount.appendChild(pnl);

    var bookRows = tradeLogRows(book).filter(function (row) {
      return row && (row.state === 'open' || row.state === 'closed');
    });
    var openRows = bookRows.filter(function (row) { return row.state === 'open'; });
    var closedRows = bookRows.filter(function (row) { return row.state === 'closed'; });
    var openSec = el('section', 'paper-section');
    openSec.appendChild(el('h2', '', 'Open positions'));
    openSec.appendChild(el('p', 'paper-lead', openRows.length ? String(openRows.length) : 'None'));
    mount.appendChild(openSec);

    mount.appendChild(renderOrdersSection(book));

    var closedSec = el('section', 'paper-section');
    closedSec.appendChild(el('h2', '', 'Closed trades'));
    if (!closedRows.length) {
      closedSec.appendChild(el('p', 'paper-lead', 'No closed trades yet.'));
      var explainer = el('details', 'paper-fold');
      explainer.appendChild(el('summary', '', 'What a closed trade shows'));
      explainer.appendChild(el('p', 'paper-lead', 'When a trade ends, it stays here whether it is a winner, a loser, a scratch, a stop, or a target. Each record shows the Eastern time, ticker, side, shares, entry or fill range, stop, target, exit date and price, realized profit or loss in dollars and percent, and running cash after the trade. Times are America/New_York.'));
      closedSec.appendChild(explainer);
    }
    mount.appendChild(closedSec);

    var log = el('section', 'paper-log');
    log.id = 'paperTradeLog';
    if (bookRows.length) renderTradeLog(book, log, { linked: false, tradesOnly: true, skipLegal: true });
    else {
      log.setAttribute('aria-busy', 'false');
      log.classList.add('is-empty');
      var logTitle = el('h2', 'visually-hidden', 'Paper trade log');
      logTitle.id = 'paperLogTitle';
      log.appendChild(logTitle);
    }
    mount.appendChild(log);

    var stretchWrap = el('details', 'paper-fold');
    stretchWrap.appendChild(el('summary', '', 'Stretch detail'));
    var stretch = el('section', 'stretch-goal');
    stretch.id = 'paperStretch';
    stretchWrap.appendChild(stretch);
    renderStretch(book, stretch);
    mount.appendChild(stretchWrap);

    var events = el('section', 'paper-section');
    events.id = 'paperEvents';
    var parts = partitionLedger(book && book.events);
    var ledger = el('details', 'paper-ledger');
    ledger.appendChild(el('summary', '', parts ? ledgerHeading(book.events) : 'Ledger'));
    var list = el('ol', 'paper-events');
    (parts ? parts.main.slice().reverse() : []).forEach(function (event) {
      list.appendChild(renderEventItem(event));
    });
    if (!list.childNodes.length) {
      list.appendChild(el('li', '', parts && book.events.length ? 'No other ledger entries.' : 'No ledger events yet.'));
    }
    ledger.appendChild(list);
    events.appendChild(ledger);
    var expiredLabel = parts ? expiredOrderHeading(book.events) : '';
    if (expiredLabel) {
      var expired = el('details', 'paper-ledger');
      expired.appendChild(el('summary', '', expiredLabel));
      var expiredList = el('ol', 'paper-events');
      parts.expired.slice().reverse().forEach(function (event) {
        expiredList.appendChild(renderEventItem(event));
      });
      expired.appendChild(expiredList);
      events.appendChild(expired);
    }
    mount.appendChild(events);

    var skipped = Array.isArray(book.skippedFromJournal) ? book.skippedFromJournal : [];
    if (skipped.length || book.marketAtOpen) {
      var more = el('section', 'paper-section');
      if (book.marketAtOpen) {
        var market = el('details', 'paper-details');
        market.appendChild(el('summary', '', 'Market when the book opened'));
        var snap = book.marketAtOpen;
        market.appendChild(dl([
          ['Symbol', snap.symbol || '—'],
          ['Price', money(num(snap.price))],
          ['Versus 50-day', snap.vsSma50 != null ? signedPct(num(snap.vsSma50)) : '—'],
          ['Versus 200-day', snap.vsSma200 != null ? signedPct(num(snap.vsSma200)) : '—'],
          ['Regime', snap.regime || '—'],
          ['Official slots', snap.officialSlots != null ? String(snap.officialSlots) : '—']
        ]));
        more.appendChild(market);
      }
      if (skipped.length) {
        var skip = el('details', 'paper-details');
        skip.appendChild(el('summary', '', 'Names not taken (' + skipped.length + ')'));
        skip.appendChild(el('p', 'paper-lead', 'These older journal names are not trades in this book.'));
        var skipList = el('ul', 'paper-skip');
        skipped.forEach(function (row) {
          var item = el('li');
          item.appendChild(el('b', '', (row.symbol || 'Name') + '. '));
          item.appendChild(document.createTextNode(row.reason || ''));
          skipList.appendChild(item);
        });
        skip.appendChild(skipList);
        more.appendChild(skip);
      }
      mount.appendChild(more);
    }
  }

  function paintRiskCopy(book) {
    var rules = book && book.rules;
    var band = paperRiskBand(rules);
    var fixed = Number(band.min) === Number(band.max);
    var start = rules && rules.sizingEffectiveFrom ? String(rules.sizingEffectiveFrom) : '';
    var when = start ? 'From the ' + start + ' open, ' : '';
    var rule = document.getElementById('rule-6');
    if (rule) {
      rule.textContent = fixed
        ? when + 'each new paper trade risks ' + Number(band.min) + '% of equity, sized by the stop distance and capped by available cash. Cash only.'
        : 'Each paper trade risks ' + Number(band.min) + '% or more of the paper book, sized by the stop distance and capped by cash.';
    }
    var riskLine = document.getElementById('paperRisk');
    if (riskLine) {
      riskLine.textContent = fixed
        ? when + 'each new paper trade risks ' + Number(band.min) + '% of equity. Cash only. Notional cannot exceed available cash.'
        : 'Each trade risks ' + Number(band.min) + '% or more of the book, capped by available cash.';
    }
    var help = document.getElementById('sizeHelp');
    if (help) {
      help.textContent = fixed
        ? 'Share count from the planned entry to the stop. ' + when + 'each trade risks '
          + Number(band.min) + '% of this paper equity, then capped by available cash. Cash only. A sketch, not a recommendation.'
        : 'Share count from the planned entry to the stop. Each trade risks '
          + Number(band.min) + '% or more of this paper equity, up to ' + Number(band.max)
          + '% for the strongest setup, then capped by cash. A sketch, not a recommendation.';
    }
  }

  function paintStrip(summary, book) {
    var equity = document.getElementById('paperEquity');
    var meta = document.getElementById('paperMeta');
    var paceNode = document.getElementById('paperPace');
    if (equity) equity.textContent = 'Equity ' + money(summary.equity);
    if (meta) meta.textContent = stripMeta(summary);
    if (book && book.stale && equity) {
      equity.textContent += ' · Stale' + (book.staleReason ? ': ' + book.staleReason : '');
    } else if (book && book.stale && meta && document.documentElement.classList.contains('challenge-page')) {
      meta.textContent += ' · Stale' + (book.staleReason ? ': ' + book.staleReason : '');
    }
    if (!paceNode) return;
    var spec = book ? readGoal(book) : null;
    var pending = book ? goalPending(book) : null;
    var pace = spec ? stretchPace(spec, summary.equity, new Date()) : null;
    if (pending) paceNode.textContent = pendingStretchLine(pending.target);
    else if (pace && pace.paceEquity != null) paceNode.textContent = 'Pace ' + money(pace.paceEquity);
    else if (spec) paceNode.textContent = 'Goal ' + money(spec.target);
    else if (summary.goal) paceNode.textContent = 'Goal ' + money(summary.goal);
  }

  function paintRegime(snapshot) {
    var node = document.getElementById('paperRegime');
    if (!node) return;
    var text = regimeNote(snapshot);
    node.textContent = text;
    if (text) node.removeAttribute('hidden');
    else node.setAttribute('hidden', '');
    var chip = document.getElementById('swingGateChip');
    if (!chip) return;
    var regime = snapshot && snapshot.regime && typeof snapshot.regime === 'object' ? snapshot.regime : null;
    var paused = !!(regime && regime.newEntriesBlocked === true);
    chip.textContent = paused ? 'Entries paused' : '';
    chip.hidden = !paused;
  }

  function showLoadError(node, message, label, retry) {
    var focused = !!node.querySelector('.paper-retry') && node.contains(document.activeElement);
    node.textContent = '';
    node.setAttribute('aria-live', 'polite');
    node.appendChild(el('span', 'paper-load-message', message));
    var button = el('button', 'btn paper-retry', 'Retry');
    button.type = 'button';
    button.setAttribute('aria-label', label);
    button.addEventListener('click', function () {
      if (button.getAttribute('aria-disabled') === 'true') return;
      button.setAttribute('aria-disabled', 'true');
      button.textContent = 'Retrying…';
      retry(button);
    });
    node.appendChild(button);
    if (focused) button.focus({ preventScroll: true });
  }

  function retryFocus(target) {
    if (!target) return;
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  }

  function loadRegime(button) {
    var regime = document.getElementById('paperRegime');
    if (!regime || document.getElementById('fresh')) return;
    regime.setAttribute('aria-busy', 'true');
    fetch(new URL('../oversold.json', window.location.href).href + '?t=' + Date.now(), { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('regime');
      return response.json();
    }).then(function (snapshot) {
      if (!snapshot || typeof snapshot !== 'object' || Array.isArray(snapshot)) throw new Error('regime');
      var focused = !!button && document.activeElement === button;
      paintRegime(snapshot);
      regime.setAttribute('aria-busy', 'false');
      if (snapshot.stale) {
        regime.textContent += (regime.textContent ? ' ' : '') + 'Market data may be stale.';
        regime.removeAttribute('hidden');
      }
      if (focused) retryFocus(regime.hidden ? document.querySelector('main h1') : regime);
    }).catch(function () {
      regime.setAttribute('aria-busy', 'false');
      regime.removeAttribute('hidden');
      var chip = document.getElementById('swingGateChip');
      if (chip) { chip.textContent = ''; chip.hidden = true; }
      showLoadError(regime, 'The market status could not be loaded.', 'Retry loading market status', loadRegime);
    });
  }

  function boot() {
    var year = document.getElementById('yr');
    if (year && !year.textContent) year.textContent = String(new Date().getFullYear());
    var app = document.getElementById('paperApp');
    var strip = document.getElementById('paperStrip');
    var stretch = document.getElementById('stretchGoal');
    var log = document.getElementById('paperTradeLog');
    if (!app && !strip && !stretch && !log) return;
    if (app) {
      app.setAttribute('aria-busy', 'true');
      app.textContent = '';
      app.appendChild(el('p', 'paper-lead', 'Loading the paper book…'));
    }
    loadRegime();
    var onPaper = location.pathname.indexOf('/stocks/paper') !== -1;
    var ledgerBusy = false;
    function loadLedger(button) {
    if (ledgerBusy) return;
    ledgerBusy = true;
    var url = (onPaper ? 'ledger.json' : '/stocks/paper/ledger.json') + '?t=' + Date.now();
    fetch(url, { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('status ' + response.status);
      return response.json();
    }).then(function (book) {
      if (!book || typeof book !== 'object' || Array.isArray(book)) throw new Error('ledger');
      ledgerBusy = false;
      var ledgerNode = button ? document.getElementById('paperMeta') : null;
      var ledgerFocused = !!ledgerNode && ledgerNode.contains(document.activeElement);
      var appFocused = !!(button && app && app.contains(document.activeElement));
      root.PAPER_LEDGER.rules = book && book.rules;
      root.PAPER_LEDGER.riskBand = paperRiskBand(book && book.rules);
      paintRiskCopy(book);
      if (strip) paintStrip(summarize(book), book);
      if (stretch && stretch !== app) renderStretch(book, stretch);
      if (log && (!app || !app.contains(log))) renderTradeLog(book, log);
      if (app) renderBook(book, app);
      if (ledgerNode) ledgerNode.setAttribute('aria-busy', 'false');
      if (app) app.setAttribute('aria-busy', 'false');
      if (ledgerFocused) retryFocus(ledgerNode);
      else if (appFocused) retryFocus(document.getElementById('paperPnlTitle') || app);
    }).catch(function () {
      ledgerBusy = false;
      if (stretch) {
        stretch.setAttribute('aria-busy', 'false');
        if (stretch.classList.contains('stretch-line')) {
          stretch.textContent = '';
          var line = el('p', 'stretch-line-text', 'Stretch goal. Very unlikely, not a forecast.');
          line.id = (stretch.id || 'stretchGoal') + 'Title';
          stretch.appendChild(line);
        } else {
          var warn = stretch.querySelector('.stretch-warn') || document.querySelector('.paper-book > .legal-note .stretch-warn');
          if (warn) warn.textContent = 'The paper book could not be loaded. The stretch goal is still an extreme, very unlikely paper exercise. Not financial advice, and not a performance claim.';
        }
      }
      if (log && (!app || !app.contains(log)) && document.documentElement.classList.contains('challenge-page')) {
        log.setAttribute('aria-busy', 'false');
        log.textContent = '';
        var failedTitle = el('h2', 'visually-hidden', 'Challenge trade log');
        failedTitle.id = 'paperLogTitle';
        log.appendChild(failedTitle);
        var clock = stretch && stretch.querySelector('.stretch-clock');
        if (clock) clock.textContent = 'The stretch clock is unavailable.';
        var failureNode = document.getElementById('paperMeta');
        if (failureNode) {
          failureNode.setAttribute('aria-busy', 'false');
          showLoadError(failureNode, 'The paper book could not be loaded.', 'Retry loading the paper book', function (retry) {
            [failureNode, stretch, log].forEach(function (node) { if (node) node.setAttribute('aria-busy', 'true'); });
            loadLedger(retry);
          });
        }
      } else if (log && (!app || !app.contains(log))) {
        log.setAttribute('aria-busy', 'false');
        log.textContent = '';
        var failed = legalNote('Paper / simulated trading. Not a live brokerage account. Informational only, not financial advice.');
        var failedBanner = failed.querySelector('.stretch-warn');
        if (failedBanner) failedBanner.className = 'paper-banner';
        log.appendChild(failed);
        log.appendChild(el('p', 'paper-log-empty', 'The paper book could not be loaded.'));
        var more = el('p', 'paper-log-more');
        var link = el('a', '', 'Open the full paper trade log');
        link.href = '/stocks/paper/';
        more.appendChild(link);
        log.appendChild(more);
      }
      if (!app) return;
      app.setAttribute('aria-busy', 'false');
      showLoadError(app, 'The paper book could not be loaded.', 'Retry loading the paper book', function (retry) {
        app.setAttribute('aria-busy', 'true');
        loadLedger(retry);
      });
    });
    }
    loadLedger();
  }

  root.PAPER_LEDGER.renderBook = renderBook;
  root.PAPER_LEDGER.renderStretch = renderStretch;
  root.PAPER_LEDGER.renderTradeLog = renderTradeLog;
  root.PAPER_LEDGER.showLoadError = showLoadError;
  root.PAPER_LEDGER.retryFocus = retryFocus;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
    else boot();
})();
