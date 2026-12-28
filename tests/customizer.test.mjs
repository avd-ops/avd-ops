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

test('avd-ops.dev stays pure Brand v3 without customizer controls', () => {
  for (const f of ['site/index.html', 'site/design/index.html', 'templates/page.html', 'templates/artifact.html']) {
    const html = read(f);
    assert.doesNotMatch(html, /class="iconbtn customize"/, `${f}: avd-ops.dev stays brand v3`);
    assert.doesNotMatch(html, /id="customizer-panel"/, `${f}: customizer lives on avd-ops.app`);
  }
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
  assert.match(themeJs, /^\/\* avd-ops theme and drawer v3\.1\.1 /);
  assert.match(themeJs, /avd-ops-adopter-theme/);
  assert.match(themeJs, /removeItem\('avd-ops-adopter-setup'\)/);
  assert.doesNotMatch(themeJs, /setItem\([^)]*adopter-setup/);
  assert.doesNotMatch(themeJs, /First-time setup/);
  assert.doesNotMatch(themeJs, /cfg\.customCss/);
  assert.match(themeJs, /window\.AvdOpsTheme/);
  for (const preset of PALETTE_PRESETS) {
    assert.ok(themeJs.includes(`${preset.id}:`), `theme.js missing palette ${preset.id}`);
  }

  // Runtime check in vm: purges legacy setup key, zero setItem writes, never auto-opens, ignores raw customCss.
  const store = new Map([
    ['avd-ops-adopter-setup', '1'],
    ['avd-ops-adopter-theme', JSON.stringify({ presetId: 'cobalt', fontId: 'system-sans', customCss: 'body{background:red!important}' })],
  ]);
  const setCalls = [];
  const removedKeys = [];
  const styleEl = { id: 'avd-ops-adopter-live', textContent: '' };
  const popEl = { hidden: true, setAttribute: () => {}, querySelector: () => ({ addEventListener: () => {}, textContent: '' }), querySelectorAll: () => [], addEventListener: () => {} };
  const gearEl = { hidden: true, attrs: new Map(), getAttribute: () => '', setAttribute: (k, v) => gearEl.attrs.set(k, v), addEventListener: () => {}, focus: () => {}, contains: () => false };
  const shellEl = { appendChild: (el) => { if (el.className === 'cust-pop') popEl.hidden = el.hidden; }, classList: { toggle: () => {}, contains: () => false } };
  const ctx = {
    location: { hostname: 'avd-ops.app' },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => { setCalls.push([k, v]); store.set(k, v); },
      removeItem: (k) => { removedKeys.push(k); store.delete(k); },
    },
    document: {
      readyState: 'complete',
      head: { appendChild: () => {} },
      documentElement: { classList: { add: () => {} }, setAttribute: () => {}, getAttribute: () => null, removeAttribute: () => {} },
      getElementById: (id) => (id === 'avd-ops-adopter-live' ? styleEl : null),
      createElement: (tag) => (tag === 'style' ? styleEl : { className: '', setAttribute: () => {}, hidden: true, innerHTML: '', querySelector: () => ({ addEventListener: () => {}, setAttribute: () => {}, textContent: '' }), querySelectorAll: () => [], addEventListener: () => {} }),
      querySelector: (sel) => (sel === '.shell .customize' ? gearEl : sel === '.shell' ? shellEl : null),
      querySelectorAll: () => [],
      addEventListener: () => {},
      dispatchEvent: () => {},
    },
    window: {
      matchMedia: () => ({ matches: false, addEventListener: () => {} }),
      dispatchEvent: () => {},
    },
    CustomEvent: function CustomEvent(t, o) { this.type = t; this.detail = o?.detail; },
  };
  ctx.window.document = ctx.document;
  vm.runInNewContext(themeJs, ctx);
  assert.ok(removedKeys.includes('avd-ops-adopter-setup'), 'legacy setup key removed');
  assert.equal(setCalls.length, 0, 'zero localStorage.setItem calls on load');
  assert.equal(gearEl.attrs.get('aria-expanded'), undefined, 'customizer popover did not auto-open');
  assert.doesNotMatch(styleEl.textContent, /background:red/, 'raw customCss ignored');
  assert.match(styleEl.textContent, /--accent:#1d4ed8/, 'cobalt tokens regenerated cleanly');
});
