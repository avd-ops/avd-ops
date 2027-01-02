import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { PORTAL_ROUTES, hasUnsafeRawPath, resolveTarget } from '../src/routes.mjs';
import { renderHubHtml } from '../src/hub.mjs';
import { ASSET_MINIMAL_CSP, BENCHMARK_CSP, DEPLOY_CSP, HUB_CSP, HUB_CUSTOMIZER_CSP, INTAKE_CSP, INTERROGATE_CSP, SRI_ASSET_CACHE_CONTROL, WORKBENCH_CSP, enforceFrameAncestorsNone, handleRequest, isZoneAPath, rewriteAssetRefs, rewriteInspectAssetRefs } from '../src/index.mjs';
import { prefersMarkdown } from '../src/agent.mjs';
import { DISCLAIMER } from '../../../scripts/site/disclaimer.mjs';

test('resolveTarget routes root to hub and portal prefixes to upstreams', () => {
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/')), { kind: 'hub' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/index.html')), { kind: 'hub' });
  assert.ok(!PORTAL_ROUTES.some((r) => r.prefix === '/deploy'));
  assert.ok(!PORTAL_ROUTES.some((r) => r.prefix === '/assess'));
  assert.ok(!PORTAL_ROUTES.some((r) => r.prefix === '/status'));
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy')), {
    kind: 'redirect',
    location: '/deploy/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy?demo=1')), {
    kind: 'redirect',
    location: '/deploy/?demo=1',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy/')), {
    kind: 'proxy',
    zone: 'A',
    targetUrl: 'https://avd-ops.dev/deploy/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy/federalavd-deploy-offline.zip?v=1')), {
    kind: 'proxy',
    zone: 'A',
    targetUrl: 'https://avd-ops.dev/deploy/federalavd-deploy-offline.zip?v=1'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess')), {
    kind: 'redirect',
    location: '/assess/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess/')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/portal/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess/app.js?v=1')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/portal/app.js?v=1'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/status')), {
    kind: 'redirect',
    location: '/status/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/status/')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/status/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/status/status.js')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/status/status.js'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/intake')), { kind: 'redirect', location: '/intake/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/intake/interrogate-core.mjs')), {
    kind: 'proxy',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/interrogate/interrogate-core.mjs'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/interrogate')), {
    kind: 'redirect',
    location: '/intake/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/interrogate/')), {
    kind: 'redirect',
    location: '/intake/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/interrogate/interrogate-core.js?v=1')), {
    kind: 'redirect',
    location: '/intake/interrogate-core.js?v=1',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/interrogate/')), {
    kind: 'redirect',
    location: 'https://avd-ops.app/intake/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/interrogate/foo')), {
    kind: 'redirect',
    location: 'https://avd-ops.app/intake/foo',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/intake/')), {
    kind: 'redirect',
    location: 'https://avd-ops.app/intake/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assets/avd-ops.css')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.dev/assets/avd-ops.css'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/customizer')), { kind: 'redirect', location: '/customizer/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/customizer/')), { kind: 'customizer' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench')), {
    kind: 'redirect',
    location: 'https://workbench.avd-ops.app/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/')), {
    kind: 'redirect',
    location: 'https://workbench.avd-ops.app/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/deploy')), {
    kind: 'redirect',
    location: '/deploy/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/deploy/')), {
    kind: 'redirect',
    location: '/deploy/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/assess')), {
    kind: 'redirect',
    location: '/assess/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/assess/')), {
    kind: 'redirect',
    location: '/assess/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/assess/assess-core.js')), {
    kind: 'redirect',
    location: '/assess/assess-core.js',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/status')), {
    kind: 'redirect',
    location: '/status/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/status/')), {
    kind: 'redirect',
    location: '/status/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/workbench/status/status.js')), {
    kind: 'redirect',
    location: '/status/status.js',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assistant')), {
    kind: 'redirect',
    location: 'https://workbench.avd-ops.app/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assistant/')), {
    kind: 'redirect',
    location: 'https://workbench.avd-ops.app/',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assistant/app.js?v=1')), {
    kind: 'redirect',
    location: 'https://workbench.avd-ops.app/app.js?v=1',
    status: 301
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/')), {
    kind: 'proxy',
    zone: 'B',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/workbench/'
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/app.js')), {
    kind: 'proxy',
    zone: 'B',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/workbench/app.js'
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/deploy/')), {
    kind: 'redirect',
    location: 'https://avd-ops.app/deploy/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/assess/app.js')), {
    kind: 'redirect',
    location: 'https://avd-ops.app/assess/app.js',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/migrate')), {
    kind: 'redirect',
    location: 'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/benchmark')), { kind: 'redirect', location: '/benchmark/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/benchmark/profile')), {
    kind: 'proxy',
    rewriteAssetPrefix: '/toolkit-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/benchmark/profile'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/linecheck')), { kind: 'redirect', location: '/linecheck/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/linecheck/')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.dev/linecheck/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/robots.txt')), { kind: 'robots' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/sitemap.xml')), { kind: 'sitemap' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/llms.txt')), { kind: 'llms' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/index.md')), { kind: 'hub_md' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/customizer/index.md')), { kind: 'customizer_md' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/.well-known/agent-skills/index.json')), { kind: 'agent_skills_index' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md')), { kind: 'agent_skill_md' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/.well-known/ai-catalog.json')), { kind: 'ai_catalog' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/.well-known/ard.json')), { kind: 'ai_catalog' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/.well-known/workbench-deploy-manifest.json')), { kind: 'workbench_manifest' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/unknown')), { kind: 'not_found' });
});

test('handleRequest enforces read-only methods, strips cookies, and serves the hub', async () => {
  const postRes = await handleRequest(new Request('https://avd-ops.app/deploy/', { method: 'POST' }));
  assert.equal(postRes.status, 405);
  assert.equal(postRes.headers.get('allow'), 'GET, HEAD');

  const hubRes = await handleRequest(new Request('https://avd-ops.app/'));
  assert.equal(hubRes.status, 200);
  const html = await hubRes.text();
  assert.match(html, /https:\/\/avd-ops\.dev\//);
  for (const r of PORTAL_ROUTES) {
    const expectedHref = r.origin ? `${r.origin}/` : `${r.prefix}/`;
    assert.ok(html.includes(`href="${expectedHref}"`), `hub links ${expectedHref}`);
  }

  const custRes = await handleRequest(new Request('https://avd-ops.app/customizer/'));
  assert.equal(custRes.status, 200);
  const custHtml = await custRes.text();
  assert.match(custHtml, /id="customizer-panel"/);
  for (const phrase of [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.demoNote]) {
    assert.ok(html.includes(phrase), `hub HTML missing ${phrase}`);
    assert.ok(custHtml.includes(phrase), `customizer HTML missing ${phrase}`);
  }

  const EXPECTED_DEPLOY_CSP =
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";
  assert.equal(DEPLOY_CSP, EXPECTED_DEPLOY_CSP);

  const expectedSwitcher =
    '<nav class="switcher" aria-label="avd-ops tools"><a href="https://avd-ops.dev/">Docs</a><a href="https://workbench.avd-ops.app/">Workbench</a><a href="/intake/">Intake</a><a href="/benchmark/">Benchmark</a><a href="https://avd-ops.dev/blog/index.html">Blog</a></nav>';
  assert.ok(html.includes(expectedSwitcher), 'hub HTML 5-tab switcher');
  assert.ok(custHtml.includes(expectedSwitcher), 'customizer HTML 5-tab switcher');

  const proxyRes = await handleRequest(
    new Request('https://avd-ops.app/deploy/'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.dev/deploy/');
      return new Response('ok', {
        status: 200,
        headers: { 'content-type': 'text/html', 'set-cookie': 'secret=1', 'service-worker-allowed': '/' }
      });
    }
  );
  assert.equal(proxyRes.status, 200);
  assert.equal(proxyRes.headers.get('set-cookie'), null);
  assert.equal(proxyRes.headers.get('service-worker-allowed'), null);
  assert.equal(proxyRes.headers.get('x-avd-ops-demo'), 'static-sample');
  assert.equal(proxyRes.headers.get('referrer-policy'), 'no-referrer');
  assert.equal(proxyRes.headers.get('content-security-policy'), EXPECTED_DEPLOY_CSP);
  assert.equal(await proxyRes.text(), 'ok');

  for (const [reqUrl, expectedLocation] of [
    ['https://avd-ops.app/deploy', 'https://avd-ops.app/deploy/'],
    ['https://avd-ops.app/workbench/deploy', 'https://avd-ops.app/deploy/'],
    ['https://avd-ops.app/workbench/deploy/', 'https://avd-ops.app/deploy/'],
    ['https://avd-ops.app/workbench/deploy/deploy-page.js?v=1', 'https://avd-ops.app/deploy/deploy-page.js?v=1'],
    ['https://avd-ops.app/assess', 'https://avd-ops.app/assess/'],
    ['https://avd-ops.app/workbench/assess', 'https://avd-ops.app/assess/'],
    ['https://avd-ops.app/workbench/assess/', 'https://avd-ops.app/assess/'],
    ['https://avd-ops.app/workbench/assess/app.js?v=1', 'https://avd-ops.app/assess/app.js?v=1'],
    ['https://avd-ops.app/status', 'https://avd-ops.app/status/'],
    ['https://avd-ops.app/workbench/status', 'https://avd-ops.app/status/'],
    ['https://avd-ops.app/workbench/status/', 'https://avd-ops.app/status/'],
    ['https://avd-ops.app/workbench/status/status.js', 'https://avd-ops.app/status/status.js'],
    ['https://workbench.avd-ops.app/deploy/', 'https://avd-ops.app/deploy/'],
    ['https://workbench.avd-ops.app/assess/', 'https://avd-ops.app/assess/'],
    ['https://workbench.avd-ops.app/status/', 'https://avd-ops.app/status/']
  ]) {
    const redirRes = await handleRequest(new Request(reqUrl));
    assert.equal(redirRes.status, 301, reqUrl);
    assert.equal(redirRes.headers.get('location'), expectedLocation, reqUrl);
    assert.equal(redirRes.headers.get('cache-control'), 'public, max-age=86400', reqUrl);
    assert.equal(redirRes.headers.get('x-content-type-options'), 'nosniff', reqUrl);
    assert.equal(redirRes.headers.get('referrer-policy'), 'no-referrer', reqUrl);
    assert.match(redirRes.headers.get('permissions-policy') || '', /camera=\(\)/, reqUrl);
    assert.equal(redirRes.headers.get('content-security-policy'), EXPECTED_DEPLOY_CSP, reqUrl);
    assert.equal(redirRes.headers.get('content-security-policy-report-only'), null, reqUrl);
  }

  // CSP-preserving rollback invariant (ADR 0055): /deploy*, /assess*, and /status* remain Zone A paths.
  assert.equal(isZoneAPath('/deploy/'), true);
  assert.equal(isZoneAPath('/assess/'), true);
  assert.equal(isZoneAPath('/status/'), true);

  const intRes = await handleRequest(
    new Request('https://avd-ops.app/intake/'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.github.io/avd-inspect/interrogate/');
      return new Response('ok', { status: 200, headers: { 'content-type': 'text/html' } });
    }
  );
  assert.equal(intRes.headers.get('referrer-policy'), 'no-referrer');
  assert.equal(intRes.headers.get('content-security-policy-report-only'), null);
  assert.equal(intRes.headers.get('content-security-policy'), INTAKE_CSP);
  assert.equal(INTERROGATE_CSP, INTAKE_CSP);

  for (const [reqUrl, expectedLocation] of [
    ['https://avd-ops.app/interrogate', 'https://avd-ops.app/intake/'],
    ['https://avd-ops.app/interrogate/', 'https://avd-ops.app/intake/'],
    ['https://avd-ops.app/interrogate/interrogate-core.js?v=1', 'https://avd-ops.app/intake/interrogate-core.js?v=1'],
    ['https://workbench.avd-ops.app/interrogate/', 'https://avd-ops.app/intake/'],
    ['https://workbench.avd-ops.app/interrogate/foo', 'https://avd-ops.app/intake/foo']
  ]) {
    const redirRes = await handleRequest(new Request(reqUrl));
    assert.equal(redirRes.status, 301, reqUrl);
    assert.equal(redirRes.headers.get('location'), expectedLocation, reqUrl);
    assert.equal(redirRes.headers.get('cache-control'), 'public, max-age=86400', reqUrl);
  }

  const assistantNoSlashRes = await handleRequest(new Request('https://avd-ops.app/assistant'));
  assert.equal(assistantNoSlashRes.status, 301);
  assert.equal(assistantNoSlashRes.headers.get('location'), 'https://workbench.avd-ops.app/');
  assert.equal(assistantNoSlashRes.headers.get('cache-control'), 'public, max-age=86400');

  const assistantRes = await handleRequest(new Request('https://avd-ops.app/assistant/'));
  assert.equal(assistantRes.status, 301);
  assert.equal(assistantRes.headers.get('location'), 'https://workbench.avd-ops.app/');
  assert.equal(assistantRes.headers.get('cache-control'), 'public, max-age=86400');

  const assistantSubRes = await handleRequest(new Request('https://avd-ops.app/assistant/app.js?v=1'));
  assert.equal(assistantSubRes.status, 301);
  assert.equal(assistantSubRes.headers.get('location'), 'https://workbench.avd-ops.app/app.js?v=1');
  assert.equal(assistantSubRes.headers.get('cache-control'), 'public, max-age=86400');

  const migrateNoSlashRes = await handleRequest(new Request('https://avd-ops.app/migrate'));
  assert.equal(migrateNoSlashRes.status, 301);

  const migrateRes = await handleRequest(new Request('https://avd-ops.app/migrate/'));
  assert.equal(migrateRes.status, 301);
  assert.equal(
    migrateRes.headers.get('location'),
    'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
  );
});

test('workbench.avd-ops.app enforces Zone B CSP Level 3 and Zone A origins enforce Zone A CSP', async () => {
  const res = await handleRequest(
    new Request('https://workbench.avd-ops.app/'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.github.io/avd-toolkit/workbench/');
      return new Response('ok', {
        status: 200,
        headers: {
          'content-type': 'text/html',
          'content-security-policy': "default-src 'unsafe-inline' *",
          'content-security-policy-report-only': "default-src *",
          'service-worker-allowed': '/',
          'referrer-policy': 'unsafe-url',
          'set-cookie': 'session=leak'
        }
      });
    }
  );
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('set-cookie'), null);
  assert.equal(res.headers.get('service-worker-allowed'), null);
  assert.equal(res.headers.get('content-security-policy-report-only'), null);
  assert.equal(res.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(res.headers.get('referrer-policy'), 'no-referrer');
  assert.ok(res.headers.get('permissions-policy'));
  assert.match(res.headers.get('permissions-policy') || '', /camera=\(\)/);

  const csp = res.headers.get('content-security-policy') || '';
  for (const directive of [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "connect-src 'self'",
    "img-src 'self'",
    "font-src 'self'",
    "worker-src 'self'",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "require-trusted-types-for 'script'",
    'trusted-types default'
  ]) {
    assert.ok(csp.includes(directive), `missing CSP directive: ${directive}`);
  }
  assert.doesNotMatch(csp, /unsafe-inline|\*|data:/);

  for (const req of [
    new Request('https://workbench.avd-ops.app/app.js'),
    new Request('https://workbench.avd-ops.app/', { method: 'HEAD' })
  ]) {
    const subRes = await handleRequest(
      req,
      async () => new Response('/* body */', {
        status: 200,
        headers: {
          'content-type': 'text/javascript',
          'service-worker-allowed': '/',
          'content-security-policy': "default-src *",
          'content-security-policy-report-only': "default-src *"
        }
      })
    );
    assert.equal(subRes.status, 200);
    assert.equal(subRes.headers.get('service-worker-allowed'), null);
    assert.equal(subRes.headers.get('content-security-policy-report-only'), null);
    assert.equal(subRes.headers.get('referrer-policy'), 'no-referrer');
    assert.equal(subRes.headers.get('x-content-type-options'), 'nosniff');
    assert.ok(subRes.headers.get('permissions-policy'));
    assert.equal(subRes.headers.get('content-security-policy'), csp);
  }

  for (const [reqUrl, expectedUpstream] of [
    ['https://avd-ops.app/deploy/', 'https://avd-ops.dev/deploy/'],
    ['https://avd-ops.app/deploy/federalavd-deploy-offline.zip', 'https://avd-ops.dev/deploy/federalavd-deploy-offline.zip'],
    ['https://avd-ops.app/assess/', 'https://avd-ops.github.io/avd-inspect/portal/'],
    ['https://avd-ops.app/assess/assess-core.js', 'https://avd-ops.github.io/avd-inspect/portal/assess-core.js'],
    ['https://avd-ops.app/status/', 'https://avd-ops.github.io/avd-inspect/status/'],
    ['https://avd-ops.app/status/status.js', 'https://avd-ops.github.io/avd-inspect/status/status.js']
  ]) {
    const depRes = await handleRequest(
      new Request(reqUrl),
      async (targetUrl) => {
        assert.equal(targetUrl, expectedUpstream);
        return new Response('ok', {
          status: 200,
          headers: {
            'content-type': 'text/html',
            'set-cookie': 'leak=1',
            'content-security-policy': "default-src *",
            'content-security-policy-report-only': "default-src *"
          }
        });
      }
    );
    assert.equal(depRes.status, 200);
    assert.equal(depRes.headers.get('set-cookie'), null);
    assert.equal(depRes.headers.get('content-security-policy-report-only'), null);
    assert.equal(depRes.headers.get('referrer-policy'), 'no-referrer');
    assert.equal(depRes.headers.get('x-content-type-options'), 'nosniff');
    assert.match(depRes.headers.get('permissions-policy') || '', /camera=\(\)/);
    const depCsp = depRes.headers.get('content-security-policy') || '';
    assert.equal(depCsp, DEPLOY_CSP);
    assert.match(depCsp, /form-action 'none'/);
    assert.match(depCsp, /default-src 'none'/);
    assert.match(depCsp, /connect-src 'none'/);
    assert.match(depCsp, /frame-ancestors 'none'/);
    assert.doesNotMatch(depCsp, /require-trusted-types-for|unsafe-inline/);
  }

  const manifestRes = await handleRequest(new Request('https://avd-ops.app/.well-known/workbench-deploy-manifest.json'));
  assert.equal(manifestRes.status, 200);
  assert.equal(manifestRes.headers.get('access-control-allow-origin'), '*');
  const manifest = await manifestRes.json();
  assert.equal(manifest.schemaVersion, 'workbench-deploy-manifest/v1');
  assert.equal(manifest.tier, 0);
  assert.equal(manifest.trustZone, 'A+B');
  assert.equal(manifest.canonicalOrigin, 'https://avd-ops.app');
  assert.equal(manifest.workbenchOrigin, 'https://workbench.avd-ops.app');
  assert.deepEqual(manifest.soakRedirects, []);
  assert.deepEqual(manifest.permanentRedirects, [
    { from: '/assistant/*', to: 'https://workbench.avd-ops.app/*', status: 301 },
    { from: '/workbench/*', to: 'https://workbench.avd-ops.app/*', status: 301 },
    { from: '/workbench/deploy/*', to: '/deploy/*', status: 301 },
    { from: '/workbench/assess/*', to: '/assess/*', status: 301 },
    { from: '/workbench/status/*', to: '/status/*', status: 301 }
  ]);
  assert.deepEqual(manifest.cspProfiles.zoneA.routes, ['/deploy/*', '/assess/*', '/status/*']);
  assert.equal(manifest.cspProfiles.zoneA.contentSecurityPolicy, DEPLOY_CSP);
  assert.deepEqual(manifest.cspProfiles.zoneB.routes, ['https://workbench.avd-ops.app/*']);
  assert.equal(manifest.cspProfiles.zoneB.contentSecurityPolicy, WORKBENCH_CSP);
  assert.equal(manifest.cspProfiles.zoneB.contentSecurityPolicy, csp);

  const wranglerCfg = JSON.parse(readFileSync(new URL('../wrangler.jsonc', import.meta.url), 'utf8'));
  assert.equal('run_worker_first' in wranglerCfg, false);
  assert.equal('assets' in wranglerCfg, false);
  assert.ok(wranglerCfg.routes.some((r) => r.pattern === 'workbench.avd-ops.app/*'));
});

test('H1 pre-routing raw-URL guard fails closed with HTTP 400 on percent-encoded control prefixes and traversal', async () => {
  const blockedUrls = [
    'https://avd-ops.app/workbench/%61ssess/index.html',
    'https://avd-ops.app/workbench/%73tatus/index.html',
    'https://avd-ops.app/workbench/%64eploy/index.html',
    'https://avd-ops.app/workbench/%ZZ',
    'https://avd-ops.app/workbench/%2561ssess/index.html',
    'https://avd-ops.app/assess/%00',
    'https://avd-ops.app/status/foo%5cbar',
    'https://avd-ops.app/deploy/..%2Fsecret',
    'https://avd-ops.app/%77orkbench/assess/',
    'https://workbench.avd-ops.app/workbench//evil.com',
    'https://workbench.avd-ops.app/workbench/%2f/evil.com',
    'https://workbench.avd-ops.app/workbench/%2f%2fevil.com'
  ];
  for (const rawUrl of blockedUrls) {
    assert.equal(hasUnsafeRawPath(rawUrl), true, `hasUnsafeRawPath(${rawUrl})`);
    let fetched = false;
    const res = await handleRequest(
      new Request(rawUrl),
      async () => {
        fetched = true;
        return new Response('should not reach upstream');
      }
    );
    assert.equal(fetched, false, `upstream must not be fetched for ${rawUrl}`);
    assert.equal(res.status, 400, rawUrl);
    assert.equal(res.headers.get('location'), null, rawUrl);
    assert.equal(res.headers.get('cache-control'), 'no-store', rawUrl);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff', rawUrl);
    assert.equal(res.headers.get('content-security-policy'), DEPLOY_CSP, rawUrl);
    assert.equal(res.headers.get('referrer-policy'), 'no-referrer', rawUrl);
  }

  // Defense-in-depth: direct resolveTarget on //evil.com never emits a protocol-relative or cross-origin redirect.
  const directEvil = resolveTarget(new URL('https://workbench.avd-ops.app/workbench//evil.com'));
  assert.equal(directEvil.kind, 'redirect');
  assert.equal(directEvil.location, '/evil.com');
  assert.equal(new URL(directEvil.location, 'https://workbench.avd-ops.app').origin, 'https://workbench.avd-ops.app');

  // Case-insensitive Zone A routing: uppercase /DEPLOY/ on workbench.avd-ops.app redirects to Zone A with DEPLOY_CSP (never WORKBENCH_CSP).
  for (const [reqUrl, expectedLoc] of [
    ['https://workbench.avd-ops.app/DEPLOY/', 'https://avd-ops.app/deploy/'],
    ['https://workbench.avd-ops.app/DEPLOY/app.js', 'https://avd-ops.app/deploy/app.js'],
    ['https://workbench.avd-ops.app/ASSESS/', 'https://avd-ops.app/assess/'],
    ['https://workbench.avd-ops.app/STATUS/', 'https://avd-ops.app/status/'],
    ['https://workbench.avd-ops.app/WORKBENCH/DEPLOY/', 'https://avd-ops.app/deploy/']
  ]) {
    let fetched = false;
    const res = await handleRequest(new Request(reqUrl), async () => {
      fetched = true;
      return new Response('should not reach upstream');
    });
    assert.equal(fetched, false, reqUrl);
    assert.equal(res.status, 301, reqUrl);
    assert.equal(res.headers.get('location'), expectedLoc, reqUrl);
    assert.equal(res.headers.get('content-security-policy'), DEPLOY_CSP, reqUrl);
  }

  for (const rawTraversal of [
    'https://avd-ops.app/workbench/../assess/',
    'https://avd-ops.app/workbench\\assess/',
    'https://avd-ops.app/assess/..',
    'https://avd-ops.app/deploy/%2e%2e/index.html'
  ]) {
    assert.equal(hasUnsafeRawPath(rawTraversal), true, `hasUnsafeRawPath(${rawTraversal})`);
    const res = await handleRequest({ method: 'GET', url: rawTraversal, headers: new Headers() });
    assert.equal(res.status, 400, rawTraversal);
    assert.equal(res.headers.get('cache-control'), 'no-store', rawTraversal);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff', rawTraversal);
    assert.equal(res.headers.get('content-security-policy'), DEPLOY_CSP, rawTraversal);
  }

  // Legitimate percent-encoded query strings remain allowed.
  assert.equal(hasUnsafeRawPath('https://avd-ops.app/workbench/assess?note=hello%20world'), false);
  const queryRes = await handleRequest(new Request('https://avd-ops.app/workbench/assess?note=hello%20world'));
  assert.equal(queryRes.status, 301);
  assert.equal(queryRes.headers.get('location'), 'https://avd-ops.app/assess/?note=hello%20world');
});

test('renderHubHtml stays clean of inline styles and private banned terms', () => {
  const html = renderHubHtml();
  const { banned } = JSON.parse(readFileSync(new URL('../../../repos.json', import.meta.url), 'utf8'));
  const re = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  assert.match(html, /class="iconbtn customize"/);
  assert.match(html, /<script type="module" src="\/assets\/webmcp\.js"><\/script>/);
  assert.doesNotMatch(html, /<style|style="/);
  assert.doesNotMatch(html, re);
});

test('prefersMarkdown negotiates only explicit text/markdown with winning quality', () => {
  const req = (accept) => new Request('https://avd-ops.app/', { headers: accept ? { accept } : {} });
  assert.equal(prefersMarkdown(req('text/markdown')), true);
  assert.equal(prefersMarkdown(req('text/markdown, text/html;q=0.9')), true);
  assert.equal(prefersMarkdown(req('text/html,application/xhtml+xml,*/*;q=0.8')), false);
  assert.equal(prefersMarkdown(req('text/markdown;q=0, text/html')), false);
  assert.equal(prefersMarkdown(req('text/*')), false);
  assert.equal(prefersMarkdown(req('')), false);
});

test('agent-readiness endpoints serve valid headers, Markdown negotiation, digests, and ARD manifest', async () => {
  const hubHtml = await handleRequest(new Request('https://avd-ops.app/', { headers: { accept: 'text/html' } }));
  assert.equal(hubHtml.headers.get('vary'), 'Accept');
  assert.match(hubHtml.headers.get('link') || '', /rel="describedby"/);
  assert.match(hubHtml.headers.get('link') || '', /rel="ai-catalog"/);
  assert.match(hubHtml.headers.get('content-type') || '', /text\/html/);

  const hubMd = await handleRequest(new Request('https://avd-ops.app/', { headers: { accept: 'text/markdown' } }));
  assert.equal(hubMd.status, 200);
  assert.equal(hubMd.headers.get('vary'), 'Accept');
  assert.equal(hubMd.headers.get('content-type'), 'text/markdown; charset=utf-8');
  assert.match(hubMd.headers.get('link') || '', /rel="alternate"; type="text\/markdown"/);
  const hubMdText = await hubMd.text();
  assert.match(hubMdText, /# avd-ops public demo/);
  for (const phrase of [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.demoNote]) {
    assert.ok(hubMdText.includes(phrase), `hub Markdown missing ${phrase}`);
  }

  const hubMdFallback = await handleRequest(new Request('https://avd-ops.app/index.md'));
  assert.equal(hubMdFallback.status, 200);
  assert.equal(await hubMdFallback.text(), hubMdText);

  const custMd = await handleRequest(new Request('https://avd-ops.app/customizer/', { headers: { accept: 'text/markdown' } }));
  assert.equal(custMd.status, 200);
  assert.equal(custMd.headers.get('content-type'), 'text/markdown; charset=utf-8');
  assert.equal(custMd.headers.get('vary'), 'Accept');
  assert.match(await custMd.text(), /# Adopter Theme Customizer/);

  const robotsRes = await handleRequest(new Request('https://avd-ops.app/robots.txt'));
  const robots = await robotsRes.text();
  assert.match(robots, /^User-agent:\s*\*/m);
  assert.match(robots, /^Content-Signal:\s*ai-train=yes,\s*search=yes,\s*ai-input=yes$/m);
  assert.match(robots, /^Sitemap:\s*https:\/\/avd-ops\.app\/sitemap\.xml$/m);
  assert.match(robots, /^Agentmap:\s*https:\/\/avd-ops\.app\/\.well-known\/ai-catalog\.json$/m);

  const sitemap = await (await handleRequest(new Request('https://avd-ops.app/sitemap.xml'))).text();
  assert.match(sitemap, /<loc>https:\/\/avd-ops\.app\/<\/loc>/);
  for (const r of PORTAL_ROUTES) {
    if (r.origin) continue;
    assert.ok(sitemap.includes(`<loc>https://avd-ops.app${r.prefix}/</loc>`));
  }

  const llms = await (await handleRequest(new Request('https://avd-ops.app/llms.txt'))).text();
  assert.match(llms, /^# avd-ops public demo/);
  assert.ok(llms.includes('Base URL: https://avd-ops.app/'));
  assert.ok(llms.includes('https://avd-ops.dev/llms.txt'));

  const skillsRes = await handleRequest(new Request('https://avd-ops.app/.well-known/agent-skills/index.json'));
  assert.equal(skillsRes.headers.get('access-control-allow-origin'), '*');
  const skills = await skillsRes.json();
  assert.equal(skills.$schema, 'https://schemas.agentskills.io/discovery/0.2.0/schema.json');
  const skillMdRes = await handleRequest(new Request('https://avd-ops.app/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md'));
  const skillMd = await skillMdRes.text();
  const expectedDigest = `sha256:${createHash('sha256').update(skillMd, 'utf8').digest('hex')}`;
  assert.equal(skills.skills[0].digest, expectedDigest);

  for (const path of ['/.well-known/ai-catalog.json', '/.well-known/ard.json']) {
    const ardRes = await handleRequest(new Request(`https://avd-ops.app${path}`));
    assert.equal(ardRes.status, 200);
    assert.equal(ardRes.headers.get('content-type'), 'application/ai-catalog+json; charset=utf-8');
    assert.equal(ardRes.headers.get('access-control-allow-origin'), '*');
    const ard = await ardRes.json();
    assert.equal(ard.specVersion, '0.9');
    assert.equal(ard.host.identifier, 'did:web:avd-ops.app');
    assert.ok(ard.entries.length >= 2);
  }

  const headRes = await handleRequest(new Request('https://avd-ops.app/.well-known/ai-catalog.json', { method: 'HEAD' }));
  assert.equal(headRes.status, 200);
  assert.equal(await headRes.text(), '');

  const { banned } = JSON.parse(readFileSync(new URL('../../../repos.json', import.meta.url), 'utf8'));
  const re = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  for (const text of [hubMdText, robots, sitemap, llms, skillMd, JSON.stringify(skills)]) {
    assert.doesNotMatch(text, re);
  }
});

test('deploy-app-router workflow is SHA-pinned, test-gated, and fork-safe', () => {
  const wf = readFileSync(new URL('../../../.github/workflows/deploy-app-router.yml', import.meta.url), 'utf8');
  assert.match(wf, /uses:\s*cloudflare\/wrangler-action@[0-9a-f]{40}\b/);
  assert.match(wf, /persist-credentials:\s*false/);
  assert.match(wf, /node --test workers\/app-router\/test\/router\.test\.mjs/);
  assert.match(wf, /workingDirectory:\s*workers\/app-router/);
  assert.match(wf, /secrets\.CLOUDFLARE_API_TOKEN/);
  assert.match(wf, /secrets\.CLOUDFLARE_ACCOUNT_ID/);
  const runBlocks = wf.split(/\n\s+run:\s*\|?\s*\n/).slice(1).map((block) => {
    const lines = [];
    for (const line of block.split('\n')) {
      if (line.trim() === '' || /^\s{10,}/.test(line)) {
        lines.push(line);
      } else {
        break;
      }
    }
    return lines.join('\n');
  });
  for (const block of runBlocks) {
    assert.doesNotMatch(block, /\$\{\{/);
  }
});

test('all older portals remain live via 301 or proxy and PORTAL_ROUTES uses 5 active post-fold routes', async () => {
  const archivedRepos = new Set(['avd-linecheck', 'avd-remediate', 'avd-second-brain']);
  const routeMap = new Map(PORTAL_ROUTES.map((r) => [r.prefix, r]));
  assert.equal(PORTAL_ROUTES.length, 5);
  for (const prefix of ['/workbench', '/intake', '/benchmark', '/linecheck', '/customizer']) {
    assert.ok(routeMap.has(prefix), `missing portal route ${prefix}`);
    assert.ok(!archivedRepos.has(routeMap.get(prefix).repo), `${prefix} points to archived repo ${routeMap.get(prefix).repo}`);
  }
  for (const foldedPrefix of ['/deploy', '/assess', '/status']) {
    assert.ok(!routeMap.has(foldedPrefix), `folded portal route should not remain in PORTAL_ROUTES: ${foldedPrefix}`);
  }
  assert.equal(routeMap.get('/linecheck').repo, 'avd-ops');

  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy')), {
    kind: 'redirect',
    location: '/deploy/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess')), {
    kind: 'redirect',
    location: '/assess/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess/')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/portal/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/status')), {
    kind: 'redirect',
    location: '/status/',
    status: 301,
    deployCsp: true
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/status/')), {
    kind: 'proxy',
    zone: 'A',
    rewriteAssetPrefix: '/inspect-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/status/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/benchmark/')), {
    kind: 'proxy',
    rewriteAssetPrefix: '/toolkit-assets/',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/benchmark/'
  });

  for (const [reqUrl, expectedTarget] of [
    ['https://workbench.avd-ops.app/', 'https://avd-ops.github.io/avd-toolkit/workbench/'],
    ['https://avd-ops.app/status/', 'https://avd-ops.github.io/avd-inspect/status/'],
    ['https://avd-ops.app/intake/', 'https://avd-ops.github.io/avd-inspect/interrogate/'],
    ['https://avd-ops.app/benchmark/', 'https://avd-ops.github.io/avd-toolkit/benchmark/'],
    ['https://avd-ops.app/linecheck/', 'https://avd-ops.dev/linecheck/']
  ]) {
    const res = await handleRequest(
      new Request(reqUrl),
      async (targetUrl) => {
        assert.equal(targetUrl, expectedTarget);
        return new Response('ok', { status: 200, headers: { 'content-type': 'text/html' } });
      }
    );
    assert.equal(res.status, 200);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff');
    assert.equal(res.headers.get('x-avd-ops-demo'), 'static-sample');
  }
});

test('avd-ops.app ARD catalog (did:web:avd-ops.app) stays distinct from site/.well-known/ai-catalog.json (did:web:avd-ops.dev)', async () => {
  const appArdRes = await handleRequest(new Request('https://avd-ops.app/.well-known/ai-catalog.json'));
  assert.equal(appArdRes.status, 200);
  const appArd = await appArdRes.json();
  assert.equal(appArd.host.identifier, 'did:web:avd-ops.app');
  assert.ok(appArd.entries.some((e) => e.identifier === 'urn:air:avd-ops.app:workbench:deploy-manifest'));
  for (const entry of appArd.entries) {
    assert.match(entry.identifier, /^urn:air:avd-ops\.app:/);
    assert.match(entry.url, /^https:\/\/avd-ops\.app\//);
  }

  const devArd = JSON.parse(readFileSync(new URL('../../../site/.well-known/ai-catalog.json', import.meta.url), 'utf8'));
  assert.equal(devArd.host.identifier, 'did:web:avd-ops.dev');
  for (const entry of devArd.entries) {
    assert.match(entry.identifier, /^urn:air:avd-ops\.dev:/);
    assert.match(entry.url, /^https:\/\/avd-ops\.dev\//);
  }
});

test('ADR 0070 privacy/legal redirects, footer links, observability opt-out, and HTTP header hardening', async () => {
  const expectedHsts = 'max-age=31536000; includeSubDomains';
  const expectedPermissions = 'camera=(), microphone=(), geolocation=(), payment=(), usb=()';
  const expectedMinimalCsp = "default-src 'none'; frame-ancestors 'none'";
  const expectedHubCsp =
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";
  const expectedHubCustomizerCsp =
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

  assert.equal(HUB_CSP, expectedHubCsp);
  assert.doesNotMatch(HUB_CSP, /'unsafe-inline'|data:/);
  assert.equal(HUB_CUSTOMIZER_CSP, expectedHubCustomizerCsp);
  assert.doesNotMatch(expectedPermissions, /display-capture/);

  // Strict JSON.parse validation of wrangler.jsonc observability flags (no JSONC comments allowed).
  const wranglerCfg = JSON.parse(readFileSync(new URL('../wrangler.jsonc', import.meta.url), 'utf8'));
  assert.deepEqual(wranglerCfg.observability, {
    enabled: false,
    logs: { enabled: false, persist: false },
    traces: { enabled: false, persist: false }
  });

  // /privacy{,/,.html} and /legal{,/,.html} 301 redirects with security headers and 1-day cache.
  const redirectCases = [
    ['/privacy', 'https://avd-ops.dev/privacy.html'],
    ['/privacy/', 'https://avd-ops.dev/privacy.html'],
    ['/privacy.html', 'https://avd-ops.dev/privacy.html'],
    ['/legal', 'https://avd-ops.dev/legal.html'],
    ['/legal/', 'https://avd-ops.dev/legal.html'],
    ['/legal.html', 'https://avd-ops.dev/legal.html']
  ];
  for (const [path, expectedLocation] of redirectCases) {
    assert.deepEqual(resolveTarget(new URL(`https://avd-ops.app${path}`)), {
      kind: 'redirect',
      location: expectedLocation,
      status: 301
    });
    const res = await handleRequest(new Request(`https://avd-ops.app${path}`));
    assert.equal(res.status, 301, path);
    assert.equal(res.headers.get('location'), expectedLocation, path);
    assert.equal(res.headers.get('cache-control'), 'public, max-age=86400', path);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff', path);
    assert.equal(res.headers.get('referrer-policy'), 'strict-origin-when-cross-origin', path);
    assert.equal(res.headers.get('strict-transport-security'), expectedHsts, path);
    assert.equal(res.headers.get('permissions-policy'), expectedPermissions, path);
    assert.doesNotMatch(res.headers.get('permissions-policy') || '', /display-capture/, path);
  }

  // Existing 301 /migrate redirect also carries security headers and public cache.
  const migrateRes = await handleRequest(new Request('https://avd-ops.app/migrate'));
  assert.equal(migrateRes.status, 301);
  assert.equal(migrateRes.headers.get('cache-control'), 'public, max-age=86400');
  assert.equal(migrateRes.headers.get('strict-transport-security'), expectedHsts);
  assert.equal(migrateRes.headers.get('permissions-policy'), expectedPermissions);

  // / uses strict HUB_CSP (no unsafe-inline or data:); /customizer/ keeps HUB_CUSTOMIZER_CSP.
  for (const [path, expectedCsp] of [['/', expectedHubCsp], ['/customizer/', expectedHubCustomizerCsp]]) {
    const res = await handleRequest(new Request(`https://avd-ops.app${path}`, { headers: { accept: 'text/html' } }));
    assert.equal(res.status, 200, path);
    assert.equal(res.headers.get('content-security-policy'), expectedCsp, path);
    assert.equal(res.headers.get('strict-transport-security'), expectedHsts, path);
    assert.equal(res.headers.get('permissions-policy'), expectedPermissions, path);
    assert.doesNotMatch(res.headers.get('permissions-policy') || '', /display-capture/, path);
    const html = await res.text();
    assert.ok(html.includes('href="https://avd-ops.dev/privacy.html">Privacy</a>'), `${path} missing Privacy footer link`);
    assert.ok(html.includes('href="https://avd-ops.dev/legal.html">Legal</a>'), `${path} missing Legal footer link`);
  }

  // Markdown (.md / Accept: text/markdown), 404, and 405 responses enforce minimal CSP, HSTS, and Permissions-Policy.
  const minimalCspRequests = [
    new Request('https://avd-ops.app/', { headers: { accept: 'text/markdown' } }),
    new Request('https://avd-ops.app/customizer/', { headers: { accept: 'text/markdown' } }),
    new Request('https://avd-ops.app/index.md'),
    new Request('https://avd-ops.app/customizer/index.md'),
    new Request('https://avd-ops.app/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md'),
    new Request('https://avd-ops.app/does-not-exist'),
    new Request('https://avd-ops.app/', { method: 'POST' })
  ];
  for (const req of minimalCspRequests) {
    const res = await handleRequest(req);
    assert.equal(res.headers.get('content-security-policy'), expectedMinimalCsp, `${req.method} ${req.url}`);
    assert.equal(res.headers.get('strict-transport-security'), expectedHsts, `${req.method} ${req.url}`);
    assert.equal(res.headers.get('permissions-policy'), expectedPermissions, `${req.method} ${req.url}`);
  }

  // Helper unit checks for preserve-and-replace frame-ancestors 'none'.
  assert.equal(enforceFrameAncestorsNone(null), "frame-ancestors 'none'");
  assert.equal(enforceFrameAncestorsNone('   '), "frame-ancestors 'none'");
  assert.equal(enforceFrameAncestorsNone(null, ASSET_MINIMAL_CSP), ASSET_MINIMAL_CSP);
  assert.equal(
    enforceFrameAncestorsNone("default-src 'self'"),
    "default-src 'self'; frame-ancestors 'none'"
  );
  assert.equal(
    enforceFrameAncestorsNone("default-src 'self'; "),
    "default-src 'self'; frame-ancestors 'none'"
  );
  assert.equal(
    enforceFrameAncestorsNone("default-src 'self'; frame-ancestors https://example.com; img-src 'self'"),
    "default-src 'self'; frame-ancestors 'none'; img-src 'self'"
  );
  assert.equal(
    enforceFrameAncestorsNone("default-src 'self'; FRAME-ANCESTORS *; frame-ancestors https://other.example;"),
    "default-src 'self'; frame-ancestors 'none'"
  );

  // Proxied /linecheck/* and /assets/* preserve upstream CSP and enforce frame-ancestors 'none'; /benchmark/ enforces strict Worker BENCHMARK_CSP.
  const proxiedCases = [
    [
      'https://avd-ops.app/linecheck/',
      null,
      "frame-ancestors 'none'"
    ],
    [
      'https://avd-ops.app/benchmark/',
      "default-src 'self'; script-src 'self';",
      BENCHMARK_CSP
    ],
    [
      'https://avd-ops.app/assets/avd-ops.css',
      "default-src 'self'; frame-ancestors https://example.com; style-src 'self';",
      "default-src 'self'; frame-ancestors 'none'; style-src 'self'"
    ]
  ];
  for (const [reqUrl, upstreamCsp, expectedCsp] of proxiedCases) {
    const res = await handleRequest(
      new Request(reqUrl),
      async () => {
        const headers = new Headers({ 'content-type': 'text/html' });
        if (upstreamCsp !== null) headers.set('content-security-policy', upstreamCsp);
        return new Response('ok', { status: 200, headers });
      }
    );
    assert.equal(res.status, 200, reqUrl);
    assert.equal(res.headers.get('content-security-policy'), expectedCsp, reqUrl);
    assert.equal(res.headers.get('strict-transport-security'), expectedHsts, reqUrl);
    assert.equal(res.headers.get('permissions-policy'), expectedPermissions, reqUrl);
    assert.doesNotMatch(res.headers.get('permissions-policy') || '', /display-capture/, reqUrl);
  }
});

test('per-repo vendored asset routing enforces ASSET_MINIMAL_CSP and preserves avd-ops.dev upstream CSP', async () => {
  const expectedAssetMinimalCsp =
    "default-src 'none'; script-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";
  assert.equal(ASSET_MINIMAL_CSP, expectedAssetMinimalCsp);

  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/assets/portal-theme.js')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/assets/portal-theme.js'
  });
  assert.deepEqual(resolveTarget(new URL('https://workbench.avd-ops.app/assets/brand/avd-buddy-icon.svg?v=1')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/assets/brand/avd-buddy-icon.svg?v=1'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/inspect-assets/avd-ops.css')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/assets/avd-ops.css'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/inspect-assets/fonts/inter.woff2?v=2')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-inspect/assets/fonts/inter.woff2?v=2'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/toolkit-assets/avd-ops.css')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/assets/avd-ops.css'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/toolkit-assets/fonts/inter.woff2?v=2')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/assets/fonts/inter.woff2?v=2'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/TOOLKIT-ASSETS/avd-ops.css')), {
    kind: 'proxy',
    assetCsp: 'minimal',
    targetUrl: 'https://avd-ops.github.io/avd-toolkit/assets/avd-ops.css'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/ASSETS/avd-ops.css')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.dev/assets/avd-ops.css'
  });

  for (const [reqUrl, expectedTarget] of [
    [
      'https://workbench.avd-ops.app/assets/portal-theme.js',
      'https://avd-ops.github.io/avd-toolkit/assets/portal-theme.js'
    ],
    [
      'https://avd-ops.app/inspect-assets/avd-ops.css',
      'https://avd-ops.github.io/avd-inspect/assets/avd-ops.css'
    ],
    [
      'https://avd-ops.app/toolkit-assets/avd-ops.css',
      'https://avd-ops.github.io/avd-toolkit/assets/avd-ops.css'
    ]
  ]) {
    const res = await handleRequest(
      new Request(reqUrl),
      async (targetUrl) => {
        assert.equal(targetUrl, expectedTarget);
        return new Response('asset-body', {
          status: 200,
          headers: {
            'content-type': 'text/javascript',
            'content-security-policy': "default-src 'unsafe-inline' *"
          }
        });
      }
    );
    assert.equal(res.status, 200, reqUrl);
    assert.equal(res.headers.get('content-security-policy'), expectedAssetMinimalCsp, reqUrl);
    assert.equal(res.headers.get('referrer-policy'), 'no-referrer', reqUrl);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff', reqUrl);
    assert.equal(await res.text(), 'asset-body', reqUrl);
  }

  // Uppercase /ASSETS/ on avd-ops.app still proxies to avd-ops.dev and preserves upstream CSP.
  const upperRes = await handleRequest(
    new Request('https://avd-ops.app/ASSETS/avd-ops.css'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.dev/assets/avd-ops.css');
      return new Response('css-body', {
        status: 200,
        headers: {
          'content-type': 'text/css',
          'content-security-policy': "default-src 'self'; style-src 'self'; frame-ancestors https://example.com"
        }
      });
    }
  );
  assert.equal(upperRes.status, 200);
  assert.equal(
    upperRes.headers.get('content-security-policy'),
    "default-src 'self'; style-src 'self'; frame-ancestors 'none'"
  );

  // Traversal attempts on the new asset routes fail closed with HTTP 400 (raw request object avoids WHATWG URL normalization in Node).
  for (const rawUrl of [
    'https://avd-ops.app/inspect-assets/%2e%2e/portal/',
    'https://avd-ops.app/inspect-assets/%2E%2E/portal/',
    'https://avd-ops.app/inspect-assets/%2e%2e%2fportal/',
    'https://avd-ops.app/inspect-assets/a%5cb.css',
    'https://avd-ops.app/toolkit-assets/%2e%2e/benchmark/',
    'https://avd-ops.app/toolkit-assets/%2E%2E/benchmark/',
    'https://avd-ops.app/toolkit-assets/%2e%2e%2fbenchmark/',
    'https://avd-ops.app/toolkit-assets/a%5cb.css',
    'https://workbench.avd-ops.app/assets/%2e%2e/deploy/',
    'https://workbench.avd-ops.app/assets/%2E%2E/deploy/',
    'https://workbench.avd-ops.app/assets/a%5cb.js'
  ]) {
    assert.equal(hasUnsafeRawPath(rawUrl), true, `hasUnsafeRawPath(${rawUrl})`);
    let fetched = false;
    const res = await handleRequest({ method: 'GET', url: rawUrl, headers: new Headers() }, async () => {
      fetched = true;
      return new Response('must not reach upstream');
    });
    assert.equal(fetched, false, rawUrl);
    assert.equal(res.status, 400, rawUrl);
    assert.equal(res.headers.get('cache-control'), 'no-store', rawUrl);
    assert.equal(res.headers.get('content-security-policy'), DEPLOY_CSP, rawUrl);
  }
});

test('rewriteInspectAssetRefs rewrites HTML asset tags on /intake/, /assess/, and /status/ safely', async () => {
  const sampleHtml = [
    '<link rel="stylesheet" href="../assets/avd-ops.css" integrity="sha384-abc" crossorigin="anonymous">',
    "<script src='../assets/portal-theme.js' defer></script>",
    '<img alt="logo" src="../assets/brand/mark.svg" width="24">',
    '<img data-src="../assets/ignored.svg" data-href="../assets/ignored.css">',
    '<img data-note=\' src="../assets/inside-attr.svg"\' src="../assets/real.svg">',
    '<!-- <img src="../assets/comment.svg"> -->',
    '<pre><code>&lt;img src="../assets/code.svg"&gt;<img src="../assets/pre.svg"></code></pre>',
    '<script>const ex = "<img src=\'../assets/in-script.svg\'>";</script>',
    '<textarea><img src="../assets/in-textarea.svg"></textarea>',
    '<style>/* <img src="../assets/in-style.svg"> */</style>',
    '<img src="../assets/../../deploy/escape.svg">',
    '<p>Prose example mentioning ../assets/portal-theme.js stays untouched.</p>'
  ].join('\n');

  const rewritten = rewriteInspectAssetRefs(sampleHtml);
  assert.ok(rewritten.includes('href="/inspect-assets/avd-ops.css" integrity="sha384-abc" crossorigin="anonymous"'));
  assert.ok(rewritten.includes("src='/inspect-assets/portal-theme.js' defer"));
  assert.ok(rewritten.includes('src="/inspect-assets/brand/mark.svg" width="24"'));
  assert.ok(rewritten.includes('data-src="../assets/ignored.svg" data-href="../assets/ignored.css"'));
  assert.ok(rewritten.includes('<img data-note=\' src="../assets/inside-attr.svg"\' src="/inspect-assets/real.svg">'));
  assert.ok(rewritten.includes('<!-- <img src="../assets/comment.svg"> -->'));
  assert.ok(rewritten.includes('<img src="../assets/pre.svg">'));
  assert.ok(rewritten.includes("const ex = \"<img src='../assets/in-script.svg'>\";"));
  assert.ok(rewritten.includes('<textarea><img src="../assets/in-textarea.svg"></textarea>'));
  assert.ok(rewritten.includes('<style>/* <img src="../assets/in-style.svg"> */</style>'));
  assert.ok(rewritten.includes('<img src="../assets/../../deploy/escape.svg">'));
  assert.ok(rewritten.includes('Prose example mentioning ../assets/portal-theme.js stays untouched.'));

  // Linear-time behavior on repeated unclosed tags (no catastrophic regex backtracking).
  const unclosed = '<img '.repeat(15000);
  const startMs = Date.now();
  assert.equal(rewriteInspectAssetRefs(unclosed), unclosed);
  assert.ok(Date.now() - startMs < 250, 'rewriteInspectAssetRefs exceeded linear-time budget');

  for (const [reqUrl, expectedCsp] of [
    ['https://avd-ops.app/intake/', INTAKE_CSP],
    ['https://avd-ops.app/assess/', DEPLOY_CSP],
    ['https://avd-ops.app/status/', DEPLOY_CSP]
  ]) {
    const res = await handleRequest(
      new Request(reqUrl),
      async () => new Response(sampleHtml, {
        status: 200,
        headers: {
          'content-type': 'text/html; charset=utf-8',
          'content-length': '12',
          'content-encoding': 'gzip',
          etag: '"orig-etag"',
          'content-md5': 'orig',
          'content-digest': 'sha-256=:orig:',
          'repr-digest': 'sha-256=:orig:',
          'content-location': '/orig.html',
          link: '<../assets/avd-ops.css>; rel=preload'
        }
      })
    );
    assert.equal(res.status, 200, reqUrl);
    assert.equal(res.headers.get('content-security-policy'), expectedCsp, reqUrl);
    for (const h of ['content-length', 'content-encoding', 'etag', 'content-md5', 'content-digest', 'repr-digest', 'content-location', 'link']) {
      assert.equal(res.headers.get(h), null, `${reqUrl} should strip ${h}`);
    }
    const body = await res.text();
    assert.equal(body, rewritten, reqUrl);
  }

  // Oversized HTML on rewrite route fails closed with HTTP 502 (with and without content-length).
  const hugeRes = await handleRequest(
    new Request('https://avd-ops.app/assess/'),
    async () => new Response('ok', {
      status: 200,
      headers: {
        'content-type': 'text/html; charset=utf-8',
        'content-length': String(2 * 1024 * 1024)
      }
    })
  );
  assert.equal(hugeRes.status, 502);
  assert.equal(hugeRes.headers.get('cache-control'), 'no-store');

  let readerCancelled = false;
  const chunk = new Uint8Array(600 * 1024);
  let pulls = 0;
  const stream = new ReadableStream({
    pull(controller) {
      pulls += 1;
      controller.enqueue(chunk);
    },
    cancel() {
      readerCancelled = true;
    }
  });
  const streamedHugeRes = await handleRequest(
    new Request('https://avd-ops.app/intake/'),
    async () => new Response(stream, {
      status: 200,
      headers: { 'content-type': 'text/html; charset=utf-8' }
    })
  );
  assert.equal(streamedHugeRes.status, 502);
  assert.equal(streamedHugeRes.headers.get('cache-control'), 'no-store');
  assert.equal(readerCancelled, true);
  assert.ok(pulls <= 3, `expected early abort, got ${pulls} pulls`);

  // HEAD on 200 text/html returns null body and strips content-length/content-encoding/etag.
  const headRes = await handleRequest(
    new Request('https://avd-ops.app/assess/', { method: 'HEAD' }),
    async () => new Response(null, {
      status: 200,
      headers: {
        'content-type': 'text/html; charset=utf-8',
        'content-length': '999',
        'content-encoding': 'br',
        etag: '"head-etag"'
      }
    })
  );
  assert.equal(headRes.status, 200);
  assert.equal(headRes.headers.get('content-length'), null);
  assert.equal(headRes.headers.get('content-encoding'), null);
  assert.equal(headRes.headers.get('etag'), null);
  assert.equal(await headRes.text(), '');

  // Non-HTML (JS/CSS) and non-200 HTML responses are passed through untouched.
  for (const [reqUrl, status, contentType, body] of [
    ['https://avd-ops.app/intake/app.js', 200, 'application/javascript', 'const p = "<img src=\\"../assets/x.svg\\">";'],
    ['https://avd-ops.app/assess/app.css', 200, 'text/css', '/* ../assets/a.css */'],
    ['https://avd-ops.app/benchmark/portal.js', 200, 'application/javascript', 'const p = "<img src=\\"../assets/x.svg\\">";'],
    ['https://avd-ops.app/benchmark/portal.css', 200, 'text/css', '/* ../assets/a.css */'],
    ['https://avd-ops.app/status/missing.html', 404, 'text/html; charset=utf-8', '<link href="../assets/a.css">']
  ]) {
    const res = await handleRequest(
      new Request(reqUrl),
      async () => new Response(body, {
        status,
        headers: {
          'content-type': contentType,
          etag: '"keep-me"'
        }
      })
    );
    assert.equal(res.status, status, reqUrl);
    assert.equal(res.headers.get('etag'), '"keep-me"', reqUrl);
    assert.equal(await res.text(), body, reqUrl);
  }
});

test('rewriteAssetRefs rewrites /benchmark/ onto /toolkit-assets/ and validates assetPrefix', async () => {
  for (const badPrefix of ['https://evil.com/', '../evil/', '', '/no-trailing', 'no-leading/', '/a/b/']) {
    assert.throws(() => rewriteAssetRefs('<link href="../assets/a.css">', badPrefix), RangeError);
  }

  const sampleHtml = [
    '<link rel="stylesheet" href="../assets/avd-ops.css" integrity="sha384-abc" crossorigin="anonymous">',
    "<script src='../assets/portal-theme.js' defer></script>",
    '<img alt="logo" src="../assets/brand/mark.svg" width="24">',
    '<!-- <img src="../assets/comment.svg"> -->',
    '<script>const ex = "<img src=\'../assets/in-script.svg\'>";</script>',
    '<img src="../assets/../../deploy/escape.svg">'
  ].join('\n');

  const rewritten = rewriteAssetRefs(sampleHtml, '/toolkit-assets/');
  assert.ok(rewritten.includes('href="/toolkit-assets/avd-ops.css" integrity="sha384-abc" crossorigin="anonymous"'));
  assert.ok(rewritten.includes("src='/toolkit-assets/portal-theme.js' defer"));
  assert.ok(rewritten.includes('src="/toolkit-assets/brand/mark.svg" width="24"'));
  assert.ok(rewritten.includes('<!-- <img src="../assets/comment.svg"> -->'));
  assert.ok(rewritten.includes("const ex = \"<img src='../assets/in-script.svg'>\";"));
  assert.ok(rewritten.includes('<img src="../assets/../../deploy/escape.svg">'));

  const res = await handleRequest(
    new Request('https://avd-ops.app/benchmark/'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.github.io/avd-toolkit/benchmark/');
      return new Response(sampleHtml, {
        status: 200,
        headers: {
          'content-type': 'text/html; charset=utf-8',
          'content-length': '12',
          'content-encoding': 'gzip',
          etag: '"orig-etag"',
          'content-md5': 'orig',
          'content-digest': 'sha-256=:orig:',
          'repr-digest': 'sha-256=:orig:',
          'content-location': '/orig.html',
          link: '<../assets/avd-ops.css>; rel=preload'
        }
      });
    }
  );
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('content-security-policy'), BENCHMARK_CSP);
  for (const h of ['content-length', 'content-encoding', 'etag', 'content-md5', 'content-digest', 'repr-digest', 'content-location', 'link']) {
    assert.equal(res.headers.get(h), null, `/benchmark/ should strip ${h}`);
  }
  assert.equal(await res.text(), rewritten);

  const hugeRes = await handleRequest(
    new Request('https://avd-ops.app/benchmark/'),
    async () => new Response('ok', {
      status: 200,
      headers: {
        'content-type': 'text/html; charset=utf-8',
        'content-length': String(2 * 1024 * 1024)
      }
    })
  );
  assert.equal(hugeRes.status, 502);
  assert.equal(hugeRes.headers.get('cache-control'), 'no-store');

  const headRes = await handleRequest(
    new Request('https://avd-ops.app/benchmark/', { method: 'HEAD' }),
    async () => new Response(null, {
      status: 200,
      headers: {
        'content-type': 'text/html; charset=utf-8',
        'content-length': '999',
        'content-encoding': 'br',
        etag: '"head-etag"'
      }
    })
  );
  assert.equal(headRes.status, 200);
  assert.equal(headRes.headers.get('content-length'), null);
  assert.equal(headRes.headers.get('content-encoding'), null);
  assert.equal(headRes.headers.get('etag'), null);
  assert.equal(await headRes.text(), '');
});

test('asset routes prevent caching 4xx/5xx responses while preserving 200/304 cache headers', async () => {
  const assetUrls = [
    'https://avd-ops.app/assets/brand/mark.svg',
    'https://workbench.avd-ops.app/assets/brand/mark.svg',
    'https://avd-ops.app/inspect-assets/brand/mark.svg',
    'https://avd-ops.app/toolkit-assets/brand/mark.svg'
  ];

  for (const reqUrl of assetUrls) {
    for (const status of [404, 503]) {
      let seenInit = null;
      const res = await handleRequest(
        new Request(reqUrl),
        async (_targetUrl, init) => {
          seenInit = init;
          return new Response('missing', {
            status,
            headers: {
              'content-type': 'text/html; charset=utf-8',
              'cache-control': 'public, max-age=14400',
              etag: '"err-etag"',
              expires: 'Wed, 01 Jan 2031 00:00:00 GMT'
            }
          });
        }
      );
      assert.equal(res.status, status, `${reqUrl} (${status})`);
      assert.equal(seenInit?.cf?.cacheTtlByStatus?.['400-599'], 0, `${reqUrl} (${status}) cf TTL`);
      assert.equal('200-299' in (seenInit?.cf?.cacheTtlByStatus || {}), false, `${reqUrl} (${status}) no 200-299 override`);
      assert.equal(res.headers.get('cache-control'), 'no-store', `${reqUrl} (${status}) cache-control`);
      assert.equal(res.headers.get('etag'), null, `${reqUrl} (${status}) etag stripped`);
      assert.equal(res.headers.get('expires'), null, `${reqUrl} (${status}) expires stripped`);
    }

    for (const status of [200, 304]) {
      let seenInit = null;
      const res = await handleRequest(
        new Request(reqUrl),
        async (_targetUrl, init) => {
          seenInit = init;
          return new Response(status === 304 ? null : 'ok', {
            status,
            headers: {
              'content-type': 'image/svg+xml',
              'cache-control': 'public, max-age=14400',
              etag: '"ok-etag"',
              expires: 'Wed, 01 Jan 2031 00:00:00 GMT'
            }
          });
        }
      );
      assert.equal(res.status, status, `${reqUrl} (${status})`);
      assert.equal(seenInit?.cf?.cacheTtlByStatus?.['400-599'], 0, `${reqUrl} (${status}) cf TTL`);
      assert.equal('200-299' in (seenInit?.cf?.cacheTtlByStatus || {}), false, `${reqUrl} (${status}) no 200-299 override`);
      assert.equal(res.headers.get('cache-control'), 'public, max-age=14400', `${reqUrl} (${status}) cache-control preserved`);
      assert.equal(res.headers.get('etag'), '"ok-etag"', `${reqUrl} (${status}) etag preserved`);
      assert.equal(res.headers.get('expires'), 'Wed, 01 Jan 2031 00:00:00 GMT', `${reqUrl} (${status}) expires preserved`);
    }
  }
});

test('SRI-pinned CSS/JS/MJS subresources enforce revalidation, forward validators, and block 4xx/5xx caching', async () => {
  assert.equal(SRI_ASSET_CACHE_CONTROL, 'public, max-age=0, must-revalidate');

  const sriUrls = [
    'https://avd-ops.app/assets/avd-ops.css',
    'https://workbench.avd-ops.app/assets/avd-ops.css',
    'https://avd-ops.app/inspect-assets/avd-ops.css',
    'https://avd-ops.app/toolkit-assets/avd-ops.css',
    'https://workbench.avd-ops.app/app.css?v=18',
    'https://workbench.avd-ops.app/workbench.js?v=9',
    'https://avd-ops.app/benchmark/app.js',
    'https://avd-ops.app/intake/interrogate-core.mjs',
    'https://avd-ops.app/assess/app.css',
    'https://avd-ops.app/status/status.js',
    'https://avd-ops.app/deploy/deploy-page.js'
  ];

  for (const reqUrl of sriUrls) {
    for (const status of [200, 304]) {
      let seenInit = null;
      const res = await handleRequest(
        new Request(reqUrl, {
          headers: {
            'if-none-match': '"v1-etag"',
            'if-modified-since': 'Thu, 31 Dec 2026 05:00:00 GMT'
          }
        }),
        async (_targetUrl, init) => {
          seenInit = init;
          return new Response(status === 304 ? null : '/* asset */', {
            status,
            headers: {
              'content-type': reqUrl.includes('.css') ? 'text/css; charset=utf-8' : 'application/javascript; charset=utf-8',
              'cache-control': 'max-age=14400',
              etag: '"v1-etag"',
              expires: 'Wed, 01 Jan 2031 00:00:00 GMT'
            }
          });
        }
      );
      assert.equal(res.status, status, `${reqUrl} (${status})`);
      assert.deepEqual(seenInit?.cf?.cacheTtlByStatus, { '200-299': 0, '400-599': 0 }, `${reqUrl} (${status}) cf TTL`);
      assert.equal(seenInit?.headers?.['if-none-match'], '"v1-etag"', `${reqUrl} (${status}) forwards if-none-match`);
      assert.equal(seenInit?.headers?.['if-modified-since'], 'Thu, 31 Dec 2026 05:00:00 GMT', `${reqUrl} (${status}) forwards if-modified-since`);
      assert.equal(res.headers.get('cache-control'), SRI_ASSET_CACHE_CONTROL, `${reqUrl} (${status}) cache-control`);
      assert.equal(res.headers.get('etag'), '"v1-etag"', `${reqUrl} (${status}) etag preserved`);
      assert.equal(res.headers.get('expires'), null, `${reqUrl} (${status}) expires stripped`);
      if (status === 304) {
        assert.equal(await res.text(), '', `${reqUrl} (304) null body`);
      }
    }

    // Validator headers are omitted when absent on incoming request.
    let seenNoValidatorInit = null;
    await handleRequest(new Request(reqUrl), async (_targetUrl, init) => {
      seenNoValidatorInit = init;
      return new Response('/* asset */', { status: 200, headers: { 'content-type': 'text/css; charset=utf-8' } });
    });
    assert.equal('if-none-match' in (seenNoValidatorInit?.headers || {}), false, `${reqUrl} omits absent if-none-match`);
    assert.equal('if-modified-since' in (seenNoValidatorInit?.headers || {}), false, `${reqUrl} omits absent if-modified-since`);

    for (const status of [404, 503]) {
      let seenInit = null;
      const res = await handleRequest(
        new Request(reqUrl),
        async (_targetUrl, init) => {
          seenInit = init;
          return new Response('missing', {
            status,
            headers: {
              'content-type': 'text/html; charset=utf-8',
              'cache-control': 'max-age=14400',
              etag: '"err-etag"',
              expires: 'Wed, 01 Jan 2031 00:00:00 GMT'
            }
          });
        }
      );
      assert.equal(res.status, status, `${reqUrl} (${status})`);
      assert.deepEqual(seenInit?.cf?.cacheTtlByStatus, { '200-299': 0, '400-599': 0 }, `${reqUrl} (${status}) cf TTL`);
      assert.equal(res.headers.get('cache-control'), 'no-store', `${reqUrl} (${status}) cache-control`);
      assert.equal(res.headers.get('etag'), null, `${reqUrl} (${status}) etag stripped`);
      assert.equal(res.headers.get('expires'), null, `${reqUrl} (${status}) expires stripped`);
    }
  }

  // Extensionless responses with CSS/JS content types also enforce SRI revalidation and strip Expires.
  for (const contentType of ['text/css; charset=utf-8', 'application/javascript; charset=utf-8']) {
    const res = await handleRequest(
      new Request('https://avd-ops.app/toolkit-assets/bundle'),
      async () => new Response('/* ext-less */', {
        status: 200,
        headers: {
          'content-type': contentType,
          'cache-control': 'max-age=14400',
          etag: '"extless-etag"',
          expires: 'Wed, 01 Jan 2031 00:00:00 GMT'
        }
      })
    );
    assert.equal(res.status, 200, contentType);
    assert.equal(res.headers.get('cache-control'), SRI_ASSET_CACHE_CONTROL, contentType);
    assert.equal(res.headers.get('etag'), '"extless-etag"', contentType);
    assert.equal(res.headers.get('expires'), null, contentType);
  }

  // HTML portal responses preserve upstream cache-control and do not forward conditional validators.
  for (const htmlUrl of ['https://workbench.avd-ops.app/', 'https://avd-ops.app/benchmark/']) {
    let seenInit = null;
    const res = await handleRequest(
      new Request(htmlUrl, {
        headers: {
          'if-none-match': '"html-etag"',
          'if-modified-since': 'Thu, 31 Dec 2026 05:00:00 GMT'
        }
      }),
      async (_targetUrl, init) => {
        seenInit = init;
        return new Response('<!doctype html><title>ok</title>', {
          status: 200,
          headers: {
            'content-type': 'text/html; charset=utf-8',
            'cache-control': 'max-age=600'
          }
        });
      }
    );
    assert.equal(res.status, 200, htmlUrl);
    assert.equal(res.headers.get('cache-control'), 'max-age=600', `${htmlUrl} preserves HTML cache-control`);
    assert.equal('if-none-match' in (seenInit?.headers || {}), false, `${htmlUrl} does not forward if-none-match`);
    assert.equal('if-modified-since' in (seenInit?.headers || {}), false, `${htmlUrl} does not forward if-modified-since`);
  }
});

test('Trapman-inspired double-decode and traversal vectors fail closed while spoofed headers and obfuscated hosts never leak upstream', async () => {
  // Multi-layer / double-encoded traversals and escapes (un-normalized wire URLs).
  const doubleEncodedAndTraversal = [
    'https://avd-ops.app/intake/%2527',
    'https://avd-ops.app/deploy/..%252fsecret',
    'https://avd-ops.app/assess/%2e%2e%2fsecret',
    'https://avd-ops.app/assess/%2e%2e%5csecret',
    'https://avd-ops.app/deploy/%2E./secret',
    'https://avd-ops.app/benchmark/foo%2f..%2f..%2fetc/passwd',
    'https://avd-ops.app/workbench/%2e/assess/',
    'https://avd-ops.app/workbench/..%2f..%2f169.254.169.254/latest/meta-data/',
    'https://workbench.avd-ops.app/workbench//169.254.169.254/'
  ];
  for (const rawUrl of doubleEncodedAndTraversal) {
    assert.equal(hasUnsafeRawPath(rawUrl), true, `hasUnsafeRawPath(${rawUrl})`);
    let fetched = false;
    const res = await handleRequest(
      { method: 'GET', url: rawUrl, headers: new Headers() },
      async () => {
        fetched = true;
        return new Response('should not reach upstream');
      }
    );
    assert.equal(fetched, false, `upstream must not be fetched for ${rawUrl}`);
    assert.equal(res.status, 400, rawUrl);
    assert.equal(res.headers.get('cache-control'), 'no-store', rawUrl);
    assert.equal(res.headers.get('x-content-type-options'), 'nosniff', rawUrl);
    assert.equal(res.headers.get('referrer-policy'), 'no-referrer', rawUrl);
    assert.equal(res.headers.get('content-security-policy'), DEPLOY_CSP, rawUrl);
  }

  // Header-based access-control, routing, and method-override smuggling.
  let seenTarget = null;
  let seenInit = null;
  const spoofedRes = await handleRequest(
    new Request('https://avd-ops.app/assess/', {
      headers: {
        'X-Original-URL': '/workbench/',
        'X-Rewrite-URL': '/deploy/',
        'X-Override-URL': '/status/',
        'X-HTTP-Method-Override': 'POST',
        'X-Method-Override': 'DELETE',
        'X-Forwarded-Host': 'workbench.avd-ops.app',
        'X-Host': 'evil.example',
        'X-Forwarded-For': '127.0.0.1',
        Forwarded: 'for=127.0.0.1',
        'CF-Connecting-IP': '127.0.0.1',
        'True-Client-IP': '127.0.0.1'
      }
    }),
    async (targetUrl, init) => {
      seenTarget = targetUrl;
      seenInit = init;
      return new Response('ok', { status: 200, headers: { 'content-type': 'text/html' } });
    }
  );
  assert.equal(spoofedRes.status, 200);
  assert.equal(seenTarget, 'https://avd-ops.github.io/avd-inspect/portal/');
  assert.equal(seenInit.method, 'GET');
  assert.deepEqual(Object.keys(seenInit.headers), ['accept']);
  assert.equal(seenInit.headers.accept, '*/*');

  // HEAD parity: double-encoded traversal fails closed and spoofed HEAD returns empty body.
  let headFetched = false;
  const headTraversalRes = await handleRequest(
    { method: 'HEAD', url: 'https://avd-ops.app/deploy/..%252fsecret', headers: new Headers() },
    async () => {
      headFetched = true;
      return new Response('should not reach upstream');
    }
  );
  assert.equal(headFetched, false);
  assert.equal(headTraversalRes.status, 400);
  assert.equal(headTraversalRes.headers.get('cache-control'), 'no-store');

  let seenHeadInit = null;
  const headSpoofRes = await handleRequest(
    new Request('https://avd-ops.app/assess/', {
      method: 'HEAD',
      headers: {
        'X-Original-URL': '/workbench/',
        'X-Forwarded-Host': 'workbench.avd-ops.app'
      }
    }),
    async (_targetUrl, init) => {
      seenHeadInit = init;
      return new Response('ignored body on HEAD', { status: 200, headers: { 'content-type': 'text/html' } });
    }
  );
  assert.equal(headSpoofRes.status, 200);
  assert.equal(seenHeadInit.method, 'HEAD');
  assert.deepEqual(Object.keys(seenHeadInit.headers), ['accept']);
  assert.equal(seenHeadInit.headers.accept, '*/*');
  assert.equal(await headSpoofRes.text(), '');

  // Method-override headers must never bypass read-only method enforcement.
  const overrideMethodRes = await handleRequest(
    new Request('https://avd-ops.app/deploy/', {
      method: 'POST',
      headers: {
        'X-HTTP-Method-Override': 'GET',
        'X-Method-Override': 'GET'
      }
    }),
    async () => {
      throw new Error('upstream must not be fetched for POST with method override');
    }
  );
  assert.equal(overrideMethodRes.status, 405);
  assert.equal(overrideMethodRes.headers.get('allow'), 'GET, HEAD');

  // Spoofed host headers must never be reflected in redirect Location headers.
  const redirectSpoofRes = await handleRequest(
    new Request('https://avd-ops.app/deploy', {
      headers: {
        'X-Forwarded-Host': '169.254.169.254',
        'X-Host': '127.0.0.1.example'
      }
    })
  );
  assert.equal(redirectSpoofRes.status, 301);
  assert.equal(redirectSpoofRes.headers.get('location'), 'https://avd-ops.app/deploy/');
  assert.equal(redirectSpoofRes.headers.get('cache-control'), 'public, max-age=86400');

  // Non-public / internal request hostnames still map strictly to static allowlisted upstreams
  // without reflecting the request host into upstream URLs.
  for (const [reqUrl, expectedUpstream] of [
    ['https://169.254.169.254/deploy/', 'https://avd-ops.dev/deploy/'],
    ['https://localhost/assess/', 'https://avd-ops.github.io/avd-inspect/portal/'],
    ['https://[::1]/status/', 'https://avd-ops.github.io/avd-inspect/status/']
  ]) {
    let seenUpstream = null;
    const res = await handleRequest(
      new Request(reqUrl),
      async (targetUrl) => {
        seenUpstream = targetUrl;
        return new Response('ok', { status: 200, headers: { 'content-type': 'text/html' } });
      }
    );
    assert.equal(res.status, 200, reqUrl);
    assert.equal(seenUpstream, expectedUpstream, reqUrl);
  }
});

test('Slice 4 edge-router hardening: /assets absent-CSP fallback, redirect: manual, upstream CORS strip, and customizer accept=', async () => {
  // 1. /assets/* falls back to ASSET_MINIMAL_CSP when upstream omits CSP; /linecheck/* keeps frame-ancestors 'none'.
  const svgNoCsp = await handleRequest(
    new Request('https://avd-ops.app/assets/brand/mark.svg'),
    async (_url, init) => {
      assert.equal(init.redirect, 'manual');
      return new Response('<svg/>', { status: 200, headers: { 'content-type': 'image/svg+xml' } });
    }
  );
  assert.equal(svgNoCsp.status, 200);
  assert.equal(svgNoCsp.headers.get('content-security-policy'), ASSET_MINIMAL_CSP);

  const linecheckNoCsp = await handleRequest(
    new Request('https://avd-ops.app/linecheck/'),
    async (_url, init) => {
      assert.equal(init.redirect, 'manual');
      return new Response('<html></html>', { status: 200, headers: { 'content-type': 'text/html' } });
    }
  );
  assert.equal(linecheckNoCsp.status, 200);
  assert.equal(linecheckNoCsp.headers.get('content-security-policy'), "frame-ancestors 'none'");

  // 2. Unexpected upstream 3xx responses fail closed with 502 Bad Gateway.
  for (const [status, location] of [
    [301, 'https://evil.example/x'],
    [302, 'https://avd-ops.dev/other/path'],
    [302, 'http://avd-ops.dev/deploy/sub/'],
    [302, null],
  ]) {
    const res = await handleRequest(
      new Request('https://avd-ops.app/deploy/sub'),
      async (_url, init) => {
        assert.equal(init.redirect, 'manual');
        const h = new Headers();
        if (location !== null) h.set('location', location);
        return new Response(null, { status, headers: h });
      }
    );
    assert.equal(res.status, 502, `expected 502 for ${status} ${location}`);
    assert.equal(res.headers.get('cache-control'), 'no-store');
  }

  // 3. Same-upstream HTTPS trailing-slash redirect is rewritten cleanly back to Worker origin.
  const slashRes = await handleRequest(
    new Request('https://avd-ops.app/deploy/sub'),
    async (_url, init) => {
      assert.equal(init.redirect, 'manual');
      return new Response(null, {
        status: 301,
        headers: {
          location: 'https://avd-ops.dev/deploy/sub/',
          'access-control-allow-origin': '*',
        },
      });
    }
  );
  assert.equal(slashRes.status, 301);
  assert.equal(slashRes.headers.get('location'), 'https://avd-ops.app/deploy/sub/');
  assert.equal(slashRes.headers.get('cache-control'), 'no-store');
  assert.equal(slashRes.headers.get('content-security-policy'), DEPLOY_CSP);
  assert.equal(slashRes.headers.get('access-control-allow-origin'), null);

  // 4. Proxied responses strip upstream CORS headers; Worker discovery routes retain ACAO: *.
  const corsRes = await handleRequest(
    new Request('https://avd-ops.app/assets/avd-ops.css'),
    async () => new Response('body{}', {
      status: 200,
      headers: {
        'content-type': 'text/css',
        'content-security-policy': "default-src 'self'",
        'access-control-allow-origin': 'https://evil.example',
        'access-control-allow-credentials': 'true',
        'access-control-expose-headers': 'X-Secret',
        'access-control-allow-methods': 'GET, POST',
        'access-control-allow-headers': 'Authorization',
        'access-control-max-age': '86400',
        'access-control-allow-private-network': 'true',
      },
    })
  );
  assert.equal(corsRes.status, 200);
  for (const h of [
    'access-control-allow-origin',
    'access-control-allow-credentials',
    'access-control-expose-headers',
    'access-control-allow-methods',
    'access-control-allow-headers',
    'access-control-max-age',
    'access-control-allow-private-network',
  ]) {
    assert.equal(corsRes.headers.get(h), null, `expected ${h} to be stripped`);
  }
  const skillsRes = await handleRequest(new Request('https://avd-ops.app/.well-known/agent-skills/index.json'));
  assert.equal(skillsRes.headers.get('access-control-allow-origin'), '*');

  // 5. Customizer file input accepts .svg, .png, .webp, .jpg/.jpeg matching site/customizer/index.html.
  const custHtml = await (await handleRequest(
    new Request('https://avd-ops.app/customizer/', { headers: { accept: 'text/html' } })
  )).text();
  assert.match(custHtml, /id="cust-mark-file"[^>]*accept="\.svg,\.png,\.webp,\.jpg,\.jpeg,image\/svg\+xml,image\/png,image\/webp,image\/jpeg"/);
});
