// GDPR and ePrivacy zero-tracking compliance regression suite (ADR 0070).
// Verifies zero external font CDNs, zero third-party analytics/beacons, zero prohibited storage/beacon APIs,
// privacy notice completeness and site/worker links, Workers zero-observability config, theme.js setup-key removal,
// click-gated runtime startup for metrics/checklist, and Azure SWA probe security headers.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
// Run: node --test tests/gdpr-privacy.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMetricsController } from '../site/assets/metrics-core.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const require = createRequire(import.meta.url);

const TEXT_EXTENSIONS = new Set([
  '.html', '.htm', '.js', '.mjs', '.cjs', '.css',
  '.json', '.jsonc', '.svg', '.xml', '.txt', '.md',
]);
const BINARY_EXTENSIONS = new Set([
  '.woff2', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.bin',
]);

function walkTextFiles(relRoot, { excludePrefixes = [], excludeFiles = new Set() } = {}) {
  const results = [];
  const startDir = join(root, relRoot);
  if (!existsSync(startDir)) return results;

  function visit(absDir, relDir) {
    for (const entry of readdirSync(absDir, { withFileTypes: true })) {
      const relPath = relDir ? `${relDir}/${entry.name}` : entry.name;
      if (entry.isDirectory()) {
        if (entry.name === 'node_modules' || entry.name === '.git') continue;
        // Skip binary blob payloads (8 MiB) before touching files on disk.
        if (relPath === 'site/linecheck/blobs') continue;
        if (excludePrefixes.some((prefix) => relPath === prefix || relPath.startsWith(`${prefix}/`))) continue;
        visit(join(absDir, entry.name), relPath);
        continue;
      }
      if (!entry.isFile()) continue;
      if (relPath === 'tests/gdpr-privacy.test.mjs' || excludeFiles.has(relPath)) continue;
      const ext = extname(entry.name).toLowerCase();
      if (BINARY_EXTENSIONS.has(ext) || !TEXT_EXTENSIONS.has(ext)) continue;
      results.push({ relPath, absPath: join(absDir, entry.name) });
    }
  }

  visit(startDir, relRoot);
  return results;
}

function scanRoots(roots, patterns, options) {
  const hits = [];
  for (const r of roots) {
    for (const { relPath, absPath } of walkTextFiles(r, options)) {
      const text = readFileSync(absPath, 'utf8');
      for (const { name, re } of patterns) {
        const match = text.match(re);
        if (match) hits.push(`${relPath}: matched ${name} (${match[0]})`);
      }
    }
  }
  return hits;
}

test('zero Google Fonts references across site/, templates/, and workers/', () => {
  const hits = scanRoots(['site', 'templates', 'workers'], [
    { name: 'fonts.googleapis.com', re: /fonts\.googleapis\.com/i },
    { name: 'fonts.gstatic.com', re: /fonts\.gstatic\.com/i },
  ]);
  assert.deepEqual(hits, [], `Google Fonts references found:\n${hits.join('\n')}`);
});

test('zero third-party analytics or beacon domains across site/, templates/, and workers/', () => {
  const hits = scanRoots(
    ['site', 'templates', 'workers'],
    [
      { name: 'cloudflareinsights.com', re: /cloudflareinsights\.com/i },
      { name: 'google-analytics.com', re: /google-analytics\.com/i },
      { name: 'googletagmanager.com', re: /googletagmanager\.com/i },
      { name: 'plausible.io', re: /plausible\.io/i },
      { name: 'hotjar.com', re: /hotjar\.com/i },
      { name: 'segment.com', re: /segment\.com/i },
      { name: 'clarity.ms', re: /clarity\.ms/i },
    ],
    {
      excludePrefixes: ['site/docs'],
      excludeFiles: new Set(['site/privacy.html', 'site/llms-full.txt']),
    },
  );
  assert.deepEqual(hits, [], `Third-party analytics/beacon domains found:\n${hits.join('\n')}`);
});

test('zero cookie, sessionStorage, indexedDB, or sendBeacon APIs across site/, templates/, and workers/', () => {
  const hits = scanRoots(
    ['site', 'templates', 'workers'],
    [
      { name: 'document.cookie', re: /\bdocument\.cookie\b/ },
      { name: 'cookieStore', re: /\bcookieStore\b/ },
      { name: 'sessionStorage', re: /\bsessionStorage\b/ },
      { name: 'indexedDB', re: /\bindexedDB\b/ },
      { name: 'navigator.sendBeacon', re: /\bnavigator\.sendBeacon\b/ },
    ],
    {
      excludePrefixes: ['site/docs'],
      excludeFiles: new Set(['site/privacy.html', 'site/llms-full.txt']),
    },
  );
  assert.deepEqual(hits, [], `Disallowed storage/cookie/beacon APIs found:\n${hits.join('\n')}`);
});

test('site/privacy.html contains all required GDPR disclosures and is linked from site and worker entry points', () => {
  const privacyPath = join(root, 'site/privacy.html');
  assert.ok(existsSync(privacyPath), 'site/privacy.html must exist');
  const html = readFileSync(privacyPath, 'utf8');

  const requiredLiterals = [
    'Nick Prignano',
    'privacy@avd-ops.dev',
    '6(1)(f)',
    '6(1)(c)',
    'avd-ops-theme',
    'avd-ops-devmode',
    'avd-ops-adopter-theme',
    'avd-ops-deploy-runin',
    'avd-linecheck-pack',
    'avd-ops-checklist-ticks',
    'Cloudflare',
    'https://www.cloudflare.com/privacypolicy/',
    'GitHub',
    'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement',
    'Standard Contractual Clauses',
    'Article 15',
    'Article 16',
    'Article 17',
    'Article 18',
    'Article 20',
    'Article 21',
    'Article 77',
    '2026-12-27',
  ];
  for (const token of requiredLiterals) {
    assert.ok(html.includes(token), `site/privacy.html missing required GDPR marker: ${token}`);
  }
  assert.match(html, /Articles 15[\u2013-]22/, 'site/privacy.html mentions Articles 15-22');
  assert.match(html, /no automated decision-making/i, 'site/privacy.html discloses no automated decision-making');
  assert.ok(!html.includes('hello@avd-ops.dev'), 'site/privacy.html must not contain hello@avd-ops.dev');

  const requiredLinkers = [
    'site/legal.html',
    'site/index.html',
    'site/customizer/index.html',
    'site/deploy/index.html',
    'site/linecheck/index.html',
    'site/linecheck/steps/index.html',
    'workers/app-router/src/hub.mjs',
    'workers/app-router/src/customizer.mjs',
  ];
  for (const rel of requiredLinkers) {
    const content = readFileSync(join(root, rel), 'utf8');
    assert.match(content, /href="[^"]*privacy\.html"/, `${rel} must link to privacy.html`);
  }
});

test('workers/app-router/wrangler.jsonc parses as strict JSON with observability, logs, and traces disabled', () => {
  const raw = readFileSync(join(root, 'workers/app-router/wrangler.jsonc'), 'utf8');
  const cfg = JSON.parse(raw);
  assert.equal(cfg.observability?.enabled, false, 'observability.enabled must be false');
  assert.equal(cfg.observability?.logs?.enabled, false, 'observability.logs.enabled must be false');
  assert.equal(cfg.observability?.logs?.persist, false, 'observability.logs.persist must be false');
  assert.equal(cfg.observability?.traces?.enabled, false, 'observability.traces.enabled must be false');
  assert.equal(cfg.observability?.traces?.persist, false, 'observability.traces.persist must be false');
});

test('site/assets/theme.js never writes avd-ops-adopter-setup and has no first-visit auto-open customizer logic', () => {
  const themeJs = readFileSync(join(root, 'site/assets/theme.js'), 'utf8');
  assert.doesNotMatch(themeJs, /\bSETUP_KEY\b/, 'SETUP_KEY must be removed from theme.js');
  assert.doesNotMatch(
    themeJs,
    /setItem\s*\([^)]*(?:avd-ops-adopter-setup|SETUP_KEY)/,
    'theme.js must not call setItem for avd-ops-adopter-setup',
  );
  assert.doesNotMatch(
    themeJs,
    /\bsetOpen\s*\(\s*true\b|\bfirstVisit\b|\bautoOpen\b|\bsetTimeout\s*\(/,
    'theme.js must not auto-open the customizer on first visit',
  );
});

test('metrics-core.js, metrics.js, and checklist.js startup perform zero api.github.com fetches and zero localStorage.setItem calls', async () => {
  const origDoc = globalThis.document;
  const origWin = globalThis.window;
  const origStorage = globalThis.localStorage;
  const origFetch = globalThis.fetch;

  const storageSets = [];
  const makeMockStorage = () => ({
    getItem: () => null,
    setItem: (k, v) => storageSets.push([k, v]),
    removeItem: () => {},
  });

  // 1. metrics-core.js controller startup
  const isGitHubApiUrl = (rawUrl) => {
    try {
      return new URL(String(rawUrl), 'https://avd-ops.dev').hostname === 'api.github.com';
    } catch {
      return false;
    }
  };
  {
    const coreFetches = [];
    globalThis.localStorage = makeMockStorage();
    const ctrl = createMetricsController({
      fetchImpl: async (url, opts) => {
        coreFetches.push({ url: String(url), opts });
        return {
          ok: true,
          status: 200,
          headers: new Map(),
          json: async () => ({ fetchedAt: '2026-12-27', totals: { repos: 1 }, layers: [], repos: [] }),
        };
      },
    });
    const res = await ctrl.loadSnapshot();
    assert.equal(res.ok, true);
    assert.equal(coreFetches.filter((c) => isGitHubApiUrl(c.url)).length, 0);
    assert.equal(storageSets.length, 0, 'metrics-core loadSnapshot must not write localStorage');
  }

  // 2. metrics.js module startup
  try {
    const metricsFetches = [];
    const makeEl = () => ({
      hidden: false,
      disabled: false,
      innerHTML: '',
      textContent: '',
      dataset: {},
      addEventListener: () => {},
      querySelector: () => null,
      querySelectorAll: () => [],
      appendChild: () => {},
      setAttribute: () => {},
      getAttribute: () => null,
      hasAttribute: () => false,
    });
    const filtersEl = makeEl();
    const listEl = makeEl();
    const refreshBtn = makeEl();
    const statusEl = makeEl();

    globalThis.document = {
      querySelector: (sel) => {
        if (sel === '[data-metrics-filters]') return filtersEl;
        if (sel === '[data-metrics-list]') return listEl;
        return null;
      },
      getElementById: (id) => {
        if (id === 'metrics-refresh') return refreshBtn;
        if (id === 'metrics-status') return statusEl;
        return null;
      },
    };
    globalThis.localStorage = makeMockStorage();
    globalThis.fetch = async (url, opts) => {
      metricsFetches.push({ url: String(url), opts });
      return {
        ok: true,
        status: 200,
        headers: new Map(),
        json: async () => ({ fetchedAt: '2026-12-27', totals: { repos: 1 }, layers: [], repos: [] }),
      };
    };

    await import(`../site/assets/metrics.js?gdpr=${Date.now()}`);
    await new Promise((resolve) => setTimeout(resolve, 10));

    assert.equal(metricsFetches.length, 1, 'metrics.js startup fetches only snapshot');
    assert.equal(metricsFetches[0].url, 'data/metrics.json');
    assert.equal(metricsFetches.filter((c) => isGitHubApiUrl(c.url)).length, 0);
    assert.equal(storageSets.length, 0, 'metrics.js startup must not write localStorage');
  } finally {
    globalThis.document = origDoc;
    globalThis.window = origWin;
    globalThis.localStorage = origStorage;
    globalThis.fetch = origFetch;
  }

  // 3. checklist.js startup
  let checklistMod;
  try {
    const checklistFetches = [];
    const checklistData = JSON.parse(readFileSync(join(root, 'site/checklist.json'), 'utf8'));
    const makeEl = (tag) => ({
      tagName: tag,
      disabled: false,
      checked: false,
      textContent: '',
      className: '',
      max: 0,
      value: 0,
      setAttribute: () => {},
      getAttribute: () => null,
      append: () => {},
      replaceChildren: () => {},
      addEventListener: () => {},
    });
    const map = new Map([
      ['#check', makeEl('button')],
      ['#reset', makeEl('button')],
      ['#checklist', makeEl('div')],
      ['#updated', makeEl('span')],
      ['#progress', makeEl('span')],
      ['#meter', makeEl('progress')],
      ['#checked', makeEl('span')],
    ]);

    globalThis.document = {
      querySelector: (sel) => map.get(sel) || null,
      createElement: (tag) => makeEl(tag),
    };
    globalThis.window = undefined;
    globalThis.localStorage = makeMockStorage();
    globalThis.fetch = async (url, opts) => {
      checklistFetches.push({ url: String(url), opts });
      return {
        ok: true,
        status: 200,
        headers: new Map(),
        json: async () => checklistData,
      };
    };

    checklistMod = await import(`../site/assets/checklist.js?gdpr=${Date.now()}`);
    const timer = await checklistMod.start();
    if (timer !== null) clearInterval(timer);

    assert.equal(checklistFetches.length, 1, 'checklist.js startup fetches only checklist.json');
    assert.equal(checklistFetches[0].url, 'checklist.json');
    assert.equal(checklistFetches.filter((c) => isGitHubApiUrl(c.url)).length, 0);
    assert.equal(storageSets.length, 0, 'checklist.js startup must not write localStorage');
  } finally {
    if (checklistMod?.stop) checklistMod.stop();
    globalThis.document = origDoc;
    globalThis.window = origWin;
    globalThis.localStorage = origStorage;
    globalThis.fetch = origFetch;
  }
});

test('workers/linecheck-probe/ is absent and templates/azure-static-pages/api/shared/probe.js sets security headers across all status codes', async () => {
  assert.equal(existsSync(join(root, 'workers/linecheck-probe')), false);
  const probeApi = require('../templates/azure-static-pages/api/shared/probe.js');
  const throwingReq = { get url() { throw new Error('boom'); } };
  const endpoints = [
    [new Request('https://probe.example/api/echo', { method: 'GET' }), 200],
    [new Request('https://probe.example/api/echo', { method: 'OPTIONS' }), 204],
    [new Request('https://probe.example/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream' },
      body: new Uint8Array(2),
    }), 200],
    [new Request('https://probe.example/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain' },
      body: 'bad',
    }), 400],
    [new Request('https://probe.example/api/missing', { method: 'GET' }), 404],
    [new Request('https://probe.example/api/echo', { method: 'POST' }), 405],
    [new Request('https://probe.example/api/sink', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/octet-stream',
        'Content-Length': String(probeApi.MAX_SINK_BYTES + 1),
      },
      body: new Uint8Array(2),
    }), 413],
    [throwingReq, 500],
  ];
  for (const [req, expectedStatus] of endpoints) {
    const res = await probeApi.handleProbeRequest(req, { allowedOrigin: undefined });
    assert.equal(res.status, expectedStatus, `expected status ${expectedStatus}`);
    assert.equal(res.headers.get('Referrer-Policy'), 'no-referrer', `${expectedStatus}: Referrer-Policy`);
    assert.match(
      res.headers.get('Strict-Transport-Security') || '',
      /^max-age=\d+/,
      `${expectedStatus}: Strict-Transport-Security`,
    );
    assert.equal(res.headers.get('Cache-Control'), 'no-store', `${expectedStatus}: Cache-Control`);
    assert.equal(res.headers.get('X-Content-Type-Options'), 'nosniff', `${expectedStatus}: X-Content-Type-Options`);
    assert.equal(res.headers.get('Timing-Allow-Origin'), '*', `${expectedStatus}: Timing-Allow-Origin`);
  }
});
