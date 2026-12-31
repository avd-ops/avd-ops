// Deterministic verification of walkthrough local script paths, CLI flags, and archived repo exclusions.
// Run: node --test tests/walkthrough-paths.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

const WALKTHROUGH_FILES = [
  'docs/knowledge/getting-started/ai-ready-toolkit.md',
  'docs/knowledge/getting-started/estate-vault.md',
  'docs/knowledge/getting-started/remediate-and-swarm.md',
];

function extractRelativeScriptRefs(markdown) {
  const refs = new Set();
  for (const [, p] of markdown.matchAll(/(?:^|[\s(`"'])\.\/((?:brain|scripts)\/[A-Za-z0-9_./-]+\.(?:py|ps1|mjs|js|html))\b/gm)) {
    refs.add(p);
  }
  for (const [, p] of markdown.matchAll(/`((?:brain|scripts)\/[A-Za-z0-9_./-]+\.(?:py|ps1|mjs|js|html))`/g)) {
    refs.add(p);
  }
  return [...refs].sort();
}

test('all avd-ops local script paths and directories referenced in walkthroughs exist on disk', () => {
  for (const wf of WALKTHROUGH_FILES) {
    assert.ok(existsSync(join(root, wf)), `missing walkthrough ${wf}`);
    const md = read(wf);
    for (const relPath of extractRelativeScriptRefs(md)) {
      assert.ok(existsSync(join(root, relPath)), `${wf}: referenced path does not exist: ${relPath}`);
    }
  }

  for (const requiredDir of ['brain/knowledge', 'brain/knowledge/runbooks']) {
    assert.ok(existsSync(join(root, requiredDir)), `missing required directory ${requiredDir}`);
  }
});

test('CLI flags and parameters referenced in ai-ready-toolkit.md and estate-vault.md exist in avd-ops scripts', () => {
  const toolkitMd = read('docs/knowledge/getting-started/ai-ready-toolkit.md');
  const interrogatePy = read('scripts/interrogation/interrogate.py');
  for (const flag of ['--constraints', '--philosophy', '--answers', '--subset-splits', '--ordering', '--cohort-users', '--now', '--out']) {
    assert.ok(toolkitMd.includes(flag), `ai-ready-toolkit.md should document ${flag}`);
    assert.ok(interrogatePy.includes(`"${flag}"`), `interrogate.py missing flag ${flag}`);
  }

  const estateRagCli = read('brain/estate_rag/avd_estate_rag/cli.py');
  for (const flag of ['--root', '--privacy-mode', 'redacted', '--vault-root', 'serve-mcp', 'search', 'query', 'explain', 'diff', 'check']) {
    assert.ok(toolkitMd.includes(flag), `ai-ready-toolkit.md should document avd-estate-rag token ${flag}`);
    assert.ok(estateRagCli.includes(`"${flag}"`), `cli.py missing ${flag}`);
  }

  const vaultMd = read('docs/knowledge/getting-started/estate-vault.md');
  const secondBrainPs1 = read('brain/vault/avd_second_brain.ps1');
  for (const param of ['-BrainPath', '-Init', '-KnowledgePath', '-PackagePath']) {
    assert.ok(vaultMd.includes(param), `estate-vault.md should reference ${param}`);
    assert.ok(secondBrainPs1.includes(`$${param.slice(1)}`), `avd_second_brain.ps1 missing param ${param}`);
  }

  const findKnowledgePs1 = read('brain/scripts/Find-BrainKnowledge.ps1');
  for (const param of ['-Query', '-VaultPath']) {
    assert.ok(vaultMd.includes(param), `estate-vault.md should reference ${param}`);
    assert.ok(findKnowledgePs1.includes(`$${param.slice(1)}`), `Find-BrainKnowledge.ps1 missing param ${param}`);
  }

  const vaultHarvestPs1 = read('brain/scripts/Get-VaultHarvest.ps1');
  assert.ok(vaultMd.includes('-VaultPath'), 'estate-vault.md should reference -VaultPath for Get-VaultHarvest.ps1');
  assert.ok(vaultHarvestPs1.includes('$VaultPath'), 'Get-VaultHarvest.ps1 missing param -VaultPath');
});

test('avd-toolkit workbench paths and CLI flags referenced in remediate-and-swarm.md and ai-ready-toolkit.md exist when sibling checkout is present', () => {
  const toolkitCandidates = [
    process.env.AVD_TOOLKIT_ROOT,
    join(root, '../avd-toolkit'),
    join(root, '../../avd-toolkit'),
  ].filter(Boolean);
  const toolkitRoot = toolkitCandidates.find((p) => existsSync(join(p, 'workbench/remediate/scripts/server.mjs')));
  if (!toolkitRoot) {
    return;
  }

  const remediateMd = read('docs/knowledge/getting-started/remediate-and-swarm.md');
  const toolkitMd = read('docs/knowledge/getting-started/ai-ready-toolkit.md');

  for (const rel of ['workbench/remediate/scripts/server.mjs', 'portals/remediate/index.html', 'workbench/spikes/s1a/Invoke-Spike.ps1', 'workbench/mcp_server/avd_swarm_mcp/__main__.py']) {
    assert.ok(existsSync(join(toolkitRoot, rel)), `missing avd-toolkit file ${rel}`);
  }

  const serverMjs = readFileSync(join(toolkitRoot, 'workbench/remediate/scripts/server.mjs'), 'utf8');
  for (const flag of ['--vault', '--port']) {
    assert.ok(remediateMd.includes(flag), `remediate-and-swarm.md should document ${flag}`);
    assert.ok(serverMjs.includes(`'${flag}'`), `avd-toolkit workbench/remediate/scripts/server.mjs missing ${flag}`);
  }

  const spikePs1 = readFileSync(join(toolkitRoot, 'workbench/spikes/s1a/Invoke-Spike.ps1'), 'utf8');
  assert.ok(remediateMd.includes('-Provider Anthropic'));
  assert.ok(spikePs1.includes('$Provider') && spikePs1.includes('Anthropic'));

  const swarmMcpMain = readFileSync(join(toolkitRoot, 'workbench/mcp_server/avd_swarm_mcp/__main__.py'), 'utf8');
  for (const token of ['--egress-mode', 'redacted', '--vault', '--bundle-dir', '--switch-file', '--repo-root', 'approve-local']) {
    assert.ok(toolkitMd.includes(token), `ai-ready-toolkit.md should document avd-swarm-mcp token ${token}`);
    assert.ok(swarmMcpMain.includes(token), `avd_swarm_mcp/__main__.py missing ${token}`);
  }
});

test('no active getting-started walkthrough instructs cloning archived avd-second-brain or avd-remediate', () => {
  const dir = join(root, 'docs/knowledge/getting-started');
  const files = readdirSync(dir).filter((f) => f.endsWith('.md')).sort();
  assert.ok(files.length > 5);

  for (const f of files) {
    const md = read(`docs/knowledge/getting-started/${f}`);
    // Skip explicitly deprecated historical walkthrough (Decision 0030 / bounded-rsi-loop.md).
    if (f === 'bounded-rsi-loop.md' && /Deprecated reference/i.test(md)) {
      continue;
    }
    assert.doesNotMatch(
      md,
      /git clone\s+https:\/\/github\.com\/avd-ops\/(?:avd-second-brain|avd-remediate)\b/i,
      `${f}: must not instruct cloning archived avd-second-brain or avd-remediate`,
    );
    assert.doesNotMatch(
      md,
      /Set-Location\s+~\/(?:avd-second-brain|avd-remediate)\b/i,
      `${f}: must not Set-Location into archived ~/avd-second-brain or ~/avd-remediate`,
    );
  }
});

test('roadmap.json, issues.json, and build-roadmap.mjs exclude archived issues and hardcoded dates', () => {
  const roadmapDoc = JSON.parse(read('roadmap.json'));
  const issuesDoc = JSON.parse(read('site/data/issues.json'));
  const reposDoc = JSON.parse(read('repos.json'));
  const parkedRepos = new Set(reposDoc.repos.filter((r) => r.maturity === 'parked').map((r) => r.name));

  for (const item of roadmapDoc.items || []) {
    for (const archived of parkedRepos) {
      assert.ok(!item.issue.includes(`/${archived}/`), `roadmap.json items still references archived ${archived}: ${item.issue}`);
    }
  }
  for (const iss of issuesDoc.issues || []) {
    assert.ok(!parkedRepos.has(iss.repo), `site/data/issues.json still includes archived repo ${iss.repo}#${iss.number}`);
  }

  const buildRoadmapSrc = read('scripts/site/build-roadmap.mjs');
  assert.doesNotMatch(buildRoadmapSrc, /now\s*=\s*'2026-11-09'/, 'build-roadmap.mjs must not hardcode now = 2026-11-09');
});
