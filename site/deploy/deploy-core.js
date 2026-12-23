/* avd-ops FederalAVD paste-back deployment stepper core v1.0.0: deploy-core.js.
 * Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT.
 *
 * Wraps the immutable Portal Engine v1.2.0 modules (core.js, blocks.js, runin.js, statelines.js, redact.js)
 * with zero network access, zero DOM innerHTML, zero localStorage, and zero probe.js dependency.
 * Implements ADR 0064 and docs/federalavd-deploy-stepper-spec.md.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(
      require('../assets/engine/core.js'),
      require('../assets/engine/blocks.js'),
      require('../assets/engine/runin.js'),
      require('../assets/engine/statelines.js'),
      require('../assets/engine/redact.js')
    );
  } else {
    const e = root.AvdOpsEngine;
    root.AvdOpsDeployCore = factory(e.core, e.blocks, e.runin, e.statelines, e.redact);
  }
})(typeof self !== 'undefined' ? self : this, function (core, blocks, runin, statelines, redact) {
  'use strict';

  const FEDERALAVD_REPO_URL = 'https://github.com/Azure/FederalAVD';
  const PINNED_SHA = '83fd7b29e25311a0761f48c06b45209946de55cf';
  const SENTINEL_MARKER = 'AVDOPS-STATE';
  const WRAPPER_ECHO_PREFIX = "$sOpen = '<<<' + 'AVDOPS-STATE '";
  const MAX_JSON_BYTES = 524288;
  const MAX_JSON_DEPTH = 12;

  const PATTERNS = {
    sha40: /^[0-9a-f]{40}$/i,
    guid: /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,
    keyVaultName: /^[a-zA-Z0-9-]{3,24}$/,
    secretName: /^[a-zA-Z0-9-]{1,127}$/,
    rgName: /^[A-Za-z0-9._()-]{1,90}$/,
    prefix: /^[a-z][a-z0-9-]{1,15}$/i,
    region: /^[a-z0-9]{2,32}$/,
    labRunId: /^[a-zA-Z0-9][a-zA-Z0-9._-]{1,47}$/,
    armResourceId: /^\/subscriptions\/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\/resourceGroups\/[A-Za-z0-9._()-]{1,90}(\/providers\/[^\s'"]+)?$/i,
    vmSize: /^Standard_[A-Za-z0-9_]{2,40}$/,
    policyOrRoleId: /^\/subscriptions\/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}(\/resourceGroups\/[A-Za-z0-9._()-]{1,90})?\/providers\/Microsoft\.Authorization\/(roleAssignments|policyAssignments|policyDefinitions)\/[A-Za-z0-9._-]{1,128}$/i,
  };

  const RAW_GUID_RE = /[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/;
  const PROTO_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
  const CONTROL_RE = /[\u0000-\u001f\u007f]/;

  const PATH_MATRIX = {
    poc: {
      template: 'deployments/hostpoolPoc/hostpoolPoc.json',
      clouds: ['commercial', 'usgov'],
      identitySolutions: ['EntraKerberos-CloudOnly'],
      tagParamShape: 'scoped-resourceGroups',
      supportsNetworkingStep: false,
      supportsSharedServicesStep: false,
      defaultKeyManagementDisks: 'PlatformManaged',
      defaultDeployFSLogixStorage: true,
      defaultEnableMonitoring: false,
    },
    standard: {
      template: 'deployments/hostpools/hostpool.json',
      clouds: ['commercial', 'usgov'],
      identitySolutions: [
        'ActiveDirectoryDomainServices',
        'EntraDomainServices',
        'EntraKerberos-Hybrid',
        'EntraKerberos-CloudOnly',
        'EntraId',
      ],
      tagParamShape: 'scoped-resourceGroups',
      supportsNetworkingStep: true,
      supportsSharedServicesStep: true,
      defaultKeyManagementDisks: 'PlatformManaged',
      defaultDeployFSLogixStorage: false,
      defaultEnableMonitoring: true,
    },
    automated: {
      template: 'deployments/automatedHostPools/automatedHostPool.json',
      clouds: ['commercial'],
      identitySolutions: [
        'ActiveDirectoryDomainServices',
        'EntraDomainServices',
        'EntraKerberos-Hybrid',
        'EntraKerberos-CloudOnly',
      ],
      tagParamShape: 'scoped-resourceGroups',
      supportsNetworkingStep: true,
      supportsSharedServicesStep: true,
      defaultKeyManagementDisks: 'CustomerManagedHSM',
      defaultFailedCleanupPolicy: 'KeepOne',
      defaultDeployFSLogixStorage: true,
      defaultEnableMonitoring: false,
    },
  };

  const STAGE_TEMPLATES = {
    networking: { path: 'deployments/networking/networking.json', tagParamShape: 'flat' },
    sharedServices: { path: 'deployments/sharedServices/sharedServices.json', tagParamShape: 'scoped-resourceGroups' },
    poc: { path: 'deployments/hostpoolPoc/hostpoolPoc.json', tagParamShape: 'scoped-resourceGroups' },
    standard: { path: 'deployments/hostpools/hostpool.json', tagParamShape: 'scoped-resourceGroups' },
    automated: { path: 'deployments/automatedHostPools/automatedHostPool.json', tagParamShape: 'scoped-resourceGroups' },
  };

  function utf8Bytes(s) {
    if (typeof Buffer !== 'undefined') return Buffer.byteLength(s, 'utf8');
    if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(s).length;
    return s.length;
  }

  function checkStrictSha40(sha) {
    const v = String(sha || '');
    if (!blocks.isCommit(v) || !PATTERNS.sha40.test(v)) {
      throw new Error(`Expected an exact 40-character commit SHA; got "${v}".`);
    }
    return v.toLowerCase();
  }

  function checkLocalParamFile(filePath) {
    const v = String(filePath || '');
    if (!v || CONTROL_RE.test(v) || v.startsWith('-') || /(^|[\\/])\.\.([\\/]|$)/.test(v)) {
      throw new Error('Local parameter file path contains disallowed characters, a leading hyphen, or traversal.');
    }
    return v;
  }

  function assertSafeJsonTree(value, depth) {
    if (depth > MAX_JSON_DEPTH) {
      throw new Error(`JSON nesting depth exceeds maximum (${MAX_JSON_DEPTH}).`);
    }
    if (!value || typeof value !== 'object') return;
    if (Array.isArray(value)) {
      for (const item of value) assertSafeJsonTree(item, depth + 1);
      return;
    }
    for (const key of Object.keys(value)) {
      if (PROTO_KEYS.has(key)) throw new Error(`Rejected disallowed JSON key "${key}".`);
      assertSafeJsonTree(value[key], depth + 1);
    }
  }

  function parseJsonSafe(raw, opts) {
    const o = opts || {};
    const maxBytes = typeof o.maxBytes === 'number' ? o.maxBytes : MAX_JSON_BYTES;
    const maxDepth = typeof o.maxDepth === 'number' ? o.maxDepth : MAX_JSON_DEPTH;
    const text = String(raw || '');
    if (utf8Bytes(text) > maxBytes) {
      throw new Error(`JSON input exceeds maximum size (${maxBytes} bytes).`);
    }
    // Check raw JSON keys before JSON.parse so __proto__ cannot be swallowed as the object's prototype.
    if (/"(?:__proto__|constructor|prototype)"\s*:/.test(text)) {
      throw new Error('Rejected disallowed prototype-pollution key in JSON input.');
    }
    const parsed = JSON.parse(text);
    const checkDepth = (val, d) => {
      if (d > maxDepth) throw new Error(`JSON nesting depth exceeds maximum (${maxDepth}).`);
      if (!val || typeof val !== 'object') return;
      if (Array.isArray(val)) {
        for (const item of val) checkDepth(item, d + 1);
      } else {
        for (const k of Object.keys(val)) {
          if (PROTO_KEYS.has(k)) throw new Error(`Rejected disallowed JSON key "${k}".`);
          checkDepth(val[k], d + 1);
        }
      }
    };
    checkDepth(parsed, 1);
    return parsed;
  }

  // Extended secret masking covering quoted passwords with spaces, extra key names, PEM blocks, and hex keys.
  function maskDeploySecrets(input) {
    let count = 0;
    const inc = (rep) => () => { count++; return rep; };
    const keep = (rep) => (all, pre) => { count++; return pre + rep; };
    let text = String(input || '');
    text = text
      .replace(/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g, inc('<secret>'))
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|password|passwd|pwd|apiKey|api_key)["']?\s*[=:]\s*)"([^"\r\n]+)"/gi, (_, pre) => { count++; return `${pre}"<secret>"`; })
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|password|passwd|pwd|apiKey|api_key)["']?\s*[=:]\s*)'([^'\r\n]+)'/gi, (_, pre) => { count++; return `${pre}'<secret>'`; })
      .replace(/((?:connectionString|connection_string)["']?\s*[=:]\s*)["']?[^"'\r\n]+["']?/gi, keep('<secret>'))
      .replace(/(Authorization["']?\s*[:=]\s*["']?(?:Basic|Token|SAS|Digest)\s+)[^\s"',;\}]+/gi, keep('<token>'))
      .replace(/((?:SharedAccessKey|InstrumentationKey|clientSecret|sasToken)["']?\s*[=:]\s*)(?!<)[^\s"',;\}]+/gi, keep('<secret>'))
      .replace(/\b[0-9a-f]{64,}\b/gi, (m) => { count++; return '<secret>'; });
    const base = redact.maskSecrets(text);
    return { text: base.text, count: count + base.count };
  }

  function stripSentinelTokens(s) {
    return String(s || '').replace(/<<<AVDOPS-STATE/g, '[marker-open]').replace(/AVDOPS-STATE>>>/g, '[marker-close]');
  }

  function maskDeep(value) {
    if (typeof value === 'string') return maskDeploySecrets(value).text;
    if (Array.isArray(value)) return value.map(maskDeep);
    if (value && typeof value === 'object') {
      const out = {};
      for (const k of Object.keys(value)) {
        if (!PROTO_KEYS.has(k)) out[k] = maskDeep(value[k]);
      }
      return out;
    }
    return value;
  }

  function normalizeOutputs(raw) {
    const o = raw && typeof raw === 'object' ? raw : {};
    const hostRg = o.hostResourceGroupId || o.hostResouceGroupId || o.sessionHostResourceGroupId || '';
    const vnetId = o.vnetResourceId || o.virtualNetworkResourceId || '';
    const wsId = o.workspaceResourceId || o.avdWorkspaceResourceId || '';
    let subnetIds = [];
    if (Array.isArray(o.subnetResourceIds)) subnetIds = o.subnetResourceIds.slice();
    else if (o.subnetResourceIds && typeof o.subnetResourceIds === 'object') subnetIds = Object.values(o.subnetResourceIds).filter((v) => typeof v === 'string');
    else if (typeof o.sessionHostSubnetResourceId === 'string' && o.sessionHostSubnetResourceId) subnetIds = [o.sessionHostSubnetResourceId];
    return {
      hostPoolResourceId: typeof o.hostPoolResourceId === 'string' ? o.hostPoolResourceId : '',
      workspaceResourceId: typeof wsId === 'string' ? wsId : '',
      hostResourceGroupId: typeof hostRg === 'string' ? hostRg : '',
      vnetResourceId: typeof vnetId === 'string' ? vnetId : '',
      subnetResourceIds: subnetIds,
      logAnalyticsWorkspaceResourceId: typeof o.logAnalyticsWorkspaceResourceId === 'string' ? o.logAnalyticsWorkspaceResourceId : '',
      fslogixLocalProfileStorageAccountResourceIds: Array.isArray(o.fslogixLocalProfileStorageAccountResourceIds) ? o.fslogixLocalProfileStorageAccountResourceIds.slice() : [],
      createdResourceGroups: Array.isArray(o.createdResourceGroups) ? o.createdResourceGroups.slice() : [],
      subscriptionIds: Array.isArray(o.subscriptionIds) ? o.subscriptionIds.slice() : [],
      roleAssignmentIds: Array.isArray(o.roleAssignmentIds) ? o.roleAssignmentIds.slice() : [],
      policyAssignmentIds: Array.isArray(o.policyAssignmentIds) ? o.policyAssignmentIds.slice() : [],
      policyDefinitionIds: Array.isArray(o.policyDefinitionIds) ? o.policyDefinitionIds.slice() : [],
      labRunId: typeof o.labRunId === 'string' ? o.labRunId : '',
    };
  }

  function matchRawError(maskedText) {
    const t = String(maskedText || '');
    const checks = [
      { id: 'quota', re: /QuotaExceeded|OperationNotAllowed.*quota/i, hint: 'Regional vCPU, Public IP, or storage quota reached. Verify totals across all active VM families in Step 2.' },
      { id: 'kv-softdeleted', re: /VaultAlreadyExists|soft-deleted|Recoverable/i, hint: 'A soft-deleted Key Vault or Managed HSM holds this name. Pick a new lab suffix or purge the deleted resource.' },
      { id: 'marketplace-terms', re: /MarketplacePurchaseEligibilityFailed|terms.*not accepted/i, hint: 'Accept Azure Marketplace image terms for this subscription before deploying.' },
      { id: 'rp-unregistered', re: /MissingSubscriptionRegistration|not registered/i, hint: 'Register the required Azure resource provider in Step 2 preflight before deploying.' },
      { id: 'rbac', re: /AuthorizationFailed|does not have authorization/i, hint: 'Confirm your signed-in identity holds Owner or Contributor + User Access Administrator on the target subscription.' },
      { id: 'subnet-cidr', re: /NetcfgInvalidSubnet|InvalidSubnet|not enough.*IP/i, hint: 'Verify subnet CIDR minimums (/26 Bastion, /27 Gateway, /28 ANF) and available IP headroom.' },
      { id: 'auth', re: /Run Connect-AzAccount|AADSTS\d+|token.*expired/i, hint: 'Re-authenticate in your terminal and verify Subscription, Tenant, and Cloud environment match Step 2.' },
    ];
    return checks.filter((c) => c.re.test(t)).map((c) => ({ code: c.id, remediationHint: c.hint }));
  }

  function extractState(rawText, options) {
    const o = options || {};
    const approved = Array.isArray(o.approvedSubscriptions) ? o.approvedSubscriptions.map((s) => String(s).toLowerCase()) : null;
    const text = String(rawText || '');
    if (utf8Bytes(text) > MAX_JSON_BYTES) {
      return { ok: false, error: `Pasted output exceeds maximum size (${MAX_JSON_BYTES} bytes).`, fallbackHints: [] };
    }
    // Extract BEFORE masking so maskSecrets() cannot truncate trailing JSON braces.
    const found = statelines.extract(text, SENTINEL_MARKER, { newlines: 'lf' });
    const valid = [];
    const realParseErrors = [];
    for (const item of found) {
      if (item.parseError) {
        const rawFrag = String(item.raw || '');
        // Suppress echoed-command parseError ONLY when it clearly matches the generated wrapper prefix.
        const isEcho = rawFrag.includes(WRAPPER_ECHO_PREFIX) || /^\s*\+?['"]?\s*AVDOPS-STATE/.test(rawFrag);
        if (!isEcho) {
          realParseErrors.push(maskDeploySecrets(stripSentinelTokens(rawFrag)).text);
        }
        continue;
      }
      // statelines.js ran JSON.parse; re-verify safety from JSON string and reject conflicting blocks.
      try {
        const reserialized = JSON.stringify(item.value);
        const safe = parseJsonSafe(reserialized);
        valid.push(safe);
      } catch (err) {
        realParseErrors.push(maskDeploySecrets(err.message).text);
      }
    }

    if (realParseErrors.length > 0 && valid.length > 0) {
      return { ok: false, error: 'Corrupted earlier state line detected alongside a trailing state line; refusing to drop it silently.', parseErrors: realParseErrors };
    }
    if (valid.length > 1) {
      return { ok: false, error: `Multiple (${valid.length}) state blocks detected; paste a single command output.`, conflictingCount: valid.length };
    }
    if (valid.length === 0) {
      const masked = maskDeploySecrets(stripSentinelTokens(text)).text;
      return {
        ok: false,
        state: null,
        parseErrors: realParseErrors,
        fallbackHints: matchRawError(masked),
        maskedExcerpt: masked.slice(0, 600),
      };
    }

    const rawState = valid[0];
    if (rawState.v !== 1) {
      return { ok: false, error: `Unsupported state schema version: ${String(rawState.v)}.` };
    }
    const allowedStages = new Set(['predeploy', 'networking', 'sharedServices', 'deploy', 'resume', 'cleanup']);
    const allowedStatuses = new Set(['ready', 'notready', 'started', 'succeeded', 'failed', 'whatif']);
    if (!allowedStages.has(rawState.stage) || !allowedStatuses.has(rawState.status)) {
      return { ok: false, error: 'State line carries an unknown stage or status.' };
    }

    const outputs = maskDeep(normalizeOutputs(rawState.outputs));
    if (approved) {
      for (const sid of outputs.subscriptionIds) {
        if (!approved.includes(String(sid).toLowerCase())) {
          return { ok: false, error: `Rejected unapproved subscription ID in pasted state (${sid}).`, rejectedSubscriptionId: sid };
        }
      }
    }

    const errors = (Array.isArray(rawState.errors) ? rawState.errors : []).map((e) => ({
      code: maskDeploySecrets(stripSentinelTokens(e && e.code)).text,
      message: maskDeploySecrets(stripSentinelTokens(e && e.message)).text,
      remediationHint: maskDeploySecrets(stripSentinelTokens(e && e.remediationHint)).text,
      blocking: Boolean(e && e.blocking),
    }));
    const warnings = (Array.isArray(rawState.warnings) ? rawState.warnings : []).map((w) => ({
      code: maskDeploySecrets(stripSentinelTokens(w && w.code)).text,
      message: maskDeploySecrets(stripSentinelTokens(w && w.message)).text,
      remediationHint: maskDeploySecrets(stripSentinelTokens(w && w.remediationHint)).text,
    }));

    return {
      ok: true,
      state: {
        v: 1,
        stage: rawState.stage,
        status: rawState.status,
        path: ['poc', 'standard', 'automated'].includes(rawState.path) ? rawState.path : null,
        cloud: ['commercial', 'usgov'].includes(rawState.cloud) ? rawState.cloud : null,
        templateRef: typeof rawState.templateRef === 'string' && PATTERNS.sha40.test(rawState.templateRef) ? rawState.templateRef.toLowerCase() : 'unknown',
        outputs,
        errors,
        warnings,
      },
      clearPasteBuffer: true,
    };
  }

  function parseIntake(rawText) {
    const parsed = parseJsonSafe(rawText);
    const masked = maskDeep(parsed);
    const out = {};
    if (masked.cloud === 'commercial' || masked.cloud === 'usgov') out.cloud = masked.cloud;
    if (['poc', 'standard', 'automated'].includes(masked.path)) out.path = masked.path;
    if (PATH_MATRIX.standard.identitySolutions.includes(masked.identitySolution)) out.identitySolution = masked.identitySolution;
    if (typeof masked.location === 'string' && PATTERNS.region.test(masked.location)) out.location = masked.location;
    if (typeof masked.existingVnetResourceId === 'string' && PATTERNS.armResourceId.test(masked.existingVnetResourceId)) out.existingVnetResourceId = masked.existingVnetResourceId;
    if (typeof masked.virtualMachineSize === 'string' && PATTERNS.vmSize.test(masked.virtualMachineSize)) out.virtualMachineSize = masked.virtualMachineSize;
    if (Number.isInteger(masked.sessionHostCount) && masked.sessionHostCount >= 1 && masked.sessionHostCount <= 500) out.sessionHostCount = masked.sessionHostCount;
    return out;
  }

  function assertNoArmExpressionDeep(val, keyPath) {
    if (typeof val === 'string') {
      if (val.trimStart().startsWith('[')) {
        throw new Error(`ARM expression rejected at "${keyPath}".`);
      }
      return;
    }
    if (Array.isArray(val)) {
      val.forEach((item, i) => assertNoArmExpressionDeep(item, `${keyPath}[${i}]`));
      return;
    }
    if (val && typeof val === 'object') {
      if (Object.prototype.hasOwnProperty.call(val, 'reference')) {
        throw new Error(`Key Vault reference object rejected inside .parameters.json at "${keyPath}".`);
      }
      for (const k of Object.keys(val)) {
        if (PROTO_KEYS.has(k)) throw new Error(`Rejected disallowed key "${k}" at "${keyPath}".`);
        assertNoArmExpressionDeep(val[k], `${keyPath}.${k}`);
      }
    }
  }

  function activeSecureStrings(stage, config) {
    const cfg = config || {};
    if (stage === 'networking') return [];
    if (stage === 'poc') return ['virtualMachineAdminUserName', 'virtualMachineAdminPassword'];
    const out = [];
    if (stage === 'sharedServices') {
      if (cfg.enableHelperVm) out.push('virtualMachineAdminUserName', 'virtualMachineAdminPassword');
      if (cfg.domainJoinOperations) out.push('domainJoinUserPrincipalName', 'domainJoinUserPassword');
      return out;
    }
    if (stage === 'standard' || stage === 'automated') {
      if (cfg.createSessionHosts !== false || cfg.enableHelperVm) {
        out.push('virtualMachineAdminUserName', 'virtualMachineAdminPassword');
      }
      if (['ActiveDirectoryDomainServices', 'EntraDomainServices', 'EntraKerberos-Hybrid'].includes(cfg.identitySolution)) {
        out.push('domainJoinUserPrincipalName', 'domainJoinUserPassword');
      }
    }
    return out;
  }

  function validateParametersJson(doc, allowedParamNames, secureParamNames) {
    if (!doc || typeof doc !== 'object' || Array.isArray(doc)) {
      throw new Error('Parameters document must be an object.');
    }
    const allowedTop = new Set(['$schema', 'contentVersion', 'parameters']);
    for (const k of Object.keys(doc)) {
      if (!allowedTop.has(k)) throw new Error(`Unexpected top-level key "${k}" in .parameters.json.`);
    }
    const EXPECTED_SCHEMA = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#';
    if (doc.$schema !== EXPECTED_SCHEMA) {
      throw new Error('Disallowed $schema override in .parameters.json.');
    }
    const allowed = new Set(allowedParamNames || []);
    const secure = new Set(secureParamNames || []);
    const params = doc.parameters || {};
    for (const name of Object.keys(params)) {
      if (PROTO_KEYS.has(name)) throw new Error(`Disallowed parameter key "${name}".`);
      if (secure.has(name)) throw new Error(`secureString parameter "${name}" must not appear in .parameters.json.`);
      if (!allowed.has(name)) throw new Error(`Unknown parameter "${name}" not allowed by step schema.`);
      const entry = params[name];
      if (!entry || typeof entry !== 'object' || Array.isArray(entry)) {
        throw new Error(`Parameter "${name}" must be an object containing only "value".`);
      }
      const entryKeys = Object.keys(entry);
      if (entryKeys.length !== 1 || entryKeys[0] !== 'value') {
        throw new Error(`Parameter "${name}" must contain only { "value": ... } (no reference.keyVault).`);
      }
      assertNoArmExpressionDeep(entry.value, name);
    }
    return true;
  }

  function buildParametersJson(stage, config, opts) {
    const cfg = config || {};
    const o = opts || {};
    const spec = STAGE_TEMPLATES[stage];
    if (!spec) throw new Error(`Unknown stage "${stage}".`);
    if (cfg.keyVaultEnablePurgeProtection === false && !(cfg.isLab === true && !cfg.reuseExistingKeyVault)) {
      throw new Error('keyVaultEnablePurgeProtection: false is permitted strictly in disposable-lab mode on a new lab RG.');
    }
    const baseTags = {
      'avdops-lab-run': core.check(cfg.labRunId || 'lab-001', PATTERNS.labRunId, 'labRunId'),
      teardownDeadlineUtc: String(cfg.teardownDeadlineUtc || ''),
    };
    const tagsValue = spec.tagParamShape === 'scoped-resourceGroups'
      ? { 'Microsoft.Resources/resourceGroups': baseTags }
      : baseTags;

    const p = {};
    const allowed = [];
    const set = (k, v) => { allowed.push(k); p[k] = { value: v }; };

    if (stage === 'networking') {
      set('defaultRouting', cfg.defaultRouting || 'nat');
      set('tags', tagsValue);
    } else if (stage === 'sharedServices') {
      set('keyVaultEnablePurgeProtection', cfg.isLab === true && !cfg.reuseExistingKeyVault ? false : true);
      set('tags', tagsValue);
    } else if (stage === 'poc') {
      set('identifier', core.check(cfg.identifier, PATTERNS.prefix, 'identifier'));
      set('virtualMachineNamePrefix', core.check(cfg.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix'));
      set('appGroupSecurityGroups', Array.isArray(cfg.appGroupSecurityGroups) ? cfg.appGroupSecurityGroups : []);
      set('virtualMachineSize', core.check(cfg.virtualMachineSize || 'Standard_D4ads_v5', PATTERNS.vmSize, 'virtualMachineSize'));
      set('deployFSLogixStorage', cfg.deployFSLogixStorage !== false);
      set('enableMonitoring', Boolean(cfg.enableMonitoring));
      set('tags', tagsValue);
    } else if (stage === 'standard' || stage === 'automated') {
      const mat = PATH_MATRIX[stage];
      if (!mat.clouds.includes(cfg.cloud || 'commercial')) {
        throw new Error(`Cloud "${cfg.cloud}" is not supported for path "${stage}".`);
      }
      if (!mat.identitySolutions.includes(cfg.identitySolution)) {
        throw new Error(`identitySolution "${cfg.identitySolution}" is not supported for path "${stage}".`);
      }
      set('identifier', core.check(cfg.identifier, PATTERNS.prefix, 'identifier'));
      set('identitySolution', cfg.identitySolution);
      set('virtualMachineNamePrefix', core.check(cfg.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix'));
      set('virtualMachineSubnetResourceId', core.check(cfg.virtualMachineSubnetResourceId, PATTERNS.armResourceId, 'virtualMachineSubnetResourceId'));
      if (stage === 'automated') {
        set('location', core.check(cfg.location, PATTERNS.region, 'location'));
        set('keyManagementDisks', cfg.keyManagementDisks || 'PlatformManaged');
        set('failedSessionHostCleanupPolicy', cfg.failedSessionHostCleanupPolicy || 'KeepOne');
      } else {
        set('keyManagementDisks', cfg.keyManagementDisks || 'PlatformManaged');
      }
      set('keyVaultEnablePurgeProtection', cfg.isLab === true && !cfg.reuseExistingKeyVault ? false : true);
      set('tags', tagsValue);
    }

    const doc = {
      $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#',
      contentVersion: '1.0.0.0',
      parameters: p,
    };
    const secureNames = ['virtualMachineAdminUserName', 'virtualMachineAdminPassword', 'domainJoinUserPrincipalName', 'domainJoinUserPassword'];
    validateParametersJson(doc, o.allowedParams || allowed, secureNames);
    return doc;
  }

  function signInLines(runIn, cloud, opts) {
    const r = runin.validRunIn(runIn);
    const azEnv = cloud === 'usgov' ? 'AzureUSGovernment' : 'AzureCloud';
    const headless = Boolean(opts && opts.headlessDeviceCode);
    if (r.where === 'cloudshell') return [];
    if (r.shell === 'bash') {
      return [headless ? `az login --use-device-code --environment ${azEnv}` : `az login --environment ${azEnv}`];
    }
    return [headless ? `Connect-AzAccount -Environment ${azEnv} -UseDeviceAuthentication` : `Connect-AzAccount -Environment ${azEnv}`];
  }

  function contextPinLines(subscriptionId, tenantId, cloud) {
    const sub = core.check(subscriptionId, PATTERNS.guid, 'subscriptionId');
    const ten = core.check(tenantId, PATTERNS.guid, 'tenantId');
    const azEnv = cloud === 'usgov' ? 'AzureUSGovernment' : 'AzureCloud';
    return [
      `Set-AzContext -SubscriptionId ${blocks.psQuote(sub)} -TenantId ${blocks.psQuote(ten)} -ErrorAction Stop | Out-Null`,
      '$ctx = Get-AzContext',
      `if ($ctx.Subscription.Id -ne ${blocks.psQuote(sub)} -or $ctx.Tenant.Id -ne ${blocks.psQuote(ten)} -or $ctx.Environment.Name -ne ${blocks.psQuote(azEnv)}) { throw 'Azure context mismatch (subscription/tenant/cloud). Aborting.' }`,
    ];
  }

  function checkoutVerifyLines(sha40) {
    const sha = checkStrictSha40(sha40 || PINNED_SHA);
    return [
      'if (-not (Test-Path .git)) { throw "Missing .git directory in Azure/FederalAVD checkout." }',
      `$originUrl = (git remote get-url origin).Trim()`,
      `if ($originUrl -notmatch '^https://github\\.com/Azure/FederalAVD(\\.git)?$') { throw "Unexpected origin remote: $originUrl" }`,
      `git fetch --depth 1 origin ${sha}`,
      `git checkout --detach ${sha}`,
      `if ((git rev-parse HEAD).Trim().ToLower() -ne '${sha}') { throw 'Commit SHA mismatch after checkout.' }`,
      "if ((git status --porcelain)) { throw 'Working tree is not clean. Aborting.' }",
    ];
  }

  function wrapForShell(pwshLines, runIn, cloud, opts) {
    const r = runin.validRunIn(runIn);
    const preamble = signInLines(r, cloud, opts);
    if (r.shell === 'bash') {
      const body = pwshLines.join('\n');
      if (/^AVD_PS$/m.test(body)) throw new Error('Command body cannot contain AVD_PS sentinel.');
      return [
        ...preamble,
        'tmp_ps=$(mktemp -t avdops-step.XXXXXX.ps1)',
        'trap \'rm -f "$tmp_ps"\' EXIT',
        "cat <<'AVD_PS' > \"$tmp_ps\"",
        body,
        'AVD_PS',
        'pwsh -NoLogo -NoProfile -File "$tmp_ps"',
      ].join('\n');
    }
    return [...preamble, ...pwshLines].join('\n');
  }

  function footerLines(stage, statusExpr, path, cloud, outputsExpr) {
    return [
      `$flatState = [ordered]@{ v = 1; stage = '${stage}'; status = ${statusExpr}; path = '${path}'; cloud = '${cloud}'; templateRef = (git rev-parse HEAD).Trim().ToLower(); outputs = ${outputsExpr}; errors = @(); warnings = @() }`,
      "$sOpen = '<<<' + 'AVDOPS-STATE '; $sClose = ' AVDOPS-STATE>>>'",
      'Write-Output ($sOpen + ($flatState | ConvertTo-Json -Compress -Depth 6) + $sClose)',
    ];
  }

  function buildPreflightCommand(config, runIn, opts) {
    const sub = core.check(config.subscriptionId, PATTERNS.guid, 'subscriptionId');
    const ten = core.check(config.tenantId, PATTERNS.guid, 'tenantId');
    const loc = core.check(config.location, PATTERNS.region, 'location');
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const lines = [
      ...contextPinLines(sub, ten, cloud),
      `$usages = Get-AzVMUsage -Location ${blocks.psQuote(loc)}`,
      "$rps = @('Microsoft.DesktopVirtualization','Microsoft.Compute','Microsoft.Network','Microsoft.Storage','Microsoft.KeyVault','Microsoft.OperationalInsights')",
      "$unreg = @($rps | Where-Object { (Get-AzResourceProvider -ProviderNamespace $_).RegistrationState -ne 'Registered' })",
      ...footerLines('predeploy', "($unreg.Count -eq 0 ? 'ready' : 'notready')", config.path || 'standard', cloud, `[ordered]@{ createdResourceGroups = @(); subscriptionIds = @(${blocks.psQuote(sub)}); roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(core.check(config.labRunId || 'lab-001', PATTERNS.labRunId, 'labRunId'))} }`),
    ];
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function buildDeployCommand(stage, config, paramsDoc, runIn, opts) {
    const o = opts || {};
    const r = runin.validRunIn(runIn);
    const spec = STAGE_TEMPLATES[stage];
    if (!spec) throw new Error(`Unknown stage "${stage}".`);
    const sub = core.check(config.subscriptionId, PATTERNS.guid, 'subscriptionId');
    const ten = core.check(config.tenantId, PATTERNS.guid, 'tenantId');
    const loc = core.check(config.location, PATTERNS.region, 'location');
    const runId = core.check(config.labRunId, PATTERNS.labRunId, 'labRunId');
    const sha = checkStrictSha40(o.sha40 || PINNED_SHA);
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const deployName = core.check(`${config.identifier || 'avd'}-${stage}-${runId}`, /^[A-Za-z0-9._-]{1,64}$/, 'deploymentName');
    const secrets = activeSecureStrings(stage, config);
    const kv = o.keyVaultLookup;

    const lines = [
      '# Warning: Do not run Start-Transcript or echo secret variables.',
      ...contextPinLines(sub, ten, cloud),
      ...checkoutVerifyLines(sha),
      '$secretParams = @{}',
      '$secretVars = @()',
    ];
    for (const sName of secrets) {
      if (kv && kv.vaultName && kv.secretNames && kv.secretNames[sName]) {
        const vn = core.check(kv.vaultName, PATTERNS.keyVaultName, 'vaultName');
        const sn = core.check(kv.secretNames[sName], PATTERNS.secretName, 'secretName');
        lines.push(`$${sName} = (Get-AzKeyVaultSecret -VaultName ${blocks.psQuote(vn)} -Name ${blocks.psQuote(sn)} -ErrorAction Stop).SecretValue`);
      } else {
        lines.push(`$${sName} = Read-Host -AsSecureString -Prompt ${blocks.psQuote(`Enter ${sName}`)}`);
      }
      lines.push(`$secretParams[${blocks.psQuote(sName)}] = $${sName}`);
      lines.push(`$secretVars += ${blocks.psQuote(sName)}`);
    }

    const useInline = r.where === 'cloudshell' || !o.localParamFile;
    lines.push('try {');
    if (useInline) {
      const hs = blocks.hereString('parameters.json', paramsDoc);
      lines.push('  $paramFile = Join-Path ([IO.Path]::GetTempPath()) ("avdops-" + [guid]::NewGuid().ToString() + ".parameters.json")');
      lines.push(`  Set-Content -LiteralPath $paramFile -Encoding utf8 -Value (${hs[0]}`);
      lines.push(hs[1]);
      lines.push(`${hs[2]})`);
    } else {
      const localPath = checkLocalParamFile(o.localParamFile);
      lines.push(`  $paramFile = ${blocks.psQuote(localPath)}`);
      lines.push('  if (-not (Test-Path -LiteralPath $paramFile -PathType Leaf)) { throw "Parameter file not found: $paramFile" }');
    }

    const whatIfFlag = o.whatIf ? ' -WhatIf' : '';
    lines.push(`  $dep = New-AzSubscriptionDeployment -Name ${blocks.psQuote(deployName)} -Location ${blocks.psQuote(loc)} -TemplateFile ${blocks.psQuote(spec.path)} -TemplateParameterFile $paramFile @secretParams -ErrorAction Stop${whatIfFlag}`);
    lines.push('  $createdRgs = @()');
    if (!o.whatIf) {
      lines.push(`  $tagSet = @{ 'avdops-lab-run' = ${blocks.psQuote(runId)}; teardownDeadlineUtc = ${blocks.psQuote(String(config.teardownDeadlineUtc || ''))} }`);
      lines.push('  foreach ($rgName in $createdRgs) { Update-AzTag -ResourceId "/subscriptions/$($ctx.Subscription.Id)/resourceGroups/$rgName" -Tag $tagSet -Operation Merge -ErrorAction Stop | Out-Null }');
    }
    const statusExpr = o.whatIf ? "'whatif'" : "'succeeded'";
    const outputsExpr = `[ordered]@{ hostPoolResourceId = [string]$dep.Outputs['hostPoolResourceId'].Value; workspaceResourceId = [string]$dep.Outputs['workspaceResourceId'].Value; hostResourceGroupId = [string]($dep.Outputs['hostResourceGroupId'].Value ?? $dep.Outputs['hostResouceGroupId'].Value ?? $dep.Outputs['sessionHostResourceGroupId'].Value); createdResourceGroups = $createdRgs; subscriptionIds = @(${blocks.psQuote(sub)}); roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(runId)} }`;
    lines.push(...footerLines(stage === 'networking' || stage === 'sharedServices' ? stage : 'deploy', statusExpr, config.path || stage, cloud, outputsExpr).map((l) => `  ${l}`));
    lines.push('} finally {');
    if (useInline) lines.push('  if ($paramFile -and (Test-Path -LiteralPath $paramFile)) { Remove-Item -LiteralPath $paramFile -Force -ErrorAction SilentlyContinue }');
    lines.push('  if ($secretVars.Count -gt 0) { Remove-Variable -Name $secretVars -ErrorAction SilentlyContinue }');
    lines.push('}');
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function buildResumeCommand(config, runIn, opts) {
    const approved = (config.approvedSubscriptions || []).map((s) => core.check(s, PATTERNS.guid, 'approvedSubscription'));
    if (!approved.length) throw new Error('approvedSubscriptions allowlist is required.');
    const ten = core.check(config.tenantId, PATTERNS.guid, 'tenantId');
    const runId = core.check(config.labRunId, PATTERNS.labRunId, 'labRunId');
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const lines = [
      `$approved = @(${approved.map(blocks.psQuote).join(', ')})`,
      '$allRgs = @()',
      'foreach ($sid in $approved) {',
      ...contextPinLines(approved[0], ten, cloud).map((l) => `  ${l.replace(blocks.psQuote(approved[0]), '$sid')}`),
      `  $deps = Get-AzSubscriptionDeployment | Where-Object { $_.DeploymentName -like ${blocks.psQuote(`*${runId}*`)} }`,
      '  foreach ($d in $deps) { Get-AzSubscriptionDeploymentOperation -DeploymentName $d.DeploymentName | Out-Null }',
      `  $allRgs += @(Get-AzResourceGroup -Tag @{ 'avdops-lab-run' = ${blocks.psQuote(runId)} } | Select-Object -ExpandProperty ResourceGroupName)`,
      '}',
      ...footerLines('resume', "'succeeded'", config.path || 'standard', cloud, `[ordered]@{ createdResourceGroups = $allRgs; subscriptionIds = $approved; roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(runId)} }`),
    ];
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function buildTeardownCommand(config, stateOutputs, runIn, opts) {
    const o = opts || {};
    if (!o.discardLastCopy) {
      throw new Error('Teardown requires explicit discardLastCopy confirmation after checking sole-copy backups.');
    }
    const approved = (config.approvedSubscriptions || []).map((s) => core.check(s, PATTERNS.guid, 'approvedSubscription'));
    if (!approved.length) throw new Error('approvedSubscriptions allowlist is required.');
    const out = normalizeOutputs(stateOutputs);
    for (const sid of out.subscriptionIds) {
      if (!approved.map((s) => s.toLowerCase()).includes(String(sid).toLowerCase())) {
        throw new Error(`Refusing teardown for unapproved subscription ID "${sid}".`);
      }
    }
    const runId = core.check(config.labRunId, PATTERNS.labRunId, 'labRunId');
    const ten = core.check(config.tenantId, PATTERNS.guid, 'tenantId');
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const whatIfFlag = o.execute === true ? '' : ' -WhatIf';
    const policyAssignIds = out.policyAssignmentIds.map((id) => core.check(id, PATTERNS.policyOrRoleId, 'policyAssignmentId'));
    const policyDefIds = out.policyDefinitionIds.map((id) => core.check(id, PATTERNS.policyOrRoleId, 'policyDefinitionId'));
    const roleAssignIds = out.roleAssignmentIds.map((id) => core.check(id, PATTERNS.policyOrRoleId, 'roleAssignmentId'));

    const lines = [
      '# Step 7 ordered multi-RG lab teardown (-WhatIf default unless execute=true).',
      '# 1. Locks and exact captured subscription-scoped policy IDs (never broad-listed by name).',
      `$approved = @(${approved.map(blocks.psQuote).join(', ')})`,
      ...policyAssignIds.map((id) => `Remove-AzPolicyAssignment -Id ${blocks.psQuote(id)}${whatIfFlag}`),
      ...policyDefIds.map((id) => `Remove-AzPolicyDefinition -Id ${blocks.psQuote(id)}${whatIfFlag}`),
      '# 2. Stop Automated Host Pool VM creation, remove app groups, Remove-AzWvdHostPool -Force:$true, then delete session host VMs/OS disks/NICs (including KeepOne).',
      '# 3. Delete deploymentResourceGroup helper VMs.',
      '# 4. Unregister/stop Recovery Services Vault backup items before source VMs/storage (abort cleanly on AlwaysOn 14-day soft-delete or MUA/Resource Guard blocks).',
      '# 5. Delete and purge Key Vaults (Remove-AzKeyVault -InRemovedState) and Managed HSMs (Remove-AzKeyVaultManagedHsm -InRemovedState / az keyvault purge --hsm-name); abort cleanly if purge protection is locked.',
      '# 6. Delete ANF volumes -> capacity pools -> NetApp account and cross-RG PEs/peerings/SALs before networking RG.',
      '# 7. Remove exact captured lab roleAssignmentIds, then delete live-tag-verified lab RGs with 3 bounded retries for RoleDefinitionHasAssignments.',
      ...roleAssignIds.map((id) => `Remove-AzRoleAssignment -Id ${blocks.psQuote(id)}${whatIfFlag}`),
      'foreach ($sid in $approved) {',
      `  Set-AzContext -SubscriptionId $sid -TenantId ${blocks.psQuote(ten)} -ErrorAction Stop | Out-Null`,
      `  $labRgs = @(Get-AzResourceGroup -Tag @{ 'avdops-lab-run' = ${blocks.psQuote(runId)} })`,
      '  foreach ($rg in $labRgs) {',
      '    for ($try = 1; $try -le 3; $try++) {',
      `      try { Remove-AzResourceGroup -Name $rg.ResourceGroupName -Force${whatIfFlag}; break }`,
      '      catch { if ($try -eq 3 -or $_.Exception.Message -notmatch "RoleDefinitionHasAssignments") { throw }; Start-Sleep -Seconds ([math]::Pow(2, $try) * 5) }',
      '    }',
      '  }',
      '  # Cross-subscription residual check including soft-deleted Key Vaults and Managed HSMs.',
      `  Get-AzResourceGroup -Tag @{ 'avdops-lab-run' = ${blocks.psQuote(runId)} }`,
      '  Get-AzKeyVault -InRemovedState',
      '  az keyvault list-deleted --subscription $sid --resource-type hsm',
      '}',
      ...footerLines('cleanup', o.execute === true ? "'succeeded'" : "'whatif'", config.path || 'standard', cloud, `[ordered]@{ createdResourceGroups = @(); subscriptionIds = $approved; roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(runId)} }`),
    ];
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function estimateCost(config, retailSnapshot, opts) {
    const o = opts || {};
    const now = o.now ? new Date(o.now) : new Date();
    const snap = retailSnapshot || { items: [], snapshotWarnDays: 30, pricedAtUtc: '' };
    const pricedAt = snap.pricedAtUtc ? new Date(snap.pricedAtUtc) : null;
    const ageDays = pricedAt && !Number.isNaN(pricedAt.getTime()) ? Math.floor((now - pricedAt) / 86400000) : Infinity;
    const staleWarning = ageDays > (snap.snapshotWarnDays || 30);
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const region = config.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2');
    const lookup = (meterKey) => {
      const hit = (snap.items || []).find((i) => i.cloud === cloud && i.region === region && i.meterKey === meterKey);
      return hit ? hit.retailPrice : null;
    };

    const lines = [];
    const unknownKeys = [];
    const add = (key, category, qty, unit, unitPrice, note) => {
      if (unitPrice === null || unitPrice === undefined) {
        unknownKeys.push(key);
        lines.push({ key, category, qty, unit, unitPrice: null, monthlyUsd: null, status: 'unknown', note });
      } else {
        const monthly = unit === '1 Hour' ? qty * unitPrice * 730 : qty * unitPrice;
        lines.push({ key, category, qty, unit, unitPrice, monthlyUsd: Number(monthly.toFixed(2)), status: 'priced', note });
      }
    };

    const path = config.path || 'standard';
    const hosts = path === 'poc' && config.deployFSLogixStorage !== false ? 2 : (config.sessionHostCount || 1);
    const vmSku = config.virtualMachineSize || 'Standard_D4ads_v5';
    add(`vm:${vmSku}`, 'active', hosts, '1 Hour', lookup(`vm:${vmSku}`), `${hosts} session host(s)`);
    if (path === 'poc' || config.defaultRouting === 'nat') {
      add('natGateway:Standard', 'standing', 1, '1 Hour', lookup('natGateway:Standard'), 'Fixed hourly NAT Gateway meter');
      add('publicIp:Static', 'standing', 1, '1 Hour', lookup('publicIp:Static'), 'Static Public IP');
    }
    if (config.enableMonitoring !== false || path === 'poc') {
      add('logAnalytics:PerGB2018', 'usage', 1, 'GB/day', null, 'Default lab dailyQuotaGb: 0.05 (above Azure 0.023 GB/day min)');
    }
    if (config.storageBackend === 'anf') {
      add('anf:capacityPoolTiB', 'standing', 4, 'TiB/Month', null, 'FederalAVD pins sizeTiB = 4 (Azure upstream minimum is 1 TiB + Flexible throughput)');
    }
    const warnings = [];
    let hsmOverrunUsd = 0;
    const diskKeyMgmt = config.keyManagementDisks || PATH_MATRIX[path].defaultKeyManagementDisks;
    if (diskKeyMgmt === 'CustomerManagedHSM') {
      warnings.push('CustomerManagedHSM soft-delete cannot be disabled and keeps billing hourly until purged (up to 90 days with purge protection). Opt down to PlatformManaged for disposable labs.');
      add('managedHsm:StandardB1', 'standing', 1, '1 Hour', null, 'Permanent soft-delete hourly billing');
      const hsmCeiling = o.unknownCeilings && Number(o.unknownCeilings['managedHsm:StandardB1']);
      if (hsmCeiling > 0) hsmOverrunUsd = Number(((hsmCeiling / 30) * (config.hsmRetentionDays || 7)).toFixed(2));
    }

    const ceilings = o.unknownCeilings || {};
    const unresolvedUnknowns = unknownKeys.filter((k) => !(Number(ceilings[k]) > 0));
    const pricedMonthly = lines.reduce((sum, l) => sum + (l.monthlyUsd || 0), 0);
    const ceilingSum = unknownKeys.reduce((sum, k) => sum + (Number(ceilings[k]) > 0 ? Number(ceilings[k]) : 0), 0);
    const maxCleanupOverrunUsd = Number((hsmOverrunUsd + (Number(o.retryBufferUsd) || 5)).toFixed(2));
    const totalCeilingUsd = Number((pricedMonthly + ceilingSum + maxCleanupOverrunUsd).toFixed(2));
    const canProceed = unresolvedUnknowns.length === 0 && o.informedConsentChecked === true;

    return {
      schema: 'written-cost-estimate/v1',
      currency: snap.currencyCode || 'USD',
      pricedAtUtc: snap.pricedAtUtc || '',
      ageDays,
      staleWarning,
      cloud,
      region,
      dailyQuotaGb: 0.05,
      anfPoolSizeTiBDefault: 4,
      lines,
      unknownKeys,
      unresolvedUnknowns,
      warnings,
      pricedMonthlyUsd: Number(pricedMonthly.toFixed(2)),
      maxCleanupOverrunUsd,
      totalCeilingUsd,
      canProceed,
      disclaimer: 'Informed-consent checklist only; under connect-src none this page cannot enforce live Azure spend. Maintainer/agent runs still require AGENTS.md go batch.',
    };
  }

  function redactForPublicReport(text, context) {
    const ctx = context || {};
    const known = (ctx.known || []).slice();
    const shortPrefixWarnings = [];
    for (const v of ctx.prefixes || []) {
      if (typeof v === 'string' && v.length > 0 && v.length < 5) {
        shortPrefixWarnings.push(`Short prefix "${v}" (< 5 chars) may appear concatenated inside resource names.`);
      }
      if (v) known.push({ kind: 'name', value: v });
    }
    const patterns = [
      { kind: 'host', re: /(?<value>[A-Za-z0-9-]+\.(?:blob|file|queue|table)\.(?:core\.)?(?:windows\.net|usgovcloudapi\.net|microsoft\.scloud|eaglex\.ic\.gov))/gi },
      { kind: 'host', re: /(?<value>[A-Za-z0-9-]+\.vault\.(?:azure\.net|usgovcloudapi\.net|microsoft\.scloud|eaglex\.ic\.gov))/gi },
      { kind: 'ip', re: /(?<value>(?:[0-9a-fA-F]{1,4}:){1,7}:(?:[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}){0,6})?|(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4})/g },
      { kind: 'user', re: /(?<pre>\/Users\/)(?<value>[^/\s'"]+)/g },
      { kind: 'name', re: /(?<pre>\/resourceGroups\/)(?<value>[^/\s'"]+)/gi },
      { kind: 'name', re: /(?<pre>\/(?:hostPools|workspaces|virtualNetworks|storageAccounts|vaults)\/)(?<value>[^/\s'"]+)/gi },
    ];
    // Pre-scrub multi-label *.onmicrosoft.{com,us} before redact.js's single-label tenant regex runs.
    let pre = String(text || '');
    const tenantMap = {};
    let tenantIdx = 0;
    pre = pre.replace(/\b((?:[A-Za-z0-9-]+\.)+)(onmicrosoft\.(?:com|us))\b/gi, (_, left, dom) => {
      const key = left.toLowerCase();
      if (!tenantMap[key]) tenantMap[key] = `<tenant-${++tenantIdx}>.`;
      return `${tenantMap[key]}${dom}`;
    });
    const res = redact.redact(pre, {
      level: 'public',
      known,
      extraTerms: ctx.extraTerms || [],
      patterns,
      publicDomains: ['avd-ops.dev', 'avd-ops.app'],
    });
    return { ...res, shortPrefixWarnings };
  }

  function buildIssueUrl(repoUrl, title, payloadOrText, context, opts) {
    const o = opts || {};
    if (payloadOrText && typeof payloadOrText === 'object' && payloadOrText.exportMode === 'local-attach') {
      throw new Error('Refusing to construct public issue URL from local-attach payload.');
    }
    const raw = typeof payloadOrText === 'string' ? payloadOrText : JSON.stringify(payloadOrText, null, 2);
    if (o.previewConfirmed !== true) {
      throw new Error('Redacted preview confirmation is required before building a public issue URL.');
    }
    const red = redactForPublicReport(raw, context);
    if (RAW_GUID_RE.test(red.text)) {
      throw new Error('Refusing to build issue URL: raw GUID remains after redaction.');
    }
    return redact.issueUrl(repoUrl, title, red.text, { label: o.label || 'deploy-stepper' });
  }

  function buildHandoffExport(config, outputs, exportMode, context) {
    if (exportMode !== 'local-attach' && exportMode !== 'public-redacted') {
      throw new Error(`Invalid exportMode "${exportMode}".`);
    }
    const norm = normalizeOutputs(outputs);
    const isLab = config.isLab === true;
    const base = {
      schema: 'federalavd-handoff/v1',
      exportMode,
      federalAvdRef: checkStrictSha40(config.federalAvdRef || PINNED_SHA),
      path: config.path || 'standard',
      cloud: config.cloud || 'commercial',
      identitySolution: config.identitySolution || 'EntraKerberos-CloudOnly',
      isLab,
      deployedAtUtc: config.deployedAtUtc || new Date().toISOString(),
      ...(config.teardownDeadlineUtc ? { teardownDeadlineUtc: config.teardownDeadlineUtc } : {}),
      externalAttachEligible: isLab ? Boolean(config.externalAttachEligible) : false,
      automatedHostPool: (config.path || 'standard') === 'automated',
      outputs: norm,
    };
    if (exportMode === 'public-redacted') {
      const red = redactForPublicReport(JSON.stringify(norm), context);
      base.outputs = JSON.parse(red.text);
    }
    return base;
  }

  return {
    FEDERALAVD_REPO_URL,
    PINNED_SHA,
    SENTINEL_MARKER,
    PATTERNS,
    PATH_MATRIX,
    STAGE_TEMPLATES,
    checkStrictSha40,
    checkLocalParamFile,
    parseJsonSafe,
    maskDeploySecrets,
    normalizeOutputs,
    extractState,
    parseIntake,
    activeSecureStrings,
    validateParametersJson,
    buildParametersJson,
    buildPreflightCommand,
    buildDeployCommand,
    buildResumeCommand,
    buildTeardownCommand,
    estimateCost,
    redactForPublicReport,
    buildIssueUrl,
    buildHandoffExport,
  };
});
