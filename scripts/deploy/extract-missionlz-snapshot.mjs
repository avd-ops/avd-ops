// Offline extractor for the pinned Azure/missionlz v2.0.0 template schema snapshot.
// Pure Node ESM with zero network access and zero runtime coupling to external repositories.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
// Usage:
//   node scripts/deploy/extract-missionlz-snapshot.mjs --source <dir> --ref <sha40> --out <path>
//   node scripts/deploy/extract-missionlz-snapshot.mjs --source <dir> --ref <sha40> --check <path>
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

export const MLZ_TEMPLATES = [
  { key: 'mlzCore', path: 'src/mlz.json', bicep: 'src/mlz.bicep' },
  { key: 'natGateway', path: 'src/add-ons/nat-gateway/solution.json', bicep: 'src/add-ons/nat-gateway/solution.bicep' },
  { key: 'vpnGateway', path: 'src/add-ons/virtual-network-gateway/solution.json', bicep: 'src/add-ons/virtual-network-gateway/solution.bicep' },
];

export const NAT_GW_MODULE_BICEP = 'src/add-ons/nat-gateway/modules/nat-gateway.bicep';
export const DNS_ZONE_NAMES_BICEP = 'src/modules/private-dns-zone-names.bicep';
export const CMK_BICEP = 'src/modules/customer-managed-keys.bicep';

const DEFAULT_MAX_JSON_BYTES = 4194304;
const DEFAULT_MAX_BICEP_BYTES = 1048576;
const DEFAULT_MAX_DEPTH = 64;
const SHA40 = /^[0-9a-f]{40}$/i;
const DISALLOWED_JSON_KEYS = new Set(['__proto__', 'constructor', 'prototype']);

const BILLED_DEFAULT_KEYS = [
  'deployDefender',
  'defenderSkuTier',
  'deployPolicy',
  'policy',
  'firewallSkuTier',
  'firewallIntrusionDetectionMode',
  'firewallThreatIntelMode',
  'enableProxy',
  'logAnalyticsWorkspaceCappingDailyQuotaGb',
  'logStorageSkuName',
  'deployBastion',
  'deploySentinel',
  'deployNetworkWatcherTrafficAnalytics',
  'deployIdentity',
  'deployActiveDirectoryDomainServices',
  'virtualNetworkGatewaySku',
  'publicIpPrefixLength',
  'tcpIdleTimeout',
  'zone',
];

const ALLOWED_VALUE_KEYS = [
  'environmentAbbreviation',
  'firewallSkuTier',
  'firewallIntrusionDetectionMode',
  'firewallThreatIntelMode',
  'defenderSkuTier',
  'policy',
  'virtualNetworkGatewaySku',
  'zone',
];

// Canonical 15-zone mapping from src/modules/private-dns-zone-names.bicep line patterns.
const DNS_ZONE_MATCHERS = [
  { key: 'agentSvc', token: 'privatelink.agentsvc.azure-automation.' },
  { key: 'azureAutomation', token: 'privatelink.azure-automation.' },
  { key: 'websites', token: "'privatelink.${privateDnsZoneSuffixes.azureWebSites" },
  { key: 'websitesScm', token: "'scm.privatelink.${privateDnsZoneSuffixes.azureWebSites" },
  { key: 'avdFeed', token: "'privatelink.wvd." },
  { key: 'avdGlobalFeed', token: "'privatelink-global.wvd." },
  { key: 'file', token: "'privatelink.file." },
  { key: 'queue', token: "'privatelink.queue." },
  { key: 'table', token: "'privatelink.table." },
  { key: 'blob', token: "'privatelink.blob." },
  { key: 'vault', token: "'privatelink${replace(environment().suffixes.keyvaultDns" },
  { key: 'monitor', token: "'privatelink.monitor.azure." },
  { key: 'ods', token: "'privatelink.ods.opinsights.azure." },
  { key: 'oms', token: "'privatelink.oms.opinsights.azure." },
  { key: 'sql', token: "'privatelink${environment().suffixes.sqlServerHostname}" },
];

function resolveInsideRoot(sourceRoot, candidatePath) {
  const rootResolved = resolve(sourceRoot);
  const targetResolved = resolve(candidatePath);
  const prefix = rootResolved.endsWith(sep) ? rootResolved : `${rootResolved}${sep}`;
  if (targetResolved !== rootResolved && !targetResolved.startsWith(prefix)) {
    return null;
  }
  return targetResolved;
}

function readTextBounded(filePath, maxBytes, label = filePath) {
  const st = statSync(filePath);
  if (st.size > maxBytes) {
    throw new Error(`File exceeds maximum size (${st.size} > ${maxBytes} bytes): ${label}`);
  }
  const buf = readFileSync(filePath);
  if (
    (buf.length >= 3 && buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf) ||
    (buf.length >= 2 && ((buf[0] === 0xfe && buf[1] === 0xff) || (buf[0] === 0xff && buf[1] === 0xfe)))
  ) {
    throw new Error(`UTF BOM is disallowed: ${label}`);
  }
  return new TextDecoder('utf-8', { fatal: true }).decode(buf);
}

export function parseJsonBounded(raw, opts = {}) {
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const maxDepth = opts.maxDepth ?? DEFAULT_MAX_DEPTH;
  const label = opts.label || '<json>';
  if (raw.startsWith('\uFEFF')) {
    throw new Error(`UTF BOM is disallowed: ${label}`);
  }
  const byteLen = Buffer.byteLength(raw, 'utf8');
  if (byteLen > maxJsonBytes) {
    throw new Error(`JSON exceeds maximum size (${byteLen} > ${maxJsonBytes} bytes): ${label}`);
  }
  const parsed = JSON.parse(raw);
  const stack = [{ value: parsed, depth: 0 }];
  while (stack.length > 0) {
    const { value, depth } = stack.pop();
    if (depth > maxDepth) {
      throw new Error(`JSON exceeds maximum depth (${maxDepth}) in ${label}`);
    }
    if (value && typeof value === 'object') {
      if (Array.isArray(value)) {
        for (let i = 0; i < value.length; i++) stack.push({ value: value[i], depth: depth + 1 });
      } else {
        for (const k of Object.getOwnPropertyNames(value)) {
          if (DISALLOWED_JSON_KEYS.has(k.toLowerCase())) {
            throw new Error(`Disallowed JSON key "${k}" in ${label}`);
          }
          stack.push({ value: value[k], depth: depth + 1 });
        }
      }
    }
  }
  return parsed;
}

function readJsonBounded(filePath, opts = {}) {
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const label = opts.label || filePath;
  return parseJsonBounded(readTextBounded(filePath, maxJsonBytes, label), { ...opts, maxJsonBytes, label });
}

function validateRef(ref) {
  if (!SHA40.test(String(ref || ''))) {
    throw new Error(`--ref must be an exact 40-character hex commit SHA; got "${ref}"`);
  }
  return String(ref).toLowerCase();
}

function extractSplitIndices(text, isArmJson) {
  const re = isArmJson
    ? /split\(parameters\('hubVirtualNetworkResourceId'\),\s*'\/'\)\[(\d+)\]/g
    : /split\(hubVirtualNetworkResourceId,\s*'\/'\)\[(\d+)\]/g;
  const indices = new Set();
  let m;
  while ((m = re.exec(text)) !== null) {
    indices.add(Number(m[1]));
  }
  return [...indices].sort((a, b) => a - b);
}

function extractDefaultFirewallRules(rawMlzJson) {
  const ruleNames = new Set();
  const nameRe = /(?:["']name["']\s*[,:]\s*)["'](Allow-[A-Za-z0-9-]+)["']/g;
  let m;
  while ((m = nameRe.exec(rawMlzJson)) !== null) {
    ruleNames.add(m[1]);
  }
  const allowKvMatches = rawMlzJson.match(/(?:["']name["']\s*[,:]\s*)["']Allow-KV-TCP["']/g) || [];
  return {
    groupName: 'MLZ-DefaultCollectionGroup',
    present: rawMlzJson.includes('MLZ-DefaultCollectionGroup'),
    ruleNames: [...ruleNames].sort(),
    allowKvTcpOccurrences: allowKvMatches.length,
  };
}

function extractPrivateDnsZoneKeys(sourceRoot, maxBicepBytes) {
  const full = resolveInsideRoot(sourceRoot, join(sourceRoot, DNS_ZONE_NAMES_BICEP));
  if (!full || !existsSync(full)) {
    throw new Error(`Missing DNS zone names file: ${DNS_ZONE_NAMES_BICEP}`);
  }
  const text = readTextBounded(full, maxBicepBytes, DNS_ZONE_NAMES_BICEP);
  const keys = [];
  for (const matcher of DNS_ZONE_MATCHERS) {
    if (text.includes(matcher.token)) keys.push(matcher.key);
  }
  return {
    sourceFile: DNS_ZONE_NAMES_BICEP,
    count: keys.length,
    keys,
    backupDisabled: /privateDnsZoneNames_Backup.*disabled/i.test(text) || /\/\/.*privateDnsZoneNames_Backup/.test(text),
  };
}

function extractCmkInvariants(sourceRoot, maxBicepBytes) {
  const full = resolveInsideRoot(sourceRoot, join(sourceRoot, CMK_BICEP));
  if (!full || !existsSync(full)) {
    throw new Error(`Missing CMK module file: ${CMK_BICEP}`);
  }
  const text = readTextBounded(full, maxBicepBytes, CMK_BICEP);
  return {
    sourceFile: CMK_BICEP,
    encryptionAtHostRequired: /encryptionAtHost:\s*true/.test(text),
    purgeProtectionHardcoded: /enablePurgeProtection:\s*true/.test(text),
    usesRemoveVirtualMachineScript: text.includes('Remove-VirtualMachine.ps1'),
  };
}

export function extractMissionLzSnapshot(sourceRoot, ref, opts = {}) {
  const normRef = validateRef(ref);
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const maxBicepBytes = opts.maxBicepBytes ?? DEFAULT_MAX_BICEP_BYTES;
  const templates = {};
  let defaultFirewallCollectionGroup = null;
  let natGatewaySolutionJsonIndices = [];

  for (const t of MLZ_TEMPLATES) {
    const armPath = resolveInsideRoot(sourceRoot, join(sourceRoot, t.path));
    if (!armPath || !existsSync(armPath)) {
      throw new Error(`Missing template file: ${t.path}`);
    }
    const rawText = readTextBounded(armPath, maxJsonBytes, t.path);
    const arm = parseJsonBounded(rawText, { ...opts, maxJsonBytes, label: t.path });
    const params = arm.parameters && typeof arm.parameters === 'object' ? arm.parameters : {};
    const names = Object.keys(params).sort();
    const requiredParams = names.filter((k) => !Object.prototype.hasOwnProperty.call(params[k], 'defaultValue'));
    const secureStringParams = names.filter((k) => String(params[k]?.type || '').toLowerCase() === 'securestring');
    const billedDefaults = {};
    for (const k of BILLED_DEFAULT_KEYS) {
      if (Object.prototype.hasOwnProperty.call(params, k) && Object.prototype.hasOwnProperty.call(params[k], 'defaultValue')) {
        billedDefaults[k] = params[k].defaultValue;
      }
    }
    const allowedValues = {};
    for (const k of ALLOWED_VALUE_KEYS) {
      if (Object.prototype.hasOwnProperty.call(params, k) && Array.isArray(params[k].allowedValues)) {
        allowedValues[k] = [...params[k].allowedValues];
      }
    }
    templates[t.key] = {
      path: t.path,
      bicep: t.bicep,
      totalParams: names.length,
      paramNames: names,
      requiredParams,
      secureStringParams,
      allowedValues,
      billedDefaults,
      outputs: Object.keys(arm.outputs || {}).sort(),
    };

    if (t.key === 'mlzCore') {
      defaultFirewallCollectionGroup = extractDefaultFirewallRules(rawText);
    }
    if (t.key === 'natGateway') {
      natGatewaySolutionJsonIndices = extractSplitIndices(rawText, true);
    }
  }

  const natBicepPath = resolveInsideRoot(sourceRoot, join(sourceRoot, 'src/add-ons/nat-gateway/solution.bicep'));
  if (!natBicepPath || !existsSync(natBicepPath)) {
    throw new Error('Missing src/add-ons/nat-gateway/solution.bicep');
  }
  const natModPath = resolveInsideRoot(sourceRoot, join(sourceRoot, NAT_GW_MODULE_BICEP));
  if (!natModPath || !existsSync(natModPath)) {
    throw new Error(`Missing ${NAT_GW_MODULE_BICEP}`);
  }
  const natSolutionBicepIndices = extractSplitIndices(readTextBounded(natBicepPath, maxBicepBytes, 'nat-gateway/solution.bicep'), false);
  const natModuleBicepIndices = extractSplitIndices(readTextBounded(natModPath, maxBicepBytes, NAT_GW_MODULE_BICEP), false);

  return {
    schema: 'missionlz-schema-snapshot/v1',
    source: 'https://github.com/Azure/missionlz',
    ref: normRef,
    templates,
    natGatewayQuirk: {
      parameterName: 'hubVirtualNetworkResourceId',
      solutionJsonSplitIndices: natGatewaySolutionJsonIndices,
      solutionBicepSplitIndices: natSolutionBicepIndices,
      moduleBicepSplitIndices: natModuleBicepIndices,
      hasSubnetIndex10: natGatewaySolutionJsonIndices.includes(10) && natSolutionBicepIndices.includes(10),
    },
    defaultFirewallCollectionGroup,
    privateDnsZones: extractPrivateDnsZoneKeys(sourceRoot, maxBicepBytes),
    cmkInvariants: extractCmkInvariants(sourceRoot, maxBicepBytes),
  };
}

function parseArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i++) {
    const flag = argv[i];
    if (flag === '--source' || flag === '--ref' || flag === '--out' || flag === '--check') {
      const key = flag.slice(2);
      opts[key] = argv[++i];
    } else {
      throw new Error(`Unknown argument: ${flag}`);
    }
  }
  return opts;
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1]);
if (isMain) {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.source || !opts.ref || (!opts.out && !opts.check) || (opts.out && opts.check)) {
    console.error('Usage: node scripts/deploy/extract-missionlz-snapshot.mjs --source <dir> --ref <sha40> (--out <path> | --check <path>)');
    process.exit(2);
  }
  const snap = extractMissionLzSnapshot(opts.source, opts.ref);
  const rendered = `${JSON.stringify(snap, null, 2)}\n`;
  if (opts.check) {
    if (!existsSync(opts.check)) {
      console.error(`snapshot missing: ${opts.check}`);
      process.exit(1);
    }
    const existing = readFileSync(opts.check, 'utf8').replace(/\r\n/g, '\n');
    if (existing !== rendered) {
      console.error(`snapshot drift detected against ${opts.check}`);
      process.exit(1);
    }
    console.log(`OK missionlz snapshot matches ${snap.ref}`);
  } else {
    mkdirSync(dirname(opts.out), { recursive: true });
    writeFileSync(opts.out, rendered, 'utf8');
    console.log(`wrote ${opts.out}`);
  }
}
