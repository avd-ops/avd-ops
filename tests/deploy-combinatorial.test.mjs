// Tier 1 combinatorial parameter-binding suite for FederalAVD deploy-core.js (SPEC.md section 3).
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

const configSchema = JSON.parse(readFileSync(join(root, 'site/deploy/deploy-config.schema.json'), 'utf8'));
const retailSnapshot = JSON.parse(readFileSync(join(root, 'site/deploy/retail-prices.snapshot.json'), 'utf8'));
const fullParamSnapshot = JSON.parse(
  readFileSync(join(root, 'tests/deploy/fixtures/federalavd-template-params.snapshot.json'), 'utf8')
);
const legalityTable = JSON.parse(
  readFileSync(join(root, 'tests/deploy/fixtures/combinatorial-legality.json'), 'utf8')
);

const SUB = '11111111-1111-1111-1111-111111111111';
const TENANT = '22222222-2222-2222-2222-222222222222';
const VNET_ID = `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1`;
const SNET_ID = `${VNET_ID}/subnets/snet-hp`;
const LA_ID = `/subscriptions/${SUB}/resourceGroups/rg-ops/providers/Microsoft.OperationalInsights/workspaces/law-1`;

const STAGE_TO_TEMPLATE_KEY = {
  networking: 'networking',
  sharedServices: 'sharedServices',
  poc: 'hostpoolPoc',
  standard: 'hostpool',
  automated: 'automatedHostPool',
};

function isCellDimensionallyLegal(c) {
  if (c.path === 'poc' && c.identitySolution !== 'EntraKerberos-CloudOnly') return false;
  if (c.path === 'automated' && c.cloud === 'usgov') return false;
  if (c.path === 'automated' && c.identitySolution === 'EntraId') return false;
  return true;
}

function buildRawConfigForCell(cell) {
  const path = cell.path || 'standard';
  const cloud = cell.cloud || 'commercial';
  const reuse = cell.reuseExisting || 'all-off';
  const netMode = cell.networkingMode || 'nat';
  const reuseKv = reuse === 'all-on' || reuse === 'kv-only';
  const reuseLa = reuse === 'all-on' || reuse === 'la-only';
  const reuseVnet = reuse === 'all-on' || reuse === 'vnet-only';

  const deployNetworking = path === 'poc' ? false : netMode !== 'existing' && !reuseVnet;
  const deploySharedServices = path === 'poc' ? false : Boolean(cell.sharedServices);
  const defaultRouting = netMode === 'existing' ? 'default' : netMode;

  let keyManagementDisks = 'PlatformManaged';
  let fslogixKeyManagementStorage = 'PlatformManaged';
  if (cell.keyManagement === 'CustomerManagedHSM') {
    keyManagementDisks = 'CustomerManagedHSM';
    fslogixKeyManagementStorage = 'CustomerManagedHSM';
  } else if (cell.keyManagement === 'CustomerManaged') {
    fslogixKeyManagementStorage = 'CustomerManaged';
    keyManagementDisks = path === 'poc' ? 'PlatformManaged' : 'CustomerManaged';
  } else if (path === 'automated') {
    keyManagementDisks = 'CustomerManaged';
  }

  const raw = {
    schema: 'deploy-config/v1',
    federalAvdRef: D.PINNED_SHA,
    labRunId: 'lab-20261224-01',
    path,
    cloud,
    location: cloud === 'usgov' ? 'usgovvirginia' : 'eastus2',
    tenantId: TENANT,
    approvedSubscriptions: [SUB],
    targetSubscriptionId: SUB,
    identifier: 'avdlab',
    virtualMachineNamePrefix: 'avdsh',
    identitySolution: cell.identitySolution || 'EntraKerberos-CloudOnly',
    isLab: true,
    teardownDeadlineUtc: '2027-01-15T00:00:00Z',
    horizonDays: 31,
    sessionHostCount: 1,
    virtualMachineSize: 'Standard_D4ads_v5',
    deployNetworking,
    defaultRouting,
    deploySharedServices,
    deployFSLogixStorage: true,
    storageBackend: cell.storageBackend || 'azureFiles',
    enableMonitoring: true,
    reuseExistingKeyVault: reuseKv,
    reuseExistingLogAnalyticsWorkspace: reuseLa,
    keyVaultEnablePurgeProtection: reuseKv ? true : false,
    keyVaultRetentionInDays: 90,
    keyManagementDisks,
    fslogixKeyManagementStorage,
    enableVmAutoShutdown: true,
    externalAttachEligible: true,
  };

  if (defaultRouting === 'nva') raw.nvaIpAddress = '10.0.0.4';
  if (!deployNetworking && path !== 'poc') {
    raw.existingVnetResourceId = VNET_ID;
    raw.existingSubnetResourceId = SNET_ID;
  }
  if (reuseLa) raw.existingLogAnalyticsWorkspaceResourceId = LA_ID;
  if (cell.overrides && typeof cell.overrides === 'object') {
    for (const [k, v] of Object.entries(cell.overrides)) {
      if (v === null) delete raw[k];
      else raw[k] = v;
    }
  }
  return raw;
}

// Lightweight Draft 2020-12 subset validator matching deploy-config.schema.json.
function resolveSchemaRef(node, rootSchema) {
  if (node && typeof node === 'object' && typeof node.$ref === 'string' && node.$ref.startsWith('#/$defs/')) {
    return rootSchema.$defs[node.$ref.slice('#/$defs/'.length)];
  }
  return node;
}

function validateSchemaNode(val, rawSchema, rootSchema, path, errors) {
  const s = resolveSchemaRef(rawSchema, rootSchema);
  if (!s || typeof s !== 'object') return;
  if (Object.hasOwn(s, 'const') && val !== s.const) {
    errors.push(`${path}: expected const ${JSON.stringify(s.const)}, got ${JSON.stringify(val)}`);
  }
  if (Array.isArray(s.enum) && !s.enum.includes(val)) {
    errors.push(`${path}: value ${JSON.stringify(val)} not in enum [${s.enum.join(', ')}]`);
  }
  if (s.type === 'string') {
    if (typeof val !== 'string') {
      errors.push(`${path}: expected string`);
      return;
    }
  } else if (s.type === 'boolean') {
    if (typeof val !== 'boolean') errors.push(`${path}: expected boolean`);
  } else if (s.type === 'integer' || s.type === 'number') {
    if (typeof val !== 'number' || !Number.isFinite(val)) {
      errors.push(`${path}: expected number`);
      return;
    }
    if (s.type === 'integer' && !Number.isInteger(val)) errors.push(`${path}: expected integer`);
    if (typeof s.minimum === 'number' && val < s.minimum) errors.push(`${path}: ${val} < minimum ${s.minimum}`);
    if (typeof s.exclusiveMinimum === 'number' && val <= s.exclusiveMinimum) {
      errors.push(`${path}: ${val} <= exclusiveMinimum ${s.exclusiveMinimum}`);
    }
    if (typeof s.maximum === 'number' && val > s.maximum) errors.push(`${path}: ${val} > maximum ${s.maximum}`);
  } else if (s.type === 'array') {
    if (!Array.isArray(val)) {
      errors.push(`${path}: expected array`);
      return;
    }
    if (Array.isArray(val)) {
      if (typeof s.minItems === 'number' && val.length < s.minItems) errors.push(`${path}: len < minItems`);
      if (typeof s.maxItems === 'number' && val.length > s.maxItems) errors.push(`${path}: len > maxItems`);
      if (s.uniqueItems === true) {
        const seen = new Set(val.map((item) => JSON.stringify(item)));
        if (seen.size !== val.length) errors.push(`${path}: duplicate item violates uniqueItems`);
      }
      if (s.items) {
        val.forEach((item, idx) => validateSchemaNode(item, s.items, rootSchema, `${path}[${idx}]`, errors));
      }
    }
  } else if (s.type === 'object') {
    if (!val || typeof val !== 'object' || Array.isArray(val)) {
      errors.push(`${path}: expected object`);
      return;
    }
  }
  if (typeof val === 'string') {
    if (typeof s.minLength === 'number' && val.length < s.minLength) {
      errors.push(`${path}: length ${val.length} < minLength ${s.minLength}`);
    }
    if (typeof s.maxLength === 'number' && val.length > s.maxLength) {
      errors.push(`${path}: length ${val.length} > maxLength ${s.maxLength}`);
    }
    if (typeof s.pattern === 'string' && !new RegExp(s.pattern).test(val)) {
      errors.push(`${path}: does not match pattern ${s.pattern}`);
    }
  }
  if (Array.isArray(val)) {
    if (typeof s.minItems === 'number' && val.length < s.minItems) errors.push(`${path}: len < minItems`);
    if (typeof s.maxItems === 'number' && val.length > s.maxItems) errors.push(`${path}: len > maxItems`);
    if (s.uniqueItems === true) {
      const seen = new Set(val.map((item) => JSON.stringify(item)));
      if (seen.size !== val.length) errors.push(`${path}: duplicate item violates uniqueItems`);
    }
    if (s.items) {
      val.forEach((item, idx) => validateSchemaNode(item, s.items, rootSchema, `${path}[${idx}]`, errors));
    }
  }
  if (val && typeof val === 'object' && !Array.isArray(val)) {
    const keys = Object.keys(val);
    if (typeof s.maxProperties === 'number' && keys.length > s.maxProperties) {
      errors.push(`${path}: property count > maxProperties`);
    }
    if (Array.isArray(s.required)) {
      for (const req of s.required) {
        if (!Object.hasOwn(val, req)) errors.push(`${path}: missing required property "${req}"`);
      }
    }
    if (s.propertyNames && typeof s.propertyNames === 'object') {
      for (const k of keys) {
        validateSchemaNode(k, s.propertyNames, rootSchema, `${path}.<key:${k}>`, errors);
      }
    }
    const props = s.properties || null;
    for (const k of keys) {
      if (props && Object.hasOwn(props, k)) {
        validateSchemaNode(val[k], props[k], rootSchema, `${path}.${k}`, errors);
      } else if (s.additionalProperties === false) {
        errors.push(`${path}: unexpected property "${k}"`);
      } else if (s.additionalProperties && typeof s.additionalProperties === 'object') {
        validateSchemaNode(val[k], s.additionalProperties, rootSchema, `${path}.${k}`, errors);
      }
    }
  }
  if (s.not) {
    const subErr = [];
    validateSchemaNode(val, s.not, rootSchema, path, subErr);
    if (subErr.length === 0) errors.push(`${path}: matched forbidden "not" subschema`);
  }
  if (s.if && typeof s.if === 'object') {
    const condErr = [];
    validateSchemaNode(val, s.if, rootSchema, path, condErr);
    if (condErr.length === 0 && s.then) {
      validateSchemaNode(val, s.then, rootSchema, path, errors);
    } else if (condErr.length > 0 && s.else) {
      validateSchemaNode(val, s.else, rootSchema, path, errors);
    }
  }
  if (Array.isArray(s.allOf)) {
    for (const branch of s.allOf) validateSchemaNode(val, branch, rootSchema, path, errors);
  }
}

function assertDeployConfigSchemaValid(cfg) {
  const errors = [];
  validateSchemaNode(cfg, configSchema, configSchema, '$', errors);
  if (errors.length > 0) throw new Error(`deploy-config/v1 schema errors: ${errors.join('; ')}`);
}

function validateParametersAgainstTemplateSnapshot(stage, paramsDoc, tplSnap, activeSecrets) {
  const lowerMap = new Map();
  for (const [k, v] of Object.entries(tplSnap.parameters)) {
    lowerMap.set(k.toLowerCase(), { canonicalName: k, spec: v });
  }

  const emitted = paramsDoc && paramsDoc.parameters ? paramsDoc.parameters : {};
  const emittedLower = new Map();

  for (const [k, entry] of Object.entries(emitted)) {
    const low = k.toLowerCase();
    emittedLower.set(low, entry);
    const match = lowerMap.get(low);
    if (!match) {
      throw new Error(`stage ${stage}: unexpected parameter "${k}" not in ${tplSnap.path}`);
    }
    const spec = match.spec;
    if (spec.secureString || spec.type.toLowerCase() === 'securestring') {
      throw new Error(`stage ${stage}: secureString parameter "${k}" leaked into .parameters.json`);
    }

    const val = entry.value;
    const expectedType = spec.type.toLowerCase();
    if (expectedType === 'string') {
      if (typeof val !== 'string') throw new Error(`stage ${stage}.${k}: expected string, got ${typeof val}`);
      if (typeof spec.minLength === 'number' && val.length < spec.minLength) {
        throw new Error(`stage ${stage}.${k}: length ${val.length} < minLength ${spec.minLength}`);
      }
      if (typeof spec.maxLength === 'number' && val.length > spec.maxLength) {
        throw new Error(`stage ${stage}.${k}: length ${val.length} > maxLength ${spec.maxLength}`);
      }
    } else if (expectedType === 'int') {
      if (!Number.isInteger(val)) throw new Error(`stage ${stage}.${k}: expected int`);
      if (typeof spec.minValue === 'number' && val < spec.minValue) {
        throw new Error(`stage ${stage}.${k}: ${val} < minValue ${spec.minValue}`);
      }
      if (typeof spec.maxValue === 'number' && val > spec.maxValue) {
        throw new Error(`stage ${stage}.${k}: ${val} > maxValue ${spec.maxValue}`);
      }
    } else if (expectedType === 'bool') {
      if (typeof val !== 'boolean') throw new Error(`stage ${stage}.${k}: expected bool`);
    } else if (expectedType === 'array') {
      if (!Array.isArray(val)) throw new Error(`stage ${stage}.${k}: expected array`);
    } else if (expectedType === 'object') {
      if (!val || typeof val !== 'object' || Array.isArray(val)) throw new Error(`stage ${stage}.${k}: expected object`);
    }

    if (Array.isArray(spec.allowedValues) && !spec.allowedValues.includes(val)) {
      throw new Error(
        `stage ${stage}.${k}: value ${JSON.stringify(val)} not in template allowedValues [${spec.allowedValues.join(', ')}]`
      );
    }
  }

  for (const reqName of tplSnap.requiredParams || []) {
    const spec = tplSnap.parameters[reqName];
    if (spec && spec.secureString) continue;
    if (!emittedLower.has(reqName.toLowerCase())) {
      throw new Error(`stage ${stage}: missing required non-secureString parameter "${reqName}"`);
    }
  }

  const tagsEntry = emittedLower.get('tags');
  if (!tagsEntry) throw new Error(`stage ${stage}: missing tags parameter`);
  if (tplSnap.tagParamShape === 'flat') {
    if (Object.hasOwn(tagsEntry.value, 'Microsoft.Resources/resourceGroups')) {
      throw new Error(`stage ${stage}: expected flat tags, got scoped-resourceGroups`);
    }
    if (typeof tagsEntry.value['avdops-lab-run'] !== 'string') {
      throw new Error(`stage ${stage}: flat tags missing avdops-lab-run`);
    }
  } else if (tplSnap.tagParamShape === 'scoped-resourceGroups') {
    const scoped = tagsEntry.value['Microsoft.Resources/resourceGroups'];
    if (!scoped || typeof scoped !== 'object' || typeof scoped['avdops-lab-run'] !== 'string') {
      throw new Error(`stage ${stage}: expected scoped-resourceGroups tags`);
    }
  } else {
    throw new Error(`stage ${stage}: unknown tagParamShape "${tplSnap.tagParamShape}"`);
  }

  for (const secName of activeSecrets) {
    const secMatch = lowerMap.get(secName.toLowerCase());
    if (!secMatch || !secMatch.spec.secureString || secMatch.spec.type.toLowerCase() !== 'securestring') {
      throw new Error(`stage ${stage}: active secureString "${secName}" missing or non-securestring in ${tplSnap.path}`);
    }
  }
}

function evaluateLegalCell(cell) {
  const rawCfg = buildRawConfigForCell(cell);
  const deployCfg = D.buildDeployConfig(rawCfg);
  assertDeployConfigSchemaValid(deployCfg);

  const est = D.estimateCost(deployCfg, retailSnapshot, {
    now: '2026-12-24T05:00:00Z',
    informedConsentChecked: true,
  });
  if (est.schema !== 'written-cost-estimate/v2') {
    throw new Error(`expected written-cost-estimate/v2, got ${est.schema}`);
  }
  if (!Number.isFinite(est.totalCeilingUsd) || est.horizonDays !== deployCfg.horizonDays) {
    throw new Error('invalid estimateCost totalCeilingUsd or horizonDays');
  }

  const stages = [];
  if (deployCfg.path !== 'poc') {
    if (deployCfg.deployNetworking) stages.push('networking');
    if (deployCfg.deploySharedServices) stages.push('sharedServices');
  }
  stages.push(deployCfg.path);

  const paramInputCfg = {
    ...deployCfg,
    ...(deployCfg.path !== 'poc' && deployCfg.deployNetworking ? { virtualMachineSubnetResourceId: SNET_ID } : {}),
  };

  for (const stage of stages) {
    const doc = D.buildParametersJson(stage, paramInputCfg);
    const tplSnap = fullParamSnapshot.templates[STAGE_TO_TEMPLATE_KEY[stage]];
    const activeSecrets = D.activeSecureStrings(stage, deployCfg);
    validateParametersAgainstTemplateSnapshot(stage, doc, tplSnap, activeSecrets);
    if (cell.expectedMappedCleanupPolicy && stage === 'automated') {
      const actual = doc.parameters.failedSessionHostCleanupPolicy?.value;
      if (actual !== cell.expectedMappedCleanupPolicy) {
        throw new Error(`expected mapped cleanup policy "${cell.expectedMappedCleanupPolicy}", got "${actual}"`);
      }
    }
  }
}

function evaluateNegativeCell(neg) {
  const base = buildRawConfigForCell({
    path: 'standard',
    cloud: 'commercial',
    identitySolution: 'EntraKerberos-CloudOnly',
    networkingMode: 'nat',
    sharedServices: true,
    storageBackend: 'azureFiles',
    keyManagement: 'PlatformManaged',
    reuseExisting: 'all-off',
  });
  if (neg.overrides) {
    for (const [k, v] of Object.entries(neg.overrides)) {
      if (v === null) delete base[k];
      else base[k] = v;
    }
  }

  const assertRejects = (fn, label) => {
    let threw = false;
    try {
      fn();
    } catch (err) {
      if (!err || !String(err.message || '').trim()) {
        throw new Error(`${label} threw empty error`);
      }
      threw = true;
    }
    if (!threw) throw new Error(`expected rejection in ${label} (${neg.rule})`);
  };

  if (neg.target === 'config') {
    assertRejects(() => D.buildDeployConfig(base), 'buildDeployConfig');
  } else if (neg.target === 'schema') {
    assertRejects(() => assertDeployConfigSchemaValid(base), 'deploy-config.schema.json');
  } else if (neg.target === 'params') {
    assertRejects(() => D.buildParametersJson(neg.stage, base), `buildParametersJson(${neg.stage})`);
  } else if (neg.target === 'config-and-params') {
    assertRejects(() => D.buildDeployConfig(base), 'buildDeployConfig');
    assertRejects(() => D.buildParametersJson(neg.stage, base), `buildParametersJson(${neg.stage})`);
  } else if (neg.target === 'params-doc') {
    const doc = D.buildParametersJson(neg.stage, { ...base, virtualMachineSubnetResourceId: SNET_ID });
    doc.parameters[neg.injectedSecretParam] = { value: 'leaked-secret' };
    assertRejects(
      () => D.validateParametersJson(doc, [...Object.keys(doc.parameters)], [neg.injectedSecretParam]),
      'validateParametersJson'
    );
  } else {
    throw new Error(`unknown negative target "${neg.target}"`);
  }
}

function runAggregatedMatrix(legalCells, negativeCells, evalLegal = evaluateLegalCell, evalNeg = evaluateNegativeCell) {
  const failures = [];
  for (const cell of legalCells) {
    try {
      evalLegal(cell);
    } catch (err) {
      failures.push(`${cell.cellId}: ${err.message}`);
    }
  }
  for (const neg of negativeCells) {
    try {
      evalNeg(neg);
    } catch (err) {
      failures.push(`${neg.cellId}: ${err.message}`);
    }
  }
  return failures;
}

test('combinatorial-legality.json achieves 100% pairwise coverage across all legal dimension pairs', () => {
  const dims = legalityTable.dimensions;
  const dimKeys = Object.keys(dims);
  const allLegal = [];
  const walk = (idx, cur) => {
    if (idx === dimKeys.length) {
      if (isCellDimensionallyLegal(cur)) allLegal.push({ ...cur });
      return;
    }
    for (const v of dims[dimKeys[idx]]) {
      cur[dimKeys[idx]] = v;
      walk(idx + 1, cur);
    }
  };
  walk(0, {});

  const expectedPairs = new Set();
  for (let i = 0; i < dimKeys.length; i++) {
    for (let j = i + 1; j < dimKeys.length; j++) {
      for (const c of allLegal) expectedPairs.add(`${dimKeys[i]}=${c[dimKeys[i]]}|${dimKeys[j]}=${c[dimKeys[j]]}`);
    }
  }

  const coveredPairs = new Set();
  for (const cell of legalityTable.pairwiseCells) {
    assert.equal(isCellDimensionallyLegal(cell), true, `illegal pairwise cell ${cell.cellId}`);
    for (let i = 0; i < dimKeys.length; i++) {
      for (let j = i + 1; j < dimKeys.length; j++) {
        coveredPairs.add(`${dimKeys[i]}=${cell[dimKeys[i]]}|${dimKeys[j]}=${cell[dimKeys[j]]}`);
      }
    }
  }

  for (const pair of expectedPairs) {
    assert.equal(coveredPairs.has(pair), true, `missing pairwise pair: ${pair}`);
  }
});

test('single-loop aggregator collects and reports all failing cell IDs deterministically', () => {
  const sample = [
    { cellId: 'cell-ok' },
    { cellId: 'cell-bad-1' },
    { cellId: 'cell-bad-2' },
  ];
  const failures = runAggregatedMatrix(
    sample,
    [],
    (c) => {
      if (c.cellId.startsWith('cell-bad')) throw new Error(`forced failure for ${c.cellId}`);
    },
    () => {}
  );
  assert.equal(failures.length, 2);
  assert.match(failures.join('\n'), /cell-bad-1: forced failure for cell-bad-1/);
  assert.match(failures.join('\n'), /cell-bad-2: forced failure for cell-bad-2/);
});

test('Tier 1 combinatorial matrix binds parameters strictly against federalavd-template-params.snapshot.json', () => {
  const allLegal = [
    ...legalityTable.pairwiseCells,
    ...legalityTable.boundaryChecks,
    ...legalityTable.namedHighRiskCells,
  ];
  const allNegative = legalityTable.negativeCells;

  const failures = runAggregatedMatrix(allLegal, allNegative);
  assert.equal(failures.length, 0, `Combinatorial failures (${failures.length}):\n${failures.join('\n')}`);
});

test('Phase 2 recursive schema validation enforces isLab 45-tag cap, tagKeyAscii, namingConvention, and archive usageAssumptions', () => {
  const base = buildRawConfigForCell({
    path: 'standard',
    cloud: 'commercial',
    identitySolution: 'EntraKerberos-CloudOnly',
    networkingMode: 'nat',
    sharedServices: true,
    storageBackend: 'azureFiles',
    keyManagement: 'PlatformManaged',
    reuseExisting: 'all-off',
  });
  const makeTags = (count) => {
    const t = {};
    for (let i = 0; i < count; i++) t[`tag_${i}`] = `val_${i}`;
    return t;
  };

  assertDeployConfigSchemaValid({
    ...base,
    schema: 'deploy-config/v2',
    tags: makeTags(45),
    requiredTagKeys: ['owner', 'costCenter'],
    namingConvention: {
      components: ['resourceType', 'workload', 'purpose', 'location'],
      delimiter: '-',
      workload: 'avd',
      resourceTypeCodes: { hostPools: 'hp' },
    },
    resourceGroupOverrides: { vnetResourceGroupName: 'rg-net-01' },
    monitoringSubscriptionId: SUB,
    privateDnsZonesSubscriptionId: SUB,
    readOnlyPlatformSubscriptions: ['33333333-3333-3333-3333-333333333333'],
    auditRetentionDays: 31,
    usageAssumptions: {
      logAnalyticsArchiveRestoreGb: 12.5,
      logAnalyticsArchiveSearchGb: 25,
    },
  });

  assert.throws(() => assertDeployConfigSchemaValid({ ...base, isLab: true, tags: makeTags(46) }), /maxProperties/);
  assertDeployConfigSchemaValid({
    ...base,
    schema: 'deploy-config/v2',
    isLab: false,
    externalAttachEligible: false,
    keyVaultEnablePurgeProtection: true,
    tags: makeTags(50),
  });
  assert.throws(
    () => assertDeployConfigSchemaValid({
      ...base,
      isLab: false,
      externalAttachEligible: false,
      keyVaultEnablePurgeProtection: true,
      tags: makeTags(51),
    }),
    /maxProperties/
  );
  assert.throws(() => assertDeployConfigSchemaValid({ ...base, tags: { 'bad/key': 'ok' } }), /pattern/);
  assert.throws(
    () => assertDeployConfigSchemaValid({ ...base, namingConvention: { resourceTypeCodes: { unknownType: 'xx' } } }),
    /enum/
  );
  assert.throws(
    () => assertDeployConfigSchemaValid({ ...base, namingConvention: { components: ['resourceType'] } }),
    /minItems/
  );

  // deploy-config/v2 schema rules for CustomerManaged and sessionHostVmApplications
  const vmAppValid = {
    packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/1.2.3`,
    order: 1,
    treatFailureAsDeploymentFailure: true,
  };
  assertDeployConfigSchemaValid({
    ...base,
    schema: 'deploy-config/v2',
    path: 'automated',
    cloud: 'commercial',
    identitySolution: 'EntraKerberos-CloudOnly',
    keyManagementDisks: 'CustomerManaged',
    sessionHostVmApplications: [vmAppValid],
  });
  assert.throws(
    () => assertDeployConfigSchemaValid({
      ...base,
      schema: 'deploy-config/v2',
      path: 'standard',
      sessionHostVmApplications: [vmAppValid],
    }),
    /maxItems/
  );
  assert.throws(
    () => assertDeployConfigSchemaValid({
      ...base,
      schema: 'deploy-config/v2',
      path: 'automated',
      cloud: 'commercial',
      keyManagementDisks: 'CustomerManaged',
      sessionHostVmApplications: [{ ...vmAppValid, packageReferenceId: `/subscriptions/${SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute/galleries/gal1/applications/app1/versions/latest` }],
    }),
    /pattern/
  );

  const autoCellEst = D.estimateCost(
    D.buildDeployConfig(buildRawConfigForCell({
      path: 'automated',
      cloud: 'commercial',
      identitySolution: 'EntraKerberos-CloudOnly',
      networkingMode: 'nat',
      sharedServices: true,
      storageBackend: 'azureFiles',
      keyManagement: 'CustomerManaged',
      reuseExisting: 'all-off',
    })),
    retailSnapshot,
    { now: '2026-12-24T05:00:00Z', informedConsentChecked: true }
  );
  assert.equal(autoCellEst.lines.find((l) => l.key === 'helperVm:Standard_D2ads_v5').qty, 1);
  assert.equal(autoCellEst.lines.find((l) => l.key === 'disk:P10_LRS').qty, 2);
  assert.equal(autoCellEst.lines.find((l) => l.key === 'logAnalytics:PerGB2018').qty, 15.5);
  assert.equal(autoCellEst.hsmOverrunUsd, 0);

  // deploymentVirtualMachineSize override + virtualMachineSize forwarding parity
  assertDeployConfigSchemaValid({
    ...base,
    schema: 'deploy-config/v2',
    path: 'automated',
    cloud: 'commercial',
    location: 'centralus',
    identitySolution: 'EntraKerberos-CloudOnly',
    keyManagementDisks: 'CustomerManaged',
    virtualMachineSize: 'Standard_D2as_v6',
    deploymentVirtualMachineSize: 'Standard_D2ds_v5',
  });
  assert.throws(
    () => assertDeployConfigSchemaValid({
      ...base,
      schema: 'deploy-config/v2',
      path: 'poc',
      deploymentVirtualMachineSize: 'Standard_D2ds_v5',
    }),
    /not/i
  );
  const autoD2dsCfg = D.buildDeployConfig({
    ...buildRawConfigForCell({
      path: 'automated',
      cloud: 'commercial',
      identitySolution: 'EntraKerberos-CloudOnly',
      networkingMode: 'nat',
      sharedServices: true,
      storageBackend: 'azureFiles',
      keyManagement: 'CustomerManaged',
      reuseExisting: 'all-off',
    }),
    location: 'centralus',
    existingSubnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-1`,
    virtualMachineSize: 'Standard_D2as_v6',
    deploymentVirtualMachineSize: 'Standard_D2ds_v5',
  });
  const autoD2dsEst = D.estimateCost(autoD2dsCfg, retailSnapshot, { now: '2026-12-28T17:00:00Z', informedConsentChecked: true });
  const helperD2dsLine = autoD2dsEst.lines.find((l) => l.key === 'helperVm:Standard_D2ds_v5');
  assert.equal(helperD2dsLine.qty, 1);
  assert.equal(helperD2dsLine.unitPrice, 0.22);
  const autoD2dsParams = D.buildParametersJson('automated', autoD2dsCfg, {});
  assert.equal(autoD2dsParams.parameters.deploymentVirtualMachineSize.value, 'Standard_D2ds_v5');
  assert.equal(autoD2dsParams.parameters.virtualMachineSize.value, 'Standard_D2as_v6');
  const stdB2sCfg = D.buildDeployConfig({
    ...buildRawConfigForCell({
      path: 'standard',
      cloud: 'commercial',
      identitySolution: 'EntraKerberos-CloudOnly',
      networkingMode: 'nat',
      sharedServices: true,
      storageBackend: 'azureFiles',
      keyManagement: 'PlatformManaged',
      reuseExisting: 'all-off',
    }),
    location: 'eastus2',
    existingSubnetResourceId: `/subscriptions/${SUB}/resourceGroups/rg-net/providers/Microsoft.Network/virtualNetworks/vnet-1/subnets/snet-1`,
    enableHelperVm: true,
    virtualMachineSize: 'Standard_D2as_v6',
    deploymentVirtualMachineSize: 'Standard_B2s',
  });
  const stdB2sParams = D.buildParametersJson('standard', stdB2sCfg, {});
  assert.equal(stdB2sParams.parameters.deploymentVmSize.value, 'Standard_B2s');
  assert.equal(stdB2sParams.parameters.virtualMachineSize.value, 'Standard_D2as_v6');
  assert.equal('deploymentVirtualMachineSize' in stdB2sParams.parameters, false);
  assert.throws(
    () => D.buildParametersJson('poc', { ...base, path: 'poc', deploymentVirtualMachineSize: 'Standard_D2ds_v5' }, {}),
    /not supported for path "poc"/
  );

  const elseSchema = {
    type: 'object',
    if: { properties: { mode: { const: 'a' } }, required: ['mode'] },
    then: { properties: { x: { type: 'integer', minimum: 1 } }, required: ['x'] },
    else: { properties: { y: { type: 'string', minLength: 2 } }, required: ['y'] },
  };
  const elseErrs = [];
  validateSchemaNode({ mode: 'b', y: 'z' }, elseSchema, elseSchema, '$', elseErrs);
  assert.equal(elseErrs.length, 1);
  assert.match(elseErrs[0], /minLength/);
});
