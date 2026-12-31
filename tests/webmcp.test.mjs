// WebMCP and Trusted Types safety tests for site/assets/webmcp.js and portal discovery parity.
// Run: node --test tests/webmcp.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { registerAvdOpsWebMcpTools } from '../site/assets/webmcp.js';
import { PORTAL_ROUTES } from '../workers/app-router/src/routes.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

test('site/assets/webmcp.js and customizer-core.js are Trusted Types clean with zero DOM/eval/script sinks', () => {
  for (const rel of ['site/assets/webmcp.js', 'site/assets/customizer-core.js']) {
    const src = read(rel).replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '');
    assert.doesNotMatch(src, /\.(?:innerHTML|outerHTML)\s*=/, `${rel}: unsafe HTML sink`);
    assert.doesNotMatch(src, /\b(?:insertAdjacentHTML|document\.write|document\.writeln)\s*\(/, `${rel}: unsafe DOM write`);
    assert.doesNotMatch(src, /\b(?:eval|Function)\s*\(/, `${rel}: dynamic code evaluation`);
    assert.doesNotMatch(src, /\bnew\s+Function\b/, `${rel}: Function constructor`);
    assert.doesNotMatch(src, /\b(?:setTimeout|setInterval)\s*\(\s*['"`]/, `${rel}: string timer evaluation`);
    assert.doesNotMatch(src, /createElement\s*\(\s*['"`]script['"`]\s*\)/i, `${rel}: dynamic script creation`);
    assert.doesNotMatch(src, /\b(?:scriptURL|trustedTypes)\b/, `${rel}: unexpected script URL/policy manipulation`);
    assert.doesNotMatch(src, /\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon|EventSource)\s*\(/, `${rel}: network call`);
  }
});

test('webmcp.js /linecheck/ uses active repo avd-ops and matches PORTAL_ROUTES', async () => {
  const tools = new Map();
  const res = registerAvdOpsWebMcpTools({
    win: {
      toolManager: { registerTool: (def) => tools.set(def.name, def) },
      addEventListener: () => {},
    },
    doc: {},
    includeCustomizer: true,
  });
  assert.equal(res.api, 'toolManager');

  const portalsOut = await tools.get('list_demo_portals').execute();
  assert.equal(portalsOut.mode, 'static-sample');
  assert.equal(portalsOut.portals.length, PORTAL_ROUTES.length);

  const byUrl = new Map(portalsOut.portals.map((p) => [p.url, p]));
  const linecheck = byUrl.get('https://avd-ops.app/linecheck/');
  assert.ok(linecheck, 'missing /linecheck/ portal');
  assert.equal(linecheck.repo, 'https://github.com/avd-ops/avd-ops');
  assert.doesNotMatch(JSON.stringify(portalsOut), /avd-linecheck/);

  for (const route of PORTAL_ROUTES) {
    const expectedUrl = route.origin ? `${route.origin}/` : `https://avd-ops.app${route.prefix}/`;
    const portal = byUrl.get(expectedUrl);
    assert.ok(portal, `webmcp.js missing portal ${expectedUrl}`);
    assert.equal(portal.title, route.title);
    assert.equal(portal.repo, `https://github.com/avd-ops/${route.repo}`);
  }

  const discovery = await tools.get('get_site_discovery').execute();
  assert.equal(discovery.app.origin, 'https://avd-ops.app');
  assert.equal(discovery.docs.origin, 'https://avd-ops.dev');

  const nullCssOut = await tools.get('generate_adopter_theme_css').execute(null);
  assert.equal(nullCssOut.contrast.ok, true);
  assert.match(nullCssOut.css, /--accent:/);
});
