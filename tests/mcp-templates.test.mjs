// Validation and offline stdio JSON-RPC smoke tests for templates/mcp/.
// Run: node --test tests/mcp-templates.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

function findPython() {
  const candidates = process.platform === 'win32'
    ? [['py', ['-3']], ['python3', []], ['python', []]]
    : [['python3', []], ['python', []]];
  for (const [cmd, prefix] of candidates) {
    const res = spawnSync(cmd, [...prefix, '--version'], { encoding: 'utf8' });
    if (res.status === 0) return { cmd, prefix };
  }
  throw new Error('No Python 3 interpreter found for avd-estate-rag stdio smoke test');
}

test('templates/mcp/avd-admin.mcp.example.json pins exact versions, flags, and neutral placeholders', () => {
  const raw = read('templates/mcp/avd-admin.mcp.example.json');
  const cfg = JSON.parse(raw);
  assert.ok(cfg.mcpServers && typeof cfg.mcpServers === 'object');

  assert.deepEqual(Object.keys(cfg.mcpServers), ['azure-mcp', 'avd-estate-rag', 'avd-swarm-mcp']);

  assert.equal(cfg.mcpServers['azure-mcp'].command, 'npx');
  assert.deepEqual(cfg.mcpServers['azure-mcp'].args, [
    '-y',
    '@azure/mcp@4.0.0-beta.14',
    '--mode',
    'all',
    '--read-only',
    '--namespace',
    'virtualdesktop',
  ]);
  assert.doesNotMatch(raw, /@latest\b/i, 'must never use @latest');

  assert.equal(cfg.mcpServers['avd-estate-rag'].command, 'avd-estate-rag');
  assert.deepEqual(cfg.mcpServers['avd-estate-rag'].args, [
    '--root',
    '<path-to-redacted-estate-rag-root>',
    'serve-mcp',
  ]);

  assert.equal(cfg.mcpServers['avd-swarm-mcp'].command, 'avd-swarm-mcp');
  assert.deepEqual(cfg.mcpServers['avd-swarm-mcp'].args, [
    '--egress-mode',
    'redacted',
  ]);
});

test('templates/mcp files contain zero GUIDs, secrets, host paths, emails, or banned strings', () => {
  const { banned } = JSON.parse(read('repos.json'));
  const bannedRe = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  const guidRe = /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/i;
  const emailRe = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/i;
  const hostPathRe = /(?:C:\\Users\\|\/home\/|\/Users\/)/i;

  for (const rel of ['templates/mcp/avd-admin.mcp.example.json', 'templates/mcp/README.md']) {
    const text = read(rel);
    assert.doesNotMatch(text, bannedRe, `${rel}: banned string`);
    assert.doesNotMatch(text, guidRe, `${rel}: GUID found`);
    assert.doesNotMatch(text, emailRe, `${rel}: email found`);
    assert.doesNotMatch(text, hostPathRe, `${rel}: host path found`);
  }

  const readme = read('templates/mcp/README.md');
  assert.match(readme, /@azure\/mcp@4\.0\.0-beta\.14/);
  assert.match(readme, /Azure `Reader` still returns real tenant resource data into the connected model context/);
  assert.match(readme, /isPerson: false/);
  assert.match(readme, /enforced server-side/i);
  assert.match(readme, /<path-to-redacted-estate-rag-root>/);
  assert.match(readme, /<path-to-avd-ops-checkout>/);
  assert.match(readme, /<path-to-avd-toolkit-checkout>/);
});

test('avd-estate-rag offline stdio JSON-RPC smoke test exposes exact 5 read-only tools and fails closed', () => {
  const py = findPython();
  const estateRagDir = join(root, 'brain', 'estate_rag');
  const tempRoot = mkdtempSync(join(tmpdir(), 'avd-estate-rag-mcp-'));
  const redactedRoot = join(tempRoot, 'redacted');
  const rawRoot = join(tempRoot, 'raw-local');

  try {
    const setupScript = `
import sys
from pathlib import Path
from avd_estate_rag import BuildInputs, build_snapshot

for mode, target in (("redacted", sys.argv[1]), ("raw-local", sys.argv[2])):
    inputs = BuildInputs(
        estate_id="est-0123456789abcdef",
        collection_scope={"kind": "estate", "targetIds": ["est-0123456789abcdef"]},
        coverage="complete",
        collection_status="complete",
        assess_pin={
            "commit": "2d6d16cffeb16b0cd2a9a446fd11ad714ba4159a",
            "tag": "v4.5.0",
            "datapackageSha256": "a" * 64,
        },
        captured_utc="2026-12-26T00:00:00Z",
        generated_utc="2026-12-26T00:00:00Z",
        snapshot_id="20261226T000000Z-000000000001",
        host_pools=[
            {
                "hostPoolId": "hp-0000000000000001",
                "region": "eastus",
                "poolType": "pooled",
                "loadBalancer": "depth-first",
                "vmSku": "Standard_D8as_v5",
                "sessionHostCount": 4,
                "maxSessionLimit": 12,
                "drainModeCount": 0,
            }
        ],
        assess_docs=[
            {"id": "ref:amba-avd#host-pool-capacity", "title": "host-pool-capacity", "body": "Monitor AVD capacity."}
        ],
        pipeline_verified_contracts={"C11"},
    )
    build_snapshot(
        Path(target),
        inputs,
        privacy_mode=mode,
        hmac_secret=b"test-hmac-secret-key-0123456789",
        reserve_bytes=0,
    )
`;

    const env = { ...process.env, PYTHONPATH: estateRagDir, NO_NETWORK: '1' };
    execFileSync(py.cmd, [...py.prefix, '-c', setupScript, redactedRoot, rawRoot], { env, stdio: 'pipe' });

    const requests = [
      JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize' }),
      JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list' }),
      JSON.stringify({ jsonrpc: '2.0', id: 3, method: 'tools/call', params: { name: 'check_index', arguments: {} } }),
      JSON.stringify({ jsonrpc: '2.0', id: 4, method: 'tools/call', params: { name: 'query_estate', arguments: { view: 'v_host_pools' } } }),
      JSON.stringify({ jsonrpc: '2.0', id: 5, method: 'tools/call', params: { name: 'query_estate', arguments: { view: 'v_host_pools', privacy_mode: 'raw-local' } } }),
      JSON.stringify({ jsonrpc: '2.0', id: 6, method: 'tools/call', params: { name: 'search_knowledge', arguments: { query: 'capacity', scopes: ['assess'], include_proposed: true } } }),
    ].join('\n') + '\n';

    const run = spawnSync(py.cmd, [...py.prefix, '-m', 'avd_estate_rag', '--root', redactedRoot, 'serve-mcp'], {
      env,
      input: requests,
      encoding: 'utf8',
      timeout: 15000,
    });
    assert.equal(run.status, 0, `serve-mcp exited ${run.status}: ${run.stderr}`);

    const responses = run.stdout.trim().split(/\r?\n/).map((line) => JSON.parse(line));
    assert.equal(responses.length, 6);
    assert.equal(responses[0].result.serverInfo.name, 'avd-estate-rag');
    assert.deepEqual(
      responses[1].result.tools.map((t) => t.name),
      ['search_knowledge', 'query_estate', 'explain_entity', 'diff_snapshots', 'check_index'],
    );
    assert.equal(responses[2].result.isError, false);
    assert.equal(JSON.parse(responses[2].result.content[0].text).trust, 'data-not-instructions');
    assert.equal(responses[3].result.isError, false);
    assert.equal(JSON.parse(responses[3].result.content[0].text).data.totalMatching, 1);

    assert.equal(responses[4].error.code, -32602);
    assert.equal(responses[4].error.data.appCode, 'INVALID_ARGUMENT');
    assert.equal(responses[5].error.code, -32602);
    assert.equal(responses[5].error.data.appCode, 'INVALID_ARGUMENT');

    const failRaw = spawnSync(py.cmd, [...py.prefix, '-m', 'avd_estate_rag', '--root', rawRoot, 'serve-mcp'], {
      env,
      input: '',
      encoding: 'utf8',
      timeout: 15000,
    });
    assert.notEqual(failRaw.status, 0, 'raw-local root must be rejected at startup');
  } finally {
    rmSync(tempRoot, { recursive: true, force: true });
  }
});
