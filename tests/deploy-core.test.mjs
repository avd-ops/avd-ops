// Unit and contract tests for site/deploy/deploy-core.js (ADR 0064).
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL('../', import.meta.url));
const D = require(join(root, 'site/deploy/deploy-core.js'));
const contract = JSON.parse(readFileSync(join(root, 'site/deploy/deploy-contract.json'), 'utf8'));
const configSchema = JSON.parse(readFileSync(join(root, 'site/deploy/deploy-config.schema.json'), 'utf8'));
const checkpointSchema = JSON.parse(readFileSync(join(root, 'site/deploy/deploy-checkpoint.schema.json'), 'utf8'));
const workloadPlanSchema = JSON.parse(readFileSync(join(root, 'site/deploy/workload-plan.schema.json'), 'utf8'));
const retailSnapshot = JSON.parse(readFileSync(join(root, 'site/deploy/retail-prices.snapshot.json'), 'utf8'));
const catalogPin = require(join(root, 'site/deploy/catalog-pin.js'));

function runPython(args, opts = {}) {
  const candidates = process.platform === 'win32'
    ? [['py', ['-3', ...args]], ['python3', args], ['python', args]]
    : [['python3', args], ['python', args]];
  let lastErr;
  for (const [cmd, cmdArgs] of candidates) {
    try {
      return execFileSync(cmd, cmdArgs, { encoding: 'utf8', ...opts });
    } catch (err) {
      if (err && err.code === 'ENOENT') {
        lastErr = err;
        continue;
      }
      throw err;
    }
  }
  throw lastErr || new Error('No Python 3 interpreter found.');
}
const catalogSlices = {
  retailPrices: require(join(root, 'site/deploy/catalog-slices/retail-prices.js')),
  meta: require(join(root, 'site/deploy/catalog-slices/catalog-meta.js')),
  regions: Object.fromEntries(
    Object.keys(catalogPin.SLICE_SHAS).map((rk) => {
      const file = `${rk.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}.js`;
      return [rk, require(join(root, 'site/deploy/catalog-slices', file))];
    })
  ),
};

const SUB = '11111111-1111-1111-1111-111111111111';
const SUB_BAD = '99999999-9999-9999-9999-999999999999';
const TENANT = '22222222-2222-2222-2222-222222222222';
const SNET = `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-hp`;
const BASE_CFG = {
  subscriptionId: SUB,
  tenantId: TENANT,
  approvedSubscriptions: [SUB],
  location: 'eastus2',
  cloud: 'commercial',
  identifier: 'avdlab',
  virtualMachineNamePrefix: 'avdsh',
  virtualMachineSubnetResourceId: SNET,
  identitySolution: 'EntraKerberos-CloudOnly',
  labRunId: 'lab-20261223-01',
  teardownDeadlineUtc: '2026-12-24T18:00:00Z',
  isLab: true,
  reuseExistingKeyVault: false,
  keyManagementDisks: 'PlatformManaged',
};

test('deploy-contract.json parity: patterns, regexVectors, azureDnsSuffixes, meterDefinitions, and pinnedSha40', () => {
  assert.equal(D.PINNED_SHA, contract.pinnedSha40);
  assert.equal(D.FEDERALAVD_REPO_URL, contract.pinnedRepoUrl);
  assert.deepEqual(D.PATH_MATRIX, contract.pathMatrix);
  assert.deepEqual(D.STAGE_TEMPLATES, contract.stageTemplates);
  assert.equal(contract.azureDnsSuffixes.length, 14);
  assert.deepEqual(D.AZURE_DNS_SUFFIXES, contract.azureDnsSuffixes);

  const validAggs = new Set(['activeHourly', 'standingDaily', 'fixedMonthly', 'usageQuantity']);
  for (const m of contract.meterDefinitions) {
    assert.ok(validAggs.has(m.billingAggregation), `${m.meterKey} billingAggregation`);
    if (m.billingAggregation === 'fixedMonthly') {
      assert.ok(['prorateAfterFirstMonth', 'ceilMonth'].includes(m.fixedHorizonMode), `${m.meterKey} fixedHorizonMode`);
    } else {
      assert.equal(m.fixedHorizonMode, null, `${m.meterKey} non-fixedMonthly fixedHorizonMode must be null`);
    }
  }

  for (const [key, vec] of Object.entries(contract.regexVectors)) {
    const re = D.PATTERNS[key];
    assert.ok(re instanceof RegExp, `missing D.PATTERNS.${key}`);
    assert.equal(re.flags.includes('m'), false, `${key} regex must not use multiline flag`);
    for (const v of vec.valid) {
      assert.equal(re.test(v), true, `expected D.PATTERNS.${key} to accept ${JSON.stringify(v)}`);
    }
    for (const inv of vec.invalid) {
      assert.equal(re.test(inv), false, `expected D.PATTERNS.${key} to reject ${JSON.stringify(inv)}`);
    }
  }

  for (const newKey of [
    'cafToken',
    'resourceTypeCode',
    'tagKeyAscii',
    'tagValueSafe',
    'storagePrefix13',
    'storagePrefix5',
    'vmNameConvOverride',
    'vmDiskOrNicConvOverride',
  ]) {
    assert.ok(D.PATTERNS[newKey] instanceof RegExp, `missing Phase 2 pattern ${newKey}`);
    assert.ok(contract.regexVectors[newKey], `missing Phase 2 regexVectors ${newKey}`);
  }
  for (const badUnicode of ['bidi\u202eoverride', 'zwsp\u200bchar', 'bom\ufeffchar', 'c1\u009fctrl']) {
    assert.equal(D.PATTERNS.tagValueSafe.test(badUnicode), false, `tagValueSafe must reject ${JSON.stringify(badUnicode)}`);
  }

  assert.throws(() => D.checkArmResourceId(`${SNET}/../escape`, 'subnet'), /\.\./);
});

test('deploy-checkpoint.schema.json #/$defs/deployConfig matches deploy-config.schema.json 1:1', () => {
  const resolveNode = (node, rootDoc) => {
    if (Array.isArray(node)) return node.map((x) => resolveNode(x, rootDoc));
    if (node && typeof node === 'object') {
      if (node.$ref && node.$ref.startsWith('#/$defs/')) {
        const defName = node.$ref.slice('#/$defs/'.length);
        return resolveNode(rootDoc.$defs[defName], rootDoc);
      }
      const out = {};
      for (const k of Object.keys(node).sort()) {
        out[k] = resolveNode(node[k], rootDoc);
      }
      return out;
    }
    return node;
  };

  const standalone = resolveNode({
    type: configSchema.type,
    additionalProperties: configSchema.additionalProperties,
    maxProperties: configSchema.maxProperties,
    required: configSchema.required,
    properties: configSchema.properties,
    allOf: configSchema.allOf,
  }, configSchema);
  const embedded = resolveNode(checkpointSchema.$defs.deployConfig, checkpointSchema);
  assert.deepEqual(embedded, standalone);
  assert.deepEqual(
    resolveNode(checkpointSchema.$defs.usageAssumptionsMap, checkpointSchema),
    resolveNode(configSchema.$defs.usageAssumptionsMap, configSchema)
  );
  assert.equal(JSON.stringify(checkpointSchema).includes('.json#'), false, 'checkpoint schema must have zero external $ref');
});

test('tests/fixtures/federalavd-snapshot invariants: tagParamShape, defaultRouting allowedValues, and keyVaultRetentionInDays', () => {
  const readFix = (rel) => readFileSync(join(root, 'tests/fixtures/federalavd-snapshot', rel), 'utf8');
  const netJson = JSON.parse(readFix('deployments/networking/networking.json'));
  assert.deepEqual(netJson.parameters.defaultRouting.allowedValues, ['default', 'nva', 'nat']);
  assert.match(readFix('deployments/networking/networking.bicep'), /\btags:\s*tags\b/);

  for (const [jsonRel, bicepRel] of [
    ['deployments/sharedServices/sharedServices.json', 'deployments/sharedServices/sharedServices.bicep'],
    ['deployments/hostpools/hostpool.json', 'deployments/hostpools/hostpool.bicep'],
    ['deployments/automatedHostPools/automatedHostPool.json', 'deployments/automatedHostPools/automatedHostPool.bicep'],
  ]) {
    const j = JSON.parse(readFix(jsonRel));
    assert.equal(j.parameters.keyVaultRetentionInDays.defaultValue, 90, jsonRel);
    assert.match(readFix(bicepRel), /Microsoft\.Resources\/resourceGroups/);
  }
  assert.match(readFix('deployments/hostpoolPoc/hostpoolPoc.bicep'), /Microsoft\.Resources\/resourceGroups/);
});

test('normalizeOutputs fixes hostResouceGroupId typo and maps automated/poc keys', () => {
  assert.equal(D.normalizeOutputs({ hostResouceGroupId: 'rg-std' }).hostResourceGroupId, 'rg-std');
  assert.equal(D.normalizeOutputs({ hostResourceGroupId: 'rg-poc' }).hostResourceGroupId, 'rg-poc');
  assert.equal(D.normalizeOutputs({ sessionHostResourceGroupId: 'rg-auto' }).hostResourceGroupId, 'rg-auto');
  assert.equal(D.normalizeOutputs({ avdWorkspaceResourceId: 'ws-1' }).workspaceResourceId, 'ws-1');
  assert.equal(D.normalizeOutputs({ virtualNetworkResourceId: 'vnet-1' }).vnetResourceId, 'vnet-1');
});

test('parseJsonSafe enforces size, nesting depth, duplicate-case, and prototype/PowerShell-reserved key rejection', () => {
  assert.throws(() => D.parseJsonSafe('x'.repeat(524289)), /maximum size/);
  let deep = '1';
  for (let i = 0; i < 15; i++) deep = `{"a":${deep}}`;
  assert.throws(() => D.parseJsonSafe(deep), /depth/);
  assert.throws(() => D.parseJsonSafe('{"__proto__":{"polluted":true}}'), /disallowed JSON key/);
  assert.throws(() => D.parseJsonSafe('{"\\u005f\\u005fproto\\u005f\\u005f":{"polluted":true}}'), /disallowed JSON key/);
  assert.throws(() => D.parseJsonSafe('{"constructor":{}}'), /disallowed JSON key/);
  assert.throws(() => D.parseJsonSafe('{"prototype":{}}'), /disallowed JSON key/);
  for (const psKey of ['psobject', 'psbase', 'psadapted', 'PsAdapted', 'psextended', 'pstypenames', '\\u0070sadapted']) {
    assert.throws(() => D.parseJsonSafe(`{"${psKey}":1}`), /disallowed JSON key/, psKey);
  }
  assert.throws(() => D.parseJsonSafe('{"isLab":false,"ISLAB":true}'), /duplicate JSON key/i);
  assert.throws(() => D.parseJsonSafe('{"nested":{"x":1,"X":2}}'), /duplicate JSON key/i);
  assert.deepEqual(D.parseJsonSafe('{"a":{"x":1},"b":{"X":2}}'), { a: { x: 1 }, b: { X: 2 } });
  assert.deepEqual(D.parseJsonSafe('{"ok":true}'), { ok: true });
});

test('maskDeploySecrets redacts quoted passwords with spaces, PEM blocks, clientSecret, and hex keys', () => {
  const sample = [
    'password="my secret with spaces!"',
    'clientSecret=topsecretvalue123',
    'SharedAccessKey=abcdef1234567890',
    '-----BEGIN PRIVATE KEY-----\nMIIBVQIBADAN\n-----END PRIVATE KEY-----',
    `token=${'a'.repeat(64)}`,
  ].join('\n');
  const masked = D.maskDeploySecrets(sample).text;
  assert.ok(!masked.includes('my secret with spaces'));
  assert.ok(!masked.includes('topsecretvalue123'));
  assert.ok(!masked.includes('abcdef1234567890'));
  assert.ok(!masked.includes('MIIBVQIBADAN'));
  assert.ok(!masked.includes('a'.repeat(64)));
});

test('extractState extracts before masking, masks nested strings, suppresses echo only, and checks approvedSubscriptions', () => {
  const payload = JSON.stringify({
    v: 1,
    stage: 'deploy',
    status: 'succeeded',
    path: 'standard',
    cloud: 'commercial',
    templateRef: D.PINNED_SHA,
    outputs: {
      hostResouceGroupId: `/subscriptions/${SUB}/resourceGroups/rg-hosts`,
      subscriptionIds: [SUB],
      createdResourceGroups: ['rg-hosts'],
      roleAssignmentIds: [],
      policyAssignmentIds: [],
      policyDefinitionIds: [],
      labRunId: 'lab-20261223-01',
    },
    errors: [{ code: 'e1', message: 'clientSecret=supersecret999', remediationHint: 'check', blocking: false }],
    warnings: [],
  });
  const echoed = "$sOpen = '<<<' + 'AVDOPS-STATE '; $sClose = ' AVDOPS-STATE>>>'\n<<<AVDOPS-STATE " + payload + ' AVDOPS-STATE>>>';
  const res = D.extractState(echoed, { approvedSubscriptions: [SUB] });
  assert.equal(res.ok, true);
  assert.equal(res.clearPasteBuffer, true);
  assert.equal(res.state.outputs.hostResourceGroupId, `/subscriptions/${SUB}/resourceGroups/rg-hosts`);
  assert.ok(!res.state.errors[0].message.includes('supersecret999'));

  // Rejects foreign subscription ID outside approvedSubscriptions.
  const badSub = D.extractState(`<<<AVDOPS-STATE ${payload.replaceAll(SUB, SUB_BAD)} AVDOPS-STATE>>>`, { approvedSubscriptions: [SUB] });
  assert.equal(badSub.ok, false);
  assert.match(badSub.error, /unapproved subscription/i);

  // Rejects multiple conflicting state blocks.
  const multi = `<<<AVDOPS-STATE ${payload} AVDOPS-STATE>>>\n<<<AVDOPS-STATE ${payload} AVDOPS-STATE>>>`;
  assert.equal(D.extractState(multi).ok, false);

  // Refuses to drop genuinely corrupted earlier state line alongside trailing valid block.
  const corruptAndGood = `<<<AVDOPS-STATE {not-valid-json AVDOPS-STATE>>>\n<<<AVDOPS-STATE ${payload} AVDOPS-STATE>>>`;
  const corruptRes = D.extractState(corruptAndGood);
  assert.equal(corruptRes.ok, false);
  assert.match(corruptRes.error, /Corrupted earlier state line/);
});

test('buildParametersJson enforces inert rules, tag shape, automated HSM default, NVA IP, and secret exclusion', () => {
  const shared = D.buildParametersJson('sharedServices', BASE_CFG);
  assert.ok(shared.parameters.tags.value['Microsoft.Resources/resourceGroups']);
  assert.equal(shared.parameters.keyVaultEnablePurgeProtection.value, false);

  const netNat = D.buildParametersJson('networking', BASE_CFG);
  assert.equal(netNat.parameters.defaultRouting.value, 'nat');
  assert.equal(netNat.parameters.nvaIpAddress, undefined);
  assert.equal(netNat.parameters.tags.value['avdops-lab-run'], BASE_CFG.labRunId);

  const netNva = D.buildParametersJson('networking', { ...BASE_CFG, defaultRouting: 'nva', nvaIpAddress: '10.0.0.4' });
  assert.equal(netNva.parameters.defaultRouting.value, 'nva');
  assert.equal(netNva.parameters.nvaIpAddress.value, '10.0.0.4');
  assert.throws(() => D.buildParametersJson('networking', { ...BASE_CFG, defaultRouting: 'nva' }), /nvaIpAddress/);

  // Automated path defaults keyManagementDisks to CustomerManagedHSM when omitted.
  const autoDefault = D.buildParametersJson('automated', { ...BASE_CFG, keyManagementDisks: undefined });
  assert.equal(autoDefault.parameters.keyManagementDisks.value, 'CustomerManagedHSM');
  assert.equal(autoDefault.parameters.failedSessionHostCleanupPolicy.value, 'KeepOne');

  const poc = D.buildParametersJson('poc', BASE_CFG);
  assert.ok(poc.parameters.tags.value['Microsoft.Resources/resourceGroups']);
  assert.equal(Object.prototype.hasOwnProperty.call(poc.parameters, 'virtualMachineAdminPassword'), false);
  assert.equal(Object.prototype.hasOwnProperty.call(poc.parameters, 'virtualMachineAdminUserName'), false);

  assert.throws(() => D.buildParametersJson('automated', { ...BASE_CFG, identitySolution: 'EntraId' }), /identitySolution/);
  assert.throws(() => D.buildParametersJson('automated', { ...BASE_CFG, cloud: 'usgov' }), /Cloud/);
  assert.throws(() => D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: false, keyVaultEnablePurgeProtection: false }), /disposable-lab/);

  // Rejects nested/trimmed ARM expressions, $schema override, reference.keyVault, and secureString leakage.
  const badExpr = { $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#', contentVersion: '1.0.0.0', parameters: { tags: { value: { a: ['  [concat(1,2)]'] } } } };
  assert.throws(() => D.validateParametersJson(badExpr, ['tags'], []), /ARM expression/);
  const badKv = { $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#', contentVersion: '1.0.0.0', parameters: { pw: { reference: { keyVault: { id: 'x' }, secretName: 's' } } } };
  assert.throws(() => D.validateParametersJson(badKv, ['pw'], []), /only \{ "value"/);
  const badSec = { $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#', contentVersion: '1.0.0.0', parameters: { virtualMachineAdminPassword: { value: 'abc' } } };
  assert.throws(() => D.validateParametersJson(badSec, ['virtualMachineAdminPassword'], ['virtualMachineAdminPassword']), /secureString/);
});

test('command goldens cover poc/standard/automated, recursive op capture, exact resume names, and Key Vault SecretValue', () => {
  const shells = [
    { where: 'cloudshell', shell: 'pwsh' },
    { where: 'cloudshell', shell: 'bash' },
    { where: 'windows', shell: 'pwsh' },
    { where: 'macos', shell: 'pwsh' },
  ];
  for (const pathKey of ['poc', 'standard', 'automated']) {
    const cfg = pathKey === 'automated'
      ? { ...BASE_CFG, path: pathKey, keyManagementDisks: 'CustomerManagedHSM' }
      : { ...BASE_CFG, path: pathKey };
    const params = D.buildParametersJson(pathKey, cfg);
    for (const runIn of shells) {
      const cmd = D.buildDeployCommand(pathKey, cfg, params, runIn, {
        keyVaultLookup: { vaultName: 'kv-lab-01', secretNames: { virtualMachineAdminPassword: 'vm-pass' } },
      });
      assert.ok(cmd.includes('New-AzSubscriptionDeployment'), `${pathKey}/${runIn.where}/${runIn.shell}`);
      assert.ok(cmd.includes('Get-AzSubscriptionDeploymentOperation'), 'captures sub deployment ops');
      assert.ok(cmd.includes('Get-AzResourceGroupDeploymentOperation'), 'captures nested RG deployment ops');
      assert.ok(cmd.includes(D.PINNED_SHA), 'pinned 40-char SHA');
      assert.ok(cmd.includes('.SecretValue'), 'uses SecretValue not AsPlainText');
      assert.ok(!cmd.includes('-AsPlainText'), 'no plaintext secret');
      assert.ok(cmd.includes('Remove-Variable'), 'clears secret vars');
      assert.ok(cmd.includes("$sOpen = '<<<' + 'AVDOPS-STATE '"), 'dynamic sentinel');
      if (runIn.where === 'cloudshell') {
        assert.ok(cmd.includes("@'"), 'inline here-string staging in Cloud Shell');
      }
      if (runIn.where === 'windows' || runIn.where === 'macos') {
        assert.ok(cmd.includes('Connect-AzAccount -Environment AzureCloud'), 'browser/WAM sign-in default');
        assert.ok(!cmd.includes('-UseDeviceAuthentication'), 'no forced device-code');
      }
      if (runIn.shell === 'bash') {
        assert.ok(cmd.includes("trap 'rm -f"), 'bash temp-file cleanup trap');
      }
    }
  }
  const resumeCmd = D.buildResumeCommand({ ...BASE_CFG, path: 'standard' }, { where: 'cloudshell', shell: 'pwsh' });
  assert.ok(resumeCmd.includes('Get-AzSubscriptionDeployment -Name $depName'));
  assert.ok(resumeCmd.includes('avdlab-networking-lab-20261223-01'));
  assert.ok(resumeCmd.includes('avdlab-sharedServices-lab-20261223-01'));
  assert.ok(resumeCmd.includes('avdlab-standard-lab-20261223-01'));
  assert.equal(resumeCmd.includes('-like'), false, 'no wildcard deployment matching');

  assert.throws(() => D.checkLocalParamFile('-malicious.json'), /disallowed/);
  assert.throws(() => D.checkLocalParamFile('../escape.json'), /traversal/);
  assert.throws(() => D.checkStrictSha40('83fd7b29'), /40-character/);
});

test('teardown enforces discardLastCopy, approved allowlist, backup-before-VM order, and hsm residual check', () => {
  const outputs = {
    subscriptionIds: [SUB],
    createdResourceGroups: ['rg-lab-1'],
    roleAssignmentIds: [`/subscriptions/${SUB}/providers/Microsoft.Authorization/roleAssignments/ra-1`],
    policyAssignmentIds: [`/subscriptions/${SUB}/providers/Microsoft.Authorization/policyAssignments/pa-1`],
    policyDefinitionIds: [`/subscriptions/${SUB}/providers/Microsoft.Authorization/policyDefinitions/pd-1`],
  };
  assert.throws(() => D.buildTeardownCommand(BASE_CFG, outputs, { where: 'cloudshell', shell: 'pwsh' }, {}), /discardLastCopy/);
  assert.throws(() => D.buildTeardownCommand(BASE_CFG, { ...outputs, subscriptionIds: [SUB_BAD] }, { where: 'cloudshell', shell: 'pwsh' }, { discardLastCopy: true }), /unapproved/);
  const td = D.buildTeardownCommand(BASE_CFG, outputs, { where: 'cloudshell', shell: 'pwsh' }, { discardLastCopy: true });
  assert.ok(td.includes('-WhatIf'), 'WhatIf default');
  assert.ok(td.includes('Remove-AzPolicyAssignment -Id'));
  assert.ok(td.includes('Remove-AzRoleAssignment -Id'));
  const backupIdx = td.indexOf('Disable-AzRecoveryServicesBackupProtection');
  const vmIdx = td.indexOf('Remove-AzWvdHostPool -Force:$true');
  assert.ok(backupIdx > 0 && vmIdx > backupIdx, 'Step 7.3 backup unregister precedes Step 7.4 AVD/VM removal');
  assert.ok(td.includes('Remove-AzKeyVaultManagedHsm -InRemovedState'));
  assert.ok(td.includes('Get-AzKeyVaultManagedHsm -InRemovedState'));
  assert.ok(td.includes('Get-AzKeyVault -InRemovedState'));
  assert.ok(td.includes('RoleDefinitionHasAssignments'));
});

test('estimateCost aligns written-cost-estimate/v2, multi-horizon math, Global snapshot lookup, and LA/HSM rules', () => {
  // Automated defaults enableMonitoring: false, keyManagementDisks: CustomerManagedHSM, hsmRetentionDays: 90.
  const auto = D.estimateCost(
    { ...BASE_CFG, path: 'automated', keyManagementDisks: undefined, storageBackend: 'anf', enableMonitoring: true },
    retailSnapshot,
    { now: '2027-02-01T00:00:00Z', informedConsentChecked: true }
  );
  assert.equal(auto.schema, 'written-cost-estimate/v2');
  assert.equal(auto.estimateDigest, null);
  assert.equal(auto.staleWarning, true);
  assert.equal(auto.dailyQuotaGb, 0.5);
  assert.ok(auto.warnings.some((w) => /pre-PATCH/i.test(w)));
  assert.equal(auto.anfPoolSizeTiBDefault, 4);
  assert.equal(auto.canProceed, false);
  assert.ok(auto.unknownKeys.includes('managedHsm:StandardB1'));
  assert.ok(auto.unknownKeys.includes('anf:capacityPoolTiB'));
  assert.ok(auto.unknownKeys.includes('logAnalytics:PerGB2018'));
  assert.ok(auto.warnings.some((w) => /soft-delete/i.test(w)));

  // Commercial Global fallback resolves natGateway:Standard ($0.045) and files:Premium_LRS ($0.16), plus OS disks & stage-implied meters.
  const poc = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'poc',
      defaultRouting: 'nat',
      storageBackend: 'azureFiles',
      usageAssumptions: {
        privateEndpointDataProcessedGb: 0,
        natGatewayDataProcessedGb: 0,
        networkInterAzEgressGb: 0,
      },
    },
    retailSnapshot,
    {
      now: '2026-12-24T05:00:00Z',
      informedConsentChecked: true,
    }
  );
  assert.equal(poc.unknownKeys.length, 0, 'PoC commercial eastus2 resolves all priced standing meters when variable usage meters are explicitly zeroed');
  assert.equal(poc.canProceed, true);
  assert.equal(poc.azureFilesSoftDeleteOverrunUsd, 8);
  assert.equal(poc.writtenCostEstimate.schema, 'written-cost-estimate/v2');
  assert.equal(poc.writtenCostEstimate.lines, undefined, 'writtenCostEstimate omits UI helper fields');
  assert.equal(poc.lines.find((l) => l.key === 'disk:P10_LRS').qty, 2);

  // Automated default monitoring is false (no logAnalytics line unless enabled); keyManagementDisks uses CustomerManagedHSM.
  const autoDefaultMon = D.estimateCost(
    { ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM', storageBackend: 'azureFiles' },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(autoDefaultMon.lines.some((l) => l.key === 'logAnalytics:PerGB2018'), false);
  assert.equal(autoDefaultMon.survivorHoldUsd, Number((24 * 0.206).toFixed(2)));
  assert.equal(autoDefaultMon.hsmRetentionDays, 90);
  assert.equal(autoDefaultMon.hsmSoftDeleteFloorHourlyUsd, 3);
  assert.equal(autoDefaultMon.hsmOverrunUsd, 6480); // 90 * 24 * $3.00/hr soft-delete floor when unresolved
  assert.ok(autoDefaultMon.warnings.some((w) => /\$3\.00\/hr floor/.test(w)));

  // HSM retention defaults to 90 and uses / 672 divisor; fslogixKeyManagementStorage: CustomerManagedHSM also triggers.
  const hsm90 = D.estimateCost(
    { ...BASE_CFG, path: 'standard', fslogixKeyManagementStorage: 'CustomerManagedHSM', enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'managedHsm:StandardB1': 3360 } }
  );
  assert.equal(hsm90.hsmOverrunUsd, 10800); // 90 * 24 * (3360 / 672)

  // Multi-horizon vectors (1, 30, 31, 32, 62, 93) verify automated CMK locks 90-day HSM retention even if hsmRetentionDays=7, ceilMonth vs prorateAfterFirstMonth, and 1.55 GB LA.
  for (const hDays of [1, 30, 31, 32, 62, 93]) {
    const res = D.estimateCost(
      {
        ...BASE_CFG,
        path: 'automated',
        keyManagementDisks: 'CustomerManagedHSM',
        storageBackend: 'anf',
        hsmRetentionDays: 7,
        horizonDays: hDays,
        enableMonitoring: true,
        logAnalyticsOverrunUsd: 12.5,
        usageAssumptions: {
          privateEndpointDataProcessedGb: 0,
          privateDnsZoneCount: 0,
          privateDnsQueryCount: 0,
          natGatewayDataProcessedGb: 0,
          recoveryServicesVaultCount: 0,
          backupVaultCount: 0,
          networkInterAzEgressGb: 0,
          anfFlexibleThroughputMiBps: 0,
          dcrDropProcessingGb: 0,
        },
      },
      retailSnapshot,
      {
        now: '2026-12-24T05:00:00Z',
        informedConsentChecked: true,
        unknownCeilings: { 'logAnalytics:PerGB2018': 15, 'anf:capacityPoolTiB': 600, 'helperVm:Standard_D2ads_v5': 100, 'managedHsm:StandardB1': 3000 },
      }
    );
    assert.equal(res.staleWarning, false);
    assert.equal(res.canProceed, true);
    assert.equal(res.hsmRetentionDays, 90);
    assert.equal(res.hsmOverrunUsd, 9642.86); // 90 * 24 * (3000 / 672)
    assert.equal(res.logAnalyticsOverrunUsd, 12.5);
    assert.equal(res.fixedHorizonUsd, Number((600 * Math.ceil(hDays / 31) + 35.84 * Math.max(1, hDays / 31)).toFixed(2)));
    assert.equal(res.anfOverrunUsd, 0, 'ceilMonth avoids double-counting');
    assert.equal(res.lines.find((l) => l.key === 'helperVm:Standard_D2ads_v5').qty, 1);
    const laLine = res.lines.find((l) => l.key === 'logAnalytics:PerGB2018');
    assert.equal(laLine.qty, 15.5);
  }

  // Standard path with purge protection disabled (isLab: true, reuseExistingKeyVault: false) honors explicit hsmRetentionDays: 7 -> 750.0.
  const stdHsm7 = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyManagementDisks: 'CustomerManagedHSM',
      hsmRetentionDays: 7,
      enableMonitoring: false,
    },
    retailSnapshot,
    {
      now: '2026-12-24T05:00:00Z',
      informedConsentChecked: true,
      unknownCeilings: { 'managedHsm:StandardB1': 3000 },
    }
  );
  assert.equal(stdHsm7.hsmRetentionDays, 7);
  assert.equal(stdHsm7.hsmOverrunUsd, 750);

  // isLab: false, reuseExistingKeyVault: true, or keyVaultEnablePurgeProtection: true forces 90-day HSM retention even on standard path.
  for (const lockPatch of [
    { isLab: false },
    { reuseExistingKeyVault: true },
    { keyVaultEnablePurgeProtection: true },
  ]) {
    const lockedHsm = D.estimateCost(
      { ...BASE_CFG, path: 'standard', keyManagementDisks: 'CustomerManagedHSM', hsmRetentionDays: 7, enableMonitoring: false, ...lockPatch },
      retailSnapshot,
      { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'managedHsm:StandardB1': 3000 } }
    );
    assert.equal(lockedHsm.hsmRetentionDays, 90);
    assert.equal(lockedHsm.hsmOverrunUsd, 9642.86);
  }

  // fslogixKeyManagementStorage: CustomerManagedHSM also honors 7-day retention when purge protection is disabled.
  const fsHsm7 = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyManagementDisks: 'PlatformManaged',
      fslogixKeyManagementStorage: 'CustomerManagedHSM',
      hsmRetentionDays: 7,
      enableMonitoring: false,
    },
    retailSnapshot,
    {
      now: '2026-12-24T05:00:00Z',
      informedConsentChecked: true,
      unknownCeilings: { 'managedHsm:StandardB1': 3000 },
    }
  );
  assert.equal(fsHsm7.hsmRetentionDays, 7);
  assert.equal(fsHsm7.hsmOverrunUsd, 750);

  // Reused Log Analytics workspace models estimatedMonthlyIngestionGb without 0.05 cap.
  const reusedLa = D.estimateCost(
    { ...BASE_CFG, enableMonitoring: true, reuseExistingLogAnalyticsWorkspace: true, estimatedMonthlyIngestionGb: 42 },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'logAnalytics:PerGB2018': 120 } }
  );
  const reusedLine = reusedLa.lines.find((l) => l.key === 'logAnalytics:PerGB2018');
  assert.equal(reusedLine.qty, 42);
  assert.equal(reusedLa.logAnalyticsOverrunUsd, 0);

  // New monitoring workspace defaults logAnalyticsOverrunUsd to 5.0 unless explicitly overridden to 0.
  const defaultLaOverrun = D.estimateCost(
    { ...BASE_CFG, enableMonitoring: true, reuseExistingLogAnalyticsWorkspace: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(defaultLaOverrun.logAnalyticsOverrunUsd, 5);
  const zeroLaOverrun = D.estimateCost(
    { ...BASE_CFG, enableMonitoring: true, reuseExistingLogAnalyticsWorkspace: false, logAnalyticsOverrunUsd: 0 },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(zeroLaOverrun.logAnalyticsOverrunUsd, 0);

  // deployNetworking / defaultRouting parity: standard defaults to nat when networking deployed; existing/false/nva omit NAT GW + PIP.
  const stdDefaultNet = D.estimateCost({ ...BASE_CFG, path: 'standard', enableMonitoring: false }, retailSnapshot, {
    now: '2026-12-24T05:00:00Z',
    informedConsentChecked: true,
  });
  assert.equal(stdDefaultNet.lines.some((l) => l.key === 'natGateway:Standard'), true);
  assert.equal(stdDefaultNet.lines.some((l) => l.key === 'publicIp:Static'), true);

  const stdExistingVnet = D.estimateCost({ ...BASE_CFG, path: 'standard', vnetMode: 'existing', enableMonitoring: false }, retailSnapshot, {
    now: '2026-12-24T05:00:00Z',
    informedConsentChecked: true,
  });
  assert.equal(stdExistingVnet.lines.some((l) => l.key === 'natGateway:Standard'), false);
  assert.equal(stdExistingVnet.lines.some((l) => l.key === 'publicIp:Static'), false);

  const stdNva = D.estimateCost({ ...BASE_CFG, path: 'standard', defaultRouting: 'nva', enableMonitoring: false }, retailSnapshot, {
    now: '2026-12-24T05:00:00Z',
    informedConsentChecked: true,
  });
  assert.equal(stdNva.lines.some((l) => l.key === 'natGateway:Standard'), false);
  assert.equal(stdNva.lines.some((l) => l.key === 'publicIp:Static'), false);
});

test('buildDeployConfig maps UI config to strict deploy-config/v1 schema and rejects secrets', () => {
  const cliCfg = D.buildDeployConfig({
    ...BASE_CFG,
    path: 'standard',
    vnetMode: 'existing',
    existingVnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`,
    skipSharedServices: true,
    storageBackend: 'azurefiles',
    autoShutdownUtc: '22:00',
    defaultRouting: 'nat',
    nvaIpAddress: '10.0.0.4',
    whatIf3: true,
    informedConsentChecked: true,
    useKeyVaultLookup: true,
    keyVaultName: 'kv-lab-01',
    kvAdminUserSecret: 'vm-user',
    kvAdminPassSecret: '',
    unknownCeilings: { 'logAnalytics:PerGB2018': 20 },
  });

  assert.equal(cliCfg.schema, 'deploy-config/v2');
  assert.equal(cliCfg.targetSubscriptionId, SUB);
  assert.equal(cliCfg.existingSubnetResourceId, SNET);
  assert.equal(cliCfg.deployNetworking, false);
  assert.equal(cliCfg.deploySharedServices, false);
  assert.equal(cliCfg.storageBackend, 'azureFiles');
  assert.equal(cliCfg.enableVmAutoShutdown, true);
  assert.equal(cliCfg.nvaIpAddress, undefined, 'nvaIpAddress omitted unless defaultRouting === nva');
  assert.equal(cliCfg.subscriptionId, undefined);
  assert.equal(cliCfg.vnetMode, undefined);
  assert.equal(cliCfg.skipSharedServices, undefined);
  assert.equal(cliCfg.whatIf3, undefined);
  assert.deepEqual(cliCfg.keyVaultSecretRefs, {
    virtualMachineAdminUserName: { vaultName: 'kv-lab-01', secretName: 'vm-user' },
  });

  const allowedKeys = new Set(Object.keys(configSchema.properties));
  for (const reqKey of configSchema.required) {
    assert.ok(Object.hasOwn(cliCfg, reqKey), `missing required key ${reqKey}`);
  }
  for (const k of Object.keys(cliCfg)) {
    assert.ok(allowedKeys.has(k), `unexpected non-schema key ${k}`);
  }

  // NVA routing requires valid nvaIpAddress
  const nvaCfg = D.buildDeployConfig({ ...BASE_CFG, defaultRouting: 'nva', nvaIpAddress: '10.0.0.4' });
  assert.equal(nvaCfg.nvaIpAddress, '10.0.0.4');
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, defaultRouting: 'nva' }), /nvaIpAddress/);

  // Rejects any secureString key
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, virtualMachineAdminPassword: 'secret' }), /secureString/);

  // Phase 2 optional properties passthrough & guards
  const roSub = '44444444-4444-4444-4444-444444444444';
  const phase2Cfg = D.buildDeployConfig({
    ...BASE_CFG,
    namingConvention: {
      components: ['resourceType', 'workload', 'purpose', 'location'],
      delimiter: '-',
      workload: 'avd',
      resourceTypeCodes: { hostPools: 'hp' },
      keyVaultNameOverride: 'kv-avd-custom01',
    },
    tags: { owner: 'platform-team', costCenter: 'cc-100' },
    requiredTagKeys: ['owner', 'costCenter'],
    resourceGroupOverrides: { vnetResourceGroupName: 'rg-net-shared' },
    monitoringSubscriptionId: roSub,
    privateDnsZonesSubscriptionId: roSub,
    readOnlyPlatformSubscriptions: [roSub],
    auditRetentionDays: 30,
  });
  assert.equal(phase2Cfg.monitoringSubscriptionId, roSub);
  assert.deepEqual(phase2Cfg.readOnlyPlatformSubscriptions, [roSub]);
  assert.equal(phase2Cfg.auditRetentionDays, 30);
  assert.equal(phase2Cfg.namingConvention.keyVaultNameOverride, 'kv-avd-custom01');

  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, readOnlyPlatformSubscriptions: [SUB.toUpperCase()] }),
    /both approvedSubscriptions and readOnlyPlatformSubscriptions/
  );
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, tags: { 'AvdOps-Lab-Run': 'x' } }),
    /Reserved lab tag/
  );
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, requiredTagKeys: ['teardownDeadlineUtc'] }),
    /Reserved lab tag/
  );
  const tooManyLabTags = {};
  for (let i = 0; i < 46; i++) tooManyLabTags[`k_${i}`] = `v_${i}`;
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, isLab: true, tags: tooManyLabTags }), /exceeds maximum 45/);
});

test('redactForPublicReport and buildIssueUrl strip ANSI/controls, RFC1918 CIDRs, PUBLIC_IDS, azureDnsSuffixes, and block local-attach', () => {
  const dnsSamples = contract.azureDnsSuffixes.map((suf, idx) => `res${idx}.${suf}`);
  const publicIds = ['00000000-0000-0000-0000-000000000000', '00000003-0000-0000-c000-000000000000', '9cdead84-a844-4324-93f2-b2e6bb768d07', 'acdd72a7-3385-48ef-bd42-f606fba81ae7'];
  const text = `\x1b[31msub=${SUB}\x1b[0m\u0007\u009b ${publicIds.join(' ')} cidr=10.20.30.40/24 priv=172.16.0.0/12 lan=192.168.1.1 ${dnsSamples.join(' ')} ten=contoso.mail.onmicrosoft.us ip=2001:db8::1 mac=/Users/alice/work/file id=/subscriptions/${SUB}/resourceGroups/rg-secret/providers/Microsoft.DesktopVirtualization/hostPools/hp-secret\nkept-newline\tkept-tab`;
  const red = D.redactForPublicReport(text, { prefixes: ['abc'] });
  assert.equal(red.shortPrefixWarnings.length, 1);
  assert.ok(red.text.includes('\nkept-newline\tkept-tab'));
  assert.equal(/\x1b|[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/.test(red.text), false);
  for (const leak of [SUB, ...publicIds, '10.20.30.40', '/24', '172.16.0.0', '/12', '192.168.1.1', ...dnsSamples, 'contoso.mail.onmicrosoft.us', '2001:db8::1', '/Users/alice', 'rg-secret', 'hp-secret']) {
    assert.ok(!red.text.includes(leak), `leaked: ${leak} in ${red.text}`);
  }
  const localExport = D.buildHandoffExport({ ...BASE_CFG, path: 'standard', isLab: true, externalAttachEligible: true }, { hostPoolResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/hostPools/hp-1`, hostResourceGroupId: `/subscriptions/${SUB}/resourceGroups/rg-h`, subscriptionIds: [SUB] }, 'local-attach');
  assert.throws(() => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', localExport, {}, { previewConfirmed: true }), /local-attach/);
  assert.throws(() => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', 'hello', {}, {}), /preview confirmation/);
  const built = D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', text, { prefixes: ['rg-secret'] }, { previewConfirmed: true });
  assert.match(built.url, /^https:\/\/github\.com\/avd-ops\/avd-ops\/issues\/new/);
  assert.ok(!built.url.includes(SUB));

  const pubExport = D.buildHandoffExport(
    { ...BASE_CFG, path: 'standard', isLab: false, externalAttachEligible: true },
    {
      hostPoolResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/hostPools/hp-1`,
      hostResourceGroupId: `/subscriptions/${SUB}/resourceGroups/rg-h`,
      subscriptionIds: [SUB, '9cdead84-a844-4324-93f2-b2e6bb768d07'],
    },
    'public-redacted'
  );
  assert.equal(pubExport.exportMode, 'public-redacted');
  assert.equal(pubExport.externalAttachEligible, false);
  assert.equal(/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/.test(JSON.stringify(pubExport.outputs)), false);

  // Expanded Phase 2 ARM segments, local paths, smuggling chars, and context harvesting
  const phase2Text = [
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Insights/dataCollectionEndpoints/dce-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Insights/dataCollectionRules/dcr-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Compute/galleries/gal_priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.DesktopVirtualization/scalingPlans/sp-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Automation/automationAccounts/aa-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Network/privateEndpoints/pe-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Network/privateDnsZones/privatelink.blob.core.windows.net`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Network/virtualNetworks/vnet-priv/subnets/snet-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.NetApp/netAppAccounts/naa-1/capacityPools/pool-priv/volumes/vol-priv`,
    `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.Compute/virtualMachines/vm-priv`,
    `/subscriptions/${SUB}/providers/Microsoft.Authorization/roleAssignments/ra-priv`,
    `/subscriptions/${SUB}/providers/Microsoft.Authorization/policyAssignments/pa-priv`,
    '/users/bob/repo /home/carol/app C:\\Users\\dave\\work',
    'tok=customWorkloadToken rg=rg-custom-override tagk=PrivateTagKey tagv=PrivateTagVal',
    'smuggle=\u202e\u200b\u00ad\u034f\u061c\u2060\u2064\ufeff\ufff9\ufffb\u{E0001}clean',
  ].join('\n');
  const red2 = D.redactForPublicReport(phase2Text, {
    namingConvention: { workload: 'customWorkloadToken', customToken1: 'abc' },
    resourceGroupOverrides: { vnetResourceGroupName: 'rg-custom-override' },
    tags: { PrivateTagKey: 'PrivateTagVal' },
  });
  assert.ok(red2.shortPrefixWarnings.some((w) => w.includes('abc')));
  assert.equal(/[\u0080-\u009f\u00ad\u034f\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\ufff9-\ufffb]|[\u{E0000}-\u{E007F}]/u.test(red2.text), false);
  for (const leak of [
    'dce-priv', 'dcr-priv', 'gal_priv', 'sp-priv', 'aa-priv', 'pe-priv',
    'vnet-priv', 'snet-priv', 'pool-priv', 'vol-priv', 'vm-priv', 'ra-priv', 'pa-priv',
    '/users/bob', '/home/carol', 'C:\\Users\\dave',
    'customWorkloadToken', 'rg-custom-override', 'PrivateTagKey', 'PrivateTagVal',
  ]) {
    assert.ok(!red2.text.includes(leak), `Phase 2 leak: ${leak} in ${red2.text}`);
  }

  // Value-only handoff redaction preserves JSON keys even when tags collide with schema keys
  const handoffCollide = D.buildHandoffExport(
    {
      ...BASE_CFG,
      isLab: false,
      tags: { owner: 'workspaces', workspace: 'secretWsToken' },
    },
    {
      workspaceResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/workspaces/secretWsToken`,
      subscriptionIds: [SUB],
    },
    'public-redacted'
  );
  assert.ok(Object.hasOwn(handoffCollide.outputs, 'workspaceResourceId'), 'JSON key workspaceResourceId must not be corrupted');
  assert.ok(!handoffCollide.outputs.workspaceResourceId.includes('secretWsToken'));

  // Regression: redactForPublicReport, buildHandoffExport('public-redacted'), and buildIssueUrl must invoke maskDeploySecrets
  const hexSecret = 'b'.repeat(64);
  const awsKey = 'AKIA' + '1234567890ABCDEF';
  const ghTok = 'ghp_' + 'syntheticTokenValue123456';
  const pemBody = 'MIIBVQIBADANBgkqhkiG9w0';
  const sigVal = 'syntheticEncodedSig987';
  const sasVal = 'syntheticSasSecretValue';
  const secretReport = [
    `aws=${awsKey}`,
    `gh=${ghTok}`,
    `hex=${hexSecret}`,
    `-----BEGIN PRIVATE KEY-----\n${pemBody}\n-----END PRIVATE KEY-----`,
    `url=https://acct.blob.core.windows.net/c?sig%3D${sigVal}`,
    `SAS_TOKEN="${sasVal}"`,
  ].join('\n');
  const redSecrets = D.redactForPublicReport(secretReport);
  assert.ok(redSecrets.counts.secret >= 6, `expected >= 6 masked secrets, got ${redSecrets.counts.secret}`);
  for (const leaked of [awsKey, ghTok, hexSecret, pemBody, sigVal, sasVal]) {
    assert.ok(!redSecrets.text.includes(leaked), `secret leaked in redactForPublicReport: ${leaked}`);
  }

  const secretHandoff = D.buildHandoffExport(
    { ...BASE_CFG, isLab: false },
    {
      hostPoolResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/hostPools/hp-1`,
      createdResourceGroups: [`rg-${awsKey}`, `rg-${ghTok}`, `rg-${hexSecret}`],
      subscriptionIds: [SUB],
      labRunId: `SAS_TOKEN="${sasVal}"`,
    },
    'public-redacted'
  );
  const handoffJson = JSON.stringify(secretHandoff.outputs);
  for (const leaked of [awsKey, ghTok, hexSecret, sasVal]) {
    assert.ok(!handoffJson.includes(leaked), `secret leaked in public-redacted handoff: ${leaked}`);
  }

  const secretIssue = D.buildIssueUrl(
    'https://github.com/avd-ops/avd-ops',
    'bug',
    { note: secretReport, subscriptionId: SUB },
    {},
    { previewConfirmed: true }
  );
  const decodedUrl = decodeURIComponent(secretIssue.url);
  for (const leaked of [SUB, awsKey, ghTok, hexSecret, pemBody, sigVal, sasVal]) {
    assert.ok(!decodedUrl.includes(leaked), `secret leaked in buildIssueUrl: ${leaked}`);
  }
});

test('buildParametersJson enforces per-path prefix maxLength, DeleteAll->KeepNone mapping, and linear-time FQDN redaction', () => {
  // Per-path virtualMachineNamePrefix maxLength: <= 10 for automated, <= 14 for poc/standard
  const autoBase = { ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM' };
  const autoOk = D.buildParametersJson('automated', { ...autoBase, virtualMachineNamePrefix: 'avdsh12345' });
  assert.equal(autoOk.parameters.virtualMachineNamePrefix.value, 'avdsh12345');
  assert.throws(() => D.buildParametersJson('automated', { ...autoBase, virtualMachineNamePrefix: 'avdsh123456' }), /exceeds maximum 10/);

  const stdOk = D.buildParametersJson('standard', { ...BASE_CFG, virtualMachineNamePrefix: 'avdsh123456789' });
  assert.equal(stdOk.parameters.virtualMachineNamePrefix.value, 'avdsh123456789');
  assert.throws(() => D.buildParametersJson('standard', { ...BASE_CFG, virtualMachineNamePrefix: 'avdsh1234567890' }), /exceeds maximum 14/);
  assert.throws(() => D.buildParametersJson('poc', { ...BASE_CFG, virtualMachineNamePrefix: 'avdsh1234567890' }), /exceeds maximum 14/);

  // automated DeleteAll -> KeepNone mapping & enum checks
  const autoDel = D.buildParametersJson('automated', { ...autoBase, failedSessionHostCleanupPolicy: 'DeleteAll' });
  assert.equal(autoDel.parameters.failedSessionHostCleanupPolicy.value, 'KeepNone');
  assert.throws(() => D.buildParametersJson('automated', { ...autoBase, failedSessionHostCleanupPolicy: 'InvalidPolicy' }), /failedSessionHostCleanupPolicy/);
  assert.equal(D.buildParametersJson('standard', { ...BASE_CFG, keyManagementDisks: 'CustomerManaged' }).parameters.keyManagementDisks.value, 'CustomerManaged');
  assert.throws(() => D.buildParametersJson('poc', { ...BASE_CFG, keyManagementDisks: 'CustomerManaged' }), /keyManagementDisks/);
  assert.throws(() => D.buildParametersJson('automated', { ...BASE_CFG, path: 'automated', keyManagementDisks: 'PlatformManaged' }), /PlatformManaged.*automated/);
  assert.throws(() => D.buildParametersJson('poc', { ...BASE_CFG, identitySolution: 'EntraId' }), /identitySolution/);
  assert.throws(() => D.buildParametersJson('poc', { ...BASE_CFG, cloud: 'other' }), /Cloud/);

  // Linear-time FQDN redaction guard on pathological 'a.'.repeat(...) input
  const pathological = `${'a.'.repeat(25000)}invalid`;
  const redPath = D.redactForPublicReport(pathological);
  assert.equal(redPath.text, pathological);

  // M5: existingSubnetResourceId takes precedence over virtualMachineSubnetResourceId (matches PowerShell)
  const altSnet = `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-existing`;
  const stdSnet = D.buildParametersJson('standard', {
    ...BASE_CFG,
    existingSubnetResourceId: altSnet,
    virtualMachineSubnetResourceId: SNET,
  });
  assert.equal(stdSnet.parameters.virtualMachineSubnetResourceId.value, altSnet);
});

test('supports Standard_D2as_v6 in centralus snapshot and maps poc appGroupSecurityGroups guid:name to entraGroupType', () => {
  const grpId = '33333333-3333-3333-3333-333333333333';
  const cfg = D.buildDeployConfig({
    ...BASE_CFG,
    path: 'poc',
    location: 'centralus',
    virtualMachineSize: 'Standard_D2as_v6',
    deployFSLogixStorage: false,
    enableMonitoring: true,
    appGroupSecurityGroups: [`${grpId}:AVD Users`],
    unknownCeilings: { 'logAnalytics:PerGB2018': 2.0 },
  });
  assert.deepEqual(cfg.appGroupSecurityGroups, [`${grpId}:AVD Users`]);

  const pocParams = D.buildParametersJson('poc', cfg);
  assert.deepEqual(pocParams.parameters.appGroupSecurityGroups.value, [
    { id: grpId, name: 'AVD Users' },
  ]);

  const est = D.estimateCost(
    { ...cfg, sessionHostCount: 1, horizonDays: 1 },
    retailSnapshot,
    {
      now: '2026-12-24T18:00:00Z',
      informedConsentChecked: true,
      unknownCeilings: {
        'logAnalytics:PerGB2018': 2.0,
        'dcr:DropProcessing': 1.0,
        'natGateway:DataProcessed': 1.0,
      },
    }
  );
  const vmLine = est.lines.find((l) => l.key === 'vm:Standard_D2as_v6');
  assert.ok(vmLine, 'expected vm:Standard_D2as_v6 line in estimateCost output');
  assert.equal(vmLine.status, 'priced');
  assert.equal(vmLine.unitPrice, 0.103);
  assert.equal(est.canProceed, true);
});

test('estimateCost scales fixedMonthly 1 Hour meter (ddos:NetworkProtection) by SAFE_LIMITS.ceilingMonthHours (744) with ceilMonth', () => {
  const customSnap = {
    ...retailSnapshot,
    items: [
      ...retailSnapshot.items.filter((i) => i.meterKey !== 'ddos:NetworkProtection'),
      {
        cloud: 'commercial',
        region: 'Global',
        meterKey: 'ddos:NetworkProtection',
        unit: '1 Hour',
        retailPrice: 4.032258,
      },
    ],
  };

  const baseDdosCfg = {
    ...BASE_CFG,
    path: 'poc',
    deployNetworking: false,
    deploySharedServices: false,
    deployFSLogixStorage: false,
    enableMonitoring: false,
    deployDDoSNetworkProtection: true,
  };

  const est31 = D.estimateCost(
    { ...baseDdosCfg, horizonDays: 31, usageAssumptions: { premiumDiskCount: 0, natGatewayDataProcessedGb: 0 } },
    customSnap,
    { now: '2026-12-24T18:00:00Z', informedConsentChecked: true }
  );
  const ddosLine = est31.lines.find((l) => l.key === 'ddos:NetworkProtection');
  assert.ok(ddosLine, 'expected ddos:NetworkProtection line');
  assert.equal(ddosLine.monthlyUsd, 3000);
  assert.equal(est31.fixedHorizonUsd, 3000);

  const est32 = D.estimateCost(
    { ...baseDdosCfg, horizonDays: 32, usageAssumptions: { premiumDiskCount: 0, natGatewayDataProcessedGb: 0 } },
    customSnap,
    { now: '2026-12-24T18:00:00Z', informedConsentChecked: true }
  );
  assert.equal(est32.fixedHorizonUsd, 6000);
});

test('estimateCost prices natGatewayFlowlogs:V1 by GB volume (natGatewayFlowlogsGb), not resource count', () => {
  const cfg = {
    ...BASE_CFG,
    path: 'standard',
    deployNetworking: true,
    deployFSLogixStorage: false,
    enableMonitoring: false,
    usageAssumptions: {
      natGatewayFlowlogsCount: 1,
      natGatewayFlowlogsGb: 500,
    },
  };
  const customSnap = {
    ...retailSnapshot,
    items: [
      ...retailSnapshot.items,
      { cloud: 'commercial', region: 'Global', meterKey: 'natGatewayFlowlogs:V1', unit: '1 GB', retailPrice: 0.5 },
    ],
  };
  const est = D.estimateCost(cfg, customSnap, { now: '2026-12-24T18:00:00Z', informedConsentChecked: true });
  const flowLine = est.lines.find((l) => l.key === 'natGatewayFlowlogs:V1');
  assert.ok(flowLine, 'expected natGatewayFlowlogs:V1 line');
  assert.equal(flowLine.qty, 500);
  assert.equal(flowLine.monthlyUsd, 250);
});

test('estimateCost fixedMonthly divides by billingUnitQuantity', () => {
  const loadedContract = require('../site/deploy/deploy-contract.json');
  const origDef = loadedContract.meterDefinitions.find((m) => m.meterKey === 'ddos:NetworkProtection');
  const origBq = origDef.billingUnitQuantity;
  origDef.billingUnitQuantity = 2;
  try {
    const cfg = {
      ...BASE_CFG,
      path: 'standard',
      deployNetworking: true,
      deployFSLogixStorage: false,
      enableMonitoring: false,
      deployDDoSNetworkProtection: true,
      horizonDays: 31,
    };
    const customSnap = {
      ...retailSnapshot,
      items: [
        ...retailSnapshot.items.filter((i) => i.meterKey !== 'ddos:NetworkProtection'),
        { cloud: 'commercial', region: 'Global', meterKey: 'ddos:NetworkProtection', unit: '1 Hour', retailPrice: 4.032258 },
      ],
    };
    const est = D.estimateCost(cfg, customSnap, { now: '2026-12-24T18:00:00Z', informedConsentChecked: true });
    const ddosLine = est.lines.find((l) => l.key === 'ddos:NetworkProtection');
    assert.ok(ddosLine, 'expected ddos:NetworkProtection line');
    assert.equal(ddosLine.monthlyUsd, 1500);
  } finally {
    origDef.billingUnitQuantity = origBq;
  }
});

test('estimateCost and buildDeployConfig support sub-day horizonHours and configurable logAnalyticsDailyQuotaGb', () => {
  const baseLabCfg = {
    ...BASE_CFG,
    path: 'poc',
    location: 'centralus',
    virtualMachineSize: 'Standard_D2as_v6',
    deployFSLogixStorage: false,
    enableMonitoring: true,
    isLab: true,
  };
  const opts = {
    now: '2026-12-24T18:00:00Z',
    informedConsentChecked: true,
    unknownCeilings: { 'logAnalytics:PerGB2018': 2.0 },
  };

  // Sub-day horizonHours scaling and continuity with horizonDays: 1 at 24h
  const est2h = D.estimateCost({ ...baseLabCfg, horizonHours: 2 }, retailSnapshot, opts);
  const est12h = D.estimateCost({ ...baseLabCfg, horizonHours: 12 }, retailSnapshot, opts);
  const est24h = D.estimateCost({ ...baseLabCfg, horizonHours: 24 }, retailSnapshot, opts);
  const est1d = D.estimateCost({ ...baseLabCfg, horizonDays: 1 }, retailSnapshot, opts);

  assert.equal(est2h.writtenCostEstimate.horizonHours, 2);
  assert.equal(est2h.writtenCostEstimate.horizonDays, 1);
  assert.equal(est2h.retryBufferUsd, 1.0);
  assert.equal(est12h.retryBufferUsd, 2.5);
  assert.equal(est24h.retryBufferUsd, 5.0);
  assert.equal(est24h.horizonUsd, est1d.horizonUsd);
  assert.equal(est24h.retryBufferUsd, est1d.retryBufferUsd);
  assert.equal(est24h.totalCeilingUsd, est1d.totalCeilingUsd);
  assert.equal(est1d.writtenCostEstimate.horizonHours, undefined, 'omit horizonHours when unset');
  assert.ok(est2h.horizonUsd < est1d.horizonUsd);

  // Explicit retryBufferUsd override takes precedence for sub-day runs
  const estOverride = D.estimateCost({ ...baseLabCfg, horizonHours: 2 }, retailSnapshot, { ...opts, retryBufferUsd: 3.25 });
  assert.equal(estOverride.retryBufferUsd, 3.25);

  // fixedMonthly meter retains full 1-month minimum for sub-day horizonHours
  const ddosSnap = {
    ...retailSnapshot,
    items: [
      ...retailSnapshot.items.filter((i) => i.meterKey !== 'ddos:NetworkProtection'),
      { cloud: 'commercial', region: 'Global', meterKey: 'ddos:NetworkProtection', unit: '1 Hour', retailPrice: 4.032258 },
    ],
  };
  const ddos2h = D.estimateCost(
    { ...baseLabCfg, deployNetworking: false, deploySharedServices: false, enableMonitoring: false, deployDDoSNetworkProtection: true, horizonHours: 2, usageAssumptions: { premiumDiskCount: 0, natGatewayDataProcessedGb: 0 } },
    ddosSnap,
    { now: '2026-12-24T18:00:00Z', informedConsentChecked: true }
  );
  assert.equal(ddos2h.fixedHorizonUsd, 3000);

  // Validation guards: mutual exclusion, isLab required, integer 1..24 bounds
  assert.throws(() => D.estimateCost({ ...baseLabCfg, horizonDays: 1, horizonHours: 2 }, retailSnapshot, opts), /both horizonDays and horizonHours/);
  assert.throws(() => D.estimateCost({ ...baseLabCfg, isLab: false, horizonHours: 2 }, retailSnapshot, opts), /isLab/);
  for (const badHh of [0, 25, 1.5]) {
    assert.throws(() => D.estimateCost({ ...baseLabCfg, horizonHours: badHh }, retailSnapshot, opts), /horizonHours/);
  }

  // logAnalyticsDailyQuotaGb overrides default 0.05 (1.55 GB/mo)
  const estDefaultLa = D.estimateCost({ ...baseLabCfg, horizonHours: 2 }, retailSnapshot, opts);
  assert.equal(estDefaultLa.dailyQuotaGb, 0.05);
  assert.equal(estDefaultLa.lines.find((l) => l.key === 'logAnalytics:PerGB2018').qty, 1.55);

  const estCustomLa = D.estimateCost({ ...baseLabCfg, horizonHours: 2, logAnalyticsDailyQuotaGb: 0.5 }, retailSnapshot, opts);
  assert.equal(estCustomLa.dailyQuotaGb, 0.5);
  assert.equal(estCustomLa.lines.find((l) => l.key === 'logAnalytics:PerGB2018').qty, 15.5);

  for (const badQ of [0, 0.01, 101]) {
    assert.throws(() => D.estimateCost({ ...baseLabCfg, logAnalyticsDailyQuotaGb: badQ }, retailSnapshot, opts), /logAnalyticsDailyQuotaGb/);
  }

  // buildDeployConfig maps horizonHours (omitting horizonDays) and logAnalyticsDailyQuotaGb
  const built = D.buildDeployConfig({ ...baseLabCfg, horizonHours: 2, logAnalyticsDailyQuotaGb: 0.5 });
  assert.equal(built.horizonHours, 2);
  assert.equal(built.horizonDays, undefined);
  assert.equal(built.logAnalyticsDailyQuotaGb, 0.5);
  assert.throws(() => D.buildDeployConfig({ ...baseLabCfg, horizonDays: 1, horizonHours: 2 }), /both horizonDays and horizonHours/);
  assert.throws(() => D.buildDeployConfig({ ...baseLabCfg, isLab: false, horizonHours: 2 }), /isLab/);
  assert.throws(() => D.buildDeployConfig({ ...baseLabCfg, logAnalyticsDailyQuotaGb: 0.01 }), /logAnalyticsDailyQuotaGb/);
});

test('PR-0a.1: buildParametersJson emits keyVaultRetentionInDays, estimateCost covers OS disks, 10 stage-implied meters, and ANF sizing', () => {
  // keyVaultRetentionInDays emitted on sharedServices/standard/automated, forced 90 when purge protection locked
  const ssLab = D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: 14 });
  assert.equal(ssLab.parameters.keyVaultRetentionInDays.value, 14);
  const ssLocked = D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: false, keyVaultRetentionInDays: 14 });
  assert.equal(ssLocked.parameters.keyVaultRetentionInDays.value, 90);
  const stdLab = D.buildParametersJson('standard', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: 21 });
  assert.equal(stdLab.parameters.keyVaultRetentionInDays.value, 21);
  const autoLocked = D.buildParametersJson('automated', { ...BASE_CFG, keyManagementDisks: 'CustomerManagedHSM', isLab: true, reuseExistingKeyVault: true, keyVaultRetentionInDays: 7 });
  assert.equal(autoLocked.parameters.keyVaultRetentionInDays.value, 90);

  // OS disks computed from sessionHostCount + helperVmCount
  const diskEst = D.estimateCost(
    { ...BASE_CFG, path: 'standard', sessionHostCount: 3, enableHelperVm: true, deployNetworking: false, deploySharedServices: false, deployFSLogixStorage: false, enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(diskEst.lines.find((l) => l.key === 'disk:P10_LRS').qty, 4);
  const stdSsdEst = D.estimateCost(
    { ...BASE_CFG, path: 'standard', sessionHostCount: 2, diskSku: 'StandardSSD_LRS', deployNetworking: false, deploySharedServices: false, deployFSLogixStorage: false, enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(stdSsdEst.lines.find((l) => l.key === 'disk:E10_LRS').qty, 2);

  // All 10 stage-implied meters auto-included when enabled stages active; fail closed in unresolvedUnknowns
  const allActive = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      deployNetworking: true,
      defaultRouting: 'nat',
      deploySharedServices: true,
      deployFSLogixStorage: true,
      storageBackend: 'anf',
      enableMonitoring: true,
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  const activeKeys = new Set(allActive.lines.map((l) => l.key));
  for (const mKey of [
    'privateEndpoint:Standard',
    'privateEndpoint:DataProcessed',
    'privateDnsZone:Zone',
    'privateDns:Queries',
    'natGateway:DataProcessed',
    'recoveryServicesVault:Base',
    'backupVault:Base',
    'network:InterAzEgress',
    'anf:flexibleThroughput',
    'dcr:DropProcessing',
  ]) {
    assert.ok(activeKeys.has(mKey), `expected stage-implied meter ${mKey}`);
  }
  assert.equal(allActive.canProceed, false);
  assert.ok(allActive.unresolvedUnknowns.includes('privateEndpoint:DataProcessed'));
  assert.ok(allActive.unresolvedUnknowns.includes('dcr:DropProcessing'));

  // ANF pool sizing: respects 1 TiB Microsoft Learn min vs 4 TiB pinned template floor, gated on storageBackend === 'anf'
  const anf2TiB = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: true, storageBackend: 'anf', usageAssumptions: { anfCapacityPoolTiB: 2 } },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(anf2TiB.anfPoolSizeTiBMin, 1);
  assert.equal(anf2TiB.anfPoolSizeTiBDefault, 4);
  assert.equal(anf2TiB.lines.find((l) => l.key === 'anf:capacityPoolTiB').qty, 2);
  assert.ok(anf2TiB.warnings.some((w) => /1 TiB.*4 TiB/i.test(w)));

  const anfHalfTiB = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: true, storageBackend: 'anf', usageAssumptions: { anfCapacityPoolTiB: 0.5 } },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(anfHalfTiB.lines.find((l) => l.key === 'anf:capacityPoolTiB').qty, 1);

  const nonAnf = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: false, storageBackend: 'anf', enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(nonAnf.lines.some((l) => l.key === 'anf:capacityPoolTiB'), false);
  assert.equal(nonAnf.lines.some((l) => l.key === 'anf:flexibleThroughput'), false);

  const azureFilesWithAnfAssumption = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: true, storageBackend: 'azureFiles', usageAssumptions: { anfCapacityPoolTiB: 2 }, enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(azureFilesWithAnfAssumption.lines.some((l) => l.key === 'anf:capacityPoolTiB'), false);
  assert.equal(azureFilesWithAnfAssumption.lines.some((l) => l.key === 'anf:flexibleThroughput'), false);

  const anfDefaultFloor = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: true, storageBackend: 'anf', enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(anfDefaultFloor.lines.find((l) => l.key === 'anf:capacityPoolTiB').qty, 4);

  const anf6TiB = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployFSLogixStorage: true, storageBackend: 'anf', usageAssumptions: { anfCapacityPoolTiB: 6 }, enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(anf6TiB.lines.find((l) => l.key === 'anf:capacityPoolTiB').qty, 6);

  // Explicit usageAssumptions=0 suppresses all 10 stage-implied meters and OS disks; disabled stages omit them too.
  const zeroedAll = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      deployNetworking: true,
      defaultRouting: 'nat',
      deploySharedServices: true,
      deployFSLogixStorage: true,
      storageBackend: 'anf',
      enableMonitoring: true,
      usageAssumptions: {
        premiumDiskCount: 0,
        privateEndpointCount: 0,
        privateEndpointDataProcessedGb: 0,
        privateDnsZoneCount: 0,
        privateDnsQueryCount: 0,
        natGatewayDataProcessedGb: 0,
        recoveryServicesVaultCount: 0,
        backupVaultCount: 0,
        networkInterAzEgressGb: 0,
        anfFlexibleThroughputMiBps: 0,
        dcrDropProcessingGb: 0,
      },
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  for (const suppressed of [
    'disk:P10_LRS',
    'privateEndpoint:Standard',
    'privateEndpoint:DataProcessed',
    'privateDnsZone:Zone',
    'privateDns:Queries',
    'natGateway:DataProcessed',
    'recoveryServicesVault:Base',
    'backupVault:Base',
    'network:InterAzEgress',
    'anf:flexibleThroughput',
    'dcr:DropProcessing',
  ]) {
    assert.equal(zeroedAll.lines.some((l) => l.key === suppressed), false, `expected ${suppressed} suppressed`);
    assert.equal(zeroedAll.unresolvedUnknowns.includes(suppressed), false, `expected ${suppressed} out of unresolvedUnknowns`);
  }

  const disabledStages = D.estimateCost(
    { ...BASE_CFG, path: 'standard', deployNetworking: false, deploySharedServices: false, deployFSLogixStorage: false, enableMonitoring: false, keyManagementDisks: 'PlatformManaged' },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  for (const stageMeter of [
    'privateEndpoint:Standard',
    'privateEndpoint:DataProcessed',
    'privateDnsZone:Zone',
    'privateDns:Queries',
    'natGateway:DataProcessed',
    'recoveryServicesVault:Base',
    'backupVault:Base',
    'network:InterAzEgress',
    'anf:flexibleThroughput',
    'dcr:DropProcessing',
  ]) {
    assert.equal(disabledStages.lines.some((l) => l.key === stageMeter), false, `disabled stage emitted ${stageMeter}`);
  }
  assert.equal(disabledStages.logAnalyticsOverrunUsd, 0);

  // Additional buildParametersJson retention defaults, reuse locks, automated non-reuse, and bounds checks.
  const ssDefaultRet = D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false });
  assert.equal(ssDefaultRet.parameters.keyVaultRetentionInDays.value, 90);
  const ssReuseLocked = D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: true, keyVaultRetentionInDays: 14 });
  assert.equal(ssReuseLocked.parameters.keyVaultRetentionInDays.value, 90);
  const autoLab = D.buildParametersJson('automated', { ...BASE_CFG, keyManagementDisks: 'CustomerManagedHSM', isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: 21 });
  assert.equal(autoLab.parameters.keyVaultRetentionInDays.value, 21);
  assert.throws(() => D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: 6 }), /keyVaultRetentionInDays/);
  assert.throws(() => D.buildParametersJson('sharedServices', { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: 91 }), /keyVaultRetentionInDays/);
});

test('PR-0a.1 Gate 2 regressions: lab purge protection, HSM fallback removal, $3 floor, null/0 parity, and override validation', () => {
  // 1. Lab config with keyVaultEnablePurgeProtection: true emits true and locks keyVaultRetentionInDays to 90.
  for (const st of ['sharedServices', 'standard']) {
    const labPurge = D.buildParametersJson(st, {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: true,
      keyVaultRetentionInDays: 14,
    });
    assert.equal(labPurge.parameters.keyVaultEnablePurgeProtection.value, true);
    assert.equal(labPurge.parameters.keyVaultRetentionInDays.value, 90);
  }

  // 2. Omitted hsmRetentionDays does NOT fall back to keyVaultRetentionInDays < 90 in estimateCost or buildDeployConfig.
  const noHsmFallback = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyVaultRetentionInDays: 14,
      keyManagementDisks: 'CustomerManagedHSM',
      enableMonitoring: false,
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(noHsmFallback.hsmRetentionDays, 90);
  assert.equal(noHsmFallback.hsmOverrunUsd, 6480);

  const cfgNoHsmFallback = D.buildDeployConfig({
    ...BASE_CFG,
    path: 'standard',
    isLab: true,
    reuseExistingKeyVault: false,
    keyVaultEnablePurgeProtection: false,
    keyVaultRetentionInDays: 14,
    keyManagementDisks: 'CustomerManagedHSM',
  });
  assert.equal(cfgNoHsmFallback.hsmRetentionDays, 90);

  // 3. Minimum 0.023 daily quota accepted cleanly.
  const minQuota = D.estimateCost(
    { ...BASE_CFG, enableMonitoring: true, logAnalyticsDailyQuotaGb: 0.023 },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(minQuota.dailyQuotaGb, 0.023);

  // 4. Small unknownCeilings['managedHsm:StandardB1'] = 10 still enforces $3.00/hr floor and emits smallCeilingWarnings; 3000 emits none.
  const smallHsmCeiling = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyManagementDisks: 'CustomerManagedHSM',
      hsmRetentionDays: 7,
      enableMonitoring: false,
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'managedHsm:StandardB1': 10 } }
  );
  assert.equal(smallHsmCeiling.hsmOverrunUsd, 504); // 7 * 24 * $3.00/hr floor (not 10/672)
  assert.ok(smallHsmCeiling.smallCeilingWarnings.some((w) => /managedHsm:StandardB1/.test(w) && /2016/.test(w)));

  const okHsmCeiling = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyManagementDisks: 'CustomerManagedHSM',
      hsmRetentionDays: 7,
      enableMonitoring: false,
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'managedHsm:StandardB1': 3000 } }
  );
  assert.equal(okHsmCeiling.smallCeilingWarnings.length, 0);
  assert.equal(okHsmCeiling.hsmOverrunUsd, 750);

  // 5. PS/JS parity: hsmRetentionDays: 0 clamps to 7 in estimateCost; keyVaultRetentionInDays: null defaults to 90 in buildParametersJson.
  const zeroHsmDays = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'standard',
      isLab: true,
      reuseExistingKeyVault: false,
      keyVaultEnablePurgeProtection: false,
      keyManagementDisks: 'CustomerManagedHSM',
      hsmRetentionDays: 0,
      enableMonitoring: false,
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(zeroHsmDays.hsmRetentionDays, 7);
  assert.equal(zeroHsmDays.hsmOverrunUsd, 504);

  for (const st of ['sharedServices', 'standard']) {
    const nullKvRet = D.buildParametersJson(st, { ...BASE_CFG, isLab: true, reuseExistingKeyVault: false, keyVaultRetentionInDays: null });
    assert.equal(nullKvRet.parameters.keyVaultRetentionInDays.value, 90);
  }

  // 6. Fail closed on negative, NaN, Infinity, boolean, or non-numeric overrides.
  for (const badLa of [-1, Number.NaN, Number.POSITIVE_INFINITY, 'abc', true]) {
    assert.throws(
      () => D.estimateCost({ ...BASE_CFG, enableMonitoring: true, logAnalyticsOverrunUsd: badLa }, retailSnapshot),
      /logAnalyticsOverrunUsd/
    );
    assert.throws(
      () => D.buildDeployConfig({ ...BASE_CFG, enableMonitoring: true, logAnalyticsOverrunUsd: badLa }),
      /logAnalyticsOverrunUsd/
    );
  }
  for (const badHosts of [-1, Number.NaN, Number.POSITIVE_INFINITY, 'abc', true]) {
    assert.throws(
      () => D.estimateCost({ ...BASE_CFG, path: 'standard', sessionHostCount: badHosts }, retailSnapshot),
      /sessionHostCount/
    );
  }
  for (const badRetry of [-1, Number.NaN, Number.POSITIVE_INFINITY, 'abc', true, null]) {
    assert.throws(
      () => D.estimateCost({ ...BASE_CFG }, retailSnapshot, { retryBufferUsd: badRetry }),
      /retryBufferUsd/
    );
  }
});

test('PR-0a.3: schema allOf then.required parity, buildDeployConfig completeness, and blockedRecord oneOf', () => {
  // Every if block in deploy-config.schema.json and deploy-checkpoint.schema.json #/$defs/deployConfig has required[] on its discriminator
  for (const rule of configSchema.allOf) {
    if (rule.if) {
      assert.ok(Array.isArray(rule.if.required) && rule.if.required.length > 0, `if block missing required: ${JSON.stringify(rule.if)}`);
    }
  }
  assert.deepEqual(checkpointSchema.$defs.deployConfig.allOf, configSchema.allOf);

  // blockedRecord.resourceId supports oneOf armResourceId | (policyOrRoleId & !armResourceId)
  const brResId = checkpointSchema.$defs.blockedRecord.properties.resourceId;
  assert.ok(Array.isArray(brResId.oneOf) && brResId.oneOf.length === 2);
  assert.ok(checkpointSchema.properties.extendedDeadlineJustification);
  assert.ok(checkpointSchema.properties.ownershipManifest);

  // buildDeployConfig emits all then.required fields for automated, poc, non-lab, reused KV, and reused LA
  const autoBuilt = D.buildDeployConfig({ ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM' });
  assert.equal(autoBuilt.keyManagementDisks, 'CustomerManagedHSM');
  const pocBuilt = D.buildDeployConfig({ ...BASE_CFG, path: 'poc' });
  assert.equal(pocBuilt.identitySolution, 'EntraKerberos-CloudOnly');
  const nonLabBuilt = D.buildDeployConfig({ ...BASE_CFG, isLab: false, externalAttachEligible: false, keyVaultEnablePurgeProtection: true });
  assert.equal(nonLabBuilt.externalAttachEligible, false);
  assert.equal(nonLabBuilt.keyVaultEnablePurgeProtection, true);
  const reuseKvBuilt = D.buildDeployConfig({ ...BASE_CFG, reuseExistingKeyVault: true });
  assert.equal(reuseKvBuilt.keyVaultEnablePurgeProtection, true);
  const laResId = `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.OperationalInsights/workspaces/law-01`;
  const reuseLaBuilt = D.buildDeployConfig({ ...BASE_CFG, reuseExistingLogAnalyticsWorkspace: true, existingLogAnalyticsWorkspaceResourceId: laResId });
  assert.equal(reuseLaBuilt.existingLogAnalyticsWorkspaceResourceId, laResId);

  // buildDeployConfig rejects missing existingSubnetResourceId when deployNetworking=false for standard/automated, allows poc
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, path: 'standard', vnetMode: 'existing', virtualMachineSubnetResourceId: '' }),
    /existingSubnetResourceId/
  );
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM', deployNetworking: false, virtualMachineSubnetResourceId: '' }),
    /existingSubnetResourceId/
  );
  const pocNoNet = D.buildDeployConfig({ ...BASE_CFG, path: 'poc', deployNetworking: false, virtualMachineSubnetResourceId: '' });
  assert.equal(pocNoNet.deployNetworking, false);
  assert.equal(pocNoNet.existingSubnetResourceId, undefined);

  // buildDeployConfig rejects reuseExistingLogAnalyticsWorkspace=true without existingLogAnalyticsWorkspaceResourceId
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, reuseExistingLogAnalyticsWorkspace: true }),
    /existingLogAnalyticsWorkspaceResourceId/
  );
});

test('Slice 1A C37: parseCafBinding and mergeCafBindings enforce org/stamp schemas, disjointness, naming, tagging, and RG guards', () => {
  const RO_SUB = '44444444-4444-4444-4444-444444444444';
  const CONN_SUB = '55555555-5555-5555-5555-555555555555';
  const SUB_B = '33333333-3333-3333-3333-333333333333';

  const validOrg = {
    schema: 'avd-caf-binding/v1',
    layer: 'org',
    profileName: 'contoso-org',
    tenantId: TENANT,
    approvedSubscriptions: [SUB, SUB_B],
    monitoringSubscription: { subscriptionId: RO_SUB, readOnlyPlatformSubscription: true },
    connectivitySubscription: { subscriptionId: CONN_SUB, readOnlyPlatformSubscription: true },
    naming: {
      components: ['resourceType', 'workload', 'purpose', 'environment', 'location'],
      delimiter: '-',
      workload: 'avd',
      environment: 'prod',
      resourceTypeCodes: { hostPools: 'vdpool', workspaces: 'vdws' },
    },
    tagging: {
      requiredTagKeys: ['environment', 'workload', 'owner', 'costCenter'],
      standardTags: { environment: 'prod', workload: 'avd', owner: 'platform-team', costCenter: 'cc-1000' },
      customTags: { orgUnit: 'vdi' },
    },
    resourceGroups: { strategy: 'layered' },
    subscriptionGovernance: {
      allowedLocations: ['eastus2', 'centralus'],
      monthlyBudgetAmount: 2500,
      budgetActionGroupId: `/subscriptions/${SUB}/resourceGroups/rg-mon/providers/Microsoft.Insights/actionGroups/ag-budget`,
      autoShutdownBudgetPercent: 90,
    },
  };

  const validStamp = {
    schema: 'avd-caf-binding/v1',
    layer: 'stamp',
    profileName: 'contoso-eus2-stamp',
    tenantId: TENANT,
    approvedSubscriptions: [SUB],
    targetSubscriptionId: SUB,
    identifier: 'avd01',
    virtualMachineNamePrefix: 'avdvm',
    privateDnsZonesSubscription: { subscriptionId: RO_SUB, readOnlyPlatformSubscription: true },
    naming: {
      components: ['resourceType', 'workload', 'purpose', 'customToken1', 'location'],
      delimiter: '-',
      customToken1: 'eus2',
      locationAbbreviation: 'eus2',
      fslogixProfileStoragePrefix: 'stcontosoprof',
      resourceTypeCodes: { storageAccounts: 'st' },
    },
    tagging: {
      requiredTagKeys: ['environment', 'workload', 'owner', 'costCenter', 'stamp'],
      standardTags: { owner: 'stamp-team' },
      customTags: { stamp: 'eus2-01' },
    },
    resourceGroups: {
      strategy: 'layered',
      overrides: { vnetResourceGroupName: 'rg-contoso-net-eus2' },
    },
    platformReferences: {
      existingVnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-contoso-net-eus2/providers/Microsoft.Network/virtualNetworks/vnet-1`,
      existingSubnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-contoso-net-eus2/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-hosts`,
    },
  };

  const parsedOrg = D.parseCafBinding(JSON.stringify(validOrg));
  const parsedStamp = D.parseCafBinding(JSON.stringify(validStamp));
  assert.equal(parsedOrg.layer, 'org');
  assert.equal(parsedStamp.layer, 'stamp');

  const merged = D.mergeCafBindings(parsedOrg, parsedStamp, {
    ...BASE_CFG,
    isLab: false,
    location: 'eastus2',
    reuseExistingKeyVault: true,
    keyVaultEnablePurgeProtection: true,
  });
  assert.equal(merged.identifier, 'avd01');
  assert.equal(merged.virtualMachineNamePrefix, 'avdvm');
  assert.deepEqual(merged.approvedSubscriptions, [SUB]);
  assert.deepEqual(merged.readOnlyPlatformSubscriptions, [RO_SUB, CONN_SUB]);
  assert.equal(merged.monitoringSubscriptionId, RO_SUB);
  assert.equal(merged.privateDnsZonesSubscriptionId, RO_SUB);
  assert.equal(merged.connectivitySubscriptionId, undefined, 'connectivitySubscriptionId must never be emitted');
  assert.deepEqual(merged.namingConvention.resourceTypeCodes, {
    hostPools: 'vdpool',
    workspaces: 'vdws',
    storageAccounts: 'st',
  });
  assert.equal(merged.tags.owner, 'stamp-team');
  assert.equal(merged.tags.stamp, 'eus2-01');
  assert.deepEqual(merged.requiredTagKeys, ['costCenter', 'environment', 'owner', 'stamp', 'workload']);
  assert.deepEqual(merged.resourceGroupOverrides, { vnetResourceGroupName: 'rg-contoso-net-eus2' });

  const built = D.buildDeployConfig(merged);
  assert.equal(built.schema, 'deploy-config/v2');
  assert.equal(built.connectivitySubscriptionId, undefined);
  assert.deepEqual(built.readOnlyPlatformSubscriptions, [RO_SUB, CONN_SUB]);

  // parseCafBinding fail-closed checks
  assert.throws(() => D.parseCafBinding('{"schema":"other/v1","layer":"org"}'), /Unsupported CAF binding schema/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validOrg, tenantId: undefined })), /requires tenantId/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validStamp, identifier: undefined })), /requires identifier/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validOrg, extraField: 1 })), /Unsupported CAF binding property/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validOrg, profileName: null })), /explicit null/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validOrg, tagging: { customTags: { k: 'bad\u202eval' } } })), /Unicode/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({ ...validOrg, tagging: { customTags: { clientSecret: 'x' } } })), /secret-like/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...validOrg,
    subscriptionGovernance: { autoShutdownBudgetPercent: 80 },
  })), /requires budgetActionGroupId/);

  // mergeCafBindings fail-closed checks
  assert.throws(() => D.mergeCafBindings(parsedOrg, { ...parsedStamp, tenantId: SUB_BAD }, {}), /tenantId mismatch/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, { ...parsedStamp, approvedSubscriptions: [SUB_BAD] }, {}), /not a subset/);
  assert.throws(() => D.mergeCafBindings({
    ...parsedOrg,
    monitoringSubscription: { subscriptionId: SUB, readOnlyPlatformSubscription: true },
  }, null, { isLab: true }), /both approvedSubscriptions and readOnlyPlatformSubscriptions/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    naming: { components: ['resourceType', 'workload', 'location'] },
  }, { isLab: true }), /must include "purpose"/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    naming: { components: ['resourceType', 'workload', 'purpose', 'customToken2', 'location'] },
  }, { isLab: true }), /customToken2 is required/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    tagging: { requiredTagKeys: ['CostCenter'] },
  }, { isLab: true }), /casing conflict/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    tagging: { customTags: { owner: 'dup-std' } },
  }, { isLab: true }), /collides with standardTags/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    tagging: { customTags: { 'avdops-lab-run': 'bad' } },
  }, { isLab: true }), /Reserved lab tag/);
  assert.throws(() => D.mergeCafBindings(parsedOrg, {
    ...parsedStamp,
    resourceGroups: { strategy: 'existing-precreated', overrides: { consolidatedResourceGroupName: 'rg-pre' } },
  }, { isLab: true }), /forbids existing-precreated/);
});

test('Slice 1A caf-audit-retention-gate in buildDeployConfig and estimateCost', () => {
  // Lab mode rejects auditRetentionDays > 31
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, isLab: true, auditRetentionDays: 32 }),
    /caf-audit-retention-gate.*31/
  );
  assert.throws(
    () => D.estimateCost({ ...BASE_CFG, isLab: true, auditRetentionDays: 90 }, retailSnapshot),
    /caf-audit-retention-gate.*31/
  );
  const lab31 = D.buildDeployConfig({ ...BASE_CFG, isLab: true, auditRetentionDays: 31 });
  assert.equal(lab31.auditRetentionDays, 31);
  assert.equal(lab31.unknownCeilings, undefined);

  // Non-lab > 31 requires estimatedMonthlyIngestionGb > 0
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, isLab: false, keyVaultEnablePurgeProtection: true, auditRetentionDays: 90 }),
    /estimatedMonthlyIngestionGb > 0/
  );
  assert.throws(
    () => D.estimateCost({ ...BASE_CFG, isLab: false, keyVaultEnablePurgeProtection: true, auditRetentionDays: 90 }, retailSnapshot),
    /estimatedMonthlyIngestionGb > 0/
  );

  // Non-lab > 31 with ingestion GB projects logAnalyticsExtendedRetentionGb + deterministic unknownCeilings['logAnalytics:ExtendedRetention'] = 1.0
  const nonLabCfg = D.buildDeployConfig({
    ...BASE_CFG,
    isLab: false,
    keyVaultEnablePurgeProtection: true,
    auditRetentionDays: 90,
    estimatedMonthlyIngestionGb: 10,
  });
  const expectedExtendedGb = Number((10 * ((90 - 31) / 30.4375)).toFixed(4));
  assert.equal(nonLabCfg.usageAssumptions.logAnalyticsExtendedRetentionGb, expectedExtendedGb);
  assert.equal(nonLabCfg.unknownCeilings['logAnalytics:ExtendedRetention'], 1.0);

  // estimateCost emits logAnalytics:ExtendedRetention line and resolves it when ceiling is supplied
  const estWithoutCeiling = D.estimateCost(
    {
      ...BASE_CFG,
      isLab: false,
      keyVaultEnablePurgeProtection: true,
      auditRetentionDays: 90,
      estimatedMonthlyIngestionGb: 10,
      usageAssumptions: {
        privateEndpointDataProcessedGb: 0,
        privateDnsZoneCount: 0,
        privateDnsQueryCount: 0,
        natGatewayDataProcessedGb: 0,
        recoveryServicesVaultCount: 0,
        backupVaultCount: 0,
        networkInterAzEgressGb: 0,
        dcrDropProcessingGb: 0,
      },
    },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true, unknownCeilings: { 'logAnalytics:PerGB2018': 5 } }
  );
  const extLine = estWithoutCeiling.lines.find((l) => l.key === 'logAnalytics:ExtendedRetention');
  assert.ok(extLine, 'expected logAnalytics:ExtendedRetention line');
  assert.equal(extLine.qty, expectedExtendedGb);
  assert.ok(estWithoutCeiling.unresolvedUnknowns.includes('logAnalytics:ExtendedRetention'));
  assert.equal(estWithoutCeiling.canProceed, false);

  const estWithBuilt = D.estimateCost(
    {
      ...nonLabCfg,
      usageAssumptions: {
        ...nonLabCfg.usageAssumptions,
        privateEndpointDataProcessedGb: 0,
        privateDnsZoneCount: 0,
        privateDnsQueryCount: 0,
        natGatewayDataProcessedGb: 0,
        recoveryServicesVaultCount: 0,
        backupVaultCount: 0,
        networkInterAzEgressGb: 0,
        dcrDropProcessingGb: 0,
      },
    },
    retailSnapshot,
    {
      now: '2026-12-24T05:00:00Z',
      informedConsentChecked: true,
      unknownCeilings: { ...nonLabCfg.unknownCeilings, 'logAnalytics:PerGB2018': 5 },
    }
  );
  assert.equal(estWithBuilt.unresolvedUnknowns.length, 0);
  assert.equal(estWithBuilt.canProceed, true);
});

test('Gate 2 regressions: single-dot traversal, ARM provider/type semantics, budgetActionGroupId sub, stamp-only RO sub, and lab consolidated RG ban', () => {
  const RO_SUB = '44444444-4444-4444-4444-444444444444';
  const UNAPPROVED_SUB = '66666666-6666-6666-6666-666666666666';

  // 1. Single-dot and double-dot ARM traversal rejection
  assert.throws(() => D.checkArmResourceId(`${SNET}/./sub`, 'subnet'), /\." or "\.\./);
  assert.throws(() => D.checkArmResourceId(`${SNET}/..`, 'subnet'), /\." or "\.\./);

  // 2. Exact ARM provider/type semantics in parseCafBinding
  const baseStamp = {
    schema: 'avd-caf-binding/v1',
    layer: 'stamp',
    targetSubscriptionId: SUB,
    identifier: 'avd01',
    virtualMachineNamePrefix: 'avdvm',
  };
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...baseStamp,
    platformReferences: {
      existingVnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Compute/virtualMachines/vm-1`,
    },
  })), /Microsoft\.Network/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...baseStamp,
    platformReferences: {
      existingSubnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`,
    },
  })), /Microsoft\.Network\/virtualNetworks\/subnets/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...baseStamp,
    platformReferences: {
      existingLogAnalyticsWorkspaceResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.KeyVault/vaults/kv-1`,
    },
  })), /Microsoft\.OperationalInsights/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...baseStamp,
    platformReferences: {
      existingKeyVaultResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.OperationalInsights/workspaces/law-1`,
    },
  })), /Microsoft\.KeyVault/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    ...baseStamp,
    subscriptionGovernance: {
      budgetActionGroupId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`,
    },
  })), /Microsoft\.Insights/);

  // 3. budgetActionGroupId subscription checked against authorizedSubs in mergeCafBindings
  assert.throws(() => D.mergeCafBindings(null, {
    ...baseStamp,
    approvedSubscriptions: [SUB],
    subscriptionGovernance: {
      budgetActionGroupId: `/subscriptions/${UNAPPROVED_SUB}/resourceGroups/rg-mon/providers/Microsoft.Insights/actionGroups/ag-1`,
    },
  }, { isLab: true }), /budgetActionGroupId.*unapproved subscription/);

  // 4. Stamp-only C37 (omitting approvedSubscriptions) with a readOnlyPlatformSubscription allows platformReferences in targetSubscriptionId
  const stampOnlyRo = D.mergeCafBindings(null, {
    ...baseStamp,
    monitoringSubscription: { subscriptionId: RO_SUB, readOnlyPlatformSubscription: true },
    platformReferences: {
      existingVnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`,
      existingSubnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-1`,
      existingLogAnalyticsWorkspaceResourceId: `/subscriptions/${RO_SUB}/resourceGroups/rg-mon/providers/Microsoft.OperationalInsights/workspaces/law-1`,
    },
  }, { isLab: true });
  assert.equal(stampOnlyRo.targetSubscriptionId, SUB);
  assert.deepEqual(stampOnlyRo.readOnlyPlatformSubscriptions, [RO_SUB]);
  assert.ok(stampOnlyRo.existingVnetResourceId);

  // Stamp-only C37 with RO sub still rejects platformReferences in an unapproved third subscription
  assert.throws(() => D.mergeCafBindings(null, {
    ...baseStamp,
    monitoringSubscription: { subscriptionId: RO_SUB, readOnlyPlatformSubscription: true },
    platformReferences: {
      existingVnetResourceId: `/subscriptions/${UNAPPROVED_SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`,
    },
  }, { isLab: true }), /unapproved subscription/);

  // Stamp-only C37 rejects RO sub colliding with targetSubscriptionId
  assert.throws(() => D.mergeCafBindings(null, {
    ...baseStamp,
    monitoringSubscription: { subscriptionId: SUB, readOnlyPlatformSubscription: true },
  }, { isLab: true }), /both approvedSubscriptions and readOnlyPlatformSubscriptions/);

  // 5. buildDeployConfig rejects resourceGroupOverrides.consolidatedResourceGroupName when isLab is true (without C37 file)
  assert.throws(() => D.buildDeployConfig({
    ...BASE_CFG,
    isLab: true,
    resourceGroupOverrides: { consolidatedResourceGroupName: 'rg-lab-consolidated' },
  }), /consolidatedResourceGroupName.*isLab/);
  const nonLabConsolidated = D.buildDeployConfig({
    ...BASE_CFG,
    isLab: false,
    keyVaultEnablePurgeProtection: true,
    resourceGroupOverrides: { consolidatedResourceGroupName: 'rg-prod-consolidated' },
  });
  assert.equal(nonLabConsolidated.resourceGroupOverrides.consolidatedResourceGroupName, 'rg-prod-consolidated');
});

test('Wave 1 (ADR 0072): A4 CIDR/capacity, A5/B1 5-model pricing & CSV neutralization, C1 workflow hardening, and D1 guide', () => {
  assert.equal(D.isValidRfc1918Cidr('10.20.0.0/22'), true);
  assert.equal(D.isValidRfc1918Cidr('100.64.0.0/10'), false);
  assert.equal(D.isValidRfc1918Cidr('10.0.0.1/24'), false);

  const netCfg = {
    ...BASE_CFG,
    path: 'automated',
    vnetAddressPrefix: '10.50.0.0/22',
    sessionHostCount: 4,
    defaultRouting: 'nva',
    nvaIpAddress: '10.50.0.4',
    storageBackend: 'anf',
    firewallSku: 'Basic',
    usageAssumptions: { privateEndpointCount: 5, bastionCount: 1, natGatewayDataProcessedGb: 10 },
    diskSku: 'Standard_LRS',
    subscriptionTopology: 'alz-three-sub',
  };
  const netParams = D.buildParametersJson('networking', netCfg);
  assert.deepEqual(netParams.parameters.vnetAddressPrefixes.value, ['10.50.0.0/22']);
  const purposes = netParams.parameters.subnets.value.map((s) => s.purpose);
  assert.deepEqual(new Set(purposes), new Set(['hosts', 'privateEndpoints', 'functionApp']));

  const cmpGov = D.buildCostComparison({ ...BASE_CFG, cloud: 'usgov', location: 'usgovvirginia', virtualMachineSize: 'Standard_D4ads_v5', sessionHostCount: 2, expectedMonthlyActiveHoursPerHost: 220 }, retailSnapshot);
  assert.equal(cmpGov.computeBasis, 'non-windows-ahub');
  assert.equal(cmpGov.ceilingHoursPerMonth, 744);
  assert.equal(cmpGov.annualizedHoursPerMonth, 730);
  assert.equal(cmpGov.models.find((m) => m.id === 'sp1y').monthly730Usd, 'unavailable');
  assert.ok(cmpGov.models.find((m) => m.id === 'ri1y').monthly730Usd > 0);
  assert.ok(cmpGov.models.find((m) => m.id === 'payg').ceiling744Usd > cmpGov.models.find((m) => m.id === 'payg').monthly730Usd);

  const callouts = D.buildExpensiveComponentCallouts({ ...netCfg, deployDDoSNetworkProtection: true, keyManagementDisks: 'CustomerManagedHSM' }, retailSnapshot);
  assert.ok(callouts.some((c) => c.recommendedAlternative === 'defaultRouting: "nat"' && c.addedReplacementMonthlyUsd > 0));
  assert.ok(callouts.some((c) => c.recommendedAlternative === 'storageBackend: "azureFiles"'));
  assert.ok(callouts.some((c) => c.recommendedAlternative === 'deployDDoSNetworkProtection: false'));
  assert.ok(callouts.some((c) => c.recommendedAlternative === 'keyManagementDisks: "CustomerManaged"' && c.note.includes('forbids')));
  assert.ok(callouts.some((c) => c.recommendedAlternative === 'usageAssumptions.bastionCount: 0'));

  assert.equal(D.neutralizeCsvCell('=SUM(A1:A2)'), `"'=SUM(A1:A2)"`);
  assert.equal(D.neutralizeCsvCell('  +1+2'), `"'  +1+2"`);
  assert.equal(D.neutralizeCsvCell('\t-1'), `"'\t-1"`);
  assert.equal(D.neutralizeCsvCell('|cmd'), `"'|cmd"`);
  assert.equal(D.neutralizeCsvCell('line1\n=cmd'), 'line1 =cmd');

  const execMd = D.buildExecutiveSummaryMarkdown(netCfg, retailSnapshot, null);
  assert.ok(execMd.includes('non-windows-ahub'));
  assert.ok(execMd.includes('September 8, 2028'));
  const cmpJson = D.buildCostComparisonJson(netCfg, retailSnapshot);
  assert.doesNotThrow(() => JSON.parse(cmpJson));
  const csv = D.buildPricingCalculatorCsv(netCfg, cmpGov);
  assert.ok(csv.startsWith('Category,Item,Cloud,Region,Basis,HoursPerMonth,Units,MonthlyUsd,Notes\n'));

  const wf = D.buildDeployWorkflowYaml(netCfg);
  assert.ok(wf.includes('workflow_dispatch:'));
  assert.ok(wf.includes('permissions: {}'));
  assert.ok(wf.includes('environment: avd-plan'));
  assert.ok(wf.includes('environment: avd-deploy-approval'));
  assert.ok(wf.includes('persist-credentials: false'));
  assert.ok(wf.includes('avd_toolkit_ref:'));
  assert.ok(wf.includes('toolkit_sha: ${{ steps.pin-toolkit.outputs.sha }}'));
  assert.ok(wf.includes('ref: ${{ inputs.avd_toolkit_ref }}'));
  assert.ok(wf.includes('ref: ${{ needs.plan.outputs.toolkit_sha }}'));
  assert.ok(wf.includes('id: pin-toolkit'));
  assert.ok(wf.includes('INPUT_TOOLKIT_REF: ${{ inputs.avd_toolkit_ref }}'));
  assert.ok(wf.includes('[[ "$INPUT_TOOLKIT_REF" =~ ^([0-9a-f]{40}|deploy/v[0-9]+\\.[0-9]+\\.[0-9]+)$ ]]'));
  assert.ok(wf.includes('Pinned avd-ops/avd-toolkit commit:'));
  assert.ok(wf.includes('EXPECTED_TOOLKIT_SHA: ${{ needs.plan.outputs.toolkit_sha }}'));
  assert.equal(/reference\.keyVault/.test(wf), false);
  assert.equal(/pull_request:/.test(wf), false);
  const wfLines = wf.split('\n');
  let inRun = false;
  let runIndent = 0;
  for (const line of wfLines) {
    if (/^\s+run:\s*\|/.test(line)) {
      inRun = true;
      runIndent = line.search(/\S/);
      continue;
    }
    if (inRun) {
      if (line.trim() === '') continue;
      if (line.search(/\S/) <= runIndent) { inRun = false; continue; }
      assert.equal(line.includes('${{'), false, `Unexpected expression interpolation inside run block: ${line}`);
    }
  }

  const guide = D.buildDeploymentGuideMarkdown(netCfg, retailSnapshot);
  assert.ok(guide.includes('PRIVATE REPOSITORY MANDATE'));
  assert.ok(guide.includes('AzureFirewallManagementSubnet'));
  assert.ok(guide.includes('PoC -> Pilot -> Production'));
  assert.ok(guide.includes('virtualNetworkLinks'));
});

test('Wave 2A: Option 1 BYO-Deployer Handoff, L3/local-smb fail-closed guards, and intake normalization', () => {
  assert.equal(Array.isArray(D.LEARN_LINKS), true);
  assert.deepEqual(D.LEARN_LINKS, contract.learnLinks);
  for (const url of D.LEARN_LINKS) {
    assert.ok(url.startsWith('https://learn.microsoft.com/'), `unallowed learnLink: ${url}`);
  }

  const parsed = D.parseIntake(JSON.stringify({
    schema: 'avd-intake/v2',
    estate: 'est-0a1b2c3d',
    answeredOn: '2026-12-27',
    cloud: 'commercial',
    hostPlacement: 'avd-hybrid',
    connectivity: 'intermittent',
    identityConstraints: 'hybrid-ad',
    profileStorageType: 'azureFiles',
    interrogation: {
      ruleSetSha256: `sha256:${'1'.repeat(64)}`,
      designFingerprint: `sha256:${'2'.repeat(64)}`,
      status: 'aligned',
      costGuardOutcome: 'positive',
    },
  }));
  assert.equal(parsed.hostPlacement, 'avd-hybrid');
  assert.equal(parsed.connectivity, 'intermittent');
  assert.equal(parsed.profileStorageType, 'azure-files');

  for (const hp of ['azure-local', 'avd-hybrid', 'mixed']) {
    const handoff = D.buildByoDeployerHandoff({
      hostPlacement: hp,
      cloud: 'commercial',
      connectivity: 'connected',
      profileStorageType: hp === 'azure-local' ? 'local-smb' : 'azureFiles',
    }, parsed);
    assert.equal(handoff.schema, 'byo-deployer-handoff/v1');
    assert.equal(handoff.deployerContract, 'none');
    assert.equal(handoff.hostPlacement, hp);
    assert.equal(handoff.profileStorageType, hp === 'azure-local' ? 'local-smb' : 'azure-files');
    assert.deepEqual(handoff.learnLinks, contract.learnLinks);
    assert.equal(handoff.billingDisclosures.length, 5);
    for (const b of handoff.billingDisclosures) {
      assert.ok(['unknown', 'manual-ceiling'].includes(b.pricingStatus));
      assert.notEqual(b.manualCeilingUsd, 0);
    }
    assert.equal(handoff.teardownDisclosures.length, 10);
    assert.ok(handoff.arcOnboardingChecklist.length >= 4);
    assert.equal(handoff.redactionStatus, 'public-redacted');
  }

  assert.throws(() => D.buildByoDeployerHandoff({ hostPlacement: 'azure' }), /non-Azure/);
  assert.throws(() => D.buildByoDeployerHandoff({ hostPlacement: 'azure-local', connectivity: 'disconnected' }), /disconnected/);
  assert.throws(() => D.buildByoDeployerHandoff({ hostPlacement: 'azure-local', profileStorageType: 'custom-smb' }), /profileStorageType/);

  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, hostPlacement: 'azure-local' }), /byo-deployer-handoff\/v1/);
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, hostPlacement: 'avd-hybrid' }), /byo-deployer-handoff\/v1/);
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, hostPlacement: 'mixed' }), /byo-deployer-handoff\/v1/);
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, connectivity: 'disconnected' }), /disconnected/);
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, hostPlacement: 'azure', profileStorageType: 'local-smb' }), /local-smb/);
});

test('PR #1 Option 2: CustomerManaged on automated/standard, sessionHostVmApplications guards, helperVm/LA >= 0.5 parity, and parameter forwarding', () => {
  const RO_SUB = '44444444-4444-4444-4444-444444444444';
  const vmApp1 = {
    packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/1.0.0`,
    order: 1,
    treatFailureAsDeploymentFailure: true,
  };
  const vmAppRo = {
    packageReferenceId: `/subscriptions/${RO_SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal2/applications/app2/versions/2.1.0`,
    order: 2,
    treatFailureAsDeploymentFailure: false,
  };

  // 1. standard allows CustomerManaged; poc rejects CustomerManaged; automated rejects PlatformManaged
  const stdCmParams = D.buildParametersJson('standard', {
    ...BASE_CFG,
    path: 'standard',
    keyManagementDisks: 'CustomerManaged',
    enableMonitoring: false,
    deployFSLogixStorage: false,
  });
  assert.equal(stdCmParams.parameters.keyManagementDisks.value, 'CustomerManaged');
  assert.equal(stdCmParams.parameters.enableMonitoring.value, false);
  assert.equal(stdCmParams.parameters.deployFSLogixStorage.value, false);
  assert.throws(() => D.buildParametersJson('poc', { ...BASE_CFG, path: 'poc', keyManagementDisks: 'CustomerManaged' }), /CustomerManaged.*poc/);
  assert.throws(() => D.buildParametersJson('automated', { ...BASE_CFG, path: 'automated', keyManagementDisks: 'PlatformManaged' }), /PlatformManaged.*automated/);

  // 2. automated + CustomerManaged yields $0 HSM overrun, no managedHsm:StandardB1 unknown, unconditional helperVm, and dailyQuotaGb >= 0.5 when monitoring enabled
  const autoCmCfg = D.buildDeployConfig({
    ...BASE_CFG,
    path: 'automated',
    keyManagementDisks: 'CustomerManaged',
    enableMonitoring: true,
    deployFSLogixStorage: true,
    readOnlyPlatformSubscriptions: [RO_SUB],
    sessionHostVmApplications: [vmApp1, vmAppRo],
  });
  assert.equal(autoCmCfg.keyManagementDisks, 'CustomerManaged');
  assert.equal(autoCmCfg.logAnalyticsDailyQuotaGb, 0.5);
  assert.equal(autoCmCfg.sessionHostVmApplications.length, 2);

  const autoCmEst = D.estimateCost(autoCmCfg, retailSnapshot, {
    now: '2026-12-24T05:00:00Z',
    informedConsentChecked: true,
    unknownCeilings: {
      'logAnalytics:PerGB2018': 15,
      'helperVm:Standard_D2ads_v5': 100,
      'privateEndpoint:DataProcessed': 0,
      'natGateway:DataProcessed': 0,
      'network:InterAzEgress': 0,
      'dcr:DropProcessing': 0,
    },
  });
  assert.equal(autoCmEst.hsmOverrunUsd, 0);
  assert.equal(autoCmEst.unknownKeys.includes('managedHsm:StandardB1'), false);
  assert.equal(autoCmEst.lines.find((l) => l.key === 'helperVm:Standard_D2ads_v5').qty, 1);
  assert.equal(autoCmEst.lines.find((l) => l.key === 'disk:P10_LRS').qty, 2);
  assert.equal(autoCmEst.lines.find((l) => l.key === 'logAnalytics:PerGB2018').qty, 15.5);
  assert.ok(autoCmEst.warnings.some((w) => /pre-PATCH/i.test(w)));

  // CustomerManagedHSM on automated remains HSM-gated with 90-day retention
  const autoHsmEst = D.estimateCost(
    { ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM', hsmRetentionDays: 7, enableMonitoring: false },
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(autoHsmEst.hsmRetentionDays, 90);
  assert.ok(autoHsmEst.unknownKeys.includes('managedHsm:StandardB1'));

  // Automated lab monitoring rejects logAnalyticsDailyQuotaGb < 0.5
  assert.throws(
    () => D.estimateCost({ ...BASE_CFG, path: 'automated', isLab: true, keyManagementDisks: 'CustomerManaged', enableMonitoring: true, logAnalyticsDailyQuotaGb: 0.05 }, retailSnapshot, { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }),
    /0\.5/
  );

  // automated buildParametersJson emits enableMonitoring, deployFSLogixStorage, and sessionHostVmApplications
  const autoParams = D.buildParametersJson('automated', autoCmCfg);
  assert.equal(autoParams.parameters.keyManagementDisks.value, 'CustomerManaged');
  assert.equal(autoParams.parameters.enableMonitoring.value, true);
  assert.equal(autoParams.parameters.deployFSLogixStorage.value, true);
  assert.deepEqual(autoParams.parameters.sessionHostVmApplications.value, [vmApp1, vmAppRo]);

  // 3. sessionHostVmApplications validation guards
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, path: 'standard', sessionHostVmApplications: [vmApp1] }),
    /only supported on path "automated"/
  );
  assert.throws(
    () => D.buildParametersJson('poc', { ...BASE_CFG, path: 'poc', sessionHostVmApplications: [vmApp1] }),
    /only supported on path "automated"/
  );
  for (const badApps of [
    [{ ...vmApp1, packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/latest` }],
    [{ ...vmApp1, packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/1.0` }],
    [{ ...vmApp1, packageReferenceId: `/subscriptions/${SUB_BAD}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/1.0.0` }],
    [vmApp1, { ...vmAppRo, order: 1 }],
    [{ ...vmApp1, order: 26 }],
    [vmApp1, { ...vmApp1, order: 2, packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/2.0.0` }],
  ]) {
    assert.throws(
      () => D.buildDeployConfig({ ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManaged', readOnlyPlatformSubscriptions: [RO_SUB], sessionHostVmApplications: badApps }),
      /sessionHostVmApplications|Duplicate/
    );
  }
});

function makeValidWorkloadPlanFixture(overrides = {}) {
  const base = {
    schema: 'avd-workload-plan/v1',
    exportMode: 'public-redacted',
    exportable: true,
    pricingCatalogSha256: catalogPin.CATALOG_SHA256,
    pricedAtUtc: catalogPin.CATALOG_PRICED_AT_UTC,
    stalePriceSnapshot: false,
    pricingBasis: 'retail-list',
    customOverridesApplied: false,
    hasSuppressedSmallCohorts: false,
    cloudEnvironment: 'commercial',
    region: 'eastus2',
    designPhilosophy: {
      forStandingPreset: 'none',
      ahubEligibleAttested: true,
      isReusedWorkspace: false,
      defaultRouting: 'nat',
    },
    inputConfidence: 'observed',
    tcoDisclosure: {
      includedForPreset: 'none',
      includedLicensingLayer: true,
      includedDualRunLayer: true,
      includedPhysicalPcBaseline: false,
      excludedMeters: [],
      unknownMeters: [],
      ceilingGateSeparate: true,
      survivingCohortsOnly: true,
      forStandingScope: 'landing-zone-estate',
    },
    cohorts: [
      {
        cohortId: 'ab12cd34',
        personaId: 'knowledge-worker',
        inputConfidence: 'observed',
        regionalCapacityStatus: 'available',
        eliminatedTargets: [],
        candidates: [
          {
            candidateId: 'avd-pooled:Standard_D4ads_v5',
            target: 'avd-pooled',
            status: 'priced',
            isParetoOptimal: true,
            opsOverheadTier: 'azure-iaas-managed',
            sizing: {
              valid: true,
              sku: 'Standard_D4ads_v5',
              vcpu: 4,
              memoryGiB: 16,
              hosts: 2,
              densityBasis: 'prior',
            },
            osDisk: {
              diskType: 'managed',
              sku: 'P10_LRS',
              osImageGiB: 128,
              persistent24x7Billing: true,
            },
            autoscaleSchedule: {
              totalHostHours: 1460,
              activeHostHours: 500,
              deallocatedHostHours: 960,
              autoscaleDutyCyclePct: 34.25,
              activeHoursPerUserMonth: 180,
              offHoursMonth: 202,
              businessDays: 22,
              scheduleSource: 'default',
              minActiveHosts: 1,
              minActiveHostsOffhours: 0,
            },
            costModels: {
              computeMeterName: 'ahbHourly',
              ahubEligibleAttested: true,
              autoscaleDutyCyclePct: 34.25,
              models: {
                payg: { status: 'priced', effectiveHourlyUsd: 0.376, commitmentHourlyUsd: 0.376, monthlyUsd: 188.0, annualUsd: 2256.0, breakEvenUtilizationPct: 100.0, riTrapDetected: false },
                sp1y: { status: 'priced', effectiveHourlyUsd: 0.25, commitmentHourlyUsd: 0.25, monthlyUsd: 365.0, annualUsd: 4380.0, breakEvenUtilizationPct: 66.5, riTrapDetected: false },
                sp3y: { status: 'priced', effectiveHourlyUsd: 0.2, commitmentHourlyUsd: 0.2, monthlyUsd: 292.0, annualUsd: 3504.0, breakEvenUtilizationPct: 53.2, riTrapDetected: false },
                ri1y: { status: 'priced', effectiveHourlyUsd: 0.24, commitmentHourlyUsd: 0.24, monthlyUsd: 350.4, annualUsd: 4204.8, breakEvenUtilizationPct: 63.8, riTrapDetected: false },
                ri3y: { status: 'priced', effectiveHourlyUsd: 0.18, commitmentHourlyUsd: 0.18, monthlyUsd: 262.8, annualUsd: 3153.6, breakEvenUtilizationPct: 47.9, riTrapDetected: false },
              },
            },
            recurringMonthlyTco: 245.52,
            costBreakdown: {
              compute: 188.0,
              computeMeterName: 'ahbHourly',
              osDisk: 39.42,
              profileStorage: 18.1,
              profileStorageFloor: 18.1,
              backup: 0.0,
              licensingDelta: 0.0,
              externalUserAccess: 0.0,
              dualRunOneTime: 0.0,
              physicalPcBaseline: 0.0,
            },
            costPerGoodUserHour: 0.0341,
          },
        ],
        recommendation: {
          primaryCandidateId: 'avd-pooled:Standard_D4ads_v5',
          primaryStatus: 'priced',
          rationale: 'Lowest recurring TCO across evaluated feasible targets.',
          runnerUpCandidateIds: [],
          runnerUpSimplicityCallouts: [],
        },
        handoff: {
          type: 'deploy-config-seed',
          seedRef: 'ab12cd34:avd-pooled:Standard_D4ads_v5',
          target: 'avd-pooled',
          cloudEnvironment: 'commercial',
          region: 'eastus2',
          vmSku: 'Standard_D4ads_v5',
          hostCount: 2,
          maxSessionLimit: 12,
          osDiskType: 'managed',
          osDiskSku: 'P10_LRS',
          deployer: 'FederalAVD',
        },
      },
    ],
    estateSummary: {
      pricedCompleteTotalUsd: 245.52,
      partialSubtotalUsd: 245.52,
      unpricedCohortCount: 0,
      forStandingLandingZoneMonthlyUsd: 0.0,
      hasQuoteRequiredTargets: false,
      hasUnknownMeters: false,
      dualRunPeakMonthUsd: 0.0,
      writtenCostEstimateCeiling744Ref: 'step2:written-cost-estimate/v2',
    },
  };
  const merged = { ...base, ...overrides };
  merged.planFingerprint = D.computePlanFingerprint(merged);
  return merged;
}

test('Wave 2 WebCrypto verifyRawLfJson / verifyRetailPricesSlice / verifyCatalogRegionSlice and pure-JS fallback', async () => {
  // 1. Valid raw-LF retail prices and all 8 catalog region slices pass pre-parse SHA-256 verification.
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  assert.equal(verifiedPrices.schema, 'federalavd-retail-prices/v1');
  assert.equal(verifiedPrices.pricedAtUtc, retailSnapshot.pricedAtUtc);

  for (const regionKey of Object.keys(catalogPin.SLICE_SHAS)) {
    const slice = await D.verifyCatalogRegionSlice(regionKey, catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
    assert.equal(slice.schema, 'avd-pricing-catalog-slice/v1');
    assert.equal(slice.regionKey, regionKey);
  }

  // 2. Tampered byte fails pre-parse with CatalogIntegrityError WITHOUT invoking JSON.parse().
  const origParse = JSON.parse;
  let parseInvoked = false;
  JSON.parse = (...args) => {
    parseInvoked = true;
    return origParse(...args);
  };
  try {
    const tamperedNotEvenJson = `{!${catalogSlices.retailPrices.slice(2)}`;
    await assert.rejects(
      () => D.verifyRawLfJson(tamperedNotEvenJson, catalogPin.RETAIL_PRICES_SHA256, {
        expectedBytes: catalogPin.RETAIL_PRICES_BYTES,
      }),
      (err) => err instanceof D.CatalogIntegrityError && /SHA-256 mismatch/.test(err.message)
    );
    assert.equal(parseInvoked, false, 'JSON.parse must NOT run when SHA-256 verification fails');

    // Same-length 1-byte tamper in slice payload must also reject pre-parse.
    const sameLenTamper = catalogSlices.retailPrices.replace('retail-prices', 'retail-priceX');
    await assert.rejects(
      () => D.verifyRetailPricesSlice({ ...catalogSlices, retailPrices: sameLenTamper }, catalogPin),
      D.CatalogIntegrityError
    );
    assert.equal(parseInvoked, false, 'JSON.parse must NOT run on 1-byte tampered slice');
  } finally {
    JSON.parse = origParse;
  }

  // 3. CRLF and UTF-8 BOM rejected before JSON.parse().
  const crlfStr = catalogSlices.retailPrices.replace(/\n/g, '\r\n');
  await assert.rejects(
    () => D.verifyRawLfJson(crlfStr, catalogPin.RETAIL_PRICES_SHA256),
    (err) => err instanceof D.CatalogIntegrityError && /CR bytes/.test(err.message)
  );
  await assert.rejects(
    () => D.verifyRawLfJson(`\ufeff${catalogSlices.retailPrices}`, catalogPin.RETAIL_PRICES_SHA256),
    (err) => err instanceof D.CatalogIntegrityError && /BOM/.test(err.message)
  );
  const bomBytes = Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), Buffer.from(catalogSlices.retailPrices, 'utf8')]);
  await assert.rejects(
    () => D.verifyRawLfJson(new Uint8Array(bomBytes), catalogPin.RETAIL_PRICES_SHA256),
    (err) => err instanceof D.CatalogIntegrityError && /BOM/.test(err.message)
  );

  // 4. crypto.subtle absent -> pure-JS SHA-256 fallback verifies valid payloads and rejects tampered ones.
  const cryptoDesc = Object.getOwnPropertyDescriptor(globalThis, 'crypto');
  Object.defineProperty(globalThis, 'crypto', { value: {}, configurable: true, writable: true });
  try {
    const fallbackPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
    assert.equal(fallbackPrices.schema, 'federalavd-retail-prices/v1');
    const badSlice = catalogSlices.retailPrices.replace('retail-prices', 'retail-priceX');
    await assert.rejects(
      () => D.verifyRetailPricesSlice({ ...catalogSlices, retailPrices: badSlice }, catalogPin),
      D.CatalogIntegrityError
    );
  } finally {
    if (cryptoDesc) Object.defineProperty(globalThis, 'crypto', cryptoDesc);
  }
});

test('Wave 2 freshness clock boundaries: ageDays < 0 throws StaleCatalogError, == 30 passes, > 30 (31d) fails closed to unknown', async () => {
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });

  // ageDays < 0 (-1d future clock skew) -> throws StaleCatalogError.
  assert.throws(
    () => D.checkCatalogFreshness('2026-12-28T00:00:00Z', 30, '2026-12-27T00:00:00Z'),
    D.StaleCatalogError
  );
  assert.throws(
    () => D.estimateCost(BASE_CFG, verifiedPrices, { now: '2026-12-23T00:00:00Z', informedConsentChecked: true }),
    D.StaleCatalogError
  );

  // ageDays == 30 -> passes with stalePriceSnapshot: false and pricingStatus: 'priced'.
  const exact30 = D.checkCatalogFreshness('2026-12-28T00:00:00Z', 30, '2027-01-27T00:00:00Z');
  assert.equal(exact30.ageDays, 30);
  assert.equal(exact30.stalePriceSnapshot, false);
  assert.equal(exact30.pricingStatus, 'priced');

  const est30 = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'poc',
      deployFSLogixStorage: false,
      enableMonitoring: false,
      usageAssumptions: { privateEndpointDataProcessedGb: 0, natGatewayDataProcessedGb: 0, networkInterAzEgressGb: 0 },
    },
    verifiedPrices,
    { now: '2027-01-23T04:00:00Z', informedConsentChecked: true }
  );
  assert.equal(est30.stalePriceSnapshot, false);
  assert.equal(est30.pricingStatus, 'priced');
  assert.equal(est30.canProceed, true);

  // ageDays == 31 (> 30) -> sets stalePriceSnapshot: true and pricingStatus: 'unknown', blocks canProceed.
  const stale31 = D.checkCatalogFreshness('2026-12-28T00:00:00Z', 30, '2027-01-28T00:00:00Z');
  assert.equal(stale31.ageDays, 31);
  assert.equal(stale31.stalePriceSnapshot, true);
  assert.equal(stale31.pricingStatus, 'unknown');
  assert.deepEqual(stale31.warnings, ['stale_price_snapshot']);

  const est31 = D.estimateCost(
    {
      ...BASE_CFG,
      path: 'poc',
      deployFSLogixStorage: false,
      enableMonitoring: false,
      usageAssumptions: { privateEndpointDataProcessedGb: 0, natGatewayDataProcessedGb: 0, networkInterAzEgressGb: 0 },
    },
    verifiedPrices,
    { now: '2027-01-24T04:00:00Z', informedConsentChecked: true }
  );
  assert.equal(est31.stalePriceSnapshot, true);
  assert.equal(est31.pricingStatus, 'unknown');
  assert.equal(est31.pricedMonthlyUsd, 0);
  assert.equal(est31.canProceed, false);
  assert.ok(est31.lines.length > 0);
  for (const line of est31.lines) {
    assert.equal(line.status, 'unknown', `stale line ${line.key} must be unknown`);
    assert.equal(line.unitPrice, null, `stale line ${line.key} unitPrice must be null`);
    assert.equal(line.monthlyUsd, null, `stale line ${line.key} monthlyUsd must be null`);
  }
  assert.ok(est31.warnings.some((w) => w.includes('stale_price_snapshot')));
});

test('Wave 2 parseWorkloadPlan security boundaries, forged ceiling guard, egress, Markdown/CSV, and schema validation', async () => {
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const eastus2Slice = await D.verifyCatalogRegionSlice('commercial:eastus2', catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const validPlan = makeValidWorkloadPlanFixture();
  const validRaw = JSON.stringify(validPlan);

  // 1. Pre-parse bounds: oversized, deep (> 12), BOM, smuggling control/bidi, duplicate keys, NFC-colliding keys.
  assert.throws(
    () => D.parseWorkloadPlan('x'.repeat(524289), { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /524288/.test(e.message)
  );
  let deep = '1';
  for (let i = 0; i < 13; i++) deep = `{"a":${deep}}`;
  assert.throws(
    () => D.parseWorkloadPlan(deep, { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /depth/.test(e.message)
  );
  assert.throws(
    () => D.parseWorkloadPlan(`\ufeff${validRaw}`, { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /BOM/.test(e.message)
  );
  assert.throws(
    () => D.parseWorkloadPlan(Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), Buffer.from(validRaw, 'utf8')]), { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /BOM/.test(e.message)
  );
  for (const smuggle of ['\u202e', '\u200b', '\u009f', '\u00ad', '\u034f', '\u061c', '\u2060', '\u2064', '\ufff9', '\ufffb', '\u{E0001}']) {
    assert.throws(
      () => D.parseWorkloadPlan(validRaw.replace('Lowest recurring', `Lowest ${smuggle}recurring`), { retailPrices: verifiedPrices }),
      (e) => e instanceof D.BoundedJsonError && /Unicode/.test(e.message)
    );
  }
  assert.throws(
    () => D.parseWorkloadPlan('{"schema":"avd-workload-plan/v1","schema":"avd-workload-plan/v1"}', { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /duplicate/i.test(e.message)
  );
  assert.throws(
    () => D.parseWorkloadPlan('{"caf\u00e9":1,"cafe\u0301":2}', { retailPrices: verifiedPrices }),
    (e) => e instanceof D.BoundedJsonError && /NFC/.test(e.message)
  );
  assert.throws(
    () => D.jcsDumps({ 'caf\u00e9': 1, 'cafe\u0301': 2 }),
    (e) => e instanceof D.BoundedJsonError && /NFC/.test(e.message)
  );

  // 2. Prototype-pollution & PowerShell-reserved keys: __proto__, constructor, prototype, /^PS/, and 5 exact ps* hidden names;
  //    harmless lowercase ps* allowed by parseJsonSafe (and caught by additionalProperties: false in schema).
  for (const badKey of ['__proto__', 'constructor', 'prototype', 'PSDrive', 'PSScriptRoot', 'psobject', 'psbase', 'psadapted', 'psextended', 'pstypenames']) {
    assert.throws(
      () => D.parseWorkloadPlan(`{"${badKey}":1}`, { retailPrices: verifiedPrices }),
      (e) => e instanceof D.BoundedJsonError && /disallowed JSON key/.test(e.message),
      badKey
    );
  }
  assert.deepEqual(D.parseJsonSafe('{"psCustomMetric":42}'), { psCustomMetric: 42 });
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify({ ...validPlan, psCustomMetric: 42 }), { retailPrices: verifiedPrices }),
    (e) => e instanceof D.WorkloadPlanError && /additionalProperty/.test(e.message)
  );

  // 3. additionalProperties: false at nested nodes & zero filesystem reads.
  const deployCoreSrc = readFileSync(join(root, 'site/deploy/deploy-core.js'), 'utf8');
  assert.equal(/\bnode:fs\b|require\(['"]fs['"]\)/.test(deployCoreSrc), false, 'deploy-core.js must perform zero FS reads');
  const withPathRationale = makeValidWorkloadPlanFixture();
  withPathRationale.cohorts[0].recommendation.rationale = '/etc/passwd C:\\Windows\\System32\\drivers\\etc\\hosts';
  withPathRationale.planFingerprint = D.computePlanFingerprint(withPathRationale);
  const parsedPathSafe = D.parseWorkloadPlan(JSON.stringify(withPathRationale), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' });
  assert.equal(parsedPathSafe.cohorts[0].recommendation.rationale, '/etc/passwd C:\\Windows\\System32\\drivers\\etc\\hosts');

  // 4. Tampered planFingerprint & forged lower ceiling rejections.
  const badFpPlan = { ...validPlan, planFingerprint: `sha256:${'f'.repeat(64)}` };
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(badFpPlan), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /planFingerprint mismatch/.test(e.message)
  );

  // Forged lower hourly rate
  const forgedRate = makeValidWorkloadPlanFixture();
  forgedRate.cohorts[0].candidates[0].costModels.models.payg.effectiveHourlyUsd = 0.05;
  forgedRate.planFingerprint = D.computePlanFingerprint(forgedRate);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(forgedRate), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /Forged lower hourly rate/.test(e.message)
  );

  // Forged lower compute ceiling
  const forgedCompute = makeValidWorkloadPlanFixture();
  forgedCompute.cohorts[0].candidates[0].costModels.models.payg.monthlyUsd = 10.0;
  forgedCompute.planFingerprint = D.computePlanFingerprint(forgedCompute);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(forgedCompute), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /Forged lower compute ceiling/.test(e.message)
  );

  // Forged lower asserted Step 2 ceiling
  const accepted = D.parseWorkloadPlan(validRaw, { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' });
  const meta = D.getWorkloadPlanMeta(accepted);
  assert.ok(meta.recomputedCeilingUsd > 100);
  assert.throws(
    () => D.parseWorkloadPlan(validRaw, { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, {
      now: '2026-12-28T12:00:00Z',
      assertedCeilingUsd: meta.recomputedCeilingUsd - 1.0,
    }),
    (e) => e instanceof D.WorkloadPlanError && /lower Step 2 ceiling/.test(e.message)
  );

  // 5. horizonDays / horizonHours / 744 * hosts / unknown-ceiling blocking preserved on mapped seedConfig.
  const seedCfg = meta.recomputedEstimates[0].seedConfig;
  const est744 = D.estimateCost(seedCfg, verifiedPrices, { now: '2026-12-28T12:00:00Z', informedConsentChecked: true });
  assert.equal(est744.writtenCostEstimate.horizonDays, 31);
  const vm744Line = est744.lines.find((l) => l.key === 'vm:Standard_D4ads_v5');
  assert.equal(vm744Line.monthlyUsd, D.roundUsd(vm744Line.unitPrice * 2 * 744));
  const est2h = D.estimateCost({ ...seedCfg, horizonHours: 2 }, verifiedPrices, { now: '2026-12-28T12:00:00Z', informedConsentChecked: true });
  assert.equal(est2h.writtenCostEstimate.horizonHours, 2);
  assert.ok(est2h.totalCeilingUsd < est744.totalCeilingUsd);
  const estBlockedUnknown = D.estimateCost({ ...seedCfg, storageBackend: 'anf' }, verifiedPrices, { now: '2026-12-28T12:00:00Z', informedConsentChecked: true });
  assert.equal(estBlockedUnknown.canProceed, false);
  assert.ok(estBlockedUnknown.unresolvedUnknowns.includes('anf:capacityPoolTiB'));

  // 6. exportMode: "local-attach" rejected in public-redacted / buildIssueUrl() / exportWorkloadPlanPublic(),
  //    and customOverridesApplied: true / exportable: false exact-dollar stripping.
  const localPlan = makeValidWorkloadPlanFixture({ exportMode: 'local-attach' });
  assert.throws(() => D.exportWorkloadPlanPublic(localPlan), D.OverrideEgressError);
  assert.throws(() => D.buildWorkloadPlanMarkdown(localPlan), D.OverrideEgressError);
  assert.throws(() => D.buildWorkloadPlanCsv(localPlan), D.OverrideEgressError);
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', localPlan, {}, { previewConfirmed: true }),
    /local-attach/
  );

  const unstrippedOverride = makeValidWorkloadPlanFixture({
    customOverridesApplied: true,
    exportable: false,
    pricingBasis: 'local-override',
  });
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(unstrippedOverride), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    D.OverrideEgressError
  );
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', unstrippedOverride, {}, { previewConfirmed: true }),
    D.OverrideEgressError
  );
  const localAttachOverride = makeValidWorkloadPlanFixture({
    exportMode: 'local-attach',
    customOverridesApplied: true,
    exportable: false,
    pricingBasis: 'local-override',
  });
  const parsedLocalOv = D.parseWorkloadPlan(JSON.stringify(localAttachOverride), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' });
  assert.equal(parsedLocalOv.exportable, false);
  const strippedOverride = D.stripOverrideDollars(unstrippedOverride);
  assert.equal(strippedOverride.exportable, false);
  assert.equal(D.hasExactOverrideDollars(strippedOverride), false);
  const pubExported = D.exportWorkloadPlanPublic(strippedOverride);
  assert.equal(pubExported.exportMode, 'public-redacted');
  assert.equal(pubExported.exportable, false);

  // 7. Raw-HTML-free Markdown (https: only, zero images, \ < > & [ ] escaped) and CSV formula neutralization.
  const hostilePlan = makeValidWorkloadPlanFixture();
  hostilePlan.cohorts[0].cohortId = 'ab12cd34';
  const hostileCandId = '=cmd|"/C calc"!A0 <script>alert(1)</script> &[x]\\y';
  hostilePlan.cohorts[0].candidates[0].candidateId = hostileCandId;
  hostilePlan.cohorts[0].recommendation.primaryCandidateId = hostileCandId;
  hostilePlan.planFingerprint = D.computePlanFingerprint(hostilePlan);
  const md = D.buildWorkloadPlanMarkdown(hostilePlan);
  assert.equal(/!\[[^\]]*\]\(/.test(md), false, 'Markdown must contain zero images');
  assert.equal(/<script/i.test(md), false, 'Markdown must escape < > tags');
  assert.ok(md.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
  assert.ok(md.includes('&amp;\\[x\\]\\\\y'));
  assert.ok(md.includes('(https://learn.microsoft.com/'));

  const csv = D.buildWorkloadPlanCsv(hostilePlan);
  assert.ok(csv.includes(`"'=cmd|""/C calc""!A0 <script>alert(1)</script> &[x]\\y"`));
  for (const formulaCell of ['=1+1', '+2+3', '-4', '@SUM(A1)', '\t=1', ' =cmd']) {
    assert.ok(D.neutralizeCsvCell(formulaCell).startsWith(`"'`), `expected formula prefix for ${JSON.stringify(formulaCell)}`);
  }

  // 8. Validate generated plans against site/deploy/workload-plan.schema.json via both JS and Python Draft202012Validator.
  for (const planObj of [validPlan, strippedOverride]) {
    assert.equal(D.validateWorkloadPlanSchema(planObj), true);
  }
  const pySchemaOut = runPython(
    [
      '-c',
      'import json, sys, jsonschema; s=json.load(open(sys.argv[1], encoding="utf-8")); v=jsonschema.Draft202012Validator(s); [v.validate(p) for p in json.loads(sys.stdin.read())]; print("OK")',
      join(root, 'site/deploy/workload-plan.schema.json'),
    ],
    {
      input: JSON.stringify([validPlan, strippedOverride, pubExported]),
    }
  ).trim();
  assert.equal(pySchemaOut, 'OK');
});

test('Wave 2 Python sizing_cost_engine <-> JS deploy-core.js parity (rounding, JCS, fingerprint, schema, and <= $0.01 TCO)', async () => {
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const pyScript = `
import json, sys
sys.path.insert(0, '.')
from scripts.sizing_cost_engine import (
    verify_and_load_catalog, build_workload_plan, compute_plan_fingerprint,
    jcs_dumps, round_usd, round_unit_hour
)
cat = verify_and_load_catalog('data/pricing/retail-catalog.snapshot.json', 'data/pricing/retail-catalog.lock.json', now_utc='2026-12-28T12:00:00Z')
salt = b'0123456789abcdef'
cases = [
    {
        'id': 'commercial-suppressed',
        'intake': {
            'cloudEnvironment': 'commercial',
            'region': 'eastus2',
            'inputConfidence': 'observed',
            'designPhilosophy': {'forStandingPreset': 'none', 'ahubEligibleAttested': False},
            'cohorts': [
                {'rawId': 'kw-1', 'personaId': 'knowledge-worker', 'userCount': 40, 'peakConcurrentUsers': 32, 'cpuP95PerUser': 0.25, 'memP99PerUser': 2.0, 'profileP95GiB': 15.0, 'steadyIopsP95': 4.0, 'stormIopsP95': 50.0},
                {'rawId': 'kw-2', 'personaId': 'heavy', 'userCount': 25, 'peakConcurrentUsers': 20, 'cpuP95PerUser': 0.5, 'memP99PerUser': 4.0, 'profileP95GiB': 20.0, 'steadyIopsP95': 5.0, 'stormIopsP95': 60.0},
                {'rawId': 'tiny-1', 'personaId': 'task-worker', 'userCount': 6},
            ],
        },
        'overrides': None,
        'export_mode': 'public-redacted',
    },
    {
        'id': 'commercial-complementary-suppressed',
        'intake': {
            'cloudEnvironment': 'commercial',
            'region': 'eastus2',
            'inputConfidence': 'observed',
            'designPhilosophy': {'forStandingPreset': 'none', 'ahubEligibleAttested': False},
            'cohorts': [
                {'rawId': 'kw-only', 'personaId': 'knowledge-worker', 'userCount': 40, 'peakConcurrentUsers': 32, 'cpuP95PerUser': 0.25, 'memP99PerUser': 2.0},
                {'rawId': 'tiny-only', 'personaId': 'task-worker', 'userCount': 6},
            ],
        },
        'overrides': None,
        'export_mode': 'public-redacted',
    },
    {
        'id': 'usgov-gcch',
        'intake': {
            'cloudEnvironment': 'gcch',
            'region': 'usgovvirginia',
            'inputConfidence': 'observed',
            'designPhilosophy': {'forStandingPreset': 'nz_clean', 'ahubEligibleAttested': False},
            'cohorts': [
                {'rawId': 'gov-dev', 'personaId': 'developer', 'userCount': 25, 'peakConcurrentUsers': 20, 'cpuP95PerUser': 0.5, 'memP99PerUser': 3.0, 'needsLocalAdmin': True, 'profileP95GiB': 20.0, 'steadyIopsP95': 6.0, 'stormIopsP95': 80.0},
            ],
        },
        'overrides': None,
        'export_mode': 'public-redacted',
    },
    {
        'id': 'override-public-stripped',
        'intake': {
            'cloudEnvironment': 'commercial',
            'region': 'centralus',
            'inputConfidence': 'prior',
            'cohorts': [
                {'rawId': 'ov-kw', 'personaId': 'knowledge-worker', 'userCount': 30, 'peakConcurrentUsers': 24, 'cpuP95PerUser': 0.25, 'memP99PerUser': 2.0},
            ],
        },
        'overrides': {'schema': 'avd-pricing-overrides/v1', 'exportable': False},
        'export_mode': 'public-redacted',
    },
    {
        'id': 'override-local-attach',
        'intake': {
            'cloudEnvironment': 'commercial',
            'region': 'eastus',
            'inputConfidence': 'prior',
            'cohorts': [
                {'rawId': 'ov-loc', 'personaId': 'knowledge-worker', 'userCount': 30, 'peakConcurrentUsers': 24, 'cpuP95PerUser': 0.25, 'memP99PerUser': 2.0},
            ],
        },
        'overrides': {'schema': 'avd-pricing-overrides/v1', 'exportable': False},
        'export_mode': 'local-attach',
    },
]
out = {
    'roundUsd': [round_usd(v) for v in ('1.005', '2.005', '-1.005', '12.345')],
    'roundUnitHour': [round_unit_hour(v) for v in ('0.01235', '-0.01235', '0.12344')],
    'jcsSample': jcs_dumps({'z': 1, 'a': 'cafe\\u0301', '\\ue000': -0.0, '\\U00010000': 1e-7}).decode('utf-8'),
    'plans': [
        {
            'id': c['id'],
            'plan': build_workload_plan(c['intake'], cat, overrides=c['overrides'], salt_bytes=salt, export_mode=c['export_mode']),
        }
        for c in cases
    ],
}
print(json.dumps(out))
`;
  const pyRes = JSON.parse(runPython(['-c', pyScript], { cwd: root }));

  // 1. Scalar & JCS parity
  assert.deepEqual(
    ['1.005', '2.005', '-1.005', '12.345'].map((v) => D.roundUsd(v)),
    pyRes.roundUsd
  );
  assert.deepEqual(
    ['0.01235', '-0.01235', '0.12344'].map((v) => D.roundUnitHour(v)),
    pyRes.roundUnitHour
  );
  assert.equal(
    D.jcsDumps({ z: 1, a: 'cafe\u0301', '\ue000': -0.0, '\u{10000}': 1e-7 }),
    pyRes.jcsSample
  );

  // 2. Plan fingerprint, Draft 2020-12 schema, parseWorkloadPlan acceptance, and <= $0.01 TCO parity across all 4 cases
  const schemaCheck = runPython(
    [
      '-c',
      'import json, sys, jsonschema; s=json.load(open(sys.argv[1], encoding="utf-8")); v=jsonschema.Draft202012Validator(s); [v.validate(x["plan"]) for x in json.loads(sys.stdin.read())]; print("VALID")',
      join(root, 'site/deploy/workload-plan.schema.json'),
    ],
    { input: JSON.stringify(pyRes.plans) }
  ).trim();
  assert.equal(schemaCheck, 'VALID');

  for (const { id, plan } of pyRes.plans) {
    assert.equal(D.computePlanFingerprint(plan), plan.planFingerprint, `fingerprint parity failed for ${id}`);
    const cloudKey = D.resolvePlanCloudKey(plan);
    const regionSlice = await D.verifyCatalogRegionSlice(`${cloudKey}:${plan.region}`, catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
    const parsed = D.parseWorkloadPlan(JSON.stringify(plan), { retailPrices: verifiedPrices, regionSlice }, { now: '2026-12-28T12:00:00Z' });
    assert.equal(parsed.planFingerprint, plan.planFingerprint, id);

    if (id === 'commercial-suppressed') {
      assert.equal(parsed.hasSuppressedSmallCohorts, true);
      assert.equal(parsed.cohorts.length, 2);
    }
    if (id === 'commercial-complementary-suppressed') {
      assert.equal(parsed.hasSuppressedSmallCohorts, true);
      assert.equal(parsed.cohorts.length, 0);
    }
    if (id === 'override-public-stripped') {
      assert.equal(parsed.exportable, false);
      assert.equal(D.hasExactOverrideDollars(parsed), false);
    }

    // Verify per-candidate PAYG compute TCO against catalog rates within <= $0.01
    for (const c of parsed.cohorts) {
      for (const cand of c.candidates) {
        if (cand.costModels && cand.costModels.models.payg.status === 'priced' && cand.sizing && cand.autoscaleSchedule) {
          const vmSpec = regionSlice.regionData.vms[cand.sizing.sku];
          if (vmSpec) {
            const rateKey = cand.costModels.computeMeterName === 'ahbHourly' ? 'ahbHourly' : 'windowsPaygHourly';
            const expectedPaygUsd = D.roundUsd(vmSpec[rateKey].value * cand.autoscaleSchedule.activeHostHours);
            assert.ok(
              Math.abs(cand.costModels.models.payg.monthlyUsd - expectedPaygUsd) <= 0.01,
              `${id}/${cand.candidateId}: PAYG ${cand.costModels.models.payg.monthlyUsd} vs ${expectedPaygUsd}`
            );
          }
        }
      }
    }
  }
});

test('Wave 2 regressions: forged unavailable-SKU priced meter rejection & repeated parseJsonSafe smuggling rejection', async () => {
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const eastus2Slice = await D.verifyCatalogRegionSlice('commercial:eastus2', catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  assert.equal(eastus2Slice.regionData.vms.Standard_D16ads_v5.windowsPaygHourly.status, 'unavailable');

  // 1a. Forged $0.0001/hr 'priced' candidate for Standard_D16ads_v5 in commercial:eastus2 must reject with WorkloadPlanError.
  const forgedD16Plan = makeValidWorkloadPlanFixture();
  forgedD16Plan.cohorts[0].candidates[0] = {
    candidateId: 'avd-pooled:Standard_D16ads_v5',
    target: 'avd-pooled',
    status: 'priced',
    isParetoOptimal: true,
    opsOverheadTier: 'azure-iaas-managed',
    sizing: {
      valid: true,
      sku: 'Standard_D16ads_v5',
      vcpu: 16,
      memoryGiB: 64,
      hosts: 2,
      densityBasis: 'prior',
    },
    autoscaleSchedule: {
      totalHostHours: 1460,
      activeHostHours: 500,
      deallocatedHostHours: 960,
      autoscaleDutyCyclePct: 34.25,
      activeHoursPerUserMonth: 180,
      offHoursMonth: 202,
      businessDays: 22,
      scheduleSource: 'default',
      minActiveHosts: 1,
      minActiveHostsOffhours: 0,
    },
    costModels: {
      computeMeterName: 'windowsPaygHourly',
      ahubEligibleAttested: false,
      autoscaleDutyCyclePct: 34.25,
      models: {
        payg: { status: 'priced', effectiveHourlyUsd: 0.0001, commitmentHourlyUsd: 0.0001, monthlyUsd: 0.05, annualUsd: 0.6, breakEvenUtilizationPct: 100.0, riTrapDetected: false },
        sp1y: { status: 'unavailable', reason: 'not-pinned-in-offline-seed' },
        sp3y: { status: 'unavailable', reason: 'not-pinned-in-offline-seed' },
        ri1y: { status: 'unavailable', reason: 'reservation-1y-not-published' },
        ri3y: { status: 'unavailable', reason: 'reservation-3y-not-published' },
      },
    },
    recurringMonthlyTco: 0.05,
    costBreakdown: {
      compute: 0.05,
      computeMeterName: 'windowsPaygHourly',
      osDisk: 0.0,
      profileStorage: 0.0,
      profileStorageFloor: 0.0,
      backup: 0.0,
      licensingDelta: 0.0,
      externalUserAccess: 0.0,
      dualRunOneTime: 0.0,
      physicalPcBaseline: 0.0,
    },
  };
  forgedD16Plan.cohorts[0].recommendation.primaryCandidateId = 'avd-pooled:Standard_D16ads_v5';
  forgedD16Plan.cohorts[0].handoff.vmSku = 'Standard_D16ads_v5';
  forgedD16Plan.estateSummary.pricedCompleteTotalUsd = 0.05;
  forgedD16Plan.estateSummary.partialSubtotalUsd = 0.05;
  forgedD16Plan.planFingerprint = D.computePlanFingerprint(forgedD16Plan);

  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(forgedD16Plan), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (err) => err instanceof D.WorkloadPlanError && /Forged priced meter.*Standard_D16ads_v5/.test(err.message)
  );

  // 1b. Legitimate 'partial-quote-required' candidate for Standard_D16ads_v5 passes.
  const validQuoteD16Plan = makeValidWorkloadPlanFixture({ pricingBasis: 'mixed-with-quote-required' });
  validQuoteD16Plan.cohorts[0].candidates[0] = {
    candidateId: 'avd-pooled:Standard_D16ads_v5',
    target: 'avd-pooled',
    status: 'partial-quote-required',
    statusReason: 'not-pinned-in-offline-seed',
    isParetoOptimal: false,
    opsOverheadTier: 'azure-iaas-managed',
    sizing: {
      valid: true,
      sku: 'Standard_D16ads_v5',
      vcpu: 16,
      memoryGiB: 64,
      hosts: 2,
      densityBasis: 'prior',
    },
    costModels: {
      computeMeterName: 'windowsPaygHourly',
      ahubEligibleAttested: false,
      autoscaleDutyCyclePct: 34.25,
      models: {
        payg: { status: 'unavailable', reason: 'not-pinned-in-offline-seed' },
        sp1y: { status: 'unavailable', reason: 'not-pinned-in-offline-seed' },
        sp3y: { status: 'unavailable', reason: 'not-pinned-in-offline-seed' },
        ri1y: { status: 'unavailable', reason: 'reservation-1y-not-published' },
        ri3y: { status: 'unavailable', reason: 'reservation-3y-not-published' },
      },
    },
    recurringMonthlyTco: null,
    costBreakdown: {
      compute: null,
      computeMeterName: 'windowsPaygHourly',
      osDisk: 39.42,
      profileStorage: 18.1,
      profileStorageFloor: 18.1,
      backup: 0.0,
      licensingDelta: 0.0,
      externalUserAccess: 0.0,
      dualRunOneTime: 0.0,
      physicalPcBaseline: 0.0,
    },
  };
  validQuoteD16Plan.cohorts[0].recommendation = {
    primaryCandidateId: null,
    primaryStatus: 'quote-required-only',
    rationale: 'Standard_D16ads_v5 rate is unavailable in offline seed; quote required.',
    runnerUpCandidateIds: [],
    runnerUpSimplicityCallouts: [],
  };
  validQuoteD16Plan.cohorts[0].handoff = {
    type: 'retain-local',
    recordRef: 'ab12cd34',
    reason: 'quote-required-only',
  };
  validQuoteD16Plan.estateSummary = {
    pricedCompleteTotalUsd: null,
    partialSubtotalUsd: 0.0,
    unpricedCohortCount: 1,
    forStandingLandingZoneMonthlyUsd: 0.0,
    hasQuoteRequiredTargets: true,
    hasUnknownMeters: false,
    dualRunPeakMonthUsd: 0.0,
    writtenCostEstimateCeiling744Ref: 'step2:written-cost-estimate/v2',
  };
  validQuoteD16Plan.planFingerprint = D.computePlanFingerprint(validQuoteD16Plan);

  const parsedQuote = D.parseWorkloadPlan(
    JSON.stringify(validQuoteD16Plan),
    { retailPrices: verifiedPrices, regionSlice: eastus2Slice },
    { now: '2026-12-28T12:00:00Z' }
  );
  assert.equal(parsedQuote.cohorts[0].candidates[0].status, 'partial-quote-required');

  // 2. Repeated parseJsonSafe(..., { rejectSmuggling: true }) calls consistently reject smuggling chars (no /g lastIndex drift).
  for (const ch of ['\u202e', '\u200b', '\u00ad', '\u034f', '\u061c', '\u2060', '\u2064', '\ufeff', '\ufff9', '\ufffb', '\u009f', '\u{E0001}']) {
    const payload = JSON.stringify({ note: `abc${ch}def` });
    assert.throws(() => D.parseJsonSafe(payload, { rejectSmuggling: true }), /Unicode/);
    assert.throws(() => D.parseJsonSafe(payload, { rejectSmuggling: true }), /Unicode/);
  }
});

test('PR #532 review regressions: serialized override guard, full dollar redaction, catalog digest, region slice, GCC topology, stale export, primary ID, and NVA fallback', async () => {
  const verifiedPrices = await D.verifyRetailPricesSlice(catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const eastus2Slice = await D.verifyCatalogRegionSlice('commercial:eastus2', catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const centralusSlice = await D.verifyCatalogRegionSlice('commercial:centralus', catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });
  const usgovVirginiaSlice = await D.verifyCatalogRegionSlice('usgov:usgovvirginia', catalogSlices, catalogPin, { now: '2026-12-28T12:00:00Z' });

  // 1. buildIssueUrl rejects serialized JSON strings and malformed prose signaling overrides + exact dollars.
  const unstrippedOv = makeValidWorkloadPlanFixture({
    customOverridesApplied: true,
    exportable: false,
    pricingBasis: 'local-override',
  });
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', JSON.stringify(unstrippedOv), {}, { previewConfirmed: true }),
    D.OverrideEgressError
  );
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', JSON.stringify({ ...unstrippedOv, exportMode: 'local-attach' }), {}, { previewConfirmed: true }),
    /local-attach/
  );
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', '{"customOverridesApplied":true,"recurringMonthlyTco":245.52', {}, { previewConfirmed: true }),
    D.OverrideEgressError
  );
  assert.throws(
    () => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', 'customOverridesApplied: true, total $245.52/mo', {}, { previewConfirmed: true }),
    D.OverrideEgressError
  );
  const strippedOv = D.stripOverrideDollars(unstrippedOv);
  const safeStrUrl = D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', JSON.stringify(strippedOv), {}, { previewConfirmed: true });
  assert.ok(safeStrUrl.url.startsWith('https://github.com/avd-ops/avd-ops/issues/new?'));
  const safeOvMd = D.buildWorkloadPlanMarkdown(strippedOv);
  const safeMdUrl = D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', safeOvMd, {}, { previewConfirmed: true });
  assert.ok(safeMdUrl.url.startsWith('https://github.com/avd-ops/avd-ops/issues/new?'));

  // 2. hasExactOverrideDollars / stripOverrideDollars cover every dollar-bearing field and remain schema-valid.
  const fullDollarOv = makeValidWorkloadPlanFixture({
    customOverridesApplied: true,
    exportable: false,
    pricingBasis: 'local-override',
  });
  fullDollarOv.cohorts[0].candidates[0].costPerModeledUserHour = 0.05;
  fullDollarOv.cohorts[0].candidates[0].sizing.storageTier = {
    tier: 'filesPremiumV1Lrs',
    feasible: true,
    status: 'priced',
    monthlyCostUsd: 18.1,
    floorDeltaUsd: 5.0,
  };
  fullDollarOv.cohorts[0].recommendation.runnerUpSimplicityCallouts = [{
    candidateId: 'win365-enterprise:4vcpu_16gb_128gb',
    target: 'win365-enterprise',
    opsOverheadTier: 'saas-managed',
    deltaMonthlyUsd: 22.0,
    pctDelta: 8.96,
    callout: 'Simpler saas-managed option within 8.96% (+$22.00/mo) of primary.',
  }];
  fullDollarOv.cohorts[0].recommendation.quoteRequiredAlternatives = [{
    candidateId: 'win365-flex-shared:4vcpu_16gb_128gb',
    target: 'win365-flex-shared',
    status: 'partial-quote-required',
    billingUnit: '$/user/mo',
    breakEvenPerUnitUsd: 49.1,
    guidance: 'Wins vs. primary if quoted <= $49.10/user/mo',
  }];
  fullDollarOv.planFingerprint = D.computePlanFingerprint(fullDollarOv);

  const singleFieldProbes = [
    { costPerGoodUserHour: 0.03 },
    { costPerModeledUserHour: 0.04 },
    { runnerUpSimplicityCallouts: [{ deltaMonthlyUsd: 12.0 }] },
    { runnerUpSimplicityCallouts: [{ callout: 'Costs +$12.00/mo more' }] },
    { quoteRequiredAlternatives: [{ breakEvenPerUnitUsd: 33.0 }] },
    { quoteRequiredAlternatives: [{ guidance: 'Wins if <= $33.00/user/mo' }] },
    { storageTier: { monthlyCostUsd: 18.1 } },
    { storageTier: { floorDeltaUsd: 4.5 } },
    { effectiveHourlyUsd: 0.25 },
    { commitmentHourlyUsd: 0.18 },
    { partialMinActiveCommitmentMonthlyUsd: 90.0 },
  ];
  for (const probe of singleFieldProbes) {
    assert.equal(D.hasExactOverrideDollars(probe), true, `expected dollar detection for ${JSON.stringify(probe)}`);
  }
  const fullStripped = D.stripOverrideDollars(fullDollarOv);
  assert.equal(D.hasExactOverrideDollars(fullStripped), false);
  assert.deepEqual(fullStripped.cohorts[0].recommendation.runnerUpSimplicityCallouts, []);
  assert.equal(Object.prototype.hasOwnProperty.call(fullStripped.cohorts[0].recommendation, 'quoteRequiredAlternatives'), false);
  assert.equal(D.validateWorkloadPlanSchema(fullStripped), true);
  const pySchemaCheck = runPython(
    [
      '-c',
      'import json, sys, jsonschema; s=json.load(open(sys.argv[1], encoding="utf-8")); jsonschema.Draft202012Validator(s).validate(json.loads(sys.stdin.read())); print("OK")',
      join(root, 'site/deploy/workload-plan.schema.json'),
    ],
    { input: JSON.stringify(fullStripped) }
  ).trim();
  assert.equal(pySchemaCheck, 'OK');

  // 3. pricingCatalogSha256 mismatch, missing region slice, and mismatched region slice fail closed.
  const wrongCatPlan = makeValidWorkloadPlanFixture({ pricingCatalogSha256: `sha256:${'a'.repeat(64)}` });
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(wrongCatPlan), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.CatalogIntegrityError && /pricingCatalogSha256 mismatch/.test(e.message)
  );
  const validPlan = makeValidWorkloadPlanFixture();
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(validPlan), { retailPrices: verifiedPrices }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.CatalogIntegrityError && /No verified region catalog slice/.test(e.message)
  );
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(validPlan), { retailPrices: verifiedPrices, regionSlice: centralusSlice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.CatalogIntegrityError && /Region slice mismatch/.test(e.message)
  );
  const westus2Plan = makeValidWorkloadPlanFixture({ region: 'westus2' });
  westus2Plan.cohorts[0].handoff.region = 'westus2';
  westus2Plan.planFingerprint = D.computePlanFingerprint(westus2Plan);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(westus2Plan), { retailPrices: verifiedPrices }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.CatalogIntegrityError && /commercial:westus2/.test(e.message)
  );

  // 4. Cross-region fallback removed AND regional slice rates + selected compute meter threaded into Step 2 estimateCost().
  const centralD4asV6Plan = makeValidWorkloadPlanFixture({ region: 'centralus' });
  const c0 = centralD4asV6Plan.cohorts[0];
  c0.candidates[0].candidateId = 'avd-pooled:Standard_D4as_v6';
  c0.candidates[0].sizing.sku = 'Standard_D4as_v6';
  c0.candidates[0].costModels.computeMeterName = 'windowsPaygHourly';
  c0.candidates[0].costModels.ahubEligibleAttested = false;
  c0.candidates[0].costModels.models.payg.effectiveHourlyUsd = 0.389;
  c0.candidates[0].costModels.models.payg.commitmentHourlyUsd = 0.389;
  c0.candidates[0].costModels.models.payg.monthlyUsd = 194.5;
  c0.candidates[0].costModels.models.payg.annualUsd = 2334.0;
  c0.candidates[0].recurringMonthlyTco = 252.02;
  c0.candidates[0].costBreakdown.compute = 194.5;
  c0.candidates[0].costBreakdown.computeMeterName = 'windowsPaygHourly';
  c0.recommendation.primaryCandidateId = 'avd-pooled:Standard_D4as_v6';
  c0.handoff.region = 'centralus';
  c0.handoff.vmSku = 'Standard_D4as_v6';
  centralD4asV6Plan.estateSummary.pricedCompleteTotalUsd = 252.02;
  centralD4asV6Plan.estateSummary.partialSubtotalUsd = 252.02;
  centralD4asV6Plan.planFingerprint = D.computePlanFingerprint(centralD4asV6Plan);
  // Confirm Standard_D4as_v6 is absent from generic retail-prices.snapshot.json in centralus.
  assert.equal(verifiedPrices.items.some((i) => i.region === 'centralus' && i.meterKey === 'vm:Standard_D4as_v6'), false);
  const parsedCentral = D.parseWorkloadPlan(JSON.stringify(centralD4asV6Plan), { retailPrices: verifiedPrices, regionSlice: centralusSlice }, { now: '2026-12-28T12:00:00Z' });
  const centralMeta = D.getWorkloadPlanMeta(parsedCentral);
  assert.equal(centralMeta.recomputedEstimates[0].computeMeterName, 'windowsPaygHourly');
  const centralVmLine = centralMeta.recomputedEstimates[0].estimate.lines.find((l) => l.key === 'vm:Standard_D4as_v6');
  assert.ok(centralVmLine && centralVmLine.status === 'priced' && centralVmLine.unitPrice === 0.389, `expected centralus Standard_D4as_v6 windowsPaygHourly 0.389, got ${JSON.stringify(centralVmLine)}`);

  // AHUB-attested variant uses the AHUB rate (0.205).
  const centralAhubPlan = JSON.parse(JSON.stringify(centralD4asV6Plan));
  centralAhubPlan.designPhilosophy.ahubEligibleAttested = true;
  centralAhubPlan.cohorts[0].candidates[0].costModels.computeMeterName = 'ahbHourly';
  centralAhubPlan.cohorts[0].candidates[0].costModels.ahubEligibleAttested = true;
  centralAhubPlan.cohorts[0].candidates[0].costBreakdown.computeMeterName = 'ahbHourly';
  centralAhubPlan.planFingerprint = D.computePlanFingerprint(centralAhubPlan);
  const parsedCentralAhub = D.parseWorkloadPlan(JSON.stringify(centralAhubPlan), { retailPrices: verifiedPrices, regionSlice: centralusSlice }, { now: '2026-12-28T12:00:00Z' });
  const centralAhubVmLine = D.getWorkloadPlanMeta(parsedCentralAhub).recomputedEstimates[0].estimate.lines.find((l) => l.key === 'vm:Standard_D4as_v6');
  assert.ok(centralAhubVmLine && centralAhubVmLine.status === 'priced' && centralAhubVmLine.unitPrice === 0.205, `expected centralus Standard_D4as_v6 ahbHourly 0.205, got ${JSON.stringify(centralAhubVmLine)}`);

  // 4b. Dollar-bearing prose anywhere (e.g. recommendation.rationale) rejected & scrubbed identically in JS and Python,
  //     and generated catalog-meta.js contains zero external prices.azure.com URLs.
  const metaSrc = readFileSync(join(root, 'site/deploy/catalog-slices/catalog-meta.js'), 'utf8');
  assert.equal(/prices\.azure\.com/i.test(metaSrc), false, 'catalog-meta.js must not embed prices.azure.com URL');
  const rationaleDollarPlan = makeValidWorkloadPlanFixture({
    customOverridesApplied: true,
    exportable: false,
    pricingBasis: 'local-override',
  });
  rationaleDollarPlan.cohorts[0].recommendation.rationale = 'Saves $123.45/mo under negotiated EA rate.';
  rationaleDollarPlan.planFingerprint = D.computePlanFingerprint(rationaleDollarPlan);
  assert.equal(D.hasExactOverrideDollars({ rationale: 'Saves $123.45/mo under EA' }), true);
  assert.throws(() => D.enforceExportPolicy(rationaleDollarPlan, 'public-redacted'), D.OverrideEgressError);
  const jsScrubbed = D.stripOverrideDollars(rationaleDollarPlan);
  assert.equal(D.hasExactOverrideDollars(jsScrubbed), false);
  assert.equal(/\$123/.test(jsScrubbed.cohorts[0].recommendation.rationale), false);
  const pyScrubbedRaw = runPython(
    [
      '-c',
      'import json, sys; sys.path.insert(0, "."); from scripts.sizing_cost_engine.canonical import strip_override_dollars; print(json.dumps(strip_override_dollars(json.loads(sys.stdin.read()))))',
    ],
    { cwd: root, input: JSON.stringify(rationaleDollarPlan) }
  );
  const pyScrubbed = JSON.parse(pyScrubbedRaw);
  assert.equal(jsScrubbed.planFingerprint, pyScrubbed.planFingerprint);
  assert.equal(D.jcsDumps(jsScrubbed), D.jcsDumps(pyScrubbed));

  // Forged D2ads_v5 in centralus (unavailable in slice, priced in eastus2) must NOT fall back to eastus2 rate.
  const centralD2adsPlan = makeValidWorkloadPlanFixture({ region: 'centralus' });
  centralD2adsPlan.cohorts[0].handoff.region = 'centralus';
  centralD2adsPlan.cohorts[0].candidates[0].sizing.sku = 'Standard_D2ads_v5';
  centralD2adsPlan.cohorts[0].handoff.vmSku = 'Standard_D2ads_v5';
  centralD2adsPlan.planFingerprint = D.computePlanFingerprint(centralD2adsPlan);
  assert.equal(centralusSlice.regionData.vms.Standard_D2ads_v5.ahbHourly.status, 'unavailable');
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(centralD2adsPlan), { retailPrices: verifiedPrices, regionSlice: centralusSlice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /Forged priced meter.*Standard_D2ads_v5/.test(e.message)
  );

  // 5. GCC topology: gcc-gov -> usgov, gcc-fedramp -> commercial, mismatch rejected.
  const gccGovPlan = makeValidWorkloadPlanFixture({ cloudEnvironment: 'gcc', region: 'usgovvirginia' });
  gccGovPlan.cohorts[0].handoff.cloudEnvironment = 'gcc';
  gccGovPlan.cohorts[0].handoff.region = 'usgovvirginia';
  gccGovPlan.cohorts[0].candidates[0].costModels.models.payg.effectiveHourlyUsd = 0.48;
  gccGovPlan.cohorts[0].candidates[0].costModels.models.payg.monthlyUsd = 240.0;
  gccGovPlan.cohorts[0].candidates[0].costModels.models.sp1y = { status: 'unavailable', reason: 'usgov-savings-plan-not-published' };
  gccGovPlan.cohorts[0].candidates[0].costModels.models.sp3y = { status: 'unavailable', reason: 'usgov-savings-plan-not-published' };
  gccGovPlan.cohorts[0].candidates[0].costBreakdown.compute = 240.0;
  gccGovPlan.cohorts[0].candidates[0].recurringMonthlyTco = 297.52;
  gccGovPlan.estateSummary.pricedCompleteTotalUsd = 297.52;
  gccGovPlan.estateSummary.partialSubtotalUsd = 297.52;
  gccGovPlan.planFingerprint = D.computePlanFingerprint(gccGovPlan);
  assert.equal(D.resolvePlanCloudKey(gccGovPlan), 'usgov');
  assert.equal(D.inspectWorkloadPlanRegion(JSON.stringify(gccGovPlan)).regionKey, 'usgov:usgovvirginia');
  const parsedGccGov = D.parseWorkloadPlan(JSON.stringify(gccGovPlan), { retailPrices: verifiedPrices, regionSlice: usgovVirginiaSlice }, { now: '2026-12-28T12:00:00Z' });
  assert.equal(D.mapWorkloadCohortToDeploySeed(parsedGccGov, parsedGccGov.cohorts[0]).cloud, 'usgov');

  const gccFedPlan = makeValidWorkloadPlanFixture({ cloudEnvironment: 'gcc', region: 'eastus2' });
  gccFedPlan.cohorts[0].handoff.cloudEnvironment = 'gcc';
  gccFedPlan.planFingerprint = D.computePlanFingerprint(gccFedPlan);
  assert.equal(D.resolvePlanCloudKey(gccFedPlan), 'commercial');
  assert.equal(D.inspectWorkloadPlanRegion(JSON.stringify(gccFedPlan)).regionKey, 'commercial:eastus2');
  assert.throws(
    () => D.resolvePlanCloudKey(gccFedPlan, { gccTopology: 'gcc-gov' }),
    (e) => e instanceof D.WorkloadPlanError && /GCC topology mismatch/.test(e.message)
  );
  const badGccWin365 = makeValidWorkloadPlanFixture({ cloudEnvironment: 'gcc', region: 'eastus2' });
  badGccWin365.cohorts[0].candidates[0] = {
    candidateId: 'win365-enterprise:4vcpu_16gb_128gb',
    target: 'win365-enterprise',
    status: 'priced',
    isParetoOptimal: true,
    opsOverheadTier: 'saas-managed',
  };
  badGccWin365.cohorts[0].recommendation.primaryCandidateId = 'win365-enterprise:4vcpu_16gb_128gb';
  badGccWin365.cohorts[0].handoff = {
    schema: 'win365-handoff/v1',
    type: 'win365-handoff/v1',
    cloudTopology: 'gcc-gov',
    edition: 'enterprise',
    sku: '4vcpu_16gb_128gb',
    licenseCount: 10,
    concurrencyMode: 'dedicated-1-to-1',
    networkMode: 'mhn',
    prerequisites: ['Windows 11 Enterprise'],
    policyStarter: {
      displayName: 'GCC Win365',
      provisioningType: 'dedicated',
      microsoftManagedDesktop: {},
      domainJoinConfigurations: [{ domainJoinType: 'azureADJoin', regionName: 'usgovvirginia' }],
      enableSingleSignOn: true,
    },
  };
  badGccWin365.planFingerprint = D.computePlanFingerprint(badGccWin365);
  assert.throws(
    () => D.resolvePlanCloudKey(badGccWin365),
    (e) => e instanceof D.WorkloadPlanError && /GCC topology mismatch/.test(e.message)
  );

  // 6. Effective clock-based stalePriceSnapshot propagates to JSON, Markdown, and CSV exports.
  const staleParsed = D.parseWorkloadPlan(JSON.stringify(validPlan), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2027-02-01T00:00:00Z' });
  assert.equal(D.getWorkloadPlanMeta(staleParsed).stalePriceSnapshot, true);
  const stalePubJson = D.exportWorkloadPlanPublic(staleParsed);
  assert.equal(stalePubJson.stalePriceSnapshot, true);
  assert.equal(stalePubJson.planFingerprint, D.computePlanFingerprint(stalePubJson));
  const staleMd = D.buildWorkloadPlanMarkdown(staleParsed);
  assert.ok(staleMd.includes('- Stale Price Snapshot: `true`'));
  assert.ok(staleMd.includes('stale_price_snapshot'));
  const staleCsv = D.buildWorkloadPlanCsv(staleParsed);
  assert.ok(staleCsv.trim().endsWith(',true'));

  // 7. Unknown primaryCandidateId & mismatched handoff rejected.
  const badPrimary = makeValidWorkloadPlanFixture();
  badPrimary.cohorts[0].recommendation.primaryCandidateId = 'avd-pooled:does-not-exist';
  badPrimary.planFingerprint = D.computePlanFingerprint(badPrimary);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(badPrimary), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /does not match any candidate/.test(e.message)
  );
  assert.throws(
    () => D.mapWorkloadCohortToDeploySeed(badPrimary, badPrimary.cohorts[0]),
    D.WorkloadPlanError
  );
  const badHandoffSku = makeValidWorkloadPlanFixture();
  badHandoffSku.cohorts[0].handoff.vmSku = 'Standard_D8ads_v5';
  badHandoffSku.planFingerprint = D.computePlanFingerprint(badHandoffSku);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(badHandoffSku), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /vmSku/.test(e.message)
  );

  // 8. NVA routing never invents '10.0.0.4' when opts.nvaIpAddress is omitted.
  const nvaPlan = makeValidWorkloadPlanFixture();
  nvaPlan.designPhilosophy.defaultRouting = 'nva';
  nvaPlan.planFingerprint = D.computePlanFingerprint(nvaPlan);
  const nvaSeed = D.mapWorkloadCohortToDeploySeed(nvaPlan, nvaPlan.cohorts[0], {});
  assert.equal(nvaSeed.defaultRouting, 'nva');
  assert.equal(nvaSeed.nvaIpAddress, undefined);
  assert.throws(() => D.buildDeployConfig({ ...BASE_CFG, ...nvaSeed }), /nvaIpAddress/);

  // 9. Priced IaaS candidate whose SKU is absent from the verified region slice is rejected.
  const unknownSkuPlan = makeValidWorkloadPlanFixture();
  unknownSkuPlan.cohorts[0].candidates[0].candidateId = 'avd-pooled:Standard_Unknown_v99';
  unknownSkuPlan.cohorts[0].candidates[0].sizing.sku = 'Standard_Unknown_v99';
  unknownSkuPlan.cohorts[0].recommendation.primaryCandidateId = 'avd-pooled:Standard_Unknown_v99';
  unknownSkuPlan.cohorts[0].handoff.vmSku = 'Standard_Unknown_v99';
  unknownSkuPlan.planFingerprint = D.computePlanFingerprint(unknownSkuPlan);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(unknownSkuPlan), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /absent from the verified region catalog/.test(e.message)
  );

  // 10. projectRegionDataToRetailSnapshot never leaks other regions' VM items into buildCostComparison.
  const scopedWest = D.projectRegionDataToRetailSnapshot(verifiedPrices, null, 'commercial', 'westus2');
  const westCmp = D.buildCostComparison({ ...BASE_CFG, cloud: 'commercial', location: 'westus2', virtualMachineSize: 'Standard_D4ads_v5', sessionHostCount: 2 }, scopedWest);
  assert.equal(westCmp.models.find((m) => m.id === 'payg').hourlyPerHostUsd, 'unavailable');

  // 11. Non-priced PAYG row with numeric zero rates/monthly cost is rejected.
  const forgedUnknownPayg = makeValidWorkloadPlanFixture();
  forgedUnknownPayg.cohorts[0].candidates[0].status = 'partial-quote-required';
  forgedUnknownPayg.cohorts[0].candidates[0].recurringMonthlyTco = 0;
  forgedUnknownPayg.cohorts[0].candidates[0].costModels.models.payg.status = 'unknown';
  forgedUnknownPayg.cohorts[0].candidates[0].costModels.models.payg.effectiveHourlyUsd = 0;
  forgedUnknownPayg.cohorts[0].candidates[0].costModels.models.payg.monthlyUsd = 0;
  forgedUnknownPayg.planFingerprint = D.computePlanFingerprint(forgedUnknownPayg);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(forgedUnknownPayg), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /Forged cost model row/.test(e.message)
  );

  // 12. Non-priced commitment row (sp1y) with numeric monthlyUsd is rejected.
  const forgedUnknownSp1y = makeValidWorkloadPlanFixture();
  forgedUnknownSp1y.cohorts[0].candidates[0].costModels.models.sp1y = {
    status: 'unknown',
    monthlyUsd: 0,
  };
  forgedUnknownSp1y.planFingerprint = D.computePlanFingerprint(forgedUnknownSp1y);
  assert.throws(
    () => D.parseWorkloadPlan(JSON.stringify(forgedUnknownSp1y), { retailPrices: verifiedPrices, regionSlice: eastus2Slice }, { now: '2026-12-28T12:00:00Z' }),
    (e) => e instanceof D.WorkloadPlanError && /Forged cost model row.*sp1y/.test(e.message)
  );
});

test('PR 3: C37 extended hub references, 9-from-16 FederalAVD networking emission, customDNSServers casing, and publicIp:Static 0.005 fallback', () => {
  const HUB_SUB = '33333333-3333-3333-3333-333333333333';
  const AVD_SUB = '11111111-1111-1111-1111-111111111111';
  const TEN = '22222222-2222-2222-2222-222222222222';
  const hubVnet = `/subscriptions/${HUB_SUB}/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub`;
  const fwPolicy = `/subscriptions/${HUB_SUB}/resourceGroups/rg-hub/providers/Microsoft.Network/firewallPolicies/afwp-hub`;
  const ampls = `/subscriptions/${HUB_SUB}/resourceGroups/rg-ops/providers/Microsoft.Insights/privateLinkScopes/ampls-ops`;
  const zoneMap16 = {};
  for (const zk of D.PRIVATE_DNS_UNION_KEYS) {
    zoneMap16[zk] = `/subscriptions/${HUB_SUB}/resourceGroups/rg-dns/providers/Microsoft.Network/privateDnsZones/privatelink.${zk}.example`;
  }

  const binding = D.parseCafBinding(JSON.stringify({
    schema: 'avd-caf-binding/v1',
    layer: 'org',
    bindingOrigin: 'missionlz',
    isLab: true,
    tenantId: TEN,
    approvedSubscriptions: [AVD_SUB, HUB_SUB],
    platformReferences: {
      hubVnetResourceId: hubVnet,
      nvaIpAddress: '10.0.128.4',
      hubDnsServers: ['10.0.128.4', '10.0.128.5'],
      virtualNetworkGatewayOnHub: false,
      firewallPolicyResourceId: fwPolicy,
      privateLinkScopeResourceId: ampls,
      privateDnsZoneResourceIds: zoneMap16,
    },
  }));
  assert.equal(binding.bindingOrigin, 'missionlz');
  assert.equal(binding.isLab, true);
  assert.equal(Object.keys(binding.platformReferences.privateDnsZoneResourceIds).length, 16);

  // Rejects unknown DNS zone key, wrong provider, and duplicate hubDnsServers
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    schema: 'avd-caf-binding/v1', layer: 'org', tenantId: TEN, approvedSubscriptions: [HUB_SUB],
    platformReferences: { privateDnsZoneResourceIds: { bogusKey: zoneMap16.blob } },
  })), /Unsupported Private DNS zone key/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    schema: 'avd-caf-binding/v1', layer: 'org', tenantId: TEN, approvedSubscriptions: [HUB_SUB],
    platformReferences: { firewallPolicyResourceId: hubVnet },
  })), /firewallPolicies/);
  assert.throws(() => D.parseCafBinding(JSON.stringify({
    schema: 'avd-caf-binding/v1', layer: 'org', tenantId: TEN, approvedSubscriptions: [HUB_SUB],
    platformReferences: { hubDnsServers: ['10.0.128.4', '10.0.128.4'] },
  })), /Duplicate IPv4/);

  // Writable hub sub -> emits hubVnetResourceId, exact customDNSServers casing, includeAvdBypassRoutes, and 9-from-16 DNS zones
  const mergedWritable = D.mergeCafBindings(binding, null, {
    ...BASE_CFG,
    subscriptionId: AVD_SUB,
    approvedSubscriptions: [AVD_SUB, HUB_SUB],
    privateDnsZonesSubscriptionId: HUB_SUB,
    defaultRouting: 'nva',
    includeAvdBypassRoutes: true,
  });
  const netWritable = D.buildParametersJson('networking', mergedWritable);
  assert.equal(netWritable.parameters.hubVnetResourceId.value, hubVnet);
  assert.deepEqual(netWritable.parameters.customDNSServers.value, ['10.0.128.4', '10.0.128.5']);
  assert.equal(netWritable.parameters.customDnsServers, undefined);
  assert.equal(netWritable.parameters.includeAvdBypassRoutes.value, true);
  assert.equal(netWritable.parameters.virtualNetworkGatewayOnHub.value, false);
  assert.equal(netWritable.parameters.linkPrivateDnsZonesToNewVnet.value, true);
  assert.equal(netWritable.parameters.privateDNSZonesSubscriptionId.value, HUB_SUB);
  assert.equal(netWritable.parameters.avdFeedZoneId.value, zoneMap16.avdFeed);
  assert.equal(netWritable.parameters.avdGlobalFeedZoneId.value, zoneMap16.avdGlobalFeed);
  assert.equal(netWritable.parameters.backupPrivateDnsZoneResourceId.value, zoneMap16.backup);
  assert.equal(netWritable.parameters.filePrivateDnsZoneResourceId.value, zoneMap16.file);
  assert.equal(netWritable.parameters.agentSvcPrivateDnsZoneResourceId, undefined);
  assert.equal(netWritable.parameters.monitorPrivateDnsZoneResourceId, undefined);

  // Read-only hub/DNS sub -> omits hubVnetResourceId and cross-sub DNS write params
  const netReadOnly = D.buildParametersJson('networking', {
    ...mergedWritable,
    approvedSubscriptions: [AVD_SUB],
    readOnlyPlatformSubscriptions: [HUB_SUB],
    privateDnsZonesSubscriptionId: HUB_SUB,
  });
  assert.equal(netReadOnly.parameters.hubVnetResourceId, undefined);
  assert.equal(netReadOnly.parameters.privateDNSZonesSubscriptionId, undefined);
  assert.equal(netReadOnly.parameters.filePrivateDnsZoneResourceId, undefined);
  assert.equal(netReadOnly.parameters.linkPrivateDnsZonesToNewVnet, undefined);
  assert.deepEqual(netReadOnly.parameters.customDNSServers.value, ['10.0.128.4', '10.0.128.5']);

  // includeAvdBypassRoutes: true rejected when defaultRouting !== 'nva'
  assert.throws(
    () => D.buildParametersJson('networking', { ...BASE_CFG, defaultRouting: 'nat', includeAvdBypassRoutes: true }),
    /includeAvdBypassRoutes=true requires defaultRouting='nva'/
  );
  assert.throws(
    () => D.buildDeployConfig({ ...BASE_CFG, defaultRouting: 'nat', includeAvdBypassRoutes: true }),
    /includeAvdBypassRoutes=true requires defaultRouting='nva'/
  );

  // publicIp:Static fallback is 0.005 (matching PR 2 retail-prices.snapshot.json fix)
  const callouts = D.buildExpensiveComponentCallouts({ ...BASE_CFG, defaultRouting: 'nva' }, { items: [] });
  assert.match(callouts[0].note, /publicIp:Static \(\$0\.005\/hr\)/);
});

test('PR 3: MissionLZ config validator, cost estimator, inert params, paste-back parser, C37 builder, and commands', () => {
  const HUB_SUB = '33333333-3333-3333-3333-333333333333';
  const AVD_SUB = '11111111-1111-1111-1111-111111111111';
  const TEN = '22222222-2222-2222-2222-222222222222';
  const mlzPrices = JSON.parse(readFileSync(join(root, 'site/deploy/missionlz-retail-prices.snapshot.json'), 'utf8'));
  const mlzData = {
    contract: JSON.parse(readFileSync(join(root, 'site/deploy/missionlz-contract.json'), 'utf8')),
    retailPrices: mlzPrices,
  };
  const fixedNow = Date.parse('2026-12-29T00:00:00Z');

  const cfg = D.buildMissionLzConfig({
    cloud: 'commercial',
    location: 'eastus2',
    tenantId: TEN,
    hubSubscriptionId: HUB_SUB,
    identifier: 'mlz01',
    environmentAbbreviation: 'dev',
    isLab: true,
    horizonHours: 4,
    firewallSkuTier: 'Standard',
    enableAvdFirewallRules: true,
  }, { validate: true });
  assert.equal(cfg.deployDefender, false);
  assert.equal(cfg.defenderSkuTier, 'Free');
  assert.equal(cfg.enableProxy, true);
  assert.equal(cfg.logStorageSkuName, 'Standard_LRS');

  // Validator negative cases
  assert.equal(D.validateMissionLzConfig({ ...cfg, identifier: 'MLZ01' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, policy: 'IL5', cloud: 'commercial' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, firewallSkuTier: 'Standard', firewallIntrusionDetectionMode: 'Alert' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, enableAvdFirewallRules: true, enableProxy: false }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, horizonHours: 4, horizonDays: 2, extendedDeadlineJustification: 'test' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, isLab: true, environmentAbbreviation: 'prod' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, isLab: true, defenderSkuTier: 'Standard' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, sharedKey: 'plaintext-secret' }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, keyVaultSecretRefs: { bogus: { vaultName: 'kv-test', secretName: 's1' } } }).valid, false);
  assert.equal(D.validateMissionLzConfig({ ...cfg, cloud: 'usgov', location: 'usgovvirginia', policy: 'IL5' }).valid, true);

  // Cost estimator: commercial + usgovvirginia + optional add-ons + fail-closed missing/stale
  const estCom = D.estimateMissionLzCost(cfg, mlzPrices, { nowMs: fixedNow, informedConsentChecked: true });
  assert.equal(estCom.canApproveGoBatch, true);
  assert.equal(estCom.logAnalyticsOverrunUsd, 5.0);
  assert.equal(estCom.lineItems.find((l) => l.meterKey === 'privateEndpoint:Standard').quantity, 14);
  assert.equal(estCom.lineItems.find((l) => l.meterKey === 'cmkTempVm:Standard_D2ds_v5').quantity, 1);

  const estCentral = D.estimateMissionLzCost({
    ...cfg,
    location: 'centralus',
    deployHubNatGateway: true,
    natGatewayPublicIpPrefixLength: 31,
  }, mlzPrices, { nowMs: fixedNow, informedConsentChecked: true });
  assert.equal(estCentral.canApproveGoBatch, true);
  assert.equal(estCentral.missingMeters.length, 0);
  assert.ok(estCentral.lineItems.some((l) => l.meterKey === 'natGateway:Standard'));
  assert.equal(estCentral.lineItems.find((l) => l.meterKey === 'cmkTempVm:Standard_D2ds_v5').unitPriceUsd, 0.22);

  const estGov = D.estimateMissionLzCost({
    ...cfg,
    cloud: 'usgov',
    location: 'usgovvirginia',
    additionalFwPipCount: 2,
    deploySentinel: true,
    deployNetworkWatcherTrafficAnalytics: true,
    logStorageSkuName: 'Standard_GRS',
    deployIdentity: true,
    deployActiveDirectoryDomainServices: true,
    addsDomainName: 'corp.contoso.us',
    deployVpnGateway: true,
    vpnGatewaySku: 'VpnGw2',
    vpnLocalGatewayIpAddress: '203.0.113.10',
    vpnLocalAddressPrefixes: ['192.168.0.0/16'],
    deployWindowsVirtualMachine: true,
  }, mlzPrices, { nowMs: fixedNow, informedConsentChecked: true });
  assert.equal(estGov.canApproveGoBatch, true);
  assert.equal(estGov.lineItems.find((l) => l.meterKey === 'publicIp:Static').quantity, 6); // 2 + 2 add + 2 VPN GW
  assert.equal(estGov.lineItems.find((l) => l.meterKey === 'cmkTempVm:Standard_D2ds_v5').quantity, 3);
  assert.equal(estGov.lineItems.find((l) => l.meterKey === 'keyVault:HsmKey').quantity, 3);
  assert.equal(estGov.lineItems.find((l) => l.meterKey === 'disk:P10_LRS').quantity, 2);
  assert.ok(estGov.lineItems.some((l) => l.meterKey === 'sentinel:PerGB'));
  assert.ok(estGov.lineItems.some((l) => l.meterKey === 'trafficAnalytics:PerGB'));
  assert.ok(estGov.lineItems.some((l) => l.meterKey === 'storage:GRS'));

  const estMissing = D.estimateMissionLzCost({ ...cfg, location: 'westus3' }, mlzPrices, { nowMs: fixedNow });
  assert.equal(estMissing.canApproveGoBatch, false);
  assert.ok(estMissing.missingMeters.length > 0);

  const estStale = D.estimateMissionLzCost(cfg, { ...mlzPrices, pricedAtUtc: '2025-01-01T00:00:00Z' }, { nowMs: fixedNow });
  assert.equal(estStale.isStaleSnapshot, true);
  assert.equal(estStale.canApproveGoBatch, false);

  // Copilot #4: vpnLocalGatewayIpAddress must satisfy publicIpv4 (reject RFC1918, reserved, TEST-NET)
  assert.equal(D.validateMissionLzConfig({
    ...cfg,
    deployVpnGateway: true,
    vpnGatewaySku: 'VpnGw2',
    vpnLocalGatewayIpAddress: '10.1.2.3',
    vpnLocalAddressPrefixes: ['192.168.0.0/16'],
  }, { mlzData }).valid, false);
  assert.equal(D.validateMissionLzConfig({
    ...cfg,
    deployVpnGateway: true,
    vpnGatewaySku: 'VpnGw2',
    vpnLocalGatewayIpAddress: '203.0.113.10',
    vpnLocalAddressPrefixes: ['192.168.0.0/16'],
  }, { mlzData }).valid, false);
  assert.equal(D.validateMissionLzConfig({
    ...cfg,
    deployVpnGateway: true,
    vpnGatewaySku: 'VpnGw2',
    vpnLocalGatewayIpAddress: '1.1.1.1',
    vpnLocalAddressPrefixes: ['192.168.0.0/16'],
  }, { mlzData }).valid, true);

  // Copilot #6: scca-multi-sub must NOT silently substitute hubSub for blank tier IDs
  const multiCfgMissing = D.buildMissionLzConfig({
    tenantId: TEN,
    hubSubscriptionId: HUB_SUB,
    topology: 'scca-multi-sub',
    operationsSubscriptionId: '',
    sharedServicesSubscriptionId: '',
  }, { mlzData });
  assert.equal(multiCfgMissing.operationsSubscriptionId, '');
  assert.equal(D.validateMissionLzConfig(multiCfgMissing, { mlzData, topology: 'scca-multi-sub' }).valid, false);

  // Copilot #7 & #8: vpnGateway parameters fail closed on missing/private IP, missing prefixes, or missing LAW ID
  const hubVnetId = `/subscriptions/${HUB_SUB}/resourceGroups/rg-mlz01-dev-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-dev-hub`;
  const lawId = `/subscriptions/${HUB_SUB}/resourceGroups/rg-mlz01-dev-ops/providers/Microsoft.OperationalInsights/workspaces/law-mlz01-dev`;
  const fwPolicyId = `/subscriptions/${HUB_SUB}/resourceGroups/rg-mlz01-dev-hub/providers/Microsoft.Network/firewallPolicies/afwp-mlz01-dev-hub`;
  assert.throws(() => D.buildMissionLzParametersJson('vpnGateway', { ...cfg, deployVpnGateway: true }, { hubVnetResourceId: hubVnetId, logAnalyticsWorkspaceResourceId: lawId }), /public IPv4/);
  assert.throws(() => D.buildMissionLzParametersJson('vpnGateway', { ...cfg, deployVpnGateway: true, vpnLocalGatewayIpAddress: '10.1.2.3', vpnLocalAddressPrefixes: ['192.168.0.0/16'] }, { hubVnetResourceId: hubVnetId, logAnalyticsWorkspaceResourceId: lawId }), /public IPv4/);
  assert.throws(() => D.buildMissionLzParametersJson('vpnGateway', { ...cfg, deployVpnGateway: true, vpnLocalGatewayIpAddress: '1.1.1.1', vpnLocalAddressPrefixes: [] }, { hubVnetResourceId: hubVnetId, logAnalyticsWorkspaceResourceId: lawId }), /vpnLocalAddressPrefixes/);
  assert.throws(() => D.buildMissionLzParametersJson('vpnGateway', { ...cfg, deployVpnGateway: true, vpnLocalGatewayIpAddress: '1.1.1.1', vpnLocalAddressPrefixes: ['192.168.0.0/16'] }, { hubVnetResourceId: hubVnetId }), /logAnalyticsWorkspaceResourceId/);
  const vpnParamsOk = D.buildMissionLzParametersJson('vpnGateway', { ...cfg, deployVpnGateway: true, vpnLocalGatewayIpAddress: '1.1.1.1', vpnLocalAddressPrefixes: ['192.168.0.0/16'] }, { hubVnetResourceId: hubVnetId, logAnalyticsWorkspaceResourceId: lawId });
  assert.equal(vpnParamsOk.parameters.localGatewayIpAddress.value, '1.1.1.1');
  assert.equal(vpnParamsOk.parameters.operationsLogAnalyticsWorkspaceResourceId.value, lawId);

  // Inert parameter builder (incl. nat-gateway line 43 /subnets/AzureFirewallSubnet quirk)
  const coreParams = D.buildMissionLzParametersJson('mlzCore', cfg);
  assert.equal(coreParams.parameters.logAnalyticsWorkspaceCappingDailyQuotaGb.value, 1);
  assert.equal(coreParams.parameters.deployDefender.value, false);
  assert.equal(coreParams.parameters.sharedKey, undefined);

  const natParams = D.buildMissionLzParametersJson('natGateway', { ...cfg, deployHubNatGateway: true }, { hubVnetResourceId: hubVnetId });
  assert.equal(natParams.parameters.hubVirtualNetworkResourceId.value, `${hubVnetId}/subnets/AzureFirewallSubnet`);

  // Paste-back parser guards
  assert.throws(() => D.parseMissionLzPasteBack('x'.repeat(512 * 1024 + 1)), /maximum size/);
  let deep = '{"a":1}';
  for (let i = 0; i < 13; i++) deep = `{"x":${deep}}`;
  assert.throws(() => D.parseMissionLzPasteBack(deep), /maximum nesting depth/);
  assert.throws(() => D.parseMissionLzPasteBack('{"__proto__":{"polluted":true}}'), /Disallowed key/);
  assert.throws(() => D.parseMissionLzPasteBack('{"sharedKey":"super-secret-value"}'), /secret/i);
  assert.throws(() => D.parseMissionLzPasteBack('https://st.blob.core.windows.net/c?sv=2023-01-01&sig=abcdef1234567890'), /secret/i);
  assert.throws(() => D.parseMissionLzPasteBack('-----BEGIN RSA PRIVATE KEY-----\nabc\n-----END RSA PRIVATE KEY-----'), /secret/i);

  const fullZones = {};
  for (const [zk, zName] of Object.entries(mlzData.contract.privateDnsZoneNameTemplates.commercial)) {
    fullZones[zk] = `/subscriptions/${HUB_SUB}/resourceGroups/rg-mlz01-dev-hub/providers/Microsoft.Network/privateDnsZones/${zName}`;
  }
  const parsedHub = D.parseMissionLzPasteBack(JSON.stringify({
    discoveredHubOutputs: {
      hubVnetResourceId: hubVnetId,
      nvaIpAddress: '10.0.128.4',
      firewallPolicyResourceId: fwPolicyId,
      logAnalyticsWorkspaceResourceId: lawId,
      privateDnsZoneResourceIds: fullZones,
      virtualNetworkGatewayOnHub: false,
    },
  }));
  assert.equal(parsedHub.hubVnetResourceId, hubVnetId);
  assert.deepEqual(parsedHub.hubDnsServers, ['10.0.128.4']);

  // Copilot #1 & #9: C37 builder MUST fail closed on missing Hub VNet, NVA IP, or incomplete 15-zone DNS map (zero fabricated fallbacks)
  assert.throws(() => D.buildMissionLzCafBinding(cfg, { hubVnetResourceId: hubVnetId, nvaIpAddress: '10.0.128.4' }, [AVD_SUB]), /all 15 MissionLZ Private DNS zones/);
  assert.throws(() => D.buildMissionLzCafBinding(cfg, { nvaIpAddress: '10.0.128.4', privateDnsZoneResourceIds: fullZones }, [AVD_SUB]), /hubVnetResourceId/);
  assert.throws(() => D.buildMissionLzCafBinding(cfg, { hubVnetResourceId: hubVnetId, privateDnsZoneResourceIds: fullZones }, [AVD_SUB]), /nvaIpAddress/);

  // C37 builder: readOnlyPlatformSubscription keyed strictly on writability (NEVER isLab!)
  const roBinding = D.buildMissionLzCafBinding(cfg, parsedHub, [AVD_SUB]);
  assert.equal(roBinding.bindingOrigin, 'missionlz');
  assert.equal(roBinding.isLab, true);
  assert.equal(roBinding.connectivitySubscription.readOnlyPlatformSubscription, true);
  assert.equal(Object.keys(roBinding.platformReferences.privateDnsZoneResourceIds).length, 15);

  const rwBinding = D.buildMissionLzCafBinding({ ...cfg, isLab: false }, parsedHub, [HUB_SUB]);
  assert.equal(rwBinding.connectivitySubscription.readOnlyPlatformSubscription, false);
  assert.equal(rwBinding.isLab, false);

  // Command blocks include 20m Cloud Shell advisory, -Pause, -Teardown, and avd-toolkit paths
  const cmds = D.buildMissionLzCommands(cfg, { whatIf: true });
  assert.match(cmds.preflight, /deploy\/scripts\/deploy\/Invoke-MissionLzDeploy\.ps1.*-PreflightOnly/);
  assert.match(cmds.deploy, /deploy\/scripts\/deploy\/Invoke-MissionLzDeploy\.ps1.*-WhatIf/);
  assert.match(cmds.cloudshellDeploy, /github\.com\/avd-ops\/avd-toolkit\.git/);
  assert.doesNotMatch(cmds.cloudshellDeploy, /github\.com\/avd-ops\/avd-ops\.git/);
  assert.match(cmds.pause, /-Pause/);
  assert.match(cmds.teardownExecute, /-Teardown.*-Execute -DiscardLastCopy/);
  assert.match(cmds.cloudShellTimeoutAdvisory, /20 minutes/);
});
