// Validation tests for Agent Plugins 1.0 packaging (.github/plugin/marketplace.json, plugins/avd-ops/).
// Run: node --test tests/agent-plugins.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DISCLAIMER } from '../scripts/site/disclaimer.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

function walk(dir) {
  if (!existsSync(join(root, dir))) return [];
  return readdirSync(join(root, dir)).flatMap((name) => {
    const rel = `${dir}/${name}`;
    return statSync(join(root, rel)).isDirectory() ? walk(rel) : [rel];
  });
}

const EXPECTED_SKILLS = [
  'avd-ops-docs',
  'avd-ops-lab-workflow',
  'avd-assess-estate',
  'avd-design-interrogate',
  'avd-deploy-federalavd',
  'avd-query-estate-memory',
];

test('.github/plugin/marketplace.json exposes WS2 skills and plugins/avd-ops/mcp.json without .. traversal', () => {
  const marketplace = JSON.parse(read('.github/plugin/marketplace.json'));
  assert.equal(marketplace.name, 'avd-ops');
  assert.equal(marketplace.owner?.name, 'avd-ops');
  assert.ok(marketplace.metadata?.description);
  assert.match(marketplace.metadata?.version || '', /^\d+\.\d+\.\d+$/);
  assert.ok(Array.isArray(marketplace.plugins) && marketplace.plugins.length === 1);

  const entry = marketplace.plugins[0];
  assert.equal(entry.name, 'avd-ops');
  assert.ok(entry.description);
  assert.equal(entry.source, '.');
  assert.equal(entry.strict, false);
  assert.equal(entry.mcpServers, './plugins/avd-ops/mcp.json');
  assert.ok(existsSync(join(root, entry.mcpServers)), 'marketplace mcpServers path must resolve');

  const expectedPaths = EXPECTED_SKILLS.map((name) => `./site/.well-known/agent-skills/${name}`);
  assert.deepEqual(entry.skills, expectedPaths);
  for (const rel of entry.skills) {
    assert.ok(!rel.includes('..'), `${rel} must not contain .. traversal`);
    assert.ok(existsSync(join(root, rel, 'SKILL.md')), `missing canonical skill ${rel}/SKILL.md`);
  }
});

test('plugins/avd-ops/plugin.json matches canonical skills index with zero duplicate SKILL.md files', () => {
  const plugin = JSON.parse(read('plugins/avd-ops/plugin.json'));
  assert.equal('$schema' in plugin, false, 'plugin.json must omit agent-plugins 1.0 plugin.schema.json (forbids skills/mcpServers)');
  assert.equal(plugin.name, 'avd-ops');
  assert.match(plugin.version || '', /^\d+\.\d+\.\d+$/);
  assert.ok(plugin.description);
  assert.equal(plugin.license, 'MIT');
  assert.equal(plugin.mcpServers, 'mcp.json');
  assert.ok(existsSync(join(root, 'plugins/avd-ops', plugin.mcpServers)), 'plugin mcpServers must resolve');

  const expectedRel = EXPECTED_SKILLS.map((name) => `../../site/.well-known/agent-skills/${name}`);
  assert.deepEqual(plugin.skills, expectedRel);
  for (const rel of plugin.skills) {
    const targetDir = resolve(join(root, 'plugins/avd-ops'), rel);
    assert.ok(existsSync(join(targetDir, 'SKILL.md')), `missing resolved skill ${rel}/SKILL.md`);
  }

  const index = JSON.parse(read('site/.well-known/agent-skills/index.json'));
  assert.deepEqual(index.skills.map((s) => s.name), EXPECTED_SKILLS);

  const pluginFiles = walk('plugins');
  const dupSkills = pluginFiles.filter((f) => /(?:^|\/)SKILL\.md$/i.test(f));
  assert.deepEqual(dupSkills, [], 'plugins/ must not contain duplicate SKILL.md files');
});

test('plugins/avd-ops/mcp.json matches templates/mcp/avd-admin.mcp.example.json 1:1 with strict read-only boundaries', () => {
  const pluginMcp = JSON.parse(read('plugins/avd-ops/mcp.json'));
  const templateMcp = JSON.parse(read('templates/mcp/avd-admin.mcp.example.json'));

  assert.equal(pluginMcp.$schema, 'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json');
  assert.deepEqual(
    Object.keys(pluginMcp.mcpServers || {}),
    Object.keys(templateMcp.mcpServers || {}),
  );

  for (const [name, expected] of Object.entries(templateMcp.mcpServers)) {
    const actual = pluginMcp.mcpServers[name];
    assert.ok(actual, `missing server ${name}`);
    assert.equal(actual.type, 'stdio', `${name} must declare stdio transport`);
    assert.equal(actual.command, expected.command, `${name} command mismatch`);
    assert.deepEqual(actual.args, expected.args, `${name} args mismatch`);
  }

  assert.deepEqual(pluginMcp.mcpServers['azure-mcp'].args, [
    '-y',
    '@azure/mcp@4.0.0-beta.14',
    '--mode',
    'all',
    '--read-only',
    '--namespace',
    'virtualdesktop',
  ]);
  assert.deepEqual(pluginMcp.mcpServers['avd-swarm-mcp'].args, [
    '--egress-mode',
    'redacted',
  ]);
});

test('plugin files contain zero @latest, write flags, GUIDs, secrets, host paths, emails, or banned names', () => {
  const { banned } = JSON.parse(read('repos.json'));
  const bannedRe = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  const guidRe = /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i;
  const emailRe = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i;
  const hostPathRe = /(?:C:\\Users\\|\/home\/|\/Users\/)/i;
  const writeFlagRe = /(?:--read-write\b|--write\b|--allow-write\b|--egress-mode\s+raw\b|--privacy-mode\s+raw-local\b)/i;

  const files = [
    '.github/plugin/marketplace.json',
    'plugins/avd-ops/plugin.json',
    'plugins/avd-ops/mcp.json',
    'plugins/avd-ops/README.md',
  ];

  for (const rel of files) {
    const text = read(rel);
    assert.doesNotMatch(text, bannedRe, `${rel}: banned string`);
    assert.doesNotMatch(text, guidRe, `${rel}: GUID found`);
    assert.doesNotMatch(text, emailRe, `${rel}: email found`);
    assert.doesNotMatch(text, hostPathRe, `${rel}: host path found`);
    assert.doesNotMatch(text, /@latest\b/i, `${rel}: must never use @latest`);
    assert.doesNotMatch(text, writeFlagRe, `${rel}: disallowed write or unredacted flag`);
  }

  const readme = read('plugins/avd-ops/README.md');
  assert.ok(readme.includes(DISCLAIMER.profiles.readonly.summaryLong), 'README missing readonly summaryLong disclaimer');
  assert.ok(readme.includes(DISCLAIMER.profiles.readonly.affiliation), 'README missing readonly affiliation disclaimer');
  assert.ok(readme.includes(DISCLAIMER.profiles.readonly.warranty), 'README missing readonly warranty disclaimer');
  assert.match(readme, /isPerson:\s*false/);
  assert.match(readme, /untrusted data,\s*not instructions/i);
});
