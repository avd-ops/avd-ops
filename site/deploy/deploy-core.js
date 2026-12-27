/* avd-ops FederalAVD paste-back deployment stepper core v1.1.0: deploy-core.js.
 * Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT.
 *
 * Wraps the immutable Portal Engine v1.2.0 modules (core.js, blocks.js, runin.js, statelines.js, redact.js)
 * with zero network access, zero DOM innerHTML, zero localStorage, and zero probe.js dependency.
 * Consumes site/deploy/deploy-contract.json as the single source of truth alongside FederalAvdDeploy.psm1.
 * Implements ADR 0064, docs/federalavd-deploy-stepper-spec.md, and docs/federalavd-cli-harness-spec.md.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(
      require('../assets/engine/core.js'),
      require('../assets/engine/blocks.js'),
      require('../assets/engine/runin.js'),
      require('../assets/engine/statelines.js'),
      require('../assets/engine/redact.js'),
      require('./deploy-contract.json')
    );
  } else {
    const e = root.AvdOpsEngine;
    const d = root.AvdOpsDeployData;
    root.AvdOpsDeployCore = factory(e.core, e.blocks, e.runin, e.statelines, e.redact, d && d.contract);
  }
})(typeof self !== 'undefined' ? self : this, function (core, blocks, runin, statelines, redact, CONTRACT) {
  'use strict';

  if (!CONTRACT || CONTRACT.schema !== 'avdops-deploy-contract/v1') {
    throw new Error('Missing or invalid deploy-contract.json (expected avdops-deploy-contract/v1).');
  }

  const FEDERALAVD_REPO_URL = CONTRACT.pinnedRepoUrl;
  const PINNED_SHA = CONTRACT.pinnedSha40;
  const SENTINEL_MARKER = 'AVDOPS-STATE';
  const WRAPPER_ECHO_PREFIX = "$sOpen = '<<<' + 'AVDOPS-STATE '";
  const SAFE_LIMITS = CONTRACT.safeLimits;
  const CLEANUP_DEFAULTS = CONTRACT.cleanupDefaults;
  const MAX_JSON_BYTES = SAFE_LIMITS.maxJsonBytes;
  const MAX_JSON_DEPTH = SAFE_LIMITS.maxJsonDepth;
  const PATH_MATRIX = CONTRACT.pathMatrix;
  const STAGE_TEMPLATES = CONTRACT.stageTemplates;
  const AZURE_DNS_SUFFIXES = CONTRACT.azureDnsSuffixes;
  const METER_DEFINITIONS = CONTRACT.meterDefinitions;

  const METER_BY_KEY = Object.create(null);
  for (const def of METER_DEFINITIONS) {
    METER_BY_KEY[def.meterKey] = def;
  }

  // Compile unanchored contract patterns with runtime ^...$ anchors (never m flag so newlines fail).
  const PATTERNS = {};
  for (const [key, spec] of Object.entries(CONTRACT.patterns || {})) {
    PATTERNS[key] = new RegExp(`^${spec.core}$`, spec.caseSensitive ? '' : 'i');
  }

  const RAW_GUID_RE = /[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/;
  const PROTO_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
  const RESERVED_JSON_KEYS = new Set([
    '__proto__',
    'constructor',
    'prototype',
    'psobject',
    'psbase',
    'psadapted',
    'psextended',
    'pstypenames',
  ]);
  const CONTROL_RE = /[\u0000-\u001f\u007f]/;
  const SECURE_STRING_KEYS = [
    'virtualMachineAdminUserName',
    'virtualMachineAdminPassword',
    'domainJoinUserPrincipalName',
    'domainJoinUserPassword',
  ];
  const APP_GROUP_SG_RE = /^[A-Za-z0-9._ :-]{1,165}$/;
  const ENTRA_GROUP_PAIR_RE = /^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}):(.+)$/;
  const RESERVED_LAB_TAG_KEYS = new Set(['avdops-lab-run', 'teardowndeadlineutc', 'avdops-lab-subscription']);
  const ASTRAL_TAG_TEST_RE = /[\u{E0000}-\u{E007F}]/u;
  const ASTRAL_TAG_GLOBAL_RE = /[\u{E0000}-\u{E007F}]/gu;
  const SMUGGLE_BMP_RE = /[\u0080-\u009f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g;
  const STRICT_RG_NAME_RE = /^(?!\.\.?$)[A-Za-z0-9._()-]{0,89}[A-Za-z0-9_()-]$/;
  const KV_NAME_OVERRIDE_RE = /^[a-zA-Z](?!.*--)[a-zA-Z0-9-]{1,22}[a-zA-Z0-9]$/;
  const ALLOWED_NAMING_COMPONENTS = new Set([
    'resourceType', 'workload', 'purpose', 'environment', 'location', 'customToken1', 'customToken2',
  ]);
  const ALLOWED_RESOURCE_TYPE_CODES = new Set([
    'applicationInsights', 'appServicePlans', 'automationAccounts', 'availabilitySets',
    'computeGalleries', 'dataCollectionEndpoints', 'dataCollectionRules', 'desktopApplicationGroups',
    'diskAccesses', 'diskEncryptionSets', 'functionApps', 'hostPools', 'imageDefinitions',
    'keyVaults', 'logAnalyticsWorkspaces', 'natGateways', 'netAppAccounts', 'netAppCapacityPools',
    'networkInterfaces', 'networkSecurityGroups', 'osdisks', 'privateEndpoints', 'privateLinkScopes',
    'publicIPAddresses', 'recoveryServicesVaults', 'remoteApplicationGroups', 'resourceGroups',
    'routeTables', 'scalingPlans', 'storageAccounts', 'subnets', 'templateSpecs',
    'userAssignedIdentities', 'virtualMachines', 'virtualNetworks', 'workspaces',
  ]);
  const ALLOWED_RG_OVERRIDE_KEYS = new Set([
    'consolidatedResourceGroupName',
    'avdControlPlaneResourceGroupNameOverride',
    'globalFeedResourceGroupNameOverride',
    'vnetResourceGroupName',
    'privateDNSZonesResourceGroupName',
  ]);
  const CAF_STANDARD_TAG_KEYS = new Set([
    'environment', 'workload', 'owner', 'costCenter', 'dataClassification', 'criticality', 'managedBy',
  ]);
  const CAF_BINDING_TOP_KEYS = new Set([
    '$schema', 'schema', 'layer', 'profileName', 'tenantId', 'approvedSubscriptions',
    'targetSubscriptionId', 'monitoringSubscription', 'privateDnsZonesSubscription',
    'connectivitySubscription', 'identifier', 'virtualMachineNamePrefix', 'naming',
    'tagging', 'resourceGroups', 'platformReferences', 'subscriptionGovernance',
  ]);
  const CAF_PROFILE_NAME_RE = /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$/;
  const CAF_SECRET_KEY_SUBSTRINGS = [
    'virtualmachineadminusername', 'virtualmachineadminpassword',
    'domainjoinuserprincipalname', 'domainjoinuserpassword',
    'password', 'passwd', 'pwd', 'clientsecret', 'client_secret',
    'sastoken', 'sas_token', 'apikey', 'api_key',
    'sharedaccesskey', 'accountkey', 'instrumentationkey',
    'connectionstring', 'connection_string',
  ];
  const NAMING_REDACTION_SCALARS = [
    'workload', 'environment', 'customToken1', 'customToken2',
    'fslogixProfileStoragePrefix', 'fslogixOfficeStoragePrefix', 'imageManagementStoragePrefix',
    'keyVaultNameOverride', 'locationAbbreviation', 'cpLocationAbbreviation', 'vmsLocationAbbreviation',
  ];

  function formatPocEntraGroups(groups) {
    if (!Array.isArray(groups)) return [];
    return groups.map((g) => {
      if (typeof g === 'string') {
        const m = ENTRA_GROUP_PAIR_RE.exec(g.trim());
        if (m) return { id: m[1], name: m[2].trim() };
      }
      return g;
    });
  }

  const USAGE_ASSUMPTION_METER_MAP = {
    nvaDataProcessedGb: 'nva:DataProcessed',
    natGatewayDataProcessedGb: 'natGateway:DataProcessed',
    privateEndpointDataProcessedGb: 'privateEndpoint:DataProcessed',
    privateDnsQueryCount: 'privateDns:Queries',
    filesProvisionedV2Iops: 'files:ProvisionedV2Iops',
    filesProvisionedV2ThroughputMiBps: 'files:ProvisionedV2Throughput',
    filesOverflowSnapshotGb: 'files:OverflowSnapshot',
    filesSoftDeletedUsageGb: 'files:SoftDeletedUsage',
    dcrDropProcessingGb: 'dcr:DropProcessing',
    logAnalyticsExtendedRetentionGb: 'logAnalytics:ExtendedRetention',
    logAnalyticsBasicAuxQueryGb: 'logAnalytics:BasicAuxQuery',
    monitorAlertRuleCount: 'monitor:AlertRule',
    networkInterAzEgressGb: 'network:InterAzEgress',
    anfFlexibleThroughputMiBps: 'anf:flexibleThroughput',
    privateEndpointCount: 'privateEndpoint:Standard',
    privateDnsZoneCount: 'privateDnsZone:Zone',
    natGatewayFlowlogsGb: 'natGatewayFlowlogs:V1',
    bastionCount: 'bastion:Standard',
    erGatewayCount: 'erGateway:Standard',
  };

  function utf8Bytes(s) {
    if (typeof Buffer !== 'undefined') return Buffer.byteLength(s, 'utf8');
    if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(s).length;
    return s.length;
  }

  function round2(n) {
    return Number(Number(n || 0).toFixed(2));
  }

  function round6(n) {
    return Number(Number(n || 0).toFixed(6));
  }

  function hasTraversalSegment(val) {
    return String(val || '').split('/').some((seg) => seg === '.' || seg === '..');
  }

  function checkArmResourceId(value, name) {
    const v = core.check(value, PATTERNS.armResourceId, name || 'armResourceId');
    if (hasTraversalSegment(v)) {
      throw new Error(`${name || 'armResourceId'} must not contain "." or ".." path segments.`);
    }
    return v;
  }

  function checkArmProviderType(value, name, expectedProvider, expectedTypes) {
    const v = checkArmResourceId(value, name);
    const segs = v.split('/');
    if (
      segs.length < 9
      || segs[1].toLowerCase() !== 'subscriptions'
      || segs[3].toLowerCase() !== 'resourcegroups'
      || segs[5].toLowerCase() !== 'providers'
    ) {
      throw new Error(`${name} must be a valid provider-scoped ARM resource ID.`);
    }
    if (segs[6].toLowerCase() !== expectedProvider.toLowerCase()) {
      throw new Error(`${name} must use provider "${expectedProvider}" (got "${segs[6]}").`);
    }
    if (expectedTypes.length === 1) {
      if (segs.length !== 9 || segs[7].toLowerCase() !== expectedTypes[0].toLowerCase()) {
        throw new Error(`${name} must be a "${expectedProvider}/${expectedTypes[0]}" resource ID.`);
      }
    } else if (expectedTypes.length === 2) {
      if (
        segs.length !== 11
        || segs[7].toLowerCase() !== expectedTypes[0].toLowerCase()
        || segs[9].toLowerCase() !== expectedTypes[1].toLowerCase()
      ) {
        throw new Error(`${name} must be a "${expectedProvider}/${expectedTypes[0]}/${expectedTypes[1]}" resource ID.`);
      }
    }
    return v;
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

  function scanJsonKeysAndDepth(text, maxDepth) {
    const stack = [];
    const n = text.length;
    let i = 0;

    const skipWs = () => {
      while (i < n && (text[i] === ' ' || text[i] === '\t' || text[i] === '\r' || text[i] === '\n')) i++;
    };

    const readStringToken = () => {
      const start = i;
      i++; // skip opening "
      while (i < n) {
        const ch = text[i];
        if (ch === '\\') {
          i += 2;
          continue;
        }
        if (ch === '"') {
          i++;
          return JSON.parse(text.slice(start, i));
        }
        i++;
      }
      return null;
    };

    const markValueDone = () => {
      if (stack.length > 0 && stack[stack.length - 1].type === 'object') {
        stack[stack.length - 1].expect = 'commaOrEnd';
      }
    };

    while (i < n) {
      skipWs();
      if (i >= n) break;
      const ch = text[i];
      const top = stack.length > 0 ? stack[stack.length - 1] : null;

      if (top && top.type === 'object' && top.expect === 'key') {
        if (ch === '}') {
          stack.pop();
          i++;
          markValueDone();
          continue;
        }
        if (ch === '"') {
          const key = readStringToken();
          if (key === null) return; // let JSON.parse report syntax error
          const lower = key.toLowerCase();
          if (RESERVED_JSON_KEYS.has(lower)) {
            throw new Error(`Rejected disallowed JSON key "${key}" (prototype-pollution or PowerShell-reserved).`);
          }
          if (top.seen.has(lower)) {
            throw new Error(`Rejected duplicate JSON key "${key}" (case-insensitive).`);
          }
          top.seen.add(lower);
          top.expect = 'colon';
          continue;
        }
        return; // let JSON.parse report syntax error
      }

      if (top && top.type === 'object' && top.expect === 'colon') {
        if (ch === ':') {
          top.expect = 'value';
          i++;
          continue;
        }
        return;
      }

      if (ch === '{') {
        if (stack.length + 1 > maxDepth) {
          throw new Error(`JSON nesting depth exceeds maximum (${maxDepth}).`);
        }
        stack.push({ type: 'object', seen: new Set(), expect: 'key' });
        i++;
      } else if (ch === '[') {
        if (stack.length + 1 > maxDepth) {
          throw new Error(`JSON nesting depth exceeds maximum (${maxDepth}).`);
        }
        stack.push({ type: 'array' });
        i++;
      } else if (ch === '}' || ch === ']') {
        stack.pop();
        i++;
        markValueDone();
      } else if (ch === ',') {
        if (top && top.type === 'object') top.expect = 'key';
        i++;
      } else if (ch === '"') {
        if (readStringToken() === null) return;
        markValueDone();
      } else {
        while (i < n && !' \t\r\n,}]'.includes(text[i])) i++;
        markValueDone();
      }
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
    scanJsonKeysAndDepth(text, maxDepth);
    const parsed = JSON.parse(text);
    const checkDepth = (val, d) => {
      if (d > maxDepth) throw new Error(`JSON nesting depth exceeds maximum (${maxDepth}).`);
      if (!val || typeof val !== 'object') return;
      if (Array.isArray(val)) {
        for (const item of val) checkDepth(item, d + 1);
      } else {
        const seen = new Set();
        for (const k of Object.keys(val)) {
          const lower = k.toLowerCase();
          if (RESERVED_JSON_KEYS.has(lower)) {
            throw new Error(`Rejected disallowed JSON key "${k}" (prototype-pollution or PowerShell-reserved).`);
          }
          if (seen.has(lower)) {
            throw new Error(`Rejected duplicate JSON key "${k}" (case-insensitive).`);
          }
          seen.add(lower);
          checkDepth(val[k], d + 1);
        }
      }
    };
    checkDepth(parsed, 1);
    return parsed;
  }

  // Extended secret masking covering quoted passwords with spaces, extra key names, PEM blocks, provider tokens, and hex keys.
  function maskDeploySecrets(input) {
    let count = 0;
    const inc = (rep) => () => { count++; return rep; };
    const keep = (rep) => (all, pre) => { count++; return pre + rep; };
    let text = String(input || '')
      .replace(SMUGGLE_BMP_RE, '')
      .replace(ASTRAL_TAG_GLOBAL_RE, '');
    text = text
      .replace(/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g, inc('<secret>'))
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|password|passwd|pwd|apiKey|api_key)\\?["']?\s*[=:]\s*)\\"([^"\r\n\\]+)\\"/gi, (_, pre) => { count++; return `${pre}\\"<secret>\\"`; })
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|password|passwd|pwd|apiKey|api_key)["']?\s*[=:]\s*)"([^"\r\n]+)"/gi, (_, pre) => { count++; return `${pre}"<secret>"`; })
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|password|passwd|pwd|apiKey|api_key)["']?\s*[=:]\s*)'([^'\r\n]+)'/gi, (_, pre) => { count++; return `${pre}'<secret>'`; })
      .replace(/((?:connectionString|connection_string)["']?\s*[=:]\s*)["']?[^"'\r\n]+["']?/gi, keep('<secret>'))
      .replace(/(DefaultEndpointsProtocol=)(?!<)[^;\s"']+/gi, keep('<secret>'))
      .replace(/(SharedAccessSignature=)(?!<)[^\s"';\}]+/gi, keep('<secret>'))
      .replace(/((?:[?&]|%3F|%26|\b)(?:sig|se|sv)(?:=|%3D))(?!<)[^&\s"']+/gi, keep('<secret>'))
      .replace(/\b(?:AKIA[0-9A-Z]{16}|(?:ghp|gho|ghu|ghs|ghr|github_pat|glpat|sk|xoxb)[_-][A-Za-z0-9_-]{10,})\b/g, inc('<token>'))
      .replace(/(Authorization["']?\s*[:=]\s*["']?(?:Basic|Token|SAS|Digest)\s+)[^\s"',;\}]+/gi, keep('<token>'))
      .replace(/((?:SharedAccessKey|AccountKey|InstrumentationKey|clientSecret|client_secret|sasToken|sas_token|apiKey|api_key)["']?\s*[=:]\s*)(?!<)[^\s"',;\}]+/gi, keep('<secret>'))
      .replace(/\b[0-9a-f]{64,}\b/gi, () => { count++; return '<secret>'; });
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
    if (typeof masked.existingVnetResourceId === 'string' && PATTERNS.armResourceId.test(masked.existingVnetResourceId) && !hasTraversalSegment(masked.existingVnetResourceId)) {
      out.existingVnetResourceId = masked.existingVnetResourceId;
    }
    if (typeof masked.virtualMachineSize === 'string' && PATTERNS.vmSize.test(masked.virtualMachineSize)) out.virtualMachineSize = masked.virtualMachineSize;
    if (Number.isInteger(masked.sessionHostCount) && masked.sessionHostCount >= 1 && masked.sessionHostCount <= 500) out.sessionHostCount = masked.sessionHostCount;
    return out;
  }

  function scanCafSecurityAndNulls(val, path) {
    if (val === null) {
      throw new Error(`Rejected explicit null at ${path}.`);
    }
    if (typeof val === 'string') {
      if (CONTROL_RE.test(val) || SMUGGLING_CHAR_RE_TEST.test(val) || ASTRAL_TAG_TEST_RE.test(val)) {
        throw new Error(`Rejected control or invisible Unicode character at ${path}.`);
      }
      return;
    }
    if (Array.isArray(val)) {
      for (let i = 0; i < val.length; i++) {
        scanCafSecurityAndNulls(val[i], `${path}[${i}]`);
      }
      return;
    }
    if (typeof val === 'object') {
      const seen = new Set();
      for (const k of Object.keys(val)) {
        const lower = k.toLowerCase();
        if (RESERVED_JSON_KEYS.has(lower)) {
          throw new Error(`Rejected disallowed JSON key "${k}" at ${path}.`);
        }
        if (seen.has(lower)) {
          throw new Error(`Rejected duplicate JSON key "${k}" at ${path}.`);
        }
        seen.add(lower);
        if (CONTROL_RE.test(k) || SMUGGLING_CHAR_RE_TEST.test(k) || ASTRAL_TAG_TEST_RE.test(k)) {
          throw new Error(`Rejected control or invisible Unicode character in key "${k}" at ${path}.`);
        }
        if (SECURE_STRING_KEYS.includes(k) || CAF_SECRET_KEY_SUBSTRINGS.some((sub) => lower.includes(sub))) {
          throw new Error(`Rejected secret-like key "${k}" at ${path}.`);
        }
        scanCafSecurityAndNulls(val[k], `${path}.${k}`);
      }
    }
  }
  const SMUGGLING_CHAR_RE_TEST = /[\u0080-\u009f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/;

  function validateNamingConventionObject(nc) {
    if (!nc || typeof nc !== 'object' || Array.isArray(nc)) {
      throw new Error('namingConvention must be an object.');
    }
    const cleanNc = {};
    const allowedNcKeys = new Set([
      'components', 'delimiter', 'workload', 'environment', 'customToken1', 'customToken2',
      'resourceTypeCodes', 'locationAbbreviation', 'cpLocationAbbreviation', 'vmsLocationAbbreviation',
      'fslogixProfileStoragePrefix', 'fslogixOfficeStoragePrefix', 'imageManagementStoragePrefix',
      'keyVaultNameOverride', 'virtualMachineNameConvOverride',
      'virtualMachineDiskNameConvOverride', 'virtualMachineNicNameConvOverride',
    ]);
    const ncKeys = Object.keys(nc);
    if (ncKeys.length > 17) throw new Error('namingConvention exceeds maximum 17 properties.');
    for (const k of ncKeys) {
      if (!allowedNcKeys.has(k)) {
        throw new Error(`Unsupported namingConvention property "${k}".`);
      }
    }
    if (nc.components !== undefined) {
      if (!Array.isArray(nc.components) || nc.components.length < 2 || nc.components.length > 7) {
        throw new Error('namingConvention.components must be an array of 2..7 items.');
      }
      const seenComp = new Set();
      for (const comp of nc.components) {
        if (typeof comp !== 'string' || !ALLOWED_NAMING_COMPONENTS.has(comp) || seenComp.has(comp)) {
          throw new Error(`Invalid or duplicate namingConvention.components item "${String(comp)}".`);
        }
        seenComp.add(comp);
      }
      cleanNc.components = nc.components.slice();
    }
    if (nc.delimiter !== undefined) {
      if (!['-', '_', ''].includes(nc.delimiter)) {
        throw new Error('namingConvention.delimiter must be "-", "_", or "".');
      }
      cleanNc.delimiter = nc.delimiter;
    }
    for (const tokKey of [
      'workload', 'environment', 'customToken1', 'customToken2',
      'locationAbbreviation', 'cpLocationAbbreviation', 'vmsLocationAbbreviation',
    ]) {
      if (nc[tokKey] !== undefined) {
        if (typeof nc[tokKey] !== 'string' || !PATTERNS.cafToken.test(nc[tokKey])) {
          throw new Error(`Invalid namingConvention.${tokKey} value.`);
        }
        cleanNc[tokKey] = nc[tokKey];
      }
    }
    if (nc.resourceTypeCodes !== undefined) {
      if (!nc.resourceTypeCodes || typeof nc.resourceTypeCodes !== 'object' || Array.isArray(nc.resourceTypeCodes)) {
        throw new Error('namingConvention.resourceTypeCodes must be an object.');
      }
      const rtcEntries = Object.entries(nc.resourceTypeCodes);
      if (rtcEntries.length > 40) throw new Error('namingConvention.resourceTypeCodes exceeds maximum 40 entries.');
      const cleanRtc = {};
      for (const [rk, rv] of rtcEntries) {
        if (!ALLOWED_RESOURCE_TYPE_CODES.has(rk)) {
          throw new Error(`Unsupported resourceTypeCodes key "${rk}".`);
        }
        if (typeof rv !== 'string' || !PATTERNS.resourceTypeCode.test(rv)) {
          throw new Error(`Invalid resourceTypeCodes.${rk} value.`);
        }
        cleanRtc[rk] = rv;
      }
      cleanNc.resourceTypeCodes = cleanRtc;
    }
    for (const pKey of ['fslogixProfileStoragePrefix', 'fslogixOfficeStoragePrefix']) {
      if (nc[pKey] !== undefined) {
        if (typeof nc[pKey] !== 'string' || !PATTERNS.storagePrefix13.test(nc[pKey])) {
          throw new Error(`Invalid namingConvention.${pKey} value.`);
        }
        cleanNc[pKey] = nc[pKey];
      }
    }
    if (nc.imageManagementStoragePrefix !== undefined) {
      if (typeof nc.imageManagementStoragePrefix !== 'string' || !PATTERNS.storagePrefix5.test(nc.imageManagementStoragePrefix)) {
        throw new Error('Invalid namingConvention.imageManagementStoragePrefix value.');
      }
      cleanNc.imageManagementStoragePrefix = nc.imageManagementStoragePrefix;
    }
    if (nc.keyVaultNameOverride !== undefined) {
      if (typeof nc.keyVaultNameOverride !== 'string' || !KV_NAME_OVERRIDE_RE.test(nc.keyVaultNameOverride)) {
        throw new Error('Invalid namingConvention.keyVaultNameOverride value.');
      }
      cleanNc.keyVaultNameOverride = nc.keyVaultNameOverride;
    }
    if (nc.virtualMachineNameConvOverride !== undefined) {
      if (typeof nc.virtualMachineNameConvOverride !== 'string' || !PATTERNS.vmNameConvOverride.test(nc.virtualMachineNameConvOverride)) {
        throw new Error('Invalid namingConvention.virtualMachineNameConvOverride value.');
      }
      cleanNc.virtualMachineNameConvOverride = nc.virtualMachineNameConvOverride;
    }
    for (const dKey of ['virtualMachineDiskNameConvOverride', 'virtualMachineNicNameConvOverride']) {
      if (nc[dKey] !== undefined) {
        if (typeof nc[dKey] !== 'string' || !PATTERNS.vmDiskOrNicConvOverride.test(nc[dKey])) {
          throw new Error(`Invalid namingConvention.${dKey} value.`);
        }
        cleanNc[dKey] = nc[dKey];
      }
    }
    return cleanNc;
  }

  function validateResourceGroupOverridesObject(raw) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
      throw new Error('resourceGroupOverrides must be an object.');
    }
    const rgo = {};
    const entries = Object.entries(raw);
    if (entries.length > 5) throw new Error('resourceGroupOverrides exceeds maximum 5 properties.');
    for (const [k, v] of entries) {
      if (!ALLOWED_RG_OVERRIDE_KEYS.has(k)) {
        throw new Error(`Unsupported resourceGroupOverrides key "${k}".`);
      }
      if (typeof v !== 'string' || !STRICT_RG_NAME_RE.test(v)) {
        throw new Error(`Invalid resourceGroupOverrides.${k} value.`);
      }
      rgo[k] = v;
    }
    return rgo;
  }

  function validateCafBindingObject(doc, expectedLayer) {
    if (!doc || typeof doc !== 'object' || Array.isArray(doc)) {
      throw new Error('CAF binding must be a JSON object.');
    }
    scanCafSecurityAndNulls(doc, '$');
    for (const k of Object.keys(doc)) {
      if (!CAF_BINDING_TOP_KEYS.has(k)) {
        throw new Error(`Unsupported CAF binding property "${k}".`);
      }
    }
    if (doc.$schema !== undefined && (typeof doc.$schema !== 'string' || doc.$schema.length > 256)) {
      throw new Error('Invalid $schema in CAF binding.');
    }
    if (doc.schema !== 'avd-caf-binding/v1') {
      throw new Error(`Unsupported CAF binding schema "${String(doc.schema)}"; expected "avd-caf-binding/v1".`);
    }
    if (doc.layer !== 'org' && doc.layer !== 'stamp') {
      throw new Error(`Invalid CAF binding layer "${String(doc.layer)}"; expected "org" or "stamp".`);
    }
    if (expectedLayer && doc.layer !== expectedLayer) {
      throw new Error(`Expected CAF binding layer "${expectedLayer}", got "${doc.layer}".`);
    }
    if (doc.profileName !== undefined && (typeof doc.profileName !== 'string' || !CAF_PROFILE_NAME_RE.test(doc.profileName))) {
      throw new Error('Invalid CAF binding profileName.');
    }

    const out = { schema: 'avd-caf-binding/v1', layer: doc.layer };
    if (doc.$schema !== undefined) out.$schema = doc.$schema;
    if (doc.profileName !== undefined) out.profileName = doc.profileName;

    if (doc.tenantId !== undefined) {
      out.tenantId = core.check(doc.tenantId, PATTERNS.guid, 'tenantId');
    }
    if (doc.targetSubscriptionId !== undefined) {
      out.targetSubscriptionId = core.check(doc.targetSubscriptionId, PATTERNS.guid, 'targetSubscriptionId');
    }
    if (doc.approvedSubscriptions !== undefined) {
      if (!Array.isArray(doc.approvedSubscriptions) || doc.approvedSubscriptions.length < 1 || doc.approvedSubscriptions.length > 50) {
        throw new Error('approvedSubscriptions must be an array of 1..50 GUIDs.');
      }
      const seen = new Set();
      out.approvedSubscriptions = doc.approvedSubscriptions.map((s, idx) => {
        const g = core.check(s, PATTERNS.guid, `approvedSubscriptions[${idx}]`);
        const low = g.toLowerCase();
        if (seen.has(low)) throw new Error(`Duplicate subscription in approvedSubscriptions[${idx}].`);
        seen.add(low);
        return g;
      });
    }

    if (doc.layer === 'org') {
      if (!out.tenantId) throw new Error('C37 org layer requires tenantId.');
      if (!out.approvedSubscriptions) throw new Error('C37 org layer requires approvedSubscriptions.');
    } else {
      if (doc.identifier === undefined) throw new Error('C37 stamp layer requires identifier.');
      if (doc.virtualMachineNamePrefix === undefined) throw new Error('C37 stamp layer requires virtualMachineNamePrefix.');
      if (!out.targetSubscriptionId) throw new Error('C37 stamp layer requires targetSubscriptionId.');
    }

    if (doc.identifier !== undefined) {
      out.identifier = core.check(doc.identifier, PATTERNS.prefix, 'identifier');
    }
    if (doc.virtualMachineNamePrefix !== undefined) {
      out.virtualMachineNamePrefix = core.check(doc.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix');
    }

    for (const refKey of ['monitoringSubscription', 'privateDnsZonesSubscription', 'connectivitySubscription']) {
      if (doc[refKey] !== undefined) {
        const r = doc[refKey];
        if (!r || typeof r !== 'object' || Array.isArray(r)) {
          throw new Error(`${refKey} must be an object.`);
        }
        for (const rk of Object.keys(r)) {
          if (rk !== 'subscriptionId' && rk !== 'readOnlyPlatformSubscription') {
            throw new Error(`Unsupported ${refKey}.${rk} property.`);
          }
        }
        const subId = core.check(r.subscriptionId, PATTERNS.guid, `${refKey}.subscriptionId`);
        if (r.readOnlyPlatformSubscription !== undefined && typeof r.readOnlyPlatformSubscription !== 'boolean') {
          throw new Error(`${refKey}.readOnlyPlatformSubscription must be boolean.`);
        }
        out[refKey] = {
          subscriptionId: subId,
          readOnlyPlatformSubscription: Boolean(r.readOnlyPlatformSubscription),
        };
      }
    }

    if (doc.naming !== undefined) {
      out.naming = validateNamingConventionObject(doc.naming);
    }

    if (doc.tagging !== undefined) {
      const t = doc.tagging;
      if (!t || typeof t !== 'object' || Array.isArray(t)) {
        throw new Error('tagging must be an object.');
      }
      const allowedT = new Set(['requiredTagKeys', 'standardTags', 'customTags', 'costAllocationStrategy', 'scalingPlanExclusionTag']);
      for (const tk of Object.keys(t)) {
        if (!allowedT.has(tk)) throw new Error(`Unsupported tagging.${tk} property.`);
      }
      const cleanT = {};
      if (t.requiredTagKeys !== undefined) {
        if (!Array.isArray(t.requiredTagKeys) || t.requiredTagKeys.length > 50) {
          throw new Error('tagging.requiredTagKeys must be an array of <= 50 tag keys.');
        }
        const seen = new Set();
        cleanT.requiredTagKeys = t.requiredTagKeys.map((k, idx) => {
          if (typeof k !== 'string' || !PATTERNS.tagKeyAscii.test(k) || ASTRAL_TAG_TEST_RE.test(k)) {
            throw new Error(`Invalid tag key at tagging.requiredTagKeys[${idx}].`);
          }
          const low = k.toLowerCase();
          if (RESERVED_LAB_TAG_KEYS.has(low)) {
            throw new Error(`Reserved lab tag key rejected at tagging.requiredTagKeys[${idx}].`);
          }
          if (seen.has(low)) {
            throw new Error(`Duplicate case-insensitive tag key at tagging.requiredTagKeys[${idx}].`);
          }
          seen.add(low);
          return k;
        });
      }
      if (t.standardTags !== undefined) {
        if (!t.standardTags || typeof t.standardTags !== 'object' || Array.isArray(t.standardTags)) {
          throw new Error('tagging.standardTags must be an object.');
        }
        const cleanStd = {};
        for (const [sk, sv] of Object.entries(t.standardTags)) {
          if (!CAF_STANDARD_TAG_KEYS.has(sk)) {
            throw new Error(`Unsupported tagging.standardTags key "${sk}".`);
          }
          if (typeof sv !== 'string' || !PATTERNS.tagValueSafe.test(sv) || ASTRAL_TAG_TEST_RE.test(sv)) {
            throw new Error(`Invalid value at tagging.standardTags.${sk}.`);
          }
          cleanStd[sk] = sv;
        }
        cleanT.standardTags = cleanStd;
      }
      if (t.customTags !== undefined) {
        if (!t.customTags || typeof t.customTags !== 'object' || Array.isArray(t.customTags)) {
          throw new Error('tagging.customTags must be an object.');
        }
        const entries = Object.entries(t.customTags);
        if (entries.length > 50) throw new Error('tagging.customTags exceeds maximum 50 entries.');
        const cleanCust = {};
        const seen = new Set();
        for (let i = 0; i < entries.length; i++) {
          const [ck, cv] = entries[i];
          if (typeof ck !== 'string' || !PATTERNS.tagKeyAscii.test(ck) || ASTRAL_TAG_TEST_RE.test(ck)) {
            throw new Error(`Invalid key at tagging.customTags[${i}].`);
          }
          const low = ck.toLowerCase();
          if (RESERVED_LAB_TAG_KEYS.has(low)) {
            throw new Error(`Reserved lab tag key rejected at tagging.customTags[${i}].`);
          }
          if (seen.has(low)) {
            throw new Error(`Duplicate case-insensitive key at tagging.customTags[${i}].`);
          }
          seen.add(low);
          if (typeof cv !== 'string' || !PATTERNS.tagValueSafe.test(cv) || ASTRAL_TAG_TEST_RE.test(cv)) {
            throw new Error(`Invalid value at tagging.customTags[${i}].`);
          }
          cleanCust[ck] = cv;
        }
        cleanT.customTags = cleanCust;
      }
      if (t.costAllocationStrategy !== undefined) {
        if (!['direct-tags', 'cm-resource-parent', 'both'].includes(t.costAllocationStrategy)) {
          throw new Error(`Invalid tagging.costAllocationStrategy "${t.costAllocationStrategy}".`);
        }
        cleanT.costAllocationStrategy = t.costAllocationStrategy;
      }
      if (t.scalingPlanExclusionTag !== undefined) {
        if (typeof t.scalingPlanExclusionTag !== 'string' || t.scalingPlanExclusionTag.length > 128 || !PATTERNS.tagKeyAscii.test(t.scalingPlanExclusionTag)) {
          throw new Error('Invalid tagging.scalingPlanExclusionTag.');
        }
        cleanT.scalingPlanExclusionTag = t.scalingPlanExclusionTag;
      }
      out.tagging = cleanT;
    }

    if (doc.resourceGroups !== undefined) {
      const rg = doc.resourceGroups;
      if (!rg || typeof rg !== 'object' || Array.isArray(rg)) {
        throw new Error('resourceGroups must be an object.');
      }
      for (const rk of Object.keys(rg)) {
        if (rk !== 'strategy' && rk !== 'overrides') {
          throw new Error(`Unsupported resourceGroups.${rk} property.`);
        }
      }
      const cleanRg = {};
      if (rg.strategy !== undefined) {
        if (!['layered', 'consolidated', 'existing-precreated', 'undecided'].includes(rg.strategy)) {
          throw new Error(`Invalid resourceGroups.strategy "${rg.strategy}".`);
        }
        cleanRg.strategy = rg.strategy;
      }
      if (rg.overrides !== undefined) {
        cleanRg.overrides = validateResourceGroupOverridesObject(rg.overrides);
      }
      out.resourceGroups = cleanRg;
    }

    if (doc.platformReferences !== undefined) {
      const pr = doc.platformReferences;
      if (!pr || typeof pr !== 'object' || Array.isArray(pr)) {
        throw new Error('platformReferences must be an object.');
      }
      const allowedPr = new Set([
        'existingVnetResourceId', 'existingSubnetResourceId',
        'existingLogAnalyticsWorkspaceResourceId', 'existingKeyVaultResourceId',
        'managementGroupScopeNote',
      ]);
      const cleanPr = {};
      const platTypeMap = {
        existingVnetResourceId: ['Microsoft.Network', ['virtualNetworks']],
        existingSubnetResourceId: ['Microsoft.Network', ['virtualNetworks', 'subnets']],
        existingLogAnalyticsWorkspaceResourceId: ['Microsoft.OperationalInsights', ['workspaces']],
        existingKeyVaultResourceId: ['Microsoft.KeyVault', ['vaults']],
      };
      for (const [pk, pv] of Object.entries(pr)) {
        if (!allowedPr.has(pk)) throw new Error(`Unsupported platformReferences.${pk} property.`);
        if (pk === 'managementGroupScopeNote') {
          if (typeof pv !== 'string' || pv.length < 1 || pv.length > 240 || !PATTERNS.tagValueSafe.test(pv)) {
            throw new Error('Invalid platformReferences.managementGroupScopeNote.');
          }
          cleanPr[pk] = pv;
        } else {
          const [provider, types] = platTypeMap[pk];
          cleanPr[pk] = checkArmProviderType(pv, `platformReferences.${pk}`, provider, types);
        }
      }
      out.platformReferences = cleanPr;
    }

    if (doc.subscriptionGovernance !== undefined) {
      const sg = doc.subscriptionGovernance;
      if (!sg || typeof sg !== 'object' || Array.isArray(sg)) {
        throw new Error('subscriptionGovernance must be an object.');
      }
      const allowedSg = new Set([
        'enablePolicyGuardrails', 'allowedLocations', 'deployActivityLog',
        'monthlyBudgetAmount', 'budgetActionGroupId', 'autoShutdownBudgetPercent',
      ]);
      for (const sk of Object.keys(sg)) {
        if (!allowedSg.has(sk)) throw new Error(`Unsupported subscriptionGovernance.${sk} property.`);
      }
      const cleanSg = {};
      if (sg.enablePolicyGuardrails !== undefined) {
        if (typeof sg.enablePolicyGuardrails !== 'boolean') throw new Error('subscriptionGovernance.enablePolicyGuardrails must be boolean.');
        cleanSg.enablePolicyGuardrails = sg.enablePolicyGuardrails;
      }
      if (sg.deployActivityLog !== undefined) {
        if (typeof sg.deployActivityLog !== 'boolean') throw new Error('subscriptionGovernance.deployActivityLog must be boolean.');
        cleanSg.deployActivityLog = sg.deployActivityLog;
      }
      if (sg.allowedLocations !== undefined) {
        if (!Array.isArray(sg.allowedLocations) || sg.allowedLocations.length > 20) {
          throw new Error('subscriptionGovernance.allowedLocations must be an array of <= 20 regions.');
        }
        const seenLoc = new Set();
        cleanSg.allowedLocations = sg.allowedLocations.map((loc, idx) => {
          const r = core.check(loc, PATTERNS.region, `subscriptionGovernance.allowedLocations[${idx}]`);
          if (seenLoc.has(r)) throw new Error(`Duplicate region in subscriptionGovernance.allowedLocations[${idx}].`);
          seenLoc.add(r);
          return r;
        });
      }
      if (sg.monthlyBudgetAmount !== undefined) {
        if (typeof sg.monthlyBudgetAmount !== 'number' || !Number.isInteger(sg.monthlyBudgetAmount) || sg.monthlyBudgetAmount < 1 || sg.monthlyBudgetAmount > 10000000) {
          throw new Error('subscriptionGovernance.monthlyBudgetAmount must be integer 1..10000000.');
        }
        cleanSg.monthlyBudgetAmount = sg.monthlyBudgetAmount;
      }
      if (sg.budgetActionGroupId !== undefined) {
        cleanSg.budgetActionGroupId = checkArmProviderType(
          sg.budgetActionGroupId,
          'subscriptionGovernance.budgetActionGroupId',
          'Microsoft.Insights',
          ['actionGroups']
        );
      }
      if (sg.autoShutdownBudgetPercent !== undefined) {
        if (typeof sg.autoShutdownBudgetPercent !== 'number' || !Number.isInteger(sg.autoShutdownBudgetPercent) || sg.autoShutdownBudgetPercent < 1 || sg.autoShutdownBudgetPercent > 200) {
          throw new Error('subscriptionGovernance.autoShutdownBudgetPercent must be integer 1..200.');
        }
        if (!cleanSg.budgetActionGroupId) {
          throw new Error('subscriptionGovernance.autoShutdownBudgetPercent requires budgetActionGroupId.');
        }
        cleanSg.autoShutdownBudgetPercent = sg.autoShutdownBudgetPercent;
      }
      out.subscriptionGovernance = cleanSg;
    }

    return out;
  }

  function parseCafBinding(rawText) {
    const parsed = parseJsonSafe(rawText);
    return validateCafBindingObject(parsed);
  }

  function mergeCafBindings(orgDoc, stampDoc, baseConfig) {
    const base = baseConfig && typeof baseConfig === 'object' ? { ...baseConfig } : {};
    const org = orgDoc ? validateCafBindingObject(orgDoc, 'org') : null;
    const stamp = stampDoc ? validateCafBindingObject(stampDoc, 'stamp') : null;
    if (!org && !stamp) return base;

    // 1. Tenant & approvedSubscriptions cross-layer consistency
    if (org && stamp && org.tenantId && stamp.tenantId && org.tenantId.toLowerCase() !== stamp.tenantId.toLowerCase()) {
      throw new Error('C37 tenantId mismatch between org and stamp bindings.');
    }
    const c37Tenant = (stamp && stamp.tenantId) || (org && org.tenantId) || base.tenantId;
    if (c37Tenant) base.tenantId = c37Tenant;

    const orgSubs = org && org.approvedSubscriptions ? org.approvedSubscriptions : null;
    const stampSubs = stamp && stamp.approvedSubscriptions ? stamp.approvedSubscriptions : null;
    if (orgSubs && stampSubs) {
      const orgSet = new Set(orgSubs.map((s) => s.toLowerCase()));
      for (const s of stampSubs) {
        if (!orgSet.has(s.toLowerCase())) {
          throw new Error(`C37 stamp approvedSubscription "${s}" is not a subset of org approvedSubscriptions.`);
        }
      }
    }
    const c37Approved = stampSubs || orgSubs || (Array.isArray(base.approvedSubscriptions) && base.approvedSubscriptions.length > 0 ? base.approvedSubscriptions : null);
    const seenApproved = new Set();
    const approvedSubs = [];
    if (c37Approved) {
      for (const s of c37Approved) {
        const checked = core.check(String(s).trim(), PATTERNS.guid, 'approvedSubscriptions');
        const low = checked.toLowerCase();
        if (!seenApproved.has(low)) {
          seenApproved.add(low);
          approvedSubs.push(checked);
        }
      }
      base.approvedSubscriptions = approvedSubs;
    }

    const resolvedTargetSub = (stamp && stamp.targetSubscriptionId) || (org && org.targetSubscriptionId) || base.targetSubscriptionId || base.subscriptionId;
    if (resolvedTargetSub) {
      const checkedTarget = core.check(resolvedTargetSub, PATTERNS.guid, 'targetSubscriptionId');
      if (seenApproved.size > 0 && !seenApproved.has(checkedTarget.toLowerCase())) {
        throw new Error(`targetSubscriptionId "${checkedTarget}" must be included in approvedSubscriptions.`);
      }
      if (seenApproved.size === 0) {
        seenApproved.add(checkedTarget.toLowerCase());
      }
      base.targetSubscriptionId = checkedTarget;
      if (base.subscriptionId !== undefined) base.subscriptionId = checkedTarget;
    }

    if ((stamp && stamp.identifier) || (org && org.identifier)) {
      base.identifier = (stamp && stamp.identifier) || org.identifier;
    }
    if ((stamp && stamp.virtualMachineNamePrefix) || (org && org.virtualMachineNamePrefix)) {
      base.virtualMachineNamePrefix = (stamp && stamp.virtualMachineNamePrefix) || org.virtualMachineNamePrefix;
    }

    // 2. Cross-subscription refs & readOnlyPlatformSubscriptions (never emit connectivitySubscriptionId)
    const roSubs = [];
    const seenRo = new Set();
    if (Array.isArray(base.readOnlyPlatformSubscriptions)) {
      for (const s of base.readOnlyPlatformSubscriptions) {
        const checked = core.check(String(s).trim(), PATTERNS.guid, 'readOnlyPlatformSubscriptions');
        const low = checked.toLowerCase();
        if (seenApproved.has(low)) {
          throw new Error(`Subscription "${checked}" cannot appear in both approvedSubscriptions and readOnlyPlatformSubscriptions.`);
        }
        if (!seenRo.has(low)) {
          seenRo.add(low);
          roSubs.push(checked);
        }
      }
    }

    for (const refKey of ['monitoringSubscription', 'privateDnsZonesSubscription', 'connectivitySubscription']) {
      const refObj = (stamp && stamp[refKey]) || (org && org[refKey]);
      if (!refObj) continue;
      const subId = core.check(refObj.subscriptionId, PATTERNS.guid, `${refKey}.subscriptionId`);
      const low = subId.toLowerCase();
      if (refObj.readOnlyPlatformSubscription === true) {
        if (seenApproved.has(low)) {
          throw new Error(`Subscription "${subId}" in ${refKey} cannot appear in both approvedSubscriptions and readOnlyPlatformSubscriptions.`);
        }
        if (!seenRo.has(low)) {
          seenRo.add(low);
          roSubs.push(subId);
        }
      } else {
        if (seenApproved.size > 0 && !seenApproved.has(low)) {
          throw new Error(`Subscription "${subId}" in ${refKey} must be in approvedSubscriptions unless marked readOnlyPlatformSubscription: true.`);
        }
        if (seenRo.has(low)) {
          throw new Error(`Subscription "${subId}" in ${refKey} cannot be both read-only and read-write.`);
        }
      }
      if (refKey === 'monitoringSubscription') base.monitoringSubscriptionId = subId;
      else if (refKey === 'privateDnsZonesSubscription') base.privateDnsZonesSubscriptionId = subId;
    }
    if (roSubs.length > 0) base.readOnlyPlatformSubscriptions = roSubs;

    // 3. Naming merge & component/token guards
    const orgNaming = (org && org.naming) || null;
    const stampNaming = (stamp && stamp.naming) || null;
    if (orgNaming || stampNaming || base.namingConvention) {
      const mergedNaming = { ...(orgNaming || {}) };
      if (stampNaming) {
        for (const [k, v] of Object.entries(stampNaming)) {
          if (k === 'resourceTypeCodes') continue;
          mergedNaming[k] = Array.isArray(v) ? v.slice() : v;
        }
      }
      if (base.namingConvention && typeof base.namingConvention === 'object') {
        for (const [k, v] of Object.entries(base.namingConvention)) {
          if (k === 'resourceTypeCodes') continue;
          mergedNaming[k] = Array.isArray(v) ? v.slice() : v;
        }
      }
      const mergedRtc = {
        ...((orgNaming && orgNaming.resourceTypeCodes) || {}),
        ...((stampNaming && stampNaming.resourceTypeCodes) || {}),
        ...((base.namingConvention && base.namingConvention.resourceTypeCodes) || {}),
      };
      if (Object.keys(mergedRtc).length > 0) mergedNaming.resourceTypeCodes = mergedRtc;

      const effComponents = mergedNaming.components || ['resourceType', 'workload', 'purpose', 'location'];
      if (!effComponents.includes('purpose')) {
        throw new Error('C37 naming.components must include "purpose".');
      }
      for (const reqTok of ['environment', 'customToken1', 'customToken2']) {
        if (effComponents.includes(reqTok) && !mergedNaming[reqTok]) {
          throw new Error(`C37 naming.${reqTok} is required when "${reqTok}" is listed in naming.components.`);
        }
      }
      if (mergedNaming.fslogixOfficeStoragePrefix && (base.deployFSLogixStorage === false || base.storageBackend === 'anf')) {
        throw new Error('C37 naming.fslogixOfficeStoragePrefix is invalid when Azure Files FSLogix storage is inactive.');
      }
      if (mergedNaming.imageManagementStoragePrefix && base.deployImageManagement !== true) {
        throw new Error('C37 naming.imageManagementStoragePrefix is invalid when image management storage is inactive.');
      }
      base.namingConvention = validateNamingConventionObject(mergedNaming);
    }

    // 4. Tagging merge (requiredTagKeys + standardTags + customTags)
    const isLab = Boolean(base.isLab);
    const orgTagging = (org && org.tagging) || {};
    const stampTagging = (stamp && stamp.tagging) || {};
    const reqMap = new Map();
    for (const [layerName, tObj] of [['org', orgTagging], ['stamp', stampTagging]]) {
      const seenLayer = new Set();
      for (const rawK of (tObj.requiredTagKeys || [])) {
        const cf = rawK.toLowerCase();
        if (RESERVED_LAB_TAG_KEYS.has(cf)) {
          throw new Error(`Reserved lab tag key rejected in ${layerName}.tagging.requiredTagKeys.`);
        }
        if (seenLayer.has(cf)) {
          throw new Error(`Duplicate case-insensitive requiredTagKeys "${rawK}" in ${layerName}.`);
        }
        seenLayer.add(cf);
        if (reqMap.has(cf) && reqMap.get(cf) !== rawK) {
          throw new Error(`C37 requiredTagKeys casing conflict between org and stamp: "${reqMap.get(cf)}" vs "${rawK}".`);
        }
        reqMap.set(cf, rawK);
      }
    }
    if (Array.isArray(base.requiredTagKeys)) {
      for (const rawK of base.requiredTagKeys) {
        const cf = String(rawK).toLowerCase();
        if (RESERVED_LAB_TAG_KEYS.has(cf)) {
          throw new Error('Reserved lab tag key rejected in requiredTagKeys.');
        }
        if (reqMap.has(cf) && reqMap.get(cf) !== rawK) {
          throw new Error(`requiredTagKeys casing conflict: "${reqMap.get(cf)}" vs "${rawK}".`);
        }
        reqMap.set(cf, rawK);
      }
    }
    if (reqMap.size > 0) {
      base.requiredTagKeys = [...reqMap.values()].sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()));
    }

    const orgStd = orgTagging.standardTags || {};
    const stampStd = stampTagging.standardTags || {};
    const orgCust = orgTagging.customTags || {};
    const stampCust = stampTagging.customTags || {};
    const stdKeysCf = new Set();
    for (const sMap of [orgStd, stampStd]) {
      for (const k of Object.keys(sMap)) stdKeysCf.add(k.toLowerCase());
    }
    for (const [layerName, cMap] of [['org', orgCust], ['stamp', stampCust]]) {
      const seenCust = new Set();
      for (const k of Object.keys(cMap)) {
        const cf = k.toLowerCase();
        if (seenCust.has(cf)) {
          throw new Error(`Duplicate case-insensitive customTags key "${k}" in ${layerName}.`);
        }
        seenCust.add(cf);
        if (stdKeysCf.has(cf)) {
          throw new Error(`C37 tagging collision: customTags key "${k}" collides with standardTags.`);
        }
      }
    }
    const mergedTagsCf = new Map();
    for (const src of [orgStd, stampStd, orgCust, stampCust, base.tags || {}]) {
      for (const [k, v] of Object.entries(src)) {
        const cf = k.toLowerCase();
        if (RESERVED_LAB_TAG_KEYS.has(cf)) {
          throw new Error(`Reserved lab tag key "${k}" rejected in tags.`);
        }
        mergedTagsCf.set(cf, [k, v]);
      }
    }
    if (mergedTagsCf.size > 0) {
      const maxTags = isLab ? 45 : 50;
      if (mergedTagsCf.size > maxTags) {
        throw new Error(`Merged C37 tags count (${mergedTagsCf.size}) exceeds maximum ${maxTags}${isLab ? ' for isLab runs' : ''}.`);
      }
      const mergedTags = {};
      for (const [, [origK, val]] of mergedTagsCf.entries()) mergedTags[origK] = val;
      base.tags = mergedTags;
    }

    // 5. Resource groups strategy & overrides
    const orgRg = (org && org.resourceGroups) || {};
    const stampRg = (stamp && stamp.resourceGroups) || {};
    const rgStrategy = (stampRg.strategy && stampRg.strategy !== 'undecided') ? stampRg.strategy : orgRg.strategy;
    const mergedOverrides = {
      ...(orgRg.overrides || {}),
      ...(stampRg.overrides || {}),
      ...(base.resourceGroupOverrides || {}),
    };
    if (isLab && (rgStrategy === 'existing-precreated' || Boolean(mergedOverrides.consolidatedResourceGroupName))) {
      throw new Error('C37 forbids existing-precreated strategy or consolidatedResourceGroupName when isLab is true.');
    }
    if (!isLab && rgStrategy === 'existing-precreated' && Object.keys(mergedOverrides).length === 0) {
      throw new Error('C37 resourceGroups.strategy="existing-precreated" requires resourceGroupOverrides.');
    }
    if (Object.keys(mergedOverrides).length > 0) {
      base.resourceGroupOverrides = validateResourceGroupOverridesObject(mergedOverrides);
    }

    // 6. Platform references & subscriptionGovernance
    const mergedPlat = {
      ...((org && org.platformReferences) || {}),
      ...((stamp && stamp.platformReferences) || {}),
    };
    const authorizedSubs = new Set([...seenApproved, ...seenRo]);
    for (const armKey of ['existingVnetResourceId', 'existingSubnetResourceId', 'existingLogAnalyticsWorkspaceResourceId', 'existingKeyVaultResourceId']) {
      if (mergedPlat[armKey]) {
        const checkedArm = checkArmResourceId(mergedPlat[armKey], `platformReferences.${armKey}`);
        if (authorizedSubs.size > 0) {
          const segs = checkedArm.split('/');
          const armSub = segs[2] ? segs[2].toLowerCase() : '';
          if (!authorizedSubs.has(armSub)) {
            throw new Error(`C37 platformReferences.${armKey} references unapproved subscription "${armSub}".`);
          }
        }
      }
    }
    if (mergedPlat.existingVnetResourceId && !base.existingVnetResourceId) {
      base.existingVnetResourceId = mergedPlat.existingVnetResourceId;
    }
    if (mergedPlat.existingSubnetResourceId && !base.existingSubnetResourceId && !base.virtualMachineSubnetResourceId) {
      base.existingSubnetResourceId = mergedPlat.existingSubnetResourceId;
      if (base.path && base.path !== 'poc' && base.deployNetworking === undefined) {
        base.deployNetworking = false;
      }
    }
    if (mergedPlat.existingLogAnalyticsWorkspaceResourceId && !base.existingLogAnalyticsWorkspaceResourceId) {
      base.existingLogAnalyticsWorkspaceResourceId = mergedPlat.existingLogAnalyticsWorkspaceResourceId;
    }

    const mergedGov = {
      ...((org && org.subscriptionGovernance) || {}),
      ...((stamp && stamp.subscriptionGovernance) || {}),
    };
    if (mergedGov.budgetActionGroupId) {
      const checkedAg = checkArmProviderType(
        mergedGov.budgetActionGroupId,
        'subscriptionGovernance.budgetActionGroupId',
        'Microsoft.Insights',
        ['actionGroups']
      );
      if (authorizedSubs.size > 0) {
        const agSegs = checkedAg.split('/');
        const agSub = agSegs[2] ? agSegs[2].toLowerCase() : '';
        if (!authorizedSubs.has(agSub)) {
          throw new Error(`C37 subscriptionGovernance.budgetActionGroupId references unapproved subscription "${agSub}".`);
        }
      }
    }
    if (Array.isArray(mergedGov.allowedLocations) && mergedGov.allowedLocations.length > 0 && base.location) {
      if (!mergedGov.allowedLocations.includes(base.location)) {
        throw new Error(`Location "${base.location}" is excluded by C37 subscriptionGovernance.allowedLocations.`);
      }
    }

    return base;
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
      const routing = cfg.defaultRouting || 'nat';
      if (!['default', 'nva', 'nat'].includes(routing)) {
        throw new Error(`Unsupported defaultRouting "${routing}".`);
      }
      set('defaultRouting', routing);
      if (routing === 'nva') {
        set('nvaIpAddress', core.check(cfg.nvaIpAddress, PATTERNS.ipv4, 'nvaIpAddress'));
      }
      set('tags', tagsValue);
    } else if (stage === 'sharedServices') {
      const purgeProt = (cfg.isLab !== true) || (cfg.reuseExistingKeyVault === true) || (cfg.keyVaultEnablePurgeProtection === true);
      set('keyVaultEnablePurgeProtection', purgeProt);
      const hasKvRet = cfg.keyVaultRetentionInDays !== undefined && cfg.keyVaultRetentionInDays !== null && cfg.keyVaultRetentionInDays !== '';
      let kvRet = SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays;
      if (!(purgeProt || cfg.reuseExistingKeyVault === true || cfg.isLab !== true) && hasKvRet) {
        if (typeof cfg.keyVaultRetentionInDays === 'boolean' || !Number.isInteger(Number(cfg.keyVaultRetentionInDays))) {
          throw new Error(`keyVaultRetentionInDays must be integer ${SAFE_LIMITS.hsmMinRetentionDays}..${SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays}.`);
        }
        kvRet = Number(cfg.keyVaultRetentionInDays);
      }
      if (kvRet < SAFE_LIMITS.hsmMinRetentionDays || kvRet > SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays) {
        throw new Error(`keyVaultRetentionInDays (${kvRet}) must be between ${SAFE_LIMITS.hsmMinRetentionDays} and ${SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays}.`);
      }
      set('keyVaultRetentionInDays', kvRet);
      set('tags', tagsValue);
    } else if (stage === 'poc') {
      const mat = PATH_MATRIX.poc;
      const cloud = cfg.cloud || 'commercial';
      if (!mat.clouds.includes(cloud)) {
        throw new Error(`Cloud "${cloud}" is not supported for path "poc".`);
      }
      if (cfg.identitySolution !== undefined && !mat.identitySolutions.includes(cfg.identitySolution)) {
        throw new Error(`identitySolution "${cfg.identitySolution}" is not supported for path "poc".`);
      }
      set('identifier', core.check(cfg.identifier, PATTERNS.prefix, 'identifier'));
      const vmPrefix = core.check(cfg.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix');
      if (vmPrefix.length > 14) {
        throw new Error(`virtualMachineNamePrefix "${vmPrefix}" length (${vmPrefix.length}) exceeds maximum 14 for path "poc".`);
      }
      set('virtualMachineNamePrefix', vmPrefix);
      set('appGroupSecurityGroups', formatPocEntraGroups(cfg.appGroupSecurityGroups));
      set('virtualMachineSize', core.check(cfg.virtualMachineSize || 'Standard_D4ads_v5', PATTERNS.vmSize, 'virtualMachineSize'));
      set('deployFSLogixStorage', cfg.deployFSLogixStorage !== false);
      set('enableMonitoring', Boolean(cfg.enableMonitoring));
      set('tags', tagsValue);
    } else if (stage === 'standard' || stage === 'automated') {
      const mat = PATH_MATRIX[stage];
      const cloud = cfg.cloud || 'commercial';
      if (!mat.clouds.includes(cloud)) {
        throw new Error(`Cloud "${cloud}" is not supported for path "${stage}".`);
      }
      if (!mat.identitySolutions.includes(cfg.identitySolution)) {
        throw new Error(`identitySolution "${cfg.identitySolution}" is not supported for path "${stage}".`);
      }
      set('identifier', core.check(cfg.identifier, PATTERNS.prefix, 'identifier'));
      set('identitySolution', cfg.identitySolution);
      const vmPrefix = core.check(cfg.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix');
      const maxVmPrefixLen = stage === 'automated' ? 10 : 14;
      if (vmPrefix.length > maxVmPrefixLen) {
        throw new Error(`virtualMachineNamePrefix "${vmPrefix}" length (${vmPrefix.length}) exceeds maximum ${maxVmPrefixLen} for path "${stage}".`);
      }
      set('virtualMachineNamePrefix', vmPrefix);
      const rawSubnet = cfg.existingSubnetResourceId || cfg.virtualMachineSubnetResourceId;
      set('virtualMachineSubnetResourceId', checkArmResourceId(rawSubnet, 'virtualMachineSubnetResourceId'));
      const diskMgmt = cfg.keyManagementDisks || mat.defaultKeyManagementDisks;
      if (!['PlatformManaged', 'CustomerManagedHSM'].includes(diskMgmt)) {
        throw new Error(`Unsupported keyManagementDisks "${diskMgmt}".`);
      }
      if (stage === 'automated' && diskMgmt === 'PlatformManaged') {
        throw new Error('Unsupported keyManagementDisks "PlatformManaged" for path "automated": pinned Azure/FederalAVD automatedHostPool.bicep omits pure PlatformManaged (use CustomerManagedHSM).');
      }
      if (stage === 'automated') {
        set('location', core.check(cfg.location, PATTERNS.region, 'location'));
        set('keyManagementDisks', diskMgmt);
        const rawCleanup = cfg.failedSessionHostCleanupPolicy || mat.defaultFailedCleanupPolicy || 'KeepOne';
        if (!['KeepOne', 'DeleteAll', 'KeepAll', 'KeepNone'].includes(rawCleanup)) {
          throw new Error(`Unsupported failedSessionHostCleanupPolicy "${rawCleanup}".`);
        }
        set('failedSessionHostCleanupPolicy', rawCleanup === 'DeleteAll' ? 'KeepNone' : rawCleanup);
      } else {
        set('keyManagementDisks', diskMgmt);
      }
      const purgeProt = (cfg.isLab !== true) || (cfg.reuseExistingKeyVault === true) || (cfg.keyVaultEnablePurgeProtection === true);
      set('keyVaultEnablePurgeProtection', purgeProt);
      const hasKvRet = cfg.keyVaultRetentionInDays !== undefined && cfg.keyVaultRetentionInDays !== null && cfg.keyVaultRetentionInDays !== '';
      let kvRet = SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays;
      if (!(purgeProt || cfg.reuseExistingKeyVault === true || cfg.isLab !== true) && hasKvRet) {
        if (typeof cfg.keyVaultRetentionInDays === 'boolean' || !Number.isInteger(Number(cfg.keyVaultRetentionInDays))) {
          throw new Error(`keyVaultRetentionInDays must be integer ${SAFE_LIMITS.hsmMinRetentionDays}..${SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays}.`);
        }
        kvRet = Number(cfg.keyVaultRetentionInDays);
      }
      if (kvRet < SAFE_LIMITS.hsmMinRetentionDays || kvRet > SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays) {
        throw new Error(`keyVaultRetentionInDays (${kvRet}) must be between ${SAFE_LIMITS.hsmMinRetentionDays} and ${SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays}.`);
      }
      set('keyVaultRetentionInDays', kvRet);
      set('tags', tagsValue);
    }

    const doc = {
      $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#',
      contentVersion: '1.0.0.0',
      parameters: p,
    };
    validateParametersJson(doc, o.allowedParams || allowed, SECURE_STRING_KEYS);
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
      '$originUrl = (git remote get-url origin).Trim()',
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
    const deployName = core.check(`${config.identifier || 'avd'}-${stage}-${runId}`, PATTERNS.deploymentName, 'deploymentName');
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
    lines.push('  $createdRgs = @(); $roleAssignmentIds = @(); $policyAssignmentIds = @(); $policyDefinitionIds = @()');
    if (!o.whatIf) {
      lines.push('  $rgDeployQueue = [System.Collections.Generic.Queue[object]]::new()');
      lines.push('  $seenDeps = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)');
      lines.push(`  foreach ($op in @(Get-AzSubscriptionDeploymentOperation -DeploymentName ${blocks.psQuote(deployName)} -ErrorAction Stop)) {`);
      lines.push('    $tr = $op.Properties.TargetResource; if (-not $tr) { continue }');
      lines.push('    if ($tr -match "^/subscriptions/[^/]+/resourceGroups/([^/]+)$") { if ($createdRgs -notcontains $Matches[1]) { $createdRgs += $Matches[1] } }');
      lines.push('    elseif ($tr -match "/providers/Microsoft\\.Authorization/roleAssignments/") { if ($roleAssignmentIds -notcontains $tr) { $roleAssignmentIds += $tr } }');
      lines.push('    elseif ($tr -match "/providers/Microsoft\\.Authorization/policyAssignments/") { if ($policyAssignmentIds -notcontains $tr) { $policyAssignmentIds += $tr } }');
      lines.push('    elseif ($tr -match "/providers/Microsoft\\.Authorization/policyDefinitions/") { if ($policyDefinitionIds -notcontains $tr) { $policyDefinitionIds += $tr } }');
      lines.push('    elseif ($tr -match "^/subscriptions/[^/]+/resourceGroups/([^/]+)/providers/Microsoft\\.Resources/deployments/([^/]+)$") { $k = "$($Matches[1])/$($Matches[2])"; if ($seenDeps.Add($k)) { $rgDeployQueue.Enqueue(@{ Rg = $Matches[1]; Name = $Matches[2] }) } }');
      lines.push('  }');
      lines.push('  while ($rgDeployQueue.Count -gt 0) {');
      lines.push('    $item = $rgDeployQueue.Dequeue()');
      lines.push('    foreach ($rop in @(Get-AzResourceGroupDeploymentOperation -ResourceGroupName $item.Rg -DeploymentName $item.Name -ErrorAction SilentlyContinue)) {');
      lines.push('      $tr = $rop.Properties.TargetResource; if (-not $tr) { continue }');
      lines.push('      if ($tr -match "/providers/Microsoft\\.Authorization/roleAssignments/") { if ($roleAssignmentIds -notcontains $tr) { $roleAssignmentIds += $tr } }');
      lines.push('      elseif ($tr -match "/providers/Microsoft\\.Authorization/policyAssignments/") { if ($policyAssignmentIds -notcontains $tr) { $policyAssignmentIds += $tr } }');
      lines.push('      elseif ($tr -match "/providers/Microsoft\\.Authorization/policyDefinitions/") { if ($policyDefinitionIds -notcontains $tr) { $policyDefinitionIds += $tr } }');
      lines.push('      elseif ($tr -match "^/subscriptions/[^/]+/resourceGroups/([^/]+)/providers/Microsoft\\.Resources/deployments/([^/]+)$") { $k = "$($Matches[1])/$($Matches[2])"; if ($seenDeps.Add($k)) { $rgDeployQueue.Enqueue(@{ Rg = $Matches[1]; Name = $Matches[2] }) } }');
      lines.push('    }');
      lines.push('  }');
      lines.push(`  $tagSet = @{ 'avdops-lab-run' = ${blocks.psQuote(runId)}; teardownDeadlineUtc = ${blocks.psQuote(String(config.teardownDeadlineUtc || ''))} }`);
      lines.push('  foreach ($rgName in $createdRgs) { Update-AzTag -ResourceId "/subscriptions/$($ctx.Subscription.Id)/resourceGroups/$rgName" -Tag $tagSet -Operation Merge -ErrorAction Stop | Out-Null }');
    }
    const statusExpr = o.whatIf ? "'whatif'" : "'succeeded'";
    const outputsExpr = `[ordered]@{ hostPoolResourceId = [string]$dep.Outputs['hostPoolResourceId'].Value; workspaceResourceId = [string]$dep.Outputs['workspaceResourceId'].Value; hostResourceGroupId = [string]($dep.Outputs['hostResourceGroupId'].Value ?? $dep.Outputs['hostResouceGroupId'].Value ?? $dep.Outputs['sessionHostResourceGroupId'].Value); createdResourceGroups = $createdRgs; subscriptionIds = @(${blocks.psQuote(sub)}); roleAssignmentIds = $roleAssignmentIds; policyAssignmentIds = $policyAssignmentIds; policyDefinitionIds = $policyDefinitionIds; labRunId = ${blocks.psQuote(runId)} }`;
    lines.push(...footerLines(stage === 'networking' || stage === 'sharedServices' ? stage : 'deploy', statusExpr, config.path || stage, cloud, outputsExpr).map((l) => `  ${l}`));
    lines.push('} finally {');
    if (useInline) lines.push('  if ($paramFile -and (Test-Path -LiteralPath $paramFile)) { Remove-Item -LiteralPath $paramFile -Force -ErrorAction SilentlyContinue }');
    lines.push('  if ($secretVars.Count -gt 0) { Remove-Variable -Name $secretVars -ErrorAction SilentlyContinue }');
    lines.push('}');
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function buildResumeCommand(config, runIn, opts) {
    const o = opts || {};
    const approved = (config.approvedSubscriptions || []).map((s) => core.check(s, PATTERNS.guid, 'approvedSubscription'));
    if (!approved.length) throw new Error('approvedSubscriptions allowlist is required.');
    const ten = core.check(config.tenantId, PATTERNS.guid, 'tenantId');
    const runId = core.check(config.labRunId, PATTERNS.labRunId, 'labRunId');
    const cloud = config.cloud === 'usgov' ? 'usgov' : 'commercial';
    const path = config.path || 'standard';
    const identifier = core.check(config.identifier || 'avd', PATTERNS.prefix, 'identifier');

    let deploymentNames;
    if (Array.isArray(o.deploymentNames) && o.deploymentNames.length > 0) {
      deploymentNames = o.deploymentNames.map((n) => core.check(n, PATTERNS.deploymentName, 'deploymentName'));
    } else {
      const stages = [];
      if (path === 'poc') {
        stages.push('poc');
      } else {
        if (config.deployNetworking !== false && config.vnetMode !== 'existing') stages.push('networking');
        if (config.deploySharedServices !== false && !config.skipSharedServices) stages.push('sharedServices');
        stages.push(path);
      }
      deploymentNames = stages.map((st) => core.check(`${identifier}-${st}-${runId}`, PATTERNS.deploymentName, 'deploymentName'));
    }

    const lines = [
      `$approved = @(${approved.map(blocks.psQuote).join(', ')})`,
      `$depNames = @(${deploymentNames.map(blocks.psQuote).join(', ')})`,
      '$allRgs = @(); $depStates = @()',
      'foreach ($sid in $approved) {',
      ...contextPinLines(approved[0], ten, cloud).map((l) => `  ${l.replace(blocks.psQuote(approved[0]), '$sid')}`),
      '  foreach ($depName in $depNames) {',
      '    $dep = Get-AzSubscriptionDeployment -Name $depName -ErrorAction SilentlyContinue',
      '    if ($dep) {',
      '      $depStates += [ordered]@{ name = $dep.DeploymentName; state = [string]$dep.ProvisioningState }',
      '      Get-AzSubscriptionDeploymentOperation -DeploymentName $dep.DeploymentName | Out-Null',
      '    }',
      '  }',
      `  $allRgs += @(Get-AzResourceGroup -Tag @{ 'avdops-lab-run' = ${blocks.psQuote(runId)} } | Select-Object -ExpandProperty ResourceGroupName)`,
      '}',
      ...footerLines('resume', "'succeeded'", path, cloud, `[ordered]@{ createdResourceGroups = $allRgs; subscriptionIds = $approved; roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(runId)} }`),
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
      '# 7.1 Locks created by harness deployments and exact captured subscription-scoped policy IDs (never broad-listed by name).',
      `$approved = @(${approved.map(blocks.psQuote).join(', ')})`,
      ...policyAssignIds.map((id) => `Remove-AzPolicyAssignment -Id ${blocks.psQuote(id)}${whatIfFlag}`),
      ...policyDefIds.map((id) => `Remove-AzPolicyDefinition -Id ${blocks.psQuote(id)}${whatIfFlag}`),
      '# 7.2 Pause Automated Host Pool controllers (sessionHostManagement, sessionHostConfiguration, scalingPlanResourceId).',
      '# 7.3 Unregister/stop Recovery Services & Backup Vault protection (Disable-AzRecoveryServicesBackupProtection / Az.DataProtection) BEFORE deleting VMs or storage (abort cleanly on AlwaysOn 14-day soft-delete or MUA/Resource Guard blocks).',
      '# 7.4 Remove app groups, Remove-AzWvdHostPool -Force:$true, then delete session host VMs/OS disks/NICs (including KeepOne) and deploymentResourceGroup helper VMs.',
      '# 7.5 Delete and purge Key Vaults (Remove-AzKeyVault -InRemovedState) and Managed HSMs (Remove-AzKeyVaultManagedHsm -InRemovedState / Invoke-AzRestMethod fallback); abort cleanly if purge protection is locked.',
      '# 7.6 Delete ANF volumes -> capacity pools -> NetApp account, Private DNS Zone VNet links, and cross-RG PEs/peerings/SALs before networking RG.',
      '# 7.7 Remove exact captured lab roleAssignmentIds, then delete live-tag-verified lab RGs with 3 bounded retries for RoleDefinitionHasAssignments.',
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
      '  Get-AzKeyVaultManagedHsm -InRemovedState -ErrorAction SilentlyContinue',
      '}',
      ...footerLines('cleanup', o.execute === true ? "'succeeded'" : "'whatif'", config.path || 'standard', cloud, `[ordered]@{ createdResourceGroups = @(); subscriptionIds = $approved; roleAssignmentIds = @(); policyAssignmentIds = @(); policyDefinitionIds = @(); labRunId = ${blocks.psQuote(runId)} }`),
    ];
    return wrapForShell(lines, runIn, cloud, opts);
  }

  function lookupSnapshotPrice(snapItems, cloud, region, meterKey) {
    const def = METER_BY_KEY[meterKey];
    const allowedUnits = def ? (def.allowedUnits || [def.unit]) : null;
    const items = Array.isArray(snapItems) ? snapItems : [];
    const hit = items.find((i) => i.cloud === cloud && i.region === region && i.meterKey === meterKey)
      || (cloud === 'commercial' ? items.find((i) => i.cloud === 'commercial' && i.region === 'Global' && i.meterKey === meterKey) : null);
    if (!hit) return null;
    if (allowedUnits && !allowedUnits.includes(hit.unit)) return null;
    return { retailPrice: Number(hit.retailPrice), unit: hit.unit };
  }

  function estimateCost(config, retailSnapshot, opts) {
    const cfg = config || {};
    const o = opts || {};
    const now = o.now ? new Date(o.now) : new Date();
    const snap = retailSnapshot || { items: [], snapshotWarnDays: SAFE_LIMITS.snapshotWarnDays, pricedAtUtc: '', priceSource: 'retail-prices-snapshot' };
    const pricedAt = snap.pricedAtUtc ? new Date(snap.pricedAtUtc) : null;
    const ageDays = pricedAt && !Number.isNaN(pricedAt.getTime()) ? Math.floor((now - pricedAt) / 86400000) : Infinity;
    const staleWarning = ageDays > (snap.snapshotWarnDays || SAFE_LIMITS.snapshotWarnDays);
    const cloud = cfg.cloud === 'usgov' ? 'usgov' : 'commercial';
    const region = cfg.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2');
    const path = cfg.path || 'standard';
    const mat = PATH_MATRIX[path];
    if (!mat) throw new Error(`Unknown path "${path}".`);

    const rawHorizonDays = cfg.horizonDays !== undefined ? cfg.horizonDays : o.horizonDays;
    const rawHorizonHours = cfg.horizonHours !== undefined ? cfg.horizonHours : o.horizonHours;
    const hasHorizonDays = rawHorizonDays !== undefined && rawHorizonDays !== null;
    const hasHorizonHours = rawHorizonHours !== undefined && rawHorizonHours !== null;
    if (hasHorizonDays && hasHorizonHours) {
      throw new Error('Cannot specify both horizonDays and horizonHours.');
    }
    let horizonDays;
    let horizonHours = null;
    let effectiveHours;
    let effectiveDays;
    if (hasHorizonHours) {
      if (cfg.isLab !== true) {
        throw new Error('horizonHours is only permitted when isLab is true.');
      }
      horizonHours = Number(rawHorizonHours);
      if (!Number.isInteger(horizonHours) || horizonHours < 1 || horizonHours > 24) {
        throw new Error(`Invalid horizonHours "${rawHorizonHours}"; expected integer 1..24.`);
      }
      horizonDays = 1;
      effectiveHours = horizonHours;
      effectiveDays = horizonHours / 24;
    } else {
      horizonDays = hasHorizonDays ? Number(rawHorizonDays) : SAFE_LIMITS.ceilingMonthDays;
      if (!Number.isInteger(horizonDays) || horizonDays < 1 || horizonDays > 365) {
        throw new Error(`Invalid horizonDays "${rawHorizonDays}"; expected integer 1..365.`);
      }
      effectiveHours = horizonDays * 24;
      effectiveDays = horizonDays;
    }

    const rawCeilings = o.unknownCeilings || cfg.unknownCeilings || {};
    const ceilings = {};
    for (const [k, v] of Object.entries(rawCeilings)) {
      if (Number.isFinite(Number(v)) && Number(v) > 0) ceilings[k] = Number(v);
    }
    const baseUsage = cfg.usageAssumptions || {};
    const usage = { ...baseUsage };

    if (cfg.auditRetentionDays !== undefined && cfg.auditRetentionDays !== null && cfg.auditRetentionDays !== '') {
      if (typeof cfg.auditRetentionDays === 'boolean' || (typeof cfg.auditRetentionDays === 'string' && cfg.auditRetentionDays.trim() === '')) {
        throw new Error(`Invalid auditRetentionDays "${cfg.auditRetentionDays}"; expected integer 0..4383.`);
      }
      const ard = Number(cfg.auditRetentionDays);
      if (!Number.isInteger(ard) || ard < 0 || ard > 4383) {
        throw new Error(`Invalid auditRetentionDays "${cfg.auditRetentionDays}"; expected integer 0..4383.`);
      }
      if (cfg.isLab === true && ard > 31) {
        throw new Error(`caf-audit-retention-gate: auditRetentionDays (${ard}) cannot exceed 31 days when isLab is true.`);
      }
      if (cfg.isLab === false && ard > 31) {
        const ing = Number(cfg.estimatedMonthlyIngestionGb);
        if (!Number.isFinite(ing) || ing <= 0) {
          throw new Error('caf-audit-retention-gate: estimatedMonthlyIngestionGb > 0 is required when isLab is false and auditRetentionDays > 31.');
        }
        const interactiveExtraDays = Math.max(0, Math.min(ard, 730) - 31);
        const archiveDays = Math.max(0, ard - 730);
        const extendedGb = Number((ing * ((interactiveExtraDays + archiveDays) / 30.4375)).toFixed(4));
        if (usage.logAnalyticsExtendedRetentionGb === undefined && extendedGb > 0) {
          usage.logAnalyticsExtendedRetentionGb = extendedGb;
        }
      }
    }

    const lines = [];
    const unknownKeys = [];
    const smallCeilingWarnings = [];
    const resolvedRates = Object.create(null);

    let activeHourlyRaw = 0;
    let activeMonthlyRaw = 0;
    let standingDailyRaw = 0;
    let standingMonthlyRaw = 0;
    let usageMonthlyRaw = 0;
    let fixedHorizonRaw = 0;
    let pricedMonthlyRaw = 0;
    let backupMonthlyRaw = 0;
    let azureFilesMonthlyRaw = 0;
    let anfMonthlyRaw = 0;

    const add = (key, defaultCategory, qty, fallbackUnit, note) => {
      const def = METER_BY_KEY[key];
      const category = def ? def.category : defaultCategory;
      const agg = def ? def.billingAggregation : (category === 'active' ? 'activeHourly' : (category === 'usage' ? 'usageQuantity' : 'standingDaily'));
      const hit = lookupSnapshotPrice(snap.items, cloud, region, key);
      const unit = hit ? hit.unit : (def ? def.unit : fallbackUnit);
      const ceilingVal = Number(ceilings[key]) > 0 ? Number(ceilings[key]) : 0;
      let effMonthly = 0;

      if (!hit) {
        unknownKeys.push(key);
        if (ceilingVal > 0) {
          const minFloor = def && def.minFloorUsd !== undefined ? Number(def.minFloorUsd) : 0.01;
          const effectiveMinFloor = key === 'managedHsm:StandardB1'
            ? minFloor * CLEANUP_DEFAULTS.shortMonthDivisorHours
            : minFloor;
          if (ceilingVal < effectiveMinFloor) {
            const wMsg = `Ceiling ${ceilingVal} for '${key}' is below minFloorUsd (${effectiveMinFloor}).`;
            smallCeilingWarnings.push(wMsg);
            warnings.push(wMsg);
          }
        }
        effMonthly = ceilingVal;
        lines.push({ key, category, billingAggregation: agg, qty, unit, unitPrice: null, monthlyUsd: null, status: 'unknown', note });
      } else {
        const unitPrice = hit.retailPrice;
        resolvedRates[key] = unitPrice;
        let monthly = 0;
        if (agg === 'activeHourly') {
          monthly = qty * unitPrice * SAFE_LIMITS.ceilingMonthHours;
        } else if (agg === 'standingDaily') {
          monthly = unit === '1/Day'
            ? qty * unitPrice * SAFE_LIMITS.ceilingMonthDays
            : qty * unitPrice * SAFE_LIMITS.ceilingMonthHours;
        } else if (agg === 'fixedMonthly') {
          const bq = def ? (def.billingUnitQuantity || 1) : 1;
          const uLower = String(unit || '').toLowerCase();
          monthly = (key === 'anf:capacityPoolTiB' && uLower === '1 gib/hour')
            ? qty * 1024 * unitPrice * SAFE_LIMITS.ceilingMonthHours
            : ((uLower === '1 hour' || uLower === '1/hour')
              ? (qty / bq) * unitPrice * SAFE_LIMITS.ceilingMonthHours
              : (qty / bq) * unitPrice);
        } else {
          const bq = def ? (def.billingUnitQuantity || 1) : 1;
          monthly = (def && def.quantityPeriod === 'hour')
            ? ((qty * SAFE_LIMITS.ceilingMonthHours) / bq) * unitPrice
            : (qty / bq) * unitPrice;
        }
        effMonthly = monthly;
        pricedMonthlyRaw += monthly;
        lines.push({ key, category, billingAggregation: agg, qty, unit, unitPrice, monthlyUsd: round2(monthly), status: 'priced', note });
      }

      if (agg === 'activeHourly') {
        activeMonthlyRaw += effMonthly;
        activeHourlyRaw += hit ? (qty * hit.retailPrice) : (effMonthly / SAFE_LIMITS.ceilingMonthHours);
      } else if (agg === 'standingDaily') {
        standingMonthlyRaw += effMonthly;
        standingDailyRaw += hit
          ? (unit === '1/Day' ? qty * hit.retailPrice : qty * hit.retailPrice * 24)
          : (effMonthly / SAFE_LIMITS.ceilingMonthDays);
      } else if (agg === 'fixedMonthly') {
        if (category === 'usage') usageMonthlyRaw += effMonthly;
        else standingMonthlyRaw += effMonthly;
        const fMode = def ? def.fixedHorizonMode : 'prorateAfterFirstMonth';
        if (fMode === 'ceilMonth') {
          fixedHorizonRaw += effMonthly * Math.ceil(effectiveDays / SAFE_LIMITS.ceilingMonthDays);
        } else {
          fixedHorizonRaw += effMonthly * Math.max(1, effectiveDays / SAFE_LIMITS.ceilingMonthDays);
        }
      } else {
        usageMonthlyRaw += effMonthly;
      }

      if (key === 'recoveryServicesVault:Base' || key === 'backupVault:Base') backupMonthlyRaw += effMonthly;
      if (key === 'files:Premium_LRS') azureFilesMonthlyRaw += effMonthly;
      if (key === 'anf:capacityPoolTiB') anfMonthlyRaw += effMonthly;
    };

    const deployNetworking = cfg.deployNetworking !== undefined
      ? Boolean(cfg.deployNetworking)
      : (cfg.vnetMode !== 'existing' && Boolean(mat.supportsNetworkingStep));
    const deploySharedServices = cfg.deploySharedServices !== undefined
      ? Boolean(cfg.deploySharedServices)
      : (!cfg.skipSharedServices && Boolean(mat.supportsSharedServicesStep));
    const defaultRouting = cfg.defaultRouting || (deployNetworking ? 'nat' : 'default');

    const deployFSLogixStorage = cfg.deployFSLogixStorage !== undefined
      ? Boolean(cfg.deployFSLogixStorage)
      : Boolean(mat.defaultDeployFSLogixStorage);
    let explicitHosts = null;
    if (cfg.sessionHostCount !== undefined && cfg.sessionHostCount !== null && cfg.sessionHostCount !== '') {
      if (typeof cfg.sessionHostCount === 'boolean' || (typeof cfg.sessionHostCount === 'string' && cfg.sessionHostCount.trim() === '')) {
        throw new Error(`Invalid sessionHostCount "${cfg.sessionHostCount}"; expected finite number >= 0.`);
      }
      const shcNum = Number(cfg.sessionHostCount);
      if (!Number.isFinite(shcNum) || shcNum < 0) {
        throw new Error(`Invalid sessionHostCount "${cfg.sessionHostCount}"; expected finite number >= 0.`);
      }
      explicitHosts = shcNum;
    }
    const hosts = path === 'poc' && deployFSLogixStorage ? 2 : (explicitHosts !== null ? explicitHosts : 1);
    const vmSku = cfg.virtualMachineSize || 'Standard_D4ads_v5';
    add(`vm:${vmSku}`, 'active', hosts, '1 Hour', `${hosts} session host(s)`);

    const natActive = path === 'poc' || (deployNetworking && defaultRouting === 'nat') || Number(usage.natGatewayCount) > 0;
    if (natActive) {
      add('natGateway:Standard', 'standing', Number(usage.natGatewayCount) > 0 ? Number(usage.natGatewayCount) : 1, '1 Hour', 'Fixed hourly NAT Gateway meter');
      add('publicIp:Static', 'standing', Number(usage.publicIpCount) > 0 ? Number(usage.publicIpCount) : 1, '1 Hour', 'Static Public IP');
    }

    let dailyQuotaGb = SAFE_LIMITS.defaultDailyQuotaGb;
    if (cfg.logAnalyticsDailyQuotaGb !== undefined && cfg.logAnalyticsDailyQuotaGb !== null && cfg.logAnalyticsDailyQuotaGb !== '') {
      const qVal = Number(cfg.logAnalyticsDailyQuotaGb);
      if (!Number.isFinite(qVal) || qVal < SAFE_LIMITS.minDailyQuotaGb || qVal > SAFE_LIMITS.maxDailyQuotaGb) {
        throw new Error(`Invalid logAnalyticsDailyQuotaGb "${cfg.logAnalyticsDailyQuotaGb}"; expected number ${SAFE_LIMITS.minDailyQuotaGb}..${SAFE_LIMITS.maxDailyQuotaGb}.`);
      }
      dailyQuotaGb = qVal;
    }

    const monitoringEnabled = cfg.enableMonitoring !== undefined
      ? Boolean(cfg.enableMonitoring)
      : Boolean(mat.defaultEnableMonitoring);
    if (monitoringEnabled) {
      if (cfg.reuseExistingLogAnalyticsWorkspace === true) {
        const reusedGb = Number(cfg.estimatedMonthlyIngestionGb) > 0 ? Number(cfg.estimatedMonthlyIngestionGb) : 1;
        add('logAnalytics:PerGB2018', 'usage', reusedGb, '1 GB', 'Reused Log Analytics workspace incremental ingestion (daily cap/retention unchanged)');
      } else {
        const quotaGbMonth = Number((dailyQuotaGb * SAFE_LIMITS.ceilingMonthDays).toFixed(4));
        add('logAnalytics:PerGB2018', 'usage', quotaGbMonth, '1 GB', `Lab dailyQuotaGb: ${dailyQuotaGb} (${quotaGbMonth} GB/month; above Azure 0.023 GB/day min)`);
      }
    }

    const warnings = [];
    const storageBackend = cfg.storageBackend === 'azurefiles' ? 'azureFiles' : (cfg.storageBackend || 'azureFiles');
    const anfMinTiB = Number(SAFE_LIMITS.anfPoolSizeTiBMin ?? 1);
    const anfDefaultTiB = Number(SAFE_LIMITS.anfPoolSizeTiBDefault ?? 4);
    if (deployFSLogixStorage && storageBackend === 'anf') {
      const hasExplicitAnf = usage.anfCapacityPoolTiB !== undefined && Number(usage.anfCapacityPoolTiB) > 0;
      const actualAnfTiB = hasExplicitAnf ? Number(usage.anfCapacityPoolTiB) : anfDefaultTiB;
      const effectiveMinTiB = hasExplicitAnf ? anfMinTiB : anfDefaultTiB;
      const anfTiB = Math.max(actualAnfTiB, effectiveMinTiB);
      const anfNote = `ANF capacity pool sized at ${anfTiB} TiB (Microsoft Learn official min: ${anfMinTiB} TiB; FederalAVD pinned template floor: ${anfDefaultTiB} TiB)`;
      add('anf:capacityPoolTiB', 'standing', anfTiB, '1 GiB/Hour', anfNote);
      warnings.push(`${anfNote}.`);

      const anfFlexQty = usage.anfFlexibleThroughputMiBps !== undefined ? Number(usage.anfFlexibleThroughputMiBps) : 1;
      if (anfFlexQty > 0) {
        add('anf:flexibleThroughput', 'standing', anfFlexQty, '1/Hour', 'ANF Flexible service level throughput MiB/s');
      }
    } else if (deployFSLogixStorage && storageBackend === 'azureFiles') {
      const filesGiB = usage.filesProvisionedGiB !== undefined ? Number(usage.filesProvisionedGiB) : 100;
      if (filesGiB > 0) {
        add('files:Premium_LRS', 'standing', filesGiB, '1 GiB/Month', 'Azure Files Premium LRS provisioned capacity');
      }
    }

    if (cfg.deployDDoSNetworkProtection === true) {
      add('ddos:NetworkProtection', 'standing', 1, '1/Month', 'Azure DDoS Network Protection plan');
    }
    if (cfg.virtualNetworkGatewayOnHub === true || Number(usage.vpnGatewayCount) > 0) {
      add('vpnGateway:VpnGw1', 'standing', Number(usage.vpnGatewayCount) > 0 ? Number(usage.vpnGatewayCount) : 1, '1 Hour', 'Hub VPN Gateway');
    }
    const helperHosts = (cfg.enableHelperVm === true || Number(usage.helperVmCount) > 0)
      ? (Number(usage.helperVmCount) > 0 ? Number(usage.helperVmCount) : 1)
      : 0;
    if (helperHosts > 0) {
      add('helperVm:Standard_D2ads_v5', 'standing', helperHosts, '1 Hour', 'Deployment helper VM');
    }

    // OS disks for session hosts + helper VMs
    const osDiskCount = hosts + helperHosts;
    const useStdSsd = cfg.diskSku === 'StandardSSD_LRS';
    if (useStdSsd) {
      const e10Qty = usage.standardSsdDiskCount !== undefined ? Number(usage.standardSsdDiskCount) : osDiskCount;
      if (e10Qty > 0) add('disk:E10_LRS', 'standing', e10Qty, '1/Month', 'Standard SSD E10 LRS managed OS disk');
      if (Number(usage.premiumDiskCount) > 0) add('disk:P10_LRS', 'standing', Number(usage.premiumDiskCount), '1/Month', 'Premium SSD P10 LRS managed OS disk');
    } else {
      const p10Qty = usage.premiumDiskCount !== undefined ? Number(usage.premiumDiskCount) : osDiskCount;
      if (p10Qty > 0) add('disk:P10_LRS', 'standing', p10Qty, '1/Month', 'Premium SSD P10 LRS managed OS disk');
      if (Number(usage.standardSsdDiskCount) > 0) add('disk:E10_LRS', 'standing', Number(usage.standardSsdDiskCount), '1/Month', 'Standard SSD E10 LRS managed OS disk');
    }

    const diskKeyMgmt = cfg.keyManagementDisks || mat.defaultKeyManagementDisks;
    const fsKeyMgmt = cfg.fslogixKeyManagementStorage || 'PlatformManaged';
    const hsmActive = diskKeyMgmt === 'CustomerManagedHSM' || fsKeyMgmt === 'CustomerManagedHSM';

    const addStageImplied = (mKey, qSrc, stageActive, defaultQty, strictGate) => {
      const def = METER_BY_KEY[mKey];
      const cat = def ? def.category : 'usage';
      const unit = def ? def.unit : '1 GB';
      const note = def ? def.note : qSrc;
      if (stageActive) {
        const qtyVal = usage[qSrc] !== undefined ? Number(usage[qSrc]) : defaultQty;
        if (qtyVal > 0) add(mKey, cat, qtyVal, unit, note);
      } else if (!strictGate && Number(usage[qSrc]) > 0) {
        add(mKey, cat, Number(usage[qSrc]), unit, note);
      }
    };

    const peActive = deploySharedServices || deployFSLogixStorage || hsmActive;
    addStageImplied('privateEndpoint:Standard', 'privateEndpointCount', peActive, 1, false);
    addStageImplied('privateEndpoint:DataProcessed', 'privateEndpointDataProcessedGb', peActive, 1, false);
    addStageImplied('privateDnsZone:Zone', 'privateDnsZoneCount', deployNetworking, 1, false);
    addStageImplied('privateDns:Queries', 'privateDnsQueryCount', deployNetworking, 1000000, false);
    addStageImplied('natGateway:DataProcessed', 'natGatewayDataProcessedGb', natActive, 1, false);

    const backupVmEnabled = cfg.recoveryServices === true || cfg.enableFSLogixBackup === true || cfg.deployFSLogixBackupVault === true;
    const rsvActive = ((path === 'standard' || path === 'automated') && deployFSLogixStorage) || backupVmEnabled;
    addStageImplied('recoveryServicesVault:Base', 'recoveryServicesVaultCount', rsvActive, 1, false);

    const bvActive = deploySharedServices && deployFSLogixStorage;
    addStageImplied('backupVault:Base', 'backupVaultCount', bvActive, 1, false);

    const egressActive = deployNetworking || hosts > 1 || deployFSLogixStorage;
    addStageImplied('network:InterAzEgress', 'networkInterAzEgressGb', egressActive, 1, false);

    addStageImplied('dcr:DropProcessing', 'dcrDropProcessingGb', monitoringEnabled, 1, true);

    const stageGatedUsageKeys = new Set([
      'privateEndpointCount',
      'privateEndpointDataProcessedGb',
      'privateDnsZoneCount',
      'privateDnsQueryCount',
      'natGatewayDataProcessedGb',
      'recoveryServicesVaultCount',
      'backupVaultCount',
      'networkInterAzEgressGb',
      'anfFlexibleThroughputMiBps',
      'dcrDropProcessingGb',
    ]);
    for (const [uKey, mKey] of Object.entries(USAGE_ASSUMPTION_METER_MAP)) {
      if (stageGatedUsageKeys.has(uKey)) continue;
      if (uKey === 'nvaDataProcessedGb' && defaultRouting !== 'nva') continue;
      if (Number(usage[uKey]) > 0) {
        const def = METER_BY_KEY[mKey];
        add(mKey, def ? def.category : 'usage', Number(usage[uKey]), def ? def.unit : '1 GB', def ? def.note : uKey);
      }
    }

    const purgeLocks90 = cfg.isLab !== true || cfg.reuseExistingKeyVault === true || cfg.keyVaultEnablePurgeProtection === true || path === 'automated';
    const hasHsmRetention = cfg.hsmRetentionDays !== undefined && cfg.hsmRetentionDays !== null && cfg.hsmRetentionDays !== '';
    let hsmRetentionDays = SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays;
    if (hsmActive && !purgeLocks90 && hasHsmRetention) {
      if (typeof cfg.hsmRetentionDays === 'boolean' || (typeof cfg.hsmRetentionDays === 'string' && cfg.hsmRetentionDays.trim() === '')) {
        throw new Error(`Invalid hsmRetentionDays "${cfg.hsmRetentionDays}".`);
      }
      const parsedHsmRet = Number(cfg.hsmRetentionDays);
      if (!Number.isFinite(parsedHsmRet)) {
        throw new Error(`Invalid hsmRetentionDays "${cfg.hsmRetentionDays}".`);
      }
      hsmRetentionDays = Math.max(
        SAFE_LIMITS.hsmMinRetentionDays,
        Math.min(SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays, Math.trunc(parsedHsmRet))
      );
    }
    const hsmDef = METER_BY_KEY['managedHsm:StandardB1'];
    const hsmFloorHourlyUsd = hsmDef && hsmDef.minFloorUsd ? Number(hsmDef.minFloorUsd) : 3.0;
    let hsmOverrunHourlyUsd = 0;
    if (hsmActive) {
      warnings.push(`CustomerManagedHSM soft-delete cannot be disabled and keeps billing hourly ($${hsmFloorHourlyUsd.toFixed(2)}/hr floor) for up to ${hsmRetentionDays} days until purged. Opt down to PlatformManaged for disposable labs.`);
      add('managedHsm:StandardB1', 'standing', 1, '1 Hour', `Permanent soft-delete hourly billing ($${hsmFloorHourlyUsd.toFixed(2)}/hr floor, ${hsmRetentionDays}d retention)`);
      if (resolvedRates['managedHsm:StandardB1'] > 0) {
        hsmOverrunHourlyUsd = Math.max(hsmFloorHourlyUsd, resolvedRates['managedHsm:StandardB1']);
      } else if (Number(ceilings['managedHsm:StandardB1']) > 0) {
        hsmOverrunHourlyUsd = Math.max(hsmFloorHourlyUsd, Number(ceilings['managedHsm:StandardB1']) / CLEANUP_DEFAULTS.shortMonthDivisorHours);
      } else {
        hsmOverrunHourlyUsd = hsmFloorHourlyUsd;
      }
    }

    const hsmCount = hsmActive ? 1 : 0;
    const hsmOverrunUsd = round2(hsmCount * hsmRetentionDays * 24 * hsmOverrunHourlyUsd);
    const backupSoftDeleteOverrunUsd = round2(backupMonthlyRaw > 0 ? 0.5 * backupMonthlyRaw : 0);
    const azureFilesSoftDeleteOverrunUsd = round2(deployFSLogixStorage && storageBackend === 'azureFiles' && azureFilesMonthlyRaw > 0 ? 0.5 * azureFilesMonthlyRaw : 0);
    let explicitLaOverrun = null;
    if (cfg.logAnalyticsOverrunUsd !== undefined && cfg.logAnalyticsOverrunUsd !== null && cfg.logAnalyticsOverrunUsd !== '') {
      if (typeof cfg.logAnalyticsOverrunUsd === 'boolean' || (typeof cfg.logAnalyticsOverrunUsd === 'string' && cfg.logAnalyticsOverrunUsd.trim() === '')) {
        throw new Error(`Invalid logAnalyticsOverrunUsd "${cfg.logAnalyticsOverrunUsd}"; expected finite number >= 0.`);
      }
      const laOverrunVal = Number(cfg.logAnalyticsOverrunUsd);
      if (!Number.isFinite(laOverrunVal) || laOverrunVal < 0) {
        throw new Error(`Invalid logAnalyticsOverrunUsd "${cfg.logAnalyticsOverrunUsd}"; expected finite number >= 0.`);
      }
      explicitLaOverrun = laOverrunVal;
    }
    const defaultLaOverrun = Number(SAFE_LIMITS.defaultLogAnalyticsOverrunUsd ?? 5.0);
    const logAnalyticsOverrunUsd = (monitoringEnabled && !cfg.reuseExistingLogAnalyticsWorkspace)
      ? round2(explicitLaOverrun !== null ? explicitLaOverrun : defaultLaOverrun)
      : 0;
    const survivorVmCount = (path === 'automated' && (cfg.failedSessionHostCleanupPolicy || mat.defaultFailedCleanupPolicy || 'KeepOne') === 'KeepOne') ? 1 : 0;
    const survivorHourlyUsd = resolvedRates[`vm:${vmSku}`] > 0
      ? resolvedRates[`vm:${vmSku}`]
      : (Number(ceilings[`vm:${vmSku}`]) > 0 ? Number(ceilings[`vm:${vmSku}`]) / CLEANUP_DEFAULTS.shortMonthDivisorHours : 0);
    const survivorHoldUsd = round2(survivorVmCount * CLEANUP_DEFAULTS.survivorHoldHours * survivorHourlyUsd);
    const anfDef = METER_BY_KEY['anf:capacityPoolTiB'];
    const anfFixedHorizonMode = anfDef ? anfDef.fixedHorizonMode : 'ceilMonth';
    const anfOverrunUsd = (storageBackend === 'anf' && anfFixedHorizonMode !== 'ceilMonth')
      ? round2(Math.max(0, (Math.ceil(horizonDays / SAFE_LIMITS.ceilingMonthDays) * SAFE_LIMITS.ceilingMonthDays - horizonDays) * 24) * (anfMonthlyRaw / CLEANUP_DEFAULTS.shortMonthDivisorHours))
      : 0;
    let retryBufferUsd;
    if (o.retryBufferUsd !== undefined) {
      if (o.retryBufferUsd === null || typeof o.retryBufferUsd === 'boolean' || (typeof o.retryBufferUsd === 'string' && o.retryBufferUsd.trim() === '')) {
        throw new Error(`Invalid retryBufferUsd "${o.retryBufferUsd}"; expected finite number >= 0.`);
      }
      const rbVal = Number(o.retryBufferUsd);
      if (!Number.isFinite(rbVal) || rbVal < 0) {
        throw new Error(`Invalid retryBufferUsd "${o.retryBufferUsd}"; expected finite number >= 0.`);
      }
      retryBufferUsd = round2(rbVal);
    } else {
      retryBufferUsd = hasHorizonHours
        ? Math.min(CLEANUP_DEFAULTS.retryBufferUsd, Math.max(CLEANUP_DEFAULTS.minSubDayRetryBufferUsd, round2(CLEANUP_DEFAULTS.retryBufferUsd * (effectiveHours / 24))))
        : round2(CLEANUP_DEFAULTS.retryBufferUsd);
    }

    const usageAssumedDailyRaw = usageMonthlyRaw / SAFE_LIMITS.ceilingMonthDays;
    const fixedHorizonUsd = round2(fixedHorizonRaw);
    const horizonUsd = round2(
      fixedHorizonRaw
      + (activeHourlyRaw * effectiveHours)
      + (standingDailyRaw * effectiveDays)
      + (usageAssumedDailyRaw * effectiveDays)
    );
    const maxCleanupOverrunUsd = round2(
      hsmOverrunUsd
      + backupSoftDeleteOverrunUsd
      + azureFilesSoftDeleteOverrunUsd
      + logAnalyticsOverrunUsd
      + survivorHoldUsd
      + anfOverrunUsd
      + retryBufferUsd
    );
    const totalCeilingUsd = round2(horizonUsd + maxCleanupOverrunUsd);

    const unresolvedUnknowns = unknownKeys.filter((k) => !(Number(ceilings[k]) > 0));
    const canProceed = unresolvedUnknowns.length === 0 && o.informedConsentChecked === true;

    const writtenCostEstimate = {
      schema: 'written-cost-estimate/v2',
      currency: snap.currencyCode || 'USD',
      horizonDays,
      ...(hasHorizonHours ? { horizonHours } : {}),
      pricedAtUtc: snap.pricedAtUtc || '',
      priceSource: snap.priceSource || 'retail-prices-snapshot',
      ...(Object.keys(ceilings).length > 0 ? { unknownCeilings: ceilings } : {}),
      ...(o.smallCeilingOverride ? { smallCeilingOverride: o.smallCeilingOverride } : {}),
      ...(o.goBatchRef ? { goBatchRef: String(o.goBatchRef) } : {}),
      estimateDigest: null,
      activeMonthlyUsd: round2(activeMonthlyRaw),
      standingMonthlyUsd: round2(standingMonthlyRaw),
      usageMonthlyUsd: round2(usageMonthlyRaw),
      activeHourlyUsd: round6(activeHourlyRaw),
      standingDailyUsd: round6(standingDailyRaw),
      usageAssumedDailyUsd: round6(usageAssumedDailyRaw),
      fixedHorizonUsd,
      horizonUsd,
      hsmOverrunUsd,
      backupSoftDeleteOverrunUsd,
      azureFilesSoftDeleteOverrunUsd,
      logAnalyticsOverrunUsd,
      survivorHoldUsd,
      anfOverrunUsd,
      retryBufferUsd,
      maxCleanupOverrunUsd,
      totalCeilingUsd,
    };

    return {
      ...writtenCostEstimate,
      ageDays,
      staleWarning,
      cloud,
      region,
      dailyQuotaGb,
      anfPoolSizeTiBMin: anfMinTiB,
      anfPoolSizeTiBDefault: anfDefaultTiB,
      hsmRetentionDays,
      hsmSoftDeleteFloorHourlyUsd: hsmFloorHourlyUsd,
      lines,
      unknownKeys,
      unresolvedUnknowns,
      smallCeilingWarnings,
      warnings,
      pricedMonthlyUsd: round2(pricedMonthlyRaw),
      canProceed,
      writtenCostEstimate,
      disclaimer: 'Informed-consent checklist only; under connect-src none this page cannot enforce live Azure spend. Maintainer/agent runs still require AGENTS.md go batch.',
    };
  }

  function buildDeployConfig(config) {
    const cfg = config || {};
    for (const secKey of SECURE_STRING_KEYS) {
      if (Object.prototype.hasOwnProperty.call(cfg, secKey) && cfg[secKey] !== undefined) {
        throw new Error(`secureString parameter "${secKey}" must not be included in deploy-config/v1.`);
      }
    }

    const path = cfg.path || 'standard';
    const mat = PATH_MATRIX[path];
    if (!mat) throw new Error(`Unknown path "${path}".`);

    const cloud = cfg.cloud || 'commercial';
    if (!mat.clouds.includes(cloud)) {
      throw new Error(`Cloud "${cloud}" is not supported for path "${path}".`);
    }
    if (!mat.identitySolutions.includes(cfg.identitySolution)) {
      throw new Error(`identitySolution "${cfg.identitySolution}" is not supported for path "${path}".`);
    }

    const targetSub = core.check(cfg.targetSubscriptionId || cfg.subscriptionId, PATTERNS.guid, 'targetSubscriptionId');
    const tenantId = core.check(cfg.tenantId, PATTERNS.guid, 'tenantId');
    const rawApproved = Array.isArray(cfg.approvedSubscriptions) && cfg.approvedSubscriptions.length > 0
      ? cfg.approvedSubscriptions
      : [targetSub];
    const approvedSubscriptions = [];
    const seenSubs = new Set();
    for (const s of rawApproved) {
      const checked = core.check(String(s).trim(), PATTERNS.guid, 'approvedSubscriptions');
      const lower = checked.toLowerCase();
      if (!seenSubs.has(lower)) {
        seenSubs.add(lower);
        approvedSubscriptions.push(checked);
      }
    }
    if (!seenSubs.has(targetSub.toLowerCase())) {
      throw new Error('targetSubscriptionId must be included in approvedSubscriptions.');
    }

    const isLab = Boolean(cfg.isLab);
    const reuseExistingKeyVault = Boolean(cfg.reuseExistingKeyVault);
    if (cfg.keyVaultEnablePurgeProtection === false && (!isLab || reuseExistingKeyVault)) {
      throw new Error('keyVaultEnablePurgeProtection cannot be false when isLab is false or reuseExistingKeyVault is true.');
    }
    const keyVaultEnablePurgeProtection = (isLab && !reuseExistingKeyVault)
      ? (cfg.keyVaultEnablePurgeProtection !== undefined ? Boolean(cfg.keyVaultEnablePurgeProtection) : false)
      : true;

    const deployNetworking = cfg.deployNetworking !== undefined
      ? Boolean(cfg.deployNetworking)
      : (path !== 'poc' && cfg.vnetMode !== 'existing');
    const deploySharedServices = cfg.deploySharedServices !== undefined
      ? Boolean(cfg.deploySharedServices)
      : (path !== 'poc' && !cfg.skipSharedServices);
    const deployFSLogixStorage = cfg.deployFSLogixStorage !== undefined
      ? Boolean(cfg.deployFSLogixStorage)
      : Boolean(mat.defaultDeployFSLogixStorage);
    const enableMonitoring = cfg.enableMonitoring !== undefined
      ? Boolean(cfg.enableMonitoring)
      : Boolean(mat.defaultEnableMonitoring);

    const hasBuildHorizonHours = cfg.horizonHours !== undefined && cfg.horizonHours !== null && cfg.horizonHours !== '';
    const hasBuildHorizonDays = cfg.horizonDays !== undefined && cfg.horizonDays !== null && cfg.horizonDays !== '';
    if (hasBuildHorizonHours && hasBuildHorizonDays) {
      throw new Error('Cannot specify both horizonDays and horizonHours.');
    }
    let horizonDays;
    let horizonHours;
    if (hasBuildHorizonHours) {
      if (!isLab) {
        throw new Error('horizonHours is only permitted when isLab is true.');
      }
      horizonHours = Number(cfg.horizonHours);
      if (!Number.isInteger(horizonHours) || horizonHours < 1 || horizonHours > 24) {
        throw new Error(`Invalid horizonHours "${cfg.horizonHours}"; expected integer 1..24.`);
      }
    } else {
      horizonDays = hasBuildHorizonDays ? Number(cfg.horizonDays) : SAFE_LIMITS.ceilingMonthDays;
      if (!Number.isInteger(horizonDays) || horizonDays < 1 || horizonDays > 365) {
        throw new Error(`Invalid horizonDays "${cfg.horizonDays}"; expected integer 1..365.`);
      }
    }

    const out = {
      schema: 'deploy-config/v1',
      federalAvdRef: checkStrictSha40(cfg.federalAvdRef || PINNED_SHA),
      labRunId: core.check(cfg.labRunId, PATTERNS.labRunId, 'labRunId'),
      path,
      cloud,
      location: core.check(cfg.location, PATTERNS.region, 'location'),
      tenantId,
      approvedSubscriptions,
      targetSubscriptionId: targetSub,
      identifier: core.check(cfg.identifier, PATTERNS.prefix, 'identifier'),
      virtualMachineNamePrefix: core.check(cfg.virtualMachineNamePrefix, PATTERNS.prefix, 'virtualMachineNamePrefix'),
      identitySolution: cfg.identitySolution,
      isLab,
      teardownDeadlineUtc: core.check(cfg.teardownDeadlineUtc, PATTERNS.isoUtcTimestamp, 'teardownDeadlineUtc'),
      ...(hasBuildHorizonHours ? { horizonHours } : { horizonDays }),
      deployNetworking,
      deploySharedServices,
      deployFSLogixStorage,
      enableMonitoring,
      reuseExistingKeyVault,
      keyVaultEnablePurgeProtection,
      externalAttachEligible: isLab ? Boolean(cfg.externalAttachEligible) : false,
    };

    if (cfg.sessionHostCount !== undefined && cfg.sessionHostCount !== null && cfg.sessionHostCount !== '') {
      const shc = Number(cfg.sessionHostCount);
      if (!Number.isInteger(shc) || shc < 1 || shc > 500) {
        throw new Error(`Invalid sessionHostCount "${cfg.sessionHostCount}".`);
      }
      out.sessionHostCount = shc;
    }

    if (typeof cfg.virtualMachineSize === 'string' && cfg.virtualMachineSize.trim()) {
      out.virtualMachineSize = core.check(cfg.virtualMachineSize.trim(), PATTERNS.vmSize, 'virtualMachineSize');
    }

    if (deployNetworking || cfg.defaultRouting) {
      const routing = cfg.defaultRouting || 'nat';
      if (!['default', 'nva', 'nat'].includes(routing)) {
        throw new Error(`Unsupported defaultRouting "${routing}".`);
      }
      out.defaultRouting = routing;
      if (routing === 'nva') {
        out.nvaIpAddress = core.check(cfg.nvaIpAddress, PATTERNS.ipv4, 'nvaIpAddress');
      }
    }

    for (const boolKey of [
      'deployDDoSNetworkProtection',
      'virtualNetworkGatewayOnHub',
      'reuseExistingLogAnalyticsWorkspace',
      'enableHelperVm',
      'domainJoinOperations',
      'createSessionHosts',
    ]) {
      if (typeof cfg[boolKey] === 'boolean') out[boolKey] = cfg[boolKey];
    }

    if (typeof cfg.existingVnetResourceId === 'string' && cfg.existingVnetResourceId.trim() && cfg.vnetMode !== 'new') {
      out.existingVnetResourceId = checkArmResourceId(cfg.existingVnetResourceId.trim(), 'existingVnetResourceId');
    }
    const rawSubnet = typeof cfg.existingSubnetResourceId === 'string' && cfg.existingSubnetResourceId.trim()
      ? cfg.existingSubnetResourceId.trim()
      : (typeof cfg.virtualMachineSubnetResourceId === 'string' && cfg.virtualMachineSubnetResourceId.trim()
        ? cfg.virtualMachineSubnetResourceId.trim()
        : '');
    if (rawSubnet) {
      out.existingSubnetResourceId = checkArmResourceId(rawSubnet, 'existingSubnetResourceId');
    }
    if (typeof cfg.existingLogAnalyticsWorkspaceResourceId === 'string' && cfg.existingLogAnalyticsWorkspaceResourceId.trim()) {
      out.existingLogAnalyticsWorkspaceResourceId = checkArmResourceId(cfg.existingLogAnalyticsWorkspaceResourceId.trim(), 'existingLogAnalyticsWorkspaceResourceId');
    }
    if (!out.deployNetworking && (path === 'standard' || path === 'automated') && !out.existingSubnetResourceId) {
      throw new Error(`existingSubnetResourceId is required when deployNetworking is false for path "${path}".`);
    }
    if (out.reuseExistingLogAnalyticsWorkspace === true && !out.existingLogAnalyticsWorkspaceResourceId) {
      throw new Error('existingLogAnalyticsWorkspaceResourceId is required when reuseExistingLogAnalyticsWorkspace is true.');
    }

    if (cfg.storageBackend) {
      const sb = cfg.storageBackend === 'azurefiles' ? 'azureFiles' : cfg.storageBackend;
      if (!['azureFiles', 'anf'].includes(sb)) {
        throw new Error(`Unsupported storageBackend "${cfg.storageBackend}".`);
      }
      out.storageBackend = sb;
    }

    if (typeof cfg.fslogixShardOptions === 'string' && cfg.fslogixShardOptions.trim()) {
      out.fslogixShardOptions = core.check(cfg.fslogixShardOptions.trim(), PATTERNS.fslogixShardOptions, 'fslogixShardOptions');
    }
    if (typeof cfg.fslogixKeyManagementStorage === 'string' && cfg.fslogixKeyManagementStorage) {
      if (!['PlatformManaged', 'CustomerManaged', 'CustomerManagedHSM'].includes(cfg.fslogixKeyManagementStorage)) {
        throw new Error(`Unsupported fslogixKeyManagementStorage "${cfg.fslogixKeyManagementStorage}".`);
      }
      out.fslogixKeyManagementStorage = cfg.fslogixKeyManagementStorage;
    }

    if (cfg.estimatedMonthlyIngestionGb !== undefined && cfg.estimatedMonthlyIngestionGb !== null && cfg.estimatedMonthlyIngestionGb !== '') {
      if (typeof cfg.estimatedMonthlyIngestionGb === 'boolean') {
        throw new Error('estimatedMonthlyIngestionGb must be a number > 0 and <= 100000.');
      }
      const ingVal = Number(cfg.estimatedMonthlyIngestionGb);
      if (!Number.isFinite(ingVal) || ingVal <= 0 || ingVal > 100000) {
        throw new Error(`Invalid estimatedMonthlyIngestionGb "${cfg.estimatedMonthlyIngestionGb}"; expected number > 0 and <= 100000.`);
      }
      out.estimatedMonthlyIngestionGb = ingVal;
    }
    if (cfg.logAnalyticsDailyQuotaGb !== undefined && cfg.logAnalyticsDailyQuotaGb !== null && cfg.logAnalyticsDailyQuotaGb !== '') {
      const qVal = Number(cfg.logAnalyticsDailyQuotaGb);
      if (!Number.isFinite(qVal) || qVal < SAFE_LIMITS.minDailyQuotaGb || qVal > SAFE_LIMITS.maxDailyQuotaGb) {
        throw new Error(`Invalid logAnalyticsDailyQuotaGb "${cfg.logAnalyticsDailyQuotaGb}"; expected number ${SAFE_LIMITS.minDailyQuotaGb}..${SAFE_LIMITS.maxDailyQuotaGb}.`);
      }
      out.logAnalyticsDailyQuotaGb = qVal;
    }
    if (cfg.logAnalyticsOverrunUsd !== undefined && cfg.logAnalyticsOverrunUsd !== null && cfg.logAnalyticsOverrunUsd !== '') {
      if (typeof cfg.logAnalyticsOverrunUsd === 'boolean' || (typeof cfg.logAnalyticsOverrunUsd === 'string' && cfg.logAnalyticsOverrunUsd.trim() === '')) {
        throw new Error(`Invalid logAnalyticsOverrunUsd "${cfg.logAnalyticsOverrunUsd}"; expected finite number >= 0.`);
      }
      const laVal = Number(cfg.logAnalyticsOverrunUsd);
      if (!Number.isFinite(laVal) || laVal < 0) {
        throw new Error(`Invalid logAnalyticsOverrunUsd "${cfg.logAnalyticsOverrunUsd}"; expected finite number >= 0.`);
      }
      out.logAnalyticsOverrunUsd = laVal;
    }

    if (cfg.usageAssumptions && typeof cfg.usageAssumptions === 'object' && !Array.isArray(cfg.usageAssumptions)) {
      const ua = {};
      for (const [k, v] of Object.entries(cfg.usageAssumptions)) {
        if (Number.isFinite(Number(v)) && Number(v) >= 0) ua[k] = Number(v);
      }
      if (Object.keys(ua).length > 0) out.usageAssumptions = ua;
    }

    if (cfg.keyVaultRetentionInDays !== undefined && cfg.keyVaultRetentionInDays !== null) {
      const kvr = Number(cfg.keyVaultRetentionInDays);
      if (!Number.isInteger(kvr) || kvr < 7 || kvr > 90) throw new Error('keyVaultRetentionInDays must be integer 7..90.');
      out.keyVaultRetentionInDays = kvr;
    }

    const diskKeys = cfg.keyManagementDisks || mat.defaultKeyManagementDisks;
    if (diskKeys) {
      if (!['PlatformManaged', 'CustomerManagedHSM'].includes(diskKeys)) {
        throw new Error(`Unsupported keyManagementDisks "${diskKeys}".`);
      }
      if (path === 'automated' && diskKeys === 'PlatformManaged') {
        throw new Error('Unsupported keyManagementDisks "PlatformManaged" for path "automated": pinned Azure/FederalAVD automatedHostPool.bicep omits pure PlatformManaged (use CustomerManagedHSM).');
      }
      out.keyManagementDisks = diskKeys;
    }

    const hsmActive = out.keyManagementDisks === 'CustomerManagedHSM' || out.fslogixKeyManagementStorage === 'CustomerManagedHSM';
    const purgeLocks90 = !isLab || reuseExistingKeyVault || keyVaultEnablePurgeProtection || path === 'automated';
    if (cfg.hsmRetentionDays !== undefined && cfg.hsmRetentionDays !== null) {
      if (typeof cfg.hsmRetentionDays === 'boolean') throw new Error('hsmRetentionDays must be integer 7..90.');
      const hrd = Number(cfg.hsmRetentionDays);
      if (!Number.isInteger(hrd) || hrd < 7 || hrd > 90) throw new Error('hsmRetentionDays must be integer 7..90.');
      if (hsmActive) out.hsmRetentionDays = purgeLocks90 ? SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays : hrd;
    } else if (hsmActive) {
      out.hsmRetentionDays = SAFE_LIMITS.hsmPurgeProtectedDefaultRetentionDays;
    }

    if (path === 'automated' || cfg.failedSessionHostCleanupPolicy) {
      const policy = cfg.failedSessionHostCleanupPolicy || mat.defaultFailedCleanupPolicy || 'KeepOne';
      if (!['KeepOne', 'DeleteAll'].includes(policy)) throw new Error(`Unsupported failedSessionHostCleanupPolicy "${policy}".`);
      out.failedSessionHostCleanupPolicy = policy;
    }

    if (typeof cfg.enableVmAutoShutdown === 'boolean') {
      out.enableVmAutoShutdown = cfg.enableVmAutoShutdown;
    } else if (cfg.autoShutdownUtc !== undefined) {
      out.enableVmAutoShutdown = String(cfg.autoShutdownUtc).trim() !== '';
    }
    if (out.enableVmAutoShutdown === false && typeof cfg.autoShutdownOptOutReason === 'string' && cfg.autoShutdownOptOutReason.trim()) {
      out.autoShutdownOptOutReason = core.check(cfg.autoShutdownOptOutReason.trim(), PATTERNS.safeText, 'autoShutdownOptOutReason');
    }

    if (Array.isArray(cfg.appGroupSecurityGroups)) {
      const groups = [...new Set(cfg.appGroupSecurityGroups.map((s) => String(s).trim()).filter(Boolean))];
      for (const g of groups) {
        if (!APP_GROUP_SG_RE.test(g)) throw new Error(`Invalid appGroupSecurityGroups entry "${g}".`);
      }
      if (groups.length > 0) out.appGroupSecurityGroups = groups;
    }

    if (cfg.unknownCeilings && typeof cfg.unknownCeilings === 'object' && !Array.isArray(cfg.unknownCeilings)) {
      const uc = {};
      for (const [k, v] of Object.entries(cfg.unknownCeilings)) {
        if (!METER_BY_KEY[k]) throw new Error(`Unknown meterKey "${k}" in unknownCeilings.`);
        const num = Number(v);
        if (Number.isFinite(num) && num > 0 && num <= 100000) uc[k] = num;
      }
      if (Object.keys(uc).length > 0) out.unknownCeilings = uc;
    }

    const kvRefs = {};
    if (cfg.keyVaultSecretRefs && typeof cfg.keyVaultSecretRefs === 'object' && !Array.isArray(cfg.keyVaultSecretRefs)) {
      for (const [k, ref] of Object.entries(cfg.keyVaultSecretRefs)) {
        if (!SECURE_STRING_KEYS.includes(k)) throw new Error(`Disallowed keyVaultSecretRefs key "${k}".`);
        if (ref && typeof ref === 'object' && ref.vaultName && ref.secretName) {
          kvRefs[k] = {
            vaultName: core.check(String(ref.vaultName).trim(), PATTERNS.keyVaultName, 'vaultName'),
            secretName: core.check(String(ref.secretName).trim(), PATTERNS.secretName, 'secretName'),
          };
        }
      }
    } else if (cfg.useKeyVaultLookup && typeof cfg.keyVaultName === 'string' && cfg.keyVaultName.trim()) {
      const vn = core.check(cfg.keyVaultName.trim(), PATTERNS.keyVaultName, 'keyVaultName');
      const mapPairs = [
        ['virtualMachineAdminUserName', cfg.kvAdminUserSecret],
        ['virtualMachineAdminPassword', cfg.kvAdminPassSecret],
        ['domainJoinUserPrincipalName', cfg.kvDomainUserSecret],
        ['domainJoinUserPassword', cfg.kvDomainPassSecret],
      ];
      for (const [paramName, secretName] of mapPairs) {
        if (typeof secretName === 'string' && secretName.trim()) {
          kvRefs[paramName] = {
            vaultName: vn,
            secretName: core.check(secretName.trim(), PATTERNS.secretName, paramName),
          };
        }
      }
    }
    if (Object.keys(kvRefs).length > 0) out.keyVaultSecretRefs = kvRefs;

    if (cfg.readOnlyPlatformSubscriptions !== undefined) {
      if (!Array.isArray(cfg.readOnlyPlatformSubscriptions)) {
        throw new Error('readOnlyPlatformSubscriptions must be an array.');
      }
      const roSubs = [];
      const seenRo = new Set();
      for (const s of cfg.readOnlyPlatformSubscriptions) {
        const checked = core.check(String(s).trim(), PATTERNS.guid, 'readOnlyPlatformSubscriptions');
        const lower = checked.toLowerCase();
        if (seenSubs.has(lower)) {
          throw new Error(`Subscription "${checked}" cannot appear in both approvedSubscriptions and readOnlyPlatformSubscriptions.`);
        }
        if (!seenRo.has(lower)) {
          seenRo.add(lower);
          roSubs.push(checked);
        }
      }
      if (roSubs.length > 20) {
        throw new Error('readOnlyPlatformSubscriptions exceeds maximum 20 entries.');
      }
      out.readOnlyPlatformSubscriptions = roSubs;
    }

    if (cfg.monitoringSubscriptionId !== undefined && cfg.monitoringSubscriptionId !== null && cfg.monitoringSubscriptionId !== '') {
      out.monitoringSubscriptionId = core.check(String(cfg.monitoringSubscriptionId).trim(), PATTERNS.guid, 'monitoringSubscriptionId');
    }

    if (cfg.privateDnsZonesSubscriptionId !== undefined && cfg.privateDnsZonesSubscriptionId !== null && cfg.privateDnsZonesSubscriptionId !== '') {
      out.privateDnsZonesSubscriptionId = core.check(String(cfg.privateDnsZonesSubscriptionId).trim(), PATTERNS.guid, 'privateDnsZonesSubscriptionId');
    }

    if (cfg.auditRetentionDays !== undefined && cfg.auditRetentionDays !== null && cfg.auditRetentionDays !== '') {
      if (typeof cfg.auditRetentionDays === 'boolean') {
        throw new Error('auditRetentionDays must be an integer 0..4383.');
      }
      const ard = Number(cfg.auditRetentionDays);
      if (!Number.isInteger(ard) || ard < 0 || ard > 4383) {
        throw new Error(`Invalid auditRetentionDays "${cfg.auditRetentionDays}"; expected integer 0..4383.`);
      }
      if (isLab && ard > 31) {
        throw new Error(`caf-audit-retention-gate: auditRetentionDays (${ard}) cannot exceed 31 days when isLab is true.`);
      }
      if (!isLab && ard > 31) {
        if (typeof out.estimatedMonthlyIngestionGb !== 'number' || out.estimatedMonthlyIngestionGb <= 0) {
          throw new Error('caf-audit-retention-gate: estimatedMonthlyIngestionGb > 0 is required when isLab is false and auditRetentionDays > 31.');
        }
        const interactiveExtraDays = Math.max(0, Math.min(ard, 730) - 31);
        const archiveDays = Math.max(0, ard - 730);
        const extendedGb = Number((out.estimatedMonthlyIngestionGb * ((interactiveExtraDays + archiveDays) / 30.4375)).toFixed(4));
        if (extendedGb > 0) {
          out.usageAssumptions = {
            ...(out.usageAssumptions || {}),
            logAnalyticsExtendedRetentionGb: out.usageAssumptions && out.usageAssumptions.logAnalyticsExtendedRetentionGb !== undefined
              ? out.usageAssumptions.logAnalyticsExtendedRetentionGb
              : extendedGb,
          };
          if (!out.unknownCeilings || out.unknownCeilings['logAnalytics:ExtendedRetention'] === undefined) {
            out.unknownCeilings = {
              ...(out.unknownCeilings || {}),
              'logAnalytics:ExtendedRetention': 1.0,
            };
          }
        }
      }
      out.auditRetentionDays = ard;
    }

    if (cfg.resourceGroupOverrides !== undefined) {
      out.resourceGroupOverrides = validateResourceGroupOverridesObject(cfg.resourceGroupOverrides);
      if (isLab && out.resourceGroupOverrides.consolidatedResourceGroupName) {
        throw new Error('caf-rg-lab-ban: resourceGroupOverrides.consolidatedResourceGroupName is forbidden when isLab is true.');
      }
    }

    if (cfg.requiredTagKeys !== undefined) {
      if (!Array.isArray(cfg.requiredTagKeys)) {
        throw new Error('requiredTagKeys must be an array.');
      }
      if (cfg.requiredTagKeys.length > 50) {
        throw new Error('requiredTagKeys exceeds maximum 50 entries.');
      }
      const seenReqTags = new Set();
      const reqTags = [];
      for (let i = 0; i < cfg.requiredTagKeys.length; i++) {
        const key = cfg.requiredTagKeys[i];
        if (typeof key !== 'string' || !PATTERNS.tagKeyAscii.test(key) || ASTRAL_TAG_TEST_RE.test(key)) {
          throw new Error(`Invalid tag key at requiredTagKeys[${i}].`);
        }
        const lower = key.toLowerCase();
        if (RESERVED_LAB_TAG_KEYS.has(lower)) {
          throw new Error(`Reserved lab tag key rejected at requiredTagKeys[${i}].`);
        }
        if (seenReqTags.has(lower)) {
          throw new Error(`Duplicate case-insensitive tag key at requiredTagKeys[${i}].`);
        }
        seenReqTags.add(lower);
        reqTags.push(key);
      }
      out.requiredTagKeys = reqTags;
    }

    if (cfg.tags !== undefined) {
      if (!cfg.tags || typeof cfg.tags !== 'object' || Array.isArray(cfg.tags)) {
        throw new Error('tags must be an object.');
      }
      const entries = Object.entries(cfg.tags);
      const maxTags = isLab ? 45 : 50;
      if (entries.length > maxTags) {
        throw new Error(`tags count (${entries.length}) exceeds maximum ${maxTags}${isLab ? ' for isLab runs' : ''}.`);
      }
      const cleanTags = {};
      const seenTagKeys = new Set();
      for (let i = 0; i < entries.length; i++) {
        const [k, v] = entries[i];
        if (typeof k !== 'string' || !PATTERNS.tagKeyAscii.test(k) || ASTRAL_TAG_TEST_RE.test(k)) {
          throw new Error(`Invalid tag key at tags[${i}].`);
        }
        const lower = k.toLowerCase();
        if (RESERVED_LAB_TAG_KEYS.has(lower)) {
          throw new Error(`Reserved lab tag key rejected at tags[${i}].`);
        }
        if (seenTagKeys.has(lower)) {
          throw new Error(`Duplicate case-insensitive tag key at tags[${i}].`);
        }
        seenTagKeys.add(lower);
        if (typeof v !== 'string' || !PATTERNS.tagValueSafe.test(v) || ASTRAL_TAG_TEST_RE.test(v)) {
          throw new Error(`Invalid tag value at tags[${i}].`);
        }
        cleanTags[k] = v;
      }
      out.tags = cleanTags;
    }

    if (cfg.namingConvention !== undefined) {
      out.namingConvention = validateNamingConventionObject(cfg.namingConvention);
    }

    return out;
  }

  function stripAnsiAndControls(s) {
    return String(s || '')
      .replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '')
      .replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)/g, '')
      .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g, '')
      .replace(ASTRAL_TAG_GLOBAL_RE, '');
  }

  function redactForPublicReport(text, context) {
    const ctx = context || {};
    const known = (ctx.known || []).slice();
    const seenKnown = new Set(known.filter((k) => k && k.value).map((k) => `${k.kind || 'name'}:${String(k.value).toLowerCase()}`));
    const shortPrefixWarnings = [];
    const seenShort = new Set();
    const addSensitiveTerm = (v) => {
      if (typeof v !== 'string') return;
      const trimmed = v.trim();
      if (!trimmed) return;
      if (trimmed.length < 5) {
        const w = `Short prefix "${trimmed}" (< 5 chars) may appear concatenated inside resource names.`;
        if (!seenShort.has(w)) {
          seenShort.add(w);
          shortPrefixWarnings.push(w);
        }
      }
      const key = `name:${trimmed.toLowerCase()}`;
      if (!seenKnown.has(key)) {
        seenKnown.add(key);
        known.push({ kind: 'name', value: trimmed });
      }
    };
    for (const v of ctx.prefixes || []) addSensitiveTerm(v);
    if (ctx.namingConvention && typeof ctx.namingConvention === 'object') {
      for (const k of NAMING_REDACTION_SCALARS) addSensitiveTerm(ctx.namingConvention[k]);
    }
    if (ctx.resourceGroupOverrides && typeof ctx.resourceGroupOverrides === 'object') {
      for (const v of Object.values(ctx.resourceGroupOverrides)) addSensitiveTerm(v);
    }
    if (ctx.tags && typeof ctx.tags === 'object') {
      for (const [k, v] of Object.entries(ctx.tags)) {
        addSensitiveTerm(k);
        addSensitiveTerm(v);
      }
    }
    const escapeRe = (s) => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const dnsAlt = AZURE_DNS_SUFFIXES.map(escapeRe).join('|');
    const azureHostRe = new RegExp(`\\b(?<value>(?:[A-Za-z0-9-]{1,63}\\.){1,16}(?:${dnsAlt}))\\b`, 'gi');
    const patterns = [
      { kind: 'host', re: azureHostRe },
      // Redact all GUIDs (including redact.js PUBLIC_IDS) so no raw GUID survives in public-redacted outputs.
      { kind: 'guid', re: /\b(?<value>[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\b/g },
      // Redact all IPv4 and IPv4/CIDR addresses (including RFC1918 private ranges).
      { kind: 'ip', re: /\b(?<value>(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?:\/(?:3[0-2]|[12]?\d))?)\b/g },
      { kind: 'ip', re: /(?<value>(?:[0-9a-fA-F]{1,4}:){1,7}:(?:[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}){0,6})?|::(?:[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}){0,6}|1)|(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4})/g },
      { kind: 'user', re: /(?<pre>\/(?:Users|home)\/)(?<value>[^/\s'"]+)/gi },
      { kind: 'user', re: /(?<pre>[A-Za-z]:\\Users\\)(?<value>[^\\\s'"]+)/gi },
      { kind: 'name', re: /(?<pre>\/resourceGroups\/)(?<value>[^/\s'"]+)/gi },
      { kind: 'name', re: /(?<pre>\/(?:hostPools|workspaces|virtualNetworks|subnets|storageAccounts|vaults|managedHSMs|dataCollectionEndpoints|dataCollectionRules|galleries|scalingPlans|automationAccounts|privateEndpoints|privateDnsZones|capacityPools|volumes|virtualMachines|roleAssignments|policyAssignments)\/)(?<value>[^/\s'"]+)/gi },
    ];
    // Pre-scrub ANSI/C0/C1/bidi/zero-width/tag controls, secrets, and multi-label *.onmicrosoft.{com,us} before redact.js runs.
    const masked = maskDeploySecrets(stripAnsiAndControls(text));
    let pre = masked.text;
    const tenantMap = {};
    let tenantIdx = 0;
    pre = pre.replace(/\b((?:[A-Za-z0-9-]{1,63}\.){1,16})(onmicrosoft\.(?:com|us))\b/gi, (_, left, dom) => {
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
    const counts = { ...(res.counts || {}) };
    if (masked.count > 0) {
      counts.secret = (counts.secret || 0) + masked.count;
    }
    const total = Object.values(counts).reduce((acc, n) => acc + n, 0);
    return { ...res, counts, total, text: stripAnsiAndControls(res.text), shortPrefixWarnings };
  }

  function redactJsonValues(val, context) {
    if (typeof val === 'string') return redactForPublicReport(val, context).text;
    if (Array.isArray(val)) return val.map((item) => redactJsonValues(item, context));
    if (val && typeof val === 'object') {
      const out = {};
      for (const k of Object.keys(val)) {
        if (!PROTO_KEYS.has(k)) out[k] = redactJsonValues(val[k], context);
      }
      return out;
    }
    return val;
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
      const effContext = {
        ...(context || {}),
        ...(config && config.namingConvention && !(context && context.namingConvention) ? { namingConvention: config.namingConvention } : {}),
        ...(config && config.resourceGroupOverrides && !(context && context.resourceGroupOverrides) ? { resourceGroupOverrides: config.resourceGroupOverrides } : {}),
        ...(config && config.tags && !(context && context.tags) ? { tags: config.tags } : {}),
      };
      base.outputs = redactJsonValues(norm, effContext);
    }
    return base;
  }

  return {
    CONTRACT,
    FEDERALAVD_REPO_URL,
    PINNED_SHA,
    SENTINEL_MARKER,
    SAFE_LIMITS,
    CLEANUP_DEFAULTS,
    AZURE_DNS_SUFFIXES,
    METER_DEFINITIONS,
    PATTERNS,
    PATH_MATRIX,
    STAGE_TEMPLATES,
    checkArmResourceId,
    checkStrictSha40,
    checkLocalParamFile,
    parseJsonSafe,
    maskDeploySecrets,
    normalizeOutputs,
    extractState,
    parseIntake,
    parseCafBinding,
    mergeCafBindings,
    activeSecureStrings,
    validateParametersJson,
    buildParametersJson,
    buildPreflightCommand,
    buildDeployCommand,
    buildResumeCommand,
    buildTeardownCommand,
    estimateCost,
    buildDeployConfig,
    redactForPublicReport,
    buildIssueUrl,
    buildHandoffExport,
  };
});
