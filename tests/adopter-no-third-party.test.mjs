// Automated guardrail enforcing Azure + GitHub-only parity on adopter surfaces (ADR 0080).
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
// Run: node --test tests/adopter-no-third-party.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const require = createRequire(import.meta.url);
const read = (rel) => readFileSync(join(root, rel), 'utf8');

const BINARY_EXTENSIONS = new Set([
  '.woff2', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.bin', '.zip',
]);

const BANNED_THIRD_PARTY_RE = /\b(?:cloudflare|wrangler|workers\.dev|pages\.dev|r2\.cloudflarestorage\.com|turnstile|cloudflareinsights)\b/i;

function walkTextFiles(relRoot) {
  const out = [];
  const absRoot = join(root, relRoot);
  if (!existsSync(absRoot)) return out;

  function visit(absDir, relDir) {
    for (const entry of readdirSync(absDir, { withFileTypes: true })) {
      const relPath = relDir ? `${relDir}/${entry.name}` : entry.name;
      if (entry.isDirectory()) {
        if (entry.name === 'node_modules' || entry.name === '.git') continue;
        if (relPath === 'site/linecheck/blobs') continue;
        visit(join(absDir, entry.name), relPath);
        continue;
      }
      if (!entry.isFile()) continue;
      if (relPath === 'site/assets/disclaimer.json') continue;
      const ext = extname(entry.name).toLowerCase();
      if (BINARY_EXTENSIONS.has(ext)) continue;
      out.push({ relPath, absPath: join(absDir, entry.name) });
    }
  }

  visit(absRoot, relRoot);
  return out;
}

function isAllowedHost(hostname) {
  const h = hostname.toLowerCase();
  if (h === 'avd-ops.dev' || h.endsWith('.avd-ops.dev')) return true;
  if (h === 'avd-ops.app' || h.endsWith('.avd-ops.app')) return true;
  if (h === 'localhost' || h === 'prignano.ai' || h === 'support.apple.com') return true;
  const allowedSuffixes = [
    '.microsoft.com',
    '.microsoft.us',
    '.azure.com',
    '.azure.us',
    '.microsoftonline.com',
    '.microsoftonline.us',
    '.windows.net',
    '.office.com',
    '.cloud.microsoft',
    '.aka.ms',
    '.github.com',
    '.githubusercontent.com',
    '.github.io',
  ];
  const exactAllowed = new Set(['aka.ms', 'github.com', 'api.github.com']);
  if (exactAllowed.has(h)) return true;
  return allowedSuffixes.some((suffix) => h.endsWith(suffix));
}

function isAllowedNonRuntimeSchemaUrl(rawUrl) {
  return (
    rawUrl.startsWith('http://www.w3.org/') ||
    rawUrl.startsWith('https://www.w3.org/') ||
    rawUrl.startsWith('https://json-schema.org/') ||
    rawUrl.startsWith('http://json-schema.org/')
  );
}

test('workers/linecheck-probe/ is deleted', () => {
  assert.equal(existsSync(join(root, 'workers/linecheck-probe')), false);
  assert.equal(existsSync(join(root, 'workers/linecheck-probe/worker.js')), false);
  assert.equal(existsSync(join(root, 'workers/linecheck-probe/package.json')), false);
});

test('adopter surfaces contain zero banned third-party runtime terms and zero non-Microsoft/non-GitHub runtime URLs', () => {
  const adopterRoots = [
    'site/deploy',
    'site/linecheck',
    'site/customizer',
    'site/assets',
    'templates',
    'scripts/deploy',
  ];
  const termHits = [];
  const urlHits = [];

  for (const r of adopterRoots) {
    for (const { relPath, absPath } of walkTextFiles(r)) {
      const text = readFileSync(absPath, 'utf8');
      const termMatch = text.match(BANNED_THIRD_PARTY_RE);
      if (termMatch) {
        termHits.push(`${relPath}: matched ${termMatch[0]}`);
      }

      if (relPath.endsWith('/fonts/LICENSE')) continue;

      // Runtime sinks: fetch(), <script src>, <link rel="stylesheet">, wss://, protocol-relative //
      for (const [, raw] of text.matchAll(/\bfetch\s*\(\s*['"`]((?:https?:|wss?:)?\/\/[^'"`\s)]+)['"`]/gi)) {
        if (raw.startsWith('//')) {
          urlHits.push(`${relPath}: protocol-relative fetch(${raw})`);
          continue;
        }
        try {
          const u = new URL(raw);
          if (u.protocol === 'wss:' || u.protocol === 'ws:' || !isAllowedHost(u.hostname)) {
            urlHits.push(`${relPath}: disallowed fetch(${raw})`);
          }
        } catch {
          urlHits.push(`${relPath}: unparseable fetch(${raw})`);
        }
      }

      for (const [, raw] of text.matchAll(/<script\b[^>]*\bsrc\s*=\s*['"]([^'"]+)['"]/gi)) {
        if (/^(?:https?:|wss?:)?\/\//i.test(raw)) {
          urlHits.push(`${relPath}: external <script src="${raw}">`);
        }
      }

      for (const [tag] of text.matchAll(/<link\b[^>]*>/gi)) {
        if (!/\brel\s*=\s*['"]stylesheet['"]/i.test(tag)) continue;
        const hrefMatch = tag.match(/\bhref\s*=\s*['"]([^'"]+)['"]/i);
        if (hrefMatch && /^(?:https?:|wss?:)?\/\//i.test(hrefMatch[1])) {
          urlHits.push(`${relPath}: external stylesheet <link href="${hrefMatch[1]}">`);
        }
      }

      for (const [protoRel] of text.matchAll(/(?:href|src|action)\s*=\s*['"](\/\/[^'"]+)['"]/gi)) {
        urlHits.push(`${relPath}: protocol-relative attribute ${protoRel}`);
      }

      for (const [wsUrl] of text.matchAll(/\bwss?:\/\/[^\s'"`<>)]+/gi)) {
        urlHits.push(`${relPath}: disallowed WebSocket URL ${wsUrl}`);
      }

      // General URL allowlist check across adopter text files
      const stripped = text.replace(/\/\*[\s\S]*?\*\//g, '');
      for (const [raw] of stripped.matchAll(/\bhttps?:\/\/[a-z0-9.-]+(?::\d+)?(?:\/[^\s'"`<>)]*)?/gi)) {
        if (isAllowedNonRuntimeSchemaUrl(raw)) continue;
        // Skip regex pattern fragments such as https://github without a TLD or incomplete literals in code
        let u;
        try {
          u = new URL(raw);
        } catch {
          continue;
        }
        if (!u.hostname.includes('.') && u.hostname !== 'localhost') continue;
        if (!isAllowedHost(u.hostname)) {
          urlHits.push(`${relPath}: non-allowlisted URL ${raw}`);
        }
      }
    }
  }

  assert.deepEqual(termHits, [], `Banned third-party runtime terms found:\n${termHits.join('\n')}`);
  assert.deepEqual(urlHits, [], `Disallowed runtime/external URLs found:\n${urlHits.join('\n')}`);
});

test('templates/azure-static-pages/deploy-pages-swa.yml and README.md meet security and pinning invariants', () => {
  const wf = read('templates/azure-static-pages/deploy-pages-swa.yml');
  assert.match(wf, /uses:\s*Azure\/static-web-apps-deploy@4d27395796ac319302594769cfe812bd207490b1\s*#\s*v1/);
  assert.match(wf, /uses:\s*actions\/checkout@[0-9a-f]{40}\s*#\s*v/);
  assert.match(wf, /uses:\s*actions\/setup-node@[0-9a-f]{40}\s*#\s*v/);
  assert.match(wf, /uses:\s*azure\/login@[0-9a-f]{40}\s*#\s*v/);
  assert.doesNotMatch(wf, /\bnpx\b/);
  assert.doesNotMatch(wf, /\bpull_request(_target)?\b/);
  assert.match(wf, /\bset -euo pipefail\b/);
  assert.match(wf, /::add-mask::/);
  assert.match(wf, /output_location:\s*''/);
  assert.match(wf, /skip_api_build:\s*true/);
  assert.match(wf, /skip_app_build:\s*true/);
  assert.match(wf, /persist-credentials:\s*false/);
  assert.match(wf, /build-offline-archive\.mjs/);
  assert.match(wf, /AVD_OPS_APP_ORIGIN/);
  assert.match(wf, /scripts\/site\/apply-shell\.mjs/);
  assert.match(wf, /timeout-minutes:\s*\d+/);

  const readme = read('templates/azure-static-pages/README.md');
  assert.doesNotMatch(readme, /@latest\b/);
  const codeBlocks = [...readme.matchAll(/```[a-z]*\r?\n([\s\S]*?)```/gi)].map((m) => m[1]);
  assert.ok(codeBlocks.length >= 1, 'README.md includes deploy command snippet');
  for (const block of codeBlocks) {
    assert.doesNotMatch(block, /--deployment-token\b/, 'CLI snippet must not pass --deployment-token in argv');
  }
  assert.match(readme, /\bSWA_CLI_DEPLOYMENT_TOKEN\b/);
  assert.match(readme, /\bSWA_ENABLE_LINECHECK_API\b/);
  assert.match(readme, /0080-adopter-azure-github-only-boundary\.md/);
});

test('templates/azure-static-pages/staticwebapp.config.json enforces ordered routes, strict CSP, and zero /api/* header rules', () => {
  const cfg = JSON.parse(read('templates/azure-static-pages/staticwebapp.config.json'));
  assert.equal(cfg.platform?.apiRuntime, 'node:22');
  assert.equal(cfg.trailingSlash, 'always');
  assert.match(cfg.globalHeaders?.['Content-Security-Policy'] || '', /\bframe-ancestors 'none'/);

  const routes = cfg.routes || [];
  const idxOf = (pattern) => routes.findIndex((r) => r.route === pattern);
  const stepsIdx = idxOf('/linecheck/steps');
  const stepsWildIdx = idxOf('/linecheck/steps/*');
  const linecheckIdx = idxOf('/linecheck');
  const linecheckWildIdx = idxOf('/linecheck/*');
  assert.ok(stepsIdx !== -1 && stepsWildIdx !== -1, '/linecheck/steps routes present');
  assert.ok(linecheckIdx !== -1 && linecheckWildIdx !== -1, '/linecheck routes present');
  assert.ok(stepsIdx < linecheckWildIdx && stepsWildIdx < linecheckWildIdx, '/linecheck/steps ordered before /linecheck/*');

  for (const routeName of ['/deploy', '/deploy/*', '/linecheck', '/linecheck/*', '/linecheck/steps', '/linecheck/steps/*', '/customizer', '/customizer/*']) {
    const entry = routes.find((r) => r.route === routeName);
    assert.ok(entry, `missing route ${routeName}`);
    assert.match(entry.headers?.['Content-Security-Policy'] || '', /\bframe-ancestors 'none'/, `${routeName}: frame-ancestors 'none'`);
  }
  for (const routeName of ['/deploy', '/deploy/*', '/customizer', '/customizer/*']) {
    const entry = routes.find((r) => r.route === routeName);
    assert.match(entry.headers?.['Content-Security-Policy'] || '', /\bconnect-src 'none'/, `${routeName}: connect-src 'none'`);
  }
  assert.equal(routes.some((r) => String(r.route || '').startsWith('/api')), false, 'zero header-setting rules on /api/*');

  for (const ext of ['.json', '.md', '.woff2', '.svg', '.zip']) {
    assert.ok(cfg.mimeTypes?.[ext], `missing mimeTypes[${ext}]`);
  }
});

test('templates/azure-static-pages/api/shared/probe.js enforces same-origin default, LINECHECK_ALLOWED_ORIGIN validation, headers, 405, and 413', async () => {
  const { handleProbeRequest, parseAllowedOrigin, MAX_SINK_BYTES } = require('../templates/azure-static-pages/api/shared/probe.js');

  assert.equal(parseAllowedOrigin(undefined), null);
  assert.equal(parseAllowedOrigin('*'), null);
  assert.equal(parseAllowedOrigin('http://adopter.example'), null);
  assert.equal(parseAllowedOrigin('https://adopter.example/'), null);
  assert.equal(parseAllowedOrigin('https://adopter.example/path'), null);
  assert.equal(parseAllowedOrigin('https://user:pass@adopter.example'), null);
  assert.equal(parseAllowedOrigin('https://adopter.example'), 'https://adopter.example');

  const expectedSecurityHeaders = {
    'Timing-Allow-Origin': '*',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'Strict-Transport-Security': 'max-age=31536000',
  };

  // Same-origin default across status codes: 200, 204, 400, 404, 405, 413, 500
  const throwingReq = { get url() { throw new Error('boom'); } };
  const cases = [
    ['200 echo', new Request('https://contoso.azurestaticapps.net/api/echo', { method: 'GET' }), 200],
    ['204 options', new Request('https://contoso.azurestaticapps.net/api/sink', { method: 'OPTIONS' }), 204],
    ['400 cross-site', new Request('https://contoso.azurestaticapps.net/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream', 'Sec-Fetch-Site': 'cross-site' },
      body: new Uint8Array(4),
    }), 400],
    ['400 wrong content-type', new Request('https://contoso.azurestaticapps.net/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain' },
      body: 'hi',
    }), 400],
    ['404 unknown path', new Request('https://contoso.azurestaticapps.net/api/unknown', { method: 'GET' }), 404],
    ['405 wrong method echo', new Request('https://contoso.azurestaticapps.net/api/echo', { method: 'POST' }), 405],
    ['405 wrong method sink', new Request('https://contoso.azurestaticapps.net/api/sink', { method: 'GET' }), 405],
    ['413 over max bytes', new Request('https://contoso.azurestaticapps.net/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream', 'Content-Length': String(MAX_SINK_BYTES + 1) },
      body: new Uint8Array(8),
    }), 413],
    ['500 internal error', throwingReq, 500],
  ];

  for (const [label, req, expectedStatus] of cases) {
    const res = await handleProbeRequest(req, { allowedOrigin: undefined });
    assert.equal(res.status, expectedStatus, `${label}: status`);
    assert.equal(res.headers.get('Access-Control-Allow-Origin'), null, `${label}: default CORS omitted`);
    assert.equal(res.headers.get('Access-Control-Allow-Methods'), null, `${label}: default ACA-Methods omitted`);
    assert.equal(res.headers.get('Access-Control-Allow-Headers'), null, `${label}: default ACA-Headers omitted`);
    for (const [k, v] of Object.entries(expectedSecurityHeaders)) {
      assert.equal(res.headers.get(k), v, `${label}: header ${k}`);
    }
    if (expectedStatus === 405) {
      assert.ok(res.headers.get('Allow'), `${label}: Allow header present on 405`);
    }
  }

  // Valid LINECHECK_ALLOWED_ORIGIN emits CORS + Vary: Origin and never Access-Control-Allow-Credentials
  const corsRes = await handleProbeRequest(
    new Request('https://contoso.azurestaticapps.net/api/echo', { method: 'GET' }),
    { allowedOrigin: 'https://adopter.example' },
  );
  assert.equal(corsRes.status, 200);
  assert.equal(corsRes.headers.get('Access-Control-Allow-Origin'), 'https://adopter.example');
  assert.equal(corsRes.headers.get('Vary'), 'Origin');
  assert.equal(corsRes.headers.get('Access-Control-Allow-Credentials'), null);

  // Content-Type: application/octet-stream remains enforced even when LINECHECK_ALLOWED_ORIGIN is set
  const corsBadTypeRes = await handleProbeRequest(
    new Request('https://contoso.azurestaticapps.net/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain' },
      body: 'hi',
    }),
    { allowedOrigin: 'https://adopter.example' },
  );
  assert.equal(corsBadTypeRes.status, 400);
  assert.equal((await corsBadTypeRes.json()).error, 'unsupported-content-type');
  assert.equal(corsBadTypeRes.headers.get('Access-Control-Allow-Origin'), 'https://adopter.example');
  assert.equal(corsBadTypeRes.headers.get('Vary'), 'Origin');
  for (const [k, v] of Object.entries(expectedSecurityHeaders)) {
    assert.equal(corsBadTypeRes.headers.get(k), v, `cors bad-type: header ${k}`);
  }

  // Valid cross-site octet-stream POST is allowed when LINECHECK_ALLOWED_ORIGIN is configured
  const corsCrossSiteOkRes = await handleProbeRequest(
    new Request('https://contoso.azurestaticapps.net/api/sink', {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream', 'Sec-Fetch-Site': 'cross-site' },
      body: new Uint8Array(6),
    }),
    { allowedOrigin: 'https://adopter.example' },
  );
  assert.equal(corsCrossSiteOkRes.status, 200);
  assert.equal((await corsCrossSiteOkRes.json()).ok, true);
  assert.equal(corsCrossSiteOkRes.headers.get('Access-Control-Allow-Origin'), 'https://adopter.example');
  assert.equal(corsCrossSiteOkRes.headers.get('Vary'), 'Origin');
});

test('applyShell rewrites site/customizer/index.html portal links when AVD_OPS_APP_ORIGIN is set', async () => {
  const { applyShell } = await import('../scripts/site/apply-shell.mjs');
  const prev = process.env.AVD_OPS_APP_ORIGIN;
  process.env.AVD_OPS_APP_ORIGIN = 'https://portal.contoso.example';
  try {
    const rewritten = applyShell(read('site/customizer/index.html'), 'customizer/index.html');
    assert.match(rewritten, /href="https:\/\/portal\.contoso\.example\/workbench\/"/);
    assert.match(rewritten, /href="https:\/\/portal\.contoso\.example\/interrogate\/"/);
    assert.match(rewritten, /href="https:\/\/portal\.contoso\.example\/benchmark\/"/);
    assert.doesNotMatch(rewritten, /https:\/\/avd-ops\.app\b/);
  } finally {
    if (prev === undefined) delete process.env.AVD_OPS_APP_ORIGIN;
    else process.env.AVD_OPS_APP_ORIGIN = prev;
  }
});

test('site/customizer/index.html hygiene and pure Brand v3 on site/index.html and site/design/index.html', () => {
  const customizerHtml = read('site/customizer/index.html');
  assert.match(
    customizerHtml,
    /<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'">/,
  );
  assert.match(customizerHtml, /id="customizer-panel"/);
  assert.match(customizerHtml, /<script type="module" src="\.\.\/assets\/customizer\.js"><\/script>/);
  assert.match(customizerHtml, /id="cust-mark-file"[^>]*accept="[^"]*image\/png[^"]*image\/webp[^"]*image\/jpeg/);
  assert.doesNotMatch(customizerHtml, /<style\b|\sstyle="|\son[a-z]+\s*=|<pre\b/i);

  for (const rel of ['site/index.html', 'site/design/index.html']) {
    const html = read(rel);
    assert.doesNotMatch(html, /class="iconbtn customize"/, `${rel}: pure Brand v3`);
    assert.doesNotMatch(html, /id="customizer-panel"/, `${rel}: pure Brand v3`);
  }
});

test('site/linecheck/app.js points REPO_URL to avd-ops/avd-ops rather than archived avd-linecheck', () => {
  const appJs = read('site/linecheck/app.js');
  assert.doesNotMatch(appJs, /avd-ops\/avd-linecheck/i);
  assert.match(appJs, /REPO_URL\s*=\s*'https:\/\/github\.com\/avd-ops\/avd-ops'/);
});
