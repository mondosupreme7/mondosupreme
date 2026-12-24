/* This week in Brevard. A season, not a sighting and not a permit. */
(function () {
  'use strict';
  var TZ = 'America/New_York';

  function $(id) { return document.getElementById(id); }
  function parts(date) {
    var map = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, year: 'numeric', month: 'numeric', day: 'numeric', weekday: 'long'
    }).formatToParts(date).forEach(function (part) { map[part.type] = part.value; });
    return { year: Number(map.year), month: Number(map.month), day: Number(map.day), weekday: map.weekday };
  }
  function stamp(month, day) { return month * 100 + day; }
  function inside(now, startMonth, startDay, endMonth, endDay) {
    var cur = stamp(now.month, now.day);
    var start = stamp(startMonth, startDay);
    var end = stamp(endMonth, endDay);
    if (start <= end) return cur >= start && cur <= end;
    return cur >= start || cur <= end;
  }
  function card(name, status, tone, text) {
    var node = document.createElement('article');
    node.className = 'season-card';
    var h = document.createElement('h2');
    h.textContent = name;
    var s = document.createElement('p');
    s.className = 'season-status is-' + tone;
    s.textContent = status;
    var p = document.createElement('p');
    p.textContent = text;
    node.appendChild(h);
    node.appendChild(s);
    node.appendChild(p);
    return node;
  }
  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    var now = parts(new Date());
    var when = $('seasonWhen');
    if (when) when.textContent = now.weekday + ' in Brevard';
    var turtles = inside(now, 5, 1, 10, 31);
    var manateeWarm = inside(now, 11, 15, 3, 31);
    var jayNest = inside(now, 3, 1, 6, 30);
    var crabs = inside(now, 10, 15, 5, 1);
    var list = $('seasonList');
    if (!list) return;
    list.replaceChildren(
      card('Sea turtles', turtles ? 'Nesting season' : 'Quiet on the sand', turtles ? 'in' : 'out',
        turtles
          ? 'Loggerheads use Brevard beaches from May through October. This is the season, not a nest count. Keep the beach dark at night.'
          : 'Nesting season runs May through October. The sand is quiet now. Still give any marked nest its space.'),
      card('Manatees', manateeWarm ? 'Warm-water season' : 'Out in the lagoon', manateeWarm ? 'mid' : 'in',
        manateeWarm
          ? 'In the cold months they gather where the water stays warm. This is the season, not a sighting.'
          : 'The rest of the year they spread through the Indian River Lagoon. Not a count of who is out there today.'),
      card('Scrub-jays', jayNest ? 'Nesting in the scrub' : 'Here all year', 'in',
        'Florida scrub-jays do not migrate. They live in the oak scrub. ' + (jayNest ? 'Spring and early summer is when they nest.' : 'They are here in every month.')),
      card('Stone crabs', crabs ? 'Claw season' : 'Closed', crabs ? 'in' : 'out',
        'The usual Florida recreational season runs October 15 through May 1. Claws only. Check the Fish and Wildlife Conservation Commission before you take any. This card is not a license.')
    );
  }
  boot();
})();
