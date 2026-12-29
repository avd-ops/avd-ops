// Adopter Theme Customizer (v4.0.0): presets, WCAG AA contrast guardrails, zero-CDN font pairings,
// token-only adopter-theme.css generation, and SVG sanitization.
// Run: node --test "tests/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import {
  PALETTE_PRESETS,
  FONT_PRESETS,
  resolveThemeTokens,
  evaluatePaletteContrast,
  generateAdopterCss,
  generateDropInSnippet,
  sanitizeSvg,
  svgToDataUri,
} from '../site/assets/customizer-core.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

function extractTokens(block) {
  return [...block.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => m[1]).sort();
}

test('all curated palette presets pass WCAG AA in both light and dark modes', () => {
  assert.ok(PALETTE_PRESETS.length >= 4, 'at least 4 curated presets');
  for (const preset of PALETTE_PRESETS) {
    const resolved = resolveThemeTokens({ presetId: preset.id });
    const evalResult = evaluatePaletteContrast(resolved);
    assert.equal(evalResult.ok, true, `${preset.id} failed WCAG AA: ${evalResult.warnings.join('; ')}`);
  }
});

test('all font pairings use zero external CDNs or network URLs', () => {
  assert.ok(FONT_PRESETS.length >= 3, 'at least 3 font pairings');
  for (const font of FONT_PRESETS) {
    const combined = `${font.display} ${font.body} ${font.mono} ${font.wordmark}`;
    assert.doesNotMatch(combined, /https?:\/\/|fonts\.(googleapis|gstatic)\.com|@import/i, font.id);
  }
});

test('generated adopter-theme.css defines matching Light and Dark token blocks with no non-token selectors', () => {
  for (const preset of PALETTE_PRESETS) {
    for (const font of FONT_PRESETS) {
      const css = generateAdopterCss({ presetId: preset.id, fontId: font.id });
      assert.doesNotMatch(css, /https?:\/\/|@import|fonts\.(googleapis|gstatic)\.com/i, 'no external requests');

      const lightMatch = css.match(/\n:root\s*\{([\s\S]*?)\n\}/);
      const darkMediaMatch = css.match(/@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root:not\(\[data-theme="light"\]\)\s*\{([\s\S]*?)\n\s*\}\s*\}/);
      const darkAttrMatch = css.match(/\n:root\[data-theme="dark"\]\s*\{([\s\S]*?)\n\}/);

      assert.ok(lightMatch, `${preset.id}/${font.id}: missing :root block`);
      assert.ok(darkMediaMatch, `${preset.id}/${font.id}: missing prefers-color-scheme dark block`);
      assert.ok(darkAttrMatch, `${preset.id}/${font.id}: missing data-theme="dark" block`);

      const lightTokens = extractTokens(lightMatch[1]);
      const darkMediaTokens = extractTokens(darkMediaMatch[1]);
      const darkAttrTokens = extractTokens(darkAttrMatch[1]);

      assert.deepEqual(darkMediaTokens, darkAttrTokens, 'dark media and data-theme blocks match');
      for (const t of darkAttrTokens) {
        assert.ok(lightTokens.includes(t), `token ${t} defined in dark must exist in light`);
      }
      for (const req of ['--accent', '--accent-hover', '--on-accent', '--accent-soft', '--accent-line', '--brand', '--shell', '--display', '--body', '--mono', '--wordmark']) {
        assert.ok(lightTokens.includes(req), `missing required token ${req}`);
      }
    }
  }
});

test('custom accent derivation warns when contrast drops below WCAG AA', () => {
  const lowContrast = resolveThemeTokens({
    lightAccent: '#ffff00',
    darkAccent: '#222222',
    brand: '#1ca998',
    shell: '#0d1015',
  });
  const evalLow = evaluatePaletteContrast(lowContrast);
  assert.equal(evalLow.ok, false, 'low-contrast custom accents must trigger WCAG warning');
  assert.ok(evalLow.warnings.length >= 2, 'warns for both light and dark failing pairs');

  const highContrast = resolveThemeTokens({
    lightAccent: '#0b7a6e',
    darkAccent: '#3cc8b4',
    brand: '#1ca998',
    shell: '#0d1015',
  });
  assert.equal(evaluatePaletteContrast(highContrast).ok, true);
});

test('sanitizeSvg enforces strict allowlist and rejects dangerous tags, attrs, and URIs', () => {
  const dirtySamples = [
    '<svg viewBox="0 0 44 44" onload="alert(1)"><script>evil()</script><foreignObject>x</foreignObject><a href="javascript:alert(2)"><rect width="44" height="44"/></a></svg>',
    '<svg viewBox="0 0 44 44"><use href="#x"/></svg>',
    '<svg viewBox="0 0 44 44"><use xlink:href="https://evil.example/x.svg#a"/></svg>',
    '<svg viewBox="0 0 44 44"><style>body{display:none}</style></svg>',
    '<svg viewBox="0 0 44 44"><animate attributeName="x" from="0" to="10"/></svg>',
    '<svg viewBox="0 0 44 44"><set attributeName="fill" to="red"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" onclick="alert(1)"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" fill="url(https://evil.example/p#g)"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" fill="url(data:image/svg+xml,<svg/>)"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" fill="url(//evil.example/p)"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" style="background:url(https://evil.example)"/></svg>',
    '<svg viewBox="0 0 44 44"><rect width="44" height="44" fill="&#106;avascript:alert(1)"/></svg>',
  ];
  for (const dirty of dirtySamples) {
    assert.equal(sanitizeSvg(dirty), '', `must reject: ${dirty}`);
    assert.equal(svgToDataUri(dirty), null, `must return null data URI: ${dirty}`);
  }

  const safe = '<svg viewBox="0 0 44 44" xmlns="http://www.w3.org/2000/svg"><rect width="44" height="44" rx="8"/></svg>';
  assert.equal(sanitizeSvg(safe), safe);
  assert.match(svgToDataUri(safe), /^data:image\/svg\+xml;utf8,/);

  const brandMark = read('site/assets/brand/mark.svg');
  assert.ok(sanitizeSvg(brandMark).startsWith('<svg'), 'brand mark.svg must pass strict allowlist');
});

test('generateAdopterCss strips comment-breakout and markup characters from brand labels', () => {
  const css = generateAdopterCss({
    presetId: 'cobalt',
    fontId: 'system-sans',
    wordmark: 'My</style><script>*/\r\n"Org"\\\'',
    tagline: 'Line1\nLine2 */ <img src=x>',
  });
  assert.doesNotMatch(css, /<\/style/i);
  assert.doesNotMatch(css, /<script/i);
  assert.doesNotMatch(css, /<img/i);
  assert.doesNotMatch(css, /My\\|Org"/);
  assert.doesNotMatch(css, /Line1[\r\n]+Line2/);
  const noteLine = css.match(/\/\* Brand slot HTML[^\n]*\*\//)?.[0] || '';
  assert.ok(noteLine.length > 0, 'brand note emitted');
  assert.ok(!noteLine.includes('\\'), 'backslash stripped');
  assert.ok(!noteLine.includes('"'), 'double quotes stripped');
  assert.ok(!noteLine.includes("'"), 'single quotes stripped');
});

test('webmcp customizer tool validates lengths, patterns, and enum IDs', async () => {
  const { registerAvdOpsWebMcpTools } = await import('../site/assets/webmcp.js');
  const tools = new Map();
  const res = registerAvdOpsWebMcpTools({
    includeCustomizer: true,
    win: { addEventListener: () => {} },
    doc: {
      modelContext: { registerTool: (tool) => tools.set(tool.name, tool) },
    },
  });
  assert.ok(res.registered.includes('generate_adopter_theme_css'));
  const gen = tools.get('generate_adopter_theme_css');
  await assert.rejects(() => gen.execute({ presetId: 'unknown' }));
  await assert.rejects(() => gen.execute({ fontId: 'evil-font' }));
  await assert.rejects(() => gen.execute({ lightAccent: 'red;background:url(x)' }));
  await assert.rejects(() => gen.execute({ wordmark: 'a'.repeat(81) }));
  await assert.rejects(() => gen.execute({ tagline: 'bad<script>tag' }));
  const ok = await gen.execute({ presetId: 'cobalt', fontId: 'system-sans', lightAccent: '#1d4ed8', wordmark: 'Contoso Lab' });
  assert.match(ok.css, /--accent: #1d4ed8;/);
});

test('drop-in snippet loads adopter-theme.css after avd-ops.css and before shell', () => {
  const snippet = generateDropInSnippet();
  const baseIdx = snippet.indexOf('assets/avd-ops.css');
  const adopterIdx = snippet.indexOf('assets/adopter-theme.css');
  const shellIdx = snippet.indexOf('assets/avd-ops-shell.css');
  assert.ok(baseIdx !== -1 && adopterIdx > baseIdx && shellIdx > adopterIdx);
});

test('avd-ops.dev stays pure Brand v3 without customizer controls and provides static site/customizer/index.html', () => {
  for (const f of ['site/index.html', 'site/design/index.html', 'templates/page.html', 'templates/artifact.html']) {
    const html = read(f);
    assert.doesNotMatch(html, /class="iconbtn customize"/, `${f}: avd-ops.dev stays brand v3`);
    assert.doesNotMatch(html, /id="customizer-panel"/, `${f}: customizer panel is isolated to /customizer/`);
  }

  const staticCustomizer = read('site/customizer/index.html');
  assert.match(
    staticCustomizer,
    /<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'">/,
  );
  assert.match(staticCustomizer, /id="customizer-panel"/);
  assert.match(staticCustomizer, /<script type="module" src="\.\.\/assets\/customizer\.js"><\/script>/);
  assert.doesNotMatch(staticCustomizer, /<style\b|\sstyle="|\son[a-z]+\s*=/i);
});

test('avd-ops.app customizer page and hub include gear customizer button and theme.js enforces zero-auto-open token regeneration', async () => {
  const { renderCustomizerHtml } = await import('../workers/app-router/src/customizer.mjs');
  const { renderHubHtml } = await import('../workers/app-router/src/hub.mjs');
  const custHtml = renderCustomizerHtml();
  assert.match(custHtml, /id="customizer-panel"/);
  assert.match(custHtml, /src="\/assets\/customizer\.js"/);
  assert.doesNotMatch(custHtml, /<style|style="/);
  for (const html of [custHtml, renderHubHtml()]) {
    assert.match(html, /class="iconbtn theme"[\s\S]*?class="iconbtn customize"/, 'gear button next to theme toggle');
  }
  const themeJs = read('site/assets/theme.js');
  assert.equal(read('site/linecheck/assets/theme.js'), themeJs, 'linecheck vendored theme.js matches CSSOM site/assets/theme.js');
  assert.doesNotMatch(read('site/linecheck/assets/theme.js'), /createElement\(['"]style['"]\)/, 'linecheck theme.js creates no <style> tag');
  const dsVersion = (read('site/assets/avd-ops.css').match(/^\/\* avd-ops design system v(\d+\.\d+\.\d+) /) || [])[1];
  assert.ok(dsVersion && themeJs.startsWith(`/* avd-ops theme and drawer v${dsVersion} `), `theme.js header matches design system v${dsVersion}`);
  assert.match(themeJs, /avd-ops-adopter-theme/);
  assert.match(themeJs, /removeItem\('avd-ops-adopter-setup'\)/);
  assert.doesNotMatch(themeJs, /setItem\([^)]*adopter-setup/);
  assert.doesNotMatch(themeJs, /First-time setup/);
  assert.doesNotMatch(themeJs, /cfg\.customCss/);
  assert.match(themeJs, /window\.AvdOpsTheme/);
  for (const preset of PALETTE_PRESETS) {
    assert.ok(themeJs.includes(`${preset.id}:`), `theme.js missing palette ${preset.id}`);
  }

  // Runtime check in vm: CSSOM property injection (no <style id="avd-ops-adopter-live">),
  // purges legacy setup key, zero setItem writes on load, never auto-opens, ignores raw customCss.
  function runThemeVm(hostname, { prefersDark = false } = {}) {
    const store = new Map([
      ['avd-ops-adopter-setup', '1'],
      ['avd-ops-adopter-theme', JSON.stringify({ presetId: 'cobalt', fontId: 'system-sans', customCss: 'body{background:red!important}' })],
    ]);
    const setCalls = [];
    const removedKeys = [];
    const createdTags = [];
    const appendedHead = [];
    const cssProps = new Map();
    const attrs = new Map();
    const mediaListeners = [];
    const popEl = {
      hidden: true,
      setAttribute: () => {},
      querySelector: () => ({ addEventListener: () => {}, setAttribute: () => {}, textContent: '' }),
      querySelectorAll: () => [],
      addEventListener: () => {},
    };
    const gearEl = {
      hidden: true,
      attrs: new Map(),
      getAttribute: () => '../design/index.html',
      setAttribute: (k, v) => gearEl.attrs.set(k, v),
      addEventListener: () => {},
      focus: () => {},
      contains: () => false,
    };
    const themeListeners = [];
    const themeBtn = {
      attrs: new Map(),
      setAttribute: (k, v) => themeBtn.attrs.set(k, v),
      addEventListener: (evt, fn) => { if (evt === 'click') themeListeners.push(fn); },
    };
    const shellEl = {
      appendChild: (el) => { if (el.className === 'cust-pop') popEl.hidden = el.hidden; },
      classList: { toggle: () => {}, contains: () => false },
    };
    const ctx = {
      location: { hostname },
      localStorage: {
        getItem: (k) => (store.has(k) ? store.get(k) : null),
        setItem: (k, v) => { setCalls.push([k, v]); store.set(k, v); },
        removeItem: (k) => { removedKeys.push(k); store.delete(k); },
      },
      document: {
        readyState: 'complete',
        head: { appendChild: (el) => appendedHead.push(el) },
        documentElement: {
          classList: { add: () => {} },
          setAttribute: (k, v) => attrs.set(k, String(v)),
          getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
          removeAttribute: (k) => attrs.delete(k),
          style: {
            setProperty: (k, v) => cssProps.set(k, v),
            removeProperty: (k) => cssProps.delete(k),
          },
        },
        getElementById: () => null,
        createElement: (tag) => {
          createdTags.push(tag);
          const created = {
            className: '',
            attrs: new Map(),
            setAttribute: (k, v) => created.attrs.set(k, String(v)),
            getAttribute: (k) => created.attrs.get(k) || '',
            hidden: true,
            innerHTML: '',
            querySelector: (sel) => (sel === '.cust-pop-link'
              ? { setAttribute: (k, v) => created.linkHref = k === 'href' ? v : created.linkHref }
              : { addEventListener: () => {}, setAttribute: () => {}, textContent: '' }),
            querySelectorAll: () => [],
            addEventListener: () => {},
          };
          return created;
        },
        querySelector: (sel) => {
          if (sel === '.shell .customize') return gearEl;
          if (sel === '.shell .theme') return themeBtn;
          if (sel === '.shell') return shellEl;
          return null;
        },
        querySelectorAll: () => [],
        addEventListener: () => {},
        dispatchEvent: () => {},
      },
      window: {
        matchMedia: () => ({
          matches: prefersDark,
          addEventListener: (evt, fn) => { if (evt === 'change') mediaListeners.push(fn); },
        }),
        dispatchEvent: () => {},
      },
      CustomEvent: function CustomEvent(t, o) { this.type = t; this.detail = o?.detail; },
    };
    ctx.window.document = ctx.document;
    vm.runInNewContext(themeJs, ctx);
    return { ctx, store, setCalls, removedKeys, createdTags, appendedHead, cssProps, gearEl, themeListeners, mediaListeners };
  }

  for (const host of ['avd-ops.app', 'contoso.azurestaticapps.net']) {
    const vmRun = runThemeVm(host);
    assert.ok(vmRun.removedKeys.includes('avd-ops-adopter-setup'), `${host}: legacy setup key removed`);
    assert.equal(vmRun.setCalls.length, 0, `${host}: zero localStorage.setItem calls on load`);
    assert.equal(vmRun.gearEl.attrs.get('aria-expanded'), undefined, `${host}: customizer popover did not auto-open`);
    assert.equal(vmRun.createdTags.includes('style'), false, `${host}: zero <style> elements created`);
    assert.equal(vmRun.appendedHead.length, 0, `${host}: zero head appends`);
    assert.equal(vmRun.cssProps.get('--accent'), '#1d4ed8', `${host}: cobalt light CSSOM applied`);

    // Light -> Dark -> Light toggle syncs CSSOM cleanly
    assert.equal(vmRun.themeListeners.length, 1);
    vmRun.themeListeners[0]();
    assert.equal(vmRun.cssProps.get('--accent'), '#60a5fa', `${host}: cobalt dark CSSOM synced`);
    vmRun.themeListeners[0]();
    assert.equal(vmRun.cssProps.get('--accent'), '#1d4ed8', `${host}: cobalt light CSSOM restored`);

    // Reset removes custom CSSOM properties
    vmRun.ctx.window.AvdOpsTheme.reset();
    assert.equal(vmRun.cssProps.has('--accent'), false, `${host}: reset clears --accent CSSOM property`);
  }

  // avd-ops.dev and subdomains stay pure Brand v3 on load and across light/dark toggles even with saved adopter theme
  for (const devHost of ['avd-ops.dev', 'sub.avd-ops.dev']) {
    const devVm = runThemeVm(devHost);
    assert.equal(devVm.cssProps.size, 0, `${devHost}: pure Brand v3 on load`);
    assert.equal(devVm.createdTags.includes('style'), false, `${devHost}: zero <style> injection`);
    devVm.themeListeners[0]();
    assert.equal(devVm.cssProps.size, 0, `${devHost}: pure Brand v3 after theme toggle`);
    for (const fn of devVm.mediaListeners) fn();
    assert.equal(devVm.cssProps.size, 0, `${devHost}: pure Brand v3 after prefers-color-scheme change`);
  }
});
