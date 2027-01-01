/* Renders stocks/crypto.json. Prices stay in decimal form, including sub-millionth quotes. */
(function () {
  var year = document.getElementById('yr');
  if (year) year.textContent = String(new Date().getFullYear());

  var card = document.getElementById('sleeveCard');
  var updated = document.getElementById('updated');
  var stats = document.getElementById('sleeveStats');
  var status = document.getElementById('status');
  var rules = document.getElementById('rules');
  var watch = document.getElementById('watch');
  var stale = document.getElementById('stale');
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function usd(value) {
    var n = Number(value);
    if (!isFinite(n)) return '—';
    var abs = Math.abs(n);
    var digits = abs >= 100 && Math.abs(n - Math.round(n)) < 1e-8 ? 0 : abs >= 1 ? 2 : abs >= 0.01 ? 4 : 8;
    var body = abs.toFixed(digits);
    if (digits === 8) body = body.replace(/0+$/, '').replace(/\.$/, '');
    var parts = body.split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (n < 0 ? '\u2212' : '') + '$' + parts.join('.');
  }

  function pct(value) {
    var n = Number(value);
    if (!isFinite(n)) return '—';
    var rounded = Math.round(n);
    var mark = rounded < 0 ? '\u2212' : rounded > 0 ? '+' : '';
    return mark + String(Math.abs(rounded)) + '%';
  }

  function tone(value) {
    var n = Number(value);
    if (!isFinite(n) || n === 0) return '';
    return n < 0 ? 'is-down' : 'is-up';
  }

  function stat(label, value, className) {
    var node = el('div', className ? 'paper-stat ' + className : 'paper-stat');
    node.appendChild(el('span', '', label));
    node.appendChild(el('b', '', value));
    return node;
  }

  function dayLabel(iso) {
    var parts = String(iso || '').slice(0, 10).split('-');
    var month = MONTHS[Number(parts[1]) - 1];
    if (!month || parts.length < 3) return String(iso || '');
    return month + ' ' + Number(parts[2]) + ', ' + parts[0];
  }

  function updatedLabel(iso) {
    var date = new Date(iso);
    if (isNaN(date.getTime())) return 'Updated ' + String(iso || '');
    var text = new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true
    }).format(date);
    return 'Updated ' + text + ' ET';
  }

  function positionsLabel(list) {
    if (!list || !list.length) return 'None';
    var names = [];
    list.forEach(function (item) {
      if (typeof item === 'string' && item) names.push(item);
      else if (item && item.symbol) names.push(item.symbol);
    });
    return names.length ? names.join(', ') : String(list.length);
  }

  function coinCard(row) {
    var cardNode = el('article', 'paper-card');
    var symbol = row.symbol || '';
    var name = row.name && row.name !== symbol ? symbol + ' ' + row.name : (symbol || row.name || '');
    var fold = el('details', 'crypto-fold');
    var summary = el('summary', 'crypto-signal');
    summary.appendChild(document.createTextNode((name || 'Coin') + ' · ' + usd(row.price) + ' · '));
    var versus = tone(row.vs200d);
    summary.appendChild(el('span', versus === 'is-down' ? 'num-down' : (versus === 'is-up' ? 'num-up' : ''), pct(row.vs200d) + ' vs 200-day'));
    fold.appendChild(summary);
    var grid = el('div', 'paper-stats');
    grid.appendChild(stat('Price', usd(row.price)));
    grid.appendChild(stat('30-day', pct(row.chg30d), tone(row.chg30d)));
    grid.appendChild(stat('vs 200-day', pct(row.vs200d), tone(row.vs200d)));
    grid.appendChild(stat('200-day', usd(row.ma200)));
    fold.appendChild(grid);
    if (row.note) {
      var note = String(row.note).trim();
      if (note && !/^skipped:/i.test(note)) note = 'Skipped: ' + note;
      fold.appendChild(el('p', 'paper-fine', note));
    }
    cardNode.appendChild(fold);
    return cardNode;
  }

  function agePhrase(ms) {
    var mins = Math.max(1, Math.round(ms / 60000));
    if (mins < 90) return mins === 1 ? '1 min ago' : mins + ' min ago';
    var hours = Math.max(1, Math.round(ms / 3600000));
    if (hours <= 48) return hours === 1 ? '1 hour ago' : hours + ' hours ago';
    var days = Math.max(1, Math.round(ms / 86400000));
    return days === 1 ? '1 day ago' : days + ' days ago';
  }

  function staleCopy(data) {
    if (!data || typeof data !== 'object') return '';
    if (typeof data.warning === 'string' && data.warning.trim()) return data.warning.trim();
    if (data.stale === true || /429|rate-?limit/i.test(String(data.status || ''))) {
      var reason = typeof data.staleReason === 'string' && data.staleReason.trim()
        ? data.staleReason.trim()
        : 'The last refresh did not finish.';
      return 'Prices may be stale. ' + reason;
    }
    var date = new Date(data.updatedAt);
    if (!isNaN(date.getTime()) && Date.now() - date.getTime() > 36 * 60 * 60 * 1000) {
      var when = updatedLabel(data.updatedAt).replace(/^Updated\s+/, '');
      return 'Prices may be stale. Last refresh was ' + agePhrase(Date.now() - date.getTime()) + ', ' + when + '.';
    }
    return '';
  }

  function paintStale(data) {
    if (!stale) return;
    var text = staleCopy(data);
    stale.textContent = text;
    if (text) stale.removeAttribute('hidden');
    else stale.setAttribute('hidden', '');
  }

  function retryFocus(target) {
    if (!target) return;
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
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

  function clearSleeve() {
    if (stats) stats.textContent = '';
    if (rules) rules.textContent = '';
    if (watch) watch.textContent = '';
    if (updated) updated.textContent = '';
    paintStale(null);
  }

  var sleeveBusy = false;
  function loadSleeve(button) {
    if (sleeveBusy) return;
    sleeveBusy = true;
    if (status) {
      status.setAttribute('aria-busy', 'true');
      if (!button) status.textContent = 'Loading the sleeve…';
    }
    if (card) card.setAttribute('aria-busy', 'true');
    fetch(new URL('../crypto.json', window.location.href).href + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (response) {
        if (!response.ok) throw new Error('missing');
        return response.json();
      })
      .then(function (data) {
        if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('sleeve');
        var focused = !!button && document.activeElement === button;
        var sleeve = data.sleeve || {};
        clearSleeve();
        paintStale(data);
        if (updated) updated.textContent = updatedLabel(data.updatedAt);
        if (stats) {
          stats.appendChild(stat('Equity', usd(sleeve.equity)));
          stats.appendChild(stat('Cash', usd(sleeve.cash)));
          stats.appendChild(stat('Positions', positionsLabel(sleeve.positions)));
          stats.appendChild(stat('Started', dayLabel(sleeve.start)));
        }
        if (status) {
          status.textContent = data.status || '';
          status.setAttribute('aria-busy', 'false');
        }
        (data.rules || []).forEach(function (rule) {
          if (rules) rules.appendChild(el('li', '', rule));
        });
        (data.watchlist || []).forEach(function (row) {
          if (watch) watch.appendChild(coinCard(row));
        });
        if (card) card.removeAttribute('aria-busy');
        sleeveBusy = false;
        if (focused) retryFocus(document.getElementById('sleeveTitle') || status);
      })
      .catch(function () {
        sleeveBusy = false;
        clearSleeve();
        if (card) card.removeAttribute('aria-busy');
        if (!status) return;
        status.setAttribute('aria-busy', 'false');
        showLoadError(status, 'The sleeve file could not be loaded.', 'Retry loading the sleeve', loadSleeve);
      });
  }

  loadSleeve();
})();
