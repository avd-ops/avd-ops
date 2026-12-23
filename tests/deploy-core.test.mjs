// Unit and contract tests for site/deploy/deploy-core.js (ADR 0064).
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL('../', import.meta.url));
const D = require(join(root, 'site/deploy/deploy-core.js'));
const retailSnapshot = JSON.parse(readFileSync(join(root, 'site/deploy/retail-prices.snapshot.json'), 'utf8'));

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

test('normalizeOutputs fixes hostResouceGroupId typo and maps automated/poc keys', () => {
  assert.equal(D.normalizeOutputs({ hostResouceGroupId: 'rg-std' }).hostResourceGroupId, 'rg-std');
  assert.equal(D.normalizeOutputs({ hostResourceGroupId: 'rg-poc' }).hostResourceGroupId, 'rg-poc');
  assert.equal(D.normalizeOutputs({ sessionHostResourceGroupId: 'rg-auto' }).hostResourceGroupId, 'rg-auto');
  assert.equal(D.normalizeOutputs({ avdWorkspaceResourceId: 'ws-1' }).workspaceResourceId, 'ws-1');
  assert.equal(D.normalizeOutputs({ virtualNetworkResourceId: 'vnet-1' }).vnetResourceId, 'vnet-1');
});

test('parseJsonSafe enforces size, nesting depth, and prototype-pollution rejection', () => {
  assert.throws(() => D.parseJsonSafe('x'.repeat(524289)), /maximum size/);
  let deep = '1';
  for (let i = 0; i < 15; i++) deep = `{"a":${deep}}`;
  assert.throws(() => D.parseJsonSafe(deep), /depth/);
  assert.throws(() => D.parseJsonSafe('{"__proto__":{"polluted":true}}'), /prototype-pollution/);
  assert.throws(() => D.parseJsonSafe('{"constructor":{}}'), /prototype-pollution/);
  assert.throws(() => D.parseJsonSafe('{"prototype":{}}'), /prototype-pollution/);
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

test('buildParametersJson enforces inert rules, tag shape, lab-only purge protection, and secret exclusion', () => {
  const shared = D.buildParametersJson('sharedServices', BASE_CFG);
  assert.ok(shared.parameters.tags.value['Microsoft.Resources/resourceGroups']);
  assert.equal(shared.parameters.keyVaultEnablePurgeProtection.value, false);

  const net = D.buildParametersJson('networking', BASE_CFG);
  assert.equal(net.parameters.tags.value['avdops-lab-run'], BASE_CFG.labRunId);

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

test('command goldens cover poc/standard/automated across all 4 shells with proper scope, pins, and Key Vault SecretValue', () => {
  const shells = [
    { where: 'cloudshell', shell: 'pwsh' },
    { where: 'cloudshell', shell: 'bash' },
    { where: 'windows', shell: 'pwsh' },
    { where: 'macos', shell: 'pwsh' },
  ];
  for (const pathKey of ['poc', 'standard', 'automated']) {
    const cfg = { ...BASE_CFG, path: pathKey };
    const params = D.buildParametersJson(pathKey, cfg);
    for (const runIn of shells) {
      const cmd = D.buildDeployCommand(pathKey, cfg, params, runIn, {
        keyVaultLookup: { vaultName: 'kv-lab-01', secretNames: { virtualMachineAdminPassword: 'vm-pass' } },
      });
      assert.ok(cmd.includes('New-AzSubscriptionDeployment'), `${pathKey}/${runIn.where}/${runIn.shell}`);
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
  assert.throws(() => D.checkLocalParamFile('-malicious.json'), /disallowed/);
  assert.throws(() => D.checkLocalParamFile('../escape.json'), /traversal/);
  assert.throws(() => D.checkStrictSha40('83fd7b29'), /40-character/);
});

test('teardown enforces discardLastCopy, approved allowlist, exact IDs, order, and hsm residual check', () => {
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
  assert.ok(td.includes('Remove-AzKeyVaultManagedHsm -InRemovedState') || td.includes('ManagedHsm'));
  assert.ok(td.includes('az keyvault list-deleted --subscription $sid --resource-type hsm'));
  assert.ok(td.includes('Get-AzKeyVault -InRemovedState'));
  assert.ok(td.includes('RoleDefinitionHasAssignments'));
});

test('estimateCost enforces 30-day staleness warning, unknown blocking, HSM overrun, and dailyQuotaGb 0.05', () => {
  const auto = D.estimateCost({ ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM', storageBackend: 'anf' }, retailSnapshot, { now: '2027-02-01T00:00:00Z', informedConsentChecked: true });
  assert.equal(auto.staleWarning, true);
  assert.equal(auto.dailyQuotaGb, 0.05);
  assert.equal(auto.anfPoolSizeTiBDefault, 4);
  assert.equal(auto.canProceed, false);
  assert.ok(auto.unknownKeys.includes('managedHsm:StandardB1'));
  assert.ok(auto.unknownKeys.includes('anf:capacityPoolTiB'));
  assert.ok(auto.warnings.some((w) => /soft-delete/i.test(w)));

  const cleared = D.estimateCost(
    { ...BASE_CFG, path: 'automated', keyManagementDisks: 'CustomerManagedHSM', storageBackend: 'anf', hsmRetentionDays: 7 },
    retailSnapshot,
    {
      now: '2026-12-23T21:00:00Z',
      informedConsentChecked: true,
      unknownCeilings: { 'logAnalytics:PerGB2018': 15, 'anf:capacityPoolTiB': 600, 'managedHsm:StandardB1': 3000 },
    }
  );
  assert.equal(cleared.staleWarning, false);
  assert.equal(cleared.canProceed, true);
  assert.ok(cleared.maxCleanupOverrunUsd > 700, 'includes 7-day HSM soft-delete overrun');
});

test('redactForPublicReport and buildIssueUrl strip sovereign/commercial endpoints, IPv6, macOS paths, multi-label onmicrosoft, and block local-attach', () => {
  const text = `sub=${SUB} st=acct1.file.core.usgovcloudapi.net kv=mykv.vault.microsoft.scloud ig=foo.blob.eaglex.ic.gov com=bar.vault.azure.net ten=contoso.mail.onmicrosoft.us ip=2001:db8::1 mac=/Users/alice/work/file id=/subscriptions/${SUB}/resourceGroups/rg-secret/providers/Microsoft.DesktopVirtualization/hostPools/hp-secret`;
  const red = D.redactForPublicReport(text, { prefixes: ['abc'] });
  assert.equal(red.shortPrefixWarnings.length, 1);
  for (const leak of [SUB, 'acct1.file.core.usgovcloudapi.net', 'mykv.vault.microsoft.scloud', 'foo.blob.eaglex.ic.gov', 'bar.vault.azure.net', 'contoso.mail.onmicrosoft.us', '2001:db8::1', '/Users/alice', 'rg-secret', 'hp-secret']) {
    assert.ok(!red.text.includes(leak), `leaked: ${leak} in ${red.text}`);
  }
  const localExport = D.buildHandoffExport({ ...BASE_CFG, path: 'standard', isLab: true, externalAttachEligible: true }, { hostPoolResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/hostPools/hp-1`, hostResourceGroupId: `/subscriptions/${SUB}/resourceGroups/rg-h`, subscriptionIds: [SUB] }, 'local-attach');
  assert.throws(() => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', localExport, {}, { previewConfirmed: true }), /local-attach/);
  assert.throws(() => D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', 'hello', {}, {}), /preview confirmation/);
  const built = D.buildIssueUrl('https://github.com/avd-ops/avd-ops', 'bug', text, { prefixes: ['rg-secret'] }, { previewConfirmed: true });
  assert.match(built.url, /^https:\/\/github\.com\/avd-ops\/avd-ops\/issues\/new/);
  assert.ok(!built.url.includes(SUB));

  const pubExport = D.buildHandoffExport({ ...BASE_CFG, path: 'standard', isLab: false, externalAttachEligible: true }, { hostPoolResourceId: `/subscriptions/${SUB}/resourceGroups/rg-h/providers/Microsoft.DesktopVirtualization/hostPools/hp-1`, hostResourceGroupId: `/subscriptions/${SUB}/resourceGroups/rg-h`, subscriptionIds: [SUB] }, 'public-redacted');
  assert.equal(pubExport.exportMode, 'public-redacted');
  assert.equal(pubExport.externalAttachEligible, false);
  assert.ok(!JSON.stringify(pubExport.outputs).includes(SUB));
});
