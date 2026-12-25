(function () {
  'use strict';

  var HOME = { lat: 28.4733, lon: -80.7865 };
  var PAGE = 25;
  var EARTH_MI = 3958.7613;
  var SWIM_STATUSES = ['Yes', 'Seasonal', 'No', 'Not confirmed'];

  var source = null;
  var springs = [];
  var curated = {};
  var details = { springs: {}, curatedOnly: [], magnitudeExplainer: null, checkedLabel: 'Dec 24, 2026' };
  var filtered = [];
  var shown = PAGE;
  var map = null;
  var cluster = null;
  var markers = {};
  var opener = null;

  var els = {
    q: document.getElementById('q'),
    county: document.getElementById('county'),
    magnitude: document.getElementById('magnitude'),
    publicAccess: document.getElementById('publicAccess'),
    swim: Array.prototype.slice.call(document.querySelectorAll('input[name="swim"]')),
    distance: document.getElementById('distance'),
    sort: document.getElementById('sort'),
    count: document.getElementById('springCount'),
    list: document.getElementById('springList'),
    empty: document.getElementById('springEmpty'),
    more: document.getElementById('springMore'),
    credit: document.getElementById('creditSource'),
    dialog: document.getElementById('springDetail'),
    dialogTitle: document.getElementById('springDetailTitle'),
    dialogBody: document.getElementById('springDetailBody'),
    dialogClose: document.getElementById('springDetailClose'),
    magText: document.getElementById('magnitudeExplainerText'),
    magCite: document.getElementById('magnitudeExplainerCite')
  };

  function listed(value) {
    if (value == null) return 'Not listed';
    var text = String(value).trim();
    return text ? text : 'Not listed';
  }

  function hasCoord(spring) {
    return typeof spring.lat === 'number' && typeof spring.lon === 'number' &&
      isFinite(spring.lat) && isFinite(spring.lon) &&
      spring.lat >= -90 && spring.lat <= 90 &&
      spring.lon >= -180 && spring.lon <= 180;
  }

  function toRad(deg) {
    return deg * Math.PI / 180;
  }

  function milesFromHome(spring) {
    if (!hasCoord(spring)) return null;
    var dLat = toRad(spring.lat - HOME.lat);
    var dLon = toRad(spring.lon - HOME.lon);
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(HOME.lat)) * Math.cos(toRad(spring.lat)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * EARTH_MI * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function extra(spring) {
    return curated[String(spring.id)] || null;
  }

  function detail(spring) {
    return (details.springs && details.springs[String(spring.id)]) || null;
  }

  function displayName(spring) {
    var info = detail(spring);
    return listed((info && info.name) || spring.name);
  }

  function selectedSwim() {
    return els.swim.filter(function (box) { return box.checked; }).map(function (box) {
      return box.value;
    });
  }

  function fillSelect(select, values, allLabel) {
    var current = select.value;
    select.innerHTML = '';
    var all = document.createElement('option');
    all.value = '';
    all.textContent = allLabel;
    select.appendChild(all);
    values.forEach(function (value) {
      var opt = document.createElement('option');
      opt.value = value;
      opt.textContent = value;
      select.appendChild(opt);
    });
    if (current) select.value = current;
  }

  function uniqueSorted(key) {
    var seen = {};
    springs.forEach(function (spring) {
      var value = listed(spring[key]);
      if (value !== 'Not listed') seen[value] = true;
    });
    return Object.keys(seen).sort(function (a, b) {
      return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
    });
  }

  function matches(spring) {
    var q = (els.q.value || '').trim().toLowerCase();
    if (q && displayName(spring).toLowerCase().indexOf(q) === -1 &&
        listed(spring.name).toLowerCase().indexOf(q) === -1) return false;
    if (els.county.value && spring.county !== els.county.value) return false;
    if (els.magnitude.value && listed(spring.magnitude) !== els.magnitude.value) return false;
    var note = extra(spring);
    if (els.publicAccess.checked && !(note && note.publicAccess)) return false;
    var wanted = selectedSwim();
    if (wanted.length) {
      var info = detail(spring);
      var status = info && info.swimming && info.swimming.status;
      if (wanted.indexOf(status) === -1) return false;
    }
    if (els.distance.value) {
      var dist = milesFromHome(spring);
      if (dist == null || dist > Number(els.distance.value)) return false;
    }
    return true;
  }

  function sortRows(rows) {
    var mode = els.sort.value;
    rows.sort(function (a, b) {
      if (mode === 'distance') {
        var da = a._miles;
        var db = b._miles;
        if (da == null && db == null) return displayName(a).localeCompare(displayName(b));
        if (da == null) return 1;
        if (db == null) return -1;
        if (da !== db) return da - db;
      }
      return displayName(a).localeCompare(displayName(b), undefined, { sensitivity: 'base' });
    });
  }

  function applyFilters(resetPage) {
    springs.forEach(function (spring) {
      spring._miles = milesFromHome(spring);
    });
    filtered = springs.filter(matches);
    sortRows(filtered);
    if (resetPage) shown = PAGE;
    renderList();
    renderMap();
    var y = springs.length;
    var x = filtered.length;
    els.count.textContent = 'Showing ' + x + ' of ' + y + ' springs';
    els.empty.hidden = x !== 0;
  }

  function rowButton(spring) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'spring-row';
    btn.setAttribute('data-id', String(spring.id));
    var name = document.createElement('span');
    name.className = 'spring-row-name';
    name.textContent = displayName(spring);
    var meta = document.createElement('span');
    meta.className = 'spring-row-meta';
    var bits = [listed(spring.county), 'Magnitude ' + listed(spring.magnitude)];
    if (spring._miles != null) bits.push(spring._miles.toFixed(1) + ' miles from Port St. John');
    meta.textContent = bits.join(' · ');
    btn.appendChild(name);
    btn.appendChild(meta);
    var info = detail(spring);
    if (info && info.swimming && info.swimming.status) {
      var swim = document.createElement('span');
      swim.className = 'spring-row-swim';
      swim.textContent = 'Swimming: ' + info.swimming.status;
      btn.appendChild(swim);
    }
    if (info && info.closure && info.closure.notice) {
      var closed = document.createElement('span');
      closed.className = 'spring-row-closure';
      closed.textContent = info.closure.notice;
      btn.appendChild(closed);
    }
    btn.addEventListener('click', function () { openDetail(spring, btn); });
    return btn;
  }

  function renderList() {
    els.list.replaceChildren();
    filtered.slice(0, shown).forEach(function (spring) {
      els.list.appendChild(rowButton(spring));
    });
    els.more.hidden = shown >= filtered.length;
  }

  function renderMap() {
    if (!cluster) return;
    cluster.clearLayers();
    markers = {};
    filtered.forEach(function (spring) {
      if (!hasCoord(spring)) return;
      var marker = L.circleMarker([spring.lat, spring.lon], {
        radius: 7,
        color: '#0f172a',
        weight: 1,
        fillColor: '#0891b2',
        fillOpacity: 0.9
      });
      marker.bindTooltip(displayName(spring), { direction: 'top' });
      marker._springId = spring.id;
      marker.on('click', function () { openDetail(spring, marker); });
      marker.on('keypress', function (event) {
        if (event.originalEvent && (event.originalEvent.key === 'Enter' || event.originalEvent.key === ' ')) {
          openDetail(spring, marker);
        }
      });
      markers[spring.id] = marker;
      cluster.addLayer(marker);
    });
    window.SPRINGS_MAP_COUNT = cluster.getLayers().length;
  }

  function addFact(body, label, value) {
    var p = document.createElement('p');
    var b = document.createElement('b');
    b.textContent = label + ': ';
    p.appendChild(b);
    p.appendChild(document.createTextNode(value));
    body.appendChild(p);
  }

  function addLink(parent, href, label) {
    var a = document.createElement('a');
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.textContent = label;
    parent.appendChild(a);
    return a;
  }

  function addLinkList(body, items, labelKey) {
    if (!items || !items.length) return;
    var list = document.createElement('ul');
    list.className = 'spring-facts';
    items.forEach(function (item) {
      var li = document.createElement('li');
      addLink(li, item.url, item[labelKey] || item.title || item.label);
      list.appendChild(li);
    });
    body.appendChild(list);
  }

  function addHeading(body, text) {
    var h = document.createElement('h3');
    h.className = 'spring-detail-h';
    h.textContent = text;
    body.appendChild(h);
  }

  function addDetails(body, spring) {
    var info = detail(spring);
    if (!info) return;
    if (info.closure && info.closure.notice) {
      var notice = document.createElement('p');
      notice.className = 'spring-closure';
      notice.textContent = info.closure.notice + ' (' + (info.closure.sourceTitle || 'source') + '). Checked ' +
        (details.checkedLabel || 'Dec 24, 2026') + ', America/New_York.';
      body.appendChild(notice);
      if (info.closure.detail) addFact(body, 'Closure note', info.closure.detail);
      if (info.closure.sourceUrl) {
        var closeCite = document.createElement('p');
        addLink(closeCite, info.closure.sourceUrl, info.closure.sourceTitle || 'Closure source');
        body.appendChild(closeCite);
      }
    }
    if (info.swimming) {
      addHeading(body, 'Swimming');
      addFact(body, 'Status', info.swimming.status || 'Not confirmed');
      if (info.swimming.rule) addFact(body, 'Rule', info.swimming.rule);
      if (info.swimming.caveat) addFact(body, 'Note', info.swimming.caveat);
      addLinkList(body, info.swimming.sources, 'title');
    }
    if (info.magnitudeNote) addFact(body, 'Magnitude note', info.magnitudeNote);
    if (info.visitors && info.visitors.summary) {
      addHeading(body, 'What visitors say');
      var say = document.createElement('p');
      say.textContent = info.visitors.summary;
      body.appendChild(say);
      addLinkList(body, info.visitors.links, 'label');
    }
    if (info.sources && info.sources.length) {
      addHeading(body, 'More sources');
      addLinkList(body, info.sources, 'title');
    }
  }

  function openDetail(spring, from) {
    opener = from || document.activeElement;
    var note = extra(spring);
    els.dialogTitle.textContent = displayName(spring);
    els.dialogBody.replaceChildren();
    addFact(els.dialogBody, 'County', listed(spring.county));
    addFact(
      els.dialogBody,
      'Coordinates',
      hasCoord(spring) ? spring.lat.toFixed(5) + ', ' + spring.lon.toFixed(5) : 'Not listed'
    );
    addFact(els.dialogBody, 'Magnitude', listed(spring.magnitude));
    addFact(els.dialogBody, 'Flow / velocity', listed(spring.velocity));
    addFact(els.dialogBody, 'Type', 'Not listed');
    if (spring._miles != null) {
      addFact(els.dialogBody, 'Distance from Port St. John', spring._miles.toFixed(1) + ' miles');
    }
    if (note) {
      addFact(els.dialogBody, 'Park', listed(note.park));
      addFact(els.dialogBody, 'Access', listed(note.access));
      if (note.fees) addFact(els.dialogBody, 'Fees', note.fees);
      if (note.winterManatees) addFact(els.dialogBody, 'Winter manatees', 'The park page describes wintering manatees in the spring run');
      if (note.facts && note.facts.length) {
        var list = document.createElement('ul');
        list.className = 'spring-facts';
        note.facts.forEach(function (fact) {
          var li = document.createElement('li');
          li.appendChild(document.createTextNode(fact.text + ' '));
          addLink(li, fact.url, 'Citation');
          list.appendChild(li);
        });
        els.dialogBody.appendChild(list);
      }
    } else if (!detail(spring)) {
      addFact(els.dialogBody, 'Park and access', 'Not listed');
    } else if (detail(spring).park) {
      addFact(els.dialogBody, 'Park', listed(detail(spring).park));
    }
    addDetails(els.dialogBody, spring);
    if (hasCoord(spring)) {
      var dir = document.createElement('a');
      dir.className = 'btn spring-dir';
      dir.href = 'https://www.google.com/maps/dir/?api=1&destination=' +
        encodeURIComponent(spring.lat + ',' + spring.lon);
      dir.target = '_blank';
      dir.rel = 'noopener noreferrer';
      dir.textContent = 'Directions';
      els.dialogBody.appendChild(dir);
    }
    var cite = document.createElement('p');
    if (spring.curatedOnly) {
      cite.textContent = 'Curated entry. This spring is not in the FDEP springs dataset snapshot.';
    } else {
      cite.appendChild(document.createTextNode('Source: '));
      addLink(
        cite,
        (source && source.landingPage) || 'https://geodata.dep.state.fl.us/datasets/florida-springs',
        (source && source.dataset) || 'Florida Springs'
      );
      cite.appendChild(document.createTextNode('. Record ' + spring.id + '.'));
    }
    els.dialogBody.appendChild(cite);
    if (typeof els.dialog.showModal === 'function') els.dialog.showModal();
    else els.dialog.setAttribute('open', '');
    els.dialogClose.focus();
  }

  function closeDetail() {
    if (els.dialog.open) els.dialog.close();
    var target = opener;
    opener = null;
    if (!target) return;
    restoreFocus(target);
  }

  function restoreFocus(target) {
    if (!target) return;
    if (target.focus) {
      target.focus();
      return;
    }
    if (target.getElement) {
      var node = target.getElement();
      if (node && node.focus) {
        node.focus();
        return;
      }
    }
    var id = target.options && target.options.springId;
    if (!id && target._springId) id = target._springId;
    if (!id) return;
    var row = els.list.querySelector('[data-id="' + id + '"]');
    if (row) row.focus();
  }

  function coarsePointer() {
    return window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
  }

  function initMap() {
    var touch = coarsePointer() || (window.L && L.Browser && L.Browser.mobile);
    map = L.map('map', {
      preferCanvas: true,
      zoomControl: false,
      fadeAnimation: false,
      zoomSnap: 0.25,
      zoomDelta: 1,
      dragging: !touch,
      tap: true,
      touchZoom: true
    });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    L.control.zoom({ position: 'bottomleft' }).addTo(map);
    cluster = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      spiderfyOnMaxZoom: true
    });
    map.addLayer(cluster);
    map.fitBounds([[24.4, -87.7], [31.1, -79.8]], { padding: [12, 12], animate: false });
    map.whenReady(function () {
      map.invalidateSize(false);
      requestAnimationFrame(function () { map.invalidateSize(false); });
    });
  }

  function writeCredit() {
    if (!source) return;
    els.credit.replaceChildren();
    els.credit.appendChild(document.createTextNode(
      source.dataset + ', Florida Geological Survey / FDEP. ' +
      source.count + ' records. Pulled ' + source.pulled + ' (' + source.pulledTimeZone + '). '
    ));
    var land = document.createElement('a');
    land.href = source.landingPage;
    land.target = '_blank';
    land.rel = 'noopener noreferrer';
    land.textContent = 'Dataset landing page';
    els.credit.appendChild(land);
    els.credit.appendChild(document.createTextNode(
      '. License: DEP GIS data is provided as a public service. Swimming notes checked ' +
      (details.checkedLabel || 'Dec 24, 2026') + ' (' + (details.checkedTimeZone || 'America/New_York') + ').'
    ));
    var disclaimer = document.getElementById('creditDisclaimer');
    if (disclaimer) disclaimer.textContent = source.license || '';
  }

  function writeMagnitudeExplainer() {
    var explainer = details.magnitudeExplainer;
    if (!explainer || !els.magText) return;
    els.magText.textContent = explainer.text;
    if (!els.magCite) return;
    els.magCite.replaceChildren();
    (explainer.sources || []).forEach(function (item, index) {
      if (index) els.magCite.appendChild(document.createTextNode(' · '));
      addLink(els.magCite, item.url, item.title);
    });
  }

  function addCuratedOnly() {
    (details.curatedOnly || []).forEach(function (row) {
      springs.push({
        id: row.id,
        name: row.name,
        county: row.county,
        magnitude: row.magnitude,
        lat: row.lat,
        lon: row.lon,
        velocity: null,
        curatedOnly: true
      });
    });
  }

  function bind() {
    ['input', 'change'].forEach(function (evt) {
      els.q.addEventListener(evt, function () { applyFilters(true); });
    });
    [els.county, els.magnitude, els.publicAccess, els.distance, els.sort].forEach(function (el) {
      el.addEventListener('change', function () { applyFilters(true); });
    });
    els.swim.forEach(function (box) {
      box.addEventListener('change', function () { applyFilters(true); });
    });
    els.more.addEventListener('click', function () {
      shown += PAGE;
      renderList();
    });
    els.dialogClose.addEventListener('click', closeDetail);
    els.dialog.addEventListener('close', function () {
      var target = opener;
      opener = null;
      if (!target) return;
      restoreFocus(target);
    });
    els.dialog.addEventListener('cancel', function (event) {
      event.preventDefault();
      closeDetail();
    });
  }

  function fail(message) {
    els.count.textContent = message;
    if (window.mondoToast) window.mondoToast(message);
  }

  initMap();
  bind();

  Promise.all([
    fetch('springs.json').then(function (res) {
      if (!res.ok) throw new Error('springs');
      return res.json();
    }),
    fetch('curated.json').then(function (res) {
      if (!res.ok) throw new Error('curated');
      return res.json();
    }),
    fetch('springs-details.json').then(function (res) {
      if (!res.ok) throw new Error('details');
      return res.json();
    })
  ]).then(function (triple) {
    source = triple[0].source || {};
    springs = triple[0].springs || [];
    curated = (triple[1] && triple[1].springs) || {};
    details = triple[2] || details;
    addCuratedOnly();
    fillSelect(els.county, uniqueSorted('county'), 'All counties');
    fillSelect(els.magnitude, uniqueSorted('magnitude'), 'All magnitudes');
    writeCredit();
    writeMagnitudeExplainer();
    applyFilters(true);
    window.SPRINGS_SWIM_COUNTS = details.swimmingStatusCounts || null;
  }).catch(function () {
    fail('The springs list could not be loaded.');
  });
})();
