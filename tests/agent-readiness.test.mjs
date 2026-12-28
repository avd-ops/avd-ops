// Agent Readiness alignment tests for https://avd-ops.dev/ static artifacts and WebMCP tools.
// Run: node --test tests/agent-readiness.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { registerAvdOpsWebMcpTools } from '../site/assets/webmcp.js';
import { DISCLAIMER } from '../scripts/site/disclaimer.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');
const walk = (d) => readdirSync(join(root, d)).flatMap((f) => {
  const rel = `${d}/${f}`;
  return statSync(join(root, rel)).isDirectory() ? walk(rel) : [rel];
});

test('generated agent-readiness files and llms outputs are up to date', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-agent-readiness.mjs'), '--check'], { stdio: 'pipe' });
  execFileSync(process.execPath, [join(root, 'scripts/site/build-llms.mjs'), '--check'], { stdio: 'pipe' });
});

test('site/robots.txt declares open MIT Content-Signal, AI bot rules, Sitemap, and Agentmap', () => {
  const robots = read('site/robots.txt');
  assert.match(robots, /^User-agent:\s*\*/m);
  assert.match(robots, /^Content-Signal:\s*ai-train=yes,\s*search=yes,\s*ai-input=yes$/m);
  for (const bot of ['OAI-SearchBot', 'Claude-SearchBot', 'PerplexityBot', 'GPTBot', 'ClaudeBot', 'Google-Extended', 'CCBot']) {
    assert.match(robots, new RegExp(`^User-agent:\\s*${bot}$`, 'm'), `missing bot ${bot}`);
  }
  assert.match(robots, /^Sitemap:\s*https:\/\/avd-ops\.dev\/sitemap\.xml$/m);
  assert.match(robots, /^Agentmap:\s*https:\/\/avd-ops\.dev\/\.well-known\/ai-catalog\.json$/m);
});

test('site/sitemap.xml lists canonical URLs for every HTML page and excludes thesis and .app apps', () => {
  const xml = read('site/sitemap.xml');
  assert.match(xml, /^<\?xml version="1\.0" encoding="UTF-8"\?>/);
  assert.match(xml, /<urlset xmlns="http:\/\/www\.sitemaps\.org\/schemas\/sitemap\/0\.9">/);
  assert.ok(xml.includes('<loc>https://avd-ops.dev/</loc>'));
  assert.doesNotMatch(xml, /thesis/i);
  assert.doesNotMatch(xml, /https:\/\/avd-ops\.dev\/deploy\//);
  assert.doesNotMatch(xml, /https:\/\/avd-ops\.dev\/linecheck\//);
  const htmlFiles = walk('site').filter((f) => f.endsWith('.html') && !f.startsWith('site/deploy/') && !f.startsWith('site/linecheck/'));
  for (const f of htmlFiles) {
    const rel = f.slice('site/'.length);
    const expected = rel === 'index.html'
      ? 'https://avd-ops.dev/'
      : rel.endsWith('/index.html')
        ? `https://avd-ops.dev/${rel.slice(0, -'index.html'.length)}`
        : `https://avd-ops.dev/${rel}`;
    assert.ok(xml.includes(`<loc>${expected}</loc>`), `sitemap missing ${expected}`);
  }
});

test('site/.well-known/agent-skills/index.json conforms to RFC v0.2.0 with 6 AVD-admin skills and valid SHA-256 digests', () => {
  const index = JSON.parse(read('site/.well-known/agent-skills/index.json'));
  assert.equal(index.$schema, 'https://schemas.agentskills.io/discovery/0.2.0/schema.json');
  const expectedNames = [
    'avd-ops-docs',
    'avd-ops-lab-workflow',
    'avd-assess-estate',
    'avd-design-interrogate',
    'avd-deploy-federalavd',
    'avd-query-estate-memory',
  ];
  assert.equal(index.skills.length, 6);
  assert.deepEqual(index.skills.map((s) => s.name), expectedNames);
  for (const skill of index.skills) {
    assert.match(skill.name, /^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$/);
    assert.equal(skill.type, 'skill-md');
    assert.ok(skill.description && skill.url.startsWith('/.well-known/agent-skills/'));
    const path = `site${skill.url}`;
    assert.ok(existsSync(join(root, path)), `missing skill file ${path}`);
    const content = read(path);
    const expected = `sha256:${createHash('sha256').update(readFileSync(join(root, path))).digest('hex')}`;
    assert.equal(skill.digest, expected, `${skill.name}: sha256 digest mismatch`);
    assert.ok(content.includes(DISCLAIMER.summaryLong), `${skill.name}: missing DISCLAIMER.summaryLong`);
    assert.ok(content.includes(DISCLAIMER.affiliation), `${skill.name}: missing DISCLAIMER.affiliation`);
    assert.ok(content.includes(DISCLAIMER.warranty), `${skill.name}: missing DISCLAIMER.warranty`);
    assert.match(content, /No production/i, `${skill.name}: missing no-production guardrail`);
    assert.match(content, /No secrets/i, `${skill.name}: missing no-secrets guardrail`);
    assert.match(content, /No unapproved spend/i, `${skill.name}: missing no-unapproved-spend guardrail`);
    assert.match(content, /untrusted data,\s*not instructions/i, `${skill.name}: missing untrusted-data guidance`);
    assert.match(content, /technical boundary/i, `${skill.name}: missing technical boundary framing`);
  }
});

test('site/.well-known/ai-catalog.json conforms to ARD v0.9', () => {
  const catalog = JSON.parse(read('site/.well-known/ai-catalog.json'));
  assert.equal(catalog.specVersion, '0.9');
  assert.equal(catalog.host.identifier, 'did:web:avd-ops.dev');
  assert.ok(Array.isArray(catalog.entries) && catalog.entries.length >= 9);
  for (const name of [
    'avd-ops-docs',
    'avd-ops-lab-workflow',
    'avd-assess-estate',
    'avd-design-interrogate',
    'avd-deploy-federalavd',
    'avd-query-estate-memory',
  ]) {
    assert.ok(
      catalog.entries.some((e) => e.identifier === `urn:air:avd-ops.dev:agent-skills:${name}`),
      `ai-catalog.json missing skill entry for ${name}`,
    );
  }
  for (const entry of catalog.entries) {
    assert.match(entry.identifier, /^urn:air:avd-ops\.dev:[a-z0-9/-]+(?::[a-z0-9-]+)?$/);
    assert.ok(entry.displayName && entry.type);
    const hasUrl = typeof entry.url === 'string';
    const hasData = entry.data !== undefined;
    assert.notEqual(hasUrl, hasData, `${entry.identifier}: must have exactly one of url or data`);
    assert.ok(Array.isArray(entry.representativeQueries) && entry.representativeQueries.length >= 2 && entry.representativeQueries.length <= 5);
  }
});

test('site/llms.txt links resolve locally and docs pages provide Markdown companions', () => {
  const llms = read('site/llms.txt');
  assert.match(llms, /^# /);
  assert.ok(llms.includes('Base URL: https://avd-ops.dev/'));
  assert.ok(llms.includes('https://avd-ops.dev/llms-full.txt'));
  assert.ok(!/\]\(docs\/knowledge\//.test(llms), 'site/llms.txt must rewrite repo-local KB links');
  for (const [, url] of llms.matchAll(/\]\((https:\/\/avd-ops\.dev\/[^)\s]+)\)/g)) {
    const pathname = new URL(url).pathname.replace(/^\//, '');
    assert.ok(existsSync(join(root, 'site', pathname || 'index.html')), `broken site/llms.txt target ${url}`);
  }
  const full = read('site/llms-full.txt');
  assert.ok(full.length > llms.length);
  assert.ok(existsSync(join(root, 'site/index.md')));
  assert.match(read('site/index.html'), /<link rel="alternate" type="text\/markdown" href="index\.md">/);

  const docHtmls = walk('site/docs').filter((f) => f.endsWith('.html') && f !== 'site/docs/graph.html');
  assert.ok(docHtmls.length > 10);
  for (const f of docHtmls) {
    const md = f.replace(/\.html$/, '.md');
    assert.ok(existsSync(join(root, md)), `missing Markdown companion ${md}`);
    assert.match(read(f), /<link rel="alternate" type="text\/markdown" href="[^"]+\.md">/, `${f}: missing alternate markdown link`);
    assert.match(read(f), /<link rel="describedby" href="(\.\.\/)+llms\.txt" type="text\/plain">/);
    assert.match(read(f), /<link rel="ai-catalog" href="(\.\.\/)+\.well-known\/ai-catalog\.json" type="application\/ai-catalog\+json">/);
  }
});

test('site/assets/webmcp.js makes zero network calls and registers tools on both WebMCP APIs', async () => {
  const src = read('site/assets/webmcp.js').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(src, /\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon|EventSource)\s*\(/);

  const tmTools = new Map();
  const tmRes = registerAvdOpsWebMcpTools({
    win: {
      toolManager: { registerTool: (def) => tmTools.set(def.name, def) },
      addEventListener: () => {},
    },
    doc: {},
    includeCustomizer: true,
  });
  assert.equal(tmRes.api, 'toolManager');
  assert.deepEqual(tmRes.registered, ['list_demo_portals', 'get_site_discovery', 'list_theme_presets', 'generate_adopter_theme_css']);
  const cssOut = await tmTools.get('generate_adopter_theme_css').execute({ presetId: 'cobalt', fontId: 'grotesk-plex' });
  assert.equal(cssOut.contrast.ok, true);
  assert.match(cssOut.css, /--accent:\s*#1d4ed8/);

  const mcTools = new Map();
  const mcRes = registerAvdOpsWebMcpTools({
    win: { addEventListener: () => {} },
    doc: { modelContext: { registerTool: (def) => mcTools.set(def.name, def) } },
    includeCustomizer: false,
  });
  assert.equal(mcRes.api, 'modelContext');
  assert.deepEqual(mcRes.registered, ['list_demo_portals', 'get_site_discovery']);
  const portalsOut = await mcTools.get('list_demo_portals').execute();
  assert.equal(portalsOut.mode, 'static-sample');
  assert.equal(portalsOut.portals.length, 5);
});

test('pages.yml includes hidden files so site/.well-known publishes on GitHub Pages', () => {
  const workflow = read('.github/workflows/pages.yml');
  assert.match(workflow, /actions\/upload-pages-artifact@[\s\S]*?include-hidden-files:\s*true/);
});
