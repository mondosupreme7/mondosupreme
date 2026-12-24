/* Tonight's plate. Cocoa weather picks a recipe already on the site. */
(function () {
  'use strict';
  var LAT = 28.36;
  var LON = -80.74;
  var KEY = 'mondosupreme.grocery.v1';
  var BOOK = [
    { id: 'bbc-crack-chicken-and-dumpling-soup', title: 'Crack Chicken and Dumpling Soup', mood: 'pot', lines: ['Cooked chicken', 'Bacon', 'Onion', 'Carrots', 'Cream of chicken soup', 'Biscuit dough'] },
    { id: 'bbc-italian-sausage-stew-with-parmesan-dumplings', title: 'Italian Sausage Stew', mood: 'pot', lines: ['Italian sausages', 'Olive oil', 'Onion', 'Carrot', 'White beans', 'Parmesan'] },
    { id: 'bbc-creamy-carrot-red-lentil-soup-no-cream', title: 'Carrot and Red Lentil Soup', mood: 'pot', lines: ['Olive oil', 'Onion', 'Garlic', 'Carrots', 'Red lentils', 'Cumin'] },
    { id: 'bbc-one-pan-chicken-cabbage-potatoes-just-layer-bake', title: 'One Pan Chicken, Cabbage and Potatoes', mood: 'oven', lines: ['Onions', 'Potatoes', 'Carrots', 'Cabbage', 'Garlic', 'Chicken'] },
    { id: 'bbc-this-creamy-sausage-pasta-is-ridiculously-good', title: 'Creamy Sausage Pasta', mood: 'rain', lines: ['Pasta', 'Italian sausages', 'Olive oil', 'Onion', 'Garlic', 'Cream'] },
    { id: 'bbc-a-tuna-salad-worth-making-no-lettuce-in-sight', title: 'Tuna Salad', mood: 'hot', lines: ['Canned tuna', 'Mayonnaise', 'Onion', 'Celery', 'Pickles'] },
    { id: 'bbc-easy-sausage-fajitas-one-pan-family-dinner', title: 'Sausage Fajitas', mood: 'clear', lines: ['Pork sausages', 'Red pepper', 'Green pepper', 'Yellow pepper', 'Onion', 'Tortillas'] },
    { id: 'bbc-one-pan-peppers-feta-that-s-dinner-sorted', title: 'Peppers and Feta', mood: 'warm', lines: ['Red bell peppers', 'Yellow bell peppers', 'Olive oil', 'Garlic', 'Feta'] }
  ];
  var current = null;

  function $(id) { return document.getElementById(id); }
  function aisleFor(text) {
    var s = String(text || '').toLowerCase();
    if (/onion|garlic|pepper|carrot|cabbage|celery|pickle|potato|cumin|bean/.test(s)) return 'Produce';
    if (/chicken|sausage|bacon/.test(s)) return 'Meat & Seafood';
    if (/cream|parmesan|feta|biscuit/.test(s)) return 'Dairy & Eggs';
    if (/tuna|mayonnaise|pasta|oil|soup|dough|tortilla/.test(s)) return 'Pantry';
    return 'Pantry';
  }
  function pick(mood) {
    var rows = BOOK.filter(function (row) { return row.mood === mood; });
    var n = Math.floor(Date.now() / 86400000) % rows.length;
    return rows[n];
  }
  function choose(wx) {
    var code = Number(wx.weather_code);
    var temp = Number(wx.temperature_2m);
    var wind = Number(wx.wind_speed_10m);
    var thunder = code >= 95;
    var rain = (code >= 51 && code <= 67) || (code >= 80 && code <= 82);
    var clear = code <= 2;
    if (thunder) return { recipe: pick('pot'), why: 'Thunder. Stay in and make the pot.', sky: 'Thunder' };
    if (rain && temp < 70) return { recipe: pick('rain'), why: 'Rain. A pasta night.', sky: 'Rain' };
    if (rain) return { recipe: pick('oven'), why: 'Rain, and not that cold. One pan in the oven.', sky: 'Rain' };
    if (temp >= 84 && clear) return { recipe: pick('hot'), why: 'Too hot for the oven. A cold plate.', sky: 'Clear' };
    if (temp >= 78 && clear && wind < 18) return { recipe: pick('clear'), why: 'Clear and warm. Fajitas, outside if the bugs allow.', sky: 'Clear' };
    if (temp >= 75 && clear) return { recipe: pick('warm'), why: 'A warm evening. Peppers, not a long roast.', sky: 'Clear' };
    if (temp < 58) return { recipe: pick('pot'), why: 'A cool night. The pot.', sky: 'Cool' };
    return { recipe: pick('oven'), why: 'An ordinary night. Chicken, cabbage, and potatoes.', sky: 'Fair' };
  }
  function stat(label, value) {
    var node = document.createElement('div');
    node.className = 'today-stat';
    var k = document.createElement('span');
    k.className = 'today-stat-label';
    k.textContent = label;
    var v = document.createElement('strong');
    v.className = 'today-stat-value';
    v.textContent = value;
    node.appendChild(k);
    node.appendChild(v);
    return node;
  }
  function paint(choice, temp) {
    current = choice.recipe;
    var title = $('plateTitle');
    var why = $('plateWhy');
    var tape = $('plateTape');
    var open = $('plateOpen');
    if (title) title.textContent = choice.recipe.title;
    if (why) why.textContent = choice.why;
    if (tape) {
      tape.hidden = false;
      tape.replaceChildren(
        stat('Sky', choice.sky),
        stat('Air', isFinite(temp) ? Math.round(temp) + '°' : '—')
      );
    }
    if (open) open.href = '/recipes/#/recipe/' + encodeURIComponent(choice.recipe.id);
  }
  function addList() {
    var note = $('plateNote');
    if (!current) return;
    var data;
    try { data = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { data = null; }
    if (!data || !Array.isArray(data.items)) data = { items: [], picks: [], migratedPlanner: false, t: 0 };
    var already = data.items.some(function (item) { return item.recipeId === current.id && !item.checked; });
    if (already) {
      if (note) note.textContent = 'Already on the grocery list.';
      return;
    }
    current.lines.forEach(function (text) {
      data.items.push({
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        text: text,
        aisle: aisleFor(text),
        checked: false,
        recipeId: current.id,
        recipeTitle: current.title,
        custom: false
      });
    });
    data.t = Date.now();
    try {
      localStorage.setItem(KEY, JSON.stringify(data));
      if (note) note.textContent = 'Added to the grocery list.';
    } catch (e) {
      if (note) note.textContent = 'This browser blocked the grocery list.';
    }
  }
  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    var button = $('plateAdd');
    if (button) button.addEventListener('click', addList);
    var url = 'https://api.open-meteo.com/v1/forecast?latitude=' + LAT + '&longitude=' + LON +
      '&current=temperature_2m,weather_code,wind_speed_10m&timezone=America%2FNew_York&temperature_unit=fahrenheit&wind_speed_unit=mph';
    fetch(url).then(function (res) { if (!res.ok) throw new Error('wx'); return res.json(); }).then(function (data) {
      var currentWx = data.current || {};
      paint(choose(currentWx), currentWx.temperature_2m);
    }).catch(function () {
      paint({ recipe: pick('oven'), why: 'The weather didn’t load. An ordinary plate until it does.', sky: '—' }, NaN);
    });
  }
  boot();
})();
