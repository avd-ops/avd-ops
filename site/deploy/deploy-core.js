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
    let mlzData = null;
    try { mlzData = require('./missionlz-data.js'); } catch (e) { mlzData = null; }
    module.exports = factory(
      require('../assets/engine/core.js'),
      require('../assets/engine/blocks.js'),
      require('../assets/engine/runin.js'),
      require('../assets/engine/statelines.js'),
      require('../assets/engine/redact.js'),
      require('./deploy-contract.json'),
      mlzData
    );
  } else {
    const e = root.AvdOpsEngine;
    const d = root.AvdOpsDeployData;
    const m = root.AvdOpsMissionLzData || null;
    root.AvdOpsDeployCore = factory(e.core, e.blocks, e.runin, e.statelines, e.redact, d && d.contract, m);
  }
})(typeof self !== 'undefined' ? self : this, function (core, blocks, runin, statelines, redact, CONTRACT, MLZ_DATA) {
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
  const LEARN_LINKS = Object.freeze(Array.isArray(CONTRACT.learnLinks) ? CONTRACT.learnLinks.slice() : []);
  const BYO_DEPLOYER_HANDOFF = CONTRACT.byoDeployerHandoff || {
    billingDisclosures: [],
    teardownDisclosures: [],
    arcOnboardingChecklist: [],
  };
  const BYO_HOST_PLACEMENTS = new Set(['azure-local', 'avd-hybrid', 'mixed']);
  const BYO_REASON_MAP = {
    'azure-local': {
      code: 'azure-local-byo-required',
      text: 'Option 1 BYO-Deployer handoff: Azure/FederalAVD v1 templates target Azure IaaS only; deploy Azure Local (L1/L2) via external BYO tooling (L3 disconnected excluded).',
    },
    'avd-hybrid': {
      code: 'avd-hybrid-byo-required',
      text: 'Option 1 BYO-Deployer handoff: Azure/FederalAVD v1 templates target Azure IaaS only; onboard AVD Hybrid hosts via external BYO tooling and Azure Arc.',
    },
    mixed: {
      code: 'mixed-placement-byo-required',
      text: 'Option 1 BYO-Deployer handoff: mixed hostPlacement pools require splitting into homogeneous pools and external BYO deployment.',
    },
  };
  const ESTATE_ID_RE = /^est-[0-9a-z]{4,12}$/;
  const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
  const SHA256_PREFIXED_RE = /^sha256:[0-9a-f]{64}$/;
  const VM_APP_REF_RE = /^\/subscriptions\/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\/resourcegroups\/[A-Za-z0-9._()-]{1,90}\/providers\/microsoft\.compute\/galleries\/[A-Za-z0-9._-]{1,80}\/applications\/[A-Za-z0-9._-]{1,80}\/versions\/(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$/i;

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
  const SMUGGLE_BMP_RE = /[\u0080-\u009f\u00ad\u034f\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\ufff9-\ufffb]/g;
  const SMUGGLING_CHAR_RE_TEST = /[\u0080-\u009f\u00ad\u034f\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\ufff9-\ufffb]/;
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
    '$schema', 'schema', 'layer', 'profileName', 'bindingOrigin', 'isLab', 'tenantId', 'approvedSubscriptions',
    'targetSubscriptionId', 'monitoringSubscription', 'privateDnsZonesSubscription',
    'connectivitySubscription', 'identifier', 'virtualMachineNamePrefix', 'naming',
    'tagging', 'resourceGroups', 'platformReferences', 'subscriptionGovernance',
  ]);
  const CAF_BINDING_ORIGINS = new Set(['missionlz', 'alz', 'corporate', 'custom']);
  const PRIVATE_DNS_UNION_KEYS = [
    'agentSvc', 'azureAutomation', 'websites', 'websitesScm',
    'avdFeed', 'avdGlobalFeed', 'file', 'queue', 'table',
    'blob', 'vault', 'monitor', 'ods', 'oms', 'sql', 'backup',
  ];
  const PRIVATE_DNS_UNION_KEY_SET = new Set(PRIVATE_DNS_UNION_KEYS);
  const FEDERALAVD_ZONE_PARAM_MAP = {
    backup: 'backupPrivateDnsZoneResourceId',
    blob: 'blobPrivateDnsZoneResourceId',
    file: 'filePrivateDnsZoneResourceId',
    queue: 'queuePrivateDnsZoneResourceId',
    table: 'tablePrivateDnsZoneResourceId',
    vault: 'vaultPrivateDnsZoneResourceId',
    avdFeed: 'avdFeedZoneId',
    avdGlobalFeed: 'avdGlobalFeedZoneId',
    websites: 'websitesPrivateDnsZoneResourceId',
  };
  // Exact match of site/deploy/missionlz-config.schema.json $defs/publicIpv4
  const MLZ_PUBLIC_IPV4_RE = /^(?!0\.)(?!10\.)(?!100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.)(?!127\.)(?!169\.254\.)(?!172\.(?:1[6-9]|2\d|3[0-1])\.)(?!192\.0\.0\.)(?!192\.0\.2\.)(?!192\.168\.)(?!198\.(?:1[89])\.)(?!198\.51\.100\.)(?!203\.0\.113\.)(?!22[4-9]\.)(?!2[3-5]\d\.)(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?:\.(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
  const MLZ_SECRET_PARAM_NAMES = new Set([
    'addsAdministratorPassword',
    'addsSafeModeAdminPassword',
    'windowsVmAdminPassword',
    'linuxVmAdminPasswordOrKey',
    'sharedKey',
  ]);
  const MLZ_SECRET_VALUE_PATTERNS = [
    { name: 'PEM private key', re: /-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----/i },
    { name: 'SAS token', re: /[?&](?:sig|sv)=[^&\s"']{12,}/i },
    { name: 'sharedKey assignment', re: /"sharedKey"\s*:\s*"[^"]{1,}"/i },
    { name: 'password assignment', re: /"(?:addsAdministratorPassword|addsSafeModeAdminPassword|windowsVmAdminPassword|linuxVmAdminPasswordOrKey|password)"\s*:\s*"[^"]{1,}"/i },
  ];
  const MLZ_IDENTIFIER_RE = /^[a-z0-9]{1,5}$/;
  const MLZ_ENV_ABBR_SET = new Set(['dev', 'test', 'prod']);
  const MLZ_FW_SKUS = new Set(['Standard', 'Premium']);
  const MLZ_IDPS_MODES = new Set(['Off', 'Alert', 'Deny']);
  const MLZ_TI_MODES = new Set(['Off', 'Alert', 'Deny']);
  const MLZ_POLICY_VALUES = new Set(['NISTRev4', 'NISTRev5', 'IL5', 'CMMC']);
  const MLZ_VPN_SKUS = new Set(['VpnGw2', 'VpnGw3', 'VpnGw4', 'VpnGw5']);
  const MLZ_LOG_STORAGE_SKUS = new Set(['Standard_LRS', 'Standard_GRS', 'Standard_ZRS', 'Standard_RAGRS']);
  const MLZ_KV_NAME_RE = /^[a-zA-Z0-9-]{3,24}$/;
  const MLZ_KV_SECRET_RE = /^[a-zA-Z0-9-]{1,127}$/;
  const MLZ_ISO_UTC_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?Z$/;
  const MLZ_LAB_RUN_ID_RE = /^[a-zA-Z0-9][a-zA-Z0-9._-]{1,47}$/;
  const MLZ_FQDN_RE = /^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$/;
  const MLZ_MAX_PASTE_BYTES = 512 * 1024;
  const MLZ_MAX_PASTE_DEPTH = 12;

  function validatePrivateDnsZoneMap(mapObj, fieldName) {
    if (!mapObj || typeof mapObj !== 'object' || Array.isArray(mapObj)) {
      throw new Error(`${fieldName} must be an object.`);
    }
    const entries = Object.entries(mapObj);
    if (entries.length > 16) {
      throw new Error(`${fieldName} exceeds maximum 16 Private DNS zone entries.`);
    }
    const out = {};
    for (const [zk, zv] of entries) {
      if (!PRIVATE_DNS_UNION_KEY_SET.has(zk)) {
        throw new Error(`Unsupported Private DNS zone key "${zk}" in ${fieldName}.`);
      }
      out[zk] = checkArmProviderType(zv, `${fieldName}.${zk}`, 'Microsoft.Network', ['privateDnsZones']);
    }
    return out;
  }

  function validateIpv4List(arr, fieldName, minItems, maxItems) {
    if (!Array.isArray(arr) || arr.length < minItems || arr.length > maxItems) {
      throw new Error(`${fieldName} must be an array of ${minItems}..${maxItems} unique IPv4 addresses.`);
    }
    const seen = new Set();
    const out = [];
    for (let i = 0; i < arr.length; i++) {
      const ip = core.check(String(arr[i]).trim(), PATTERNS.ipv4, `${fieldName}[${i}]`);
      if (seen.has(ip)) {
        throw new Error(`Duplicate IPv4 address "${ip}" in ${fieldName}.`);
      }
      seen.add(ip);
      out.push(ip);
    }
    return out;
  }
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
          const nfc = key.normalize('NFC');
          const lower = nfc.toLowerCase();
          if (RESERVED_JSON_KEYS.has(lower) || /^PS/.test(key)) {
            throw new Error(`Rejected disallowed JSON key "${key}" (prototype-pollution or PowerShell-reserved).`);
          }
          if (top.seenNfc.has(nfc)) {
            throw new Error(`Rejected duplicate JSON key after Unicode NFC normalization: "${key}".`);
          }
          if (top.seen.has(lower)) {
            throw new Error(`Rejected duplicate JSON key "${key}" (case-insensitive).`);
          }
          top.seenNfc.add(nfc);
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
        stack.push({ type: 'object', seen: new Set(), seenNfc: new Set(), expect: 'key' });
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
    const rejectBom = Boolean(o.rejectBom);
    const rejectSmuggling = Boolean(o.rejectSmuggling);
    const text = String(raw || '');
    if (utf8Bytes(text) > maxBytes) {
      throw new Error(`JSON input exceeds maximum size (${maxBytes} bytes).`);
    }
    if (rejectBom && text.charCodeAt(0) === 0xfeff) {
      throw new Error('UTF-8 BOM rejected in JSON input.');
    }
    if (rejectSmuggling && (SMUGGLING_CHAR_RE_TEST.test(text) || ASTRAL_TAG_TEST_RE.test(text))) {
      throw new Error('Rejected invisible or bidi-smuggling Unicode character in JSON input.');
    }
    scanJsonKeysAndDepth(text, maxDepth);
    const parsed = JSON.parse(text);
    const checkDepth = (val, d) => {
      if (d > maxDepth) throw new Error(`JSON nesting depth exceeds maximum (${maxDepth}).`);
      if (typeof val === 'string') {
        if (rejectSmuggling && (CONTROL_RE.test(val) || SMUGGLING_CHAR_RE_TEST.test(val) || ASTRAL_TAG_TEST_RE.test(val))) {
          throw new Error('Rejected control or invisible Unicode character in JSON string.');
        }
        return;
      }
      if (typeof val === 'number') {
        if (!Number.isFinite(val) || Math.abs(val) > 9007199254740991) {
          throw new Error(`JSON number out of safe finite bounds: ${String(val)}`);
        }
        return;
      }
      if (!val || typeof val !== 'object') return;
      if (Array.isArray(val)) {
        for (const item of val) checkDepth(item, d + 1);
      } else {
        const seen = new Set();
        const seenNfc = new Set();
        for (const k of Object.keys(val)) {
          if (rejectSmuggling && (CONTROL_RE.test(k) || SMUGGLING_CHAR_RE_TEST.test(k) || ASTRAL_TAG_TEST_RE.test(k))) {
            throw new Error(`Rejected control or invisible Unicode character in JSON key "${k}".`);
          }
          const nfc = k.normalize('NFC');
          const lower = nfc.toLowerCase();
          if (RESERVED_JSON_KEYS.has(lower) || /^PS/.test(k)) {
            throw new Error(`Rejected disallowed JSON key "${k}" (prototype-pollution or PowerShell-reserved).`);
          }
          if (seenNfc.has(nfc)) {
            throw new Error(`Rejected duplicate JSON key after Unicode NFC normalization: "${k}".`);
          }
          if (seen.has(lower)) {
            throw new Error(`Rejected duplicate JSON key "${k}" (case-insensitive).`);
          }
          seenNfc.add(nfc);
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
    if (['azure', 'azure-local', 'avd-hybrid', 'mixed'].includes(masked.hostPlacement)) out.hostPlacement = masked.hostPlacement;
    if (['connected', 'intermittent', 'disconnected'].includes(masked.connectivity)) out.connectivity = masked.connectivity;
    if (masked.profileStorageType === 'azureFiles') out.profileStorageType = 'azure-files';
    else if (['azure-files', 'anf', 'local-smb'].includes(masked.profileStorageType)) out.profileStorageType = masked.profileStorageType;
    if (typeof masked.estate === 'string' && ESTATE_ID_RE.test(masked.estate)) out.estate = masked.estate;
    if (typeof masked.answeredOn === 'string' && ISO_DATE_RE.test(masked.answeredOn)) out.answeredOn = masked.answeredOn;
    if (['entra-only', 'hybrid-ad', 'entra-ds', 'undecided'].includes(masked.identityConstraints)) out.identityConstraints = masked.identityConstraints;
    if (parsed.interrogation && typeof parsed.interrogation === 'object' && !Array.isArray(parsed.interrogation)) {
      const itg = parsed.interrogation;
      if (
        typeof itg.ruleSetSha256 === 'string' && SHA256_PREFIXED_RE.test(itg.ruleSetSha256)
        && typeof itg.designFingerprint === 'string' && SHA256_PREFIXED_RE.test(itg.designFingerprint)
        && typeof itg.status === 'string'
        && ['positive', 'unknown', 'non-positive', 'tension'].includes(itg.costGuardOutcome)
      ) {
        out.interrogation = {
          ruleSetSha256: itg.ruleSetSha256,
          designFingerprint: itg.designFingerprint,
          status: itg.status,
          costGuardOutcome: itg.costGuardOutcome,
        };
      }
    }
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
    if (doc.bindingOrigin !== undefined && (typeof doc.bindingOrigin !== 'string' || !CAF_BINDING_ORIGINS.has(doc.bindingOrigin))) {
      throw new Error(`Invalid CAF bindingOrigin "${String(doc.bindingOrigin)}".`);
    }
    if (doc.isLab !== undefined && typeof doc.isLab !== 'boolean') {
      throw new Error('CAF binding isLab must be a boolean.');
    }

    const out = { schema: 'avd-caf-binding/v1', layer: doc.layer };
    if (doc.$schema !== undefined) out.$schema = doc.$schema;
    if (doc.profileName !== undefined) out.profileName = doc.profileName;
    if (doc.bindingOrigin !== undefined) out.bindingOrigin = doc.bindingOrigin;
    if (doc.isLab !== undefined) out.isLab = doc.isLab;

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
        'existingVnetResourceId', 'existingSubnetResourceId', 'hubVnetResourceId',
        'existingLogAnalyticsWorkspaceResourceId', 'existingKeyVaultResourceId',
        'nvaIpAddress', 'hubDnsServers', 'virtualNetworkGatewayOnHub',
        'firewallPolicyResourceId', 'privateLinkScopeResourceId', 'privateDnsZoneResourceIds',
        'managementGroupScopeNote',
      ]);
      const cleanPr = {};
      const platTypeMap = {
        existingVnetResourceId: ['Microsoft.Network', ['virtualNetworks']],
        existingSubnetResourceId: ['Microsoft.Network', ['virtualNetworks', 'subnets']],
        hubVnetResourceId: ['Microsoft.Network', ['virtualNetworks']],
        existingLogAnalyticsWorkspaceResourceId: ['Microsoft.OperationalInsights', ['workspaces']],
        existingKeyVaultResourceId: ['Microsoft.KeyVault', ['vaults']],
        firewallPolicyResourceId: ['Microsoft.Network', ['firewallPolicies']],
        privateLinkScopeResourceId: ['Microsoft.Insights', ['privateLinkScopes']],
      };
      for (const [pk, pv] of Object.entries(pr)) {
        if (!allowedPr.has(pk)) throw new Error(`Unsupported platformReferences.${pk} property.`);
        if (pk === 'managementGroupScopeNote') {
          if (typeof pv !== 'string' || pv.length < 1 || pv.length > 240 || !PATTERNS.tagValueSafe.test(pv)) {
            throw new Error('Invalid platformReferences.managementGroupScopeNote.');
          }
          cleanPr[pk] = pv;
        } else if (pk === 'nvaIpAddress') {
          cleanPr[pk] = core.check(String(pv).trim(), PATTERNS.ipv4, 'platformReferences.nvaIpAddress');
        } else if (pk === 'hubDnsServers') {
          cleanPr[pk] = validateIpv4List(pv, 'platformReferences.hubDnsServers', 1, 8);
        } else if (pk === 'virtualNetworkGatewayOnHub') {
          if (typeof pv !== 'boolean') {
            throw new Error('platformReferences.virtualNetworkGatewayOnHub must be a boolean.');
          }
          cleanPr[pk] = pv;
        } else if (pk === 'privateDnsZoneResourceIds') {
          cleanPr[pk] = validatePrivateDnsZoneMap(pv, 'platformReferences.privateDnsZoneResourceIds');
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
    for (const armKey of ['existingVnetResourceId', 'existingSubnetResourceId', 'hubVnetResourceId', 'existingLogAnalyticsWorkspaceResourceId', 'existingKeyVaultResourceId', 'firewallPolicyResourceId', 'privateLinkScopeResourceId']) {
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
    if (mergedPlat.privateDnsZoneResourceIds && typeof mergedPlat.privateDnsZoneResourceIds === 'object') {
      const checkedZones = validatePrivateDnsZoneMap(mergedPlat.privateDnsZoneResourceIds, 'platformReferences.privateDnsZoneResourceIds');
      if (authorizedSubs.size > 0) {
        for (const [zk, zv] of Object.entries(checkedZones)) {
          const segs = zv.split('/');
          const zSub = segs[2] ? segs[2].toLowerCase() : '';
          if (!authorizedSubs.has(zSub)) {
            throw new Error(`C37 platformReferences.privateDnsZoneResourceIds.${zk} references unapproved subscription "${zSub}".`);
          }
        }
      }
      if (!base.existingPrivateDnsZoneResourceIds) {
        base.existingPrivateDnsZoneResourceIds = checkedZones;
      }
    }
    if (mergedPlat.existingVnetResourceId && !base.existingVnetResourceId) {
      base.existingVnetResourceId = mergedPlat.existingVnetResourceId;
    }
    if (mergedPlat.hubVnetResourceId && !base.hubVnetResourceId) {
      base.hubVnetResourceId = mergedPlat.hubVnetResourceId;
    }
    if (mergedPlat.nvaIpAddress && !base.nvaIpAddress) {
      base.nvaIpAddress = core.check(String(mergedPlat.nvaIpAddress).trim(), PATTERNS.ipv4, 'platformReferences.nvaIpAddress');
    }
    if (Array.isArray(mergedPlat.hubDnsServers) && mergedPlat.hubDnsServers.length > 0 && !base.customDnsServers) {
      base.customDnsServers = validateIpv4List(mergedPlat.hubDnsServers, 'platformReferences.hubDnsServers', 1, 8);
    }
    if (typeof mergedPlat.virtualNetworkGatewayOnHub === 'boolean' && base.virtualNetworkGatewayOnHub === undefined) {
      base.virtualNetworkGatewayOnHub = mergedPlat.virtualNetworkGatewayOnHub;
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

  function validateSessionHostVmApplications(apps, path, approvedSubscriptions, readOnlyPlatformSubscriptions) {
    if (apps === undefined || apps === null) return [];
    if (!Array.isArray(apps)) {
      throw new Error('sessionHostVmApplications must be an array.');
    }
    if (apps.length === 0) return [];
    if (path !== 'automated') {
      throw new Error(`sessionHostVmApplications is only supported on path "automated" (got "${path}").`);
    }
    if (apps.length > 25) {
      throw new Error(`sessionHostVmApplications count (${apps.length}) exceeds maximum 25.`);
    }
    const allowedSubs = new Set();
    for (const s of approvedSubscriptions || []) {
      if (typeof s === 'string' && s.trim()) allowedSubs.add(s.trim().toLowerCase());
    }
    for (const s of readOnlyPlatformSubscriptions || []) {
      if (typeof s === 'string' && s.trim()) allowedSubs.add(s.trim().toLowerCase());
    }
    const seenOrders = new Set();
    const seenAppDefs = new Set();
    const normalized = [];
    for (let i = 0; i < apps.length; i++) {
      const item = apps[i];
      if (!item || typeof item !== 'object' || Array.isArray(item)) {
        throw new Error(`sessionHostVmApplications[${i}] must be an object.`);
      }
      const keys = Object.keys(item);
      for (const k of keys) {
        if (!['packageReferenceId', 'order', 'treatFailureAsDeploymentFailure'].includes(k)) {
          throw new Error(`sessionHostVmApplications[${i}] contains unexpected property "${k}".`);
        }
      }
      const pkgRef = item.packageReferenceId;
      if (typeof pkgRef !== 'string' || pkgRef.length > 512 || CONTROL_RE.test(pkgRef) || hasTraversalSegment(pkgRef)) {
        throw new Error(`sessionHostVmApplications[${i}].packageReferenceId is invalid.`);
      }
      const m = VM_APP_REF_RE.exec(pkgRef);
      if (!m) {
        throw new Error(`sessionHostVmApplications[${i}].packageReferenceId must be a Compute Gallery application version ARM ID with strict SemVer (rejecting /versions/latest).`);
      }
      const subId = m[1].toLowerCase();
      if (allowedSubs.size > 0 && !allowedSubs.has(subId)) {
        throw new Error(`sessionHostVmApplications[${i}].packageReferenceId subscription "${subId}" is outside approvedSubscriptions and readOnlyPlatformSubscriptions.`);
      }
      const orderVal = item.order;
      if (typeof orderVal !== 'number' || !Number.isInteger(orderVal) || orderVal < 1 || orderVal > 25) {
        throw new Error(`sessionHostVmApplications[${i}].order must be an integer 1..25.`);
      }
      if (seenOrders.has(orderVal)) {
        throw new Error(`Duplicate order (${orderVal}) in sessionHostVmApplications.`);
      }
      seenOrders.add(orderVal);
      const appDefId = pkgRef.replace(/\/versions\/[^/]+$/i, '').toLowerCase();
      if (seenAppDefs.has(appDefId)) {
        throw new Error(`Duplicate Gallery application definition ID in sessionHostVmApplications[${i}].`);
      }
      seenAppDefs.add(appDefId);
      if (typeof item.treatFailureAsDeploymentFailure !== 'boolean') {
        throw new Error(`sessionHostVmApplications[${i}].treatFailureAsDeploymentFailure must be a boolean.`);
      }
      normalized.push({
        packageReferenceId: pkgRef,
        order: orderVal,
        treatFailureAsDeploymentFailure: item.treatFailureAsDeploymentFailure,
      });
    }
    return normalized;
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
      if (cfg.includeAvdBypassRoutes !== undefined && cfg.includeAvdBypassRoutes !== null) {
        if (typeof cfg.includeAvdBypassRoutes !== 'boolean') {
          throw new Error('includeAvdBypassRoutes must be a boolean.');
        }
        if (cfg.includeAvdBypassRoutes === true && routing !== 'nva') {
          throw new Error(`includeAvdBypassRoutes=true requires defaultRouting='nva' (got '${routing}').`);
        }
        set('includeAvdBypassRoutes', cfg.includeAvdBypassRoutes);
      }
      const rawCustomDns = Array.isArray(cfg.customDnsServers)
        ? cfg.customDnsServers
        : (Array.isArray(cfg.customDNSServers) ? cfg.customDNSServers : null);
      if (rawCustomDns && rawCustomDns.length > 0) {
        // Exact uppercase DNS casing required by Azure/FederalAVD deployments/networking/networking.json
        set('customDNSServers', validateIpv4List(rawCustomDns, 'customDnsServers', 1, 8));
      }
      if (typeof cfg.virtualNetworkGatewayOnHub === 'boolean') {
        set('virtualNetworkGatewayOnHub', cfg.virtualNetworkGatewayOnHub);
      }
      const approvedSubSet = new Set(
        (Array.isArray(cfg.approvedSubscriptions) ? cfg.approvedSubscriptions : [])
          .map((s) => String(s || '').trim().toLowerCase())
          .filter(Boolean)
      );
      const roSubSet = new Set(
        (Array.isArray(cfg.readOnlyPlatformSubscriptions) ? cfg.readOnlyPlatformSubscriptions : [])
          .map((s) => String(s || '').trim().toLowerCase())
          .filter(Boolean)
      );
      const isSubWritable = (subId) => {
        const low = String(subId || '').trim().toLowerCase();
        if (!low) return false;
        if (roSubSet.has(low)) return false;
        return approvedSubSet.size === 0 || approvedSubSet.has(low);
      };
      if (typeof cfg.hubVnetResourceId === 'string' && cfg.hubVnetResourceId.trim()) {
        const hubVnetId = checkArmProviderType(cfg.hubVnetResourceId.trim(), 'hubVnetResourceId', 'Microsoft.Network', ['virtualNetworks']);
        const hubSubId = hubVnetId.split('/')[2] || '';
        if (isSubWritable(hubSubId)) {
          set('hubVnetResourceId', hubVnetId);
        }
      }
      let dnsSubId = typeof cfg.privateDnsZonesSubscriptionId === 'string' ? cfg.privateDnsZonesSubscriptionId.trim() : '';
      if (dnsSubId) {
        dnsSubId = core.check(dnsSubId, PATTERNS.guid, 'privateDnsZonesSubscriptionId');
      }
      let dnsSubWritable = dnsSubId ? isSubWritable(dnsSubId) : true;
      const zoneParams = {};
      if (cfg.existingPrivateDnsZoneResourceIds && typeof cfg.existingPrivateDnsZoneResourceIds === 'object') {
        const validatedZones = validatePrivateDnsZoneMap(cfg.existingPrivateDnsZoneResourceIds, 'existingPrivateDnsZoneResourceIds');
        for (const [zKey, paramName] of Object.entries(FEDERALAVD_ZONE_PARAM_MAP)) {
          if (!validatedZones[zKey]) continue;
          const zId = validatedZones[zKey];
          const zSub = (zId.split('/')[2] || '').toLowerCase();
          if (roSubSet.has(zSub) || (approvedSubSet.size > 0 && !approvedSubSet.has(zSub))) {
            dnsSubWritable = false;
          } else {
            zoneParams[paramName] = zId;
          }
        }
      }
      if (dnsSubWritable) {
        if (dnsSubId) {
          set('privateDNSZonesSubscriptionId', dnsSubId);
        }
        const zKeys = Object.keys(zoneParams);
        if (zKeys.length > 0) {
          for (const paramName of zKeys) {
            set(paramName, zoneParams[paramName]);
          }
          set('linkPrivateDnsZonesToNewVnet', cfg.linkPrivateDnsZonesToNewVnet !== undefined ? Boolean(cfg.linkPrivateDnsZonesToNewVnet) : true);
        }
      }
      if (cfg.vnetAddressPrefix) {
        const plan = deriveGreenfieldSubnets(cfg);
        set('vnetAddressPrefixes', [plan.vnetAddressPrefix]);
        set('subnets', plan.managedSubnets.map((s) => ({
          name: s.name,
          addressPrefix: s.addressPrefix,
          purpose: s.purpose,
        })));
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
      if (cfg.keyManagementDisks === 'CustomerManaged') {
        throw new Error('Unsupported keyManagementDisks "CustomerManaged" for path "poc" (hostpoolPoc.json has no keyManagementDisks parameter).');
      }
      if (Array.isArray(cfg.sessionHostVmApplications) && cfg.sessionHostVmApplications.length > 0) {
        throw new Error('sessionHostVmApplications is only supported on path "automated" (got "poc").');
      }
      if (typeof cfg.deploymentVirtualMachineSize === 'string' && cfg.deploymentVirtualMachineSize.trim() !== '') {
        throw new Error('deploymentVirtualMachineSize is not supported for path "poc".');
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
      if (!['PlatformManaged', 'CustomerManaged', 'CustomerManagedHSM'].includes(diskMgmt)) {
        throw new Error(`Unsupported keyManagementDisks "${diskMgmt}".`);
      }
      if (stage === 'automated' && diskMgmt === 'PlatformManaged') {
        throw new Error('Unsupported keyManagementDisks "PlatformManaged" for path "automated": pinned Azure/FederalAVD automatedHostPool.bicep omits pure PlatformManaged (use CustomerManaged or CustomerManagedHSM).');
      }
      const vmApps = cfg.sessionHostVmApplications !== undefined
        ? validateSessionHostVmApplications(
          cfg.sessionHostVmApplications,
          stage,
          cfg.approvedSubscriptions || (cfg.targetSubscriptionId || cfg.subscriptionId ? [cfg.targetSubscriptionId || cfg.subscriptionId] : []),
          cfg.readOnlyPlatformSubscriptions
        )
        : [];
      if (stage === 'automated') {
        set('location', core.check(cfg.location, PATTERNS.region, 'location'));
        set('keyManagementDisks', diskMgmt);
        const rawCleanup = cfg.failedSessionHostCleanupPolicy || mat.defaultFailedCleanupPolicy || 'KeepOne';
        if (!['KeepOne', 'DeleteAll', 'KeepAll', 'KeepNone'].includes(rawCleanup)) {
          throw new Error(`Unsupported failedSessionHostCleanupPolicy "${rawCleanup}".`);
        }
        set('failedSessionHostCleanupPolicy', rawCleanup === 'DeleteAll' ? 'KeepNone' : rawCleanup);
        set('enableMonitoring', Boolean(cfg.enableMonitoring));
        set('deployFSLogixStorage', cfg.deployFSLogixStorage !== false);
        if (vmApps.length > 0) {
          set('sessionHostVmApplications', vmApps);
        }
      } else {
        set('keyManagementDisks', diskMgmt);
        set('enableMonitoring', cfg.enableMonitoring !== undefined ? Boolean(cfg.enableMonitoring) : Boolean(mat.defaultEnableMonitoring));
        set('deployFSLogixStorage', cfg.deployFSLogixStorage !== undefined ? Boolean(cfg.deployFSLogixStorage) : Boolean(mat.defaultDeployFSLogixStorage));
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
      if (cfg.virtualMachineSize !== undefined && cfg.virtualMachineSize !== null && String(cfg.virtualMachineSize).trim() !== '') {
        set('virtualMachineSize', core.check(String(cfg.virtualMachineSize).trim(), PATTERNS.vmSize, 'virtualMachineSize'));
      }
      if (cfg.deploymentVirtualMachineSize !== undefined && cfg.deploymentVirtualMachineSize !== null && String(cfg.deploymentVirtualMachineSize).trim() !== '') {
        const depVmSku = core.check(String(cfg.deploymentVirtualMachineSize).trim(), PATTERNS.vmSize, 'deploymentVirtualMachineSize');
        set(stage === 'automated' ? 'deploymentVirtualMachineSize' : 'deploymentVmSize', depVmSku);
      }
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
    const warnDays = snap.snapshotWarnDays !== undefined ? snap.snapshotWarnDays : SAFE_LIMITS.snapshotWarnDays;
    let ageDays = Infinity;
    let staleWarning = true;
    if (snap.pricedAtUtc) {
      const freshness = checkCatalogFreshness(snap.pricedAtUtc, warnDays, now);
      ageDays = Math.floor(freshness.ageDays);
      staleWarning = freshness.stalePriceSnapshot;
    }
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
      const rawHit = lookupSnapshotPrice(snap.items, cloud, region, key);
      const hit = staleWarning ? null : rawHit;
      const unit = rawHit ? rawHit.unit : (def ? def.unit : fallbackUnit);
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
        const lineNote = (staleWarning && rawHit)
          ? (note ? `${note} — stale_price_snapshot` : 'stale_price_snapshot')
          : note;
        lines.push({ key, category, billingAggregation: agg, qty, unit, unitPrice: null, monthlyUsd: null, status: 'unknown', note: lineNote });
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

    const monitoringEnabled = cfg.enableMonitoring !== undefined
      ? Boolean(cfg.enableMonitoring)
      : Boolean(mat.defaultEnableMonitoring);
    const warnings = [];
    const autoLabNewMonitoring = (path === 'automated' && cfg.isLab === true && monitoringEnabled && cfg.reuseExistingLogAnalyticsWorkspace !== true);

    let dailyQuotaGb = autoLabNewMonitoring
      ? Math.max(0.5, SAFE_LIMITS.defaultDailyQuotaGb)
      : SAFE_LIMITS.defaultDailyQuotaGb;
    if (cfg.logAnalyticsDailyQuotaGb !== undefined && cfg.logAnalyticsDailyQuotaGb !== null && cfg.logAnalyticsDailyQuotaGb !== '') {
      const qVal = Number(cfg.logAnalyticsDailyQuotaGb);
      if (!Number.isFinite(qVal) || qVal < SAFE_LIMITS.minDailyQuotaGb || qVal > SAFE_LIMITS.maxDailyQuotaGb) {
        throw new Error(`Invalid logAnalyticsDailyQuotaGb "${cfg.logAnalyticsDailyQuotaGb}"; expected number ${SAFE_LIMITS.minDailyQuotaGb}..${SAFE_LIMITS.maxDailyQuotaGb}.`);
      }
      if (autoLabNewMonitoring && qVal < 0.5) {
        throw new Error(`Invalid logAnalyticsDailyQuotaGb "${qVal}" for automated lab monitoring; minimum is 0.5 GB/day (brief uncapped pre-PATCH ingestion window applies before Set-DeployLogAnalyticsWorkspaceCap runs).`);
      }
      dailyQuotaGb = qVal;
    }

    if (monitoringEnabled) {
      if (cfg.reuseExistingLogAnalyticsWorkspace === true) {
        const reusedGb = Number(cfg.estimatedMonthlyIngestionGb) > 0 ? Number(cfg.estimatedMonthlyIngestionGb) : 1;
        add('logAnalytics:PerGB2018', 'usage', reusedGb, '1 GB', 'Reused Log Analytics workspace incremental ingestion (daily cap/retention unchanged)');
      } else {
        const quotaGbMonth = Number((dailyQuotaGb * SAFE_LIMITS.ceilingMonthDays).toFixed(4));
        const laNote = autoLabNewMonitoring
          ? `Automated lab dailyQuotaGb: ${dailyQuotaGb} (${quotaGbMonth} GB/month; >= 0.5 GB/day with brief uncapped pre-PATCH ingestion window)`
          : `Lab dailyQuotaGb: ${dailyQuotaGb} (${quotaGbMonth} GB/month; above Azure 0.023 GB/day min)`;
        add('logAnalytics:PerGB2018', 'usage', quotaGbMonth, '1 GB', laNote);
        if (autoLabNewMonitoring) {
          warnings.push('Automated lab monitoring deploys Log Analytics uncapped until Set-DeployLogAnalyticsWorkspaceCap PATCHes dailyQuotaGb >= 0.5; a brief uncapped pre-PATCH ingestion window applies.');
        }
      }
    }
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
    const explicitHelperCount = Number(usage.helperVmCount) > 0 ? Number(usage.helperVmCount) : 0;
    const helperHosts = path === 'automated'
      ? Math.max(1, explicitHelperCount)
      : ((cfg.enableHelperVm === true || explicitHelperCount > 0) ? (explicitHelperCount || 1) : 0);
    if (helperHosts > 0) {
      const helperSku = (typeof cfg.deploymentVirtualMachineSize === 'string' && cfg.deploymentVirtualMachineSize.trim())
        ? core.check(cfg.deploymentVirtualMachineSize.trim(), PATTERNS.vmSize, 'deploymentVirtualMachineSize')
        : 'Standard_D2ads_v5';
      add(`helperVm:${helperSku}`, 'standing', helperHosts, '1 Hour', path === 'automated' ? 'Deployment helper VM (unconditional in automatedHostPool.bicep)' : 'Deployment helper VM');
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

    // Automated path without HSM activates 0d HSM retention; note keyVaults.bicep:134 still forces KV purge protection when deployDiskEncryptionSet: true or fslogixKeyManagementStorage contains CustomerManaged.
    const purgeLocks90 = cfg.isLab !== true || cfg.reuseExistingKeyVault === true || cfg.keyVaultEnablePurgeProtection === true || (path === 'automated' && hsmActive);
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
    if (staleWarning) {
      warnings.push(`stale_price_snapshot: Pinned retail snapshot is ${Number.isFinite(ageDays) ? ageDays : 'unknown'} days old (threshold: ${warnDays} days). Pricing guard failed closed to unknown.`);
    }
    const canProceed = unresolvedUnknowns.length === 0 && o.informedConsentChecked === true && !staleWarning;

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
      stalePriceSnapshot: staleWarning,
      pricingStatus: staleWarning ? 'unknown' : (unresolvedUnknowns.length === 0 ? 'priced' : 'unknown'),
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
    if (cfg.connectivity === 'disconnected') {
      throw new Error('connectivity="disconnected" (L3 disconnected Azure Local) is unsupported for AVD.');
    }
    if (cfg.hostPlacement && cfg.hostPlacement !== 'azure') {
      throw new Error(`hostPlacement="${cfg.hostPlacement}" routes to byo-deployer-handoff/v1 (deployerContract: "none"), not deploy-config/v2.`);
    }
    if (cfg.profileStorageType === 'local-smb' || cfg.storageBackend === 'local-smb') {
      throw new Error('local-smb profile storage is unsupported with hostPlacement="azure".');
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
      schema: 'deploy-config/v2',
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
      if (path === 'automated' && isLab && enableMonitoring && !out.reuseExistingLogAnalyticsWorkspace && qVal < 0.5) {
        throw new Error(`Invalid logAnalyticsDailyQuotaGb "${qVal}" for automated lab monitoring; minimum is 0.5 GB/day.`);
      }
      out.logAnalyticsDailyQuotaGb = qVal;
    } else if (path === 'automated' && isLab && enableMonitoring && !out.reuseExistingLogAnalyticsWorkspace) {
      out.logAnalyticsDailyQuotaGb = Math.max(0.5, SAFE_LIMITS.defaultDailyQuotaGb);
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
      if (!['PlatformManaged', 'CustomerManaged', 'CustomerManagedHSM'].includes(diskKeys)) {
        throw new Error(`Unsupported keyManagementDisks "${diskKeys}".`);
      }
      if (path === 'automated' && diskKeys === 'PlatformManaged') {
        throw new Error('Unsupported keyManagementDisks "PlatformManaged" for path "automated": pinned Azure/FederalAVD automatedHostPool.bicep omits pure PlatformManaged (use CustomerManaged or CustomerManagedHSM).');
      }
      if (path === 'poc' && diskKeys === 'CustomerManaged') {
        throw new Error('Unsupported keyManagementDisks "CustomerManaged" for path "poc" (hostpoolPoc.json has no keyManagementDisks parameter).');
      }
      out.keyManagementDisks = diskKeys;
    }

    const hsmActive = out.keyManagementDisks === 'CustomerManagedHSM' || out.fslogixKeyManagementStorage === 'CustomerManagedHSM';
    const purgeLocks90 = !isLab || reuseExistingKeyVault || keyVaultEnablePurgeProtection || (path === 'automated' && hsmActive);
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

    if (cfg.sessionHostVmApplications !== undefined) {
      const normVmApps = validateSessionHostVmApplications(
        cfg.sessionHostVmApplications,
        path,
        approvedSubscriptions,
        out.readOnlyPlatformSubscriptions
      );
      if (normVmApps.length > 0) {
        out.sessionHostVmApplications = normVmApps;
      }
    }

    if (typeof cfg.deploymentVirtualMachineSize === 'string' && cfg.deploymentVirtualMachineSize.trim() !== '') {
      const depVmSku = core.check(cfg.deploymentVirtualMachineSize.trim(), PATTERNS.vmSize, 'deploymentVirtualMachineSize');
      if (path === 'poc') {
        throw new Error('deploymentVirtualMachineSize is not supported for path "poc".');
      }
      out.deploymentVirtualMachineSize = depVmSku;
    }

    if (cfg.monitoringSubscriptionId !== undefined && cfg.monitoringSubscriptionId !== null && cfg.monitoringSubscriptionId !== '') {
      out.monitoringSubscriptionId = core.check(String(cfg.monitoringSubscriptionId).trim(), PATTERNS.guid, 'monitoringSubscriptionId');
    }

    if (cfg.privateDnsZonesSubscriptionId !== undefined && cfg.privateDnsZonesSubscriptionId !== null && cfg.privateDnsZonesSubscriptionId !== '') {
      out.privateDnsZonesSubscriptionId = core.check(String(cfg.privateDnsZonesSubscriptionId).trim(), PATTERNS.guid, 'privateDnsZonesSubscriptionId');
    }
    if (cfg.vnetAddressPrefix !== undefined && cfg.vnetAddressPrefix !== null && String(cfg.vnetAddressPrefix).trim() !== '') {
      const vp = String(cfg.vnetAddressPrefix).trim();
      if (!isValidRfc1918Cidr(vp)) throw new Error(`vnetAddressPrefix "${vp}" must be a strict RFC1918 IPv4 CIDR with zero host bits.`);
      out.vnetAddressPrefix = vp;
    }
    if (cfg.existingSubnetPrefix !== undefined && cfg.existingSubnetPrefix !== null && String(cfg.existingSubnetPrefix).trim() !== '') {
      const sp = String(cfg.existingSubnetPrefix).trim();
      if (!isValidRfc1918Cidr(sp)) throw new Error(`existingSubnetPrefix "${sp}" must be a strict RFC1918 IPv4 CIDR with zero host bits.`);
      out.existingSubnetPrefix = sp;
    }
    if (cfg.deploymentMethod !== undefined && cfg.deploymentMethod !== null && String(cfg.deploymentMethod).trim() !== '') {
      const dm = String(cfg.deploymentMethod).trim();
      if (!['interactive', 'github-actions-oidc'].includes(dm)) throw new Error(`Unsupported deploymentMethod "${dm}".`);
      out.deploymentMethod = dm;
    }
    if (typeof cfg.hubVnetResourceId === 'string' && cfg.hubVnetResourceId.trim()) {
      out.hubVnetResourceId = checkArmResourceId(cfg.hubVnetResourceId.trim(), 'hubVnetResourceId');
    }
    if (cfg.customDnsServers !== undefined && cfg.customDnsServers !== null) {
      if (Array.isArray(cfg.customDnsServers) && cfg.customDnsServers.length > 0) {
        out.customDnsServers = validateIpv4List(cfg.customDnsServers, 'customDnsServers', 1, 8);
      } else if (!Array.isArray(cfg.customDnsServers)) {
        throw new Error('customDnsServers must be an array of 1..8 unique IPv4 addresses.');
      }
    }
    if (cfg.includeAvdBypassRoutes !== undefined && cfg.includeAvdBypassRoutes !== null) {
      if (typeof cfg.includeAvdBypassRoutes !== 'boolean') {
        throw new Error('includeAvdBypassRoutes must be a boolean.');
      }
      if (cfg.includeAvdBypassRoutes === true && out.defaultRouting !== 'nva') {
        throw new Error(`includeAvdBypassRoutes=true requires defaultRouting='nva' (got '${out.defaultRouting || 'default'}').`);
      }
      out.includeAvdBypassRoutes = cfg.includeAvdBypassRoutes;
    }
    if (cfg.existingPrivateDnsZoneResourceIds !== undefined && cfg.existingPrivateDnsZoneResourceIds !== null) {
      const zMap = validatePrivateDnsZoneMap(cfg.existingPrivateDnsZoneResourceIds, 'existingPrivateDnsZoneResourceIds');
      if (Object.keys(zMap).length > 0) {
        out.existingPrivateDnsZoneResourceIds = zMap;
      }
    }
    if (cfg.expectedMonthlyActiveHoursPerHost !== undefined && cfg.expectedMonthlyActiveHoursPerHost !== null && cfg.expectedMonthlyActiveHoursPerHost !== '') {
      if (typeof cfg.expectedMonthlyActiveHoursPerHost === 'boolean') throw new Error('expectedMonthlyActiveHoursPerHost must be a number in (0, 744].');
      const hrs = Number(cfg.expectedMonthlyActiveHoursPerHost);
      if (!Number.isFinite(hrs) || hrs <= 0 || hrs > 744) throw new Error(`expectedMonthlyActiveHoursPerHost (${cfg.expectedMonthlyActiveHoursPerHost}) must be in (0, 744].`);
      out.expectedMonthlyActiveHoursPerHost = hrs;
    }
    if (cfg.diskSku !== undefined && cfg.diskSku !== null && String(cfg.diskSku).trim() !== '') {
      const ds = String(cfg.diskSku).trim();
      if (!['Premium_LRS', 'StandardSSD_LRS', 'Standard_LRS'].includes(ds)) throw new Error(`Unsupported diskSku "${ds}".`);
      out.diskSku = ds;
    }
    if (cfg.subscriptionTopology !== undefined && cfg.subscriptionTopology !== null && String(cfg.subscriptionTopology).trim() !== '') {
      const st = String(cfg.subscriptionTopology).trim();
      if (!['single-sub', 'alz-three-sub'].includes(st)) throw new Error(`Unsupported subscriptionTopology "${st}".`);
      out.subscriptionTopology = st;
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
    if (payloadOrText && typeof payloadOrText === 'object') {
      if (payloadOrText.exportMode === 'local-attach') {
        throw new Error('Refusing to construct public issue URL from local-attach payload.');
      }
      if ((payloadOrText.customOverridesApplied === true || payloadOrText.exportable === false) && hasExactOverrideDollars(payloadOrText)) {
        throw new OverrideEgressError('Refusing to construct public issue URL containing exact local-override dollar fields.');
      }
    }
    if (typeof payloadOrText === 'string') {
      if (/"exportMode"\s*:\s*"local-attach"/.test(payloadOrText)) {
        throw new Error('Refusing to construct public issue URL from local-attach payload.');
      }
      let parsedObj = null;
      const trimmed = payloadOrText.trim();
      if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
        try {
          const parsed = parseJsonSafe(payloadOrText, {
            maxBytes: MAX_JSON_BYTES,
            maxDepth: MAX_JSON_DEPTH,
            rejectBom: true,
            rejectSmuggling: false,
          });
          if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
            parsedObj = parsed;
          }
        } catch (err) {
          parsedObj = null;
        }
      }
      if (parsedObj) {
        if (parsedObj.exportMode === 'local-attach') {
          throw new Error('Refusing to construct public issue URL from local-attach payload.');
        }
        if ((parsedObj.customOverridesApplied === true || parsedObj.exportable === false) && hasExactOverrideDollars(parsedObj)) {
          throw new OverrideEgressError('Refusing to construct public issue URL containing exact local-override dollar fields.');
        }
      } else {
        const signalsOverride = /"customOverridesApplied"\s*:\s*true\b/.test(payloadOrText)
          || /"exportable"\s*:\s*false\b/.test(payloadOrText)
          || /\bcustomOverridesApplied\s*[:=]\s*true\b/.test(payloadOrText)
          || /\bexportable\s*[:=]\s*false\b/.test(payloadOrText);
        if (signalsOverride && (WP_DOLLAR_PROSE_RE.test(payloadOrText) || WP_EXACT_DOLLAR_JSON_RE.test(payloadOrText))) {
          throw new OverrideEgressError('Refusing to construct public issue URL containing exact local-override dollar fields.');
        }
      }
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

  function buildByoDeployerHandoff(config, intake) {
    const cfg = config || {};
    const itk = intake || {};
    const rawHp = cfg.hostPlacement || itk.hostPlacement || '';
    if (!BYO_HOST_PLACEMENTS.has(rawHp)) {
      throw new Error(`buildByoDeployerHandoff requires non-Azure hostPlacement (azure-local, avd-hybrid, or mixed), got "${rawHp}".`);
    }

    const rawConn = cfg.connectivity !== undefined && cfg.connectivity !== ''
      ? cfg.connectivity
      : (itk.connectivity !== undefined && itk.connectivity !== '' ? itk.connectivity : 'connected');
    if (rawConn === 'disconnected') {
      throw new Error('connectivity="disconnected" (L3 disconnected Azure Local) is unsupported-environment for AVD.');
    }
    if (rawConn !== 'connected' && rawConn !== 'intermittent') {
      throw new Error(`Invalid connectivity "${rawConn}"; expected "connected" or "intermittent".`);
    }

    const rawPst = cfg.profileStorageType || cfg.storageBackend || itk.profileStorageType || 'azure-files';
    const profileStorageType = rawPst === 'azureFiles' || rawPst === 'azurefiles' ? 'azure-files' : rawPst;
    if (!['azure-files', 'anf', 'local-smb'].includes(profileStorageType)) {
      throw new Error(`Unsupported profileStorageType "${rawPst}"; expected "azure-files", "anf", or "local-smb".`);
    }

    const cloud = cfg.cloud || itk.cloud || 'commercial';
    if (cloud !== 'commercial' && cloud !== 'usgov') {
      throw new Error(`Unsupported cloud "${cloud}"; expected "commercial" or "usgov".`);
    }

    const identityConstraints = cfg.identityConstraints || itk.identityConstraints || 'undecided';
    if (!['entra-only', 'hybrid-ad', 'entra-ds', 'undecided'].includes(identityConstraints)) {
      throw new Error(`Unsupported identityConstraints "${identityConstraints}".`);
    }

    const estate = cfg.estate || itk.estate || 'est-00000000';
    if (typeof estate !== 'string' || !ESTATE_ID_RE.test(estate)) {
      throw new Error(`Invalid estate pseudonym "${estate}".`);
    }

    const answeredOn = cfg.answeredOn || itk.answeredOn || new Date().toISOString().slice(0, 10);
    if (typeof answeredOn !== 'string' || !ISO_DATE_RE.test(answeredOn)) {
      throw new Error(`Invalid answeredOn date "${answeredOn}".`);
    }

    const rawItg = cfg.interrogation || itk.interrogation;
    let interrogation;
    if (rawItg) {
      if (rawItg.status !== 'aligned') {
        throw new Error(`Refusing BYO handoff with interrogation.status="${String(rawItg.status)}" (requires "aligned").`);
      }
      if (typeof rawItg.ruleSetSha256 !== 'string' || !SHA256_PREFIXED_RE.test(rawItg.ruleSetSha256)) {
        throw new Error('Invalid interrogation.ruleSetSha256.');
      }
      if (typeof rawItg.designFingerprint !== 'string' || !SHA256_PREFIXED_RE.test(rawItg.designFingerprint)) {
        throw new Error('Invalid interrogation.designFingerprint.');
      }
      if (!['positive', 'unknown', 'non-positive', 'tension'].includes(rawItg.costGuardOutcome)) {
        throw new Error(`Invalid interrogation.costGuardOutcome "${String(rawItg.costGuardOutcome)}".`);
      }
      interrogation = {
        ruleSetSha256: rawItg.ruleSetSha256,
        designFingerprint: rawItg.designFingerprint,
        status: 'aligned',
        costGuardOutcome: rawItg.costGuardOutcome,
      };
    } else {
      interrogation = {
        ruleSetSha256: `sha256:${'0'.repeat(64)}`,
        designFingerprint: `sha256:${'0'.repeat(64)}`,
        status: 'aligned',
        costGuardOutcome: 'unknown',
      };
    }

    for (const u of LEARN_LINKS) {
      if (typeof u !== 'string' || !u.startsWith('https://learn.microsoft.com/')) {
        throw new Error(`Unallowed learnLinks URL "${String(u)}".`);
      }
    }

    const rInfo = BYO_REASON_MAP[rawHp];
    if (RAW_GUID_RE.test(rInfo.text)) {
      throw new Error('BYO handoff reason must not contain raw GUIDs.');
    }

    const billingDisclosures = (BYO_DEPLOYER_HANDOFF.billingDisclosures || []).map((b) => {
      if (b.manualCeilingUsd === 0) {
        throw new Error(`BYO billingDisclosure "${b.id}" forbids literal 0.`);
      }
      return { ...b };
    });
    const teardownDisclosures = (BYO_DEPLOYER_HANDOFF.teardownDisclosures || []).map((t) => ({ ...t }));
    const arcOnboardingChecklist = (BYO_DEPLOYER_HANDOFF.arcOnboardingChecklist || []).map((c) => ({ ...c }));

    return {
      schema: 'byo-deployer-handoff/v1',
      deployerContract: 'none',
      estate,
      answeredOn,
      hostPlacement: rawHp,
      cloud,
      connectivity: rawConn,
      identityConstraints,
      profileStorageType,
      reasonCode: rInfo.code,
      reason: rInfo.text,
      interrogation,
      learnLinks: LEARN_LINKS.slice(),
      billingDisclosures,
      teardownDisclosures,
      arcOnboardingChecklist,
      redactionStatus: 'public-redacted',
    };
  }

  // ---------------------------------------------------------------------------
  // Wave 1 (ADR 0072): A4 CIDR/capacity, A5/B1 5-model pricing & exports,
  // C1 GitHub Actions OIDC fork, and D1 DEPLOYMENT-GUIDE.md generators.
  // ---------------------------------------------------------------------------
  const ANNUALIZED_MONTH_HOURS = 730;
  const CEILING_MONTH_HOURS = SAFE_LIMITS.ceilingMonthHours || 744;
  const CIDR_RE = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\/(\d{1,2})$/;
  const RFC8785_UNSAFE = /[\u0000-\u001f\u007f]/g;

  function parseStrictIpv4Cidr(cidr) {
    if (typeof cidr !== 'string') return null;
    const m = CIDR_RE.exec(cidr.trim());
    if (!m) return null;
    const octs = [Number(m[1]), Number(m[2]), Number(m[3]), Number(m[4])];
    const prefix = Number(m[5]);
    if (prefix < 0 || prefix > 32) return null;
    for (let i = 0; i < 4; i++) {
      if (!Number.isInteger(octs[i]) || octs[i] < 0 || octs[i] > 255) return null;
    }
    const addr = (((octs[0] << 24) | (octs[1] << 16) | (octs[2] << 8) | octs[3]) >>> 0);
    const mask = prefix === 0 ? 0 : ((0xFFFFFFFF << (32 - prefix)) >>> 0);
    if (((addr & mask) >>> 0) !== addr) return null;
    return { addr, prefix, mask, size: Math.pow(2, 32 - prefix) };
  }

  function intToIpv4(num) {
    const u = num >>> 0;
    return `${(u >>> 24) & 255}.${(u >>> 16) & 255}.${(u >>> 8) & 255}.${u & 255}`;
  }

  function isValidRfc1918Cidr(cidr) {
    const p = parseStrictIpv4Cidr(cidr);
    if (!p) return false;
    const in10 = p.prefix >= 8 && (p.addr >>> 24) === 10;
    const in172 = p.prefix >= 12 && (p.addr >>> 20) === 0xAC1;
    const in192 = p.prefix >= 16 && (p.addr >>> 16) === 0xC0A8;
    return in10 || in172 || in192;
  }

  function ceilPow2(n) {
    const target = Math.max(1, Math.ceil(n));
    let v = 1;
    while (v < target) v *= 2;
    return v;
  }

  function prefixForBlock(blockSize) {
    return 32 - Math.round(Math.log2(blockSize));
  }

  function deriveGreenfieldSubnets(config) {
    const cfg = config || {};
    const vnetPrefix = String(cfg.vnetAddressPrefix || '').trim();
    if (!isValidRfc1918Cidr(vnetPrefix)) {
      throw new Error(`Invalid RFC1918 vnetAddressPrefix "${vnetPrefix}" (must be strict 10/8, 172.16/12, or 192.168/16 with zero host bits).`);
    }
    const vnet = parseStrictIpv4Cidr(vnetPrefix);
    const vnetStart = vnet.addr;
    const vnetEnd = vnetStart + vnet.size - 1;

    const hostsCount = Math.max(1, Number(cfg.sessionHostCount || 2));
    const ua = cfg.usageAssumptions || {};
    const peCount = Number(ua.privateEndpointCount || 0);
    const bastionCount = Number(ua.bastionCount || 0);
    const path = cfg.path || 'standard';
    const routing = cfg.defaultRouting || 'nat';
    const storageBackend = cfg.storageBackend === 'azurefiles' ? 'azureFiles' : (cfg.storageBackend || 'azureFiles');
    const fwSku = cfg.firewallSku || (routing === 'nva' ? 'Standard' : null);
    const forcedTunneling = Boolean(cfg.forcedTunneling);

    const hostsBlock = Math.max(64, ceilPow2(hostsCount * 3 + 5));
    const pePrefix = peCount > 20 ? 26 : 27;

    const specs = [
      { order: 0, name: 'snet-avd-hosts', purpose: 'hosts', prefix: prefixForBlock(hostsBlock), managedBy: 'federalavd', note: `peak + 2x surge + 5 reserved (min /26, ${hostsBlock - 5} usable IPs)` },
      { order: 1, name: 'snet-private-endpoints', purpose: 'privateEndpoints', prefix: pePrefix, managedBy: 'federalavd', note: peCount > 20 ? 'Private Endpoints (>20 PEs)' : 'Private Endpoints (<=20 PEs)' },
    ];
    if (path === 'automated') {
      specs.push({ order: 2, name: 'snet-function-app', purpose: 'functionApp', prefix: 28, managedBy: 'federalavd', note: 'Automated host pool lifecycle Function App delegation' });
    }
    if (routing === 'nva' || fwSku) {
      specs.push({ order: 3, name: 'AzureFirewallSubnet', purpose: 'AzureFirewallSubnet', prefix: 26, managedBy: 'out-of-band', note: 'Out-of-band hub reservation; NOT emitted into networking.parameters.json' });
    }
    if (fwSku === 'Basic' || (forcedTunneling && (fwSku === 'Standard' || fwSku === 'Premium'))) {
      specs.push({ order: 4, name: 'AzureFirewallManagementSubnet', purpose: 'AzureFirewallManagementSubnet', prefix: 26, managedBy: 'out-of-band', note: 'Required for Azure Firewall Basic SKU or forced-tunneled Standard/Premium (out-of-band)' });
    }
    if (bastionCount > 0) {
      specs.push({ order: 5, name: 'AzureBastionSubnet', purpose: 'AzureBastionSubnet', prefix: 26, managedBy: 'out-of-band', note: 'Out-of-band Azure Bastion reservation; NOT emitted into networking.parameters.json' });
    }
    if (storageBackend === 'anf') {
      specs.push({ order: 6, name: 'snet-anf-delegated', purpose: 'anf-delegated', prefix: 28, managedBy: 'out-of-band', note: 'ANF minimum /28; plan /26-/27 for multi-volume estates (Learn: delegate-subnet)' });
    }

    specs.sort((a, b) => (a.prefix - b.prefix) || (a.order - b.order));
    let cursor = vnetStart;
    let totalBlocks = 0;
    const allSubnets = [];
    for (const spec of specs) {
      const blockSize = Math.pow(2, 32 - spec.prefix);
      totalBlocks += blockSize;
      const aligned = Math.ceil(cursor / blockSize) * blockSize;
      if (aligned + blockSize - 1 > vnetEnd) {
        const minBlock = ceilPow2(totalBlocks);
        const minPrefix = Math.max(8, prefixForBlock(minBlock));
        throw new Error(`vnetAddressPrefix ${vnetPrefix} cannot fit all required and reserved subnets without overlap; minimum recommended prefix is /${minPrefix}.`);
      }
      allSubnets.push({
        name: spec.name,
        addressPrefix: `${intToIpv4(aligned)}/${spec.prefix}`,
        purpose: spec.purpose,
        prefix: spec.prefix,
        usableIps: blockSize - 5,
        managedBy: spec.managedBy,
        note: spec.note,
      });
      cursor = aligned + blockSize;
    }

    return {
      vnetAddressPrefix: vnetPrefix,
      managedSubnets: allSubnets.filter((s) => s.managedBy === 'federalavd'),
      reservedOutOfBandSubnets: allSubnets.filter((s) => s.managedBy === 'out-of-band'),
      allSubnets,
    };
  }

  function checkBrownfieldCapacity(subnetPrefix, sessionHostCount, helperCount, usedIps) {
    const p = parseStrictIpv4Cidr(subnetPrefix);
    if (!p || !isValidRfc1918Cidr(subnetPrefix)) {
      throw new Error(`Invalid RFC1918 existingSubnetPrefix "${subnetPrefix}".`);
    }
    const hosts = Math.max(1, Number(sessionHostCount || 1));
    const helpers = Math.max(0, Number(helperCount || 0));
    const used = Math.max(0, Number(usedIps || 0));
    const availableIps = p.size - 5 - used;
    const requiredIps = (hosts * 3) + helpers + 1;
    return {
      subnetPrefix: String(subnetPrefix).trim(),
      prefix: p.prefix,
      totalIps: p.size,
      usedIps: used,
      availableIps,
      requiredIps,
      sufficient: availableIps >= requiredIps,
      note: 'Offline check assumes usedIps=0; Wave 2 Tier 1 queries live usedIps from ARM.',
    };
  }

  function stripControls(val, maxLen) {
    const s = String(val === undefined || val === null ? '' : val).replace(RFC8785_UNSAFE, ' ').trim();
    return maxLen ? s.slice(0, maxLen) : s;
  }

  function jcsStringify(value) {
    if (value === null || typeof value !== 'object') return JSON.stringify(value);
    if (Array.isArray(value)) return `[${value.map((x) => jcsStringify(x)).join(',')}]`;
    const keys = Object.keys(value).filter((k) => value[k] !== undefined).sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${jcsStringify(value[k])}`).join(',')}}`;
  }

  function lookupVmSnapshotItem(config, retailSnapshot) {
    const snap = retailSnapshot || {};
    const items = Array.isArray(snap.items) ? snap.items : [];
    const cloud = config.cloud || 'commercial';
    const region = String(config.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2')).toLowerCase();
    const vmSize = config.virtualMachineSize || 'Standard_D4ads_v5';
    const meterKey = `vm:${vmSize}`;
    return items.find((i) => i.cloud === cloud && String(i.region).toLowerCase() === region && i.meterKey === meterKey)
      || items.find((i) => i.cloud === cloud && i.meterKey === meterKey)
      || null;
  }

  function buildCostComparison(config, retailSnapshot) {
    const cfg = config || {};
    const hosts = Math.max(1, Number(cfg.sessionHostCount || 2));
    const expectedHrs = (cfg.expectedMonthlyActiveHoursPerHost !== undefined && cfg.expectedMonthlyActiveHoursPerHost !== null)
      ? Number(cfg.expectedMonthlyActiveHoursPerHost)
      : ANNUALIZED_MONTH_HOURS;
    if (!Number.isFinite(expectedHrs) || expectedHrs <= 0 || expectedHrs > CEILING_MONTH_HOURS) {
      throw new Error(`expectedMonthlyActiveHoursPerHost (${expectedHrs}) must be in (0, ${CEILING_MONTH_HOURS}].`);
    }
    const vmItem = lookupVmSnapshotItem(cfg, retailSnapshot);
    const paygHourly = (vmItem && Number.isFinite(Number(vmItem.retailPrice)) && Number(vmItem.retailPrice) > 0)
      ? Number(vmItem.retailPrice)
      : null;
    const cr = (vmItem && vmItem.commitmentRates && typeof vmItem.commitmentRates === 'object') ? vmItem.commitmentRates : {};
    const round2 = (x) => Math.round(x * 100) / 100;
    const roundPct = (x) => Math.round(x * 10) / 10;

    function buildModel(id, label, hourly) {
      if (hourly === null || hourly === undefined || !Number.isFinite(Number(hourly)) || Number(hourly) <= 0) {
        return {
          id,
          label,
          hourlyPerHostUsd: 'unavailable',
          monthly730Usd: 'unavailable',
          monthlyExpectedHoursUsd: 'unavailable',
          annualUsd: 'unavailable',
          ceiling744Usd: 'unavailable',
          breakEvenUtilizationPct: 'unavailable',
        };
      }
      const h = Number(hourly);
      const isCommitment = id !== 'payg';
      const monthly730 = round2(h * ANNUALIZED_MONTH_HOURS * hosts);
      const monthlyExp = isCommitment ? monthly730 : round2(h * expectedHrs * hosts);
      const bePct = (paygHourly && isCommitment) ? roundPct((h / paygHourly) * 100) : (id === 'payg' ? 100 : 'unavailable');
      return {
        id,
        label,
        hourlyPerHostUsd: Math.round(h * 1000000) / 1000000,
        monthly730Usd: monthly730,
        monthlyExpectedHoursUsd: monthlyExp,
        annualUsd: round2(monthly730 * 12),
        ceiling744Usd: round2(h * CEILING_MONTH_HOURS * hosts),
        breakEvenUtilizationPct: bePct,
      };
    }

    const models = [
      buildModel('payg', 'PAYG (on-demand)', paygHourly),
      buildModel('sp1y', '1-Year Savings Plan', cr.sp1yHourly),
      buildModel('sp3y', '3-Year Savings Plan', cr.sp3yHourly),
      buildModel('ri1y', '1-Year Reserved Instance', cr.ri1yHourly),
      buildModel('ri3y', '3-Year Reserved Instance', cr.ri3yHourly),
    ];

    return {
      schema: 'cost-comparison/v1',
      currency: 'USD',
      computeBasis: 'non-windows-ahub',
      windowsLicenseNote: 'Windows / M365 license eligibility is separate; Azure Retail Prices API attaches Savings Plans and Reservations only to non-Windows compute meters.',
      sessionHostCount: hosts,
      virtualMachineSize: cfg.virtualMachineSize || 'Standard_D4ads_v5',
      cloud: cfg.cloud || 'commercial',
      region: cfg.location || (cfg.cloud === 'usgov' ? 'usgovvirginia' : 'eastus2'),
      ceilingHoursPerMonth: CEILING_MONTH_HOURS,
      annualizedHoursPerMonth: ANNUALIZED_MONTH_HOURS,
      expectedMonthlyActiveHoursPerHost: expectedHrs,
      models,
    };
  }

  function buildExpensiveComponentCallouts(config, retailSnapshot) {
    const cfg = config || {};
    const cloud = cfg.cloud || 'commercial';
    const items = (retailSnapshot && Array.isArray(retailSnapshot.items)) ? retailSnapshot.items : [];
    const findPrice = (mk) => {
      const m = items.find((i) => i.cloud === cloud && i.meterKey === mk);
      return m && Number.isFinite(Number(m.retailPrice)) ? Number(m.retailPrice) : null;
    };
    const round2 = (x) => Math.round(x * 100) / 100;
    const callouts = [];
    const ua = cfg.usageAssumptions || {};

    if (cfg.defaultRouting === 'nva') {
      const natHr = findPrice('natGateway:Standard') ?? (cloud === 'usgov' ? 0.054 : 0.045);
      const pipHr = findPrice('publicIp:Static') ?? 0.005;
      const dataGb = Number(ua.natGatewayDataProcessedGb || 0);
      const natDataRate = 0.045;
      const addedNatMonthly = round2((natHr + pipHr) * ANNUALIZED_MONTH_HOURS + dataGb * natDataRate);
      const fwHr = findPrice('firewall:Standard');
      const netDelta = fwHr !== null ? round2(fwHr * ANNUALIZED_MONTH_HOURS - addedNatMonthly) : 'unavailable';
      callouts.push({
        component: 'Hub Azure Firewall / NVA routing',
        currentSetting: 'defaultRouting: "nva"',
        recommendedAlternative: 'defaultRouting: "nat"',
        addedReplacementMonthlyUsd: addedNatMonthly,
        estimatedNetMonthlySavingsUsd: netDelta,
        note: `Net delta accounts for added natGateway:Standard ($${natHr}/hr) + publicIp:Static ($${pipHr}/hr) + natGateway:DataProcessed (${dataGb} GB), not $0 egress.`,
      });
    }
    if (cfg.storageBackend === 'anf') {
      callouts.push({
        component: 'Azure NetApp Files 4 TiB pool',
        currentSetting: 'storageBackend: "anf"',
        recommendedAlternative: 'storageBackend: "azureFiles"',
        addedReplacementMonthlyUsd: 'varies-by-provisioned-gb',
        estimatedNetMonthlySavingsUsd: 'unavailable',
        note: 'ANF minimum 4 TiB pool is omitted from snapshot so Step 2 surfaces its unknown mandatory ceiling fail-closed.',
      });
    }
    if (cfg.deployDDoSNetworkProtection === true) {
      callouts.push({
        component: 'DDoS Network Protection',
        currentSetting: 'deployDDoSNetworkProtection: true',
        recommendedAlternative: 'deployDDoSNetworkProtection: false',
        addedReplacementMonthlyUsd: 0,
        estimatedNetMonthlySavingsUsd: 'unavailable',
        note: 'DDoS Network Protection carries a high fixed monthly floor (~$2,000+/mo; omitted from snapshot fail-closed).',
      });
    }
    if (cfg.keyManagementDisks === 'CustomerManagedHSM') {
      const isAutomated = cfg.path === 'automated';
      callouts.push({
        component: 'Azure Key Vault Managed HSM',
        currentSetting: 'keyManagementDisks: "CustomerManagedHSM"',
        recommendedAlternative: isAutomated ? 'keyManagementDisks: "CustomerManaged"' : 'keyManagementDisks: "PlatformManaged"',
        addedReplacementMonthlyUsd: 0,
        estimatedNetMonthlySavingsUsd: 'unavailable',
        note: isAutomated
          ? 'Switch to CustomerManaged (Key Vault key, $0 Managed HSM overrun; note keyVaults.bicep:134 forces Key Vault purge protection when deployDiskEncryptionSet is true or fslogixKeyManagementStorage contains CustomerManaged). Path "automated" forbids pure PlatformManaged in pinned Azure/FederalAVD automatedHostPool.bicep.'
          : 'Switch to PlatformManaged on standard/poc paths to avoid Managed HSM hourly and soft-delete retention billing.',
      });
    }
    if (Number(ua.bastionCount || 0) > 0) {
      callouts.push({
        component: 'Azure Bastion Standard/Premium',
        currentSetting: `usageAssumptions.bastionCount: ${Number(ua.bastionCount)}`,
        recommendedAlternative: 'usageAssumptions.bastionCount: 0',
        addedReplacementMonthlyUsd: 0,
        estimatedNetMonthlySavingsUsd: 'unavailable',
        note: 'Disable hub Bastion via usageAssumptions.bastionCount: 0 or external hub policy (never enableHelperVm, which controls helperVm:Standard_D2ads_v5).',
      });
    }
    return callouts;
  }

  function neutralizeCsvCell(raw) {
    const flattened = String(raw === undefined || raw === null ? '' : raw).replace(/\r\n|\r|\n/g, ' ');
    const trimmedLeading = flattened.replace(/^[ \t\f\v]+/, '');
    const dangerous = trimmedLeading.length > 0 && ['=', '+', '-', '@', '\t', '\r', '|'].includes(trimmedLeading[0]);
    const safe = (dangerous || flattened.startsWith('\t') || flattened.startsWith('\r'))
      ? `'${flattened}`
      : flattened;
    if (safe.includes(',') || safe.includes('"') || safe.includes("'")) {
      return `"${safe.replace(/"/g, '""')}"`;
    }
    return safe;
  }

  function buildPricingCalculatorCsv(config, costComparison) {
    const cmp = costComparison || buildCostComparison(config, { items: [] });
    const rows = [
      ['Category', 'Item', 'Cloud', 'Region', 'Basis', 'HoursPerMonth', 'Units', 'MonthlyUsd', 'Notes'],
    ];
    for (const m of cmp.models) {
      rows.push([
        'Compute-5Model',
        m.label,
        cmp.cloud,
        cmp.region,
        cmp.computeBasis,
        String(cmp.annualizedHoursPerMonth),
        String(cmp.sessionHostCount),
        String(m.monthly730Usd),
        `ExpectedHrs=${cmp.expectedMonthlyActiveHoursPerHost}; Ceiling744=${m.ceiling744Usd}; BreakEvenPct=${m.breakEvenUtilizationPct}`,
      ]);
    }
    if (config && config.diskSku) {
      rows.push(['OSDisk', config.diskSku, cmp.cloud, cmp.region, 'managed-disk', '730', String(cmp.sessionHostCount), 'lookup', config.diskSku === 'Standard_LRS' ? 'Retires 2028-09-08; auto-converts to Standard SSD (higher recurring spend)' : 'Current supported OS disk tier']);
    }
    return rows.map((r) => r.map((c) => neutralizeCsvCell(c)).join(',')).join('\n') + '\n';
  }

  function buildCostComparisonJson(config, retailSnapshot) {
    const cmp = buildCostComparison(config, retailSnapshot);
    const callouts = buildExpensiveComponentCallouts(config, retailSnapshot);
    return `${jcsStringify({ ...cmp, expensiveComponentCallouts: callouts })}\n`;
  }

  function buildExecutiveSummaryMarkdown(config, retailSnapshot, estimate) {
    const cfg = config || {};
    const cmp = buildCostComparison(cfg, retailSnapshot);
    const callouts = buildExpensiveComponentCallouts(cfg, retailSnapshot);
    const lines = [
      '# Executive Summary - AVD Deployment Estimate',
      '',
      '> Generated locally by avd-ops `/deploy/`. Zero credentials; personal/community research output, verify rates before purchase.',
      '',
      '## Architecture Summary',
      '',
      `- **Path:** \`${stripControls(cfg.path || 'standard', 32)}\``,
      `- **Cloud / Region:** \`${stripControls(cmp.cloud, 16)}\` / \`${stripControls(cmp.region, 32)}\``,
      `- **Topology:** \`${stripControls(cfg.subscriptionTopology || 'single-sub', 32)}\``,
      `- **Session Hosts:** ${cmp.sessionHostCount} x \`${stripControls(cmp.virtualMachineSize, 40)}\``,
      `- **Compute Basis:** \`non-windows-ahub\` (Windows / M365 license eligibility is separate)`,
      `- **OS Disk SKU:** \`${stripControls(cfg.diskSku || 'Premium_LRS', 32)}\``,
      '',
      '## 5-Model Compute Comparison (Non-Windows / AHUB)',
      '',
      `- **Spend-ceiling gate (24x7 worst case):** \`744\` hrs/mo`,
      `- **Annualized comparison basis:** \`730\` hrs/mo (\`8760 / 12\`)`,
      `- **Expected active hours/host/month:** \`${cmp.expectedMonthlyActiveHoursPerHost}\` hrs/mo`,
      '',
      '| Model | Hourly / Host (USD) | Monthly @ 730 hrs | Monthly @ Expected Hrs | Annual (USD) | Ceiling @ 744 hrs | Break-even Util % |',
      '|---|---:|---:|---:|---:|---:|---:|',
    ];
    for (const m of cmp.models) {
      lines.push(`| ${stripControls(m.label, 48)} | ${m.hourlyPerHostUsd} | ${m.monthly730Usd} | ${m.monthlyExpectedHoursUsd} | ${m.annualUsd} | ${m.ceiling744Usd} | ${m.breakEvenUtilizationPct} |`);
    }
    if (estimate && Array.isArray(estimate.unresolvedUnknowns) && estimate.unresolvedUnknowns.length > 0) {
      lines.push('', '## Unknown Mandatory Ceilings (Fail-Closed)', '');
      for (const u of estimate.unresolvedUnknowns) {
        lines.push(`- \`${stripControls(u, 64)}\``);
      }
    }
    if (callouts.length > 0) {
      lines.push('', '## Expensive-Component Callouts', '');
      for (const c of callouts) {
        lines.push(`- **${stripControls(c.component, 80)}:** \`${stripControls(c.currentSetting, 64)}\` -> \`${stripControls(c.recommendedAlternative, 64)}\` (net delta: \`${c.estimatedNetMonthlySavingsUsd}\`). ${stripControls(c.note, 220)}`);
      }
    }
    lines.push(
      '',
      '## Key Risks',
      '',
      '- Stand-alone Azure Retail Prices exclude Windows/M365 license entitlement and EA/MCA discounts.',
      '- Committed SP/RI terms assume steady utilization above break-even %; verify pooled schedules before committing.',
    );
    if (cfg.diskSku === 'Standard_LRS') {
      lines.push('- Standard HDD OS disks (`Standard_LRS`) retire September 8, 2028 and auto-convert to Standard SSD, increasing recurring monthly OS disk spend.');
    }
    return `${lines.join('\n')}\n`;
  }

  function buildDeployWorkflowYaml(config) {
    const cfg = config || {};
    const refSha = checkStrictSha40(cfg.federalAvdRef || PINNED_SHA);
    return `# Generated by avd-ops Wave 1 (ADR 0072). PRIVATE REPOSITORY ONLY.
# Never commit deploy-config.json, C37 bindings, networking.parameters.json, or DEPLOYMENT-GUIDE.md to a public repo.
name: Deploy FederalAVD (Two-Job OIDC)

on:
  workflow_dispatch:
    inputs:
      go_batch_ref:
        description: "Exact owner spend approval (e.g. go batch lab-01 $120.00)"
        required: true
        type: string
      teardown_deadline_utc:
        description: "UTC teardown deadline ISO-8601 timestamp"
        required: true
        type: string
      confirm_hsm_soft_delete_billing:
        description: "Acknowledge Managed HSM soft-delete retention billing when active"
        required: false
        default: false
        type: boolean
      avd_toolkit_ref:
        description: "Pinned avd-ops/avd-toolkit 40-char commit SHA or deploy/vX.Y.Z release tag"
        required: true
        type: string

permissions: {}

concurrency:
  group: federalavd-deploy-\${{ github.ref }}
  cancel-in-progress: false

jobs:
  plan:
    name: Plan (Read-Only SP + What-If)
    runs-on: ubuntu-latest
    environment: avd-plan
    permissions:
      id-token: write
      contents: read
    outputs:
      toolkit_sha: \${{ steps.pin-toolkit.outputs.sha }}
    steps:
      - name: Checkout deployment repo
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false

      - name: Checkout pinned Azure/FederalAVD
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          repository: Azure/FederalAVD
          ref: ${refSha}
          path: vendor/FederalAVD
          persist-credentials: false

      - name: Verify Azure/FederalAVD origin and cleanliness (ADR 0064 S3)
        shell: bash
        env:
          EXPECTED_SHA: ${refSha}
        run: |
          set -euo pipefail
          cd vendor/FederalAVD
          ACTUAL_SHA="$(git rev-parse HEAD)"
          test "$ACTUAL_SHA" = "$EXPECTED_SHA"
          test -z "$(git status --porcelain)"

      - name: Checkout avd-ops/avd-toolkit
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          repository: avd-ops/avd-toolkit
          ref: \${{ inputs.avd_toolkit_ref }}
          path: avd-toolkit
          persist-credentials: false

      - name: Verify and pin avd-ops/avd-toolkit commit
        id: pin-toolkit
        shell: bash
        env:
          INPUT_TOOLKIT_REF: \${{ inputs.avd_toolkit_ref }}
        run: |
          set -euo pipefail
          [[ "$INPUT_TOOLKIT_REF" =~ ^([0-9a-f]{40}|deploy/v[0-9]+\\.[0-9]+\\.[0-9]+)$ ]]
          ACTUAL_SHA="$(git -C avd-toolkit rev-parse HEAD)"
          [[ "$ACTUAL_SHA" =~ ^[0-9a-f]{40}$ ]]
          test -z "$(git -C avd-toolkit status --porcelain)"
          echo "sha=$ACTUAL_SHA" >> "$GITHUB_OUTPUT"
          echo "Pinned avd-ops/avd-toolkit commit: \`$ACTUAL_SHA\` (input: \`$INPUT_TOOLKIT_REF\`)" >> "$GITHUB_STEP_SUMMARY"

      - name: Azure OIDC login (avd-plan read-only SP)
        uses: azure/login@7184910d9eb2b1c5e48f7073824a90609bb9b6d6 # v2.3.1
        with:
          client-id: \${{ secrets.AVD_PLAN_CLIENT_ID }}
          tenant-id: \${{ secrets.AVD_TENANT_ID }}
          subscription-id: \${{ secrets.AVD_TARGET_SUBSCRIPTION_ID }}
          enable-AzPSSession: true

      - name: Run offline estimate + what-if and hash inert parameters
        shell: pwsh
        env:
          TEARDOWN_DEADLINE_UTC: \${{ inputs.teardown_deadline_utc }}
        run: |
          $ErrorActionPreference = 'Stop'
          ./avd-toolkit/deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1 -ConfigFile ./deploy-config.json -EstimateOnly -OutputPath ./plan-out
          Get-FileHash -Algorithm SHA256 ./plan-out/*.json | Format-Table -AutoSize | Out-String | Add-Content -Path $env:GITHUB_STEP_SUMMARY

      - name: Upload SHA-256-verified plan artifact
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: federalavd-plan-artifact
          path: plan-out/
          retention-days: 7

  deploy:
    name: Deploy (Environment Approval Gate)
    needs: plan
    runs-on: ubuntu-latest
    environment: avd-deploy-approval
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Checkout deployment repo
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false

      - name: Checkout avd-ops/avd-toolkit
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          repository: avd-ops/avd-toolkit
          ref: \${{ needs.plan.outputs.toolkit_sha }}
          path: avd-toolkit
          persist-credentials: false

      - name: Verify pinned avd-ops/avd-toolkit commit
        shell: bash
        env:
          EXPECTED_TOOLKIT_SHA: \${{ needs.plan.outputs.toolkit_sha }}
        run: |
          set -euo pipefail
          test "$(git -C avd-toolkit rev-parse HEAD)" = "$EXPECTED_TOOLKIT_SHA"
          test -z "$(git -C avd-toolkit status --porcelain)"

      - name: Download plan artifact
        uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: federalavd-plan-artifact
          path: plan-out/

      - name: Azure OIDC login (avd-deploy-approval SP)
        uses: azure/login@7184910d9eb2b1c5e48f7073824a90609bb9b6d6 # v2.3.1
        with:
          client-id: \${{ secrets.AVD_DEPLOY_CLIENT_ID }}
          tenant-id: \${{ secrets.AVD_TENANT_ID }}
          subscription-id: \${{ secrets.AVD_TARGET_SUBSCRIPTION_ID }}
          enable-AzPSSession: true

      - name: Execute unattended deploy harness with spend gate parity
        shell: pwsh
        env:
          GO_BATCH_REF: \${{ inputs.go_batch_ref }}
          TEARDOWN_DEADLINE_UTC: \${{ inputs.teardown_deadline_utc }}
          CONFIRM_HSM: \${{ inputs.confirm_hsm_soft_delete_billing }}
        run: |
          $ErrorActionPreference = 'Stop'
          $est = Get-Content -Raw ./plan-out/written-cost-estimate.json | ConvertFrom-Json
          $splat = @{
            ConfigFile            = './deploy-config.json'
            Unattended            = $true
            ApproveEstimate       = [double]$est.totalCeilingUsd
            ApproveEstimateDigest = [string]$est.estimateDigest
            GoBatchRef            = $env:GO_BATCH_REF
            OutputPath            = './deploy-out'
          }
          if ($env:CONFIRM_HSM -eq 'true') { $splat.ConfirmManagedHsmSoftDeleteBilling = $true }
          ./avd-toolkit/deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1 @splat
`;
  }

  function buildOidcBootstrapChecklist() {
    return `# OIDC Bootstrap Checklist (GitHub Actions Two-Job Deploy)

> **PRIVATE REPOSITORY MANDATE:** Store this workflow and any \`deploy-config.json\`, C37 binding, \`networking.parameters.json\`, or \`DEPLOYMENT-GUIDE.md\` strictly in a **private repository** with \`.gitignore\` and secret/push protection enabled. **NEVER** commit those files to a public repository.

## 1. Create two separate Entra ID app registrations (no shared SP)

- **Plan identity (\`avd-plan\`):**
  - Federated credential subject: \`repo:<org>/<repo>:environment:avd-plan\`
  - RBAC: \`Reader\` + \`Microsoft.Resources/deployments/whatIf/action\` only.
- **Deploy identity (\`avd-deploy-approval\`):**
  - Federated credential subject: \`repo:<org>/<repo>:environment:avd-deploy-approval\`
  - RBAC: Least-privilege deployment scope with **Azure RBAC ABAC conditions** constraining \`Microsoft.Authorization/roleAssignments/write\` to approved role definition IDs and scopes.

## 2. Key Vault RBAC & secret hygiene (ADR 0064 S4)

- Keep committed \`.parameters.json\` files strictly inert (**zero \`reference.keyVault\` entries**).
- Grant \`Key Vault Secrets User\` to the deploy identity for runtime retrieval (never print or write secrets to disk).

## 3. GitHub Environment protections

- Configure \`avd-plan\` and \`avd-deploy-approval\` restricted strictly to the **default branch**.
- Note: Required reviewers on private repositories depend on GitHub plan tier; verify your org plan supports Environment required reviewers before relying on UI approvals.
- Configure repository secrets without committing IDs: \`AVD_TENANT_ID\`, \`AVD_TARGET_SUBSCRIPTION_ID\`, \`AVD_PLAN_CLIENT_ID\`, \`AVD_DEPLOY_CLIENT_ID\`.
`;
  }

  function buildDeploymentGuideMarkdown(config, retailSnapshot) {
    const cfg = config || {};
    const topo = cfg.subscriptionTopology || 'single-sub';
    const lines = [
      '# AVD Deployment Guide',
      '',
      '> **PRIVATE REPOSITORY MANDATE:** Never commit `deploy-config.json`, C37 bindings, `networking.parameters.json`, or this `DEPLOYMENT-GUIDE.md` to a public repository. Keep local copies inside a private repo with `.gitignore` and push protection enabled.',
      '',
      '## 1. Subscription Topology & Least-Privilege RBAC (C2)',
      '',
      `- **Selected topology:** \`${stripControls(topo, 32)}\``,
      '- **Landing-Zone subscription:** Deployment write scope with Azure RBAC **ABAC conditions** constraining `Microsoft.Authorization/roleAssignments/write`.',
      '- **Connectivity / Management subscriptions (ALZ 3-sub):** `Reader` plus a **zone-scoped custom role** granting only `Microsoft.Network/privateDnsZones/virtualNetworkLinks/read` and `/write` (and `Microsoft.Network/virtualNetworks/subnets/join/action` only where required) — **never** broad `Private DNS Zone Contributor`.',
      '',
      '## 2. Inspectable CIDR Allocation Table (A4)',
      '',
    ];
    if (cfg.vnetAddressPrefix && isValidRfc1918Cidr(cfg.vnetAddressPrefix)) {
      const plan = deriveGreenfieldSubnets(cfg);
      lines.push(
        `VNet: \`${plan.vnetAddressPrefix}\` (\`FederalAVD\` \`networking.bicep\` accepts **only** \`hosts\`, \`privateEndpoints\`, and \`functionApp\` purposes).`,
        '',
        '| Subnet | CIDR | Purpose | Managed By | Notes |',
        '|---|---|---|---|---|',
      );
      for (const s of plan.allSubnets) {
        lines.push(`| \`${s.name}\` | \`${s.addressPrefix}\` | \`${s.purpose}\` | \`${s.managedBy}\` | ${s.note} |`);
      }
    } else if (cfg.existingSubnetPrefix && isValidRfc1918Cidr(cfg.existingSubnetPrefix)) {
      const helperCount = (cfg.path === 'automated' || cfg.enableHelperVm) ? 1 : 0;
      const cap = checkBrownfieldCapacity(cfg.existingSubnetPrefix, cfg.sessionHostCount || 2, helperCount, 0);
      lines.push(
        `- **Brownfield subnet:** \`${cap.subnetPrefix}\` — available IPs (offline \`usedIps=0\`): \`${cap.availableIps}\`, required: \`${cap.requiredIps}\`, sufficient: \`${cap.sufficient}\`.`,
        `- ${cap.note}`,
      );
    } else {
      lines.push('No `vnetAddressPrefix` or `existingSubnetPrefix` specified in `deploy-config`.');
    }

    const callouts = buildExpensiveComponentCallouts(cfg, retailSnapshot);
    if (callouts.length > 0) {
      lines.push('', '## 3. Expensive-Component Callouts (A5)', '');
      for (const c of callouts) {
        lines.push(`- **${stripControls(c.component, 80)}:** \`${stripControls(c.currentSetting, 64)}\` -> \`${stripControls(c.recommendedAlternative, 64)}\` (${stripControls(c.note, 220)})`);
      }
    }

    lines.push(
      '',
      '## 4. PoC -> Pilot -> Production Delta Table',
      '',
      '| Control / Setting | PoC | Pilot | Production | Config Key / Value |',
      '|---|---|---|---|---|',
      '| Subscription blast-radius isolation | Single sub | Single or ALZ 3-sub | ALZ 3-sub split | `subscriptionTopology: "alz-three-sub"` |',
      '| Egress inspection | NAT Gateway | NAT or hub Firewall | Hub Firewall / NVA | `defaultRouting: "nva"` |',
      '| Disk encryption key mgmt | PlatformManaged | PlatformManaged / CustomerManaged / HSM | CustomerManaged / CustomerManagedHSM | `keyManagementDisks: "CustomerManaged"` (Automated lab) / `"CustomerManagedHSM"` (prod) |',
      '| OS disk tier | StandardSSD_LRS | StandardSSD_LRS | Premium_LRS (avoid Standard_LRS) | `diskSku: "Premium_LRS"` |',
      '| Key Vault purge protection | False (lab only) | True | True | `keyVaultEnablePurgeProtection: true` |',
      '| DDoS Network Protection | Off | Optional | Evaluate by risk | `deployDDoSNetworkProtection: true` |',
      '| Bastion host access | Off | Hub policy | Hub policy | `usageAssumptions.bastionCount: 0` |',
      '| Monitoring / Log Analytics | Optional | Enabled | Enabled + retention | `enableMonitoring: true` |',
      '',
      '## 5. Teardown & Lifecycle Reminder',
      '',
      '- Always run **Step 7 teardown** (`Invoke-FederalAvdDeploy.ps1 -Teardown`) before `teardownDeadlineUtc` so no meter stays running.',
      '- Wave 2 adds checkpoint-scoped `-Pause` / `-Resume` lifecycle controls for temporary lab hibernation.',
    );
    return `${lines.join('\n')}\n`;
  }

  // ---------------------------------------------------------------------------
  // Wave 2 (ADR 0074): Pre-parse WebCrypto raw-LF verification, freshness clock,
  // canonical.py parity (roundHalfAway, NFC+JCS, planFingerprint), and untrusted
  // avd-workload-plan/v1 import/export guards.
  // ---------------------------------------------------------------------------
  class CatalogIntegrityError extends Error {
    constructor(message) {
      super(message);
      this.name = 'CatalogIntegrityError';
    }
  }

  class StaleCatalogError extends Error {
    constructor(message) {
      super(message);
      this.name = 'StaleCatalogError';
    }
  }

  class BoundedJsonError extends Error {
    constructor(message) {
      super(message);
      this.name = 'BoundedJsonError';
    }
  }

  class OverrideEgressError extends Error {
    constructor(message) {
      super(message);
      this.name = 'OverrideEgressError';
    }
  }

  class WorkloadPlanError extends Error {
    constructor(message) {
      super(message);
      this.name = 'WorkloadPlanError';
    }
  }

  const JCS_MAX_SAFE_INT = 9007199254740991;
  const EXACT_DOLLAR_KEYS = Object.freeze([
    'currentMonthlyTco',
    'rightsizedMonthlyTco',
    'monthlySavingsUsd',
    'costBreakdown',
    'costModels',
    'estateSummary',
    'breakEvenUsdPerUserMonth',
    'pricedCompleteTotalUsd',
    'partialSubtotalUsd',
    'forStandingLandingZoneMonthlyUsd',
    'dualRunPeakMonthUsd',
    'recurringMonthlyTco',
    'monthlyUsd',
    'annualUsd',
    'costPerGoodUserHour',
    'costPerModeledUserHour',
    'deltaMonthlyUsd',
    'breakEvenPerUnitUsd',
    'monthlyCostUsd',
    'floorDeltaUsd',
    'effectiveHourlyUsd',
    'commitmentHourlyUsd',
    'partialMinActiveCommitmentMonthlyUsd',
    'breakEvenUtilizationPct',
    'forStandingAllocatedInfo',
  ]);
  const EXACT_DOLLAR_KEY_SET = new Set(EXACT_DOLLAR_KEYS);
  const WP_DOLLAR_PROSE_RE = /\$\s*\d/;
  const WP_DOLLAR_AMOUNT_RE = /[+-]?\$\s*\d[\d,]*(?:\.\d+)?/g;
  const WP_EXACT_DOLLAR_JSON_RE = new RegExp(`"(?:${EXACT_DOLLAR_KEYS.join('|')})"\\s*:\\s*(?:\\{|\\[|-?\\d)`);
  const WP_USGOV_REGION_RE = /^(?:usgov|usdod)/i;
  const WP_IAAS_TARGETS = new Set(['avd-pooled', 'avd-personal', 'avd-remoteapp']);
  const WP_EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/;
  const WP_IPV4_RE = /\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b/;
  const WP_SHA256_PLAIN_RE = /^(?:sha256:)?([0-9a-f]{64})$/i;
  const WP_UTC_TS_RE = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,7})?Z$/;
  const WP_REGION_RE = /^[A-Za-z0-9]{2,40}$/;
  const WP_COHORT_ID_RE = /^[A-Za-z0-9]{4,12}$/;
  const WP_ELIM_TARGET_RE = /^(avd-pooled|avd-personal|avd-remoteapp|win365-enterprise|win365-flex-dedicated|win365-flex-shared|win365-reserve|azure-local|avd-hybrid|retain-physical-pc|dev-box|avd-classic)(?::Standard_[A-Za-z0-9_]+)?$/;
  const WP_LEARN_URL_RE = /^https:\/\/learn\.microsoft\.com\//;
  const WP_EXE_URL_RE = /\.exe(?:$|[?#])/;
  const WP_FORBIDDEN_FOR_PRE = new Set(['managedHsm:', 'anf:', 'ddos:', 'bastion:', 'logAnalytics:']);

  const WP_TARGET_IDS = new Set([
    'avd-pooled', 'avd-personal', 'avd-remoteapp',
    'win365-enterprise', 'win365-flex-dedicated', 'win365-flex-shared', 'win365-reserve',
    'azure-local', 'avd-hybrid', 'retain-physical-pc',
  ]);
  const WP_PERSONA_IDS = new Set([
    'task-worker', 'knowledge-worker', 'heavy', 'developer', 'graphics-power',
    'contact-center', 'external-contractor', 'external-customer', 'legacy-app',
    'app-near-data', 'regulated-data', 'temporary-workforce',
  ]);
  const WP_OPS_TIERS = new Set(['saas-managed', 'azure-iaas-managed', 'customer-hci-hybrid', 'local-pc']);
  const WP_CAPACITY_STATUSES = new Set(['available', 'constrained', 'quota-exceeded', 'unknown']);
  const WP_FOR_PRESETS = new Set([
    'none', 'nz_clean', 'nz_clean_with_jit_dr',
    'ent_std_q3_floor', 'ent_std_q4_e5', 'ent_full_q4_e5_anf', 'nz_leaked',
  ]);
  const WP_CLOUD_ENVS = new Set(['commercial', 'gcc', 'gcch', 'dod', 'ussec', 'usnat']);

  const SHA256_K = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ]);

  function assertNoLoneSurrogates(s) {
    for (let i = 0; i < s.length; i++) {
      const code = s.charCodeAt(i);
      if (code >= 0xd800 && code <= 0xdbff) {
        const next = i + 1 < s.length ? s.charCodeAt(i + 1) : 0;
        if (next >= 0xdc00 && next <= 0xdfff) {
          i += 1;
        } else {
          throw new RangeError(`Lone UTF-16 high surrogate U+${code.toString(16).toUpperCase()} rejected`);
        }
      } else if (code >= 0xdc00 && code <= 0xdfff) {
        throw new RangeError(`Lone UTF-16 low surrogate U+${code.toString(16).toUpperCase()} rejected`);
      }
    }
  }

  function utf8EncodeStrict(str) {
    const s = String(str);
    assertNoLoneSurrogates(s);
    if (typeof TextEncoder !== 'undefined') {
      return new TextEncoder().encode(s);
    }
    const out = [];
    for (let i = 0; i < s.length; i++) {
      let cp = s.charCodeAt(i);
      if (cp >= 0xd800 && cp <= 0xdbff) {
        const lo = s.charCodeAt(++i);
        cp = 0x10000 + ((cp - 0xd800) << 10) + (lo - 0xdc00);
      }
      if (cp < 0x80) {
        out.push(cp);
      } else if (cp < 0x800) {
        out.push(0xc0 | (cp >> 6), 0x80 | (cp & 0x3f));
      } else if (cp < 0x10000) {
        out.push(0xe0 | (cp >> 12), 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f));
      } else {
        out.push(0xf0 | (cp >> 18), 0x80 | ((cp >> 12) & 0x3f), 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f));
      }
    }
    return new Uint8Array(out);
  }

  function utf8DecodeStrict(bytes) {
    if (typeof TextDecoder !== 'undefined') {
      try {
        return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
      } catch (err) {
        throw new CatalogIntegrityError(`Invalid UTF-8 bytes: ${err.message}`);
      }
    }
    let out = '';
    let i = 0;
    while (i < bytes.length) {
      const b0 = bytes[i++];
      if (b0 < 0x80) {
        out += String.fromCharCode(b0);
      } else if ((b0 & 0xe0) === 0xc0) {
        if (i >= bytes.length) throw new CatalogIntegrityError('Truncated UTF-8 sequence');
        const b1 = bytes[i++];
        if ((b1 & 0xc0) !== 0x80) throw new CatalogIntegrityError('Invalid UTF-8 continuation byte');
        const cp = ((b0 & 0x1f) << 6) | (b1 & 0x3f);
        if (cp < 0x80) throw new CatalogIntegrityError('Overlong UTF-8 encoding');
        out += String.fromCharCode(cp);
      } else if ((b0 & 0xf0) === 0xe0) {
        if (i + 1 >= bytes.length) throw new CatalogIntegrityError('Truncated UTF-8 sequence');
        const b1 = bytes[i++];
        const b2 = bytes[i++];
        if ((b1 & 0xc0) !== 0x80 || (b2 & 0xc0) !== 0x80) throw new CatalogIntegrityError('Invalid UTF-8 continuation byte');
        const cp = ((b0 & 0x0f) << 12) | ((b1 & 0x3f) << 6) | (b2 & 0x3f);
        if (cp < 0x800 || (cp >= 0xd800 && cp <= 0xdfff)) throw new CatalogIntegrityError('Invalid UTF-8 code point');
        out += String.fromCharCode(cp);
      } else if ((b0 & 0xf8) === 0xf0) {
        if (i + 2 >= bytes.length) throw new CatalogIntegrityError('Truncated UTF-8 sequence');
        const b1 = bytes[i++];
        const b2 = bytes[i++];
        const b3 = bytes[i++];
        if ((b1 & 0xc0) !== 0x80 || (b2 & 0xc0) !== 0x80 || (b3 & 0xc0) !== 0x80) throw new CatalogIntegrityError('Invalid UTF-8 continuation byte');
        const cp = ((b0 & 0x07) << 18) | ((b1 & 0x3f) << 12) | ((b2 & 0x3f) << 6) | (b3 & 0x3f);
        if (cp < 0x10000 || cp > 0x10ffff) throw new CatalogIntegrityError('Invalid UTF-8 supplementary code point');
        const u = cp - 0x10000;
        out += String.fromCharCode(0xd800 + (u >> 10), 0xdc00 + (u & 0x3ff));
      } else {
        throw new CatalogIntegrityError('Invalid UTF-8 leading byte');
      }
    }
    return out;
  }

  function sha256HexSync(bytes) {
    const u8 = bytes instanceof Uint8Array ? bytes : utf8EncodeStrict(bytes);
    const bitLen = u8.length * 8;
    const padLen = ((u8.length + 9 + 63) >> 6) << 6;
    const padded = new Uint8Array(padLen);
    padded.set(u8);
    padded[u8.length] = 0x80;
    const dv = new DataView(padded.buffer);
    dv.setUint32(padLen - 8, Math.floor(bitLen / 0x100000000), false);
    dv.setUint32(padLen - 4, bitLen >>> 0, false);

    let h0 = 0x6a09e667;
    let h1 = 0xbb67ae85;
    let h2 = 0x3c6ef372;
    let h3 = 0xa54ff53a;
    let h4 = 0x510e527f;
    let h5 = 0x9b05688c;
    let h6 = 0x1f83d9ab;
    let h7 = 0x5be0cd19;

    const w = new Uint32Array(64);
    const rotr = (x, n) => (x >>> n) | (x << (32 - n));

    for (let off = 0; off < padLen; off += 64) {
      for (let i = 0; i < 16; i++) {
        w[i] = dv.getUint32(off + i * 4, false);
      }
      for (let i = 16; i < 64; i++) {
        const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
        const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      let a = h0;
      let b = h1;
      let c = h2;
      let d = h3;
      let e = h4;
      let f = h5;
      let g = h6;
      let h = h7;
      for (let i = 0; i < 64; i++) {
        const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const ch = (e & f) ^ (~e & g);
        const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
        const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const maj = (a & b) ^ (a & c) ^ (b & c);
        const temp2 = (S0 + maj) >>> 0;
        h = g;
        g = f;
        f = e;
        e = (d + temp1) >>> 0;
        d = c;
        c = b;
        b = a;
        a = (temp1 + temp2) >>> 0;
      }
      h0 = (h0 + a) >>> 0;
      h1 = (h1 + b) >>> 0;
      h2 = (h2 + c) >>> 0;
      h3 = (h3 + d) >>> 0;
      h4 = (h4 + e) >>> 0;
      h5 = (h5 + f) >>> 0;
      h6 = (h6 + g) >>> 0;
      h7 = (h7 + h) >>> 0;
    }

    const words = [h0, h1, h2, h3, h4, h5, h6, h7];
    let hex = '';
    for (let i = 0; i < words.length; i++) {
      hex += words[i].toString(16).padStart(8, '0');
    }
    return hex;
  }

  async function sha256HexAsync(bytes) {
    const u8 = bytes instanceof Uint8Array ? bytes : utf8EncodeStrict(bytes);
    if (typeof globalThis !== 'undefined' && globalThis.crypto && globalThis.crypto.subtle && typeof globalThis.crypto.subtle.digest === 'function') {
      const digest = await globalThis.crypto.subtle.digest('SHA-256', u8);
      const arr = new Uint8Array(digest);
      let hex = '';
      for (let i = 0; i < arr.length; i++) hex += arr[i].toString(16).padStart(2, '0');
      return hex;
    }
    return sha256HexSync(u8);
  }

  function constantTimeHexEqual(a, b) {
    if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
    let diff = 0;
    for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
    return diff === 0;
  }

  function toRawJsonBytes(rawJsonOrBytes, rejectBom) {
    if (rawJsonOrBytes instanceof Uint8Array) {
      if (rejectBom && rawJsonOrBytes.length >= 3 && rawJsonOrBytes[0] === 0xef && rawJsonOrBytes[1] === 0xbb && rawJsonOrBytes[2] === 0xbf) {
        throw new CatalogIntegrityError('UTF-8 BOM rejected before SHA-256 verification.');
      }
      return rawJsonOrBytes;
    }
    if (rawJsonOrBytes instanceof ArrayBuffer) {
      const u8 = new Uint8Array(rawJsonOrBytes);
      if (rejectBom && u8.length >= 3 && u8[0] === 0xef && u8[1] === 0xbb && u8[2] === 0xbf) {
        throw new CatalogIntegrityError('UTF-8 BOM rejected before SHA-256 verification.');
      }
      return u8;
    }
    if (typeof rawJsonOrBytes === 'string') {
      if (rejectBom && rawJsonOrBytes.charCodeAt(0) === 0xfeff) {
        throw new CatalogIntegrityError('UTF-8 BOM rejected before SHA-256 verification.');
      }
      return utf8EncodeStrict(rawJsonOrBytes);
    }
    throw new CatalogIntegrityError('Expected raw JSON string, Uint8Array, or ArrayBuffer.');
  }

  function preVerifyRawBytes(rawJsonOrBytes, expectedSha256, opts) {
    const o = opts || {};
    const m = typeof expectedSha256 === 'string' ? WP_SHA256_PLAIN_RE.exec(expectedSha256.trim()) : null;
    if (!m) {
      throw new CatalogIntegrityError('Missing or invalid expected SHA-256 digest.');
    }
    const expectedHex = m[1].toLowerCase();
    const rejectBom = o.rejectBom !== false;
    const strictLf = o.strictLf !== false;
    const maxBytes = typeof o.maxBytes === 'number' ? o.maxBytes : 8 * 1024 * 1024;
    const bytes = toRawJsonBytes(rawJsonOrBytes, rejectBom);
    if (bytes.length > maxBytes) {
      throw new CatalogIntegrityError(`Payload size ${bytes.length} exceeds maxBytes=${maxBytes}.`);
    }
    if (o.expectedBytes !== undefined && bytes.length !== o.expectedBytes) {
      throw new CatalogIntegrityError(`Payload byte length mismatch: actual=${bytes.length} expected=${o.expectedBytes}.`);
    }
    if (strictLf) {
      for (let i = 0; i < bytes.length; i++) {
        if (bytes[i] === 0x0d) {
          throw new CatalogIntegrityError('Catalog payload contains CR bytes; strict LF required.');
        }
      }
    }
    return { bytes, expectedHex, maxBytes, maxDepth: typeof o.maxDepth === 'number' ? o.maxDepth : 16 };
  }

  async function verifyRawLfJson(rawJsonOrBytes, expectedSha256, opts) {
    const { bytes, expectedHex, maxBytes, maxDepth } = preVerifyRawBytes(rawJsonOrBytes, expectedSha256, opts);
    const actualHex = await sha256HexAsync(bytes);
    if (!constantTimeHexEqual(actualHex, expectedHex)) {
      throw new CatalogIntegrityError(`SHA-256 mismatch before JSON.parse: actual=sha256:${actualHex} expected=sha256:${expectedHex}.`);
    }
    const text = utf8DecodeStrict(bytes);
    const parsed = parseJsonSafe(text, { maxBytes, maxDepth, rejectBom: true });
    if (parsed && typeof parsed === 'object') {
      Object.defineProperty(parsed, '_verifiedSha256', { value: `sha256:${actualHex}`, enumerable: false });
      Object.defineProperty(parsed, '_verifiedBytes', { value: bytes.length, enumerable: false });
    }
    return parsed;
  }

  function checkCatalogFreshness(pricedAtUtc, warnDays, nowUtc) {
    const effWarnDays = (warnDays === undefined || warnDays === null) ? SAFE_LIMITS.snapshotWarnDays : warnDays;
    if (typeof effWarnDays === 'boolean' || typeof effWarnDays !== 'number' || !Number.isInteger(effWarnDays) || effWarnDays < 0) {
      throw new StaleCatalogError(`Invalid snapshotWarnDays: ${String(warnDays)}`);
    }
    if (typeof pricedAtUtc !== 'string' || !WP_UTC_TS_RE.test(pricedAtUtc)) {
      throw new StaleCatalogError(`Invalid catalog pricedAtUtc timestamp: ${String(pricedAtUtc)}`);
    }
    const pricedMs = Date.parse(pricedAtUtc);
    if (Number.isNaN(pricedMs)) {
      throw new StaleCatalogError(`Unparseable catalog pricedAtUtc timestamp: ${pricedAtUtc}`);
    }
    let nowMs;
    if (nowUtc === undefined || nowUtc === null) {
      nowMs = Date.now();
    } else if (nowUtc instanceof Date) {
      nowMs = nowUtc.getTime();
    } else if (typeof nowUtc === 'string') {
      nowMs = Date.parse(nowUtc);
    } else {
      throw new StaleCatalogError('Invalid nowUtc reference timestamp.');
    }
    if (!Number.isFinite(nowMs)) {
      throw new StaleCatalogError(`Invalid nowUtc timestamp: ${String(nowUtc)}`);
    }
    const ageDays = (nowMs - pricedMs) / 86400000;
    if (ageDays < 0) {
      throw new StaleCatalogError(`Catalog timestamp is in the future (clock skew: ageDays=${ageDays.toFixed(4)}).`);
    }
    const stalePriceSnapshot = ageDays > effWarnDays;
    return {
      pricedAtUtc,
      warnDays: effWarnDays,
      ageDays,
      stalePriceSnapshot,
      pricingStatus: stalePriceSnapshot ? 'unknown' : 'priced',
      warnings: stalePriceSnapshot ? ['stale_price_snapshot'] : [],
    };
  }

  async function verifyRetailPricesSlice(slicesObj, pinObj, opts) {
    if (!pinObj || typeof pinObj.RETAIL_PRICES_SHA256 !== 'string') {
      throw new CatalogIntegrityError('Missing catalog-pin.js RETAIL_PRICES_SHA256.');
    }
    if (!slicesObj || typeof slicesObj.retailPrices !== 'string') {
      throw new CatalogIntegrityError('Missing catalog-slices/retail-prices.js raw LF payload.');
    }
    const parsed = await verifyRawLfJson(slicesObj.retailPrices, pinObj.RETAIL_PRICES_SHA256, {
      expectedBytes: pinObj.RETAIL_PRICES_BYTES,
      strictLf: true,
      rejectBom: true,
      maxDepth: 8,
    });
    const freshness = checkCatalogFreshness(parsed.pricedAtUtc, parsed.snapshotWarnDays, opts && opts.now);
    Object.defineProperty(parsed, '_freshness', { value: freshness, enumerable: false });
    if (typeof pinObj.CATALOG_SHA256 === 'string' && SHA256_PREFIXED_RE.test(pinObj.CATALOG_SHA256)) {
      Object.defineProperty(parsed, '_catalogSha256', { value: pinObj.CATALOG_SHA256.toLowerCase(), enumerable: false });
    }
    return parsed;
  }

  async function verifyCatalogRegionSlice(regionKey, slicesObj, pinObj, opts) {
    if (!pinObj || !pinObj.SLICE_SHAS || !pinObj.SLICE_SHAS[regionKey]) {
      throw new CatalogIntegrityError(`Missing pin entry for region slice "${regionKey}".`);
    }
    if (!slicesObj || !slicesObj.regions || typeof slicesObj.regions[regionKey] !== 'string') {
      throw new CatalogIntegrityError(`Missing raw LF slice payload for "${regionKey}".`);
    }
    const pinEntry = pinObj.SLICE_SHAS[regionKey];
    const parsed = await verifyRawLfJson(slicesObj.regions[regionKey], pinEntry.rawLfSha256, {
      expectedBytes: pinEntry.bytes,
      strictLf: true,
      rejectBom: true,
      maxDepth: 10,
    });
    if (parsed.regionKey !== regionKey) {
      throw new CatalogIntegrityError(`Slice regionKey mismatch: expected "${regionKey}", got "${String(parsed.regionKey)}".`);
    }
    const freshness = checkCatalogFreshness(parsed.pricedAtUtc, parsed.snapshotWarnDays, opts && opts.now);
    Object.defineProperty(parsed, '_freshness', { value: freshness, enumerable: false });
    if (typeof pinObj.CATALOG_SHA256 === 'string' && SHA256_PREFIXED_RE.test(pinObj.CATALOG_SHA256)) {
      Object.defineProperty(parsed, '_catalogSha256', { value: pinObj.CATALOG_SHA256.toLowerCase(), enumerable: false });
    }
    return parsed;
  }

  // Exact BigInt decimal half-away-from-zero rounding matching Python canonical.py round_half_away().
  function roundHalfAway(val, places) {
    if (typeof places !== 'number' || !Number.isInteger(places) || places < 0 || places > 12) {
      throw new RangeError(`Invalid decimal places for roundHalfAway: ${String(places)}`);
    }
    if (typeof val === 'boolean' || val === null || val === undefined || typeof val === 'bigint') {
      throw new TypeError(`Unsupported numeric value for roundHalfAway: ${typeof val}`);
    }
    let str;
    if (typeof val === 'number') {
      if (!Number.isFinite(val)) throw new RangeError(`Non-finite number rejected: ${String(val)}`);
      if (Math.abs(val) > JCS_MAX_SAFE_INT) throw new RangeError(`Number exceeds safe integer range: ${String(val)}`);
      str = Object.is(val, -0) ? '0' : String(val);
    } else if (typeof val === 'string') {
      str = val.trim();
      if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(str)) {
        throw new RangeError(`Invalid decimal string: ${val}`);
      }
    } else {
      throw new TypeError(`Unsupported numeric type: ${typeof val}`);
    }

    let sign = 1;
    if (str[0] === '-') {
      sign = -1;
      str = str.slice(1);
    } else if (str[0] === '+') {
      str = str.slice(1);
    }

    const parts = str.toLowerCase().split('e');
    const mant = parts[0];
    const exp = parts.length > 1 ? parseInt(parts[1], 10) : 0;
    const dot = mant.indexOf('.');
    const intPart = dot === -1 ? mant : mant.slice(0, dot);
    const fracPart = dot === -1 ? '' : mant.slice(dot + 1);
    const digitsStr = (intPart + fracPart).replace(/^0+/, '') || '0';
    let scale = fracPart.length - exp;
    let digits = BigInt(digitsStr);

    if (scale < 0) {
      digits *= 10n ** BigInt(-scale);
      scale = 0;
    }

    let rounded;
    if (scale <= places) {
      rounded = digits * (10n ** BigInt(places - scale));
    } else {
      const drop = scale - places;
      const div = 10n ** BigInt(drop);
      const quot = digits / div;
      const rem = digits % div;
      rounded = rem * 2n >= div ? quot + 1n : quot;
    }

    if (rounded === 0n) return 0;
    const rStr = rounded.toString();
    let numStr;
    if (places === 0) {
      numStr = rStr;
    } else if (rStr.length <= places) {
      numStr = `0.${'0'.repeat(places - rStr.length)}${rStr}`;
    } else {
      numStr = `${rStr.slice(0, rStr.length - places)}.${rStr.slice(rStr.length - places)}`;
    }
    return Number(sign < 0 ? `-${numStr}` : numStr);
  }

  function roundUsd(val) {
    return roundHalfAway(val, 2);
  }

  function roundUnitHour(val) {
    return roundHalfAway(val, 4);
  }

  function utf16Compare(a, b) {
    if (a < b) return -1;
    if (a > b) return 1;
    return 0;
  }

  function jcsDumps(value) {
    if (value === null) return 'null';
    if (typeof value === 'boolean') return value ? 'true' : 'false';
    if (typeof value === 'number') {
      if (!Number.isFinite(value)) {
        throw new RangeError('Non-finite number rejected in JCS serialization.');
      }
      if (Math.abs(value) > JCS_MAX_SAFE_INT) {
        throw new RangeError('Number exceeds 2^53 - 1 safe range in JCS serialization.');
      }
      if (Object.is(value, -0) || value === 0) return '0';
      return JSON.stringify(value);
    }
    if (typeof value === 'bigint') {
      throw new RangeError('BigInt rejected in JCS serialization.');
    }
    if (typeof value === 'string') {
      assertNoLoneSurrogates(value);
      return JSON.stringify(value.normalize('NFC'));
    }
    if (Array.isArray(value)) {
      const items = [];
      for (let i = 0; i < value.length; i++) {
        if (value[i] === undefined) {
          throw new TypeError(`Unsupported array element undefined at index ${i} in JCS serialization.`);
        }
        items.push(jcsDumps(value[i]));
      }
      return `[${items.join(',')}]`;
    }
    if (typeof value === 'object') {
      const rawKeys = Object.keys(value);
      const nfcMap = new Map();
      for (const rawKey of rawKeys) {
        if (value[rawKey] === undefined) continue;
        assertNoLoneSurrogates(rawKey);
        const nfcKey = rawKey.normalize('NFC');
        if (nfcMap.has(nfcKey)) {
          throw new BoundedJsonError(`Duplicate object key after Unicode NFC normalization: "${rawKey}".`);
        }
        nfcMap.set(nfcKey, value[rawKey]);
      }
      const sortedKeys = [...nfcMap.keys()].sort(utf16Compare);
      const parts = sortedKeys.map((k) => `${JSON.stringify(k)}:${jcsDumps(nfcMap.get(k))}`);
      return `{${parts.join(',')}}`;
    }
    throw new TypeError(`Unsupported type for JCS serialization: ${typeof value}`);
  }

  function jcsDumpsBytes(value) {
    return utf8EncodeStrict(jcsDumps(value));
  }

  function deepClonePlain(val) {
    if (val === null || typeof val !== 'object') return val;
    if (Array.isArray(val)) return val.map(deepClonePlain);
    const out = {};
    for (const k of Object.keys(val)) {
      if (PROTO_KEYS.has(k)) continue;
      if (val[k] !== undefined) out[k] = deepClonePlain(val[k]);
    }
    return out;
  }

  function computePlanFingerprint(plan) {
    if (!plan || typeof plan !== 'object' || Array.isArray(plan)) {
      throw new WorkloadPlanError('plan must be an object to compute planFingerprint.');
    }
    const projection = deepClonePlain(plan);
    delete projection.planFingerprint;
    if (Array.isArray(projection.cohorts)) {
      projection.cohorts = projection.cohorts.filter((c) => {
        if (!c || typeof c !== 'object' || Array.isArray(c)) return true;
        if (c._suppressed || c.suppressed) return false;
        if (c.userCount !== undefined && c.userCount !== null && typeof c.userCount !== 'boolean' && Number(c.userCount) < 10) {
          return false;
        }
        return true;
      });
    }
    const bytes = jcsDumpsBytes(projection);
    return `sha256:${sha256HexSync(bytes)}`;
  }

  function containsNumericValue(obj) {
    if (obj === null || typeof obj === 'boolean') return false;
    if (typeof obj === 'number') return true;
    if (Array.isArray(obj)) return obj.some(containsNumericValue);
    if (obj && typeof obj === 'object') return Object.values(obj).some(containsNumericValue);
    return false;
  }

  function hasExactOverrideDollars(obj) {
    if (typeof obj === 'string') return WP_DOLLAR_PROSE_RE.test(obj);
    if (Array.isArray(obj)) return obj.some(hasExactOverrideDollars);
    if (obj && typeof obj === 'object') {
      for (const [k, v] of Object.entries(obj)) {
        if (EXACT_DOLLAR_KEY_SET.has(k) && v !== null && v !== undefined) {
          if (typeof v === 'number') return true;
          if (typeof v === 'object' && containsNumericValue(v)) return true;
        }
        if (hasExactOverrideDollars(v)) return true;
      }
    }
    return false;
  }

  function stripOverrideDollars(plan) {
    const cleaned = deepClonePlain(plan);
    cleaned.exportable = false;
    cleaned.customOverridesApplied = true;
    cleaned.pricingBasis = 'local-override';
    const stripNode = (node) => {
      if (typeof node === 'string') {
        if (WP_DOLLAR_PROSE_RE.test(node)) {
          return node
            .replace(WP_DOLLAR_AMOUNT_RE, '[omitted-override-amount]')
            .replace(/\$\s*\d+/g, '[omitted-override-amount]');
        }
        return node;
      }
      if (Array.isArray(node)) return node.map(stripNode);
      if (node && typeof node === 'object') {
        const out = {};
        for (const [k, v] of Object.entries(node)) {
          if (EXACT_DOLLAR_KEY_SET.has(k) || k === 'quoteRequiredAlternatives') continue;
          if (k === 'runnerUpSimplicityCallouts') {
            out[k] = [];
            continue;
          }
          out[k] = stripNode(v);
        }
        return out;
      }
      return node;
    };
    const stripped = stripNode(cleaned);
    stripped.planFingerprint = computePlanFingerprint(stripped);
    return stripped;
  }

  function scanPlanForPii(obj, path) {
    const p = path || '$';
    if (typeof obj === 'string') {
      if (RAW_GUID_RE.test(obj)) throw new WorkloadPlanError(`${p}: UUID/GUID forbidden in public-redacted plan.`);
      if (WP_EMAIL_RE.test(obj)) throw new WorkloadPlanError(`${p}: email/UPN forbidden in public-redacted plan.`);
      if (WP_IPV4_RE.test(obj)) throw new WorkloadPlanError(`${p}: IPv4 address forbidden in public-redacted plan.`);
      return;
    }
    if (Array.isArray(obj)) {
      for (let i = 0; i < obj.length; i++) scanPlanForPii(obj[i], `${p}[${i}]`);
      return;
    }
    if (obj && typeof obj === 'object') {
      for (const [k, v] of Object.entries(obj)) {
        if (RAW_GUID_RE.test(k) || WP_EMAIL_RE.test(k) || WP_IPV4_RE.test(k)) {
          throw new WorkloadPlanError(`${p}.${k}: sensitive identifier forbidden in key.`);
        }
        scanPlanForPii(v, `${p}.${k}`);
      }
    }
  }

  function enforceExportPolicy(plan, exportMode) {
    const mode = exportMode === undefined ? 'public-redacted' : exportMode;
    if (mode !== 'local-attach' && mode !== 'public-redacted') {
      throw new WorkloadPlanError(`Unsupported exportMode: ${String(mode)}.`);
    }
    const out = deepClonePlain(plan);
    out.exportMode = mode;
    if (out.customOverridesApplied === true || out.exportable === false) {
      out.exportable = false;
      if (mode === 'public-redacted' && hasExactOverrideDollars(out)) {
        throw new OverrideEgressError('Plan with customOverridesApplied=true or exportable=false cannot export exact dollar fields in public-redacted mode.');
      }
    }
    if (mode === 'public-redacted') {
      scanPlanForPii(out, '$');
    }
    return out;
  }

  // Synchronous strict Draft 2020-12 schema enforcement matching site/deploy/workload-plan.schema.json (zero fetch()).
  function validateWorkloadPlanSchema(plan) {
    const fail = (msg) => { throw new WorkloadPlanError(`avd-workload-plan/v1 schema violation: ${msg}`); };
    const isPlainObj = (v) => Boolean(v) && typeof v === 'object' && !Array.isArray(v);
    const isInt = (v) => typeof v === 'number' && Number.isInteger(v);
    const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
    const assertKeys = (obj, required, allowed, ctx) => {
      if (!isPlainObj(obj)) fail(`${ctx} must be an object.`);
      for (const req of required) {
        if (!Object.prototype.hasOwnProperty.call(obj, req)) fail(`${ctx} missing required property "${req}".`);
      }
      for (const k of Object.keys(obj)) {
        if (!allowed.has(k)) fail(`${ctx} contains disallowed additionalProperty "${k}".`);
      }
    };
    const assertStr = (v, ctx, opts) => {
      const o = opts || {};
      if (typeof v !== 'string') fail(`${ctx} must be a string.`);
      if (o.minLength !== undefined && v.length < o.minLength) fail(`${ctx} length < ${o.minLength}.`);
      if (o.pattern && !o.pattern.test(v)) fail(`${ctx} failed pattern check.`);
    };
    const assertBool = (v, ctx) => { if (typeof v !== 'boolean') fail(`${ctx} must be a boolean.`); };
    const assertNumOrNull = (v, ctx, minVal) => {
      if (v === null) return;
      if (!isNum(v) || (minVal !== undefined && v < minVal)) fail(`${ctx} must be null or number >= ${minVal}.`);
    };
    const assertIntOrNull = (v, ctx, minVal) => {
      if (v === null) return;
      if (!isInt(v) || (minVal !== undefined && v < minVal)) fail(`${ctx} must be null or integer >= ${minVal}.`);
    };
    const assertStrOrNull = (v, ctx) => {
      if (v !== null && typeof v !== 'string') fail(`${ctx} must be string or null.`);
    };

    const ROOT_ALLOWED = new Set([
      '$schema', 'schema', 'exportMode', 'exportable', 'planFingerprint', 'pricingCatalogSha256',
      'pricedAtUtc', 'stalePriceSnapshot', 'pricingBasis', 'customOverridesApplied',
      'hasSuppressedSmallCohorts', 'cloudEnvironment', 'region', 'sovereignNotice',
      'designPhilosophy', 'inputConfidence', 'tcoDisclosure', 'cohorts', 'estateSummary',
    ]);
    const ROOT_REQ = [
      'schema', 'exportMode', 'exportable', 'planFingerprint', 'pricingCatalogSha256',
      'pricedAtUtc', 'stalePriceSnapshot', 'pricingBasis', 'customOverridesApplied',
      'hasSuppressedSmallCohorts', 'cloudEnvironment', 'region', 'inputConfidence',
      'tcoDisclosure', 'cohorts',
    ];
    assertKeys(plan, ROOT_REQ, ROOT_ALLOWED, '$');
    if (plan.$schema !== undefined) assertStr(plan.$schema, '$.$schema');
    if (plan.schema !== 'avd-workload-plan/v1') fail('$.schema must equal "avd-workload-plan/v1".');
    if (!['local-attach', 'public-redacted'].includes(plan.exportMode)) fail('$.exportMode invalid.');
    assertBool(plan.exportable, '$.exportable');
    assertStr(plan.planFingerprint, '$.planFingerprint', { pattern: SHA256_PREFIXED_RE });
    assertStr(plan.pricingCatalogSha256, '$.pricingCatalogSha256', { pattern: SHA256_PREFIXED_RE });
    assertStr(plan.pricedAtUtc, '$.pricedAtUtc', { pattern: WP_UTC_TS_RE });
    assertBool(plan.stalePriceSnapshot, '$.stalePriceSnapshot');
    if (!['retail-list', 'local-override', 'mixed-with-quote-required'].includes(plan.pricingBasis)) fail('$.pricingBasis invalid.');
    assertBool(plan.customOverridesApplied, '$.customOverridesApplied');
    if (plan.customOverridesApplied === true && plan.exportable !== false) {
      fail('$.exportable must be false when customOverridesApplied is true.');
    }
    assertBool(plan.hasSuppressedSmallCohorts, '$.hasSuppressedSmallCohorts');
    if (!WP_CLOUD_ENVS.has(plan.cloudEnvironment)) fail('$.cloudEnvironment invalid.');
    assertStr(plan.region, '$.region', { pattern: WP_REGION_RE });
    if (plan.sovereignNotice !== undefined) assertStr(plan.sovereignNotice, '$.sovereignNotice', { minLength: 1 });
    if (!['prior', 'observed', 'observed-external', 'mixed'].includes(plan.inputConfidence)) fail('$.inputConfidence invalid.');

    if (plan.designPhilosophy !== undefined) {
      const dp = plan.designPhilosophy;
      assertKeys(dp, [], new Set(['licenseTier', 'infraPosture', 'forStandingPreset', 'ahubEligibleAttested', 'isReusedWorkspace', 'defaultRouting']), '$.designPhilosophy');
      if (dp.licenseTier !== undefined) assertStr(dp.licenseTier, '$.designPhilosophy.licenseTier', { minLength: 1 });
      if (dp.infraPosture !== undefined) assertStr(dp.infraPosture, '$.designPhilosophy.infraPosture', { minLength: 1 });
      if (dp.forStandingPreset !== undefined && !WP_FOR_PRESETS.has(dp.forStandingPreset)) fail('$.designPhilosophy.forStandingPreset invalid.');
      if (dp.ahubEligibleAttested !== undefined) assertBool(dp.ahubEligibleAttested, '$.designPhilosophy.ahubEligibleAttested');
      if (dp.isReusedWorkspace !== undefined) assertBool(dp.isReusedWorkspace, '$.designPhilosophy.isReusedWorkspace');
      if (dp.defaultRouting !== undefined) assertStr(dp.defaultRouting, '$.designPhilosophy.defaultRouting', { minLength: 1 });
    }

    const td = plan.tcoDisclosure;
    assertKeys(
      td,
      ['includedForPreset', 'includedLicensingLayer', 'includedDualRunLayer', 'includedPhysicalPcBaseline', 'excludedMeters', 'unknownMeters', 'ceilingGateSeparate', 'survivingCohortsOnly', 'forStandingScope'],
      new Set(['includedForPreset', 'includedLicensingLayer', 'includedDualRunLayer', 'includedPhysicalPcBaseline', 'excludedMeters', 'unknownMeters', 'ceilingGateSeparate', 'survivingCohortsOnly', 'forStandingScope']),
      '$.tcoDisclosure'
    );
    if (!WP_FOR_PRESETS.has(td.includedForPreset)) fail('$.tcoDisclosure.includedForPreset invalid.');
    assertBool(td.includedLicensingLayer, '$.tcoDisclosure.includedLicensingLayer');
    assertBool(td.includedDualRunLayer, '$.tcoDisclosure.includedDualRunLayer');
    assertBool(td.includedPhysicalPcBaseline, '$.tcoDisclosure.includedPhysicalPcBaseline');
    if (!Array.isArray(td.excludedMeters) || td.excludedMeters.some((x) => typeof x !== 'string')) fail('$.tcoDisclosure.excludedMeters invalid.');
    if (!Array.isArray(td.unknownMeters) || td.unknownMeters.some((x) => typeof x !== 'string')) fail('$.tcoDisclosure.unknownMeters invalid.');
    if (td.ceilingGateSeparate !== true) fail('$.tcoDisclosure.ceilingGateSeparate must be true.');
    if (td.survivingCohortsOnly !== true) fail('$.tcoDisclosure.survivingCohortsOnly must be true.');
    if (td.forStandingScope !== 'landing-zone-estate') fail('$.tcoDisclosure.forStandingScope invalid.');

    if (plan.estateSummary !== undefined) {
      const es = plan.estateSummary;
      assertKeys(
        es,
        ['pricedCompleteTotalUsd', 'partialSubtotalUsd', 'unpricedCohortCount', 'forStandingLandingZoneMonthlyUsd', 'hasQuoteRequiredTargets', 'hasUnknownMeters', 'dualRunPeakMonthUsd', 'writtenCostEstimateCeiling744Ref'],
        new Set(['pricedCompleteTotalUsd', 'partialSubtotalUsd', 'unpricedCohortCount', 'forStandingLandingZoneMonthlyUsd', 'hasQuoteRequiredTargets', 'hasUnknownMeters', 'dualRunPeakMonthUsd', 'writtenCostEstimateCeiling744Ref']),
        '$.estateSummary'
      );
      assertNumOrNull(es.pricedCompleteTotalUsd, '$.estateSummary.pricedCompleteTotalUsd', 0);
      if (!isNum(es.partialSubtotalUsd) || es.partialSubtotalUsd < 0) fail('$.estateSummary.partialSubtotalUsd invalid.');
      if (!isInt(es.unpricedCohortCount) || es.unpricedCohortCount < 0) fail('$.estateSummary.unpricedCohortCount invalid.');
      assertNumOrNull(es.forStandingLandingZoneMonthlyUsd, '$.estateSummary.forStandingLandingZoneMonthlyUsd', 0);
      assertBool(es.hasQuoteRequiredTargets, '$.estateSummary.hasQuoteRequiredTargets');
      assertBool(es.hasUnknownMeters, '$.estateSummary.hasUnknownMeters');
      if (!isNum(es.dualRunPeakMonthUsd) || es.dualRunPeakMonthUsd < 0) fail('$.estateSummary.dualRunPeakMonthUsd invalid.');
      assertStr(es.writtenCostEstimateCeiling744Ref, '$.estateSummary.writtenCostEstimateCeiling744Ref', { minLength: 1 });
    }

    if (!Array.isArray(plan.cohorts)) fail('$.cohorts must be an array.');

    const validateCostModelRow = (row, ctx) => {
      assertKeys(
        row,
        ['status'],
        new Set(['status', 'reason', 'computeMeterName', 'effectiveHourlyUsd', 'commitmentHourlyUsd', 'monthlyUsd', 'annualUsd', 'breakEvenUtilizationPct', 'riTrapDetected', 'partialMinActiveCommitmentMonthlyUsd']),
        ctx
      );
      if (!['priced', 'unavailable', 'quote-required', 'unknown'].includes(row.status)) fail(`${ctx}.status invalid.`);
      if (row.reason !== undefined) assertStr(row.reason, `${ctx}.reason`);
      if (row.computeMeterName !== undefined) assertStr(row.computeMeterName, `${ctx}.computeMeterName`);
      if (row.effectiveHourlyUsd !== undefined) assertNumOrNull(row.effectiveHourlyUsd, `${ctx}.effectiveHourlyUsd`, 0);
      if (row.commitmentHourlyUsd !== undefined) assertNumOrNull(row.commitmentHourlyUsd, `${ctx}.commitmentHourlyUsd`, 0);
      if (row.monthlyUsd !== undefined) assertNumOrNull(row.monthlyUsd, `${ctx}.monthlyUsd`, 0);
      if (row.annualUsd !== undefined) assertNumOrNull(row.annualUsd, `${ctx}.annualUsd`, 0);
      if (row.breakEvenUtilizationPct !== undefined) assertNumOrNull(row.breakEvenUtilizationPct, `${ctx}.breakEvenUtilizationPct`, 0);
      if (row.riTrapDetected !== undefined) assertBool(row.riTrapDetected, `${ctx}.riTrapDetected`);
      if (row.partialMinActiveCommitmentMonthlyUsd !== undefined) assertNumOrNull(row.partialMinActiveCommitmentMonthlyUsd, `${ctx}.partialMinActiveCommitmentMonthlyUsd`, 0);
    };

    const validateHandoff = (h, ctx) => {
      if (!isPlainObj(h)) fail(`${ctx} must be an object.`);
      let matched = 0;
      const errors = [];
      // 1. deployConfigSeedHandoff
      try {
        assertKeys(h, ['type', 'seedRef'], new Set(['type', 'seedRef', 'target', 'cloudEnvironment', 'region', 'vmSku', 'hostCount', 'maxSessionLimit', 'osDiskType', 'osDiskSku', 'deployer']), ctx);
        if (h.type !== 'deploy-config-seed') throw new Error('type');
        assertStr(h.seedRef, `${ctx}.seedRef`, { minLength: 1 });
        if (h.target !== undefined && !WP_TARGET_IDS.has(h.target)) throw new Error('target');
        if (h.cloudEnvironment !== undefined && !WP_CLOUD_ENVS.has(h.cloudEnvironment)) throw new Error('cloudEnvironment');
        if (h.region !== undefined) assertStr(h.region, `${ctx}.region`, { minLength: 1 });
        if (h.vmSku !== undefined) assertStrOrNull(h.vmSku, `${ctx}.vmSku`);
        if (h.hostCount !== undefined) assertIntOrNull(h.hostCount, `${ctx}.hostCount`, 0);
        if (h.maxSessionLimit !== undefined) assertIntOrNull(h.maxSessionLimit, `${ctx}.maxSessionLimit`, 1);
        if (h.osDiskType !== undefined) assertStrOrNull(h.osDiskType, `${ctx}.osDiskType`);
        if (h.osDiskSku !== undefined) assertStrOrNull(h.osDiskSku, `${ctx}.osDiskSku`);
        if (h.deployer !== undefined) assertStr(h.deployer, `${ctx}.deployer`, { minLength: 1 });
        matched++;
      } catch (e) { errors.push(e.message); }

      // 2. byoDeployerHandoff
      try {
        assertKeys(h, ['schema', 'type', 'handoffRef', 'target', 'cloudEnvironment', 'teardownDependencies', 'billingResiduals', 'guidanceLinks', 'candidateStatus'], new Set(['schema', 'type', 'handoffRef', 'target', 'cloudEnvironment', 'teardownDependencies', 'billingResiduals', 'guidanceLinks', 'candidateStatus']), ctx);
        if (h.schema !== 'byo-deployer-handoff/v1' || h.type !== 'byo-deployer-handoff/v1') throw new Error('schema/type');
        assertStr(h.handoffRef, `${ctx}.handoffRef`, { minLength: 1 });
        if (!['azure-local', 'avd-hybrid'].includes(h.target)) throw new Error('target');
        if (!WP_CLOUD_ENVS.has(h.cloudEnvironment)) throw new Error('cloudEnvironment');
        if (!Array.isArray(h.teardownDependencies) || h.teardownDependencies.some((x) => typeof x !== 'string' || x.length < 1)) throw new Error('teardownDependencies');
        if (!Array.isArray(h.billingResiduals) || h.billingResiduals.some((x) => typeof x !== 'string' || x.length < 1)) throw new Error('billingResiduals');
        if (!Array.isArray(h.guidanceLinks) || h.guidanceLinks.some((x) => typeof x !== 'string' || !WP_LEARN_URL_RE.test(x) || WP_EXE_URL_RE.test(x))) throw new Error('guidanceLinks');
        if (!['priced', 'partial-quote-required'].includes(h.candidateStatus)) throw new Error('candidateStatus');
        matched++;
      } catch (e) { errors.push(e.message); }

      // 3. win365Handoff
      try {
        assertKeys(h, ['schema', 'cloudTopology', 'edition', 'sku', 'licenseCount', 'concurrencyMode', 'networkMode', 'prerequisites', 'policyStarter'], new Set(['schema', 'type', 'cloudTopology', 'edition', 'sku', 'licenseCount', 'concurrencyMode', 'networkMode', 'procurementChannel', 'prerequisites', 'guidanceLinks', 'notes', 'burstQuota', 'policyStarter']), ctx);
        if (h.schema !== 'win365-handoff/v1') throw new Error('schema');
        if (h.type !== undefined && h.type !== 'win365-handoff/v1') throw new Error('type');
        if (!['commercial-global', 'gcc-fedramp', 'gcc-gov', 'gcch-native', 'verify-with-microsoft'].includes(h.cloudTopology)) throw new Error('cloudTopology');
        if (!['enterprise', 'flex-dedicated', 'flex-shared', 'reserve'].includes(h.edition)) throw new Error('edition');
        assertStr(h.sku, `${ctx}.sku`, { minLength: 1 });
        if (!isInt(h.licenseCount) || h.licenseCount < 0) throw new Error('licenseCount');
        if (!['dedicated-1-to-1', 'dedicated-3-to-1', 'shared-non-persistent-1-to-1', 'reserve-contingency'].includes(h.concurrencyMode)) throw new Error('concurrencyMode');
        if (!['mhn', 'anc'].includes(h.networkMode)) throw new Error('networkMode');
        if (h.procurementChannel !== undefined && !['EA/CSP/Web', 'EA(LSP)/AOS-G only'].includes(h.procurementChannel)) throw new Error('procurementChannel');
        if (!Array.isArray(h.prerequisites) || h.prerequisites.some((x) => typeof x !== 'string' || x.length < 1)) throw new Error('prerequisites');
        if (h.guidanceLinks !== undefined && (!Array.isArray(h.guidanceLinks) || h.guidanceLinks.some((x) => typeof x !== 'string' || !WP_LEARN_URL_RE.test(x) || WP_EXE_URL_RE.test(x)))) throw new Error('guidanceLinks');
        if (h.notes !== undefined && (!Array.isArray(h.notes) || h.notes.some((x) => typeof x !== 'string'))) throw new Error('notes');
        if (h.burstQuota !== undefined) {
          assertKeys(h.burstQuota, ['burstDaysPerYear'], new Set(['burstDaysPerYear']), `${ctx}.burstQuota`);
          if (!isInt(h.burstQuota.burstDaysPerYear) || h.burstQuota.burstDaysPerYear < 1) throw new Error('burstDaysPerYear');
        }
        const ps = h.policyStarter;
        assertKeys(ps, ['displayName', 'provisioningType', 'microsoftManagedDesktop', 'domainJoinConfigurations', 'enableSingleSignOn'], new Set(['displayName', 'provisioningType', 'microsoftManagedDesktop', 'domainJoinConfigurations', 'enableSingleSignOn']), `${ctx}.policyStarter`);
        assertStr(ps.displayName, `${ctx}.policyStarter.displayName`, { minLength: 1 });
        if (!['dedicated', 'shared'].includes(ps.provisioningType)) throw new Error('provisioningType');
        assertKeys(ps.microsoftManagedDesktop, [], new Set(['managedType']), `${ctx}.policyStarter.microsoftManagedDesktop`);
        if (ps.microsoftManagedDesktop.managedType !== undefined) assertStr(ps.microsoftManagedDesktop.managedType, `${ctx}.policyStarter.microsoftManagedDesktop.managedType`, { minLength: 1 });
        if (!Array.isArray(ps.domainJoinConfigurations) || ps.domainJoinConfigurations.length < 1) throw new Error('domainJoinConfigurations');
        for (let di = 0; di < ps.domainJoinConfigurations.length; di++) {
          const dj = ps.domainJoinConfigurations[di];
          assertKeys(dj, ['domainJoinType', 'regionName'], new Set(['domainJoinType', 'regionName']), `${ctx}.policyStarter.domainJoinConfigurations[${di}]`);
          if (!['azureADJoin', 'hybridAzureADJoin'].includes(dj.domainJoinType)) throw new Error('domainJoinType');
          assertStr(dj.regionName, `${ctx}.policyStarter.domainJoinConfigurations[${di}].regionName`, { minLength: 1 });
        }
        assertBool(ps.enableSingleSignOn, `${ctx}.policyStarter.enableSingleSignOn`);
        matched++;
      } catch (e) { errors.push(e.message); }

      // 4. retainLocalHandoff
      try {
        assertKeys(h, ['type', 'recordRef', 'reason'], new Set(['type', 'recordRef', 'reason']), ctx);
        if (h.type !== 'retain-local') throw new Error('type');
        assertStr(h.recordRef, `${ctx}.recordRef`, { minLength: 1 });
        assertStr(h.reason, `${ctx}.reason`, { minLength: 1 });
        matched++;
      } catch (e) { errors.push(e.message); }

      if (matched !== 1) fail(`${ctx} failed oneOf handoff validation (${errors.join('; ')})`);
    };

    for (let ci = 0; ci < plan.cohorts.length; ci++) {
      const c = plan.cohorts[ci];
      const cp = `$.cohorts[${ci}]`;
      assertKeys(
        c,
        ['personaId', 'inputConfidence', 'regionalCapacityStatus', 'eliminatedTargets', 'candidates', 'recommendation', 'handoff'],
        new Set(['cohortId', 'personaId', 'inputConfidence', 'regionalCapacityStatus', 'currentVsRightsized', 'eliminatedTargets', 'candidates', 'recommendation', 'handoff']),
        cp
      );
      if (c.cohortId !== undefined) assertStr(c.cohortId, `${cp}.cohortId`, { pattern: WP_COHORT_ID_RE });
      if (!WP_PERSONA_IDS.has(c.personaId)) fail(`${cp}.personaId invalid.`);
      if (!['prior', 'observed', 'observed-external'].includes(c.inputConfidence)) fail(`${cp}.inputConfidence invalid.`);
      if (!WP_CAPACITY_STATUSES.has(c.regionalCapacityStatus)) fail(`${cp}.regionalCapacityStatus invalid.`);

      if (c.currentVsRightsized !== undefined) {
        const cv = c.currentVsRightsized;
        assertKeys(
          cv,
          ['currentTarget', 'rightsizedTarget', 'uxGateBlocked', 'uxBlockReasons'],
          new Set(['currentTarget', 'currentVmSku', 'currentHostCount', 'currentMonthlyTco', 'rightsizedTarget', 'rightsizedVmSku', 'rightsizedHostCount', 'rightsizedMonthlyTco', 'monthlySavingsUsd', 'uxGateBlocked', 'uxBlockReasons', 'downsizeStatus']),
          `${cp}.currentVsRightsized`
        );
        assertStr(cv.currentTarget, `${cp}.currentVsRightsized.currentTarget`, { minLength: 1 });
        if (cv.currentVmSku !== undefined) assertStrOrNull(cv.currentVmSku, `${cp}.currentVsRightsized.currentVmSku`);
        if (cv.currentHostCount !== undefined) assertIntOrNull(cv.currentHostCount, `${cp}.currentVsRightsized.currentHostCount`, 0);
        if (cv.currentMonthlyTco !== undefined) assertNumOrNull(cv.currentMonthlyTco, `${cp}.currentVsRightsized.currentMonthlyTco`, 0);
        assertStr(cv.rightsizedTarget, `${cp}.currentVsRightsized.rightsizedTarget`, { minLength: 1 });
        if (cv.rightsizedVmSku !== undefined) assertStrOrNull(cv.rightsizedVmSku, `${cp}.currentVsRightsized.rightsizedVmSku`);
        if (cv.rightsizedHostCount !== undefined) assertIntOrNull(cv.rightsizedHostCount, `${cp}.currentVsRightsized.rightsizedHostCount`, 0);
        if (cv.rightsizedMonthlyTco !== undefined) assertNumOrNull(cv.rightsizedMonthlyTco, `${cp}.currentVsRightsized.rightsizedMonthlyTco`, 0);
        if (cv.monthlySavingsUsd !== undefined && cv.monthlySavingsUsd !== null && !isNum(cv.monthlySavingsUsd)) fail(`${cp}.currentVsRightsized.monthlySavingsUsd invalid.`);
        assertBool(cv.uxGateBlocked, `${cp}.currentVsRightsized.uxGateBlocked`);
        if (!Array.isArray(cv.uxBlockReasons) || cv.uxBlockReasons.some((x) => typeof x !== 'string' || x.length < 1)) fail(`${cp}.currentVsRightsized.uxBlockReasons invalid.`);
        if (cv.downsizeStatus !== undefined && !['allowed', 'deferred-pending-ux-fix'].includes(cv.downsizeStatus)) fail(`${cp}.currentVsRightsized.downsizeStatus invalid.`);
      }

      if (!Array.isArray(c.eliminatedTargets)) fail(`${cp}.eliminatedTargets must be an array.`);
      for (let ei = 0; ei < c.eliminatedTargets.length; ei++) {
        const el = c.eliminatedTargets[ei];
        assertKeys(el, ['target', 'stage', 'ruleId', 'citationId', 'reason'], new Set(['target', 'stage', 'ruleId', 'citationId', 'reason']), `${cp}.eliminatedTargets[${ei}]`);
        assertStr(el.target, `${cp}.eliminatedTargets[${ei}].target`, { pattern: WP_ELIM_TARGET_RE });
        if (!['feasibility', 'sovereignty', 'entitlement', 'capacity'].includes(el.stage)) fail(`${cp}.eliminatedTargets[${ei}].stage invalid.`);
        assertStr(el.ruleId, `${cp}.eliminatedTargets[${ei}].ruleId`, { minLength: 1 });
        assertStr(el.citationId, `${cp}.eliminatedTargets[${ei}].citationId`, { minLength: 1 });
        assertStr(el.reason, `${cp}.eliminatedTargets[${ei}].reason`, { minLength: 1 });
      }

      if (!Array.isArray(c.candidates)) fail(`${cp}.candidates must be an array.`);
      const candidateById = new Map();
      for (let ki = 0; ki < c.candidates.length; ki++) {
        const cand = c.candidates[ki];
        const kctx = `${cp}.candidates[${ki}]`;
        assertKeys(
          cand,
          ['candidateId', 'target', 'status', 'isParetoOptimal', 'opsOverheadTier'],
          new Set(['candidateId', 'target', 'status', 'statusReason', 'isParetoOptimal', 'opsOverheadTier', 'uxIsolationFitRank', 'sovereignFitRank', 'sizing', 'osDisk', 'autoscaleSchedule', 'costModels', 'uxGate', 'recurringMonthlyTco', 'costBreakdown', 'costPerGoodUserHour', 'costPerModeledUserHour']),
          kctx
        );
        assertStr(cand.candidateId, `${kctx}.candidateId`, { minLength: 1 });
        if (candidateById.has(cand.candidateId)) {
          fail(`${kctx}.candidateId "${cand.candidateId}" duplicates an existing candidateId in cohort[${ci}].`);
        }
        candidateById.set(cand.candidateId, cand);
        if (!WP_TARGET_IDS.has(cand.target)) fail(`${kctx}.target invalid.`);
        if (!['priced', 'partial-quote-required'].includes(cand.status)) fail(`${kctx}.status invalid.`);
        if (cand.statusReason !== undefined) assertStrOrNull(cand.statusReason, `${kctx}.statusReason`);
        assertBool(cand.isParetoOptimal, `${kctx}.isParetoOptimal`);
        if (!WP_OPS_TIERS.has(cand.opsOverheadTier)) fail(`${kctx}.opsOverheadTier invalid.`);
        if (cand.uxIsolationFitRank !== undefined && (!isInt(cand.uxIsolationFitRank) || cand.uxIsolationFitRank < 0)) fail(`${kctx}.uxIsolationFitRank invalid.`);
        if (cand.sovereignFitRank !== undefined && (!isInt(cand.sovereignFitRank) || cand.sovereignFitRank < 0)) fail(`${kctx}.sovereignFitRank invalid.`);
        if (cand.recurringMonthlyTco !== undefined) assertNumOrNull(cand.recurringMonthlyTco, `${kctx}.recurringMonthlyTco`, 0);
        if (cand.costPerGoodUserHour !== undefined) assertNumOrNull(cand.costPerGoodUserHour, `${kctx}.costPerGoodUserHour`, 0);
        if (cand.costPerModeledUserHour !== undefined) assertNumOrNull(cand.costPerModeledUserHour, `${kctx}.costPerModeledUserHour`, 0);

        if (cand.sizing !== undefined) {
          const sz = cand.sizing;
          assertKeys(
            sz,
            ['sku', 'densityBasis'],
            new Set(['valid', 'sku', 'vcpu', 'memoryGiB', 'usableRamGiB', 'quotaFamily', 'gpuCount', 'gridIncludedMaxUsers', 'caps', 'maxSessions', 'boundBy', 'densityBasis', 'deploymentProfile', 'baseHosts', 'stormBuffer', 'hosts', 'totalVcpu', 'licenseCount', 'concurrencyMode', 'sharding', 'storage', 'storageTier']),
            `${kctx}.sizing`
          );
          assertStr(sz.sku, `${kctx}.sizing.sku`, { minLength: 1 });
          if (!['prior', 'c25-pilot', 'c25-replicated'].includes(sz.densityBasis)) fail(`${kctx}.sizing.densityBasis invalid.`);
          if (sz.valid !== undefined) assertBool(sz.valid, `${kctx}.sizing.valid`);
          if (sz.vcpu !== undefined && (!isInt(sz.vcpu) || sz.vcpu < 1)) fail(`${kctx}.sizing.vcpu invalid.`);
          if (sz.memoryGiB !== undefined && (!isNum(sz.memoryGiB) || sz.memoryGiB <= 0)) fail(`${kctx}.sizing.memoryGiB invalid.`);
          if (sz.usableRamGiB !== undefined && (!isNum(sz.usableRamGiB) || sz.usableRamGiB < 0)) fail(`${kctx}.sizing.usableRamGiB invalid.`);
          if (sz.quotaFamily !== undefined) assertStr(sz.quotaFamily, `${kctx}.sizing.quotaFamily`);
          if (sz.gpuCount !== undefined && (!isInt(sz.gpuCount) || sz.gpuCount < 0)) fail(`${kctx}.sizing.gpuCount invalid.`);
          if (sz.gridIncludedMaxUsers !== undefined && (!isInt(sz.gridIncludedMaxUsers) || sz.gridIncludedMaxUsers < 0)) fail(`${kctx}.sizing.gridIncludedMaxUsers invalid.`);
          if (sz.caps !== undefined) {
            if (!isPlainObj(sz.caps)) fail(`${kctx}.sizing.caps invalid.`);
            for (const cv of Object.values(sz.caps)) if (!isInt(cv) || cv < 0) fail(`${kctx}.sizing.caps value invalid.`);
          }
          if (sz.maxSessions !== undefined && (!isInt(sz.maxSessions) || sz.maxSessions < 1)) fail(`${kctx}.sizing.maxSessions invalid.`);
          if (sz.boundBy !== undefined) assertStr(sz.boundBy, `${kctx}.sizing.boundBy`);
          if (sz.deploymentProfile !== undefined) assertStr(sz.deploymentProfile, `${kctx}.sizing.deploymentProfile`);
          for (const ik of ['baseHosts', 'stormBuffer', 'hosts', 'totalVcpu', 'licenseCount']) {
            if (sz[ik] !== undefined && (!isInt(sz[ik]) || sz[ik] < 0)) fail(`${kctx}.sizing.${ik} invalid.`);
          }
          if (sz.concurrencyMode !== undefined && !['dedicated-1-to-1', 'dedicated-3-to-1', 'shared-non-persistent-1-to-1', 'reserve-contingency'].includes(sz.concurrencyMode)) fail(`${kctx}.sizing.concurrencyMode invalid.`);
          if (sz.sharding !== undefined) {
            const sh = sz.sharding;
            assertKeys(sh, ['maxHostsPerPool', 'maxConcurrentSessionsPerPool', 'maxHostsPerStamp', 'maxUsersPerStamp', 'poolsRequired', 'stampsRequired', 'exceedsPoolHostCap', 'exceedsPoolSessionCap', 'exceedsStampCap'], new Set(['maxHostsPerPool', 'maxConcurrentSessionsPerPool', 'maxHostsPerStamp', 'maxUsersPerStamp', 'poolsRequired', 'stampsRequired', 'exceedsPoolHostCap', 'exceedsPoolSessionCap', 'exceedsStampCap']), `${kctx}.sizing.sharding`);
            for (const ik of ['maxHostsPerPool', 'maxConcurrentSessionsPerPool', 'maxHostsPerStamp', 'maxUsersPerStamp']) if (!isInt(sh[ik]) || sh[ik] < 1) fail(`${kctx}.sizing.sharding.${ik} invalid.`);
            for (const ik of ['poolsRequired', 'stampsRequired']) if (!isInt(sh[ik]) || sh[ik] < 0) fail(`${kctx}.sizing.sharding.${ik} invalid.`);
            for (const bk of ['exceedsPoolHostCap', 'exceedsPoolSessionCap', 'exceedsStampCap']) assertBool(sh[bk], `${kctx}.sizing.sharding.${bk}`);
          }
          if (sz.storage !== undefined) {
            const st = sz.storage;
            assertKeys(st, ['requiredGiB', 'packingFactorApplied', 'shareCount', 'shareCapGiB', 'peakStormIops', 'monthlyAvgIops'], new Set(['requiredGiB', 'packingFactorApplied', 'shareCount', 'shareCapGiB', 'peakStormIops', 'monthlyAvgIops']), `${kctx}.sizing.storage`);
            if (!isInt(st.requiredGiB) || st.requiredGiB < 0) fail(`${kctx}.sizing.storage.requiredGiB invalid.`);
            if (!isNum(st.packingFactorApplied) || st.packingFactorApplied < 1) fail(`${kctx}.sizing.storage.packingFactorApplied invalid.`);
            if (!isInt(st.shareCount) || st.shareCount < 0) fail(`${kctx}.sizing.storage.shareCount invalid.`);
            if (!isInt(st.shareCapGiB) || st.shareCapGiB < 1) fail(`${kctx}.sizing.storage.shareCapGiB invalid.`);
            if (!isInt(st.peakStormIops) || st.peakStormIops < 0) fail(`${kctx}.sizing.storage.peakStormIops invalid.`);
            if (!isNum(st.monthlyAvgIops) || st.monthlyAvgIops < 0) fail(`${kctx}.sizing.storage.monthlyAvgIops invalid.`);
          }
          if (sz.storageTier !== undefined && sz.storageTier !== null) {
            const stt = sz.storageTier;
            assertKeys(stt, ['tier', 'feasible', 'status'], new Set(['tier', 'feasible', 'status', 'reason', 'billableGiB', 'minGiB', 'floorDeltaUsd', 'maxIops', 'packIopsCeiling', 'sharesRequired', 'hoursPerMonthBasis', 'monthlyCostUsd', 'learnMinPoolTiB', 'federalAvdTemplateFloorTiB']), `${kctx}.sizing.storageTier`);
            assertStr(stt.tier, `${kctx}.sizing.storageTier.tier`, { minLength: 1 });
            assertBool(stt.feasible, `${kctx}.sizing.storageTier.feasible`);
            assertStr(stt.status, `${kctx}.sizing.storageTier.status`, { minLength: 1 });
            if (stt.reason !== undefined) assertStr(stt.reason, `${kctx}.sizing.storageTier.reason`);
            if (stt.billableGiB !== undefined && (!isInt(stt.billableGiB) || stt.billableGiB < 0)) fail(`${kctx}.sizing.storageTier.billableGiB invalid.`);
            if (stt.minGiB !== undefined && (!isInt(stt.minGiB) || stt.minGiB < 0)) fail(`${kctx}.sizing.storageTier.minGiB invalid.`);
            if (stt.floorDeltaUsd !== undefined) assertNumOrNull(stt.floorDeltaUsd, `${kctx}.sizing.storageTier.floorDeltaUsd`, 0);
            if (stt.maxIops !== undefined) assertIntOrNull(stt.maxIops, `${kctx}.sizing.storageTier.maxIops`, 0);
            if (stt.packIopsCeiling !== undefined) assertIntOrNull(stt.packIopsCeiling, `${kctx}.sizing.storageTier.packIopsCeiling`, 0);
            if (stt.sharesRequired !== undefined && (!isInt(stt.sharesRequired) || stt.sharesRequired < 0)) fail(`${kctx}.sizing.storageTier.sharesRequired invalid.`);
            if (stt.hoursPerMonthBasis !== undefined && (!isInt(stt.hoursPerMonthBasis) || stt.hoursPerMonthBasis < 1)) fail(`${kctx}.sizing.storageTier.hoursPerMonthBasis invalid.`);
            if (stt.monthlyCostUsd !== undefined) assertNumOrNull(stt.monthlyCostUsd, `${kctx}.sizing.storageTier.monthlyCostUsd`, 0);
            if (stt.learnMinPoolTiB !== undefined && (!isInt(stt.learnMinPoolTiB) || stt.learnMinPoolTiB < 1)) fail(`${kctx}.sizing.storageTier.learnMinPoolTiB invalid.`);
            if (stt.federalAvdTemplateFloorTiB !== undefined && (!isInt(stt.federalAvdTemplateFloorTiB) || stt.federalAvdTemplateFloorTiB < 1)) fail(`${kctx}.sizing.storageTier.federalAvdTemplateFloorTiB invalid.`);
          }
        }

        if (cand.osDisk !== undefined) {
          const od = cand.osDisk;
          assertKeys(od, ['diskType', 'sku', 'osImageGiB', 'persistent24x7Billing'], new Set(['diskType', 'sku', 'osImageGiB', 'persistent24x7Billing', 'notes', 'ephemeralRejectedReason']), `${kctx}.osDisk`);
          if (!['ephemeral', 'managed'].includes(od.diskType)) fail(`${kctx}.osDisk.diskType invalid.`);
          assertStr(od.sku, `${kctx}.osDisk.sku`, { minLength: 1 });
          if (!isInt(od.osImageGiB) || od.osImageGiB < 1) fail(`${kctx}.osDisk.osImageGiB invalid.`);
          assertBool(od.persistent24x7Billing, `${kctx}.osDisk.persistent24x7Billing`);
          if (od.notes !== undefined) assertStr(od.notes, `${kctx}.osDisk.notes`);
          if (od.ephemeralRejectedReason !== undefined) assertStr(od.ephemeralRejectedReason, `${kctx}.osDisk.ephemeralRejectedReason`);
        }

        if (cand.autoscaleSchedule !== undefined) {
          const as = cand.autoscaleSchedule;
          assertKeys(as, ['totalHostHours', 'activeHostHours', 'deallocatedHostHours', 'autoscaleDutyCyclePct', 'activeHoursPerUserMonth', 'offHoursMonth', 'businessDays', 'scheduleSource', 'minActiveHosts', 'minActiveHostsOffhours'], new Set(['totalHostHours', 'activeHostHours', 'deallocatedHostHours', 'autoscaleDutyCyclePct', 'activeHoursPerUserMonth', 'offHoursMonth', 'businessDays', 'scheduleSource', 'minActiveHosts', 'minActiveHostsOffhours']), `${kctx}.autoscaleSchedule`);
          for (const nk of ['totalHostHours', 'activeHostHours', 'deallocatedHostHours', 'activeHoursPerUserMonth']) {
            if (!isNum(as[nk]) || as[nk] < 0) fail(`${kctx}.autoscaleSchedule.${nk} invalid.`);
          }
          if (!isNum(as.autoscaleDutyCyclePct) || as.autoscaleDutyCyclePct < 0 || as.autoscaleDutyCyclePct > 100) fail(`${kctx}.autoscaleSchedule.autoscaleDutyCyclePct invalid.`);
          for (const ik of ['offHoursMonth', 'businessDays', 'minActiveHosts', 'minActiveHostsOffhours']) {
            if (!isInt(as[ik]) || as[ik] < 0) fail(`${kctx}.autoscaleSchedule.${ik} invalid.`);
          }
          assertStr(as.scheduleSource, `${kctx}.autoscaleSchedule.scheduleSource`, { minLength: 1 });
        }

        if (cand.costModels !== undefined) {
          const cm = cand.costModels;
          assertKeys(cm, ['computeMeterName', 'ahubEligibleAttested', 'autoscaleDutyCyclePct', 'models'], new Set(['computeMeterName', 'ahubEligibleAttested', 'autoscaleDutyCyclePct', 'models']), `${kctx}.costModels`);
          assertStr(cm.computeMeterName, `${kctx}.costModels.computeMeterName`, { minLength: 1 });
          assertBool(cm.ahubEligibleAttested, `${kctx}.costModels.ahubEligibleAttested`);
          if (!isNum(cm.autoscaleDutyCyclePct) || cm.autoscaleDutyCyclePct < 0 || cm.autoscaleDutyCyclePct > 100) fail(`${kctx}.costModels.autoscaleDutyCyclePct invalid.`);
          assertKeys(cm.models, ['payg', 'sp1y', 'sp3y', 'ri1y', 'ri3y'], new Set(['payg', 'sp1y', 'sp3y', 'ri1y', 'ri3y']), `${kctx}.costModels.models`);
          for (const mk of ['payg', 'sp1y', 'sp3y', 'ri1y', 'ri3y']) validateCostModelRow(cm.models[mk], `${kctx}.costModels.models.${mk}`);
        }

        if (cand.uxGate !== undefined) {
          const ux = cand.uxGate;
          assertKeys(ux, ['uxGateBlocked', 'uxBlockReasons', 'remediationActions', 'downsizeStatus'], new Set(['uxGateBlocked', 'uxBlockReasons', 'remediationActions', 'downsizeStatus', 'projectedRamUtilPct', 'projectedCpuUtilPct', 'stormIopsUtilPct']), `${kctx}.uxGate`);
          assertBool(ux.uxGateBlocked, `${kctx}.uxGate.uxGateBlocked`);
          if (!Array.isArray(ux.uxBlockReasons) || ux.uxBlockReasons.some((x) => typeof x !== 'string' || x.length < 1)) fail(`${kctx}.uxGate.uxBlockReasons invalid.`);
          if (!Array.isArray(ux.remediationActions) || ux.remediationActions.some((x) => typeof x !== 'string' || x.length < 1)) fail(`${kctx}.uxGate.remediationActions invalid.`);
          if (!['allowed', 'deferred-pending-ux-fix'].includes(ux.downsizeStatus)) fail(`${kctx}.uxGate.downsizeStatus invalid.`);
          for (const nk of ['projectedRamUtilPct', 'projectedCpuUtilPct', 'stormIopsUtilPct']) {
            if (ux[nk] !== undefined) assertNumOrNull(ux[nk], `${kctx}.uxGate.${nk}`, 0);
          }
        }

        if (cand.costBreakdown !== undefined) {
          const cb = cand.costBreakdown;
          assertKeys(
            cb,
            ['compute', 'computeMeterName', 'osDisk', 'profileStorage', 'profileStorageFloor', 'backup', 'licensingDelta', 'externalUserAccess', 'dualRunOneTime', 'physicalPcBaseline'],
            new Set(['compute', 'computeMeterName', 'osDisk', 'profileStorage', 'profileStorageFloor', 'backup', 'licensingDelta', 'externalUserAccess', 'dualRunOneTime', 'physicalPcBaseline', 'forStandingAllocatedInfo']),
            `${kctx}.costBreakdown`
          );
          assertStr(cb.computeMeterName, `${kctx}.costBreakdown.computeMeterName`, { minLength: 1 });
          for (const nk of ['compute', 'osDisk', 'profileStorage', 'profileStorageFloor', 'backup', 'licensingDelta', 'externalUserAccess', 'dualRunOneTime', 'physicalPcBaseline']) {
            assertNumOrNull(cb[nk], `${kctx}.costBreakdown.${nk}`, 0);
          }
          if (cb.forStandingAllocatedInfo !== undefined) assertNumOrNull(cb.forStandingAllocatedInfo, `${kctx}.costBreakdown.forStandingAllocatedInfo`, 0);
        }
      }

      const rec = c.recommendation;
      assertKeys(rec, ['primaryCandidateId', 'primaryStatus', 'rationale', 'runnerUpCandidateIds', 'runnerUpSimplicityCallouts'], new Set(['primaryCandidateId', 'primaryStatus', 'rationale', 'runnerUpCandidateIds', 'runnerUpSimplicityCallouts', 'quoteRequiredAlternatives']), `${cp}.recommendation`);
      assertStrOrNull(rec.primaryCandidateId, `${cp}.recommendation.primaryCandidateId`);
      if (!['priced', 'quote-required-only'].includes(rec.primaryStatus)) fail(`${cp}.recommendation.primaryStatus invalid.`);
      assertStr(rec.rationale, `${cp}.recommendation.rationale`, { minLength: 1 });
      if (!Array.isArray(rec.runnerUpCandidateIds) || rec.runnerUpCandidateIds.some((x) => typeof x !== 'string' || x.length < 1)) fail(`${cp}.recommendation.runnerUpCandidateIds invalid.`);
      if (!Array.isArray(rec.runnerUpSimplicityCallouts)) fail(`${cp}.recommendation.runnerUpSimplicityCallouts invalid.`);
      for (let si = 0; si < rec.runnerUpSimplicityCallouts.length; si++) {
        const sc = rec.runnerUpSimplicityCallouts[si];
        assertKeys(sc, ['candidateId', 'target', 'opsOverheadTier', 'deltaMonthlyUsd', 'pctDelta', 'callout'], new Set(['candidateId', 'target', 'opsOverheadTier', 'deltaMonthlyUsd', 'pctDelta', 'callout']), `${cp}.recommendation.runnerUpSimplicityCallouts[${si}]`);
        assertStr(sc.candidateId, `${cp}.recommendation.runnerUpSimplicityCallouts[${si}].candidateId`, { minLength: 1 });
        if (!WP_TARGET_IDS.has(sc.target)) fail(`${cp}.recommendation.runnerUpSimplicityCallouts[${si}].target invalid.`);
        if (!WP_OPS_TIERS.has(sc.opsOverheadTier)) fail(`${cp}.recommendation.runnerUpSimplicityCallouts[${si}].opsOverheadTier invalid.`);
        if (!isNum(sc.deltaMonthlyUsd)) fail(`${cp}.recommendation.runnerUpSimplicityCallouts[${si}].deltaMonthlyUsd invalid.`);
        if (sc.pctDelta !== null && !isNum(sc.pctDelta)) fail(`${cp}.recommendation.runnerUpSimplicityCallouts[${si}].pctDelta invalid.`);
        assertStr(sc.callout, `${cp}.recommendation.runnerUpSimplicityCallouts[${si}].callout`, { minLength: 1 });
      }
      if (rec.quoteRequiredAlternatives !== undefined) {
        if (!Array.isArray(rec.quoteRequiredAlternatives)) fail(`${cp}.recommendation.quoteRequiredAlternatives invalid.`);
        for (let qi = 0; qi < rec.quoteRequiredAlternatives.length; qi++) {
          const qa = rec.quoteRequiredAlternatives[qi];
          assertKeys(qa, ['candidateId', 'target', 'status', 'billingUnit', 'breakEvenPerUnitUsd', 'guidance'], new Set(['candidateId', 'target', 'status', 'billingUnit', 'breakEvenPerUnitUsd', 'guidance']), `${cp}.recommendation.quoteRequiredAlternatives[${qi}]`);
          assertStr(qa.candidateId, `${cp}.recommendation.quoteRequiredAlternatives[${qi}].candidateId`, { minLength: 1 });
          if (!WP_TARGET_IDS.has(qa.target)) fail(`${cp}.recommendation.quoteRequiredAlternatives[${qi}].target invalid.`);
          if (qa.status !== 'partial-quote-required') fail(`${cp}.recommendation.quoteRequiredAlternatives[${qi}].status invalid.`);
          assertStr(qa.billingUnit, `${cp}.recommendation.quoteRequiredAlternatives[${qi}].billingUnit`, { minLength: 1 });
          assertNumOrNull(qa.breakEvenPerUnitUsd, `${cp}.recommendation.quoteRequiredAlternatives[${qi}].breakEvenPerUnitUsd`, 0);
          assertStr(qa.guidance, `${cp}.recommendation.quoteRequiredAlternatives[${qi}].guidance`, { minLength: 1 });
        }
      }

      validateHandoff(c.handoff, `${cp}.handoff`);

      let primaryCand = null;
      if (rec.primaryCandidateId !== null) {
        if (!candidateById.has(rec.primaryCandidateId)) {
          fail(`${cp}.recommendation.primaryCandidateId "${rec.primaryCandidateId}" does not match any candidate in cohort[${ci}].candidates.`);
        }
        primaryCand = candidateById.get(rec.primaryCandidateId);
      }
      if (c.handoff.type === 'deploy-config-seed') {
        if (!primaryCand) {
          fail(`${cp}.handoff deploy-config-seed requires a matching non-null primaryCandidateId.`);
        }
        if (!WP_IAAS_TARGETS.has(primaryCand.target)) {
          fail(`${cp}.handoff deploy-config-seed requires an Azure IaaS primary candidate target, got "${primaryCand.target}".`);
        }
        if (c.handoff.target !== undefined && c.handoff.target !== primaryCand.target) {
          fail(`${cp}.handoff.target "${c.handoff.target}" does not match primary candidate target "${primaryCand.target}".`);
        }
        if (c.handoff.vmSku !== undefined && c.handoff.vmSku !== null && primaryCand.sizing && primaryCand.sizing.sku && c.handoff.vmSku !== primaryCand.sizing.sku) {
          fail(`${cp}.handoff.vmSku "${c.handoff.vmSku}" does not match primary candidate sizing.sku "${primaryCand.sizing.sku}".`);
        }
        if (c.handoff.hostCount !== undefined && c.handoff.hostCount !== null && primaryCand.sizing && primaryCand.sizing.hosts !== undefined && c.handoff.hostCount !== primaryCand.sizing.hosts) {
          fail(`${cp}.handoff.hostCount ${c.handoff.hostCount} does not match primary candidate sizing.hosts ${primaryCand.sizing.hosts}.`);
        }
        if (c.handoff.cloudEnvironment !== undefined && c.handoff.cloudEnvironment !== plan.cloudEnvironment) {
          fail(`${cp}.handoff.cloudEnvironment "${c.handoff.cloudEnvironment}" does not match plan.cloudEnvironment "${plan.cloudEnvironment}".`);
        }
        if (c.handoff.region !== undefined && c.handoff.region !== plan.region) {
          fail(`${cp}.handoff.region "${c.handoff.region}" does not match plan.region "${plan.region}".`);
        }
      } else if (c.handoff.type === 'byo-deployer-handoff/v1') {
        if (primaryCand && c.handoff.target !== primaryCand.target) {
          fail(`${cp}.handoff.target "${c.handoff.target}" does not match primary candidate target "${primaryCand.target}".`);
        }
        if (c.handoff.cloudEnvironment !== plan.cloudEnvironment) {
          fail(`${cp}.handoff.cloudEnvironment "${c.handoff.cloudEnvironment}" does not match plan.cloudEnvironment "${plan.cloudEnvironment}".`);
        }
      } else if (c.handoff.schema === 'win365-handoff/v1') {
        if (primaryCand && primaryCand.target !== `win365-${c.handoff.edition}`) {
          fail(`${cp}.handoff win365 edition "${c.handoff.edition}" does not match primary candidate target "${primaryCand.target}".`);
        }
      } else if (c.handoff.type === 'retain-local') {
        if (primaryCand && primaryCand.target !== 'retain-physical-pc') {
          fail(`${cp}.handoff retain-local does not match primary candidate target "${primaryCand.target}".`);
        }
      }
    }
    resolvePlanCloudKey(plan);
    return true;
  }

  function resolvePlanCloudKey(plan, opts) {
    const o = opts || {};
    if (!plan || typeof plan !== 'object') {
      throw new WorkloadPlanError('Workload plan object is required to resolve cloud environment.');
    }
    const env = String(plan.cloudEnvironment || '').toLowerCase();
    const region = String(plan.region || '');
    const isUsGovRegion = WP_USGOV_REGION_RE.test(region);

    if (o.gccTopology !== undefined && o.gccTopology !== null && o.gccTopology !== 'gcc-fedramp' && o.gccTopology !== 'gcc-gov') {
      throw new WorkloadPlanError(`Invalid opts.gccTopology "${String(o.gccTopology)}".`);
    }

    const win365Topologies = new Set();
    for (const c of (Array.isArray(plan.cohorts) ? plan.cohorts : [])) {
      const h = c && c.handoff;
      if (!h || typeof h !== 'object') continue;
      if (h.schema === 'win365-handoff/v1' && typeof h.cloudTopology === 'string') {
        win365Topologies.add(h.cloudTopology);
      }
      if (h.type === 'deploy-config-seed' && typeof h.region === 'string' && h.region.length > 0) {
        if (WP_USGOV_REGION_RE.test(h.region) !== isUsGovRegion) {
          throw new WorkloadPlanError(`Cloud topology mismatch between plan region "${region}" and handoff region "${h.region}".`);
        }
      }
    }
    if (win365Topologies.size > 1) {
      throw new WorkloadPlanError(`Conflicting win365 handoff cloudTopology values: ${[...win365Topologies].join(', ')}.`);
    }
    const win365Topology = win365Topologies.size === 1 ? [...win365Topologies][0] : null;

    if (env === 'commercial') {
      if (isUsGovRegion) {
        throw new WorkloadPlanError(`Commercial plan cannot target US Gov region "${region}".`);
      }
      if (win365Topology && win365Topology !== 'commercial-global') {
        throw new WorkloadPlanError(`Commercial plan cannot carry win365 cloudTopology "${win365Topology}".`);
      }
      return 'commercial';
    }
    if (env === 'gcch' || env === 'dod' || env === 'ussec' || env === 'usnat') {
      if (region && !isUsGovRegion) {
        throw new WorkloadPlanError(`Sovereign "${env}" plan cannot target commercial region "${region}".`);
      }
      return 'usgov';
    }
    if (env === 'gcc') {
      if (win365Topology && win365Topology !== 'gcc-gov' && win365Topology !== 'gcc-fedramp') {
        throw new WorkloadPlanError(`GCC plan cannot carry win365 cloudTopology "${win365Topology}".`);
      }
      const topologyFromRegion = isUsGovRegion ? 'gcc-gov' : 'gcc-fedramp';
      if (win365Topology && win365Topology !== topologyFromRegion) {
        throw new WorkloadPlanError(`GCC topology mismatch between win365 handoff cloudTopology "${win365Topology}" and region "${region}".`);
      }
      if (o.gccTopology && o.gccTopology !== topologyFromRegion) {
        throw new WorkloadPlanError(`GCC topology mismatch between opts.gccTopology "${o.gccTopology}" and plan region "${region}".`);
      }
      return isUsGovRegion ? 'usgov' : 'commercial';
    }
    throw new WorkloadPlanError(`Unsupported cloudEnvironment "${String(plan.cloudEnvironment)}".`);
  }

  function inspectWorkloadPlanRegion(rawText, opts) {
    const o = opts || {};
    const maxBytes = typeof o.maxJsonBytes === 'number' ? o.maxJsonBytes : MAX_JSON_BYTES;
    const maxDepth = typeof o.maxJsonDepth === 'number' ? o.maxJsonDepth : MAX_JSON_DEPTH;

    let text;
    if (rawText instanceof Uint8Array || rawText instanceof ArrayBuffer) {
      const u8 = rawText instanceof ArrayBuffer ? new Uint8Array(rawText) : rawText;
      if (u8.length > maxBytes) {
        throw new BoundedJsonError(`JSON payload size ${u8.length} exceeds maxJsonBytes=${maxBytes}.`);
      }
      if (u8.length >= 3 && u8[0] === 0xef && u8[1] === 0xbb && u8[2] === 0xbf) {
        throw new BoundedJsonError('UTF-8 BOM rejected in workload plan payload.');
      }
      text = utf8DecodeStrict(u8);
    } else if (typeof rawText === 'string') {
      if (rawText.charCodeAt(0) === 0xfeff) {
        throw new BoundedJsonError('UTF-8 BOM rejected in workload plan payload.');
      }
      text = rawText;
    } else {
      throw new BoundedJsonError('Workload plan input must be a UTF-8 JSON string or Uint8Array.');
    }

    if (utf8Bytes(text) > maxBytes) {
      throw new BoundedJsonError(`JSON payload size exceeds maxJsonBytes=${maxBytes}.`);
    }

    let plan;
    try {
      plan = parseJsonSafe(text, {
        maxBytes,
        maxDepth,
        rejectBom: true,
        rejectSmuggling: true,
      });
    } catch (err) {
      throw new BoundedJsonError(err.message);
    }
    if (!plan || typeof plan !== 'object' || Array.isArray(plan)) {
      throw new WorkloadPlanError('Workload plan must be a JSON object.');
    }
    if (!WP_CLOUD_ENVS.has(plan.cloudEnvironment)) {
      throw new WorkloadPlanError('avd-workload-plan/v1 schema violation: $.cloudEnvironment invalid.');
    }
    if (typeof plan.region !== 'string' || !WP_REGION_RE.test(plan.region)) {
      throw new WorkloadPlanError('avd-workload-plan/v1 schema violation: $.region failed pattern check.');
    }
    const cloudKey = resolvePlanCloudKey(plan, o);
    return {
      cloudEnvironment: plan.cloudEnvironment,
      cloudKey,
      region: plan.region,
      regionKey: `${cloudKey}:${plan.region}`,
    };
  }

  function projectRegionDataToRetailSnapshot(retailPrices, regionData, cloudKey, region, opts) {
    if (!retailPrices || !Array.isArray(retailPrices.items)) {
      throw new CatalogIntegrityError('Verified federalavd-retail-prices/v1 snapshot is required for regional projection.');
    }
    const o = opts || {};
    const requestedMeter = o.computeMeterName === 'windowsPaygHourly'
      ? 'windowsPaygHourly'
      : (o.computeMeterName === 'ahbHourly' ? 'ahbHourly' : null);
    const regionLower = String(region || '').toLowerCase();
    const baseItems = retailPrices.items
      .filter((it) => (
        it
        && !WP_FORBIDDEN_FOR_PRE.has(`${String(it.meterKey || '').split(':')[0]}:`)
        && it.cloud === cloudKey
        && (String(it.region || '').toLowerCase() === regionLower || it.region === 'Global')
      ))
      .map((it) => ({ ...it }));
    const indexByKey = new Map();
    for (let i = 0; i < baseItems.length; i++) {
      const it = baseItems[i];
      indexByKey.set(`${it.cloud}|${it.region}|${it.meterKey}`, i);
    }
    const addIfMissing = (meterKey, unit, retailPrice) => {
      if (typeof retailPrice !== 'number' || !Number.isFinite(retailPrice)) return;
      if (WP_FORBIDDEN_FOR_PRE.has(`${String(meterKey).split(':')[0]}:`)) return;
      const key = `${cloudKey}|${region}|${meterKey}`;
      if (indexByKey.has(key)) return;
      indexByKey.set(key, baseItems.length);
      baseItems.push({ cloud: cloudKey, region, meterKey, unit, retailPrice });
    };
    const upsertItem = (meterKey, unit, retailPrice) => {
      if (typeof retailPrice !== 'number' || !Number.isFinite(retailPrice)) return;
      if (WP_FORBIDDEN_FOR_PRE.has(`${String(meterKey).split(':')[0]}:`)) return;
      const key = `${cloudKey}|${region}|${meterKey}`;
      if (indexByKey.has(key)) {
        baseItems[indexByKey.get(key)] = { cloud: cloudKey, region, meterKey, unit, retailPrice };
      } else {
        indexByKey.set(key, baseItems.length);
        baseItems.push({ cloud: cloudKey, region, meterKey, unit, retailPrice });
      }
    };
    const removeItem = (meterKey) => {
      const key = `${cloudKey}|${region}|${meterKey}`;
      if (!indexByKey.has(key)) return;
      const idx = indexByKey.get(key);
      baseItems[idx] = null;
      indexByKey.delete(key);
    };

    if (regionData && typeof regionData === 'object') {
      if (regionData.vms && typeof regionData.vms === 'object') {
        for (const [sku, spec] of Object.entries(regionData.vms)) {
          if (!spec || typeof spec !== 'object') continue;
          const ahb = spec.ahbHourly && typeof spec.ahbHourly.value === 'number' ? spec.ahbHourly.value : null;
          const payg = spec.windowsPaygHourly && typeof spec.windowsPaygHourly.value === 'number' ? spec.windowsPaygHourly.value : null;
          if (requestedMeter === 'windowsPaygHourly') {
            if (payg !== null) {
              upsertItem(`vm:${sku}`, '1 Hour', payg);
            } else {
              // Do not substitute a lower AHUB rate when windowsPaygHourly was explicitly requested.
              removeItem(`vm:${sku}`);
            }
          } else if (requestedMeter === 'ahbHourly') {
            if (ahb !== null) upsertItem(`vm:${sku}`, '1 Hour', ahb);
            else if (payg !== null) upsertItem(`vm:${sku}`, '1 Hour', payg);
          } else {
            addIfMissing(`vm:${sku}`, '1 Hour', ahb !== null ? ahb : payg);
          }
        }
      }
      if (regionData.osDisksMonthly && typeof regionData.osDisksMonthly === 'object') {
        for (const [diskKey, spec] of Object.entries(regionData.osDisksMonthly)) {
          if (spec && typeof spec.value === 'number') {
            addIfMissing(`disk:${diskKey}`, '1/Month', spec.value);
          }
        }
      }
      const filesVal = regionData.profileStorage
        && regionData.profileStorage.filesPremiumV1Lrs
        && regionData.profileStorage.filesPremiumV1Lrs.gibMonthUsd
        && regionData.profileStorage.filesPremiumV1Lrs.gibMonthUsd.value;
      if (typeof filesVal === 'number') {
        addIfMissing('files:Premium_LRS', cloudKey === 'usgov' ? '1 GiB/Month' : '1 GB/Month', filesVal);
      }
      if (regionData.networkAndStanding && typeof regionData.networkAndStanding === 'object') {
        const netMap = [
          ['natGatewayHourly', 'natGateway:Standard'],
          ['publicIpStaticHourly', 'publicIp:Static'],
          ['privateEndpointHourly', 'privateEndpoint:Standard'],
          ['firewallBasicHourly', 'firewall:Basic'],
          ['firewallStandardHourly', 'firewall:Standard'],
          ['firewallPremiumHourly', 'firewall:Premium'],
        ];
        for (const [srcKey, meterKey] of netMap) {
          const entry = regionData.networkAndStanding[srcKey];
          if (entry && typeof entry.value === 'number') {
            addIfMissing(meterKey, '1 Hour', entry.value);
          }
        }
      }
    }

    return {
      ...retailPrices,
      items: baseItems.filter(Boolean),
    };
  }

  function resolveEffectiveStaleStatus(plan, opts) {
    const o = opts || {};
    const meta = getWorkloadPlanMeta(plan);
    let clockStale = false;
    if (o.now && plan && plan.pricedAtUtc) {
      clockStale = checkCatalogFreshness(plan.pricedAtUtc, SAFE_LIMITS.snapshotWarnDays, o.now).stalePriceSnapshot;
    }
    return Boolean((plan && plan.stalePriceSnapshot) || (meta && meta.stalePriceSnapshot) || clockStale);
  }

  function resolveCatalogInputsForPlan(verifiedCatalogOrSlices, plan, opts) {
    const o = opts || {};
    if (!verifiedCatalogOrSlices || typeof verifiedCatalogOrSlices !== 'object') {
      throw new CatalogIntegrityError('Verified retail catalog or slice bundle is required before importing a workload plan.');
    }
    const cloudKey = resolvePlanCloudKey(plan, o);
    const expectedRegionKey = `${cloudKey}:${plan.region}`;
    let retailPrices = null;
    let regionData = null;
    let catalogPricedAt = null;
    let regionPricedAt = null;
    let catalogWarnDays = SAFE_LIMITS.snapshotWarnDays;

    if (verifiedCatalogOrSlices.schema === 'federalavd-retail-prices/v1') {
      retailPrices = verifiedCatalogOrSlices;
      catalogPricedAt = retailPrices.pricedAtUtc;
      catalogWarnDays = retailPrices.snapshotWarnDays !== undefined ? retailPrices.snapshotWarnDays : SAFE_LIMITS.snapshotWarnDays;
    } else if (verifiedCatalogOrSlices.schema === 'avd-pricing-catalog/v1') {
      const cat = verifiedCatalogOrSlices;
      catalogPricedAt = cat.pricedAtUtc;
      catalogWarnDays = cat.snapshotWarnDays !== undefined ? cat.snapshotWarnDays : SAFE_LIMITS.snapshotWarnDays;
      regionData = (cat.regions && cat.regions[expectedRegionKey]) || null;
      const meta = cat.deploySnapshotMeta || {};
      const items = Array.isArray(cat.deploySnapshotItems)
        ? cat.deploySnapshotItems.filter((it) => it && !WP_FORBIDDEN_FOR_PRE.has(`${String(it.meterKey || '').split(':')[0]}:`))
        : [];
      retailPrices = {
        schema: 'federalavd-retail-prices/v1',
        pricedAtUtc: String(meta.pricedAtUtc || cat.pricedAtUtc || ''),
        snapshotWarnDays: Number(meta.snapshotWarnDays !== undefined ? meta.snapshotWarnDays : catalogWarnDays),
        currencyCode: String(meta.currencyCode || cat.currencyCode || 'USD'),
        priceSource: String(meta.priceSource || 'retail-catalog-projection'),
        regionScope: Array.isArray(meta.regionScope) ? meta.regionScope : [plan.region],
        items,
      };
    } else {
      if (verifiedCatalogOrSlices.retailPrices && verifiedCatalogOrSlices.retailPrices.schema === 'federalavd-retail-prices/v1') {
        retailPrices = verifiedCatalogOrSlices.retailPrices;
        catalogPricedAt = retailPrices.pricedAtUtc;
        catalogWarnDays = retailPrices.snapshotWarnDays !== undefined ? retailPrices.snapshotWarnDays : SAFE_LIMITS.snapshotWarnDays;
      }
      if (verifiedCatalogOrSlices.regionSlice) {
        if (verifiedCatalogOrSlices.regionSlice.regionKey && verifiedCatalogOrSlices.regionSlice.regionKey !== expectedRegionKey) {
          throw new CatalogIntegrityError(`Region slice mismatch: expected "${expectedRegionKey}", got "${String(verifiedCatalogOrSlices.regionSlice.regionKey)}".`);
        }
        if (verifiedCatalogOrSlices.regionSlice.regionData) {
          regionData = verifiedCatalogOrSlices.regionSlice.regionData;
          regionPricedAt = verifiedCatalogOrSlices.regionSlice.pricedAtUtc || null;
          if (!catalogPricedAt && regionPricedAt) {
            catalogPricedAt = regionPricedAt;
          }
        }
      } else if (verifiedCatalogOrSlices.catalog && verifiedCatalogOrSlices.catalog.regions) {
        regionData = verifiedCatalogOrSlices.catalog.regions[expectedRegionKey] || null;
      }
    }

    if (!retailPrices || !Array.isArray(retailPrices.items)) {
      throw new CatalogIntegrityError('Verified federalavd-retail-prices/v1 snapshot is required to recompute Step 2 ceiling.');
    }

    const expectedCatalogSha256 = o.expectedCatalogSha256
      || verifiedCatalogOrSlices.catalogSha256
      || verifiedCatalogOrSlices.CATALOG_SHA256
      || (verifiedCatalogOrSlices.pin && verifiedCatalogOrSlices.pin.CATALOG_SHA256)
      || (verifiedCatalogOrSlices.regionSlice && verifiedCatalogOrSlices.regionSlice._catalogSha256)
      || (verifiedCatalogOrSlices.retailPrices && verifiedCatalogOrSlices.retailPrices._catalogSha256)
      || verifiedCatalogOrSlices._catalogSha256
      || (verifiedCatalogOrSlices.catalog && verifiedCatalogOrSlices.catalog._catalogSha256)
      || null;

    if (typeof expectedCatalogSha256 !== 'string' || !SHA256_PREFIXED_RE.test(expectedCatalogSha256)) {
      throw new CatalogIntegrityError('Pinned catalog SHA-256 digest is required to verify workload plan provenance.');
    }
    if (String(plan.pricingCatalogSha256 || '').toLowerCase() !== expectedCatalogSha256.toLowerCase()) {
      throw new CatalogIntegrityError(`Workload plan pricingCatalogSha256 mismatch: expected ${expectedCatalogSha256.toLowerCase()}, got ${String(plan.pricingCatalogSha256)}.`);
    }
    if (!regionData) {
      throw new CatalogIntegrityError(`No verified region catalog slice available for "${expectedRegionKey}".`);
    }

    return { retailPrices, regionData, cloudKey, catalogPricedAt, regionPricedAt, catalogWarnDays };
  }

  function lookupVerifiedHourlyRate(sku, meterName, regionData, retailPrices, cloudKey, region) {
    if (regionData && regionData.vms && Object.prototype.hasOwnProperty.call(regionData.vms, sku)) {
      const spec = regionData.vms[sku];
      const key = meterName === 'ahbHourly' ? 'ahbHourly' : 'windowsPaygHourly';
      if (spec && spec[key] && typeof spec[key].value === 'number') {
        return spec[key].value;
      }
      return null;
    }
    // Only use an exact cloud+region match from the retail-prices snapshot (never another region).
    if (retailPrices && Array.isArray(retailPrices.items)) {
      const hit = retailPrices.items.find((i) => i.cloud === cloudKey && i.region === region && i.meterKey === `vm:${sku}`);
      if (hit && typeof hit.retailPrice === 'number') return hit.retailPrice;
    }
    return null;
  }

  function mapWorkloadCohortToDeploySeed(plan, cohort, opts) {
    const o = opts || {};
    const cloud = resolvePlanCloudKey(plan, o);
    const handoff = cohort.handoff || {};
    const primaryId = cohort.recommendation ? cohort.recommendation.primaryCandidateId : null;
    const primaryCand = primaryId !== null
      ? (cohort.candidates || []).find((c) => c.candidateId === primaryId)
      : null;
    if (!primaryCand) {
      throw new WorkloadPlanError(`Cannot map cohort "${cohort.cohortId || 'unknown'}" to deploy seed: primaryCandidateId "${String(primaryId)}" does not match any candidate.`);
    }
    const sizing = primaryCand.sizing || {};
    const osDisk = primaryCand.osDisk || {};
    const sku = handoff.vmSku || sizing.sku || 'Standard_D4ads_v5';
    const hostCount = handoff.hostCount !== undefined && handoff.hostCount !== null
      ? Math.max(1, Number(handoff.hostCount))
      : Math.max(1, Number(sizing.hosts || 1));
    const rawDiskSku = handoff.osDiskSku || osDisk.sku || 'Premium_LRS';
    const diskSku = ['Premium_LRS', 'StandardSSD_LRS', 'Standard_LRS'].includes(rawDiskSku) ? rawDiskSku : 'Premium_LRS';
    const dp = plan.designPhilosophy || {};
    const defaultRouting = ['nat', 'nva', 'default'].includes(dp.defaultRouting) ? dp.defaultRouting : 'nat';
    return {
      path: o.path || 'standard',
      cloud,
      location: handoff.region || plan.region || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2'),
      virtualMachineSize: sku,
      sessionHostCount: hostCount,
      diskSku,
      defaultRouting,
      nvaIpAddress: defaultRouting === 'nva' ? (o.nvaIpAddress || undefined) : undefined,
      isLab: o.isLab !== undefined ? Boolean(o.isLab) : true,
      enableMonitoring: o.enableMonitoring !== undefined ? Boolean(o.enableMonitoring) : false,
      deployFSLogixStorage: true,
      storageBackend: o.storageBackend || 'azureFiles',
      ...(o.horizonDays !== undefined ? { horizonDays: o.horizonDays } : {}),
      ...(o.horizonHours !== undefined ? { horizonHours: o.horizonHours } : {}),
      ...(o.unknownCeilings ? { unknownCeilings: o.unknownCeilings } : {}),
    };
  }

  function parseWorkloadPlan(rawText, verifiedCatalogOrSlices, opts) {
    const o = opts || {};
    const maxBytes = typeof o.maxJsonBytes === 'number' ? o.maxJsonBytes : MAX_JSON_BYTES;
    const maxDepth = typeof o.maxJsonDepth === 'number' ? o.maxJsonDepth : MAX_JSON_DEPTH;

    let text;
    if (rawText instanceof Uint8Array || rawText instanceof ArrayBuffer) {
      const u8 = rawText instanceof ArrayBuffer ? new Uint8Array(rawText) : rawText;
      if (u8.length > maxBytes) {
        throw new BoundedJsonError(`JSON payload size ${u8.length} exceeds maxJsonBytes=${maxBytes}.`);
      }
      if (u8.length >= 3 && u8[0] === 0xef && u8[1] === 0xbb && u8[2] === 0xbf) {
        throw new BoundedJsonError('UTF-8 BOM rejected in workload plan payload.');
      }
      text = utf8DecodeStrict(u8);
    } else if (typeof rawText === 'string') {
      if (rawText.charCodeAt(0) === 0xfeff) {
        throw new BoundedJsonError('UTF-8 BOM rejected in workload plan payload.');
      }
      text = rawText;
    } else {
      throw new BoundedJsonError('Workload plan input must be a UTF-8 JSON string or Uint8Array.');
    }

    if (utf8Bytes(text) > maxBytes) {
      throw new BoundedJsonError(`JSON payload size exceeds maxJsonBytes=${maxBytes}.`);
    }

    let plan;
    try {
      plan = parseJsonSafe(text, {
        maxBytes,
        maxDepth,
        rejectBom: true,
        rejectSmuggling: true,
      });
    } catch (err) {
      throw new BoundedJsonError(err.message);
    }

    validateWorkloadPlanSchema(plan);

    const expectedFp = computePlanFingerprint(plan);
    if (plan.planFingerprint !== expectedFp) {
      throw new WorkloadPlanError(`Workload plan planFingerprint mismatch: expected ${expectedFp}, got ${plan.planFingerprint}.`);
    }

    const customOverrides = plan.customOverridesApplied === true || plan.exportable === false;
    if (customOverrides && plan.exportMode === 'public-redacted' && hasExactOverrideDollars(plan)) {
      throw new OverrideEgressError('Imported workload plan violates override-egress guard: exact dollar fields forbidden when customOverridesApplied=true or exportable=false in public-redacted mode.');
    }
    if (plan.exportMode === 'public-redacted') {
      scanPlanForPii(plan, '$');
    }

    const { retailPrices, regionData, cloudKey, catalogPricedAt, regionPricedAt, catalogWarnDays } = resolveCatalogInputsForPlan(verifiedCatalogOrSlices, plan, o);

    const planFreshness = checkCatalogFreshness(plan.pricedAtUtc, catalogWarnDays, o.now);
    const catalogFreshness = catalogPricedAt
      ? checkCatalogFreshness(catalogPricedAt, catalogWarnDays, o.now)
      : planFreshness;
    const regionFreshness = regionPricedAt
      ? checkCatalogFreshness(regionPricedAt, catalogWarnDays, o.now)
      : catalogFreshness;
    const isStale = Boolean(
      plan.stalePriceSnapshot
      || planFreshness.stalePriceSnapshot
      || catalogFreshness.stalePriceSnapshot
      || regionFreshness.stalePriceSnapshot
    );
    const warnings = [];
    if (isStale) {
      warnings.push('stale_price_snapshot');
    }

    let sumPrimaryTcos = 0;
    let hasAllPrimaryTcos = true;
    const recomputedEstimates = [];

    for (let ci = 0; ci < plan.cohorts.length; ci++) {
      const cohort = plan.cohorts[ci];
      const primaryId = cohort.recommendation ? cohort.recommendation.primaryCandidateId : null;
      let primaryTco = null;

      for (const cand of (cohort.candidates || [])) {
        const cm = cand.costModels;
        const cb = cand.costBreakdown;
        const sizing = cand.sizing || {};
        const sched = cand.autoscaleSchedule;
        const sku = sizing.sku || (
          ['avd-pooled', 'avd-personal', 'avd-remoteapp'].includes(cand.target)
          && typeof cand.candidateId === 'string'
          && cand.candidateId.includes(':')
            ? cand.candidateId.split(':')[1]
            : null
        );
        const paygRow = cm && cm.models ? cm.models.payg : null;
        const meterName = (cm && cm.computeMeterName) || (cb && cb.computeMeterName) || 'windowsPaygHourly';
        const assertsPaygPriced = cand.status === 'priced' || Boolean(
          paygRow && (
            paygRow.status === 'priced'
            || typeof paygRow.monthlyUsd === 'number'
            || typeof paygRow.effectiveHourlyUsd === 'number'
          )
        );

        const isIaaSTarget = ['avd-pooled', 'avd-personal', 'avd-remoteapp'].includes(cand.target);
        const hasPricedCommitment = Boolean(cm && cm.models && ['sp1y', 'sp3y', 'ri1y', 'ri3y'].some((rowKey) => {
          const row = cm.models[rowKey];
          return Boolean(row && (row.status === 'priced' || typeof row.monthlyUsd === 'number' || typeof row.commitmentHourlyUsd === 'number'));
        }));
        const assertsAnyComputePriced = assertsPaygPriced || hasPricedCommitment;

        if (!customOverrides && isIaaSTarget && assertsAnyComputePriced) {
          if (!sku || !regionData || !regionData.vms || !Object.prototype.hasOwnProperty.call(regionData.vms, sku)) {
            throw new WorkloadPlanError(`Forged priced meter: candidate "${cand.candidateId}" on cohort[${ci}] asserts priced IaaS SKU "${sku || 'unknown'}", which is absent from the verified region catalog for "${cloudKey}:${plan.region}".`);
          }
        }

        if (!customOverrides && cm && cm.models) {
          for (const rowKey of ['payg', 'sp1y', 'sp3y', 'ri1y', 'ri3y']) {
            const row = cm.models[rowKey];
            if (!row || row.status === 'priced') continue;
            for (const costField of ['effectiveHourlyUsd', 'commitmentHourlyUsd', 'monthlyUsd', 'annualUsd', 'partialMinActiveCommitmentMonthlyUsd']) {
              if (typeof row[costField] === 'number') {
                throw new WorkloadPlanError(`Forged cost model row: candidate "${cand.candidateId}" on cohort[${ci}] has non-priced status "${row.status}" with numeric "${costField}" on "${rowKey}".`);
              }
            }
          }
        }

        if (!customOverrides && sku && regionData && regionData.vms && Object.prototype.hasOwnProperty.call(regionData.vms, sku)) {
          const vmSpec = regionData.vms[sku];
          if (assertsPaygPriced) {
            const meterKey = meterName === 'ahbHourly' ? 'ahbHourly' : 'windowsPaygHourly';
            const meterObj = vmSpec && vmSpec[meterKey];
            const fallbackRate = lookupVerifiedHourlyRate(sku, meterName, regionData, retailPrices, cloudKey, plan.region);
            if (fallbackRate === null && (!meterObj || typeof meterObj.value !== 'number')) {
              throw new WorkloadPlanError(`Forged priced meter: candidate "${cand.candidateId}" on cohort[${ci}] asserts priced "${meterKey}" for "${sku}", which is "${(meterObj && meterObj.status) || 'unavailable'}" in the verified region catalog.`);
            }
          }
          if (cm && cm.models) {
            for (const [rowKey, specKey] of [['sp1y', 'sp1yHourly'], ['sp3y', 'sp3yHourly'], ['ri1y', 'ri1yTotal'], ['ri3y', 'ri3yTotal']]) {
              const row = cm.models[rowKey];
              if (row && (row.status === 'priced' || typeof row.monthlyUsd === 'number' || typeof row.commitmentHourlyUsd === 'number')) {
                const cObj = vmSpec && vmSpec[specKey];
                if (!cObj || typeof cObj.value !== 'number') {
                  throw new WorkloadPlanError(`Forged priced meter: candidate "${cand.candidateId}" on cohort[${ci}] asserts priced "${rowKey}" ("${specKey}"), which is "${(cObj && cObj.status) || 'unavailable'}" in the verified region catalog.`);
                }
              }
            }
          }
        }

        if (!customOverrides && sku && paygRow && assertsPaygPriced) {
          const verifiedRate = lookupVerifiedHourlyRate(sku, cm.computeMeterName, regionData, retailPrices, cloudKey, plan.region);
          if (verifiedRate !== null) {
            if (typeof paygRow.effectiveHourlyUsd === 'number' && paygRow.effectiveHourlyUsd + 0.0001 < roundUnitHour(verifiedRate)) {
              throw new WorkloadPlanError(`Forged lower hourly rate detected on cohort[${ci}] candidate "${cand.candidateId}": ${paygRow.effectiveHourlyUsd} < ${roundUnitHour(verifiedRate)}.`);
            }
            if (sched && typeof sched.activeHostHours === 'number' && typeof paygRow.monthlyUsd === 'number') {
              const minExpectedCompute = roundUsd(verifiedRate * sched.activeHostHours);
              if (paygRow.monthlyUsd + 0.02 < minExpectedCompute) {
                throw new WorkloadPlanError(`Forged lower compute ceiling detected on cohort[${ci}] candidate "${cand.candidateId}": ${paygRow.monthlyUsd} < ${minExpectedCompute}.`);
              }
            }
          }
        }

        if (!customOverrides && cb && typeof cb.compute === 'number' && paygRow && typeof paygRow.monthlyUsd === 'number') {
          if (cb.compute + 0.02 < paygRow.monthlyUsd) {
            throw new WorkloadPlanError(`Forged lower costBreakdown.compute on cohort[${ci}] candidate "${cand.candidateId}": ${cb.compute} < ${paygRow.monthlyUsd}.`);
          }
        }

        if (!customOverrides && typeof cand.recurringMonthlyTco === 'number' && cb) {
          const minSum = (cb.compute || 0) + (cb.osDisk || 0) + (cb.profileStorage || 0) + (cb.backup || 0) + (cb.licensingDelta || 0) + (cb.externalUserAccess || 0);
          if (cand.recurringMonthlyTco + 0.02 < minSum) {
            throw new WorkloadPlanError(`Forged lower recurringMonthlyTco on cohort[${ci}] candidate "${cand.candidateId}": ${cand.recurringMonthlyTco} < ${roundUsd(minSum)}.`);
          }
        }

        if (cand.candidateId === primaryId) {
          if (typeof cand.recurringMonthlyTco === 'number') primaryTco = cand.recurringMonthlyTco;
        }
      }

      if (primaryTco !== null) sumPrimaryTcos += primaryTco;
      else if (primaryId !== null) hasAllPrimaryTcos = false;

      if (cohort.handoff && cohort.handoff.type === 'deploy-config-seed') {
        const primaryCand = primaryId !== null ? (cohort.candidates || []).find((c) => c.candidateId === primaryId) : null;
        const cohortMeter = (primaryCand && primaryCand.costModels && primaryCand.costModels.computeMeterName)
          || (primaryCand && primaryCand.costBreakdown && primaryCand.costBreakdown.computeMeterName)
          || (plan.designPhilosophy && plan.designPhilosophy.ahubEligibleAttested === true ? 'ahbHourly' : 'windowsPaygHourly');
        const cohortRetailPrices = projectRegionDataToRetailSnapshot(retailPrices, regionData, cloudKey, plan.region, { computeMeterName: cohortMeter });
        const seedCfg = mapWorkloadCohortToDeploySeed(plan, cohort, o);
        const est = estimateCost(seedCfg, cohortRetailPrices, {
          now: o.now,
          unknownCeilings: o.unknownCeilings,
          informedConsentChecked: o.informedConsentChecked,
        });
        recomputedEstimates.push({
          cohortId: cohort.cohortId || `cohort-${ci}`,
          computeMeterName: cohortMeter,
          seedConfig: seedCfg,
          estimate: est,
        });
      }
    }

    if (!customOverrides && plan.estateSummary && typeof plan.estateSummary.pricedCompleteTotalUsd === 'number' && hasAllPrimaryTcos) {
      if (plan.estateSummary.pricedCompleteTotalUsd + 0.02 < roundUsd(sumPrimaryTcos)) {
        throw new WorkloadPlanError(`Forged lower estateSummary.pricedCompleteTotalUsd (${plan.estateSummary.pricedCompleteTotalUsd}) < cohort sum (${roundUsd(sumPrimaryTcos)}).`);
      }
    }

    const totalRecomputedCeilingUsd = recomputedEstimates.reduce((acc, item) => acc + item.estimate.totalCeilingUsd, 0);
    if (o.assertedCeilingUsd !== undefined && o.assertedCeilingUsd !== null) {
      const asserted = Number(o.assertedCeilingUsd);
      if (!Number.isFinite(asserted) || asserted + 0.02 < roundUsd(totalRecomputedCeilingUsd)) {
        throw new WorkloadPlanError(`Imported workload plan asserts lower Step 2 ceiling ($${asserted}) than verified catalog recomputation ($${roundUsd(totalRecomputedCeilingUsd)}).`);
      }
    }

    const meta = Object.freeze({
      planFingerprint: plan.planFingerprint,
      customOverridesApplied: plan.customOverridesApplied,
      exportable: plan.exportable,
      exportMode: plan.exportMode,
      stalePriceSnapshot: isStale,
      pricingGuardStatus: isStale ? 'unknown' : 'priced',
      warnings,
      recomputedEstimates,
      recomputedCeilingUsd: roundUsd(totalRecomputedCeilingUsd),
    });
    Object.defineProperty(plan, '_workloadPlanMeta', { value: meta, enumerable: false });
    return plan;
  }

  function getWorkloadPlanMeta(plan) {
    return (plan && plan._workloadPlanMeta) || null;
  }

  function exportWorkloadPlanPublic(plan, opts) {
    if (!plan || typeof plan !== 'object') {
      throw new WorkloadPlanError('Workload plan object is required.');
    }
    if (plan.exportMode === 'local-attach') {
      throw new OverrideEgressError('Refusing public export of local-attach workload plan.');
    }
    const effectiveStale = resolveEffectiveStaleStatus(plan, opts);
    let out = deepClonePlain(plan);
    if (out.customOverridesApplied === true || out.exportable === false) {
      out = stripOverrideDollars(out);
    }
    if (effectiveStale && !out.stalePriceSnapshot) {
      out.stalePriceSnapshot = true;
      out.planFingerprint = computePlanFingerprint(out);
    }
    return enforceExportPolicy(out, 'public-redacted');
  }

  function escapeMarkdownText(raw) {
    return stripAnsiAndControls(String(raw === undefined || raw === null ? '' : raw))
      .replace(/\\/g, '\\\\')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\[/g, '\\[')
      .replace(/\]/g, '\\]');
  }

  function formatSafeMarkdownLink(label, url) {
    const safeUrl = String(url || '').trim();
    if (!/^https:\/\/[^\s<>()]+$/i.test(safeUrl)) {
      throw new WorkloadPlanError(`Refusing non-HTTPS or unsafe Markdown link URL: ${safeUrl}`);
    }
    return `[${escapeMarkdownText(label)}](${safeUrl})`;
  }

  function buildWorkloadPlanMarkdown(plan, opts) {
    const o = opts || {};
    if (!plan || typeof plan !== 'object') {
      throw new WorkloadPlanError('Workload plan object is required.');
    }
    if (plan.exportMode === 'local-attach' && o.allowLocalAttach !== true) {
      throw new OverrideEgressError('Refusing public Markdown export of local-attach workload plan.');
    }
    const omitDollars = plan.customOverridesApplied === true || plan.exportable === false;
    const effectiveStale = resolveEffectiveStaleStatus(plan, o);
    const fmtDollar = (val) => {
      if (omitDollars) return '[omitted: local-override]';
      return typeof val === 'number' ? `$${val.toFixed(2)}` : 'n/a';
    };

    const lines = [
      '# AVD Workload Plan Summary',
      '',
      `- Schema: \`${escapeMarkdownText(plan.schema)}\``,
      `- Export Mode: \`${escapeMarkdownText(plan.exportMode)}\``,
      `- Cloud / Region: \`${escapeMarkdownText(plan.cloudEnvironment)}\` / \`${escapeMarkdownText(plan.region)}\``,
      `- Pricing Basis: \`${escapeMarkdownText(plan.pricingBasis)}\``,
      `- Custom Overrides Applied: \`${String(Boolean(plan.customOverridesApplied))}\``,
      `- Stale Price Snapshot: \`${String(effectiveStale)}\``,
      `- Suppressed Small Cohorts (k < 10): \`${String(Boolean(plan.hasSuppressedSmallCohorts))}\``,
      `- Plan Fingerprint: \`${escapeMarkdownText(plan.planFingerprint)}\``,
    ];
    if (effectiveStale) {
      lines.push('- Warning: `stale_price_snapshot` (pricing guard failed closed to `unknown`; refresh catalog before production decisions).');
    }
    if (omitDollars) {
      lines.push('- Override Notice: `customOverridesApplied=true` (`exportable=false`); exact override-derived dollar figures are omitted.');
    }
    lines.push('', '## Cohorts', '', '| Cohort ID | Persona | Primary Candidate | Status | Monthly TCO |', '|---|---|---|---|---:|');
    for (const c of (plan.cohorts || [])) {
      const recId = c.recommendation ? c.recommendation.primaryCandidateId : null;
      const cand = recId !== null ? ((c.candidates || []).find((x) => x.candidateId === recId) || null) : null;
      const tcoText = cand ? fmtDollar(cand.recurringMonthlyTco) : 'n/a';
      lines.push(
        `| ${escapeMarkdownText(c.cohortId || 'cohort')} | ${escapeMarkdownText(c.personaId)} | ${escapeMarkdownText(recId || 'none')} | ${escapeMarkdownText(c.recommendation ? c.recommendation.primaryStatus : 'unknown')} | ${escapeMarkdownText(tcoText)} |`
      );
    }
    lines.push('', `Reference: ${formatSafeMarkdownLink('Microsoft Learn AVD Documentation', 'https://learn.microsoft.com/en-us/azure/virtual-desktop/')}`);
    return `${lines.join('\n')}\n`;
  }

  function buildWorkloadPlanCsv(plan, opts) {
    const o = opts || {};
    if (!plan || typeof plan !== 'object') {
      throw new WorkloadPlanError('Workload plan object is required.');
    }
    if (plan.exportMode === 'local-attach' && o.allowLocalAttach !== true) {
      throw new OverrideEgressError('Refusing public CSV export of local-attach workload plan.');
    }
    const omitDollars = plan.customOverridesApplied === true || plan.exportable === false;
    const effectiveStale = resolveEffectiveStaleStatus(plan, o);
    const rows = [
      ['CohortId', 'PersonaId', 'PrimaryCandidateId', 'Target', 'Status', 'Sku', 'Hosts', 'MonthlyTcoUsd', 'CustomOverridesApplied', 'StalePriceSnapshot'],
    ];
    for (const c of (plan.cohorts || [])) {
      const recId = c.recommendation ? c.recommendation.primaryCandidateId : null;
      const cand = recId !== null ? ((c.candidates || []).find((x) => x.candidateId === recId) || {}) : {};
      const sz = cand.sizing || {};
      const tcoCell = omitDollars ? 'omitted-local-override' : (typeof cand.recurringMonthlyTco === 'number' ? String(cand.recurringMonthlyTco) : 'n/a');
      rows.push([
        c.cohortId || '',
        c.personaId || '',
        recId || '',
        cand.target || '',
        c.recommendation ? c.recommendation.primaryStatus : '',
        sz.sku || '',
        sz.hosts !== undefined ? String(sz.hosts) : '',
        tcoCell,
        String(Boolean(plan.customOverridesApplied)),
        String(effectiveStale),
      ]);
    }
    return `${rows.map((r) => r.map((cell) => neutralizeCsvCell(cell)).join(',')).join('\n')}\n`;
  }

  // =====================================================================
  // MissionLZ Platform/Hub Landing Zone helpers (ADR 0077, PR 3)
  // =====================================================================

  function getMlzDataOrThrow(overrideData) {
    const src = overrideData || MLZ_DATA;
    if (!src || !src.contract || src.contract.schema !== 'avdops-missionlz-contract/v1') {
      throw new Error('Missing or invalid missionlz-data.js (expected avdops-missionlz-contract/v1).');
    }
    return src;
  }

  function validateMissionLzConfig(config, opts) {
    const data = getMlzDataOrThrow(opts && opts.mlzData);
    const errors = [];
    if (!config || typeof config !== 'object' || Array.isArray(config)) {
      return { valid: false, errors: ['Config must be a JSON object.'] };
    }
    for (const secKey of MLZ_SECRET_PARAM_NAMES) {
      if (Object.prototype.hasOwnProperty.call(config, secKey)) {
        errors.push(`Forbidden plaintext secret key "${secKey}" in missionlz-config/v1.`);
      }
    }
    if (config.schema !== 'missionlz-config/v1') {
      errors.push(`Unsupported schema "${String(config.schema)}"; expected "missionlz-config/v1".`);
    }
    if (typeof config.missionLzRef !== 'string' || !PATTERNS.sha40.test(config.missionLzRef)) {
      errors.push('missionLzRef must be a 40-character commit SHA.');
    } else if (config.missionLzRef.toLowerCase() !== String(data.contract.pinnedSha40 || '').toLowerCase()) {
      errors.push(`missionLzRef "${config.missionLzRef}" does not match pinned SHA "${data.contract.pinnedSha40}".`);
    }
    if (config.cloud !== 'commercial' && config.cloud !== 'usgov') {
      errors.push(`Unsupported cloud "${String(config.cloud)}"; expected "commercial" or "usgov".`);
    }
    if (typeof config.location !== 'string' || !PATTERNS.region.test(config.location)) {
      errors.push('location must be a lowercase Azure region name.');
    }
    if (typeof config.tenantId !== 'string' || !PATTERNS.guid.test(config.tenantId)) {
      errors.push('tenantId must be a valid GUID.');
    }
    const approvedSet = new Set();
    if (!Array.isArray(config.approvedSubscriptions) || config.approvedSubscriptions.length < 1 || config.approvedSubscriptions.length > 50) {
      errors.push('approvedSubscriptions must contain 1..50 unique GUIDs.');
    } else {
      for (const s of config.approvedSubscriptions) {
        if (typeof s !== 'string' || !PATTERNS.guid.test(s)) {
          errors.push(`Invalid GUID in approvedSubscriptions: "${String(s)}".`);
        } else {
          const low = s.toLowerCase();
          if (approvedSet.has(low)) errors.push(`Duplicate GUID in approvedSubscriptions: "${s}".`);
          approvedSet.add(low);
        }
      }
    }
    const reqMultiSub = Boolean(opts && opts.topology === 'scca-multi-sub');
    for (const subKey of ['hubSubscriptionId', 'operationsSubscriptionId', 'sharedServicesSubscriptionId', 'identitySubscriptionId']) {
      const val = config[subKey];
      const isRequiredSub = subKey === 'hubSubscriptionId'
        || (reqMultiSub && (subKey === 'operationsSubscriptionId' || subKey === 'sharedServicesSubscriptionId' || (subKey === 'identitySubscriptionId' && config.deployIdentity === true)));
      if (!isRequiredSub && (val === undefined || val === null || val === '')) continue;
      if (typeof val !== 'string' || !PATTERNS.guid.test(val)) {
        errors.push(`${subKey} must be a valid GUID.`);
      } else if (approvedSet.size > 0 && !approvedSet.has(val.toLowerCase())) {
        errors.push(`${subKey} "${val}" must appear in approvedSubscriptions.`);
      }
    }
    if (typeof config.identifier !== 'string' || !MLZ_IDENTIFIER_RE.test(config.identifier)) {
      errors.push('identifier must be 1..5 lowercase alphanumeric characters (^[a-z0-9]{1,5}$).');
    }
    if (!MLZ_ENV_ABBR_SET.has(config.environmentAbbreviation)) {
      errors.push('environmentAbbreviation must be "dev", "test", or "prod".');
    }
    if (typeof config.isLab !== 'boolean') {
      errors.push('isLab must be a boolean.');
    }
    if (!MLZ_FW_SKUS.has(config.firewallSkuTier)) {
      errors.push('firewallSkuTier is required and must be "Standard" or "Premium".');
    }
    const idps = config.firewallIntrusionDetectionMode !== undefined ? config.firewallIntrusionDetectionMode : 'Off';
    if (!MLZ_IDPS_MODES.has(idps)) {
      errors.push('firewallIntrusionDetectionMode must be "Off", "Alert", or "Deny".');
    } else if (config.firewallSkuTier === 'Standard' && idps !== 'Off') {
      errors.push('firewallIntrusionDetectionMode must be "Off" when firewallSkuTier is "Standard".');
    }
    if (config.firewallThreatIntelMode !== undefined && !MLZ_TI_MODES.has(config.firewallThreatIntelMode)) {
      errors.push('firewallThreatIntelMode must be "Off", "Alert", or "Deny".');
    }
    if (config.policy !== undefined) {
      if (!MLZ_POLICY_VALUES.has(config.policy)) {
        errors.push(`Unsupported policy "${String(config.policy)}".`);
      } else if (config.policy === 'IL5' && config.cloud !== 'usgov') {
        errors.push('policy "IL5" is restricted to cloud "usgov".');
      }
    }
    if (config.enableAvdFirewallRules === true && config.enableProxy === false) {
      errors.push('enableAvdFirewallRules=true requires enableProxy=true.');
    }
    const hasHours = config.horizonHours !== undefined && config.horizonHours !== null;
    const hasDays = config.horizonDays !== undefined && config.horizonDays !== null;
    if (hasHours && hasDays) {
      errors.push('horizonHours and horizonDays are mutually exclusive.');
    }
    if (hasHours && (!Number.isInteger(config.horizonHours) || config.horizonHours < 1 || config.horizonHours > 336)) {
      errors.push('horizonHours must be an integer between 1 and 336.');
    }
    if (hasDays && (!Number.isInteger(config.horizonDays) || config.horizonDays < 1 || config.horizonDays > 14)) {
      errors.push('horizonDays must be an integer between 1 and 14.');
    }
    if (config.isLab === true) {
      if (config.environmentAbbreviation === 'prod') {
        errors.push('isLab=true requires environmentAbbreviation to be "dev" or "test" (not "prod").');
      }
      if (config.defenderSkuTier !== undefined && config.defenderSkuTier !== 'Free') {
        errors.push('isLab=true locks defenderSkuTier to "Free".');
      }
      if (typeof config.labRunId !== 'string' || !MLZ_LAB_RUN_ID_RE.test(config.labRunId)) {
        errors.push('isLab=true requires a valid labRunId.');
      }
      if (typeof config.teardownDeadlineUtc !== 'string' || !MLZ_ISO_UTC_RE.test(config.teardownDeadlineUtc)) {
        errors.push('isLab=true requires teardownDeadlineUtc in ISO-8601 UTC format.');
      }
      if ((hasDays || (hasHours && config.horizonHours > 24)) && (typeof config.extendedDeadlineJustification !== 'string' || !config.extendedDeadlineJustification.trim())) {
        errors.push('isLab=true with horizonDays or horizonHours > 24 requires extendedDeadlineJustification.');
      }
    }
    if (config.additionalFwPipCount !== undefined && (!Number.isInteger(config.additionalFwPipCount) || config.additionalFwPipCount < 0 || config.additionalFwPipCount > 10)) {
      errors.push('additionalFwPipCount must be an integer between 0 and 10.');
    }
    if (config.logStorageSkuName !== undefined && !MLZ_LOG_STORAGE_SKUS.has(config.logStorageSkuName)) {
      errors.push(`Unsupported logStorageSkuName "${String(config.logStorageSkuName)}".`);
    }
    if (config.logAnalyticsDailyQuotaGb !== undefined && (typeof config.logAnalyticsDailyQuotaGb !== 'number' || config.logAnalyticsDailyQuotaGb < 0.023 || config.logAnalyticsDailyQuotaGb > 100)) {
      errors.push('logAnalyticsDailyQuotaGb must be a number between 0.023 and 100.');
    }
    for (const cidrKey of ['firewallSupernetIPAddress', 'hubVirtualNetworkAddressPrefix', 'operationsVirtualNetworkAddressPrefix', 'sharedServicesVirtualNetworkAddressPrefix', 'identityVirtualNetworkAddressPrefix']) {
      if (config[cidrKey] !== undefined && !isValidRfc1918Cidr(config[cidrKey])) {
        errors.push(`${cidrKey} must be a strict RFC1918 IPv4 CIDR.`);
      }
    }
    if (config.plannedAvdSpokePrefixes !== undefined) {
      if (!Array.isArray(config.plannedAvdSpokePrefixes) || config.plannedAvdSpokePrefixes.length < 1 || config.plannedAvdSpokePrefixes.length > 16) {
        errors.push('plannedAvdSpokePrefixes must contain 1..16 RFC1918 CIDRs.');
      } else {
        for (const p of config.plannedAvdSpokePrefixes) {
          if (!isValidRfc1918Cidr(p)) errors.push(`Invalid CIDR in plannedAvdSpokePrefixes: "${String(p)}".`);
        }
      }
    }
    if (config.deployActiveDirectoryDomainServices === true) {
      if (config.deployIdentity !== true) {
        errors.push('deployActiveDirectoryDomainServices=true requires deployIdentity=true.');
      }
      if (typeof config.addsDomainName !== 'string' || !MLZ_FQDN_RE.test(config.addsDomainName)) {
        errors.push('deployActiveDirectoryDomainServices=true requires a valid addsDomainName FQDN.');
      }
    }
    if (config.deployVpnGateway === true) {
      if (!MLZ_VPN_SKUS.has(config.vpnGatewaySku)) {
        errors.push('deployVpnGateway=true requires vpnGatewaySku in VpnGw2|VpnGw3|VpnGw4|VpnGw5.');
      }
      if (typeof config.vpnLocalGatewayIpAddress !== 'string' || !MLZ_PUBLIC_IPV4_RE.test(config.vpnLocalGatewayIpAddress)) {
        errors.push('deployVpnGateway=true requires a valid public IPv4 vpnLocalGatewayIpAddress (RFC1918/reserved/documentation ranges disallowed).');
      }
      if (!Array.isArray(config.vpnLocalAddressPrefixes) || config.vpnLocalAddressPrefixes.length < 1) {
        errors.push('deployVpnGateway=true requires vpnLocalAddressPrefixes.');
      }
    }
    if (config.keyVaultSecretRefs !== undefined) {
      if (!config.keyVaultSecretRefs || typeof config.keyVaultSecretRefs !== 'object' || Array.isArray(config.keyVaultSecretRefs)) {
        errors.push('keyVaultSecretRefs must be an object.');
      } else {
        const entries = Object.entries(config.keyVaultSecretRefs);
        if (entries.length > 5) errors.push('keyVaultSecretRefs exceeds maximum 5 entries.');
        for (const [k, v] of entries) {
          if (!MLZ_SECRET_PARAM_NAMES.has(k)) {
            errors.push(`Unsupported keyVaultSecretRefs key "${k}".`);
          } else if (!v || typeof v !== 'object' || Array.isArray(v) || Object.keys(v).length !== 2 || !MLZ_KV_NAME_RE.test(String(v.vaultName || '')) || !MLZ_KV_SECRET_RE.test(String(v.secretName || ''))) {
            errors.push(`Invalid keyVaultSecretRefs.${k}; expected { vaultName, secretName }.`);
          }
        }
      }
    }

    if (Object.keys(config).length > 72) {
      errors.push('missionlz-config/v1 exceeds maxProperties (72).');
    }
    return { valid: errors.length === 0, errors };
  }

  function buildMissionLzConfig(stateConfig, opts) {
    const data = getMlzDataOrThrow(opts && opts.mlzData);
    const defaults = data.contract.defaultOverrides || {};
    const c = stateConfig || {};
    const isLab = c.isLab !== false;
    const cloud = c.cloud === 'usgov' ? 'usgov' : 'commercial';
    const location = String(c.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2')).trim();
    const hubSub = String(c.hubSubscriptionId || '').trim();
    const topology = c.topology === 'scca-multi-sub' ? 'scca-multi-sub' : 'single-sub';
    const opsSub = topology === 'scca-multi-sub' ? String(c.operationsSubscriptionId || '').trim() : hubSub;
    const svcsSub = topology === 'scca-multi-sub' ? String(c.sharedServicesSubscriptionId || '').trim() : hubSub;
    const idSub = topology === 'scca-multi-sub' ? String(c.identitySubscriptionId || '').trim() : hubSub;

    const rawApproved = Array.isArray(c.approvedSubscriptions)
      ? c.approvedSubscriptions
      : String(c.approvedSubscriptionsText || '').split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);
    const approvedSet = new Set();
    const approvedSubscriptions = [];
    for (const s of [...rawApproved, hubSub, opsSub, svcsSub, idSub]) {
      if (!s) continue;
      const low = s.toLowerCase();
      if (!approvedSet.has(low)) {
        approvedSet.add(low);
        approvedSubscriptions.push(s);
      }
    }

    const fwSku = c.firewallSkuTier === 'Premium' ? 'Premium' : 'Standard';
    const enableAvdRules = c.enableAvdFirewallRules !== false;
    const envAbbr = isLab && c.environmentAbbreviation === 'prod'
      ? 'dev'
      : (MLZ_ENV_ABBR_SET.has(c.environmentAbbreviation) ? c.environmentAbbreviation : (isLab ? 'dev' : 'prod'));

    const plannedRaw = Array.isArray(c.plannedAvdSpokePrefixes)
      ? c.plannedAvdSpokePrefixes
      : String(c.plannedAvdSpokePrefixesText || c.plannedAvdSpokePrefix || '').split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);
    const plannedAvdSpokePrefixes = plannedRaw.length > 0
      ? plannedRaw
      : (defaults.defaultPlannedAvdSpokePrefixes || ['10.0.140.0/23']).slice();

    const cfg = {
      schema: 'missionlz-config/v1',
      missionLzRef: data.contract.pinnedSha40,
      cloud,
      location,
      tenantId: String(c.tenantId || '').trim(),
      approvedSubscriptions,
      hubSubscriptionId: hubSub,
      operationsSubscriptionId: opsSub,
      sharedServicesSubscriptionId: svcsSub,
      ...(c.deployIdentity || (topology === 'scca-multi-sub' && idSub) ? { identitySubscriptionId: idSub } : {}),
      identifier: String(c.identifier || 'mlz01').trim(),
      environmentAbbreviation: envAbbr,
      isLab,
      ...(isLab ? { labRunId: String(c.labRunId || 'mlz-lab-001').trim() } : {}),
      ...(isLab ? { teardownDeadlineUtc: String(c.teardownDeadlineUtc || new Date(Date.now() + (Number(c.horizonHours) || 4) * 3600 * 1000).toISOString().replace(/\.\d{3}Z$/, 'Z')).trim() } : {}),
      firewallSupernetIPAddress: String(c.firewallSupernetIPAddress || defaults.defaultSupernetCidr || '10.0.128.0/18').trim(),
      hubVirtualNetworkAddressPrefix: String(c.hubVirtualNetworkAddressPrefix || defaults.defaultHubVnetCidr || '10.0.128.0/23').trim(),
      operationsVirtualNetworkAddressPrefix: String(c.operationsVirtualNetworkAddressPrefix || defaults.defaultOperationsVnetCidr || '10.0.131.0/24').trim(),
      sharedServicesVirtualNetworkAddressPrefix: String(c.sharedServicesVirtualNetworkAddressPrefix || defaults.defaultSharedServicesVnetCidr || '10.0.132.0/24').trim(),
      plannedAvdSpokePrefixes,
      firewallSkuTier: fwSku,
      firewallIntrusionDetectionMode: fwSku === 'Standard' ? 'Off' : (MLZ_IDPS_MODES.has(c.firewallIntrusionDetectionMode) ? c.firewallIntrusionDetectionMode : 'Alert'),
      firewallThreatIntelMode: MLZ_TI_MODES.has(c.firewallThreatIntelMode) ? c.firewallThreatIntelMode : 'Alert',
      enableProxy: enableAvdRules ? true : c.enableProxy !== false,
      dnsServers: Array.isArray(c.dnsServers) && c.dnsServers.length > 0 ? c.dnsServers.slice() : ['168.63.129.16'],
      additionalFwPipCount: Number.isInteger(Number(c.additionalFwPipCount)) ? Number(c.additionalFwPipCount) : 0,
      enableAvdFirewallRules: enableAvdRules,
      enableEntraJoinRules: c.enableEntraJoinRules !== false,
      enableShortpathTurnRule: c.enableShortpathTurnRule !== false,
      enableWindowsUpdateRules: c.enableWindowsUpdateRules !== false,
      deployBastion: Boolean(c.deployBastion),
      deployWindowsVirtualMachine: Boolean(c.deployWindowsVirtualMachine),
      deployLinuxVirtualMachine: Boolean(c.deployLinuxVirtualMachine),
      deployIdentity: Boolean(c.deployIdentity || c.deployActiveDirectoryDomainServices),
      deployActiveDirectoryDomainServices: Boolean(c.deployActiveDirectoryDomainServices),
      deployPolicy: Boolean(c.deployPolicy),
      policy: MLZ_POLICY_VALUES.has(c.policy) ? c.policy : 'NISTRev4',
      deployDefender: Boolean(c.deployDefender),
      defenderSkuTier: isLab ? 'Free' : (c.defenderSkuTier === 'Standard' ? 'Standard' : 'Free'),
      deploySentinel: Boolean(c.deploySentinel),
      deployNetworkWatcherTrafficAnalytics: Boolean(c.deployNetworkWatcherTrafficAnalytics),
      logAnalyticsDailyQuotaGb: Number.isFinite(Number(c.logAnalyticsDailyQuotaGb)) && Number(c.logAnalyticsDailyQuotaGb) >= 0.023
        ? Number(c.logAnalyticsDailyQuotaGb)
        : (isLab ? 0.05 : 1.0),
      logAnalyticsOverrunUsd: 5.0,
      logStorageSkuName: MLZ_LOG_STORAGE_SKUS.has(c.logStorageSkuName)
        ? c.logStorageSkuName
        : (isLab ? 'Standard_LRS' : 'Standard_GRS'),
      deployHubNatGateway: Boolean(c.deployHubNatGateway),
      deployVpnGateway: Boolean(c.deployVpnGateway),
      emitCafBindingReadOnlyPlatform: topology === 'scca-multi-sub',
    };

    if (c.horizonDays !== undefined && c.horizonDays !== null && c.horizonDays !== '') {
      cfg.horizonDays = Number(c.horizonDays);
      if (isLab && c.extendedDeadlineJustification) {
        cfg.extendedDeadlineJustification = String(c.extendedDeadlineJustification).trim();
      }
    } else if (isLab) {
      cfg.horizonHours = Number.isInteger(Number(c.horizonHours)) && Number(c.horizonHours) >= 1 && Number(c.horizonHours) <= 24
        ? Number(c.horizonHours)
        : 4;
    }

    if (cfg.deployActiveDirectoryDomainServices && c.addsDomainName) {
      cfg.addsDomainName = String(c.addsDomainName).trim();
    }
    if (cfg.deployHubNatGateway) {
      cfg.natGatewayPublicIpPrefixLength = Number.isInteger(Number(c.natGatewayPublicIpPrefixLength)) ? Number(c.natGatewayPublicIpPrefixLength) : 30;
      cfg.natGatewayTcpIdleTimeout = Number.isInteger(Number(c.natGatewayTcpIdleTimeout)) ? Number(c.natGatewayTcpIdleTimeout) : 4;
      cfg.natGatewayZone = ['1', '2', '3'].includes(String(c.natGatewayZone || '')) ? String(c.natGatewayZone) : '';
    }
    if (cfg.deployVpnGateway) {
      cfg.vpnGatewaySku = MLZ_VPN_SKUS.has(c.vpnGatewaySku) ? c.vpnGatewaySku : 'VpnGw2';
      if (c.vpnLocalGatewayIpAddress) cfg.vpnLocalGatewayIpAddress = String(c.vpnLocalGatewayIpAddress).trim();
      const vpnPrefixes = Array.isArray(c.vpnLocalAddressPrefixes)
        ? c.vpnLocalAddressPrefixes
        : String(c.vpnLocalAddressPrefixesText || '').split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);
      if (vpnPrefixes.length > 0) cfg.vpnLocalAddressPrefixes = vpnPrefixes;
    }
    if (c.keyVaultSecretRefs && typeof c.keyVaultSecretRefs === 'object' && Object.keys(c.keyVaultSecretRefs).length > 0) {
      cfg.keyVaultSecretRefs = c.keyVaultSecretRefs;
    }

    if (opts && opts.validate === true) {
      const check = validateMissionLzConfig(cfg, { mlzData: data });
      if (!check.valid) throw new Error(check.errors.join(' '));
    }
    return cfg;
  }

  function estimateMissionLzCost(config, retailPrices, opts) {
    const o = opts || {};
    const cfg = config || {};
    const prices = retailPrices || (MLZ_DATA && MLZ_DATA.retailPrices) || { items: [] };
    const cloud = cfg.cloud || 'commercial';
    const region = cfg.location || (cloud === 'usgov' ? 'usgovvirginia' : 'eastus2');
    const isLab = cfg.isLab !== false;
    const horizonHours = cfg.horizonDays !== undefined && cfg.horizonDays !== null
      ? Number(cfg.horizonDays) * 24
      : (Number(cfg.horizonHours) > 0 ? Number(cfg.horizonHours) : (isLab ? 4 : 744));
    const monthlyHours = 744;

    const pricedAtStr = typeof prices.pricedAtUtc === 'string' ? prices.pricedAtUtc : '';
    const warnDays = Number(prices.snapshotWarnDays) > 0 ? Number(prices.snapshotWarnDays) : 30;
    const nowMs = o.nowMs !== undefined ? Number(o.nowMs) : Date.now();
    const pricedMs = Date.parse(pricedAtStr);
    const snapshotAgeDays = Number.isFinite(pricedMs) ? Math.max(0, (nowMs - pricedMs) / 86400000) : Infinity;
    const isStaleSnapshot = !Number.isFinite(snapshotAgeDays) || snapshotAgeDays > warnDays;

    const items = Array.isArray(prices.items) ? prices.items : [];
    const lookup = Object.create(null);
    for (const item of items) {
      if (item && item.cloud === cloud && item.region === region && item.meterKey && Number.isFinite(Number(item.retailPrice))) {
        lookup[item.meterKey] = item;
      }
    }

    const round2 = (x) => Math.round(x * 100) / 100;
    const round4 = (x) => Math.round(x * 10000) / 10000;
    const lineItems = [];
    const missingMeters = [];
    const addLine = (name, meterKey, quantity, mode, burstHours = 1) => {
      const m = lookup[meterKey];
      if (!m) {
        missingMeters.push(meterKey);
        lineItems.push({ name, meterKey, quantity, unitPriceUsd: null, unit: '', horizonUsd: null, monthly744hUsd: null, missing: true });
        return;
      }
      const rate = Number(m.retailPrice);
      let hUsd = 0;
      let mUsd = 0;
      if (mode === 'Hourly') {
        hUsd = round4(rate * quantity * horizonHours);
        mUsd = round4(rate * quantity * monthlyHours);
      } else if (mode === 'MonthlyFixed') {
        hUsd = round4(rate * quantity);
        mUsd = round4(rate * quantity);
      } else if (mode === 'PerGb') {
        hUsd = round4(rate * quantity);
        mUsd = round4(rate * quantity * Math.max(1, Math.ceil(monthlyHours / Math.max(1, horizonHours))));
      } else if (mode === 'OneTimeHours') {
        hUsd = round4(rate * quantity * burstHours);
        mUsd = round4(rate * quantity * burstHours);
      }
      lineItems.push({ name, meterKey, quantity, unitPriceUsd: rate, unit: String(m.unit || ''), horizonUsd: hUsd, monthly744hUsd: mUsd, missing: false });
    };

    const fwSku = cfg.firewallSkuTier === 'Premium' ? 'Premium' : 'Standard';
    const fwDataGb = cfg.firewallDataProcessedGb !== undefined ? Number(cfg.firewallDataProcessedGb) : (isLab ? 10 : 500);
    const addPipCount = Number.isInteger(Number(cfg.additionalFwPipCount)) ? Math.max(0, Number(cfg.additionalFwPipCount)) : 0;
    const deployBastion = Boolean(cfg.deployBastion);
    const deployWinVm = Boolean(cfg.deployWindowsVirtualMachine);
    const deployLinVm = Boolean(cfg.deployLinuxVirtualMachine);
    const deployIdentity = Boolean(cfg.deployIdentity);
    const deployAdds = Boolean(cfg.deployActiveDirectoryDomainServices);
    const deployNat = Boolean(cfg.deployHubNatGateway);
    const deployVpn = Boolean(cfg.deployVpnGateway);
    const deploySentinel = Boolean(cfg.deploySentinel);
    const deployTrafficAnalytics = Boolean(cfg.deployNetworkWatcherTrafficAnalytics);
    const logStorageSku = cfg.logStorageSkuName || (isLab ? 'Standard_LRS' : 'Standard_GRS');

    addLine(`Azure Firewall (${fwSku})`, `firewall:${fwSku}`, 1, 'Hourly');
    addLine('Azure Firewall Data Processed (GB)', 'nva:DataProcessed', fwDataGb, 'PerGb');

    const peCount = 14 + (deployIdentity ? 4 : 0) + (deployWinVm || deployLinVm ? 1 : 0) + (deployAdds ? 1 : 0);
    addLine(`Private Endpoints (${peCount})`, 'privateEndpoint:Standard', peCount, 'Hourly');
    addLine('Private DNS Zones (15 MLZ zones)', 'privateDnsZone:Zone', 15, 'MonthlyFixed');

    const pipCount = 2 + addPipCount + (deployBastion ? 1 : 0) + (deployVpn ? 2 : 0);
    addLine(`Static Public IPs (${pipCount})`, 'publicIp:Static', pipCount, 'Hourly');

    const cmkVmCount = 1 + (deployWinVm || deployLinVm ? 1 : 0) + (deployAdds ? 1 : 0);
    addLine(`CMK Temp VM Burst (${cmkVmCount} x 1h)`, 'cmkTempVm:Standard_D2ds_v5', cmkVmCount, 'OneTimeHours', 1);
    addLine(`Key Vault RSA-HSM Keys (${cmkVmCount})`, 'keyVault:HsmKey', cmkVmCount, 'MonthlyFixed');

    const laDailyGb = Number(cfg.logAnalyticsDailyQuotaGb) >= 0.023 ? Number(cfg.logAnalyticsDailyQuotaGb) : (isLab ? 0.05 : 1.0);
    const laIngestGb = cfg.logAnalyticsIngestionGb !== undefined
      ? Number(cfg.logAnalyticsIngestionGb)
      : round4(laDailyGb * Math.max(1, Math.ceil(horizonHours / 24)));
    addLine('Log Analytics Ingestion (capped)', 'logAnalytics:PerGB2018', laIngestGb, 'PerGb');
    if (deploySentinel) {
      addLine('Microsoft Sentinel PAYG', 'sentinel:PerGB', cfg.sentinelIngestionGb !== undefined ? Number(cfg.sentinelIngestionGb) : laIngestGb, 'PerGb');
    }

    const flowGb = cfg.flowLogsGb !== undefined ? Number(cfg.flowLogsGb) : (isLab ? 1 : 20);
    addLine('VNet Flow Logs', 'flowLogs:PerGB', flowGb, 'PerGb');
    if (deployTrafficAnalytics) {
      addLine('Network Watcher Traffic Analytics', 'trafficAnalytics:PerGB', cfg.trafficAnalyticsGb !== undefined ? Number(cfg.trafficAnalyticsGb) : flowGb, 'PerGb');
    }

    const storageMeter = logStorageSku === 'Standard_LRS' ? 'storage:LRS' : 'storage:GRS';
    const diagStorageGb = cfg.diagStorageGb !== undefined ? Number(cfg.diagStorageGb) : (3 + (deployIdentity ? 1 : 0)) * 10;
    addLine(`Diagnostic Storage (${logStorageSku})`, storageMeter, diagStorageGb, 'MonthlyFixed');

    if (deployBastion) addLine('Azure Bastion (Standard)', 'bastion:Standard', 1, 'Hourly');
    if (deployWinVm) addLine('Windows Jumpbox (Standard_DS1_v2)', 'vm:Standard_DS1_v2', 1, 'Hourly');
    if (deployLinVm) addLine('Linux Jumpbox (Standard_D2s_v3)', 'vm:Standard_D2s_v3', 1, 'Hourly');
    if (deployAdds) {
      addLine('ADDS Domain Controllers (2x Standard_D2s_v3)', 'vm:Standard_D2s_v3', 2, 'Hourly');
      addLine('ADDS Domain Controller Disks (2x 128 GB P10_LRS)', 'disk:P10_LRS', 2, 'MonthlyFixed');
    }
    if (deployNat) {
      const pLen = Number.isInteger(Number(cfg.natGatewayPublicIpPrefixLength)) ? Number(cfg.natGatewayPublicIpPrefixLength) : 30;
      const prefixIps = Math.pow(2, 32 - pLen);
      addLine('Hub NAT Gateway (Standard)', 'natGateway:Standard', 1, 'Hourly');
      addLine(`Hub NAT GW Public IP Prefix (/${pLen} = ${prefixIps} IPs)`, 'publicIpPrefix:Standard', prefixIps, 'Hourly');
    }
    if (deployVpn) {
      const vpnSku = cfg.vpnGatewaySku || 'VpnGw2';
      addLine(`VPN Gateway (${vpnSku})`, `vpnGateway:${vpnSku}`, 1, 'Hourly');
      addLine('VPN S2S Connection', 'vpnGateway:S2SConnection', 1, 'Hourly');
    }

    const overrunUsd = (prices.defaults && Number.isFinite(Number(prices.defaults.logAnalyticsOverrunUsd)))
      ? Number(prices.defaults.logAnalyticsOverrunUsd)
      : 5.0;
    const retryBufferUsd = cfg.isLab
      ? Math.min(5.0, Math.max(1.0, round2(5.0 * (horizonHours / 24))))
      : 5.0;
    let knownHorizon = 0;
    let knownMonthly = 0;
    for (const li of lineItems) {
      if (!li.missing) {
        knownHorizon += li.horizonUsd;
        knownMonthly += li.monthly744hUsd;
      }
    }

    const callouts = [];
    callouts.push({
      component: `Azure Firewall (${fwSku})`,
      note: fwSku === 'Premium'
        ? 'No Basic SKU exists in Azure/missionlz. Switch to Standard for labs to save ~$0.50/hr ($372/mo).'
        : 'Azure Firewall has no Basic SKU in Azure/missionlz. Always use -Pause or -Teardown after lab runs.',
    });
    if (deployBastion) {
      callouts.push({
        component: 'Azure Bastion (Standard)',
        note: 'Standing hourly gateway fee applies 24/7 while deployed. Disable in minimal labs if not needed.',
      });
    }
    if (deployVpn) {
      callouts.push({
        component: `VPN Gateway (${cfg.vpnGatewaySku || 'VpnGw2'})`,
        note: 'Starts at VpnGw2 (active-active uses 2 static Public IPs). Standing hourly fee applies 24/7.',
      });
    }

    const uniqueMissing = [...new Set(missingMeters)];
    const consentOk = o.informedConsentChecked !== undefined ? Boolean(o.informedConsentChecked) : true;
    return {
      schema: 'written-cost-estimate/v2',
      workload: 'missionlz',
      cloud,
      region,
      horizonHours,
      pricedAtUtc: pricedAtStr,
      snapshotAgeDays: Number.isFinite(snapshotAgeDays) ? round2(snapshotAgeDays) : null,
      isStaleSnapshot,
      lineItems,
      knownTotalUsd: round2(knownHorizon),
      knownMonthly744hUsd: round2(knownMonthly),
      logAnalyticsOverrunUsd: overrunUsd,
      retryBufferUsd,
      totalCeilingUsd: round2(knownHorizon + overrunUsd + retryBufferUsd),
      monthly744hCeilingUsd: round2(knownMonthly + overrunUsd + retryBufferUsd),
      missingMeters: uniqueMissing,
      expensiveCallouts: callouts,
      canApproveGoBatch: uniqueMissing.length === 0 && !isStaleSnapshot,
      canProceed: uniqueMissing.length === 0 && !isStaleSnapshot && consentOk,
    };
  }

  function buildMissionLzParametersJson(stage, config, discovered) {
    const cfg = config || {};
    const disc = discovered || {};
    const isLab = cfg.isLab !== false;
    const p = {};
    const set = (k, v) => {
      if (MLZ_SECRET_PARAM_NAMES.has(k)) {
        throw new Error(`Refusing to write secret parameter "${k}" into inert parameters file.`);
      }
      p[k] = { value: v };
    };

    const hubSub = cfg.hubSubscriptionId;
    const opsSub = cfg.operationsSubscriptionId || hubSub;
    const svcsSub = cfg.sharedServicesSubscriptionId || hubSub;
    const idSub = cfg.identitySubscriptionId || hubSub;

    if (stage === 'mlzCore') {
      set('identifier', core.check(cfg.identifier, MLZ_IDENTIFIER_RE, 'identifier'));
      set('environmentAbbreviation', cfg.environmentAbbreviation || (isLab ? 'dev' : 'prod'));
      set('location', core.check(cfg.location, PATTERNS.region, 'location'));
      set('hubSubscriptionId', core.check(hubSub, PATTERNS.guid, 'hubSubscriptionId'));
      set('operationsSubscriptionId', core.check(opsSub, PATTERNS.guid, 'operationsSubscriptionId'));
      set('sharedServicesSubscriptionId', core.check(svcsSub, PATTERNS.guid, 'sharedServicesSubscriptionId'));
      set('identitySubscriptionId', core.check(idSub, PATTERNS.guid, 'identitySubscriptionId'));
      // Explicit safe defaults overriding upstream mlz.bicep:100
      set('deployDefender', Boolean(cfg.deployDefender));
      set('defenderSkuTier', isLab ? 'Free' : (cfg.defenderSkuTier === 'Standard' ? 'Standard' : 'Free'));
      // Positive integer 1 pre-PATCH (never -1!) before ARM REST PATCH to fractional dailyQuotaGb
      set('logAnalyticsWorkspaceCappingDailyQuotaGb', 1);
      set('logStorageSkuName', cfg.logStorageSkuName || (isLab ? 'Standard_LRS' : 'Standard_GRS'));
      set('deployPolicy', Boolean(cfg.deployPolicy));
      if (cfg.policy) set('policy', cfg.policy);
      const fwSku = cfg.firewallSkuTier === 'Premium' ? 'Premium' : 'Standard';
      set('firewallSkuTier', fwSku);
      set('firewallIntrusionDetectionMode', fwSku === 'Standard' ? 'Off' : (cfg.firewallIntrusionDetectionMode || 'Alert'));
      set('firewallThreatIntelMode', cfg.firewallThreatIntelMode || 'Alert');
      set('enableProxy', cfg.enableAvdFirewallRules ? true : cfg.enableProxy !== false);
      set('dnsServers', Array.isArray(cfg.dnsServers) && cfg.dnsServers.length > 0 ? cfg.dnsServers.slice() : ['168.63.129.16']);
      if (Number.isInteger(Number(cfg.additionalFwPipCount))) set('additionalFwPipCount', Number(cfg.additionalFwPipCount));
      for (const netKey of ['firewallSupernetIPAddress', 'hubVirtualNetworkAddressPrefix', 'operationsVirtualNetworkAddressPrefix', 'sharedServicesVirtualNetworkAddressPrefix', 'identityVirtualNetworkAddressPrefix']) {
        if (cfg[netKey]) set(netKey, cfg[netKey]);
      }
      for (const boolKey of ['deployBastion', 'deployWindowsVirtualMachine', 'deployLinuxVirtualMachine', 'deployIdentity', 'deployActiveDirectoryDomainServices', 'deploySentinel', 'deployNetworkWatcherTrafficAnalytics']) {
        if (typeof cfg[boolKey] === 'boolean') set(boolKey, cfg[boolKey]);
      }
      if (cfg.deployActiveDirectoryDomainServices && cfg.addsDomainName) set('addsDomainName', cfg.addsDomainName);
      const tags = { ...(cfg.tags || {}) };
      if (isLab) {
        tags['avdops-lab-run'] = cfg.labRunId || 'mlz-lab-001';
        if (cfg.teardownDeadlineUtc) tags.teardownDeadlineUtc = cfg.teardownDeadlineUtc;
      }
      set('tags', tags);
    } else if (stage === 'natGateway') {
      const rawHub = String(disc.hubVirtualNetworkResourceId || disc.hubVnetResourceId || '').trim().replace(/\/+$/, '');
      if (!rawHub) {
        throw new Error('natGateway stage requires discovered hubVirtualNetworkResourceId from mlzCore.');
      }
      const checkedHub = checkArmProviderType(rawHub, 'hubVirtualNetworkResourceId', 'Microsoft.Network', ['virtualNetworks']);
      // Upstream src/add-ons/nat-gateway/solution.bicep:43 split(...)[10] requires 11-segment subnet ID
      set('hubVirtualNetworkResourceId', `${checkedHub}/subnets/AzureFirewallSubnet`);
      set('identifier', core.check(cfg.identifier, MLZ_IDENTIFIER_RE, 'identifier'));
      set('environmentAbbreviation', cfg.environmentAbbreviation || (isLab ? 'dev' : 'prod'));
      set('publicIpPrefixLength', Number.isInteger(Number(cfg.natGatewayPublicIpPrefixLength)) ? Number(cfg.natGatewayPublicIpPrefixLength) : 30);
      set('tcpIdleTimeout', Number.isInteger(Number(cfg.natGatewayTcpIdleTimeout)) ? Number(cfg.natGatewayTcpIdleTimeout) : 4);
      set('zone', ['1', '2', '3'].includes(String(cfg.natGatewayZone || '')) ? String(cfg.natGatewayZone) : '');
    } else if (stage === 'vpnGateway') {
      const rawHub = String(disc.hubVirtualNetworkResourceId || disc.hubVnetResourceId || '').trim().replace(/\/+$/, '');
      if (!rawHub) {
        throw new Error('vpnGateway stage requires discovered hubVirtualNetworkResourceId from mlzCore.');
      }
      const checkedHub = checkArmProviderType(rawHub, 'hubVirtualNetworkResourceId', 'Microsoft.Network', ['virtualNetworks']);
      set('hubVirtualNetworkResourceId', checkedHub);
      set('identifier', core.check(cfg.identifier, MLZ_IDENTIFIER_RE, 'identifier'));
      set('environmentAbbreviation', cfg.environmentAbbreviation || (isLab ? 'dev' : 'prod'));
      set('virtualNetworkGatewaySku', MLZ_VPN_SKUS.has(cfg.vpnGatewaySku) ? cfg.vpnGatewaySku : 'VpnGw2');
      if (typeof cfg.vpnLocalGatewayIpAddress !== 'string' || !MLZ_PUBLIC_IPV4_RE.test(cfg.vpnLocalGatewayIpAddress)) {
        throw new Error('vpnGateway stage requires a valid public IPv4 vpnLocalGatewayIpAddress (RFC1918/reserved/documentation ranges disallowed).');
      }
      set('localGatewayIpAddress', cfg.vpnLocalGatewayIpAddress);
      if (!Array.isArray(cfg.vpnLocalAddressPrefixes) || cfg.vpnLocalAddressPrefixes.length < 1) {
        throw new Error('vpnGateway stage requires at least one CIDR prefix in vpnLocalAddressPrefixes.');
      }
      for (const prefix of cfg.vpnLocalAddressPrefixes) {
        if (!isValidRfc1918Cidr(prefix)) {
          throw new Error(`Invalid RFC1918 CIDR in vpnLocalAddressPrefixes: "${String(prefix)}".`);
        }
      }
      set('localAddressPrefixes', cfg.vpnLocalAddressPrefixes.slice());
      if (!disc.logAnalyticsWorkspaceResourceId) {
        throw new Error('vpnGateway stage requires discovered logAnalyticsWorkspaceResourceId from mlzCore paste-back.');
      }
      set('operationsLogAnalyticsWorkspaceResourceId', checkArmProviderType(disc.logAnalyticsWorkspaceResourceId, 'operationsLogAnalyticsWorkspaceResourceId', 'Microsoft.OperationalInsights', ['workspaces']));
      set('virtualNetworkResourceIdList', [checkedHub]);
    } else {
      throw new Error(`Unknown MissionLZ stage "${stage}".`);
    }

    const doc = {
      $schema: 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#',
      contentVersion: '1.0.0.0',
      parameters: p,
    };
    assertNoArmExpressionDeep(doc, '$');
    return doc;
  }

  function assertJsonDepthAndNoProto(node, depth) {
    if (depth > MLZ_MAX_PASTE_DEPTH) {
      throw new Error(`Paste-back JSON exceeds maximum nesting depth (${MLZ_MAX_PASTE_DEPTH}).`);
    }
    if (Array.isArray(node)) {
      for (const item of node) assertJsonDepthAndNoProto(item, depth + 1);
      return;
    }
    if (node && typeof node === 'object') {
      for (const key of Object.keys(node)) {
        if (PROTO_KEYS.has(key) || RESERVED_JSON_KEYS.has(key.toLowerCase())) {
          throw new Error(`Disallowed key "${key}" rejected in paste-back JSON.`);
        }
        assertJsonDepthAndNoProto(node[key], depth + 1);
      }
    }
  }

  function parseMissionLzPasteBack(text) {
    const raw = String(text || '');
    const byteLen = typeof TextEncoder !== 'undefined'
      ? new TextEncoder().encode(raw).length
      : raw.length;
    if (byteLen > MLZ_MAX_PASTE_BYTES) {
      throw new Error(`Paste-back exceeds maximum size (${byteLen} > ${MLZ_MAX_PASTE_BYTES} bytes).`);
    }
    const trimmed = raw.trim();
    if (!trimmed) throw new Error('Paste-back text is empty.');
    for (const pat of MLZ_SECRET_VALUE_PATTERNS) {
      if (pat.re.test(trimmed)) {
        throw new Error(`Paste-back rejected: detected potential secret (${pat.name}). Never paste secrets here.`);
      }
    }

    let jsonText = trimmed;
    const stateMatch = /<<<AVDOPS-STATE\s+([\s\S]+?)\s+AVDOPS-STATE>>>/.exec(trimmed);
    if (stateMatch) jsonText = stateMatch[1].trim();

    let parsed;
    try {
      parsed = JSON.parse(jsonText, (k, v) => {
        if (k && (PROTO_KEYS.has(k) || RESERVED_JSON_KEYS.has(k.toLowerCase()))) {
          throw new Error(`Disallowed key "${k}" rejected in paste-back JSON.`);
        }
        return v;
      });
    } catch (err) {
      if (/Disallowed key/.test(err.message)) throw err;
      throw new Error(`Invalid paste-back JSON: ${err.message}`);
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('Paste-back JSON must be an object.');
    }
    assertJsonDepthAndNoProto(parsed, 1);

    const disc = (parsed.discoveredHubOutputs && typeof parsed.discoveredHubOutputs === 'object')
      ? parsed.discoveredHubOutputs
      : ((parsed.outputs && typeof parsed.outputs === 'object') ? parsed.outputs : parsed);

    const out = {};
    const hubId = disc.hubVirtualNetworkResourceId || disc.hubVnetResourceId;
    if (hubId) {
      out.hubVnetResourceId = checkArmProviderType(String(hubId).trim(), 'hubVnetResourceId', 'Microsoft.Network', ['virtualNetworks']);
    }
    if (disc.nvaIpAddress) {
      out.nvaIpAddress = core.check(String(disc.nvaIpAddress).trim(), PATTERNS.ipv4, 'nvaIpAddress');
    }
    if (Array.isArray(disc.hubDnsServers) && disc.hubDnsServers.length > 0) {
      out.hubDnsServers = validateIpv4List(disc.hubDnsServers, 'hubDnsServers', 1, 8);
    } else if (out.nvaIpAddress) {
      out.hubDnsServers = [out.nvaIpAddress];
    }
    if (typeof disc.virtualNetworkGatewayOnHub === 'boolean') {
      out.virtualNetworkGatewayOnHub = disc.virtualNetworkGatewayOnHub;
    }
    if (disc.firewallPolicyResourceId) {
      out.firewallPolicyResourceId = checkArmProviderType(String(disc.firewallPolicyResourceId).trim(), 'firewallPolicyResourceId', 'Microsoft.Network', ['firewallPolicies']);
    }
    if (disc.logAnalyticsWorkspaceResourceId || disc.existingLogAnalyticsWorkspaceResourceId) {
      out.logAnalyticsWorkspaceResourceId = checkArmProviderType(
        String(disc.logAnalyticsWorkspaceResourceId || disc.existingLogAnalyticsWorkspaceResourceId).trim(),
        'logAnalyticsWorkspaceResourceId',
        'Microsoft.OperationalInsights',
        ['workspaces']
      );
    }
    if (disc.privateLinkScopeResourceId) {
      out.privateLinkScopeResourceId = checkArmProviderType(String(disc.privateLinkScopeResourceId).trim(), 'privateLinkScopeResourceId', 'Microsoft.Insights', ['privateLinkScopes']);
    }
    if (disc.privateDnsZoneResourceIds && typeof disc.privateDnsZoneResourceIds === 'object') {
      out.privateDnsZoneResourceIds = validatePrivateDnsZoneMap(disc.privateDnsZoneResourceIds, 'privateDnsZoneResourceIds');
    }
    if (Object.keys(out).length === 0) {
      throw new Error('Paste-back JSON contained no recognized MissionLZ Hub outputs.');
    }
    return out;
  }

  function buildMissionLzCafBinding(config, discoveredHubOutputs, avdApprovedSubscriptions) {
    const data = getMlzDataOrThrow();
    const cfg = config || {};
    const disc = discoveredHubOutputs || {};
    const hubSub = core.check(cfg.hubSubscriptionId, PATTERNS.guid, 'hubSubscriptionId');
    const opsSub = core.check(cfg.operationsSubscriptionId || hubSub, PATTERNS.guid, 'operationsSubscriptionId');
    const tenantId = core.check(cfg.tenantId, PATTERNS.guid, 'tenantId');
    const cloud = cfg.cloud === 'usgov' ? 'usgov' : 'commercial';
    const isLab = cfg.isLab !== false;

    const avdWritableSet = new Set(
      (Array.isArray(avdApprovedSubscriptions) ? avdApprovedSubscriptions : [])
        .map((s) => String(s || '').trim().toLowerCase())
        .filter(Boolean)
    );
    // Strict rule: readOnlyPlatformSubscription is keyed ONLY on subscription writability, NEVER on isLab.
    const resolveReadOnly = (subId) => {
      const low = String(subId || '').trim().toLowerCase();
      if (avdWritableSet.size > 0) return !avdWritableSet.has(low);
      if (typeof cfg.emitCafBindingReadOnlyPlatform === 'boolean') return cfg.emitCafBindingReadOnlyPlatform;
      return true;
    };

    const hubReadOnly = resolveReadOnly(hubSub);
    const opsReadOnly = resolveReadOnly(opsSub);
    const c37Approved = avdWritableSet.size > 0
      ? avdApprovedSubscriptions.map((s) => core.check(String(s).trim(), PATTERNS.guid, 'avdApprovedSubscriptions'))
      : (Array.isArray(cfg.approvedSubscriptions) && cfg.approvedSubscriptions.length > 0
        ? cfg.approvedSubscriptions.filter((s) => {
          const low = String(s).toLowerCase();
          return !((low === hubSub.toLowerCase() && hubReadOnly) || (low === opsSub.toLowerCase() && opsReadOnly));
        })
        : [hubSub]);

    const expectedZoneKeys = Object.keys((data.contract.privateDnsZoneNameTemplates && data.contract.privateDnsZoneNameTemplates[cloud]) || {});
    const zoneMap = disc.privateDnsZoneResourceIds && typeof disc.privateDnsZoneResourceIds === 'object'
      ? validatePrivateDnsZoneMap(disc.privateDnsZoneResourceIds, 'discoveredHubOutputs.privateDnsZoneResourceIds')
      : {};
    const missingZones = expectedZoneKeys.filter((zk) => !zoneMap[zk]);
    if (Object.keys(zoneMap).length < expectedZoneKeys.length || missingZones.length > 0) {
      throw new Error(`Cannot emit avd-caf-binding/v1: discoveredHubOutputs.privateDnsZoneResourceIds must contain all ${expectedZoneKeys.length} MissionLZ Private DNS zones (missing: ${missingZones.join(', ') || 'all'}). Paste complete mlzCore outputs in Step P3.`);
    }

    const hubVnetId = String(disc.hubVnetResourceId || disc.hubVirtualNetworkResourceId || '').trim();
    if (!hubVnetId) {
      throw new Error('Cannot emit avd-caf-binding/v1: discoveredHubOutputs.hubVnetResourceId is required. Paste complete mlzCore outputs in Step P3.');
    }
    const nvaIp = String(disc.nvaIpAddress || '').trim();
    if (!nvaIp || !PATTERNS.ipv4.test(nvaIp)) {
      throw new Error('Cannot emit avd-caf-binding/v1: discoveredHubOutputs.nvaIpAddress is required. Paste complete mlzCore outputs in Step P3.');
    }
    const dnsServers = Array.isArray(disc.hubDnsServers) && disc.hubDnsServers.length > 0
      ? validateIpv4List(disc.hubDnsServers, 'discoveredHubOutputs.hubDnsServers', 1, 8)
      : [nvaIp];

    const platformReferences = {
      hubVnetResourceId: checkArmProviderType(hubVnetId, 'hubVnetResourceId', 'Microsoft.Network', ['virtualNetworks']),
      nvaIpAddress: core.check(nvaIp, PATTERNS.ipv4, 'nvaIpAddress'),
      hubDnsServers: dnsServers,
      virtualNetworkGatewayOnHub: Boolean(disc.virtualNetworkGatewayOnHub !== undefined ? disc.virtualNetworkGatewayOnHub : cfg.deployVpnGateway),
      privateDnsZoneResourceIds: zoneMap,
    };
    if (disc.firewallPolicyResourceId) {
      platformReferences.firewallPolicyResourceId = checkArmProviderType(disc.firewallPolicyResourceId, 'firewallPolicyResourceId', 'Microsoft.Network', ['firewallPolicies']);
    }
    if (disc.logAnalyticsWorkspaceResourceId) {
      platformReferences.existingLogAnalyticsWorkspaceResourceId = checkArmProviderType(disc.logAnalyticsWorkspaceResourceId, 'logAnalyticsWorkspaceResourceId', 'Microsoft.OperationalInsights', ['workspaces']);
    }
    if (disc.privateLinkScopeResourceId) {
      platformReferences.privateLinkScopeResourceId = checkArmProviderType(disc.privateLinkScopeResourceId, 'privateLinkScopeResourceId', 'Microsoft.Insights', ['privateLinkScopes']);
    }

    const binding = {
      schema: 'avd-caf-binding/v1',
      layer: 'org',
      bindingOrigin: 'missionlz',
      isLab,
      profileName: `mlz-${cfg.identifier || 'mlz01'}-${cfg.environmentAbbreviation || 'dev'}`,
      tenantId,
      approvedSubscriptions: c37Approved.length > 0 ? c37Approved : [hubSub],
      connectivitySubscription: { subscriptionId: hubSub, readOnlyPlatformSubscription: hubReadOnly },
      privateDnsZonesSubscription: { subscriptionId: hubSub, readOnlyPlatformSubscription: hubReadOnly },
      monitoringSubscription: { subscriptionId: opsSub, readOnlyPlatformSubscription: opsReadOnly },
      platformReferences,
    };
    return validateCafBindingObject(binding, 'org');
  }

  function buildMissionLzCommands(config, opts) {
    const o = opts || {};
    const cfg = config || {};
    const whatIf = Boolean(o.whatIf);
    const cfgPath = String(o.configPath || './missionlz-config.json');
    const cpPath = String(o.checkpointPath || './missionlz-checkpoint.json');
    const c37Out = String(o.cafOutputPath || './missionlz-caf-binding.json');
    const base = `pwsh -NoProfile -File deploy/scripts/deploy/Invoke-MissionLzDeploy.ps1 -ConfigFile ${blocks.psQuote(cfgPath)}`;
    const preflight = `${base} -PreflightOnly`;
    const deploy = whatIf ? `${base} -WhatIf` : base;
    const deployWhatIf = `${base} -WhatIf`;
    const pause = `pwsh -NoProfile -File deploy/scripts/deploy/Invoke-MissionLzDeploy.ps1 -Pause -CheckpointPath ${blocks.psQuote(cpPath)}`;
    const resumePaused = `pwsh -NoProfile -File deploy/scripts/deploy/Invoke-MissionLzDeploy.ps1 -ResumePaused -CheckpointPath ${blocks.psQuote(cpPath)}`;
    const teardownDryRun = `pwsh -NoProfile -File deploy/scripts/deploy/Invoke-MissionLzDeploy.ps1 -Teardown -CheckpointPath ${blocks.psQuote(cpPath)}`;
    const teardownExecute = `${teardownDryRun} -Execute -DiscardLastCopy`;
    const exportCaf = `pwsh -NoProfile -File deploy/scripts/deploy/Invoke-MissionLzDeploy.ps1 -ConfigFile ${blocks.psQuote(cfgPath)} -ExportCafBinding -OutputPath ${blocks.psQuote(c37Out)}`;

    const cloudshellBase = [
      "if (-not (Test-Path -LiteralPath ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }",
      "Set-Location ~/avd-toolkit/deploy",
      "git status -sb",
      `$cfg = ${blocks.psQuote(cfgPath)}`,
      `if (-not (Test-Path -LiteralPath $cfg -PathType Leaf)) { throw 'Upload missionlz-config.json first.' }`,
      `./scripts/deploy/Invoke-MissionLzDeploy.ps1 -ConfigFile $cfg${whatIf ? ' -WhatIf' : ''}`,
    ].join('\n');

    return {
      preflight,
      deploy,
      deployWhatIf,
      cloudshellDeploy: cloudshellBase,
      exportCaf,
      pause,
      resumePaused,
      teardownDryRun,
      teardownExecute,
      cloudShellTimeoutAdvisory: 'Azure Cloud Shell terminates after 20 minutes of inactivity. For multi-stage MissionLZ deploys (which include CMK VM self-delete and Azure Firewall provisioning), prefer a local pwsh 7 terminal.',
      isLab: cfg.isLab !== false,
    };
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
    LEARN_LINKS,
    EXACT_DOLLAR_KEYS,
    CatalogIntegrityError,
    StaleCatalogError,
    BoundedJsonError,
    OverrideEgressError,
    WorkloadPlanError,
    PRIVATE_DNS_UNION_KEYS,
    FEDERALAVD_ZONE_PARAM_MAP,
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
    buildByoDeployerHandoff,
    isValidRfc1918Cidr,
    deriveGreenfieldSubnets,
    checkBrownfieldCapacity,
    buildCostComparison,
    buildExpensiveComponentCallouts,
    neutralizeCsvCell,
    buildPricingCalculatorCsv,
    buildCostComparisonJson,
    buildExecutiveSummaryMarkdown,
    buildDeployWorkflowYaml,
    buildOidcBootstrapChecklist,
    buildDeploymentGuideMarkdown,
    verifyRawLfJson,
    verifyRetailPricesSlice,
    verifyCatalogRegionSlice,
    checkCatalogFreshness,
    roundHalfAway,
    roundUsd,
    roundUnitHour,
    utf16Compare,
    jcsDumps,
    jcsDumpsBytes,
    computePlanFingerprint,
    hasExactOverrideDollars,
    stripOverrideDollars,
    enforceExportPolicy,
    validateWorkloadPlanSchema,
    resolvePlanCloudKey,
    inspectWorkloadPlanRegion,
    projectRegionDataToRetailSnapshot,
    mapWorkloadCohortToDeploySeed,
    parseWorkloadPlan,
    getWorkloadPlanMeta,
    exportWorkloadPlanPublic,
    buildWorkloadPlanMarkdown,
    buildWorkloadPlanCsv,
    validateMissionLzConfig,
    buildMissionLzConfig,
    estimateMissionLzCost,
    buildMissionLzParametersJson,
    parseMissionLzPasteBack,
    buildMissionLzCafBinding,
    buildMissionLzCommands,
  };
});
