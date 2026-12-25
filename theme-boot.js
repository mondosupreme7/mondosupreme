(function () {
  if (window.top !== window.self) {
    try { window.top.location.replace(window.location.href); }
    catch (e1) {
      try { window.location.replace('about:blank'); } catch (e2) {}
    }
  }
  var KEY = 'mondosupreme.theme.v2';
  var named = { light: 1, dark: 1, harbor: 1, warm: 1, retro: 1 };
  var mode = 'system';
  try {
    var saved = localStorage.getItem(KEY);
    if (saved === 'system' || named[saved]) mode = saved;
  } catch (e) {}
  var dark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  var theme = mode === 'system' ? (dark ? 'dark' : 'light') : mode;
  var colors = { light: '#f4f3ef', dark: '#09090b', harbor: '#0c1a1d', warm: '#f6f1e7', retro: '#008080' };
  function setThemeColor(nextTheme) {
    var color = colors[nextTheme] || colors.light;
    var head = document.head || document.getElementsByTagName('head')[0];
    if (!head) return color;
    var nodes = document.querySelectorAll('meta[name="theme-color"]');
    var plain = null;
    var i;
    for (i = 0; i < nodes.length; i++) {
      nodes[i].setAttribute('content', color);
      if (!nodes[i].getAttribute('media')) plain = nodes[i];
    }
    if (!plain) {
      plain = document.createElement('meta');
      plain.setAttribute('name', 'theme-color');
      head.appendChild(plain);
    }
    plain.setAttribute('content', color);
    return color;
  }
  document.documentElement.setAttribute('data-theme', theme);
  document.documentElement.setAttribute('data-theme-mode', mode);
  document.documentElement.style.colorScheme = (theme === 'dark' || theme === 'harbor') ? 'dark' : 'light';
  window.MONDO_THEME_COLORS = colors;
  window.MONDO_SET_THEME_COLOR = setThemeColor;
  setThemeColor(theme);
  var scaleKey = 'mondosupreme.pageScale.v1';
  var scaleOk = { '80': 0.8, '90': 0.9, '100': 1, '110': 1.1, '125': 1.25 };
  var scaleId = '100';
  try {
    var savedScale = localStorage.getItem(scaleKey);
    if (scaleOk[savedScale]) scaleId = savedScale;
  } catch (eScale) {}
  document.documentElement.style.setProperty('--page-scale', String(scaleOk[scaleId]));
  document.documentElement.setAttribute('data-page-scale', scaleId);
  window.MONDO_PAGE = {
    factor: function () {
      var n = parseFloat(document.documentElement.style.getPropertyValue('--page-scale'));
      return n > 0 ? n : 1;
    },
    cssPx: function (visual) {
      var n = Number(visual);
      if (!isFinite(n)) return 0;
      return Math.round(n / window.MONDO_PAGE.factor());
    }
  };
})();
