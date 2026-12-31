/* Public day-trade view. Reads stocks/day-trade/book.json only. Does not trade. */
(function () {
  var MAX_TRADES = 3;
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  /* Full-day NYSE closures. Weekends are handled separately. Early closes still count as trading days. */
  var EARLY = { '2026-11-27': 1, '2026-12-24': 1, '2027-11-26': 1 };
  var CLOSED = {
    '2025-01-01': 1, '2025-01-09': 1, '2025-01-20': 1, '2025-02-17': 1, '2025-04-18': 1,
    '2025-05-26': 1, '2025-06-19': 1, '2025-07-04': 1, '2025-09-01': 1, '2025-11-27': 1, '2025-12-25': 1,
    '2026-01-01': 1, '2026-01-19': 1, '2026-02-16': 1, '2026-04-03': 1, '2026-05-25': 1,
    '2026-06-19': 1, '2026-07-03': 1, '2026-09-07': 1, '2026-11-26': 1, '2026-12-25': 1,
    '2027-01-01': 1, '2027-01-18': 1, '2027-02-15': 1, '2027-03-26': 1, '2027-05-31': 1,
    '2027-06-18': 1, '2027-07-05': 1, '2027-09-06': 1, '2027-11-25': 1, '2027-12-24': 1, '2027-12-31': 1,
    '2028-01-17': 1, '2028-02-21': 1, '2028-04-14': 1, '2028-05-29': 1, '2028-06-19': 1,
    '2028-07-04': 1, '2028-09-04': 1, '2028-11-23': 1, '2028-12-25': 1
  };
  var OPEN_COLS = [
    { label: 'Symbol', pick: ['symbol', 'ticker'], keep: true },
    { label: 'Side', pick: ['side'] },
    { label: 'Qty', pick: ['qty', 'shares', 'quantity'] },
    { label: 'Entry', pick: ['entry', 'entryPrice', 'avgEntry', 'averagePrice'], price: true },
    { label: 'Stop', pick: ['stop', 'stopPrice'], price: true },
    { label: 'Target', pick: ['target', 'targetPrice'], price: true },
    { label: 'Open P&L', pick: ['unrealizedPnl', 'openPnl', 'pnl', 'unrealized'], money: true, tone: true, keep: true }
  ];
  var CLOSED_COLS = [
    { label: 'Date', pick: ['date', 'closedAt', 'exitAt', 'closed'], when: true, keep: true },
    { label: 'Symbol', pick: ['symbol', 'ticker'], keep: true },
    { label: 'Side', pick: ['side'] },
    { label: 'Setup', pick: ['setup'] },
    { label: 'Qty', pick: ['qty', 'shares', 'quantity'] },
    { label: 'Entry', pick: ['entry', 'entryPrice'], price: true },
    { label: 'Exit', pick: ['exit', 'exitPrice'], price: true },
    { label: 'P&L', pick: ['pnl', 'realizedPnl', 'realized'], money: true, tone: true, keep: true },
    { label: 'R', pick: ['r', 'resultR', 'totalR'], r: true, tone: true }
  ];

  var year = document.getElementById('yr');
  if (year) year.textContent = String(new Date().getFullYear());

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function clear(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function finite(value) {
    if (value == null || value === '') return null;
    var n = Number(value);
    return isFinite(n) ? n : null;
  }

  function digits(n) {
    var abs = Math.abs(n);
    var cents = Math.round(abs * 100) / 100;
    return Math.abs(abs - cents) < 1e-8 ? 2 : 4;
  }

  function money(value, places) {
    var n = finite(value);
    if (n == null) return '\u2014';
    var d = places == null ? digits(n) : places;
    var body = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: d });
    return (n < 0 ? '\u2212' : '') + '$' + body;
  }

  function signedMoney(value) {
    var n = finite(value);
    if (n == null) return '\u2014';
    return (n > 0 ? '+' : '') + money(n, 2);
  }

  function signedPct(value) {
    var n = finite(value);
    if (n == null) return '\u2014';
    var body = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    var mark = n > 0 ? '+' : n < 0 ? '\u2212' : '';
    return mark + body + '%';
  }

  function tone(value) {
    var n = finite(value);
    if (n == null || n === 0) return '';
    return n < 0 ? 'is-down' : 'is-up';
  }

  function dayLabel(iso) {
    var parts = String(iso || '').slice(0, 10).split('-');
    var month = MONTHS[Number(parts[1]) - 1];
    if (!month || parts.length < 3 || !/^\d{4}$/.test(parts[0])) return iso ? String(iso) : '\u2014';
    return month + ' ' + Number(parts[2]) + ', ' + parts[0];
  }

  function etDay(value) {
    if (value == null || value === '') return '';
    var text = String(value);
    if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return text;
    var date = new Date(text);
    if (isNaN(date.getTime())) {
      var match = text.match(/^(\d{4}-\d{2}-\d{2})/);
      return match ? match[1] : '';
    }
    var formatted = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(date);
    return /^\d{4}-\d{2}-\d{2}$/.test(formatted) ? formatted : '';
  }

  function whenLabel(value) {
    if (value == null || value === '') return '\u2014';
    var text = String(value);
    if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return dayLabel(text);
    var date = new Date(text);
    if (isNaN(date.getTime())) return text;
    var formatted = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      month: 'short', day: 'numeric', year: 'numeric',
      hour: 'numeric', minute: '2-digit', hour12: true
    }).format(date);
    return formatted + ' ET';
  }

  function addDays(iso, days) {
    var parts = String(iso).split('-');
    var utc = new Date(Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]) + days));
    var y = utc.getUTCFullYear();
    var m = String(utc.getUTCMonth() + 1);
    var d = String(utc.getUTCDate());
    if (m.length < 2) m = '0' + m;
    if (d.length < 2) d = '0' + d;
    return y + '-' + m + '-' + d;
  }

  function etClock(date) {
    var fmt = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short'
    });
    var parts = {};
    fmt.formatToParts(date).forEach(function (part) { parts[part.type] = part.value; });
    var hour = Number(parts.hour);
    if (hour === 24) hour = 0;
    return { iso: parts.year + '-' + parts.month + '-' + parts.day, minutes: hour * 60 + Number(parts.minute) };
  }

  function closeMinutes(iso) {
    return EARLY[iso] ? 13 * 60 : 16 * 60;
  }

  function etStamp(iso, hour, minute) {
    function at(offset) {
      var hh = hour < 10 ? '0' + hour : String(hour);
      var mm = minute < 10 ? '0' + minute : String(minute);
      return new Date(iso + 'T' + hh + ':' + mm + ':00' + offset);
    }
    var est = at('-05:00');
    var clock = etClock(est);
    if (clock.iso === iso && clock.minutes === hour * 60 + minute) return est;
    return at('-04:00');
  }

  function previousTradingDay(iso) {
    var cursor = addDays(iso, -1);
    var guard = 0;
    while (guard < 12 && !isTradingDay(cursor)) {
      cursor = addDays(cursor, -1);
      guard += 1;
    }
    return isTradingDay(cursor) ? cursor : '';
  }

  function marketOpen(date) {
    var clock = etClock(date);
    if (!isTradingDay(clock.iso)) return false;
    return clock.minutes >= 9 * 60 + 30 && clock.minutes < closeMinutes(clock.iso);
  }

  function lastSessionClose(date) {
    var clock = etClock(date);
    var day = clock.iso;
    if (!(isTradingDay(day) && clock.minutes >= closeMinutes(day))) day = previousTradingDay(day);
    if (!day) return null;
    var mins = closeMinutes(day);
    return etStamp(day, Math.floor(mins / 60), mins % 60);
  }

  function isBookStale(book, now) {
    var balances = book.balances || {};
    var raw = balances.asOf || book.generatedAt;
    var asOf = raw ? new Date(raw) : null;
    if (!asOf || isNaN(asOf.getTime())) return false;
    if (marketOpen(now)) return now.getTime() - asOf.getTime() > 30 * 60 * 1000;
    var closeAt = lastSessionClose(now);
    return !!(closeAt && asOf.getTime() < closeAt.getTime());
  }

  function isTradingDay(iso) {
    var parts = String(iso).split('-');
    if (parts.length < 3) return false;
    var utc = new Date(Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])));
    var dow = utc.getUTCDay();
    if (dow === 0 || dow === 6) return false;
    return !CLOSED[iso];
  }

  function snapshotDate(book) {
    var balances = book.balances || {};
    var fromAsOf = balances.asOf ? etDay(balances.asOf) : '';
    if (fromAsOf) return fromAsOf;
    var fromGenerated = book.generatedAt ? etDay(book.generatedAt) : '';
    if (fromGenerated) return fromGenerated;
    var stamped = String(balances.asOfEt || '').match(/^(\d{4}-\d{2}-\d{2})/);
    if (stamped) return stamped[1];
    var today = book.today || {};
    return today.date ? String(today.date).slice(0, 10) : '';
  }

  function pick(row, keys) {
    if (!row) return undefined;
    for (var i = 0; i < keys.length; i++) {
      if (row[keys[i]] != null && row[keys[i]] !== '') return row[keys[i]];
    }
    return undefined;
  }

  function columnUsed(rows, col) {
    if (col.keep) return true;
    for (var i = 0; i < rows.length; i++) {
      if (typeof rows[i] === 'string') continue;
      if (pick(rows[i], col.pick) != null) return true;
    }
    return false;
  }

  function sideText(value) {
    var text = String(value);
    if (!text) return '\u2014';
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  function qtyText(value) {
    var n = finite(value);
    if (n == null) return value == null ? '\u2014' : String(value);
    if (Math.abs(n - Math.round(n)) < 1e-8) return String(Math.round(n));
    return n.toLocaleString('en-US', { maximumFractionDigits: 4 });
  }

  function rText(value) {
    var n = finite(value);
    if (n == null) return '\u2014';
    var body = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    var mark = n > 0 ? '+' : n < 0 ? '\u2212' : '';
    return mark + body + 'R';
  }

  function cellValue(row, col) {
    if (typeof row === 'string') return col.label === 'Symbol' ? { text: row } : { text: '\u2014' };
    var value = pick(row, col.pick);
    if (value == null) return { text: '\u2014' };
    if (col.when) return { text: whenLabel(value) };
    if (col.money) return { text: signedMoney(value), tone: tone(value), num: true };
    if (col.price) return { text: money(value), num: true };
    if (col.r) return { text: rText(value), tone: tone(value), num: true };
    if (col.label === 'Side') return { text: sideText(value) };
    if (col.label === 'Qty') return { text: qtyText(value), num: true };
    return { text: String(value) };
  }

  function stat(label, value, className) {
    var node = el('p', className ? 'paper-stat ' + className : 'paper-stat');
    node.appendChild(el('span', '', label));
    node.appendChild(el('b', '', value));
    return node;
  }

  function chip(text, label) {
    var node = el('span', 'dt-chip', text);
    if (label) node.setAttribute('aria-label', label);
    return node;
  }

  function emptyNote(text) {
    return el('p', 'paper-log-empty', text);
  }

  function scrollTable(label, columns, rows) {
    var region = el('div', 'dt-scroll');
    region.tabIndex = 0;
    region.setAttribute('role', 'region');
    region.setAttribute('aria-label', label);
    var table = el('table', 'dt-table');
    var caption = el('caption', 'visually-hidden', label);
    table.appendChild(caption);
    var thead = document.createElement('thead');
    var headRow = document.createElement('tr');
    columns.forEach(function (col) {
      var th = el('th', col.num ? 'is-num' : '', col.label);
      th.scope = 'col';
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);
    var tbody = document.createElement('tbody');
    rows.forEach(function (row) {
      var tr = document.createElement('tr');
      if (row && (row.symbol || row.ticker)) tr.setAttribute('data-symbol', String(row.symbol || row.ticker));
      columns.forEach(function (col) {
        var value = cellValue(row, col);
        var td = el('td', [value.tone, value.num ? 'is-num' : '', value.wrap ? 'dt-wrap' : ''].filter(Boolean).join(' '), value.text);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    region.appendChild(table);
    return region;
  }

  function tradeTable(label, columns, rows, mount) {
    clear(mount);
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) {
      mount.appendChild(emptyNote('No trades yet'));
      return;
    }
    var used = columns.filter(function (col) { return columnUsed(list, col); });
    if (!used.length) used = [columns[0]];
    mount.appendChild(scrollTable(label, used, list));
  }

  function appendInline(parent, text) {
    var src = String(text == null ? '' : text);
    src = src.replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1');
    src = src.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1');
    var re = /(`[^`\n]+`)|(\*\*[^*\n]+\*\*)/g;
    var last = 0;
    var match;
    while ((match = re.exec(src))) {
      if (match.index > last) parent.appendChild(document.createTextNode(src.slice(last, match.index)));
      if (match[1]) parent.appendChild(el('code', '', match[1].slice(1, -1)));
      else parent.appendChild(el('strong', '', match[2].slice(2, -2)));
      last = match.index + match[0].length;
    }
    if (last < src.length) parent.appendChild(document.createTextNode(src.slice(last)));
  }

  function splitCells(line) {
    var raw = String(line).trim();
    if (raw.charAt(0) === '|') raw = raw.slice(1);
    if (raw.charAt(raw.length - 1) === '|') raw = raw.slice(0, -1);
    return raw.split('|').map(function (cell) { return cell.trim(); });
  }

  function isRule(line) {
    if (String(line).indexOf('-') === -1) return false;
    var cells = splitCells(line);
    if (!cells.length) return false;
    return cells.every(function (cell) { return /^:?-{3,}:?$/.test(cell.replace(/\s/g, '')); });
  }

  function alignOf(cell) {
    var token = String(cell).replace(/\s/g, '');
    var left = token.charAt(0) === ':';
    var right = token.charAt(token.length - 1) === ':';
    if (left && right) return 'dt-align-center';
    if (right) return 'dt-align-right';
    return '';
  }

  function renderBlocks(root, markdown) {
    var lines = String(markdown || '').replace(/\r\n/g, '\n').split('\n');
    var i = 0;
    while (i < lines.length) {
      var line = lines[i];
      if (!line.trim()) { i += 1; continue; }
      if (/^```/.test(line.trim())) {
        var fence = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i].trim())) {
          fence.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        var pre = el('pre');
        pre.appendChild(el('code', '', fence.join('\n')));
        root.appendChild(pre);
        continue;
      }
      var heading = line.match(/^(#{1,4})\s+(.+)$/);
      if (heading) {
        var node = heading[1].length <= 1 ? el('p', 'dt-plan-title') : el('h3');
        appendInline(node, heading[2]);
        root.appendChild(node);
        i += 1;
        continue;
      }
      if (line.indexOf('|') !== -1 && i + 1 < lines.length && isRule(lines[i + 1])) {
        var headers = splitCells(line);
        var aligns = splitCells(lines[i + 1]).map(alignOf);
        i += 2;
        var body = [];
        while (i < lines.length && lines[i].indexOf('|') !== -1 && lines[i].trim()) {
          body.push(splitCells(lines[i]));
          i += 1;
        }
        root.appendChild(markdownTable(headers, aligns, body));
        continue;
      }
      if (/^\s*[-*]\s+/.test(line)) {
        var ul = document.createElement('ul');
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
          var li = document.createElement('li');
          appendInline(li, lines[i].replace(/^\s*[-*]\s+/, ''));
          ul.appendChild(li);
          i += 1;
        }
        root.appendChild(ul);
        continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        var ol = document.createElement('ol');
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          var item = document.createElement('li');
          appendInline(item, lines[i].replace(/^\s*\d+\.\s+/, ''));
          ol.appendChild(item);
          i += 1;
        }
        root.appendChild(ol);
        continue;
      }
      var para = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4})\s+/.test(lines[i]) && !/^\s*[-*]\s+/.test(lines[i]) && !/^\s*\d+\.\s+/.test(lines[i]) && !/^```/.test(lines[i].trim()) && !(lines[i].indexOf('|') !== -1 && i + 1 < lines.length && isRule(lines[i + 1]))) {
        para.push(lines[i].replace(/^>\s?/, ''));
        i += 1;
      }
      var p = document.createElement('p');
      appendInline(p, para.join(' '));
      root.appendChild(p);
    }
  }

  function markdownTable(headers, aligns, body) {
    var region = el('div', 'dt-scroll');
    region.tabIndex = 0;
    region.setAttribute('role', 'region');
    region.setAttribute('aria-label', 'Plan table');
    var table = el('table', 'dt-table');
    table.appendChild(el('caption', 'visually-hidden', 'Plan table'));
    var thead = document.createElement('thead');
    var headRow = document.createElement('tr');
    headers.forEach(function (header, index) {
      var th = document.createElement('th');
      th.scope = 'col';
      if (aligns[index]) th.className = aligns[index];
      appendInline(th, header);
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);
    var tbody = document.createElement('tbody');
    body.forEach(function (cells) {
      var tr = document.createElement('tr');
      var width = Math.max(headers.length, cells.length);
      for (var c = 0; c < width; c++) {
        var td = document.createElement('td');
        if (aligns[c]) td.className = aligns[c];
        appendInline(td, cells[c] == null ? '' : cells[c]);
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    region.appendChild(table);
    return region;
  }

  function splitSections(markdown) {
    var lines = String(markdown || '').replace(/\r\n/g, '\n').split('\n');
    var preamble = [];
    var sections = [];
    var current = null;
    lines.forEach(function (line) {
      var match = line.match(/^##\s+(.+)$/);
      if (match) {
        current = { title: match[1].trim(), lines: [] };
        sections.push(current);
      } else if (current) current.lines.push(line);
      else preamble.push(line);
    });
    return { preamble: preamble.join('\n').trim(), sections: sections };
  }

  function renderPlan(plan) {
    var mount = document.getElementById('plan');
    if (!mount) return;
    clear(mount);
    var markdown = plan && plan.markdown ? String(plan.markdown) : '';
    if (!markdown.trim()) {
      mount.appendChild(emptyNote('No plan in this book yet.'));
      return;
    }
    var parts = splitSections(markdown);
    if (!parts.sections.length) {
      var folded = el('details', 'dt-fold');
      folded.appendChild(el('summary', '', plan && plan.date ? "Today's plan · " + dayLabel(plan.date) : "Today's plan"));
      var body = el('div', 'dt-md');
      renderBlocks(body, markdown);
      folded.appendChild(body);
      mount.appendChild(folded);
      return;
    }
    if (parts.preamble) {
      var lead = el('div', 'dt-md');
      renderBlocks(lead, parts.preamble);
      mount.appendChild(lead);
    }
    parts.sections.forEach(function (section) {
      var details = el('details', 'dt-fold');
      var summary = el('summary');
      var label = el('span', 'dt-sum');
      appendInline(label, section.title);
      summary.appendChild(label);
      details.appendChild(summary);
      var body = el('div', 'dt-md');
      renderBlocks(body, section.lines.join('\n'));
      details.appendChild(body);
      mount.appendChild(details);
    });
  }

  function renderReview(review) {
    var mount = document.getElementById('review');
    if (!mount) return;
    clear(mount);
    var markdown = review && review.markdown ? String(review.markdown) : '';
    if (!markdown.trim()) {
      mount.appendChild(emptyNote('No review in this book yet.'));
      return;
    }
    var details = el('details', 'dt-fold');
    var label = 'Latest review';
    if (review && review.date) label += ' · ' + dayLabel(review.date);
    var summary = el('summary');
    summary.appendChild(el('span', 'dt-sum', label));
    details.appendChild(summary);
    var body = el('div', 'dt-md');
    renderBlocks(body, markdown);
    details.appendChild(body);
    mount.appendChild(details);
  }

  function renderRules(book) {
    var mount = document.getElementById('rules');
    if (!mount) return;
    clear(mount);
    var rules = Array.isArray(book.rulesSummary) ? book.rulesSummary.filter(function (rule) {
      return rule != null && rule !== '';
    }) : [];
    if (!rules.length) {
      mount.appendChild(emptyNote('No rules in this book yet.'));
      return;
    }
    var details = el('details', 'dt-fold');
    var version = book.rulesVersion != null && String(book.rulesVersion) ? 'Rules v' + String(book.rulesVersion) : 'Rules';
    var summary = el('summary');
    summary.appendChild(el('span', 'dt-sum', version));
    details.appendChild(summary);
    var list = document.createElement('ul');
    rules.forEach(function (rule) {
      list.appendChild(el('li', '', typeof rule === 'string' ? rule : String(rule)));
    });
    details.appendChild(list);
    mount.appendChild(details);
  }

  function shortLabel(value) {
    if (value === true || value === 'yes' || value === 'Yes') return 'Yes';
    if (value === false || value === 'no' || value === 'No') return 'No';
    if (value == null || value === '') return '\u2014';
    return String(value);
  }

  function rvolText(row) {
    var value = row.rvol != null ? row.rvol : (row.orRvol != null ? row.orRvol : row.pmRvol);
    var n = finite(value);
    if (n == null) return '\u2014';
    var text = n.toLocaleString('en-US', { maximumFractionDigits: 2 });
    if (row.provisional === true) text += ' provisional';
    return text;
  }

  function renderWatch(watch) {
    var mount = document.getElementById('watch');
    if (!mount) return;
    clear(mount);
    var data = watch || {};
    var names = Array.isArray(data.names) ? data.names : [];
    var bits = [];
    if (data.date) bits.push(dayLabel(data.date));
    if (data.phase) bits.push(String(data.phase));
    if (names.length) bits.push(String(names.length) + (names.length === 1 ? ' name' : ' names'));
    if (bits.length) mount.appendChild(el('p', 'paper-fine', bits.join(' · ')));
    if (!names.length) {
      mount.appendChild(emptyNote('No names in this book yet.'));
      return;
    }
    var showShort = names.some(function (row) {
      return row && (row.shortEligible != null || row.shortOk != null);
    });
    var columns = [
      { label: 'Symbol', pick: ['symbol'] },
      { label: 'Gap', pick: ['gapPct'], num: true },
      { label: 'RVOL', pick: ['rvol'], num: true },
      { label: 'Prev close', pick: ['prevClose'], num: true }
    ];
    if (showShort) columns.push({ label: 'Short OK', pick: ['shortEligible'] });
    var region = el('div', 'dt-scroll');
    region.tabIndex = 0;
    region.setAttribute('role', 'region');
    region.setAttribute('aria-label', 'Watchlist');
    var table = el('table', 'dt-table');
    table.appendChild(el('caption', 'visually-hidden', 'Watchlist'));
    var thead = document.createElement('thead');
    var headRow = document.createElement('tr');
    columns.forEach(function (col) {
      var th = el('th', col.num ? 'is-num' : '', col.label);
      th.scope = 'col';
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);
    var tbody = document.createElement('tbody');
    names.forEach(function (row) {
      var item = row || {};
      var tr = document.createElement('tr');
      if (item.symbol) tr.setAttribute('data-symbol', String(item.symbol));
      tr.appendChild(el('td', '', item.symbol ? String(item.symbol) : '\u2014'));
      tr.appendChild(el('td', 'is-num', signedPct(item.gapPct)));
      tr.appendChild(el('td', 'is-num', rvolText(item)));
      tr.appendChild(el('td', 'is-num', money(item.prevClose)));
      if (showShort) {
        var flag = item.shortEligible != null ? item.shortEligible : item.shortOk;
        tr.appendChild(el('td', '', shortLabel(flag)));
      }
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    region.appendChild(table);
    mount.appendChild(region);
  }

  function violationText(list) {
    if (list == null || list === '') return 'None';
    if (!Array.isArray(list)) return String(list);
    var parts = list.map(function (item) {
      if (item == null || item === '') return '';
      if (typeof item === 'string') return item;
      if (typeof item === 'object') return item.text || item.message || item.reason || item.rule || '';
      return String(item);
    }).filter(Boolean);
    return parts.length ? parts.join('; ') : 'None';
  }

  function renderLog(rows) {
    var mount = document.getElementById('dailyLog');
    if (!mount) return;
    clear(mount);
    var list = Array.isArray(rows) ? rows.slice() : [];
    if (!list.length) {
      mount.appendChild(emptyNote('No sessions logged yet.'));
      return;
    }
    list.sort(function (a, b) {
      var left = String((a && a.date) || '');
      var right = String((b && b.date) || '');
      if (left === right) return 0;
      if (!left) return 1;
      if (!right) return -1;
      return left < right ? 1 : -1;
    });
    function logCell(label, className, text) {
      var td = el('td', className);
      td.appendChild(el('span', 'dt-label', label));
      td.appendChild(el('span', 'dt-val', text));
      return td;
    }
    function logTable(rows, label) {
      var region = el('div', 'dt-scroll dt-log');
      region.tabIndex = 0;
      region.setAttribute('role', 'region');
      region.setAttribute('aria-label', label);
      var table = el('table', 'dt-table');
      table.appendChild(el('caption', 'visually-hidden', label + '. Process score is graded separately from P&L.'));
      var thead = document.createElement('thead');
      var headRow = document.createElement('tr');
      var logHeads = ['Date', 'Trades', 'W/L', 'P&L', 'Process', 'Violations'];
      logHeads.forEach(function (name, index) {
        var th = el('th', index === 1 || index === 2 || index === 3 ? 'is-num' : '', name);
        th.scope = 'col';
        headRow.appendChild(th);
      });
      thead.appendChild(headRow);
      table.appendChild(thead);
      var tbody = document.createElement('tbody');
      rows.forEach(function (row) {
        var item = row || {};
        var tr = document.createElement('tr');
        var date = item.date ? dayLabel(item.date) : '\u2014';
        if (item.partialSession === true) date += ' · partial';
        if (item.halted === true) date += ' · halted';
        tr.appendChild(logCell('Date', '', date));
        tr.appendChild(logCell('Trades', 'is-num', item.trades == null ? '\u2014' : String(item.trades)));
        var wins = item.wins == null ? '\u2014' : String(item.wins);
        var losses = item.losses == null ? '\u2014' : String(item.losses);
        tr.appendChild(logCell('W/L', 'is-num', wins + '/' + losses));
        var pnl = signedMoney(item.pnl);
        if (finite(item.pnlPct) != null) pnl += ' · ' + signedPct(item.pnlPct);
        tr.appendChild(logCell('P&L', 'is-num ' + tone(item.pnl), pnl));
        var score = finite(item.processScore);
        var scoreText = score == null ? '\u2014' : (Math.abs(score - Math.round(score)) < 1e-8 ? String(Math.round(score)) : score.toFixed(1)) + '/10';
        tr.appendChild(logCell('Process', '', scoreText));
        tr.appendChild(logCell('Violations', 'dt-wrap', violationText(item.violations)));
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      region.appendChild(table);
      return region;
    }
    var today = String((list[0] && list[0].date) || '');
    var current = [];
    var older = [];
    list.forEach(function (row) {
      if (today && String((row && row.date) || '') === today) current.push(row);
      else older.push(row);
    });
    mount.appendChild(logTable(current, 'Daily log'));
    if (older.length) {
      var details = el('details', 'dt-fold');
      details.appendChild(el('summary', '', 'Older days'));
      details.appendChild(logTable(older, 'Older days'));
      mount.appendChild(details);
    }
  }

  function renderBalances(book) {
    var stats = document.getElementById('balanceStats');
    var asOf = document.getElementById('asOf');
    var balances = book.balances || {};
    var today = book.today || {};
    var account = book.account || {};
    if (asOf) {
      clear(asOf);
      var stamp = '';
      if (balances.asOfEt) stamp = 'As of ' + String(balances.asOfEt);
      else if (balances.asOf || book.generatedAt) stamp = 'As of ' + whenLabel(balances.asOf || book.generatedAt);
      if (stamp) asOf.appendChild(document.createTextNode(stamp));
      if (book.stale === true || isBookStale(book, new Date())) {
        var staleLabel = book.staleReason
          ? 'Stale. ' + String(book.staleReason)
          : (marketOpen(new Date())
            ? 'Stale. The book is more than 30 minutes old during the session.'
            : 'Stale. The book is older than the last session close.');
        asOf.appendChild(chip('Stale', staleLabel));
      }
      var log = Array.isArray(book.dailyLog) ? book.dailyLog : [];
      var sessionDate = today.date || snapshotDate(book);
      var session = null;
      for (var i = 0; i < log.length; i++) {
        if (log[i] && String(log[i].date) === String(sessionDate)) session = log[i];
      }
      if (session && session.partialSession === true) {
        asOf.appendChild(chip('Partial', 'Partial session. The book did not cover the full day.'));
      }
      var gate = book.entryGate;
      if (today.halted === true) {
        asOf.appendChild(chip('Halted', today.haltReason ? 'Halted. ' + String(today.haltReason) : 'Halted for the day.'));
        if (today.haltReason) asOf.appendChild(el('span', '', String(today.haltReason)));
      } else if (gate && gate.entriesPaused === true) {
        asOf.appendChild(chip('Entries paused', gate.pauseSince ? 'Entries paused since ' + String(gate.pauseSince) + '.' : 'New entries are paused.'));
      } else if (gate && gate.drawdownBlocked === true) {
        asOf.appendChild(chip('Entries blocked', gate.drawdownReason ? 'Entries blocked. ' + String(gate.drawdownReason) : 'Entries blocked by drawdown gate.'));
      } else {
        asOf.appendChild(chip('Active', 'Active. The day is not halted.'));
      }
    }
    if (!stats) return;
    clear(stats);
    var versus = finite(balances.versusStartUsd);
    if (versus == null && finite(balances.equity) != null && finite(account.startingEquity) != null) {
      versus = finite(balances.equity) - finite(account.startingEquity);
    }
    var versusPct = finite(balances.versusStartPct);
    if (versusPct == null && versus != null && finite(account.startingEquity)) {
      versusPct = (versus / finite(account.startingEquity)) * 100;
    }
    var pnl = finite(today.realizedPnl);
    if (pnl == null) pnl = finite(today.pnl);
    var trades = finite(today.trades);
    var cap = finite(today.maxTrades);
    if (cap == null || cap <= 0) cap = MAX_TRADES;
    var openCount = Array.isArray(book.openPositions) ? book.openPositions.length : null;
    var score = session ? finite(session.processScore) : null;
    var scoreText = score == null ? '\u2014' : (Math.abs(score - Math.round(score)) < 1e-8 ? String(Math.round(score)) : score.toFixed(1)) + '/10, graded separately from P&L';
    stats.appendChild(stat('Equity', money(balances.equity, 2)));
    stats.appendChild(stat('Vs start', (versus == null ? '\u2014' : signedMoney(versus)) + ' · ' + signedPct(versusPct), tone(versus)));
    stats.appendChild(stat("Today's P&L", pnl == null ? '\u2014' : signedMoney(pnl), tone(pnl)));
    stats.appendChild(stat('Trades today', trades == null ? '\u2014' : String(trades) + '/' + String(cap)));
    stats.appendChild(stat('Open positions', openCount == null ? '\u2014' : String(openCount)));
    stats.appendChild(stat('Process', scoreText));
  }

  function setBookBusy(busy) {
    var root = document.getElementById('dayBook');
    if (!root) return;
    if (busy) root.setAttribute('aria-busy', 'true');
    else root.removeAttribute('aria-busy');
  }

  function setStatus(text) {
    var status = document.getElementById('status');
    if (!status) return;
    status.textContent = text == null ? '' : String(text);
  }

  function retryButton() {
    return document.getElementById('dayRetry');
  }

  function setRetryVisible(visible) {
    var retry = retryButton();
    if (!retry) return;
    retry.hidden = !visible;
    if (visible) retry.removeAttribute('aria-disabled');
    else retry.setAttribute('aria-disabled', 'true');
  }

  function setRetryBusy(busy) {
    var retry = retryButton();
    if (!retry || retry.hidden) return;
    if (busy) retry.setAttribute('aria-disabled', 'true');
    else retry.removeAttribute('aria-disabled');
  }

  function focusNode(node) {
    if (!node || typeof node.focus !== 'function') return;
    try { node.focus({ preventScroll: true }); }
    catch (err) { node.focus(); }
  }

  function focusRetry() {
    var retry = retryButton();
    if (retry && !retry.hidden) focusNode(retry);
  }

  function focusBookHeading() {
    var heading = document.querySelector('#dayBook h1');
    if (!heading) heading = document.getElementById('dayBook');
    if (!heading) return;
    if (!heading.hasAttribute('tabindex')) heading.setAttribute('tabindex', '-1');
    focusNode(heading);
  }

  function clearBookView() {
    stopQuotes();
    quoteBook = null;
    ['entryNote', 'asOf', 'balanceStats', 'openPositions', 'closedTrades', 'dailyLog', 'review', 'plan', 'watch', 'rules'].forEach(function (id) {
      clear(document.getElementById(id));
    });
  }

  function fail() {
    var restoreRetryFocus = bookFromRetry;
    bookLoading = false;
    bookFromRetry = false;
    setBookBusy(false);
    clearBookView();
    setStatus('The day-trade book did not load.');
    setRetryVisible(true);
    if (restoreRetryFocus) focusRetry();
  }

  function sentence(text) {
    var value = String(text || '').replace(/\s+/g, ' ').trim();
    if (!value) return '';
    return /[.!?]$/.test(value) ? value : value + '.';
  }

  function rExact(value) {
    var n = finite(value);
    if (n == null) return '';
    var body = Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 4 });
    var mark = n > 0 ? '+' : n < 0 ? '\u2212' : '';
    return mark + body + 'R';
  }

  function renderEntryNote(book) {
    var node = document.getElementById('entryNote');
    if (!node) return;
    clear(node);
    var gate = book && book.entryGate;
    if (!gate || typeof gate !== 'object') return;
    var parts = [];
    if (gate.entriesPaused === true) {
      parts.push('New entries are paused pending a strategy that passes backtest and forward testing.');
    }
    if (gate.drawdownBlocked === true && gate.drawdownReason) {
      parts.push(sentence(gate.drawdownReason));
    }
    var live = gate.liveMeanR;
    if (live && live.belowBound === true) {
      var bound = rExact(live.ciLow);
      var lead = 'Live mean R';
      if (finite(live.meanR) != null) lead += ' is ' + rExact(live.meanR);
      if (finite(live.trades) != null) {
        var count = Number(live.trades);
        lead += ' over ' + String(count) + (count === 1 ? ' trade' : ' trades');
      }
      lead += bound
        ? ', below the v1.1 backtest 95% CI lower bound of ' + bound + '.'
        : ', below the v1.1 backtest 95% CI lower bound.';
      parts.push(lead);
      if (live.note) parts.push(sentence(live.note));
    }
    if (!parts.length) return;
    parts.push('Informational only.');
    node.textContent = parts.join(' ');
  }

  function closedOrderMs(row) {
    if (!row || typeof row !== 'object') return null;
    var stamp = row.exitAt || row.closedAt;
    if (stamp) {
      var parsed = new Date(stamp);
      if (!isNaN(parsed.getTime())) return parsed.getTime();
    }
    var day = row.date ? String(row.date).slice(0, 10) : '';
    if (/^\d{4}-\d{2}-\d{2}$/.test(day)) {
      var close = etStamp(day, 16, 0);
      if (close && !isNaN(close.getTime())) return close.getTime();
    }
    var ts = finite(row.entryTs);
    if (ts == null) return null;
    return ts < 1e12 ? ts * 1000 : ts;
  }

  function closedNewestFirst(rows) {
    if (!Array.isArray(rows)) return rows;
    var list = rows.slice();
    list.sort(function (a, b) {
      var left = closedOrderMs(a);
      var right = closedOrderMs(b);
      if (left === right) return 0;
      if (left == null) return 1;
      if (right == null) return -1;
      return left < right ? 1 : -1;
    });
    return list;
  }

  function render(book) {
    if (!book || typeof book !== 'object' || Array.isArray(book)) { fail(); return; }
    var restoreHeadingFocus = bookFromRetry;
    try {
      clearBookView();
      setBookBusy(false);
      setStatus('');
      setRetryVisible(false);
      renderEntryNote(book);
      renderBalances(book);
      renderPlan(book.latestPlan || {});
      renderWatch(book.watchlist || {});
      tradeTable('Open positions', OPEN_COLS, book.openPositions, document.getElementById('openPositions'));
      tradeTable('Closed trades', CLOSED_COLS, closedNewestFirst(book.closedTrades), document.getElementById('closedTrades'));
      renderLog(book.dailyLog);
      renderReview(book.latestReview || {});
      renderRules(book);
      startQuotes(book);
      bookLoading = false;
      bookFromRetry = false;
      if (restoreHeadingFocus) focusBookHeading();
    } catch (err) {
      fail();
    }
  }

  function renderShadow(doc) {
    var mount = document.getElementById('shadow');
    if (!mount) return;
    clear(mount);
    var summary = doc && doc.summary && doc.summary.byVariant;
    var names = summary ? Object.keys(summary).filter(function (name) {
      return summary[name] && summary[name].count;
    }) : [];
    if (!names.length) {
      mount.appendChild(el('p', '', 'No shadow variants yet.'));
      return;
    }
    var scroll = el('div', 'dt-scroll dt-log');
    var table = el('table', 'dt-table');
    var head = el('thead');
    var headRow = el('tr');
    ['Variant', 'Count', 'Mean R', '95% CI'].forEach(function (label) {
      headRow.appendChild(el('th', label === 'Variant' ? '' : 'is-num', label));
    });
    head.appendChild(headRow);
    table.appendChild(head);
    var body = el('tbody');
    names.forEach(function (name) {
      var stats = summary[name];
      if (blockedText(name) === '') return;
      var ci = Array.isArray(stats.ci95) && stats.ci95.length === 2
        ? Number(stats.ci95[0]).toFixed(2) + ' to ' + Number(stats.ci95[1]).toFixed(2)
        : '\u2014';
      var mean = stats.meanR == null ? '\u2014' : Number(stats.meanR).toFixed(2);
      var tr = el('tr');
      var variant = el('td');
      variant.appendChild(el('span', 'dt-label', 'Variant'));
      variant.appendChild(el('span', 'dt-val', blockedText(name)));
      tr.appendChild(variant);
      ['Count', 'Mean R', '95% CI'].forEach(function (label, index) {
        var value = [String(stats.count), mean, ci][index];
        var td = el('td', 'is-num');
        td.appendChild(el('span', 'dt-label', label));
        td.appendChild(el('span', 'dt-val', value));
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    table.appendChild(body);
    scroll.appendChild(table);
    mount.appendChild(scroll);
    mount.appendChild(el('p', 'paper-fine', 'A variant is not promoted until it has at least 60 signals and the lower bound of this interval is above 0. This page does not promote one.'));
  }

  function feedLabel(value) {
    var text = String(value || '').toLowerCase();
    if (text === 'sip' || text === 'alpaca_sip_1m') return 'SIP';
    if (text === 'iex' || text === 'alpaca_iex_1m') return 'IEX';
    return '';
  }
  function summaryFeed(summary) {
    var hosts = [summary, summary.overall];
    var names = ['feed', 'source'];
    for (var i = 0; i < hosts.length; i++) {
      var host = hosts[i];
      if (!host || typeof host !== 'object') continue;
      for (var j = 0; j < names.length; j++) {
        if (host[names[j]] != null && host[names[j]] !== '') return host[names[j]];
      }
    }
    return '';
  }
  function renderSipSummary(summary) {
    var mount = document.getElementById('shadow');
    if (!mount || !summary || typeof summary !== 'object') return;
    var overall = summary.overall && typeof summary.overall === 'object' ? summary.overall : null;
    if (!overall) return;
    var label = feedLabel(summaryFeed(summary));
    if (!label) return;
    var prior = mount.querySelectorAll('.dt-sip');
    for (var s = 0; s < prior.length; s++) prior[s].parentNode.removeChild(prior[s]);
    var bits = [label];
    if (finite(overall.triggered) != null && finite(overall.count) != null) {
      bits.push(String(overall.triggered) + '/' + String(overall.count) + ' triggered');
    }
    if (finite(overall.total_r_net) != null) bits.push(rExact(overall.total_r_net) + ' net');
    mount.appendChild(el('p', 'paper-fine dt-sip', bits.join(' · ')));
  }

  var BLOCKED = [/E\*?TRADE/i, /ETRADE/i, /Royal Caribbean/i, /\bRCL\b/i, /\bCody\b/i, /\bBrooks\b/i];
  var quoteTimer = 0;
  var quoteDelay = 20000;

  function blockedText(value) {
    var text = value == null ? '' : String(value);
    for (var i = 0; i < BLOCKED.length; i++) if (BLOCKED[i].test(text)) return '';
    return text;
  }

  function tickerOk(symbol) {
    return /^[A-Z][A-Z0-9.-]{0,9}$/.test(symbol) && !BLOCKED.some(function (re) { return re.test(symbol); });
  }

  function quoteNumber(value) {
    if (value == null || value === '') return null;
    var n = Number(String(value).replace(/[,+%]/g, ''));
    return isFinite(n) ? n : null;
  }

  function quoteCell(main, sub) {
    var td = el('td', 'is-num dt-live-col');
    td.appendChild(document.createTextNode(main));
    if (sub) td.appendChild(el('span', 'dt-qsub', sub));
    return td;
  }

  function rowFor(root, symbol) {
    var rows = document.querySelectorAll(root + ' tr[data-symbol]');
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].getAttribute('data-symbol') === symbol) return rows[i];
    }
    return null;
  }

  function armLiveColumns(book) {
    var watch = document.querySelector('#watch table');
    if (watch && !watch.querySelector('.dt-live-col')) {
      var head = watch.querySelector('thead tr');
      ['Last', 'Change', 'To long', 'To short'].forEach(function (name) {
        var th = el('th', 'is-num dt-live-col', name);
        th.scope = 'col';
        head.appendChild(th);
      });
      watch.querySelectorAll('tbody tr').forEach(function (row) {
        for (var i = 0; i < 4; i++) row.appendChild(el('td', 'is-num dt-live-col', '\u2014'));
      });
      var note = el('p', 'dt-unofficial', 'Live quotes are unofficial until the book is updated. They are not a fill.');
      var mount = document.getElementById('watch');
      if (mount && watch.parentNode) mount.insertBefore(note, watch.parentNode);
    }
    var open = document.querySelector('#openPositions table');
    if (open && !open.querySelector('.dt-live-col')) {
      var openHead = open.querySelector('thead tr');
      ['Last', 'Unrealized'].forEach(function (name) {
        var th = el('th', 'is-num dt-live-col', name);
        th.scope = 'col';
        openHead.appendChild(th);
      });
      open.querySelectorAll('tbody tr').forEach(function (row) {
        row.appendChild(el('td', 'is-num dt-live-col', '\u2014'));
        row.appendChild(el('td', 'is-num dt-live-col', '\u2014'));
      });
      var openNote = el('p', 'dt-unofficial', 'Live, unofficial until booked.');
      var openMount = document.getElementById('openPositions');
      if (openMount && open.parentNode) openMount.insertBefore(openNote, open.parentNode);
    }
    book.watchlist = book.watchlist || {};
  }

  function paintQuote(book, quote) {
    var symbol = blockedText(quote.symbol).toUpperCase();
    if (!tickerOk(symbol)) return;
    var last = quoteNumber(quote.last);
    var when = blockedText(quote.last_timedate || '');
    var live = quote.realTime === true || quote.realTime === 'true';
    var stamp = [when, live ? 'Live' : 'Delayed'].filter(Boolean).join(' · ');
    var change = quoteNumber(String(quote.change_pct || '').replace('%', ''));
    var watchRow = rowFor('#watch', symbol);
    if (watchRow) {
      var cells = watchRow.querySelectorAll('.dt-live-col');
      var name = (book.watchlist.names || []).filter(function (row) { return row && row.symbol === symbol; })[0] || {};
      var triggers = (name.triggers || {});
      var longTrig = triggers.long && triggers.long.trigger;
      var shortTrig = triggers.short && triggers.short.trigger;
      function gapTo(trigger) {
        var level = quoteNumber(trigger);
        if (last == null || level == null) return '\u2014';
        var diff = last - level;
        var pct = level ? (diff / level) * 100 : null;
        return signedMoney(diff) + (pct == null ? '' : ' · ' + signedPct(pct));
      }
      if (cells[0]) cells[0].parentNode.replaceChild(quoteCell(last == null ? '\u2014' : money(last), stamp), cells[0]);
      if (cells[1]) cells[1].textContent = change == null ? '\u2014' : signedPct(change);
      if (cells[2]) cells[2].textContent = gapTo(longTrig);
      if (cells[3]) cells[3].textContent = gapTo(shortTrig);
    }
    var pos = rowFor('#openPositions', symbol);
    if (pos) {
      var held = (book.openPositions || []).filter(function (row) { return row && (row.symbol || row.ticker) === symbol; })[0] || {};
      var entry = quoteNumber(held.entry != null ? held.entry : held.entryPrice);
      var qty = quoteNumber(held.qty != null ? held.qty : held.shares);
      var side = String(held.side || 'long').toLowerCase();
      var pnl = (last == null || entry == null || qty == null) ? null : (side === 'short' ? -1 : 1) * (last - entry) * qty;
      var liveCells = pos.querySelectorAll('.dt-live-col');
      if (liveCells[0]) liveCells[0].parentNode.replaceChild(quoteCell(last == null ? '\u2014' : money(last), stamp), liveCells[0]);
      if (liveCells[1]) {
        liveCells[1].textContent = pnl == null ? '\u2014' : signedMoney(pnl);
        liveCells[1].className = 'is-num dt-live-col ' + tone(pnl);
      }
    }
  }

  function symbolsFor(book) {
    var found = {};
    ((book.watchlist || {}).names || []).forEach(function (row) {
      if (row && tickerOk(String(row.symbol || ''))) found[row.symbol] = 1;
    });
    (book.openPositions || []).forEach(function (row) {
      var symbol = row && (row.symbol || row.ticker);
      if (tickerOk(String(symbol || ''))) found[symbol] = 1;
    });
    return Object.keys(found);
  }

  function stopQuotes() {
    if (quoteTimer) clearTimeout(quoteTimer);
    quoteTimer = 0;
  }

  function scheduleQuotes(wait) {
    stopQuotes();
    quoteTimer = setTimeout(pullQuotes, wait);
  }

  var quoteBook = null;

  function pullQuotes() {
    quoteTimer = 0;
    if (document.hidden || !quoteBook || !marketOpen(new Date())) return;
    var symbols = symbolsFor(quoteBook);
    if (!symbols.length) return;
    var url = 'https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=0&output=json&symbols=' + encodeURIComponent(symbols.join('|'));
    fetch(url, { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('quote');
      return response.json();
    }).then(function (payload) {
      var rows = (((payload || {}).FormattedQuoteResult || {}).FormattedQuote) || [];
      if (!Array.isArray(rows)) rows = [rows];
      rows.forEach(function (row) { paintQuote(quoteBook, row || {}); });
      quoteDelay = 20000;
      if (!document.hidden && marketOpen(new Date())) scheduleQuotes(quoteDelay);
    }).catch(function () {
      quoteDelay = Math.min(60000, quoteDelay * 2);
      if (!document.hidden && marketOpen(new Date())) scheduleQuotes(quoteDelay);
    });
  }

  function startQuotes(book) {
    stopQuotes();
    quoteBook = book;
    if (!marketOpen(new Date())) return;
    if (!symbolsFor(book).length) return;
    armLiveColumns(book);
    quoteDelay = 20000;
    pullQuotes();
  }

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) stopQuotes();
    else if (quoteBook && marketOpen(new Date())) {
      quoteDelay = 20000;
      pullQuotes();
    }
  });

  var shadowReady = false;
  var shadowLoading = false;
  var bookLoading = false;
  var bookFromRetry = false;
  var bookLoadId = 0;

  function loadBook(fromRetry) {
    if (bookLoading) return;
    bookLoading = true;
    if (fromRetry) bookFromRetry = true;
    var loadId = ++bookLoadId;
    setBookBusy(true);
    setStatus('Loading the day-trade book…');
    setRetryBusy(true);
    fetch(new URL('book.json', window.location.href).href + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (response) {
        if (!response.ok) throw new Error('missing');
        return response.json();
      })
      .then(function (book) {
        if (loadId !== bookLoadId) return;
        render(book);
      })
      .catch(function () {
        if (loadId !== bookLoadId) return;
        fail();
      });
  }

  function loadShadow() {
    if (shadowLoading) return;
    shadowLoading = true;
    fetch(new URL('shadow.json', window.location.href).href + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (response) {
        if (!response.ok) throw new Error('missing');
        return response.json();
      })
      .then(function (doc) {
        shadowReady = true;
        renderShadow(doc);
      })
      .catch(function () {
        shadowReady = false;
        renderShadow(null);
      })
      .then(function () {
        return fetch(new URL('grades/summary.json', window.location.href).href + '?t=' + Date.now(), { cache: 'no-store' });
      })
      .then(function (response) {
        if (!response.ok) throw new Error('missing');
        return response.json();
      })
      .then(renderSipSummary)
      .catch(function () {})
      .then(function () { shadowLoading = false; });
  }

  var retry = retryButton();
  if (retry) {
    retry.addEventListener('click', function () {
      if (bookLoading || retry.getAttribute('aria-disabled') === 'true') return;
      loadBook(true);
      if (!shadowReady) loadShadow();
    });
  }

  loadBook();
  loadShadow();
})();
