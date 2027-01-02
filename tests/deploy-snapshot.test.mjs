// Offline tests for FederalAVD schema snapshot extraction, full param inventory, bounds, and static security rules.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { cpSync, mkdirSync, readFileSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import {
  extractFullParamSnapshot,
  extractSnapshot,
  parseJsonBounded,
} from '../scripts/deploy/extract-federalavd-snapshot.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

test('hash-locked federalavd-handoff.schema.json and caf-binding.schema.json match avd-toolkit pins byte for byte', () => {
  const lock = JSON.parse(read('site/deploy/federalavd-handoff.lock.json'));
  assert.match(lock.commit, /^[0-9a-f]{40}$/);
  assert.equal(lock.source, 'https://github.com/avd-ops/avd-toolkit');
  const raw = readFileSync(join(root, 'site/deploy/federalavd-handoff.schema.json'));
  const sha = createHash('sha256').update(raw).digest('hex');
  assert.equal(sha, lock.sha256);

  const cafLock = JSON.parse(read('site/deploy/caf-binding.lock.json'));
  assert.match(cafLock.commit, /^[0-9a-f]{40}$/);
  assert.equal(cafLock.source, 'https://github.com/avd-ops/avd-toolkit');
  assert.equal(cafLock.path, 'standards/contracts/schemas/caf-binding.schema.json');
  const cafRaw = readFileSync(join(root, 'site/deploy/caf-binding.schema.json'));
  assert.equal(cafRaw.length, 13575);
  const cafSha = createHash('sha256').update(cafRaw).digest('hex');
  assert.equal(cafSha, cafLock.sha256);
  assert.equal(cafSha, '1d9f352935882038cae1d99002ea54cf2dd7291a0ddd9865b21c3761ce07e6f6');
});

test('committed federalavd-naming-snapshot.json captures pinned FederalAVD naming rules without entering deploy-data.js', () => {
  const naming = JSON.parse(read('site/deploy/federalavd-naming-snapshot.json'));
  assert.equal(naming.schema, 'federalavd-naming-snapshot/v1');
  assert.equal(naming.source, 'https://github.com/Azure/FederalAVD');
  assert.equal(naming.ref, '83fd7b29e25311a0761f48c06b45209946de55cf');
  assert.deepEqual(naming.defaults.components, ['resourceType', 'workload', 'purpose', 'location']);
  assert.equal(naming.limits.deploymentVm, 15);
  assert.equal(naming.limits.fslogixProfileStoragePrefix, 13);
  assert.equal(naming.limits.imageManagementStoragePrefix, 5);
  assert.equal(Object.keys(naming.resourceTypes).length, 36);
  assert.equal(Object.keys(naming.resources).length, 47);
  assert.equal(Object.keys(naming.resourceAbbreviations).length, 37);
  assert.equal(naming.patterns.osDiskNamePattern, 'SHNAME-osdisk');
  assert.equal(naming.locations.AzureCloud.eastus2.abbreviation, 'use2');
  assert.equal(naming.locations.AzureUSGovernment.usgovvirginia.abbreviation, 'va');
  assert.equal(naming.locations.other.north.abbreviation, 'no');

  const deployData = read('site/deploy/deploy-data.js');
  assert.equal(deployData.includes('"resourceTypes"'), false);
  assert.equal(deployData.includes('federalavd-naming-snapshot/v1'), false);
  assert.equal(deployData.includes('avd-caf-binding/v1'), false);
});

test('extract-federalavd-snapshot runs strictly offline on committed fixtures and detects slim + full drift', () => {
  const fixtureRoot = join(root, 'tests/fixtures/federalavd-snapshot');
  const sha40 = '83fd7b29e25311a0761f48c06b45209946de55cf';
  const snap = extractSnapshot(fixtureRoot, sha40);
  assert.equal(snap.schema, 'federalavd-schema-snapshot/v1');
  assert.equal(snap.anfPoolSizeTiBDefault, 4);
  assert.equal(snap.templates.sharedServices.tagParamShape, 'scoped-resourceGroups');
  assert.equal(snap.templates.networking.tagParamShape, 'flat');
  assert.deepEqual(snap.templates.networking.allowedValues.defaultRouting, ['default', 'nva', 'nat']);
  assert.equal(snap.templates.networking.billedDefaults.deployDDoSNetworkProtection, false);
  assert.equal(snap.templates.networking.billedDefaults.virtualNetworkGatewayOnHub, false);
  assert.equal(snap.templates.sharedServices.billedDefaults.keyVaultRetentionInDays, 90);
  assert.ok(snap.templates.hostpool.outputs.includes('hostResouceGroupId'));
  assert.deepEqual(snap.templates.automatedHostPool.identitySolutionAllowed.includes('EntraId'), false);
  assert.deepEqual(snap.templates.automatedHostPool.allowedValues.fslogixKeyManagementStorage, ['PlatformManaged', 'CustomerManaged', 'CustomerManagedHSM']);
  assert.deepEqual(snap.templates.automatedHostPool.allowedValues.failedSessionHostCleanupPolicy, ['KeepAll', 'KeepOne', 'KeepNone']);
  assert.throws(() => extractSnapshot(fixtureRoot, '83fd7b29'), /40-character/);

  const full = extractFullParamSnapshot(fixtureRoot, sha40);
  assert.equal(full.schema, 'federalavd-template-params-snapshot/v1');
  assert.equal(full.templates.networking.resourceTypes.includes('Microsoft.Network/virtualNetworks'), true);
  assert.equal(full.templates.hostpoolPoc.resourceTypes.includes('Microsoft.DesktopVirtualization/hostPools'), true);
  assert.equal(full.templates.automatedHostPool.resourceTypes.includes('Microsoft.DesktopVirtualization/hostPools'), true);
  assert.equal(full.templates.automatedHostPool.resourceTypes.includes('Microsoft.NetApp/netAppAccounts/capacityPools'), true);
  assert.equal(Object.prototype.hasOwnProperty.call(full.templates.sharedServices.parameters.virtualMachineAdminPassword, 'defaultValue'), false);

  const td = mkdtempSync(join(tmpdir(), 'avdops-snap-'));
  try {
    const outPath = join(td, 'snap.json');
    const fullOutPath = join(td, 'full.json');
    execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--out', outPath, '--full-out', fullOutPath]);
    execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--check', outPath, '--full-check', fullOutPath]);
    writeFileSync(outPath, `${readFileSync(outPath, 'utf8')}// drift\n`, 'utf8');
    assert.throws(() => execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--check', outPath], { stdio: 'pipe' }));
    writeFileSync(fullOutPath, `${readFileSync(fullOutPath, 'utf8')}// drift\n`, 'utf8');
    assert.throws(() => execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--full-check', fullOutPath], { stdio: 'pipe' }));
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('extractor rejects oversized JSON, deep nesting, prototype-pollution keys, BOM, and invalid UTF-8', () => {
  assert.throws(() => parseJsonBounded('{"a":"123456"}', { maxJsonBytes: 8 }), /maximum size/);
  assert.throws(() => parseJsonBounded('{"a":{"b":{"c":1}}}', { maxDepth: 2 }), /maximum depth/);
  assert.throws(() => parseJsonBounded('{"__proto__":{"polluted":true}}'), /Disallowed JSON key/);
  assert.throws(() => parseJsonBounded('{"Constructor":{"polluted":true}}'), /Disallowed JSON key/);
  assert.throws(() => parseJsonBounded('{"prototype":{}}'), /Disallowed JSON key/);
  assert.throws(() => parseJsonBounded('\uFEFF{"a":1}'), /BOM/);

  const td = mkdtempSync(join(tmpdir(), 'avdops-bounds-'));
  try {
    const copyDir = join(td, 'repo');
    cpSync(join(root, 'tests/fixtures/federalavd-snapshot'), copyDir, { recursive: true });
    writeFileSync(join(copyDir, 'deployments/networking/networking.json'), Buffer.from([0xff, 0xfe, 0x00, 0x7b, 0x7d]));
    assert.throws(
      () => extractSnapshot(copyDir, '83fd7b29e25311a0761f48c06b45209946de55cf'),
      /BOM|Invalid UTF-8/
    );
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('committed federalavd-schema-snapshot.json carries expected v1 template invariants', () => {
  const snap = JSON.parse(read('site/deploy/federalavd-schema-snapshot.json'));
  assert.equal(snap.ref, '83fd7b29e25311a0761f48c06b45209946de55cf');
  assert.equal(snap.anfPoolSizeTiBDefault, 4);
  assert.deepEqual(Object.keys(snap.templates).sort(), ['automatedHostPool', 'hostpool', 'hostpoolPoc', 'networking', 'sharedServices']);
  assert.equal(snap.templates.networking.tagParamShape, 'flat');
  for (const key of ['sharedServices', 'hostpoolPoc', 'hostpool', 'automatedHostPool']) {
    assert.equal(snap.templates[key].tagParamShape, 'scoped-resourceGroups', `${key} tag shape`);
  }
  assert.equal(snap.templates.hostpool.outputs.includes('hostResouceGroupId'), true);
  assert.equal(snap.templates.automatedHostPool.identitySolutionAllowed.length, 4);
  assert.equal(snap.templates.automatedHostPool.identitySolutionAllowed.includes('EntraId'), false);
  assert.equal(snap.templates.hostpool.identitySolutionAllowed.includes('EntraId'), true);
  assert.equal(snap.templates.networking.billedDefaults.deployDDoSNetworkProtection, false);
  assert.equal(snap.templates.networking.billedDefaults.virtualNetworkGatewayOnHub, false);
  assert.deepEqual(snap.templates.networking.allowedValues.defaultRouting, ['default', 'nva', 'nat']);
  assert.deepEqual(snap.templates.networking.networkingShape, {
    vnetAddressPrefixesType: 'array',
    subnetsType: 'array',
    subnetPurposes: ['hosts', 'privateEndpoints', 'functionApp'],
  });
  assert.equal(snap.templates.sharedServices.billedDefaults.keyVaultRetentionInDays, 90);
  assert.equal(snap.templates.hostpool.billedDefaults.keyVaultRetentionInDays, 90);
  assert.equal(snap.templates.automatedHostPool.billedDefaults.keyManagementDisks, 'CustomerManagedHSM');
  assert.equal(snap.templates.automatedHostPool.billedDefaults.fslogixKeyManagementStorage, 'PlatformManaged');
  assert.equal(snap.templates.automatedHostPool.billedDefaults.keyVaultRetentionInDays, 90);
  assert.equal(snap.templates.automatedHostPool.billedDefaults.failedSessionHostCleanupPolicy, 'KeepOne');
  assert.deepEqual(snap.templates.automatedHostPool.allowedValues.failedSessionHostCleanupPolicy, ['KeepAll', 'KeepOne', 'KeepNone']);
  assert.equal(snap.templates.hostpoolPoc.billedDefaults.deployFSLogixStorage, true);
  assert.equal(snap.templates.hostpoolPoc.secureStringParams.length, 2);
});

test('committed federalavd-template-params.snapshot.json holds full parameter schemas and resource-type inventory', () => {
  const full = JSON.parse(read('tests/deploy/fixtures/federalavd-template-params.snapshot.json'));
  assert.equal(full.schema, 'federalavd-template-params-snapshot/v1');
  assert.equal(full.ref, '83fd7b29e25311a0761f48c06b45209946de55cf');
  assert.equal(full.anfPoolSizeTiBDefault, 4);
  assert.deepEqual(Object.keys(full.templates).sort(), ['automatedHostPool', 'hostpool', 'hostpoolPoc', 'networking', 'sharedServices']);
  assert.equal(full.templates.networking.parameters.namingConvention.type, 'object');
  assert.equal(full.templates.automatedHostPool.parameters.virtualMachineNamePrefix.maxLength, 10);
  assert.equal(full.templates.hostpool.parameters.virtualMachineNamePrefix.maxLength, 14);
  assert.equal(full.templates.hostpool.resourceTypes.includes('Microsoft.NetApp/netAppAccounts/capacityPools'), true);
  assert.equal(full.templates.automatedHostPool.resourceTypes.includes('Microsoft.NetApp/netAppAccounts/capacityPools'), true);
  assert.equal(full.templates.automatedHostPool.resourceTypes.includes('Microsoft.DesktopVirtualization/hostPools/sessionHostManagements'), true);
  for (const t of Object.values(full.templates)) {
    for (const sec of t.secureStringParams) {
      assert.equal(Object.prototype.hasOwnProperty.call(t.parameters[sec], 'defaultValue'), false, `${t.path}:${sec} must omit defaultValue`);
      assert.equal(t.parameters[sec].secureString, true);
    }
  }
});

test('extractFullParamSnapshot deduplicates shared Bicep modules and terminates on cyclic imports', () => {
  const sha40 = '83fd7b29e25311a0761f48c06b45209946de55cf';
  const td = mkdtempSync(join(tmpdir(), 'avdops-dedup-'));
  try {
    const copyDir = join(td, 'repo');
    cpSync(join(root, 'tests/fixtures/federalavd-snapshot'), copyDir, { recursive: true });
    mkdirSync(join(copyDir, 'deployments/shared/modules/common'), { recursive: true });
    writeFileSync(
      join(copyDir, 'deployments/shared/modules/common/shared.bicep'),
      "resource sharedNs 'Microsoft.Network/networkSecurityGroups@2024-01-01' = {\n  name: 'nsg-shared'\n}\n",
      'utf8'
    );
    writeFileSync(
      join(copyDir, 'deployments/networking/networking.bicep'),
      `${readFileSync(join(copyDir, 'deployments/networking/networking.bicep'), 'utf8')}\nmodule sharedMod '../shared/modules/common/shared.bicep' = {\n  name: 'sharedMod'\n}\n`,
      'utf8'
    );
    writeFileSync(
      join(copyDir, 'deployments/sharedServices/sharedServices.bicep'),
      `${readFileSync(join(copyDir, 'deployments/sharedServices/sharedServices.bicep'), 'utf8')}\nmodule sharedMod '../shared/modules/common/shared.bicep' = {\n  name: 'sharedMod'\n}\n`,
      'utf8'
    );

    // 5 template .bicep + 1 ANF capacityPools .bicep + 1 shared.bicep = 7 unique files.
    const exactBudget = { files: 0, bytes: 0, maxFiles: 7, maxBytes: 16777216 };
    const full = extractFullParamSnapshot(copyDir, sha40, { walkBudget: exactBudget });
    assert.equal(exactBudget.files, 7);
    assert.equal(full.templates.networking.resourceTypes.includes('Microsoft.Network/networkSecurityGroups'), true);
    assert.equal(full.templates.sharedServices.resourceTypes.includes('Microsoft.Network/networkSecurityGroups'), true);

    assert.throws(
      () => extractFullParamSnapshot(copyDir, sha40, { walkBudget: { files: 0, bytes: 0, maxFiles: 6, maxBytes: 16777216 } }),
      /Exceeded maxWalkedFiles/
    );

    // Cyclic imports (a.bicep <-> b.bicep) terminate cleanly and count each file once.
    writeFileSync(
      join(copyDir, 'deployments/shared/modules/common/a.bicep'),
      "resource resA 'Microsoft.Storage/storageAccounts@2023-05-01' = {\n  name: 'sta'\n}\nmodule modB 'b.bicep' = {\n  name: 'modB'\n}\n",
      'utf8'
    );
    writeFileSync(
      join(copyDir, 'deployments/shared/modules/common/b.bicep'),
      "resource resB 'Microsoft.KeyVault/vaults@2023-07-01' = {\n  name: 'kvb'\n}\nmodule modA 'a.bicep' = {\n  name: 'modA'\n}\n",
      'utf8'
    );
    writeFileSync(
      join(copyDir, 'deployments/networking/networking.bicep'),
      `${readFileSync(join(copyDir, 'deployments/networking/networking.bicep'), 'utf8')}\nmodule modA '../shared/modules/common/a.bicep' = {\n  name: 'modA'\n}\n`,
      'utf8'
    );
    const cycleBudget = { files: 0, bytes: 0, maxFiles: 9, maxBytes: 16777216 };
    const fullCycle = extractFullParamSnapshot(copyDir, sha40, { walkBudget: cycleBudget });
    assert.equal(cycleBudget.files, 9);
    assert.equal(fullCycle.templates.networking.resourceTypes.includes('Microsoft.Storage/storageAccounts'), true);
    assert.equal(fullCycle.templates.networking.resourceTypes.includes('Microsoft.KeyVault/vaults'), true);

    // Shared linked ARM template referenced via templateLink.relativePath is read and counted once.
    const linkedPath = join(copyDir, 'deployments/shared/modules/common/linked.json');
    writeFileSync(
      linkedPath,
      JSON.stringify({
        $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#',
        contentVersion: '1.0.0.0',
        resources: [
          { type: 'Microsoft.Compute/availabilitySets', apiVersion: '2023-09-01', name: 'avset-shared' },
        ],
      }, null, 2),
      'utf8'
    );
    for (const tplRel of ['deployments/networking/networking.json', 'deployments/sharedServices/sharedServices.json']) {
      const tplAbs = join(copyDir, tplRel);
      const tplJson = JSON.parse(readFileSync(tplAbs, 'utf8'));
      const linkedDeploy = {
        type: 'Microsoft.Resources/deployments',
        apiVersion: '2022-09-01',
        name: 'sharedLinked',
        properties: {
          mode: 'Incremental',
          templateLink: { relativePath: '../shared/modules/common/linked.json' },
        },
      };
      if (Array.isArray(tplJson.resources)) {
        tplJson.resources.push(linkedDeploy);
      } else {
        tplJson.resources = { ...(tplJson.resources || {}), sharedLinked: linkedDeploy };
      }
      writeFileSync(tplAbs, `${JSON.stringify(tplJson, null, 2)}\n`, 'utf8');
    }
    // 9 Bicep files + 1 shared linked ARM JSON = 10 unique walked files.
    const linkedBudget = { files: 0, bytes: 0, maxFiles: 10, maxBytes: 16777216 };
    const fullLinked = extractFullParamSnapshot(copyDir, sha40, { walkBudget: linkedBudget });
    assert.equal(linkedBudget.files, 10);
    assert.equal(fullLinked.templates.networking.resourceTypes.includes('Microsoft.Compute/availabilitySets'), true);
    assert.equal(fullLinked.templates.sharedServices.resourceTypes.includes('Microsoft.Compute/availabilitySets'), true);
    assert.throws(
      () => extractFullParamSnapshot(copyDir, sha40, { walkBudget: { files: 0, bytes: 0, maxFiles: 9, maxBytes: 16777216 } }),
      /Exceeded maxWalkedFiles/
    );
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('deploy-core.js passes static zero-network, zero-DOM-sink, zero-localStorage guards', () => {
  const raw = read('site/deploy/deploy-core.js');
  const code = raw.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '');
  const forbidden = [
    /\bfetch\s*\(/,
    /\bXMLHttpRequest\b/,
    /\bWebSocket\b/,
    /\bEventSource\b/,
    /\beval\s*\(/,
    /\bnew\s+Function\b/,
    /\binnerHTML\b/,
    /\bouterHTML\b/,
    /\bdocument\.write\b/,
    /probe\.js/,
    /\blocalStorage\b/,
  ];
  for (const re of forbidden) {
    assert.equal(re.test(code), false, `deploy-core.js must not match ${re}`);
  }
});
