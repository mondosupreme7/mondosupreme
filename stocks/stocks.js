[... earlier output omitted: 993 lines, 43911 characters dropped from the start ...]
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
