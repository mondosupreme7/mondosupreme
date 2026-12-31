/* Shared Start menu, Find, and owner chip. One cached file for every section. */
(function () {
  'use strict';
  function toastHits(toast, nodes) {
    var box = toast.getBoundingClientRect();
    for (var i = 0; i < nodes.length; i++) {
      var rect = nodes[i].getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      if (!(box.right <= rect.left || box.left >= rect.right || box.bottom <= rect.top || box.top >= rect.bottom)) return true;
    }
    return false;
  }
  function dialogWatch(dialog) {
    var nodes = [];
    var head = dialog.querySelector('.member-head, h1, h2, h3');
    var closeBtn = dialog.querySelector('.shell-x, .member-close, [aria-label="Close"], [data-close]');
    if (head) nodes.push(head);
    if (closeBtn) nodes.push(closeBtn);
    var controls = dialog.querySelectorAll('input, button, select, textarea, a');
    for (var i = 0; i < controls.length; i++) nodes.push(controls[i]);
    nodes.head = head;
    nodes.closeBtn = closeBtn;
    return nodes;
  }
  function placeToast(toast) {
    toast.style.removeProperty('top');
    toast.style.removeProperty('bottom');
    var dialog = document.querySelector('dialog[open]');
    if (!dialog) return;
    var watched = dialogWatch(dialog);
    if (!toastHits(toast, watched)) return;
    var head = watched.head;
    var closeBtn = watched.closeBtn;
    var headerBottom = 0;
    if (head) headerBottom = Math.max(headerBottom, head.getBoundingClientRect().bottom);
    if (closeBtn) headerBottom = Math.max(headerBottom, closeBtn.getBoundingClientRect().bottom);
    var dock = document.querySelector('.studio-dock');
    var dockTop = dock && getComputedStyle(dock).display !== 'none' ? dock.getBoundingClientRect().top : window.innerHeight;
    toast.style.setProperty('top', Math.round(headerBottom + 8) + 'px', 'important');
    toast.style.setProperty('bottom', 'auto', 'important');
    var placed = toast.getBoundingClientRect();
    var controls = dialog.querySelectorAll('input, button, select, textarea, a');
    if (!toastHits(toast, controls) && placed.bottom <= dockTop - 8 && placed.top >= 8) return;
    toast.style.setProperty('top', 'auto', 'important');
    toast.style.setProperty('bottom', 'calc(var(--dock-h, 72px) + 12px)', 'important');
  }
  window.mondoToast = function (message, ms) {
    var toast = document.getElementById('toast');
    if (!toast) return;
    if (!toast.hasAttribute('popover')) toast.setAttribute('popover', 'manual');
    toast.setAttribute('role', 'status');
    toast.hidden = false;
    toast.textContent = '';
    toast.textContent = message == null ? '' : String(message);
    try {
      if (toast.matches(':popover-open')) toast.hidePopover();
      toast.showPopover();
    } catch (e) { /* popover unsupported */ }
    placeToast(toast);
    clearTimeout(window.mondoToast.timer);
    window.mondoToast.timer = setTimeout(function () {
      try { if (toast.matches(':popover-open')) toast.hidePopover(); } catch (e) { /* already closed */ }
      toast.style.removeProperty('top');
      toast.style.removeProperty('bottom');
    }, ms || 2200);
  };
  (window.mondoToastQueue || []).splice(0).forEach(function (item) {
    window.mondoToast(item[0], item[1]);
  });

  var FIND_KEY = 'mondosupreme.find.v1';
  var FIND_TTL = 5 * 60 * 1000;
  var remote = [];
  var remoteAt = 0;
  var loading = false;

  function clip(value, max) {
    return String(value || '').replace(/\s+/g, ' ').trim().slice(0, max || 180);
  }
  function readJson(key) {
    try { return JSON.parse(localStorage.getItem(key)); }
    catch (e) { return null; }
  }
  function isOwnerUser() {
    return !!(window.MONDO_MEMBER && window.MONDO_MEMBER.isOwner && window.MONDO_MEMBER.isOwner());
  }
  function appsReady() {
    return !!(window.firebase && firebase.apps && firebase.apps.length && firebase.auth);
  }
  function bootFirebase() {
    if (!window.firebase || !firebase.initializeApp || !window.MONDO_BOARD_CONFIG) return false;
    if (!firebase.apps.length && !firebase.initializeApp._mondoAppCheck) return false;
    if (!firebase.apps.length) {
      try { firebase.initializeApp(window.MONDO_BOARD_CONFIG); }
      catch (e) { /* another script won the race */ }
    }
    return appsReady();
  }

  /* Find-only aliases. These are modes inside an app, not extra nav rows. */
  var findAliases = [
    { kind: 'Game', title: 'Arcade', href: '/arcade/', text: 'arcade games cruiser brick breaker cabinet' },
    { kind: 'Game', title: 'High Seas Cruiser', href: '/arcade/', text: 'arcade seas cruise cart' },
    { kind: 'Game', title: 'Supreme Kitchen Rush', href: '/arcade/', text: 'arcade kitchen cart' },
    { kind: 'Game', title: 'Cyber Brick Breaker', href: '/arcade/', text: 'arcade breaker cart' },
    { kind: 'Game', title: 'Cinderwell', href: '/cinderwell/', text: 'cinderwell strategy skirmish kilnward reedhost ore thatch hearth' },
    { kind: 'Game', title: 'Cinderlatch', href: '/escape/', text: 'cinderlatch escape door locked room begin' },
    { kind: 'Game', title: 'Saltflare', href: '/saltflare/', text: 'saltflare formation shooter moths flare skiff marsh' },
    { kind: 'Game', title: 'Needlewake', href: '/needlewake/', text: 'needlewake vector shards glass needle field' },
    { kind: 'Game', title: 'Half Strike Fortress', href: '/fps/', text: 'half strike fortress fps shooter labs sandstorm 2fort crowbar' },
    { kind: 'Game', title: 'Half Strike Fortress — Sector C Labs', href: '/fps/', text: 'fps half strike fortress labs crowbar' },
    { kind: 'Game', title: 'Half Strike Fortress — de_sandstorm', href: '/fps/', text: 'fps half strike fortress bomb sandstorm' },
    { kind: 'Game', title: 'Half Strike Fortress — 2Fort', href: '/fps/', text: 'fps half strike fortress sentry 2fort' },
    { kind: 'Game', title: 'Phosphor Halls', href: '/phosphor/', text: 'phosphor halls maze lamp moth crumbs wardens cold lamp' },
    { kind: 'Game', title: 'Night Ford', href: '/nightford/', text: 'night ford hopper cricket barges porch lights carts river' },
    { kind: 'Game', title: 'Pier Lines', href: '/pier/', text: 'pier lines fishing tide trident whiting drum sheepshead cast hook' },
    { kind: 'Game', title: 'Craft', href: '/mmo/', text: 'craft mmo faction class goldhaven realm' },
    { kind: 'Game', title: 'Virtual Pet', href: '/pet/', text: 'virtual pet egg tamagotchi habitat park' },
    { kind: 'Game', title: 'Word Game', href: '/wordle/', text: 'wordle word game daily five letter puzzle' },
    { kind: 'Game', title: 'Connections', href: '/connections/', text: 'connections sudoku puzzle groups four daily mini' },
    { kind: 'Game', title: 'Mini Crossword', href: '/crossword/', text: 'mini crossword trivia daily clues' },
    { kind: 'Game', title: 'Mystic 8-Ball', href: '/8ball/', text: 'magic 8-ball mystic oracle fortune eight ball' }
  ];

  function addItem(list, item) {
    if (!item || !item.title || !item.href) return;
    item.kind = item.kind || 'Page';
    item.text = clip(item.text || item.title, 240);
    item.title = clip(item.title, 160);
    list.push(item);
  }
  function localItems() {
    var list = [];
    var recipes = readJson('mondosupreme.recipes.v1');
    if (Array.isArray(recipes)) {
      recipes.forEach(function (recipe) {
        if (!recipe || !recipe.title) return;
        var bits = [recipe.category].concat(recipe.tags || [], recipe.ingredients || [], recipe.notes || []);
        addItem(list, {
          kind: 'Recipe',
          title: recipe.title,
          href: '/recipes/#/recipe/' + encodeURIComponent(recipe.id || ''),
          text: bits.join(' ')
        });
      });
    }
    var pages = readJson('mondosupreme.wiki.v1');
    if (Array.isArray(pages)) {
      pages.forEach(function (page) {
        if (!page || !page.title) return;
        addItem(list, {
          kind: 'Wiki',
          title: page.title,
          href: '/wiki/#/page/' + encodeURIComponent(page.id || ''),
          text: [page.tags, page.body].join(' ')
        });
      });
    }
    var forum = readJson('mondosupreme.forum.v1');
    if (forum && forum.threads) {
      Object.keys(forum.threads).forEach(function (id) {
        var thread = forum.threads[id];
        if (!thread || !thread.title) return;
        var replies = forum.replies && forum.replies[id];
        var extra = '';
        if (replies) {
          Object.keys(replies).forEach(function (rid) {
            if (replies[rid] && replies[rid].body) extra += ' ' + replies[rid].body;
          });
        }
        addItem(list, {
          kind: 'Forum',
          title: thread.title,
          href: '/forum/#/t/' + encodeURIComponent(id),
          text: [thread.category, thread.body, extra].join(' ')
        });
      });
    }
    var market = readJson('mondosupreme.market.v1');
    if (market && market.items) {
      Object.keys(market.items).forEach(function (id) {
        var item = market.items[id];
        if (!item || !item.title) return;
        var extra = '';
        var bag = market.offers && market.offers[id];
        if (bag) {
          Object.keys(bag).forEach(function (oid) {
            if (bag[oid] && bag[oid].body) extra += ' ' + bag[oid].body;
          });
        }
        addItem(list, {
          kind: 'Listing',
          title: item.title,
          href: '/market/#/item/' + encodeURIComponent(id),
          text: [item.category, item.description, item.seller, extra].join(' ')
        });
      });
    }
    return list;
  }
  function catalog() {
    var list = [];
    var seen = {};
    NAV.forEach(function (item) {
      var key = item.title + '\n' + item.href;
      if (seen[key]) return;
      seen[key] = 1;
      addItem(list, {
        kind: item.group === 'Games' ? 'Game' : 'Section',
        title: item.title,
        href: item.href,
        text: [item.group, item.title, item.text].join(' ')
      });
    });
    findAliases.forEach(function (item) { addItem(list, item); });
    return list.concat(localItems(), remote);
  }
  function matches(item, query) {
    if (!query) return item.kind === 'Section' || item.kind === 'Game';
    var blob = (item.title + ' ' + item.kind + ' ' + item.text).toLowerCase();
    var parts = query.toLowerCase().split(/\s+/).filter(Boolean);
    for (var i = 0; i < parts.length; i++) {
      if (blob.indexOf(parts[i]) === -1) return false;
    }
    return true;
  }
  function rememberRemote(items) {
    remote = items;
    remoteAt = Date.now();
    try { sessionStorage.setItem(FIND_KEY, JSON.stringify({ at: remoteAt, items: items, fb: 1 })); }
    catch (e) { /* private mode or a full disk */ }
  }
  function loadRemoteCache() {
    try {
      var saved = JSON.parse(sessionStorage.getItem(FIND_KEY) || 'null');
      if (saved && saved.items && saved.fb === 1 && Date.now() - saved.at < FIND_TTL) {
        remote = saved.items;
        remoteAt = saved.at;
      }
    } catch (e) { /* ignore a bad cache */ }
  }
  function mapNode(kind, href, id, node, text) {
    if (!node) return null;
    var title = node.title || node.name || clip(node.body, 80);
    if (!title) return null;
    return {
      kind: kind,
      title: clip(title, 160),
      href: href,
      text: clip(text, 240)
    };
  }
  function firebaseFindReady() {
    return !!(bootFirebase() && firebase.database && firebase.auth);
  }
  function pullRemote() {
    if (!firebaseFindReady() && typeof window.mondoLoadFirebase === 'function') {
      return window.mondoLoadFirebase().then(function () {
        return pullRemoteSources();
      }, function () {
        // Firebase failed to load: show local sources only and do not cache them.
        return pullRemoteSources();
      });
    }
    return pullRemoteSources();
  }
  function pullRemoteSources() {
    var ships = fetch('/cruises/fleet.json', { cache: 'force-cache' }).then(function (response) {
      if (!response.ok) return [];
      return response.json();
    }).then(function (data) {
      var list = [];
      var rows = data && data.ships;
      if (!Array.isArray(rows)) return list;
      rows.forEach(function (ship) {
        if (!ship || !ship.name) return;
        addItem(list, {
          kind: 'Ship',
          title: ship.name,
          href: '/cruises/#' + encodeURIComponent(ship.mmsi || ''),
          text: [ship.class, ship.year, ship.imo, ship.mmsi].join(' ')
        });
      });
      return list;
    }).catch(function () { return []; });

    var cloud = Promise.resolve([]);
    if (bootFirebase() && firebase.database) {
      cloud = new Promise(function (resolve) {
        var auth = firebase.auth();
        var unsub = function () {};
        var finish = function (user) {
          if (!user) { resolve([]); return; }
          var db = firebase.database();
          Promise.all([
            db.ref('recipes/items').once('value').catch(function () { return null; }),
            db.ref('wiki/items').once('value').catch(function () { return null; }),
            db.ref('forum/threads').once('value').catch(function () { return null; }),
            db.ref('forum/replies').once('value').catch(function () { return null; }),
            db.ref('market/items').once('value').catch(function () { return null; })
          ]).then(function (snaps) {
            var list = [];
            var recipes = snaps[0] && snaps[0].val();
            if (recipes) {
              Object.keys(recipes).forEach(function (id) {
                var node = recipes[id];
                if (!node) return;
                addItem(list, mapNode('Recipe', '/recipes/#/recipe/' + encodeURIComponent(id), id, node, [node.category, node.tags, node.ingredients, node.notes].join(' ')));
              });
            }
            var notes = snaps[1] && snaps[1].val();
            if (notes) {
              Object.keys(notes).forEach(function (id) {
                var node = notes[id];
                addItem(list, mapNode('Wiki', '/wiki/#/page/' + encodeURIComponent(id), id, node, [node.tags, node.body].join(' ')));
              });
            }
            var threads = snaps[2] && snaps[2].val();
            var replies = snaps[3] && snaps[3].val();
            if (threads) {
              Object.keys(threads).forEach(function (id) {
                var node = threads[id];
                var extra = '';
                var bag = replies && replies[id];
                if (bag) {
                  Object.keys(bag).forEach(function (rid) {
                    if (bag[rid] && bag[rid].body) extra += ' ' + bag[rid].body;
                  });
                }
                addItem(list, mapNode('Forum', '/forum/#/t/' + encodeURIComponent(id), id, node, [node.category, node.body, extra].join(' ')));
              });
            }
            var listings = snaps[4] && snaps[4].val();
            if (listings) {
              Object.keys(listings).forEach(function (id) {
                var node = listings[id];
                addItem(list, mapNode('Listing', '/market/#/item/' + encodeURIComponent(id), id, node, [node.category, node.description, node.seller].join(' ')));
              });
            }
            resolve(list);
          }).catch(function () { resolve([]); });
        };
        if (auth.currentUser) { finish(auth.currentUser); return; }
        var settled = false;
        unsub = auth.onAuthStateChanged(function (user) {
          if (settled) return;
          if (user) { settled = true; unsub(); finish(user); return; }
          if (window.__mondoPageAuth) return;
          auth.signInAnonymously().catch(function () { if (!settled) { settled = true; unsub(); finish(null); } });
        });
        setTimeout(function () {
          if (settled) return;
          settled = true;
          try { unsub(); } catch (e) { /* already detached */ }
          finish(auth.currentUser);
        }, 2500);
      });
    }
    return Promise.all([ships, cloud]).then(function (parts) {
      remote = parts[0].concat(parts[1]);
      // Cache only results built after Firebase was ready and auth had a user.
      // Pre-Firebase or partial (ships-only) results are never cached.
      if (firebaseFindReady() && firebase.auth().currentUser) rememberRemote(remote);
    });
  }

  function paintHit(root, href, kindText, titleText) {
    var li = document.createElement('li');
    var link = document.createElement('a');
    link.className = 'shell-hit';
    link.href = href;
    var kind = document.createElement('span');
    kind.className = 'shell-kind';
    kind.textContent = kindText;
    var title = document.createElement('b');
    title.textContent = titleText;
    link.appendChild(kind);
    link.appendChild(title);
    li.appendChild(link);
    root.appendChild(li);
  }

  function paintResults(root, query) {
    var items = catalog().filter(function (item) { return matches(item, query); }).slice(0, 40);
    root.replaceChildren();
    if (!items.length) {
      var empty = document.createElement('li');
      empty.className = 'shell-empty';
      empty.textContent = loading ? 'Looking through the site…' : 'Nothing matched.';
      root.appendChild(empty);
      if (!loading && query) {
        paintHit(root, '/search/?q=' + encodeURIComponent(query), 'Search', 'Search for \u201c' + query + '\u201d');
      }
      return;
    }
    items.forEach(function (item) {
      paintHit(root, item.href, item.kind, item.title);
    });
  }

  function hasOwnClose(dlg) {
    if (dlg.querySelector('.shell-x,[data-close],[value="cancel"],.close')) return true;
    var buttons = dlg.querySelectorAll('button');
    for (var i = 0; i < buttons.length; i++) {
      var label = (buttons[i].getAttribute('aria-label') || buttons[i].textContent || '').replace(/\s+/g, ' ').trim();
      if (/^(close|cancel|x|x close)$/i.test(label)) return true;
    }
    return false;
  }
  function armDialogs(scope) {
    (scope || document).querySelectorAll('dialog').forEach(function (dlg) {
      if (hasOwnClose(dlg)) return;
      var heading = dlg.querySelector('h2');
      if (heading && !dlg.getAttribute('aria-labelledby')) {
        if (!heading.id) heading.id = (dlg.id || 'dlg') + 'Title';
        dlg.setAttribute('aria-labelledby', heading.id);
      }
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'shell-x';
      btn.textContent = '\u00d7';
      btn.setAttribute('aria-label', 'Close');
      btn.addEventListener('click', function () {
        if (typeof dlg.close === 'function') dlg.close();
      });
      var header = dlg.querySelector(':scope > header');
      if (!header) {
        header = document.createElement('header');
        if (heading && heading.parentNode === dlg) header.appendChild(heading);
        dlg.insertBefore(header, dlg.firstChild);
      }
      header.appendChild(btn);
    });
  }
  window.MONDO_SHELL_ARM = armDialogs;

  function bindClosedBy(scope) {
    if ('closedBy' in HTMLDialogElement.prototype) return;
    (scope || document).querySelectorAll('dialog[closedby="any"]').forEach(function (dlg) {
      if (dlg.dataset.closedByBound) return;
      dlg.dataset.closedByBound = '1';
      var pressedOutside = false;
      function outside(event) {
        var rect = dlg.getBoundingClientRect();
        return event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom;
      }
      dlg.addEventListener('pointerdown', function (event) { pressedOutside = outside(event); });
      dlg.addEventListener('pointerup', function (event) {
        if (pressedOutside && outside(event) && typeof dlg.close === 'function') dlg.close();
        pressedOutside = false;
      });
    });
  }

  function buildFind() {
    var dlg = document.createElement('dialog');
    dlg.id = 'shellFind';
    dlg.className = 'shell-find';
    dlg.setAttribute('closedby', 'any');
    dlg.setAttribute('aria-labelledby', 'shellFindTitle');
    var title = document.createElement('h2');
    title.id = 'shellFindTitle';
    title.textContent = 'Find';
    var label = document.createElement('label');
    label.textContent = 'Search apps, recipes, ships, notes, posts, listings, and games';
    var input = document.createElement('input');
    input.id = 'shellFindInput';
    input.type = 'search';
    input.autocomplete = 'off';
    input.enterKeyHint = 'search';
    input.spellcheck = false;
    input.setAttribute('autocapitalize', 'off');
    input.setAttribute('autocorrect', 'off');
    input.placeholder = 'Try tide, pasta, local, or 8-ball';
    input.setAttribute('aria-label', 'Search the site');
    label.appendChild(input);
    var results = document.createElement('ul');
    results.id = 'shellFindResults';
    results.className = 'shell-results';
    dlg.appendChild(title);
    dlg.appendChild(label);
    dlg.appendChild(results);
    document.body.appendChild(dlg);
    armDialogs(dlg.parentNode);
    bindClosedBy(dlg.parentNode);
    input.addEventListener('input', function () { paintResults(results, input.value.trim()); });
    input.addEventListener('keydown', function (event) {
      if (event.key !== 'Enter' || event.isComposing) return;
      event.preventDefault();
      var hit = results.querySelector('.shell-hit');
      if (hit && hit.getAttribute('href')) {
        location.href = hit.href;
        return;
      }
      var query = input.value.trim();
      if (query) location.href = '/search/?q=' + encodeURIComponent(query);
    });
    dlg.addEventListener('close', function () { input.value = ''; });
    return { dlg: dlg, input: input, results: results };
  }

  function buildOwnerDialog() {
    var dlg = document.createElement('dialog');
    dlg.id = 'shellOwnerDialog';
    dlg.className = 'shell-find';
    var title = document.createElement('h2');
    title.textContent = 'Owner sign-in';
    var copy = document.createElement('p');
    copy.textContent = 'Sign in with your email and password. Webmaster tools turn on when this account is listed under admins. The password is checked by Firebase and is not stored here.';
    var form = document.createElement('form');
    var emailLabel = document.createElement('label');
    emailLabel.textContent = 'Email';
    var email = document.createElement('input');
    email.type = 'email';
    email.autocomplete = 'username';
    email.required = true;
    emailLabel.appendChild(email);
    var passLabel = document.createElement('label');
    passLabel.textContent = 'Password';
    var pass = document.createElement('input');
    pass.type = 'password';
    pass.autocomplete = 'current-password';
    pass.required = true;
    passLabel.appendChild(pass);
    var err = document.createElement('p');
    err.hidden = true;
    var submit = document.createElement('button');
    submit.type = 'submit';
    submit.className = 'shell-tool';
    submit.textContent = 'Sign in';
    form.appendChild(emailLabel);
    form.appendChild(passLabel);
    form.appendChild(err);
    form.appendChild(submit);
    dlg.appendChild(title);
    dlg.appendChild(copy);
    dlg.appendChild(form);
    document.body.appendChild(dlg);
    armDialogs(document);
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      err.hidden = true;
      if (!bootFirebase()) {
        err.textContent = 'Sign-in is not available on this page.';
        err.hidden = false;
        return;
      }
      firebase.auth().signInWithEmailAndPassword(email.value.trim(), pass.value).then(function () {
        pass.value = '';
        dlg.close();
      }).catch(function () {
        pass.value = '';
        err.textContent = 'That email or password is wrong.';
        err.hidden = false;
      });
    });
    return dlg;
  }

  var AUDIO_KEY = 'mondosupreme.audio.v1';
  var FX_KEY = 'mondosupreme.fx.v1';
  /* One nav for every page: the top bar, the All Apps drawer, and Find. */
  var NAV = [
    { group: 'Today', title: 'Home', href: '/', icon: 'home', text: 'home landing portal dashboard launcher space coast cocoa' },
    { group: 'Today', title: 'Weather', href: '/weather/', icon: 'radar', text: 'weather radar doppler forecast cocoa port canaveral temperature rain' },
    { group: 'Today', title: 'Tide & Surf', href: '/tides/', icon: 'tide', text: 'tide tides surf wave waves swell beach ocean port canaveral trident pier marine' },
    { group: 'Today', title: 'Beach', href: '/beach/', icon: 'beach', text: 'beach cocoa beach call waves wind swim go stay home lifeguard' },
    { group: 'Today', title: 'Launches', href: '/launches/', icon: 'rocket', text: 'launch launches launch control cape canaveral kennedy rocket falcon artemis starship countdown' },
    { group: 'Today', title: 'Sky', href: '/sky/', icon: 'sky', text: 'sky tonight moon sunset sunrise iss space station stars cocoa' },
    { group: 'Today', title: 'Porch', href: '/porch/', icon: 'porch', text: 'porch counter clock tide launch moon beach cocoa kitchen' },
    { group: 'Today', title: 'Launch window', href: '/window/', icon: 'look', text: 'launch window see the rocket cape cloud glow flame cocoa look east' },
    { group: 'Today', title: 'In season', href: '/season/', icon: 'season', text: 'season turtles manatees scrub jays stone crabs brevard week' },
    { group: 'Today', title: 'Cruises', href: '/cruises/', icon: 'ship', text: 'ships harbor cruise line port canaveral sailing' },
    { group: 'Today', title: 'Tropics', href: '/tropics/', icon: 'storm', text: 'tropics tropical hurricane hurricanes storm storms atlantic basin cyclone nhc' },
    { group: 'Today', title: 'Local Guide', href: '/local/', icon: 'pin', text: 'local guide events calendar cocoa merritt island cocoa beach brevard town happening' },
    { group: 'Today', title: 'Planting', href: '/planting/', icon: 'sprout', text: 'planting garden zone 10a 32927 cocoa port st john vegetables herbs flowers fruit calendar' },
    { group: 'Today', title: 'Springs', href: '/springs/', icon: 'spring', text: 'springs florida spring swimming park manatee blue spring rainbow wekiwa ginnie' },
    { group: 'Kitchen', title: 'Recipes', href: '/recipes/', icon: 'pot', text: 'kitchen cookbook food cooking pasta dinner' },
    { group: 'Kitchen', title: "Tonight's plate", href: '/plate/', icon: 'plate', text: 'tonight plate dinner weather recipe grocery pot grill' },
    { group: 'Kitchen', title: 'Grocery List', href: '/grocery/', icon: 'meal', text: 'grocery list shopping aisle servings cart' },
    { group: 'Kitchen', title: 'Recipe TV', href: '/daily-recipe/', icon: 'tv', text: 'daily recipe youtube show realplayer chef television' },
    { group: 'Kitchen', title: 'Stocks', href: '/stocks/', icon: 'chart', text: 'stocks market quote oversold rsi swing screen ticker informational' },
    { group: 'Kitchen', title: 'Search', href: '/search/', icon: 'search', text: 'ask search engine cyber butler find hollis' },
    { group: 'Games', title: 'Games', href: '/games/', icon: 'joy', text: 'games list arcade puzzles word crossword pet 8-ball cinderwell craft fps' },
    { group: 'Lounge', title: 'Guestbook', href: '/guestbook/', icon: 'note', text: 'guestbook sign the book notes stamps' },
    { group: 'Lounge', title: 'Chat', href: '/chat/', icon: 'aim', text: 'chat room talk messages public members' },
    { group: 'Lounge', title: 'Bulletin Forum', href: '/forum/', icon: 'forum', text: 'forum bulletin board posts topics members' },
    { group: 'Lounge', title: 'Marketplace', href: '/market/', icon: 'gavel', text: 'marketplace market classifieds for sale listing shop members' },
    { group: 'Lounge', title: 'Paint', href: '/board/', icon: 'paint', text: 'paint drawing whiteboard board canvas members' },
    { group: 'Lounge', title: 'Wiki', href: '/wiki/', icon: 'book', text: 'wiki notes notebook pages' },
    { group: 'Lounge', title: 'Radio', href: '/radio/', icon: 'radio', text: 'radio soundboard stream stations synth' },
    { group: 'Info', title: 'About', href: '/about/', icon: 'shield', text: 'about what this site is space coast phone home screen' },
    { group: 'Info', title: 'Privacy', href: '/privacy/', icon: 'shield', text: 'privacy delete my data account policy analytics' }
  ];
  window.MONDO_NAV = NAV;
  var toyLinks = [
    { title: '56k Dial-Up', href: '/#dialup', icon: 'modem' },
    { title: 'Magic 8-Ball', href: '/8ball/', icon: 'ball' },
    { title: 'Lava Lamp', href: '/#lava', icon: 'lava' },
    { title: 'Pog Collection', href: '/#pogs', icon: 'pog' },
    { title: 'Desktop blue screen', href: '/#bsod', icon: 'bsod' }
  ];
  var ICONS = {
    pot: [[2,10,12,4,'#c0c0c0'],[4,6,8,4,'#808080'],[6,4,4,2,'#404040'],[1,10,2,2,'#000'],[13,10,2,2,'#000'],[5,12,6,2,'#000']],
    ship: [[2,8,12,3,'#fff'],[6,5,4,3,'#c0c0c0'],[4,11,10,2,'#000080'],[8,3,2,2,'#ff0000'],[1,11,2,2,'#003399'],[13,11,2,2,'#003399']],
    book: [[3,2,10,12,'#000080'],[5,2,8,12,'#fff'],[6,5,6,1,'#000'],[6,8,6,1,'#000'],[6,11,4,1,'#000']],
    paint: [[2,10,8,4,'#c0c0c0'],[8,4,2,8,'#804000'],[10,2,4,4,'#ff0000'],[3,12,6,1,'#000'],[4,8,2,2,'#0000ff']],
    aim: [[2,2,12,12,'#ffff00'],[4,6,2,2,'#000'],[10,6,2,2,'#000'],[5,10,6,2,'#000']],
    joy: [[4,2,8,4,'#000'],[6,6,4,2,'#c0c0c0'],[2,8,12,4,'#000080'],[4,9,2,2,'#ff0000'],[10,9,2,2,'#00ff00']],
    egg: [[5,2,6,4,'#fff'],[4,6,8,6,'#ffe14a'],[6,8,4,2,'#000'],[3,12,10,2,'#808080']],
    note: [[3,2,10,12,'#fff'],[5,5,6,1,'#000080'],[5,8,6,1,'#000080'],[5,11,4,1,'#000080'],[11,2,2,3,'#ffcc00']],
    gavel: [[1,3,9,2,'#c4a574'],[1,5,9,2,'#8b5a2b'],[8,2,3,2,'#e8e8e8'],[4,7,2,6,'#6b3e1e'],[3,12,4,2,'#3a2412']],
    sword: [[8,1,2,8,'#c0c0c0'],[6,8,6,2,'#ffd100'],[8,10,2,4,'#804000'],[4,3,3,2,'#ff0000']],
    gun: [[2,6,8,3,'#404040'],[8,4,4,3,'#808080'],[10,7,4,2,'#000'],[3,9,3,3,'#654321']],
    door: [[4,2,8,12,'#6b3a1f'],[10,8,2,2,'#ffd100'],[5,3,6,4,'#87ceeb'],[6,12,4,2,'#000']],
    banner: [[2,1,2,14,'#3a2618'],[4,2,9,3,'#c47a3a'],[4,5,7,2,'#e85d04'],[4,7,9,3,'#3f6b45'],[11,3,2,2,'#f4e1c1']],
    modem: [[2,6,12,6,'#c0c0c0'],[4,8,2,2,'#00ff00'],[7,8,2,2,'#ffff00'],[10,4,2,2,'#000'],[11,2,2,2,'#000']],
    ball: [[4,2,8,8,'#000'],[6,4,4,4,'#fff'],[7,10,2,4,'#000'],[5,10,6,2,'#000']],
    lava: [[6,2,4,2,'#c0c0c0'],[5,4,6,10,'#202060'],[7,6,2,3,'#ff00ff'],[6,11,3,2,'#ff6600']],
    pog: [[3,3,10,10,'#ff6600'],[5,5,6,6,'#ffff00'],[6,7,4,2,'#000']],
    bsod: [[2,2,12,12,'#0000aa'],[4,5,8,1,'#fff'],[4,7,8,1,'#fff'],[4,9,6,1,'#fff']],
    quote: [[2,2,12,12,'#001800'],[3,4,7,1,'#39ff14'],[3,6,9,1,'#39ff14'],[3,8,6,1,'#39ff14'],[3,11,4,1,'#ffcc00']],
    word: [[1,1,6,6,'#538d4e'],[9,1,6,6,'#c9b458'],[1,9,6,6,'#3a3a3a'],[9,9,6,6,'#538d4e']],
    tv: [[1,3,14,8,'#202020'],[2,4,12,6,'#001800'],[3,5,10,1,'#39ff14'],[4,7,6,1,'#39ff14'],[6,11,4,2,'#808080'],[3,13,10,1,'#404040']],
    radar: [[2,2,12,8,'#000080'],[3,3,10,1,'#ff7a00'],[3,5,7,1,'#fff'],[3,7,5,1,'#7fdfff'],[6,10,4,2,'#c0c0c0'],[4,12,8,2,'#808080'],[12,1,2,2,'#ffcc00']],
    search: [[4,1,8,3,'#1a1a1a'],[2,4,12,2,'#1a1a1a'],[3,7,8,8,'#000080'],[5,9,4,4,'#7fdfff'],[10,12,3,2,'#ffd100'],[12,14,2,2,'#c0c0c0']],
    meal: [[2,6,12,6,'#fff'],[4,4,8,2,'#ff6600'],[3,8,10,2,'#39ff14'],[6,2,4,2,'#ffe14a']],
    rocket: [[6,1,4,3,'#fff'],[7,4,2,4,'#ff0000'],[5,8,6,2,'#c0c0c0'],[4,10,8,2,'#000080'],[6,12,4,2,'#ff6600']],
    radio: [[2,4,12,8,'#000080'],[4,6,3,3,'#39ff14'],[9,6,3,3,'#ffcc00'],[6,12,4,2,'#c0c0c0'],[3,2,2,2,'#000']],
    cross: [[1,1,4,4,'#000080'],[6,1,4,4,'#000'],[11,1,4,4,'#000080'],[1,6,4,4,'#000'],[6,6,4,4,'#000080'],[11,6,4,4,'#000'],[1,11,4,4,'#000080'],[6,11,4,4,'#000'],[11,11,4,4,'#000080']],
    home: [[2,7,12,2,'#c0c0c0'],[4,9,8,5,'#808080'],[7,11,2,3,'#fff'],[6,4,4,3,'#000080']],
    shield: [[6,2,4,2,'#c0c0c0'],[4,4,8,7,'#000080'],[6,6,4,3,'#7fdfff'],[7,11,2,3,'#c0c0c0']],
    tide: [[1,3,14,2,'#000080'],[1,7,14,2,'#1084d0'],[1,11,14,2,'#7fdfff']],
    puzzle: [[2,2,5,5,'#ffcc00'],[9,2,5,5,'#00aa00'],[2,9,5,5,'#ff0000'],[9,9,5,5,'#0000ff']],
    pin: [[6,1,4,4,'#ff0000'],[7,5,2,6,'#404040'],[5,11,6,2,'#808080']],
    sprout: [[7,2,2,3,'#166534'],[4,5,8,3,'#22c55e'],[6,8,4,3,'#15803d'],[7,11,2,3,'#854d0e']],
    storm: [[2,3,12,4,'#c0c0c0'],[5,8,4,2,'#ffff00'],[6,10,2,4,'#000080']],
    chart: [[2,12,3,2,'#00aa00'],[6,8,3,6,'#00aa00'],[10,5,3,9,'#00aa00'],[2,14,12,1,'#000']],
    forum: [[1,2,10,7,'#fff'],[3,4,6,1,'#000080'],[3,6,5,1,'#000080'],[1,9,6,4,'#c0c0c0'],[8,6,7,6,'#ffffcc']],
    flare: [[6,1,4,2,'#ffb703'],[7,3,2,2,'#fff3c4'],[4,6,8,3,'#146e72'],[3,9,10,3,'#e6c27a'],[2,12,3,2,'#8d6840'],[11,12,3,2,'#8d6840']],
    needle: [[7,1,2,7,'#d7fff6'],[5,8,6,2,'#7ee0ff'],[3,11,3,3,'#9db4ff'],[10,12,3,2,'#ffd59a']],
    lamp: [[6,3,4,2,'#fff3c4'],[5,5,6,5,'#ffe14a'],[6,10,4,2,'#c0c0c0'],[4,13,8,1,'#808080']],
    ford: [[3,8,10,2,'#c0c0c0'],[4,5,8,3,'#000080'],[6,3,4,2,'#ffcc00'],[5,10,2,3,'#804000'],[9,10,2,3,'#804000']],
    spring: [[6,2,4,3,'#7fdfff'],[5,5,6,5,'#1084d0'],[6,10,4,3,'#000080'],[4,13,8,2,'#7fdfff']]
  };
  /* Self-hosted line icons. 24px grid, uniform 2px stroke, Lucide/Phosphor style. Original drawings, no CDN. */
  var LINE = {
    home: '<path d="M4 10.5 12 4l8 6.5"/><path d="M6 9.8V20h12V9.8"/><path d="M10 20v-5h4v5"/>',
    pot: '<path d="M5 10h14"/><path d="M7 10v7.5A2.5 2.5 0 0 0 9.5 20h5a2.5 2.5 0 0 0 2.5-2.5V10"/><path d="M9 7.5a3 3 0 0 1 6 0"/>',
    ship: '<path d="M3 15h18"/><path d="M5 15l1.5 4h11L19 15"/><path d="M8 15V8h6l3 3v4"/><path d="M12 8V4"/>',
    book: '<path d="M12 6.5C10.5 5 8.2 4 5 4v14c3.2 0 5.5 1 7 2.5C13.5 19 15.8 18 19 18V4c-3.2 0-5.5 1-7 2.5z"/><path d="M12 6.5V20.5"/>',
    paint: '<path d="m14.5 5.5 4 4"/><path d="m13 7 4 4-7.5 7.5H5.5V14z"/>',
    aim: '<path d="M5 16.5A8 8 0 1 1 8.5 19L4 20.5 5 16.5z"/>',
    joy: '<rect x="2.5" y="8" width="19" height="9" rx="4.5"/><path d="M7 12.5h3M8.5 11v3"/><circle cx="15.5" cy="11.5" r=".8" fill="currentColor" stroke="none"/><circle cx="17.5" cy="13.5" r=".8" fill="currentColor" stroke="none"/>',
    egg: '<path d="M12 21c4.2 0 7-3.4 7-7.6C19 8.2 16.2 3 12 3S5 8.2 5 13.4C5 17.6 7.8 21 12 21z"/>',
    note: '<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M14 3.5V8h4"/><path d="M9.5 12h5M9.5 16h3.5"/>',
    gavel: '<path d="M4 20h6"/><path d="m8 16 6-6"/><path d="m11 7 6 6"/><path d="m13 5 6 6-5 5-6-6z"/>',
    sword: '<path d="M14.5 4.5 20 10l-8.5 8.5"/><path d="M11.5 15.5 8 19"/><path d="M6.5 17.5 4 20"/><path d="m9 13 2 2"/>',
    gun: '<circle cx="12" cy="12" r="7"/><path d="M12 2.5v3.5M12 18v3.5M2.5 12H6M18 12h3.5"/><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none"/>',
    door: '<path d="M7 3.5h10V21H7z"/><path d="M14.5 12h.01"/>',
    banner: '<path d="M5 21V3"/><path d="M5 4h11l-2.2 3.5L16 11H5"/>',
    modem: '<path d="M4 14h16v5H4z"/><path d="M8 14V8.5M12 14V5M16 14v-4"/>',
    ball: '<circle cx="12" cy="12" r="9"/><text x="12" y="16" text-anchor="middle" font-size="10" font-family="Inter, ui-sans-serif, sans-serif" font-weight="700" fill="currentColor" stroke="none">8</text>',
    lava: '<path d="M9 3.5h6v2.2l-1 13.3H10L9 5.7z"/><path d="M11 9.5h2M10.5 14h3"/>',
    pog: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    bsod: '<rect x="3.5" y="4" width="17" height="12" rx="1.5"/><path d="M8 20h8M7 8h10M7 11.5h6"/>',
    quote: '<path d="M4 18V9l4-3v12"/><path d="M12 18V9l4-3v12"/><path d="M4 18h16"/>',
    word: '<rect x="2" y="8" width="3.1" height="8" rx=".5" fill="currentColor" stroke="none"/><rect x="6.15" y="8" width="3.1" height="8" rx=".5" fill="currentColor" stroke="none"/><rect x="10.3" y="8" width="3.1" height="8" rx=".5" fill="currentColor" stroke="none"/><rect x="14.45" y="8" width="3.1" height="8" rx=".5" fill="currentColor" stroke="none"/><rect x="18.6" y="8" width="3.1" height="8" rx=".5" fill="currentColor" stroke="none"/>',
    tv: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M8 21h8M8 3.5 12 6l4-2.5"/>',
    radar: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><path d="m12 12 5-4"/><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    meal: '<circle cx="8" cy="20" r="1.2" fill="currentColor" stroke="none"/><circle cx="17" cy="20" r="1.2" fill="currentColor" stroke="none"/><path d="M3 4h2l1.6 9.2a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 2-1.6L21 7H6"/>',
    rocket: '<path d="M12 2.5 16.5 12v3.5h-9V12z"/><path d="M7.5 13.5 4.5 17l4-1.2"/><path d="M16.5 13.5 19.5 17l-4-1.2"/><path d="M10.5 19h3L12 21.5z"/><circle cx="12" cy="10" r="1.1" fill="currentColor" stroke="none"/>',
    radio: '<rect x="3" y="8" width="18" height="11" rx="2"/><circle cx="8" cy="13.5" r="2"/><path d="M13 12h5M13 15h3.5M7.5 8 14 3.5"/>',
    cross: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
    shield: '<path d="M12 3 19 6v6.2c0 4.2-2.9 6.8-7 7.8-4.1-1-7-3.6-7-7.8V6z"/>',
    apps: '<rect x="4" y="4" width="6" height="6" rx="1.5"/><rect x="14" y="4" width="6" height="6" rx="1.5"/><rect x="4" y="14" width="6" height="6" rx="1.5"/><rect x="14" y="14" width="6" height="6" rx="1.5"/>',
    tide: '<path d="M3 7c1.2 1.2 2.2 1.8 3.6 1.8 2.2 0 2.6-1.8 4.6-1.8s2.4 1.8 4.6 1.8c1.4 0 2.4-.6 3.6-1.8"/><path d="M3 12c1.2 1.2 2.2 1.8 3.6 1.8 2.2 0 2.6-1.8 4.6-1.8s2.4 1.8 4.6 1.8c1.4 0 2.4-.6 3.6-1.8"/><path d="M3 17c1.2 1.2 2.2 1.8 3.6 1.8 2.2 0 2.6-1.8 4.6-1.8s2.4 1.8 4.6 1.8c1.4 0 2.4-.6 3.6-1.8"/>',
    beach: '<path d="M4 15c1.3 1.1 2.3 1.5 3.6 1.5 2 0 2.3-1.5 4.4-1.5s2.4 1.5 4.4 1.5c1.3 0 2.3-.4 3.6-1.5"/><path d="M3 19c1.5 1.1 2.6 1.5 4 1.5 2.2 0 2.5-1.5 4.8-1.5s2.6 1.5 4.8 1.5c1.4 0 2.5-.4 4-1.5"/><circle cx="16.5" cy="7" r="2.2"/>',
    sky: '<path d="M15 4.5a4.8 4.8 0 1 0 4.2 6.6A3.8 3.8 0 1 1 15 4.5z"/><circle cx="6.5" cy="16" r=".7" fill="currentColor" stroke="none"/><circle cx="10" cy="19" r=".55" fill="currentColor" stroke="none"/><circle cx="13.5" cy="16.5" r=".55" fill="currentColor" stroke="none"/>',
    puzzle: '<circle cx="7" cy="7" r="2.1"/><circle cx="17" cy="7" r="2.1"/><circle cx="7" cy="17" r="2.1"/><circle cx="17" cy="17" r="2.1"/><path d="M9.1 7h5.8M7 9.1v5.8M17 9.1v5.8M9.1 17h5.8"/>',
    pin: '<path d="M12 21s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11z"/><circle cx="12" cy="10" r="2.2"/>',
    sprout: '<path d="M12 21V10"/><path d="M12 14c-3-1-5-3.5-5-6 3.2 0 5 2 5 6z"/><path d="M12 12c3-.6 5.5-2.6 6-5.5-3.4.2-5.4 2.2-6 5.5z"/>',
    storm: '<path d="M8 16h8.2a3.6 3.6 0 0 0 .3-7.2 5 5 0 0 0-9.6 1.6A3.1 3.1 0 0 0 8 16z"/><path d="m11 9.5 2.6 3.4H11L13.2 17"/>',
    chart: '<path d="M4 19V5"/><path d="M4 19h16"/><path d="m7 15 4-4 3 2 5-6"/>',
    forum: '<path d="M6 16.5 3.5 19V6.5A2.5 2.5 0 0 1 6 4h8a2.5 2.5 0 0 1 2.5 2.5V14a2.5 2.5 0 0 1-2.5 2.5z"/><path d="M10 16.5V18a2 2 0 0 0 2 2h5.2L20.5 22v-8A2 2 0 0 0 18.5 12H16"/>',
    flare: '<path d="M12 3c1.2 2 2 3.2 2 4.5a2 2 0 0 1-4 0C10 6.2 10.8 5 12 3z"/><path d="M8 11h8v3H8z"/><path d="M5 14h14l-2 4H7z"/>',
    needle: '<path d="M12 3 16 14 12 12 8 14z"/><path d="M4 18h4M16 18h4M6 21h3M15 21h3"/>',
    lamp: '<path d="M9 18h6"/><path d="M10 21h4"/><path d="M8 14.5A4 4 0 1 1 16 14.5c0 1.6-1 2.4-2 3.2V18h-4v-.3c-1-.8-2-1.6-2-3.2z"/>',
    ford: '<path d="M4 17h16"/><path d="M7 17V10l5-4 5 4v7"/><path d="M11 17v-4h2v4"/>',
    porch: '<path d="M3 12 12 5l9 7"/><path d="M6 11.2V20h12v-8.8"/><path d="M2 20h20"/>',
    look: '<path d="M2.5 12S6 6.5 12 6.5 21.5 12 21.5 12 18 17.5 12 17.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.4"/>',
    plate: '<ellipse cx="12" cy="13" rx="8" ry="4.5"/><path d="M8.5 9c.7-1.8 2-2.8 3.5-2.8S15 7.2 15.5 9"/>',
    season: '<path d="M12 21V9"/><path d="M12 13c-3.4-.4-5.5-2.6-5.5-5.5 3.2.2 5.5 2.4 5.5 5.5z"/><circle cx="16.5" cy="6.5" r="2"/>',
    hook: '<path d="M9 3.5v8.2a4 4 0 0 0 8 0"/><path d="M17 11.5v2.2"/><circle cx="9" cy="3.5" r=".9" fill="currentColor" stroke="none"/>',
    spring: '<path d="M12 3.5c2.8 3.4 5.5 6.2 5.5 9.4A5.5 5.5 0 0 1 12 18.4 5.5 5.5 0 0 1 6.5 12.9C6.5 9.7 9.2 6.9 12 3.5z"/><path d="M8 20.5c1.3-.8 2.6-.8 4 0s2.7.8 4 0"/>'
  };
  /* Tile fill plus a dark stroke. Same pair in light and dark so the icon never sits white-on-navy. */
  var ACCENT = {
    home: ['#e2e8f0', '#0f172a'],
    pot: ['#ffedd5', '#9a3412'],
    ship: ['#ccfbf1', '#115e59'],
    book: ['#f3e8ff', '#6b21a8'],
    paint: ['#fce7f3', '#9d174d'],
    aim: ['#dbeafe', '#1e3a8a'],
    joy: ['#fef9c3', '#854d0e'],
    egg: ['#fef3c7', '#92400e'],
    note: ['#e2e8f0', '#0f172a'],
    gavel: ['#f5f5f4', '#44403c'],
    sword: ['#ffe4e6', '#be123c'],
    gun: ['#e2e8f0', '#1e293b'],
    door: ['#f5f5f4', '#292524'],
    banner: ['#ffedd5', '#9a3412'],
    modem: ['#cffafe', '#155e75'],
    ball: ['#f1f5f9', '#0f172a'],
    lava: ['#ffedd5', '#c2410c'],
    pog: ['#fef9c3', '#a16207'],
    bsod: ['#dbeafe', '#1e3a8a'],
    quote: ['#d1fae5', '#065f46'],
    word: ['#dcfce7', '#166534'],
    tv: ['#ede9fe', '#5b21b6'],
    radar: ['#e0f2fe', '#0c4a6e'],
    search: ['#e0e7ff', '#312e81'],
    meal: ['#dcfce7', '#14532d'],
    rocket: ['#ffe4e6', '#9f1239'],
    radio: ['#fde68a', '#713f12'],
    cross: ['#ede9fe', '#5b21b6'],
    shield: ['#d1fae5', '#065f46'],
    apps: ['#e2e8f0', '#334155'],
    tide: ['#cffafe', '#155e75'],
    beach: ['#fef3c7', '#92400e'],
    sky: ['#e0e7ff', '#312e81'],
    puzzle: ['#fef3c7', '#92400e'],
    pin: ['#fee2e2', '#991b1b'],
    sprout: ['#dcfce7', '#14532d'],
    storm: ['#ddd6fe', '#4c1d95'],
    chart: ['#ecfccb', '#3f6212'],
    forum: ['#e2e8f0', '#1e293b'],
    flare: ['#ffedd5', '#9a3412'],
    needle: ['#cffafe', '#155e75'],
    lamp: ['#fef9c3', '#854d0e'],
    ford: ['#dbeafe', '#1e3a8a'],
    porch: ['#ffedd5', '#9a3412'],
    look: ['#e0e7ff', '#312e81'],
    plate: ['#ffedd5', '#9a3412'],
    season: ['#dcfce7', '#14532d'],
    hook: ['#cffafe', '#155e75'],
    spring: ['#cffafe', '#155e75']
  };
  function lineSvg(name, className) {
    var cls = className ? ' class="' + className + '"' : '';
    return '<svg' + cls + ' viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (LINE[name] || LINE.note) + '</svg>';
  }
  function appTile(name) {
    var tile = document.createElement('span');
    tile.className = 'app-tile';
    var colors = ACCENT[name] || ACCENT.note;
    tile.style.setProperty('--app-bg', colors[0]);
    tile.style.setProperty('--app-ink', colors[1]);
    tile.innerHTML = lineSvg(name);
    return tile;
  }
  function glyphPair(name) {
    var wrap = document.createElement('span');
    wrap.className = 'dock-glyph';
    var modern = document.createElement('span');
    modern.className = 'app-modern';
    modern.innerHTML = lineSvg(name);
    var classic = document.createElement('span');
    classic.className = 'app-pixel';
    classic.appendChild(pixelIcon(name));
    wrap.appendChild(modern);
    wrap.appendChild(classic);
    return wrap;
  }
  function pixelIcon(name) {
    var cells = ICONS[name] || ICONS.pot;
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 16 16');
    svg.setAttribute('width', '16');
    svg.setAttribute('height', '16');
    svg.setAttribute('aria-hidden', 'true');
    cells.forEach(function (cell) {
      var rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      rect.setAttribute('x', String(cell[0]));
      rect.setAttribute('y', String(cell[1]));
      rect.setAttribute('width', String(cell[2]));
      rect.setAttribute('height', String(cell[3]));
      rect.setAttribute('fill', cell[4]);
      svg.appendChild(rect);
    });
    return svg;
  }
  function audioMuted() {
    var saved = readJson(AUDIO_KEY);
    return !!(saved && saved.muted);
  }
  function setMuted(muted) {
    try { localStorage.setItem(AUDIO_KEY, JSON.stringify({ muted: !!muted })); } catch (e) { /* private mode */ }
    document.documentElement.setAttribute('data-muted', muted ? '1' : '0');
    document.dispatchEvent(new CustomEvent('mondo-audio', { detail: { muted: !!muted } }));
  }
  function readFx() {
    var saved = readJson(FX_KEY) || {};
    return { scan: saved.scan ? 1 : 0, stars: saved.stars ? 1 : 0 };
  }
  function applyFx(fx) {
    document.documentElement.setAttribute('data-scan', fx.scan ? '1' : '0');
    document.documentElement.setAttribute('data-stars', fx.stars ? '1' : '0');
  }
  function writeFx(fx) {
    try { localStorage.setItem(FX_KEY, JSON.stringify({ scan: fx.scan ? 1 : 0, stars: fx.stars ? 1 : 0 })); } catch (e) { /* private mode */ }
    applyFx(fx);
    document.dispatchEvent(new CustomEvent('mondo-fx', { detail: fx }));
  }
  window.MONDO_AUDIO = { muted: function () { return document.documentElement.getAttribute('data-muted') === '1'; }, setMuted: setMuted };
  window.MONDO_FX = {
    get: readFx,
    set: function (patch) {
      var fx = readFx();
      if (patch && patch.scan != null) fx.scan = patch.scan ? 1 : 0;
      if (patch && patch.stars != null) fx.stars = patch.stars ? 1 : 0;
      writeFx(fx);
    }
  };
  function isCurrent(href) {
    var path = location.pathname || '/';
    if (path.length > 1 && path.slice(-11) === '/index.html') path = path.slice(0, -10);
    if (href === '/') return path === '/';
    var base = String(href || '/').split('#')[0];
    if (base.charAt(base.length - 1) !== '/') base += '/';
    return path === base || path.indexOf(base) === 0;
  }
  function menuLink(item) {
    var link = document.createElement('a');
    link.className = 'studio-app';
    link.href = item.href;
    link.removeAttribute('role');
    var modern = document.createElement('span');
    modern.className = 'app-modern';
    modern.appendChild(appTile(item.icon));
    link.appendChild(modern);
    var classic = document.createElement('span');
    classic.className = 'app-pixel';
    classic.appendChild(pixelIcon(item.icon));
    link.appendChild(classic);
    var label = document.createElement('span');
    label.className = 'app-label';
    label.textContent = item.short || item.title;
    if (item.short && item.short !== item.title) link.setAttribute('aria-label', item.title);
    link.appendChild(label);
    if (isCurrent(item.href)) link.setAttribute('aria-current', 'page');
    return link;
  }
  function navGroups() {
    var order = [];
    var map = {};
    NAV.forEach(function (item) {
      if (!map[item.group]) {
        map[item.group] = [];
        order.push(item.group);
      }
      map[item.group].push(item);
    });
    return order.map(function (name) { return [name, map[name]]; });
  }
  function armStars() {
    if (document.getElementById('starTrail')) return;
    var box = document.createElement('div');
    box.id = 'starTrail';
    box.setAttribute('aria-hidden', 'true');
    document.body.appendChild(box);
    var last = 0;
    var nodes = [];
    document.addEventListener('pointermove', function (event) {
      if (document.documentElement.getAttribute('data-stars') !== '1') return;
      if (document.documentElement.getAttribute('data-shell-paused') === '1') return;
      var now = Date.now();
      if (now - last < 40) return;
      last = now;
      var star = document.createElement('span');
      star.className = 'star-bit';
      star.textContent = '★';
      star.style.left = Math.round(event.clientX - 6) + 'px';
      star.style.top = Math.round(event.clientY - 8) + 'px';
      box.appendChild(star);
      nodes.push(star);
      while (nodes.length > 12) {
        var old = nodes.shift();
        if (old.parentNode) old.parentNode.removeChild(old);
      }
      setTimeout(function () {
        if (star.parentNode) star.parentNode.removeChild(star);
        var index = nodes.indexOf(star);
        if (index >= 0) nodes.splice(index, 1);
      }, 560);
    }, { passive: true });
  }
  function paintClock(node) {
    if (!node || document.hidden) return;
    var now = new Date();
    var hours = now.getHours();
    var minutes = now.getMinutes();
    var suffix = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12 || 12;
    node.textContent = hours + ':' + (minutes < 10 ? '0' : '') + minutes + ' ' + suffix;
    node.dateTime = now.toISOString();
  }

  function tagSection() {
    var path = location.pathname;
    var section = 'studio-portal';
    if (path.indexOf('/recipes') === 0 || path.indexOf('/daily-recipe') === 0 || path.indexOf('/grocery') === 0 || path.indexOf('/planner') === 0) section = 'studio-kitchen';
    else if (path.indexOf('/cruises') === 0 || path.indexOf('/weather') === 0 || path.indexOf('/launches') === 0) section = 'studio-telemetry';
    else if (path.indexOf('/stocks') === 0) section = 'studio-finance';
    else if (path.indexOf('/search') === 0 || path.indexOf('/wiki') === 0) section = 'studio-editorial';
    else if (path.indexOf('/forum') === 0 || path.indexOf('/chat') === 0 || path.indexOf('/market') === 0 || path.indexOf('/board') === 0) section = 'studio-community';
    else if (path.indexOf('/arcade') === 0 || path.indexOf('/pet') === 0 || path.indexOf('/mmo') === 0 || path.indexOf('/fps') === 0 || path.indexOf('/wordle') === 0 || path.indexOf('/crossword') === 0 || path.indexOf('/connections') === 0 || path.indexOf('/8ball') === 0 || path.indexOf('/escape') === 0 || path.indexOf('/cinderwell') === 0 || path.indexOf('/saltflare') === 0 || path.indexOf('/needlewake') === 0 || path.indexOf('/phosphor') === 0 || path.indexOf('/nightford') === 0) section = 'studio-game';
    document.body.classList.add(section);
  }
  function linkPrivacy() {
    var year = document.getElementById('yr');
    if (year && !year.textContent) year.textContent = String(new Date().getFullYear());
    var foot = document.querySelector('footer.site-footer .wrap');
    if (!foot) {
      var footer = document.createElement('footer');
      footer.className = 'site-footer';
      foot = document.createElement('div');
      foot.className = 'wrap';
      footer.appendChild(foot);
      document.body.appendChild(footer);
    }
    if (document.body.classList.contains('home-page') && !foot.querySelector('.studio-about')) {
      var about = document.createElement('p');
      about.className = 'studio-about';
      about.textContent = 'Mondosupreme is a personal phone home screen for recipes, weather, and small games.';
      foot.insertBefore(about, foot.firstChild);
    }
    foot.querySelectorAll('a').forEach(function (anchor) {
      var href = (anchor.getAttribute('href') || '').split('?')[0].split('#')[0];
      if (href.charAt(href.length - 1) !== '/') href += '/';
      if (href === '/privacy/') return;
      var prev = anchor.previousSibling;
      if (prev && prev.nodeType === 3) prev.textContent = prev.textContent.replace(/\s*·\s*$/, '');
      anchor.remove();
    });
    if (foot.querySelector('a[href="/privacy/"]')) return;
    var link = document.createElement('a');
    link.href = '/privacy/';
    link.textContent = 'Privacy';
    var copy = foot.querySelector('.studio-footer') || foot.querySelector('p:not(.home-visits):not(.studio-about)');
    var host = copy || foot;
    if ((host.textContent || '').trim()) host.appendChild(document.createTextNode(' · '));
    host.appendChild(link);
  }
  function linkStocks() {
    var path = location.pathname || '/';
    if (path.length > 1 && path.slice(-11) === '/index.html') path = path.slice(0, -10);
    if (path.charAt(path.length - 1) !== '/') path += '/';
    if (path.indexOf('/stocks/') !== 0) return;
    if (document.querySelector('nav.stocks-tabs')) return;
    var tabs = [
      ['Scanner', '/stocks/'],
      ['Paper book', '/stocks/paper/'],
      ['Challenge', '/stocks/challenge/'],
      ['Crypto', '/stocks/crypto/'],
      ['Day trade', '/stocks/day-trade/']
    ];
    var nav = document.createElement('nav');
    nav.className = 'stocks-tabs';
    nav.setAttribute('aria-label', 'Stocks');
    tabs.forEach(function (pair) {
      var a = document.createElement('a');
      a.className = 'stocks-tab';
      a.href = pair[1];
      a.textContent = pair[0];
      if (path === pair[1]) a.setAttribute('aria-current', 'page');
      nav.appendChild(a);
    });
    var main = document.querySelector('main');
    if (main) main.insertBefore(nav, main.firstChild);
    else document.body.insertBefore(nav, document.body.firstChild);
    var current = nav.querySelector('[aria-current="page"]');
    if (current) nav.scrollLeft = Math.max(0, current.offsetLeft - nav.offsetLeft - 8);
  }
  var PAGE_STEPS = [80, 90, 100, 110, 125];
  var PAGE_KEY = 'mondosupreme.pageScale.v1';
  function pagePercent() {
    var saved = document.documentElement.getAttribute('data-page-scale');
    var n = parseInt(saved, 10);
    return PAGE_STEPS.indexOf(n) >= 0 ? n : 100;
  }
  function paintPageScale(announce) {
    var percent = pagePercent();
    document.querySelectorAll('.page-scale').forEach(function (group) {
      group.querySelectorAll('.page-scale-step').forEach(function (btn) {
        var on = parseInt(btn.getAttribute('data-scale'), 10) === percent;
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.tabIndex = on ? 0 : -1;
      });
      var num = group.querySelector('.page-scale-num');
      if (num) num.textContent = percent + '%';
      var value = group.querySelector('.page-scale-value');
      if (value && announce) value.setAttribute('aria-live', 'polite');
      var down = group.querySelector('.page-scale-down');
      var up = group.querySelector('.page-scale-up');
      if (down) down.disabled = percent <= PAGE_STEPS[0];
      if (up) up.disabled = percent >= PAGE_STEPS[PAGE_STEPS.length - 1];
      var status = group.querySelector('.page-scale-status');
      if (status) status.textContent = announce ? 'Page size ' + percent + '%.' : '';
    });
  }
  function applyPageScale(percent, announce) {
    if (PAGE_STEPS.indexOf(percent) < 0) percent = 100;
    document.documentElement.style.setProperty('--page-scale', String(percent / 100));
    document.documentElement.setAttribute('data-page-scale', String(percent));
    try { localStorage.setItem(PAGE_KEY, String(percent)); } catch (e) {}
    paintPageScale(announce);
    window.dispatchEvent(new Event('resize'));
  }
  function stepPageScale(dir) {
    var percent = pagePercent();
    var index = PAGE_STEPS.indexOf(percent);
    var next = PAGE_STEPS[Math.max(0, Math.min(PAGE_STEPS.length - 1, index + dir))];
    if (next !== percent) applyPageScale(next, true);
  }
  function buildPageScale() {
    var group = document.createElement('div');
    group.className = 'page-scale';
    var head = document.createElement('div');
    head.className = 'page-scale-head';
    var label = document.createElement('span');
    label.className = 'page-scale-label';
    label.id = 'pageSizeLabel';
    label.textContent = 'Page size';
    var reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'page-scale-reset';
    reset.textContent = 'Reset';
    reset.setAttribute('aria-label', 'Reset page size to 100%');
    reset.addEventListener('click', function () { applyPageScale(100, true); });
    head.appendChild(label);
    head.appendChild(reset);
    group.appendChild(head);
    var steps = document.createElement('div');
    steps.className = 'page-scale-steps';
    steps.setAttribute('role', 'group');
    steps.setAttribute('aria-labelledby', 'pageSizeLabel');
    PAGE_STEPS.forEach(function (percent) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'page-scale-step';
      btn.setAttribute('aria-pressed', 'false');
      btn.setAttribute('data-scale', String(percent));
      btn.textContent = percent + '%';
      btn.addEventListener('click', function () { applyPageScale(percent, true); });
      steps.appendChild(btn);
    });
    steps.addEventListener('keydown', function (event) {
      var move = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
      var index = PAGE_STEPS.indexOf(pagePercent());
      if (event.key === 'Home') index = 0;
      else if (event.key === 'End') index = PAGE_STEPS.length - 1;
      else if (move[event.key]) index = (index + move[event.key] + PAGE_STEPS.length) % PAGE_STEPS.length;
      else return;
      event.preventDefault();
      applyPageScale(PAGE_STEPS[index], true);
      var chosen = steps.querySelector('[data-scale="' + PAGE_STEPS[index] + '"]');
      if (chosen) chosen.focus();
    });
    group.appendChild(steps);
    var status = document.createElement('span');
    status.className = 'page-scale-status visually-hidden';
    status.setAttribute('aria-live', 'polite');
    group.appendChild(status);
    return group;
  }
  function buildPageScaleNav() {
    var group = document.createElement('div');
    group.className = 'page-scale page-scale--nav';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', 'Page size');
    var down = document.createElement('button');
    down.type = 'button';
    down.className = 'page-scale-down';
    down.textContent = '\u2212';
    down.setAttribute('aria-label', 'Smaller page size');
    down.addEventListener('click', function () { stepPageScale(-1); });
    var value = document.createElement('span');
    value.className = 'page-scale-value';
    var hidden = document.createElement('span');
    hidden.className = 'visually-hidden';
    hidden.textContent = 'Page size ';
    var num = document.createElement('span');
    num.className = 'page-scale-num';
    value.appendChild(hidden);
    value.appendChild(num);
    var up = document.createElement('button');
    up.type = 'button';
    up.className = 'page-scale-up';
    up.textContent = '+';
    up.setAttribute('aria-label', 'Larger page size');
    up.addEventListener('click', function () { stepPageScale(1); });
    var reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'page-scale-reset';
    reset.textContent = 'Reset';
    reset.setAttribute('aria-label', 'Reset page size to 100%');
    reset.addEventListener('click', function () { applyPageScale(100, true); });
    group.appendChild(down);
    group.appendChild(value);
    group.appendChild(up);
    group.appendChild(reset);
    return group;
  }
  function boot() {
    writeFx({ scan: 0, stars: 0 });
    document.documentElement.setAttribute('data-muted', audioMuted() ? '1' : '0');
    tagSection();
    if (document.querySelector('.studio-nav')) return;
    window.__mondoPageAuth = appsReady();
    loadRemoteCache();

    var taskbar = document.createElement('header');
    taskbar.className = 'studio-nav';
    taskbar.id = 'win98Taskbar';
    var brand = document.createElement('a');
    brand.className = 'studio-brand';
    brand.href = '/';
    brand.innerHTML = '<span class="studio-mark" aria-hidden="true">M</span><span class="studio-word">Mondosupreme</span>';
    var links = document.createElement('nav');
    links.className = 'studio-links';
    links.setAttribute('aria-label', 'Primary');
    links.setAttribute('data-shared-nav', 'links');
    [
      ['Home', '/'],
      ['Recipes', '/recipes/'],
      ['Stocks', '/stocks/'],
      ['Weather', '/weather/'],
      ['Search', '/search/']
    ].forEach(function (pair) {
      var a = document.createElement('a');
      a.href = pair[1];
      a.textContent = pair[0];
      if (isCurrent(pair[1])) a.setAttribute('aria-current', 'page');
      links.appendChild(a);
    });
    var start = document.createElement('button');
    start.type = 'button';
    start.className = 'studio-apps';
    start.id = 'shellStart';
    start.setAttribute('aria-haspopup', 'true');
    start.setAttribute('aria-expanded', 'false');
    start.setAttribute('aria-controls', 'shellMenu');
    start.innerHTML = lineSvg('apps', 'nav-ico') + '<span class="nav-label">All Apps</span><kbd>⌘K</kbd>';
    var menu = document.createElement('nav');
    menu.className = 'studio-drawer';
    menu.id = 'shellMenu';
    menu.setAttribute('aria-label', 'All apps');
    menu.setAttribute('data-shared-nav', 'menu');
    var popoverOk = typeof menu.showPopover === 'function';
    if (popoverOk) {
      menu.setAttribute('popover', 'auto');
      start.setAttribute('popovertarget', 'shellMenu');
    } else menu.hidden = true;
    navGroups().forEach(function (group) {
      var block = document.createElement('section');
      block.className = 'studio-group';
      var heading = document.createElement('h2');
      heading.id = 'nav-group-' + group[0].toLowerCase();
      heading.textContent = group[0];
      block.appendChild(heading);
      var list = document.createElement('ul');
      list.className = 'studio-navlist';
      list.setAttribute('aria-labelledby', heading.id);
      group[1].forEach(function (item) {
        var li = document.createElement('li');
        li.appendChild(menuLink(item));
        list.appendChild(li);
      });
      block.appendChild(list);
      menu.appendChild(block);
    });
    var actions = document.createElement('div');
    actions.className = 'studio-actions shell-bar';
    var findBtn = document.createElement('button');
    findBtn.type = 'button';
    findBtn.className = 'studio-ghost';
    findBtn.id = 'shellFindBtn';
    findBtn.setAttribute('aria-label', 'Find');
    findBtn.innerHTML = lineSvg('search', 'nav-ico') + '<span class="nav-label">Find</span>';
    var ownerBtn = document.createElement('button');
    ownerBtn.type = 'button';
    ownerBtn.className = 'studio-account';
    ownerBtn.id = 'shellOwner';
    var cachedName = document.documentElement.getAttribute('data-auth-name') || '';
    if (!/^[A-Za-z][A-Za-z0-9_]{1,19}$/.test(cachedName)) cachedName = '';
    var initialLabel = cachedName || 'Sign In';
    var initialLetter = (initialLabel.replace(/[^A-Za-z0-9]/g, '').charAt(0) || 'S').toUpperCase();
    ownerBtn.innerHTML = '<span class="nav-avatar" aria-hidden="true">' + initialLetter + '</span><span class="nav-label">' + initialLabel + '</span>';
    var muteBtn = document.createElement('button');
    muteBtn.type = 'button';
    muteBtn.className = 'studio-ghost';
    muteBtn.id = 'shellMute';
    function paintMute() {
      var muted = audioMuted();
      muteBtn.textContent = muted ? 'MIDI Off' : 'Sound';
      muteBtn.setAttribute('aria-pressed', muted ? 'true' : 'false');
      muteBtn.setAttribute('aria-label', muted ? 'Sound is muted' : 'Mute sound and MIDI');
    }
    paintMute();
    muteBtn.addEventListener('click', function () {
      setMuted(!audioMuted());
      paintMute();
    });
    var clock = document.createElement('time');
    clock.className = 'studio-clock';
    clock.id = 'shellClock';
    paintClock(clock);
    actions.appendChild(buildPageScaleNav());
    actions.appendChild(findBtn);
    actions.appendChild(muteBtn);
    actions.appendChild(ownerBtn);
    var drawerOwner = ownerBtn.cloneNode(true);
    drawerOwner.id = 'shellOwnerDrawer';
    drawerOwner.classList.add('studio-drawer-account');
    taskbar.appendChild(brand);
    taskbar.appendChild(links);
    taskbar.appendChild(start);
    taskbar.appendChild(actions);
    taskbar.appendChild(clock);
    document.body.appendChild(taskbar);
    document.body.appendChild(menu);
    menu.appendChild(drawerOwner);
    drawerOwner.addEventListener('click', function () {
      setMenu(false);
      ownerBtn.click();
    });
    var dockNames = { Home: 'home', Recipes: 'pot', Stocks: 'chart', Weather: 'radar', Search: 'search' };
    var dock = document.createElement('nav');
    dock.className = 'studio-dock';
    dock.setAttribute('aria-label', 'Shortcuts');
    [
      ['Home', '/', 'Home'],
      ['Recipes', '/recipes/', 'Recipes'],
      ['Stocks', '/stocks/', 'Stocks'],
      ['Weather', '/weather/', 'Weather'],
      ['Search', '/search/', 'Search']
    ].forEach(function (pair) {
      var a = document.createElement('a');
      a.href = pair[1];
      a.appendChild(glyphPair(dockNames[pair[2]] || 'note'));
      var label = document.createElement('span');
      label.textContent = pair[0];
      a.appendChild(label);
      a.setAttribute('aria-label', pair[2]);
      if (pair[1] === '/' ? location.pathname === '/' : location.pathname.indexOf(pair[1]) === 0) a.setAttribute('aria-current', 'page');
      dock.appendChild(a);
    });
    var more = document.createElement('button');
    more.type = 'button';
    more.appendChild(glyphPair('apps'));
    var moreLabel = document.createElement('span');
    moreLabel.textContent = 'More';
    more.appendChild(moreLabel);
    more.setAttribute('aria-label', 'More apps');
    more.setAttribute('aria-controls', 'shellMenu');
    more.setAttribute('aria-haspopup', 'true');
    more.setAttribute('aria-expanded', 'false');
    if (popoverOk) more.setAttribute('popovertarget', 'shellMenu');
    else more.addEventListener('click', function (event) {
      event.stopPropagation();
      setMenu(!menuOpen());
    });
    dock.appendChild(more);
    document.body.appendChild(dock);
    var pageScale = buildPageScale();
    menu.appendChild(pageScale);
    paintPageScale(false);
    var tray = menu;
    function parkTheme() {
      var theme = document.querySelector('.theme-switch');
      if (theme && menu.firstChild !== theme) menu.insertBefore(theme, menu.firstChild);
      var scale = menu.querySelector('.page-scale');
      var after = theme && theme.parentNode === menu ? theme.nextSibling : menu.firstChild;
      if (scale && scale !== after) menu.insertBefore(scale, after);
    }
    parkTheme();
    setTimeout(parkTheme, 0);
    function paintThemeColor() {
      var theme = document.documentElement.getAttribute('data-theme') || 'light';
      if (window.MONDO_SET_THEME_COLOR) {
        window.MONDO_SET_THEME_COLOR(theme);
        return;
      }
      var colors = window.MONDO_THEME_COLORS || { light: '#ffffff', dark: '#09090b', harbor: '#14262b', warm: '#fffaf3', retro: '#c0c0c0' };
      var color = colors[theme] || colors.light;
      var nodes = document.querySelectorAll('meta[name="theme-color"]');
      var plain = null;
      var i;
      for (i = 0; i < nodes.length; i++) {
        nodes[i].setAttribute('content', color);
        if (!nodes[i].getAttribute('media')) plain = nodes[i];
      }
      if (!plain && document.head) {
        plain = document.createElement('meta');
        plain.setAttribute('name', 'theme-color');
        document.head.appendChild(plain);
      }
      if (plain) plain.setAttribute('content', color);
    }
    paintThemeColor();
    var clockQuery = window.matchMedia('(min-width:901px)');
    var clockTimer = 0;
    function syncClock() {
      if (clockQuery.matches && !document.hidden) {
        paintClock(clock);
        if (!clockTimer) clockTimer = setInterval(function () { paintClock(clock); }, 1000);
      } else if (clockTimer) {
        clearInterval(clockTimer);
        clockTimer = 0;
      }
    }
    syncClock();
    if (clockQuery.addEventListener) clockQuery.addEventListener('change', syncClock);
    else if (clockQuery.addListener) clockQuery.addListener(syncClock);

    function menuOpen() {
      return popoverOk ? menu.matches(':popover-open') : !menu.hidden;
    }
    function setMenu(open) {
      if (popoverOk) {
        if (open && !menuOpen()) menu.showPopover();
        if (!open && menuOpen()) menu.hidePopover();
      } else {
        menu.hidden = !open;
        start.setAttribute('aria-expanded', open ? 'true' : 'false');
        more.setAttribute('aria-expanded', open ? 'true' : 'false');
      }
    }
    if (popoverOk) {
      menu.addEventListener('toggle', function (event) {
        var expanded = event.newState === 'open' ? 'true' : 'false';
        start.setAttribute('aria-expanded', expanded);
        more.setAttribute('aria-expanded', expanded);
      });
    } else {
      start.addEventListener('click', function (event) {
        event.stopPropagation();
        setMenu(menu.hidden);
      });
      document.addEventListener('click', function (event) {
        if (!menu.hidden && !menu.contains(event.target) && event.target !== start && event.target !== more) setMenu(false);
      });
    }
    menu.addEventListener('click', function (event) {
      if (event.target.closest('a')) setMenu(false);
    });
    document.addEventListener('keydown', function (event) {
      if ((event.metaKey || event.ctrlKey) && (event.key === 'k' || event.key === 'K')) {
        event.preventDefault();
        setMenu(!menuOpen());
      }
      if (event.key === 'Escape' && !popoverOk) setMenu(false);
    });

    var find = buildFind();
    var ownerDialog = null;
    findBtn.addEventListener('click', function () {
      setMenu(false);
      paintResults(find.results, '');
      if (typeof find.dlg.showModal === 'function') find.dlg.showModal();
      find.input.focus();
      if (Date.now() - remoteAt < FIND_TTL) return;
      loading = true;
      paintResults(find.results, find.input.value.trim());
      pullRemote().then(function () {
        loading = false;
        if (find.dlg.open) paintResults(find.results, find.input.value.trim());
      });
    });

    function paintAccount(btn, label) {
      if (!btn) return;
      var face = btn.querySelector('.nav-label');
      var chip = btn.querySelector('.nav-avatar');
      if (face) {
        face.textContent = label;
        if (chip) {
          var letter = String(label || '').replace(/[^A-Za-z0-9]/g, '').charAt(0);
          chip.textContent = (letter || 'S').toUpperCase();
        }
      } else btn.textContent = label;
      btn.removeAttribute('aria-label');
    }
    function paintOwner() {
      if (window.MONDO_MEMBER && typeof window.MONDO_MEMBER.ready === 'function' && !window.MONDO_MEMBER.ready()) {
        var pendingName = document.documentElement.getAttribute('data-auth-name') || '';
        if (/^[A-Za-z][A-Za-z0-9_]{1,19}$/.test(pendingName)) paintAccount(ownerBtn, pendingName);
        return;
      }
      var on = isOwnerUser();
      var label = window.MONDO_MEMBER ? window.MONDO_MEMBER.buttonLabel() : (on ? 'Webmaster' : 'Sign In');
      paintAccount(ownerBtn, label);
      paintAccount(drawerOwner, label);
      ownerBtn.classList.toggle('is-owner', on);
      drawerOwner.classList.toggle('is-owner', on);
      ownerBtn.setAttribute('aria-pressed', window.MONDO_MEMBER && window.MONDO_MEMBER.isMember() ? 'true' : (on ? 'true' : 'false'));
    }
    document.addEventListener('mondo-owner', paintOwner);
    document.addEventListener('mondo-member', paintOwner);
    linkPrivacy();
    linkStocks();
    function attachChip() {
      if (!appsReady() || attachChip.done) return;
      attachChip.done = true;
      firebase.auth().onAuthStateChanged(paintOwner);
    }
    attachChip();
    document.addEventListener('mondo-firebase', attachChip);
    document.addEventListener('DOMContentLoaded', function () {
      attachChip();
      setTimeout(attachChip, 0);
    });
    setTimeout(attachChip, 0);
    setTimeout(attachChip, 400);

    ownerBtn.addEventListener('click', function () {
      if (window.MONDO_MEMBER) return;
      setMenu(false);
      var pageBtn = document.getElementById('ownerBtn') || document.getElementById('owner');
      if (pageBtn) { pageBtn.click(); return; }
      function openOwner() {
        if (!bootFirebase()) return;
        attachChip();
        if (isOwnerUser()) {
          firebase.auth().signOut().catch(function () {});
          return;
        }
        if (!ownerDialog) ownerDialog = buildOwnerDialog();
        if (typeof ownerDialog.showModal === 'function' && !ownerDialog.open) ownerDialog.showModal();
      }
      if (!bootFirebase() && typeof window.mondoLoadFirebase === 'function') {
        window.mondoLoadFirebase().then(openOwner);
        return;
      }
      openOwner();
    });

    armDialogs(document);
    bindClosedBy(document);
    var current = links.querySelector('[aria-current="page"]');
    if (current && current.scrollIntoView) current.scrollIntoView({ inline: 'center', block: 'nearest' });

    document.addEventListener('visibilitychange', function () {
      document.documentElement.setAttribute('data-shell-paused', document.hidden ? '1' : '0');
      if (!document.hidden) document.documentElement.removeAttribute('data-shell-paused');
    });
    logVisit();
  }

  function isBot() {
    var ua = navigator.userAgent || '';
    if (!ua || ua.length < 20) return true;
    if (navigator.webdriver) return true;
    return /bot|spider|crawl|slurp|headless|phantom|wget|curl|bytespider|gptbot|bingpreview/i.test(ua);
  }
  function clientFamily() {
    var ua = navigator.userAgent || '';
    var os = 'Unknown';
    if (/iPhone|iPad|iPod/.test(ua)) os = 'iOS';
    else if (/Android/.test(ua)) os = 'Android';
    else if (/Windows/.test(ua)) os = 'Windows';
    else if (/Mac OS X/.test(ua)) os = 'macOS';
    else if (/CrOS/.test(ua)) os = 'ChromeOS';
    else if (/Linux/.test(ua)) os = 'Linux';
    var browser = 'Browser';
    if (/FxiOS|Firefox\//.test(ua)) browser = 'Firefox';
    else if (/EdgiOS|Edg\//.test(ua)) browser = 'Edge';
    else if (/CriOS|Chrome\//.test(ua)) browser = 'Chrome';
    else if (/Safari\//.test(ua)) browser = 'Safari';
    return (browser + ' ' + os).replace(/[^A-Za-z0-9 .+-]/g, '').slice(0, 40);
  }
  function deviceType() {
    var ua = navigator.userAgent || '';
    var w = Math.min(screen.width || 0, screen.height || 0);
    if (/iPad|Tablet/i.test(ua)) return 'tablet';
    if (/Mobi|iPhone|Android/i.test(ua) || (w && w < 768)) return 'phone';
    return 'desktop';
  }
  function visitorId() {
    var key = 'mondosupreme.visitor.v1';
    try {
      var current = localStorage.getItem(key) || '';
      if (/^[a-f0-9]{16}$/.test(current)) return current;
      var bytes = new Uint8Array(16);
      if (window.crypto && crypto.getRandomValues) crypto.getRandomValues(bytes);
      else for (var i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
      var hex = '0123456789abcdef';
      var id = '';
      for (var j = 0; j < 16; j++) id += hex.charAt(bytes[j] & 15);
      localStorage.setItem(key, id);
      return id;
    } catch (e) { return ''; }
  }
  function referrerDomain() {
    try {
      if (!document.referrer) return '';
      var host = new URL(document.referrer).hostname.replace(/^www\./i, '').toLowerCase();
      if (!host || host === location.hostname) return '';
      return host.replace(/[^a-z0-9.-]/g, '').slice(0, 80);
    } catch (e) { return ''; }
  }
  function cleanPlace(city, region, country) {
    function bit(value) {
      return String(value || '').replace(/[^A-Za-z0-9 .'-]/g, '').replace(/\s+/g, ' ').trim().slice(0, 28);
    }
    return [bit(city), bit(region), bit(country)].filter(Boolean).join(', ').slice(0, 80);
  }
  function geoPlace() {
    var key = 'mondosupreme.geo.v1';
    try {
      var cached = sessionStorage.getItem(key);
      if (cached != null) return Promise.resolve(cached === '-' ? '' : cached);
    } catch (e) {}
    return fetch('https://ipapi.co/json/', { cache: 'no-store' }).then(function (response) {
      if (!response.ok) throw new Error('geo');
      return response.json();
    }).then(function (data) {
      var place = cleanPlace(data && data.city, data && data.region, data && (data.country_name || data.country));
      try { sessionStorage.setItem(key, place || '-'); } catch (e) {}
      return place;
    }, function () {
      try { sessionStorage.setItem(key, '-'); } catch (e) {}
      return '';
    });
  }
  function signedName() {
    try {
      if (!window.MONDO_MEMBER || !window.MONDO_MEMBER.isMember || !window.MONDO_MEMBER.isMember()) return '';
      var name = window.MONDO_MEMBER.handle() || '';
      return /^[A-Za-z][A-Za-z0-9_]{1,19}$/.test(name) ? name : '';
    } catch (e) { return ''; }
  }
  function writeVisit(place) {
    if (!bootFirebase() || !firebase.database) {
      if (typeof window.mondoLoadFirebase === 'function' && !writeVisit.waiting) {
        writeVisit.waiting = true;
        document.addEventListener('mondo-firebase', function () {
          writeVisit.waiting = false;
          writeVisit(place);
        }, { once: true });
      }
      return;
    }
    var id = visitorId();
    if (!id) return;
    var width = Math.max(0, Math.round(screen.width || 0));
    var height = Math.max(0, Math.round(screen.height || 0));
    var path = String(location.pathname || '/').split('?')[0].split('#')[0];
    if (!path || path.charAt(0) !== '/') path = '/' + path;
    var row = {
      t: Date.now(),
      path: path.slice(0, 120),
      visitor: id,
      device: deviceType(),
      ref: referrerDomain(),
      client: clientFamily(),
      screen: width + 'x' + height,
      lang: String(navigator.language || '').replace(/[^A-Za-z-]/g, '').slice(0, 16),
      place: place || ''
    };
    var name = signedName();
    if (name) row.name = name;
    firebase.database().ref('visits').push(row).catch(function () {});
  }
  function logVisit() {
    if (logVisit.sent) return;
    var path = location.pathname || '/';
    if (path.indexOf('/admin/') === 0 || isBot()) return;
    logVisit.sent = true;
    var wrote = false;
    function once() {
      if (wrote) return;
      wrote = true;
      clearTimeout(timer);
      document.removeEventListener('mondo-member', once);
      geoPlace().then(writeVisit);
    }
    var timer = setTimeout(once, 1200);
    document.addEventListener('mondo-member', once);
  }

  /* Mirror :user-invalid onto aria-invalid for AT that miss the CSS pseudo.
     Choice: remove aria-invalid only when this handler set it, or when the
     field changed and checkValidity() is true. A blur of an HTML-valid field
     leaves a members.js server-error aria-invalid in place. */
  (function () {
    var supported = false;
    try { supported = !!(window.CSS && CSS.supports && CSS.supports('selector(:user-invalid)')); } catch (e) {}
    if (!supported) return;
    var ours = typeof WeakSet === 'function' ? new WeakSet() : null;
    function syncInvalid(event) {
      var el = event.target;
      if (!el || !el.matches || !el.matches('input,select,textarea')) return;
      try {
        if (el.matches(':user-invalid')) { el.setAttribute('aria-invalid', 'true'); if (ours) ours.add(el); }
        else if (el.getAttribute('aria-invalid') === 'true' && ((ours && ours.has(el)) || ((event.type === 'input' || event.type === 'change') && el.checkValidity()))) {
          el.removeAttribute('aria-invalid'); if (ours) ours.delete(el);
        }
      } catch (err) {}
    }
    document.addEventListener('focusout', syncInvalid, true);
    document.addEventListener('input', syncInvalid, true);
    document.addEventListener('change', syncInvalid, true);
  })();
  if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js').catch(function () {});
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
  window.MONDO_GLYPH = {
    line: lineSvg,
    pixel: pixelIcon,
    accent: function (name) {
      var colors = ACCENT[name] || ACCENT.note;
      return [colors[0], colors[1]];
    }
  };
})();
