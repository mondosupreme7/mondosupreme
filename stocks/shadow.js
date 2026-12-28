(function () {
  'use strict';

  var BLOCKED = /E\*?TRADE|Royal Caribbean|\bRCL\b|\bCody\b|\bBrooks\b/i;
  var TITLE = 'Shadow tracking (not traded)';

  function text(value) {
    return String(value == null ? '' : value);
  }

  function clean(value) {
    var raw = text(value);
    return BLOCKED.test(raw) ? '' : raw;
  }

  function pct(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '—';
    var n = value * 100;
    var sign = n > 0 ? '+' : '';
    return sign + n.toFixed(2) + '%';
  }

  function loadJson(path) {
    return fetch(path + '?t=' + Date.now(), { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('missing');
      return response.json();
    });
  }

  function renderEmpty(mount) {
    mount.replaceChildren();
    var empty = document.createElement('p');
    empty.className = 'shadow-empty';
    empty.textContent = 'No shadow rules are registered.';
    mount.appendChild(empty);
  }

  function allowed(symbol, exclude) {
    var name = text(symbol).toUpperCase();
    if (!name || name === 'RCL' || exclude[name]) return false;
    return !BLOCKED.test(name);
  }

  function render(summary, exclude) {
    var mount = document.getElementById('shadowBody');
    var title = document.getElementById('shadowTrackTitle');
    if (title) title.textContent = TITLE;
    if (!mount) return;
    var rules = summary && Array.isArray(summary.rules) ? summary.rules : [];
    if (!summary || summary.empty || !rules.length) {
      renderEmpty(mount);
      return;
    }
    mount.replaceChildren();
    var list = document.createElement('ul');
    list.className = 'shadow-list';
    rules.forEach(function (rule) {
      var item = document.createElement('li');
      item.className = 'shadow-rule';
      var name = document.createElement('p');
      name.className = 'shadow-rule-name';
      name.textContent = clean(rule.name || rule.id) || 'Shadow rule';
      item.appendChild(name);
      var meta = document.createElement('p');
      meta.className = 'shadow-rule-meta';
      var bits = [
        (rule.retired ? 'Retired. ' : '') + 'Hold ' + text(rule.hold_days) + ' sessions',
        text(rule.open || 0) + ' open',
        text(rule.closed || 0) + ' closed'
      ];
      if (typeof rule.meanNet1x === 'number') bits.push('simulated net 1x ' + pct(rule.meanNet1x));
      if (typeof rule.meanNet15x === 'number') bits.push('1.5x ' + pct(rule.meanNet15x));
      if (typeof rule.meanNet2x === 'number') bits.push('2x ' + pct(rule.meanNet2x));
      meta.textContent = bits.join(' · ');
      item.appendChild(meta);
      list.appendChild(item);
    });
    mount.appendChild(list);

    var closed = Array.isArray(summary.closed) ? summary.closed : [];
    var shown = closed.filter(function (row) { return allowed(row.symbol, exclude); }).slice(-8).reverse();
    if (shown.length) {
      var trades = document.createElement('ul');
      trades.className = 'shadow-trades';
      shown.forEach(function (row) {
        var item = document.createElement('li');
        var nets = row.nets || {};
        item.textContent = clean(row.symbol) + ' · ' + text(row.entryDate) + ' to ' + text(row.exitDate)
          + ' · simulated net 1x ' + pct(nets.net1x)
          + (row.flag ? ' · ' + clean(row.flag) : '');
        trades.appendChild(item);
      });
      mount.appendChild(trades);
    }
    var fine = document.createElement('p');
    fine.className = 'shadow-fine';
    fine.textContent = 'Simulated figures after the frozen small-cap cost model. The $1,000 notional is only the impact-term input. Not money.';
    mount.appendChild(fine);
  }

  function start() {
    var mount = document.getElementById('shadowBody');
    if (!mount) return;
    Promise.all([
      loadJson('paper/shadow/summary.json'),
      loadJson('paper/shadow/exclude.json')
    ]).then(function (pair) {
      var exclude = {};
      ((pair[1] && pair[1].symbols) || []).forEach(function (symbol) {
        exclude[String(symbol).toUpperCase()] = true;
      });
      render(pair[0], exclude);
    }).catch(function () {
      renderEmpty(mount);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
