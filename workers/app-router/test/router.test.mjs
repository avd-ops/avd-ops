import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PORTAL_ROUTES, resolveTarget } from '../src/routes.mjs';
import { renderHubHtml } from '../src/hub.mjs';
import { handleRequest } from '../src/index.mjs';

test('resolveTarget routes root to hub and portal prefixes to upstreams', () => {
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/')), { kind: 'hub' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/index.html')), { kind: 'hub' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy')), { kind: 'redirect', location: '/deploy/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy?demo=1')), { kind: 'redirect', location: '/deploy/?demo=1' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/deploy/')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.github.io/avd-landing-zone/portal/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assess/app.js')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.github.io/avd-current-state/portal/app.js'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assets/avd-ops.css')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.dev/assets/avd-ops.css'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/customizer')), { kind: 'redirect', location: '/customizer/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/customizer/')), { kind: 'customizer' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assistant')), { kind: 'redirect', location: '/assistant/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/assistant/')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.github.io/avd-swarm/'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/migrate')), {
    kind: 'redirect',
    location: 'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
  });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/benchmark')), { kind: 'redirect', location: '/benchmark/' });
  assert.deepEqual(resolveTarget(new URL('https://avd-ops.app/benchmark/profile')), {
    kind: 'proxy',
    targetUrl: 'https://avd-ops.github.io/avd-benchmark/portal/profile'
  });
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
    assert.ok(html.includes(`href="${r.prefix}/"`), `hub links ${r.prefix}/`);
  }

  const custRes = await handleRequest(new Request('https://avd-ops.app/customizer/'));
  assert.equal(custRes.status, 200);
  assert.match(await custRes.text(), /id="customizer-panel"/);

  const proxyRes = await handleRequest(
    new Request('https://avd-ops.app/deploy/'),
    async (targetUrl) => {
      assert.equal(targetUrl, 'https://avd-ops.github.io/avd-landing-zone/portal/');
      return new Response('ok', {
        status: 200,
        headers: { 'content-type': 'text/html', 'set-cookie': 'secret=1' }
      });
    }
  );
  assert.equal(proxyRes.status, 200);
  assert.equal(proxyRes.headers.get('set-cookie'), null);
  assert.equal(proxyRes.headers.get('x-avd-ops-demo'), 'static-sample');
  assert.equal(await proxyRes.text(), 'ok');
});

test('renderHubHtml stays clean of inline styles and private banned terms', () => {
  const html = renderHubHtml();
  const { banned } = JSON.parse(readFileSync(new URL('../../../repos.json', import.meta.url), 'utf8'));
  const re = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  assert.match(html, /class="iconbtn customize"/);
  assert.doesNotMatch(html, /<style|style="/);
  assert.doesNotMatch(html, re);
});
