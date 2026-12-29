// Offline tests for MissionLZ schema snapshot extraction, drift detection, and contract invariants.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { extractMissionLzSnapshot, parseJsonBounded } from '../scripts/deploy/extract-missionlz-snapshot.mjs';
import { diffMissionLzSnapshots, evaluateMissionLzDrift } from '../scripts/deploy/watch-missionlz-drift.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');
const PINNED_SHA = '31545b31b8ba08c6acc35e2114f68864917c5e38';
const EXPECTED_DNS_KEYS = [
  'agentSvc',
  'azureAutomation',
  'websites',
  'websitesScm',
  'avdFeed',
  'avdGlobalFeed',
  'file',
  'queue',
  'table',
  'blob',
  'vault',
  'monitor',
  'ods',
  'oms',
  'sql',
];

test('committed missionlz-schema-snapshot.json matches offline fixtures and preserves upstream invariants', () => {
  const fixtureRoot = join(root, 'tests/fixtures/missionlz-snapshot');
  const extracted = extractMissionLzSnapshot(fixtureRoot, PINNED_SHA);
  const committed = JSON.parse(read('site/deploy/missionlz-schema-snapshot.json'));

  assert.deepEqual(extracted, committed);
  assert.equal(committed.schema, 'missionlz-schema-snapshot/v1');
  assert.equal(committed.source, 'https://github.com/Azure/missionlz');
  assert.equal(committed.ref, PINNED_SHA);
  assert.deepEqual(Object.keys(committed.templates).sort(), ['mlzCore', 'natGateway', 'vpnGateway']);

  assert.equal(committed.templates.mlzCore.billedDefaults.deployDefender, true);
  assert.equal(committed.templates.mlzCore.billedDefaults.logAnalyticsWorkspaceCappingDailyQuotaGb, -1);
  assert.equal(committed.templates.mlzCore.billedDefaults.firewallSkuTier, 'Premium');
  assert.equal(committed.templates.mlzCore.billedDefaults.logStorageSkuName, 'Standard_GRS');
  assert.deepEqual(committed.templates.mlzCore.secureStringParams, [
    'addsAdministratorPassword',
    'addsSafeModeAdminPassword',
    'linuxVmAdminPasswordOrKey',
    'windowsVmAdminPassword',
  ]);
  assert.deepEqual(committed.templates.vpnGateway.secureStringParams, ['sharedKey']);

  // Assert ALL nat-gateway hubVirtualNetworkResourceId split indices across solution.json, solution.bicep, and module.bicep.
  assert.deepEqual(committed.natGatewayQuirk.solutionJsonSplitIndices, [2, 4, 8, 10]);
  assert.deepEqual(committed.natGatewayQuirk.solutionBicepSplitIndices, [2, 4, 8, 10]);
  assert.deepEqual(committed.natGatewayQuirk.moduleBicepSplitIndices, [4]);
  assert.equal(committed.natGatewayQuirk.hasSubnetIndex10, true);

  // Assert MLZ-DefaultCollectionGroup rules including upstream duplicate Allow-KV-TCP.
  assert.equal(committed.defaultFirewallCollectionGroup.present, true);
  assert.equal(committed.defaultFirewallCollectionGroup.groupName, 'MLZ-DefaultCollectionGroup');
  assert.equal(committed.defaultFirewallCollectionGroup.allowKvTcpOccurrences, 2);
  assert.deepEqual(committed.defaultFirewallCollectionGroup.ruleNames, [
    'Allow-AAD-TCP',
    'Allow-ADDS-TCP',
    'Allow-ADDS-UDP',
    'Allow-ARM-TCP',
    'Allow-KMS-TCP',
    'Allow-KV-TCP',
    'Allow-LAW-TCP',
    'Allow-WindowsUpdate',
  ]);

  // Assert exact 15 emitted Private DNS zones (backup disabled in MissionLZ).
  assert.equal(committed.privateDnsZones.count, 15);
  assert.deepEqual(committed.privateDnsZones.keys, EXPECTED_DNS_KEYS);
  assert.equal(committed.privateDnsZones.backupDisabled, true);

  // Assert CMK invariants.
  assert.equal(committed.cmkInvariants.encryptionAtHostRequired, true);
  assert.equal(committed.cmkInvariants.purgeProtectionHardcoded, true);
  assert.equal(committed.cmkInvariants.usesRemoveVirtualMachineScript, true);

  execFileSync(process.execPath, [
    join(root, 'scripts/deploy/extract-missionlz-snapshot.mjs'),
    '--source', fixtureRoot,
    '--ref', PINNED_SHA,
    '--check', join(root, 'site/deploy/missionlz-schema-snapshot.json'),
  ]);
});

test('watch-missionlz-drift detects no-drift, nat-gateway quirk fix, and firewall rule changes offline', () => {
  const fixtureRoot = join(root, 'tests/fixtures/missionlz-snapshot');
  const snapPath = join(root, 'site/deploy/missionlz-schema-snapshot.json');
  const base = JSON.parse(read('site/deploy/missionlz-schema-snapshot.json'));

  const noDrift = evaluateMissionLzDrift({
    upstreamDir: fixtureRoot,
    snapshotPath: snapPath,
    skipOriginCheck: true,
    headShaOverride: PINNED_SHA,
  });
  assert.equal(noDrift.classification, 'no-drift');
  assert.equal(noDrift.changes.length, 0);

  const td = mkdtempSync(join(tmpdir(), 'avdops-mlz-drift-'));
  try {
    const mutated = join(td, 'repo');
    cpSync(fixtureRoot, mutated, { recursive: true });
    const natSolPath = join(mutated, 'src/add-ons/nat-gateway/solution.json');
    writeFileSync(natSolPath, readFileSync(natSolPath, 'utf8').replace('[10]', '[8]'), 'utf8');
    const mlzPath = join(mutated, 'src/mlz.json');
    writeFileSync(mlzPath, readFileSync(mlzPath, 'utf8').replace('Allow-KV-TCP', 'Allow-KV-Renamed'), 'utf8');
    const drifted = evaluateMissionLzDrift({
      upstreamDir: mutated,
      snapshotPath: snapPath,
      skipOriginCheck: true,
      headShaOverride: 'a'.repeat(40),
    });
    assert.equal(drifted.classification, 'contract-drift');
    assert.ok(drifted.changes.some((c) => c.category === 'natGatewayQuirk'));
    assert.ok(drifted.changes.some((c) => c.category === 'firewallRules'));

    // Optional parameter addition/removal MUST trigger contract-drift (not no-drift).
    const mutatedOpt = join(td, 'repo-opt');
    cpSync(fixtureRoot, mutatedOpt, { recursive: true });
    const natOptPath = join(mutatedOpt, 'src/add-ons/nat-gateway/solution.json');
    const natOptJson = JSON.parse(readFileSync(natOptPath, 'utf8'));
    natOptJson.parameters.extraOptionalFlag = { type: 'bool', defaultValue: false };
    writeFileSync(natOptPath, JSON.stringify(natOptJson, null, 2), 'utf8');
    const optDrifted = evaluateMissionLzDrift({
      upstreamDir: mutatedOpt,
      snapshotPath: snapPath,
      skipOriginCheck: true,
      headShaOverride: 'b'.repeat(40),
    });
    assert.equal(optDrifted.classification, 'contract-drift');
    assert.ok(optDrifted.changes.some((c) => c.category === 'totalParams' && c.templateKey === 'natGateway'));
    assert.ok(optDrifted.changes.some((c) => c.category === 'paramNames' && c.field === 'extraOptionalFlag' && c.changeKind === 'added'));
  } finally {
    rmSync(td, { recursive: true, force: true });
  }

  assert.equal(diffMissionLzSnapshots(base, base).length, 0);
  assert.throws(() => parseJsonBounded('{"__proto__":{}}'), /Disallowed JSON key/);
  assert.throws(() => extractMissionLzSnapshot(fixtureRoot, '31545b31'), /40-character/);
});

test('missionlz-contract.json contains zero dollar literals and keeps separate retail prices snapshot clean', () => {
  const contractRaw = read('site/deploy/missionlz-contract.json');
  assert.equal(contractRaw.includes('$'), false, 'missionlz-contract.json must contain zero dollar literals');
  const contract = JSON.parse(contractRaw);
  assert.equal(contract.schema, 'avdops-missionlz-contract/v1');
  assert.equal(contract.pinnedSha40, PINNED_SHA);
  assert.equal(contract.privateDnsUnionMapKeys.length, 16);
  assert.equal(contract.federalAvdConsumedDnsKeys.length, 9);
  assert.equal(Object.keys(contract.privateDnsZoneNameTemplates.commercial).length, 15);
  assert.equal(Object.keys(contract.privateDnsZoneNameTemplates.usgov).length, 15);

  const prices = JSON.parse(read('site/deploy/missionlz-retail-prices.snapshot.json'));
  assert.equal(prices.schema, 'missionlz-retail-prices/v1');
  assert.equal(prices.defaults.logAnalyticsOverrunUsd, 5.0);
  for (const r of ['centralus', 'eastus2', 'usgovvirginia']) {
    assert.ok(prices.regionScope.includes(r), `regionScope must include ${r}`);
  }
  const eastus2Meters = prices.items
    .filter((i) => i.cloud === 'commercial' && i.region === 'eastus2')
    .map((i) => i.meterKey)
    .sort();
  const centralusItems = prices.items.filter((i) => i.cloud === 'commercial' && i.region === 'centralus');
  assert.deepEqual(centralusItems.map((i) => i.meterKey).sort(), eastus2Meters);
  for (const item of centralusItems) {
    assert.ok(Number.isFinite(item.retailPrice) && item.retailPrice > 0, `positive price required for ${item.meterKey}`);
  }
  const centralByKey = Object.fromEntries(centralusItems.map((i) => [i.meterKey, i.retailPrice]));
  assert.equal(centralByKey['sentinel:PerGB'], 5.22);
  assert.equal(centralByKey['cmkTempVm:Standard_D2ds_v5'], 0.22);
  assert.equal(centralByKey['disk:P10_LRS'], 19.71);
  const basePrices = JSON.parse(read('site/deploy/retail-prices.snapshot.json'));
  const eastus2Pip = basePrices.items.find((i) => i.cloud === 'commercial' && i.region === 'eastus2' && i.meterKey === 'publicIp:Static');
  assert.equal(eastus2Pip.retailPrice, 0.005);
  for (const item of basePrices.items) {
    assert.equal(item.meterKey.startsWith('bastion:'), false);
    assert.equal(item.meterKey.startsWith('logAnalytics:'), false);
  }
});
