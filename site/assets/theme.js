/* avd-ops theme and drawer v3.1.3 (https://avd-ops.dev/, avd-ops/avd-ops site/assets/theme.js). MIT.
   Provided "as is", without warranty of any kind; not affiliated with the author's employer or Microsoft.
   Load it in <head> without defer: it applies a saved theme and adopter palette before the page paints, then wires
   the shell's theme button (.theme), gear customizer (.customize), and menu button (.menu).
   No libraries, no requests. Choices are stored in this browser only; if storage is blocked the page uses defaults. */
(function () {
  var root = document.documentElement;
  var KEY = 'avd-ops-theme';
  var DEV_KEY = 'avd-ops-devmode';
  var ADOPTER_KEY = 'avd-ops-adopter-theme';
  root.classList.add('js');
  try { if (localStorage.getItem('avd-ops-adopter-setup') !== null) localStorage.removeItem('avd-ops-adopter-setup'); } catch (e) { /* storage blocked */ }

  var PALETTES = {
    teal: {
      name: 'Teal',
      light: '--accent:#0b7a6e;--accent-hover:#075f56;--on-accent:#ffffff;--accent-soft:#e1f2ef;--accent-line:#a9dbd3;--focus:#0b7a6e;--brand:#1ca998;--shell:#ffffff;--shell-fg:#0f1c1e;--shell-muted:#4e5e62;--shell-line:#dae1e2;--shell-hover:#edf1f1;--shell-tag:#0b7a6e;',
      dark: '--accent:#3cc8b4;--accent-hover:#7fe0d2;--on-accent:#06110f;--accent-soft:#0f2e2b;--accent-line:#1f5a52;--focus:#7fe0d2;--brand:#1ca998;--shell:#070a0c;--shell-fg:#e8f1f0;--shell-muted:#93a6ad;--shell-line:#1a2328;--shell-hover:#12191d;--shell-tag:#1ca998;'
    },
    cobalt: {
      name: 'Cobalt',
      light: '--accent:#1d4ed8;--accent-hover:#163ca8;--on-accent:#ffffff;--accent-soft:#e4eafb;--accent-line:#b0c2f2;--focus:#1d4ed8;--brand:#2563eb;--shell:#ffffff;--shell-fg:#0f1c1e;--shell-muted:#4e5e62;--shell-line:#dae1e2;--shell-hover:#edf1f1;--shell-tag:#1d4ed8;',
      dark: '--accent:#60a5fa;--accent-hover:#98c4fc;--on-accent:#06110f;--accent-soft:#192a3d;--accent-line:#2b486a;--focus:#98c4fc;--brand:#3b82f6;--shell:#070b14;--shell-fg:#e8f1f0;--shell-muted:#9da6b0;--shell-line:#262b33;--shell-hover:#1a2029;--shell-tag:#60a5fa;'
    },
    slate: {
      name: 'Slate',
      light: '--accent:#334155;--accent-hover:#273242;--on-accent:#ffffff;--accent-soft:#e7e9eb;--accent-line:#b8bdc4;--focus:#334155;--brand:#475569;--shell:#ffffff;--shell-fg:#0f1c1e;--shell-muted:#4e5e62;--shell-line:#dae1e2;--shell-hover:#edf1f1;--shell-tag:#334155;',
      dark: '--accent:#cbd5e1;--accent-hover:#dde4ec;--on-accent:#06110f;--accent-soft:#2c333b;--accent-line:#535c66;--focus:#dde4ec;--brand:#94a3b8;--shell:#090d16;--shell-fg:#e8f1f0;--shell-muted:#9ea6ad;--shell-line:#282c34;--shell-hover:#1c2028;--shell-tag:#cbd5e1;'
    },
    forest: {
      name: 'Forest',
      light: '--accent:#166534;--accent-hover:#114e28;--on-accent:#ffffff;--accent-soft:#e3ede7;--accent-line:#adc9b8;--focus:#166534;--brand:#16a34a;--shell:#ffffff;--shell-fg:#0f1c1e;--shell-muted:#4e5e62;--shell-line:#dae1e2;--shell-hover:#edf1f1;--shell-tag:#166534;',
      dark: '--accent:#4ade80;--accent-hover:#89e9ac;--on-accent:#06110f;--accent-soft:#153425;--accent-line:#225d3f;--focus:#89e9ac;--brand:#22c55e;--shell:#060c08;--shell-fg:#e8f1f0;--shell-muted:#9ca6a1;--shell-line:#252b28;--shell-hover:#191f1c;--shell-tag:#4ade80;'
    },
    amber: {
      name: 'Amber',
      light: '--accent:#9a5b12;--accent-hover:#78470e;--on-accent:#ffffff;--accent-soft:#f3ebe2;--accent-line:#dcc6ac;--focus:#9a5b12;--brand:#d97706;--shell:#ffffff;--shell-fg:#0f1c1e;--shell-muted:#4e5e62;--shell-line:#dae1e2;--shell-hover:#edf1f1;--shell-tag:#9a5b12;',
      dark: '--accent:#f59e0b;--accent-hover:#f9c060;--on-accent:#06110f;--accent-soft:#342910;--accent-line:#634510;--focus:#f9c060;--brand:#f59e0b;--shell:#0b0905;--shell-fg:#e8f1f0;--shell-muted:#a1a09b;--shell-line:#2b2a26;--shell-hover:#1e1d19;--shell-tag:#f59e0b;'
    }
  };

  var FONTS = {
    'grotesk-inter': {
      name: 'Grotesk + Inter',
      css: '--display:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;--body:"Inter","Segoe UI",system-ui,-apple-system,sans-serif;--mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--wordmark:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;'
    },
    'grotesk-plex': {
      name: 'Grotesk + Mono',
      css: '--display:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;--body:"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--wordmark:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;'
    },
    'system-sans': {
      name: 'System Sans',
      css: '--display:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--body:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--mono:ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--wordmark:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;'
    },
    'editorial-serif': {
      name: 'Editorial Serif',
      css: '--display:"Source Serif 4",Georgia,"Times New Roman",serif;--body:"Source Serif 4",Georgia,"Times New Roman",serif;--mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--wordmark:"Source Serif 4",Georgia,"Times New Roman",serif;'
    },
    'grotesk-sans': {
      name: 'Grotesk + Sans',
      css: '--display:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;--body:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--mono:"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace;--wordmark:"Schibsted Grotesk","Segoe UI",system-ui,sans-serif;'
    }
  };

  function normHex(hex) {
    if (typeof hex !== 'string') return null;
    var m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim());
    if (!m) return null;
    var raw = m[1].length === 3 ? m[1].replace(/./g, '$&$&') : m[1];
    return '#' + raw.toLowerCase();
  }

  function hexRgb(hex) {
    var n = normHex(hex);
    if (!n) return null;
    return [parseInt(n.slice(1, 3), 16), parseInt(n.slice(3, 5), 16), parseInt(n.slice(5, 7), 16)];
  }

  function mixHex(aHex, bHex, wA) {
    var a = hexRgb(aHex);
    var b = hexRgb(bHex);
    if (!a || !b) return null;
    var w = Math.max(0, Math.min(1, wA));
    var ch = [0, 1, 2].map(function (i) {
      var v = Math.max(0, Math.min(255, Math.round(a[i] * w + b[i] * (1 - w))));
      return v.toString(16).padStart(2, '0');
    });
    return '#' + ch.join('');
  }

  function luminance(hex) {
    var rgb = hexRgb(hex);
    if (!rgb) return null;
    var lin = rgb.map(function (c) {
      var v = c / 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  }

  function pickOn(bg, light, dark) {
    var lBg = luminance(bg);
    var lL = luminance(light);
    var lD = luminance(dark);
    if (lBg === null || lL === null || lD === null) return light;
    var rL = (Math.max(lBg, lL) + 0.05) / (Math.min(lBg, lL) + 0.05);
    var rD = (Math.max(lBg, lD) + 0.05) / (Math.min(lBg, lD) + 0.05);
    return rL >= rD ? light : dark;
  }

  function sanitizeAdopterConfig(cfg) {
    if (!cfg || typeof cfg !== 'object') return null;
    var out = {
      presetId: (cfg.presetId && PALETTES[cfg.presetId]) ? cfg.presetId : 'teal',
      fontId: (cfg.fontId && FONTS[cfg.fontId]) ? cfg.fontId : 'grotesk-inter'
    };
    ['lightAccent', 'darkAccent', 'brand', 'darkBrand', 'shell', 'darkShell'].forEach(function (k) {
      var v = normHex(cfg[k]);
      if (v) out[k] = v;
    });
    return out;
  }

  function hasCustomHex(cfg) {
    return Boolean(cfg && (cfg.lightAccent || cfg.darkAccent || cfg.brand || cfg.darkBrand || cfg.shell || cfg.darkShell));
  }

  function buildAccentVars(accent, isDarkMode) {
    var hover = isDarkMode ? mixHex(accent, '#ffffff', 0.65) : mixHex(accent, '#000000', 0.78);
    var on = pickOn(accent, '#ffffff', '#06110f');
    var soft = isDarkMode ? mixHex(accent, '#0a0f11', 0.18) : mixHex(accent, '#ffffff', 0.12);
    var line = isDarkMode ? mixHex(accent, '#0a0f11', 0.38) : mixHex(accent, '#ffffff', 0.35);
    var focus = isDarkMode ? hover : accent;
    return '--accent:' + accent + ';--accent-hover:' + hover + ';--on-accent:' + on + ';--accent-soft:' + soft + ';--accent-line:' + line + ';--focus:' + focus + ';';
  }

  function buildShellVars(shellBase, isDarkMode, accentFallback) {
    var sh = isDarkMode ? mixHex(shellBase, '#000000', 0.65) : shellBase;
    var fg = pickOn(sh, '#e8f1f0', '#0f1c1e');
    var muted = mixHex(fg, sh, 0.68);
    var line = mixHex(fg, sh, 0.14);
    var hover = mixHex(fg, sh, 0.08);
    return '--shell:' + sh + ';--shell-fg:' + fg + ';--shell-muted:' + muted + ';--shell-line:' + line + ';--shell-hover:' + hover + ';--shell-tag:' + accentFallback + ';';
  }

  var ADOPTER_PROPS = [
    '--accent', '--accent-hover', '--on-accent', '--accent-soft', '--accent-line', '--focus',
    '--brand', '--shell', '--shell-fg', '--shell-muted', '--shell-line', '--shell-hover', '--shell-tag',
    '--display', '--body', '--mono', '--wordmark'
  ];
  var activeLiveCfg = null;

  function isAdopterOrigin() {
    return typeof location !== 'undefined'
      && typeof location.hostname === 'string'
      && !/(^|\.)avd-ops\.dev$/i.test(location.hostname);
  }

  function clearAdopterProps() {
    if (!root || !root.style || typeof root.style.removeProperty !== 'function') return;
    for (var i = 0; i < ADOPTER_PROPS.length; i++) {
      root.style.removeProperty(ADOPTER_PROPS[i]);
    }
  }

  function applyCssVars(cssText) {
    if (!root || !root.style || typeof root.style.setProperty !== 'function') return;
    var parts = String(cssText || '').split(';');
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i];
      var idx = part.indexOf(':');
      if (idx > 0) {
        var prop = part.slice(0, idx).trim();
        var val = part.slice(idx + 1).trim();
        if (prop && val) root.style.setProperty(prop, val);
      }
    }
  }

  function readAdopter() {
    try {
      var raw = localStorage.getItem(ADOPTER_KEY);
      if (!raw) return null;
      return sanitizeAdopterConfig(JSON.parse(raw));
    } catch (e) { return null; }
  }

  function isDark() {
    var t = root.getAttribute('data-theme');
    if (t) return t === 'dark';
    try { return window.matchMedia('(prefers-color-scheme: dark)').matches; } catch (e) { return false; }
  }

  function applyAdopter(rawCfg) {
    var cfg = sanitizeAdopterConfig(rawCfg);
    if (!cfg || (cfg.presetId === 'teal' && cfg.fontId === 'grotesk-inter' && !hasCustomHex(cfg))) {
      clearAdopterProps();
      return;
    }
    var p = PALETTES[cfg.presetId] || PALETTES.teal;
    var f = FONTS[cfg.fontId] || FONTS['grotesk-inter'];
    var dark = isDark();
    var paletteCss = dark ? p.dark : p.light;
    if (hasCustomHex(cfg)) {
      var lAcc = cfg.lightAccent || '#0b7a6e';
      var dAcc = cfg.darkAccent || (cfg.lightAccent ? mixHex(lAcc, '#ffffff', 0.55) : '#3cc8b4');
      var lBrand = cfg.brand || '#1ca998';
      var dBrand = cfg.darkBrand || lBrand;
      var lShell = cfg.shell || '#ffffff';
      var dShell = cfg.darkShell || (cfg.shell ? mixHex(lShell, '#000000', 0.65) : '#070a0c');
      paletteCss = dark
        ? (buildAccentVars(dAcc, true) + '--brand:' + dBrand + ';' + buildShellVars(dShell, true, dAcc))
        : (buildAccentVars(lAcc, false) + '--brand:' + lBrand + ';' + buildShellVars(lShell, false, lAcc));
    }
    applyCssVars(paletteCss + f.css);
  }

  function syncActiveAdopter() {
    if (activeLiveCfg) applyAdopter(activeLiveCfg);
  }

  try { var saved = localStorage.getItem(KEY); if (saved === 'light' || saved === 'dark') root.setAttribute('data-theme', saved); } catch (e) { /* storage blocked */ }
  try { var savedDev = localStorage.getItem(DEV_KEY); if (savedDev === 'on' || savedDev === 'off') root.setAttribute('data-dev', savedDev); } catch (e) { /* storage blocked */ }
  if (isAdopterOrigin()) {
    activeLiveCfg = readAdopter();
    if (activeLiveCfg) applyAdopter(activeLiveCfg);
  }

  function isDev() {
    return root.getAttribute('data-dev') === 'on';
  }

  function applyDev(on) {
    root.setAttribute('data-dev', on ? 'on' : 'off');
    var shells = document.querySelectorAll('.shell');
    for (var i = 0; i < shells.length; i++) shells[i].classList.toggle('dev-on', on);
    var devs = document.querySelectorAll('.shell .dev');
    var msg = on ? 'Hide contract and decision IDs (dev mode on)' : 'Show contract and decision IDs (dev mode)';
    for (var j = 0; j < devs.length; j++) {
      devs[j].setAttribute('aria-pressed', on ? 'true' : 'false');
      devs[j].setAttribute('aria-label', msg);
      devs[j].setAttribute('title', msg);
    }
    var nodes = document.querySelectorAll('[data-dev-text][data-pub-text]');
    for (var k = 0; k < nodes.length; k++) {
      nodes[k].textContent = on ? nodes[k].getAttribute('data-dev-text') : nodes[k].getAttribute('data-pub-text');
    }
    try { window.dispatchEvent(new CustomEvent('avd-ops-devmode', { detail: { dev: on } })); } catch (e) { /* old browser */ }
  }

  window.AvdOpsDev = {
    isOn: isDev,
    set: function (on) {
      var next = Boolean(on);
      try { localStorage.setItem(DEV_KEY, next ? 'on' : 'off'); } catch (e) { /* storage blocked */ }
      applyDev(next);
    }
  };

  window.AvdOpsTheme = {
    get: function () { return readAdopter() || { presetId: 'teal', fontId: 'grotesk-inter' }; },
    set: function (cfg) {
      var next = sanitizeAdopterConfig(cfg) || { presetId: 'teal', fontId: 'grotesk-inter' };
      activeLiveCfg = next;
      try { localStorage.setItem(ADOPTER_KEY, JSON.stringify(next)); } catch (e) { /* storage blocked */ }
      applyAdopter(next);
      try { document.dispatchEvent(new CustomEvent('avd-ops-adopter-theme', { detail: next })); } catch (e) { /* old browser */ }
      return next;
    },
    reset: function () {
      activeLiveCfg = null;
      try { localStorage.removeItem(ADOPTER_KEY); } catch (e) { /* storage blocked */ }
      applyAdopter(null);
      try { document.dispatchEvent(new CustomEvent('avd-ops-adopter-theme', { detail: { presetId: 'teal', fontId: 'grotesk-inter' } })); } catch (e) { /* old browser */ }
    }
  };

  function wireCustomizer(shell) {
    var gear = document.querySelector('.shell .customize');
    if (!gear || !shell) return;
    syncActiveAdopter();
    var pop = document.createElement('div');
    pop.className = 'cust-pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', 'Theme and palette customizer');
    pop.hidden = true;

    var cur = window.AvdOpsTheme.get();
    var mode = (function () { try { return localStorage.getItem(KEY) || 'system'; } catch (e) { return 'system'; } }());

    function btnRow(items, activeKey, attr) {
      return items.map(function (item) {
        return '<button class="cust-pop-opt" type="button" data-' + attr + '="' + item[0] + '" aria-pressed="' + (item[0] === activeKey ? 'true' : 'false') + '">' + item[1] + '</button>';
      }).join('');
    }

    var paletteItems = Object.keys(PALETTES).map(function (id) { return [id, PALETTES[id].name]; });
    var fontItems = Object.keys(FONTS).map(function (id) { return [id, FONTS[id].name]; });
    var modeItems = [['system', 'System'], ['light', 'Light'], ['dark', 'Dark']];

    pop.innerHTML = '<div class="cust-pop-head"><strong id="cust-pop-title">Customize theme &amp; palette</strong><button class="cust-pop-close" type="button" aria-label="Close theme customizer">&times;</button></div>'
      + '<p class="cust-pop-sub">Pick a theme and palette combo for this browser, or open the full customizer to export <code>adopter-theme.css</code>.</p>'
      + '<div class="cust-pop-group"><span class="cust-pop-lbl">Appearance</span><div class="cust-pop-row">' + btnRow(modeItems, mode, 'mode') + '</div></div>'
      + '<div class="cust-pop-group"><span class="cust-pop-lbl">Color palette</span><div class="cust-pop-row">' + btnRow(paletteItems, cur.presetId, 'preset') + '</div></div>'
      + '<div class="cust-pop-group"><span class="cust-pop-lbl">Typography</span><div class="cust-pop-row">' + btnRow(fontItems, cur.fontId, 'font') + '</div></div>'
      + '<div class="cust-pop-foot"><button class="cust-pop-save" type="button">Done</button><button class="cust-pop-opt" type="button" data-reset="1">Reset</button><a class="cust-pop-link">Full customizer &rarr;</a></div>';

    var rawHref = gear.getAttribute('data-design-href') || '';
    var depth = Math.min(4, (rawHref.match(/\.\.\//g) || []).length);
    var safeHref = (typeof location !== 'undefined' && location.hostname === 'avd-ops.app')
      ? '/customizer/#customize'
      : new Array(depth + 1).join('../') + 'customizer/index.html#customize';
    var link = pop.querySelector('.cust-pop-link');
    if (link) link.setAttribute('href', safeHref);
    shell.appendChild(pop);

    function syncPressed() {
      var active = window.AvdOpsTheme.get();
      var m = (function () { try { return localStorage.getItem(KEY) || 'system'; } catch (e) { return 'system'; } }());
      pop.querySelectorAll('[data-mode]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-mode') === m ? 'true' : 'false'); });
      pop.querySelectorAll('[data-preset]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-preset') === active.presetId ? 'true' : 'false'); });
      pop.querySelectorAll('[data-font]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-font') === active.fontId ? 'true' : 'false'); });
    }

    function setOpen(open) {
      var title = pop.querySelector('#cust-pop-title');
      if (title) title.textContent = 'Customize theme & palette';
      pop.hidden = !open;
      gear.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) syncPressed();
    }

    gear.addEventListener('click', function () { setOpen(pop.hidden); });
    pop.querySelector('.cust-pop-close').addEventListener('click', function () { setOpen(false); gear.focus(); });
    pop.querySelector('.cust-pop-save').addEventListener('click', function () { setOpen(false); gear.focus(); });
    pop.querySelector('[data-reset]').addEventListener('click', function () {
      root.removeAttribute('data-theme');
      try { localStorage.removeItem(KEY); } catch (e) { /* storage blocked */ }
      window.AvdOpsTheme.reset();
      syncPressed();
    });

    pop.addEventListener('click', function (e) {
      var mBtn = e.target.closest && e.target.closest('[data-mode]');
      if (mBtn) {
        var nextMode = mBtn.getAttribute('data-mode');
        if (nextMode === 'system') {
          root.removeAttribute('data-theme');
          try { localStorage.removeItem(KEY); } catch (err) { /* storage blocked */ }
        } else {
          root.setAttribute('data-theme', nextMode);
          try { localStorage.setItem(KEY, nextMode); } catch (err) { /* storage blocked */ }
        }
        syncActiveAdopter();
        syncPressed();
        return;
      }
      var pBtn = e.target.closest && e.target.closest('[data-preset]');
      if (pBtn) {
        var now = window.AvdOpsTheme.get();
        window.AvdOpsTheme.set({ presetId: pBtn.getAttribute('data-preset'), fontId: now.fontId });
        syncPressed();
        return;
      }
      var fBtn = e.target.closest && e.target.closest('[data-font]');
      if (fBtn) {
        var curCfg = window.AvdOpsTheme.get();
        window.AvdOpsTheme.set({ presetId: curCfg.presetId, fontId: fBtn.getAttribute('data-font') });
        syncPressed();
      }
    });

    document.addEventListener('pointerdown', function (e) {
      if (!pop.hidden && !pop.contains(e.target) && !gear.contains(e.target)) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !pop.hidden) { setOpen(false); gear.focus(); }
    });
    document.addEventListener('avd-ops-adopter-theme', syncPressed);
  }

  function wire() {
    applyDev(isDev());
    var devs = document.querySelectorAll('.shell .dev');
    for (var d = 0; d < devs.length; d++) {
      devs[d].addEventListener('click', function () {
        window.AvdOpsDev.set(!isDev());
      });
    }

    var theme = document.querySelector('.shell .theme');
    if (theme) {
      var label = function () { theme.setAttribute('aria-label', isDark() ? 'Switch to light theme' : 'Switch to dark theme'); };
      label();
      theme.addEventListener('click', function () {
        var next = isDark() ? 'light' : 'dark';
        root.setAttribute('data-theme', next);
        try { localStorage.setItem(KEY, next); } catch (e) { /* storage blocked */ }
        label();
        syncActiveAdopter();
        try { document.dispatchEvent(new CustomEvent('avd-ops-adopter-theme')); } catch (e) { /* old browser */ }
      });
    }
    try {
      window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
        if (theme) theme.setAttribute('aria-label', isDark() ? 'Switch to light theme' : 'Switch to dark theme');
        syncActiveAdopter();
      });
    } catch (e) { /* old browser */ }

    wireCustomizer(document.querySelector('.shell'));

    // The notice in the bar opens over the page, so a click outside it, Escape or moving focus out of it closes it again.
    var notice = document.querySelector('.shell header.bar .notice');
    if (notice) {
      // pointerdown, not click: iOS Safari sends no click for a tap on text or empty space.
      document.addEventListener('pointerdown', function (e) { if (notice.open && !notice.contains(e.target)) notice.open = false; });
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && notice.open) { notice.open = false; notice.querySelector('summary').focus(); }
      });
      notice.addEventListener('focusout', function (e) { if (notice.open && e.relatedTarget && !notice.contains(e.relatedTarget)) notice.open = false; });
    }

    var menu = document.querySelector('.shell .menu');
    var side = document.querySelector('.shell .side');
    var backdrop = document.querySelector('.shell .backdrop');
    var closeBtn = side && side.querySelector('.side-close');
    if (side) {
      var active = side.querySelector('a[aria-current]');
      var el = active && active.parentElement;
      while (el && el !== side) {
        if (el.matches && el.matches('details.side-group')) el.open = true;
        el = el.parentElement;
      }
      var tierGroups = side.querySelectorAll('details.side-group.tier-group');
      for (var t = 0; t < tierGroups.length; t++) {
        tierGroups[t].addEventListener('toggle', function () {
          if (!this.open) return;
          for (var u = 0; u < tierGroups.length; u++) {
            if (tierGroups[u] !== this && tierGroups[u].open) tierGroups[u].open = false;
          }
        });
      }
    }
    if (!menu || !side) return;
    // The drawer class goes on the .shell element: the body on a page, a wrapper div in an artifact.
    var shell = menu.closest('.shell');
    // While the drawer is open the page behind it is inert, so Tab stays in the side list.
    var behind = document.querySelectorAll('.shell header.bar, .shell main, .shell footer.foot');
    function setOpen(open, quiet) {
      shell.classList.toggle('drawer-open', open);
      for (var i = 0; i < behind.length; i++) { if (open) behind[i].setAttribute('inert', ''); else behind[i].removeAttribute('inert'); }
      menu.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) {
        var first = side.querySelector('[aria-current]');
        var target = (first && first.offsetParent !== null) ? first : (closeBtn || side.querySelector('summary') || side.querySelector('a'));
        if (target) target.focus();
      } else if (!quiet) {
        menu.focus();
      }
    }
    menu.addEventListener('click', function () { setOpen(!shell.classList.contains('drawer-open')); });
    if (closeBtn) closeBtn.addEventListener('click', function () { setOpen(false); });
    if (backdrop) backdrop.addEventListener('click', function () { setOpen(false); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && shell.classList.contains('drawer-open')) setOpen(false);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();
}());