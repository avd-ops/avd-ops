// Offline extractor for the pinned Azure/FederalAVD v1 template schema snapshot.
// Pure Node ESM with zero network access and zero runtime coupling to external repositories.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
// Usage:
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --out <path>
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --check <path>
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --full-out <path>
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --full-check <path>
import { readFileSync, writeFileSync, existsSync, mkdirSync, statSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

export const V1_TEMPLATES = [
  { key: 'networking', path: 'deployments/networking/networking.json', bicep: 'deployments/networking/networking.bicep' },
  { key: 'sharedServices', path: 'deployments/sharedServices/sharedServices.json', bicep: 'deployments/sharedServices/sharedServices.bicep' },
  { key: 'hostpoolPoc', path: 'deployments/hostpoolPoc/hostpoolPoc.json', bicep: 'deployments/hostpoolPoc/hostpoolPoc.bicep' },
  { key: 'hostpool', path: 'deployments/hostpools/hostpool.json', bicep: 'deployments/hostpools/hostpool.bicep' },
  { key: 'automatedHostPool', path: 'deployments/automatedHostPools/automatedHostPool.json', bicep: 'deployments/automatedHostPools/automatedHostPool.bicep' },
];

export const ANF_POOL_BICEP = 'deployments/shared/modules/resourceModules/netApp/netAppAccounts/capacityPools/deploy.bicep';
export const DEFAULT_MAX_JSON_BYTES = 4194304;
export const DEFAULT_MAX_DEPTH = 64;
export const DEFAULT_MAX_BICEP_BYTES = 1048576;
export const DEFAULT_MAX_WALKED_FILES = 500;
export const DEFAULT_MAX_WALKED_BYTES = 16777216;

const SHA40 = /^[0-9a-f]{40}$/i;
const DISALLOWED_JSON_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
const BILLED_DEFAULT_KEYS = [
  'defaultRouting',
  'deployFSLogixStorage',
  'keyVaultEnablePurgeProtection',
  'keyManagementDisks',
  'fslogixKeyManagementStorage',
  'keyVaultRetentionInDays',
  'deployDDoSNetworkProtection',
  'virtualNetworkGatewayOnHub',
  'failedSessionHostCleanupPolicy',
  'enableMonitoring',
  'sessionHostCount',
  'virtualMachineSize',
];
const ALLOWED_VALUE_KEYS = [
  'defaultRouting',
  'keyManagementDisks',
  'fslogixKeyManagementStorage',
  'failedSessionHostCleanupPolicy',
];
const ANF_LINKED_TEMPLATE_KEYS = new Set(['hostpoolPoc', 'hostpool', 'automatedHostPool']);

function assertPositiveInt(value, name) {
  if (!Number.isInteger(value) || value < 1) {
    throw new Error(`${name} must be a positive integer; got ${value}`);
  }
}

function readTextBounded(filePath, maxBytes, label = filePath) {
  assertPositiveInt(maxBytes, 'maxBytes');
  const st = statSync(filePath);
  if (st.size > maxBytes) {
    throw new Error(`File exceeds maximum size (${st.size} > ${maxBytes} bytes): ${label}`);
  }
  const buf = readFileSync(filePath);
  if (buf.length > maxBytes) {
    throw new Error(`File exceeds maximum size (${buf.length} > ${maxBytes} bytes): ${label}`);
  }
  if (
    (buf.length >= 3 && buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf) ||
    (buf.length >= 2 && ((buf[0] === 0xfe && buf[1] === 0xff) || (buf[0] === 0xff && buf[1] === 0xfe)))
  ) {
    throw new Error(`UTF BOM is disallowed: ${label}`);
  }
  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(buf);
  } catch (err) {
    throw new Error(`Invalid UTF-8 in ${label}: ${err.message}`);
  }
  if (text.startsWith('\uFEFF')) {
    throw new Error(`UTF BOM is disallowed: ${label}`);
  }
  return text;
}

function assertStructuralDepth(raw, maxDepth, label) {
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let i = 0; i < raw.length; i++) {
    const ch = raw[i];
    if (inString) {
      if (escaped) {
        escaped = false;
      } else if (ch === '\\') {
        escaped = true;
      } else if (ch === '"') {
        inString = false;
      }
      continue;
    }
    if (ch === '"') {
      inString = true;
    } else if (ch === '{' || ch === '[') {
      depth += 1;
      if (depth > maxDepth) {
        throw new Error(`JSON exceeds maximum depth (${maxDepth}) in ${label}`);
      }
    } else if (ch === '}' || ch === ']') {
      depth = Math.max(0, depth - 1);
    }
  }
}

export function parseJsonBounded(raw, opts = {}) {
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const maxDepth = opts.maxDepth ?? DEFAULT_MAX_DEPTH;
  const label = opts.label || '<json>';
  assertPositiveInt(maxJsonBytes, 'maxJsonBytes');
  assertPositiveInt(maxDepth, 'maxDepth');
  if (typeof raw !== 'string') {
    throw new Error(`Expected JSON string for ${label}`);
  }
  if (raw.startsWith('\uFEFF')) {
    throw new Error(`UTF BOM is disallowed: ${label}`);
  }
  const byteLen = Buffer.byteLength(raw, 'utf8');
  if (byteLen > maxJsonBytes) {
    throw new Error(`JSON exceeds maximum size (${byteLen} > ${maxJsonBytes} bytes): ${label}`);
  }
  assertStructuralDepth(raw, maxDepth, label);
  const parsed = JSON.parse(raw);

  // Iterative stack traversal checks object depth and rejects prototype-pollution keys.
  const stack = [{ value: parsed, depth: 0 }];
  while (stack.length > 0) {
    const { value, depth } = stack.pop();
    if (depth > maxDepth) {
      throw new Error(`JSON exceeds maximum depth (${maxDepth}) in ${label}`);
    }
    if (value && typeof value === 'object') {
      if (Array.isArray(value)) {
        for (let i = 0; i < value.length; i++) {
          stack.push({ value: value[i], depth: depth + 1 });
        }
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

export function readJsonBounded(filePath, opts = {}) {
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const label = opts.label || filePath;
  const text = readTextBounded(filePath, maxJsonBytes, label);
  return parseJsonBounded(text, { ...opts, maxJsonBytes, label });
}

function resolveInsideRoot(sourceRoot, candidatePath) {
  const rootResolved = resolve(sourceRoot);
  const targetResolved = resolve(candidatePath);
  const prefix = rootResolved.endsWith(sep) ? rootResolved : `${rootResolved}${sep}`;
  if (targetResolved !== rootResolved && !targetResolved.startsWith(prefix)) {
    return null;
  }
  return targetResolved;
}

function resolveParamSchema(rawParam, definitions) {
  if (!rawParam || typeof rawParam !== 'object') return {};
  let cur = rawParam;
  const chain = [rawParam];
  for (let i = 0; i < 8 && cur && typeof cur.$ref === 'string'; i++) {
    const m = /^#\/definitions\/(.+)$/.exec(cur.$ref);
    if (!m || !definitions || !Object.prototype.hasOwnProperty.call(definitions, m[1])) break;
    cur = definitions[m[1]];
    if (cur && typeof cur === 'object') chain.push(cur);
  }
  const merged = {};
  for (let i = chain.length - 1; i >= 0; i--) {
    Object.assign(merged, chain[i]);
  }
  return merged;
}

function detectTagParamShape(sourceRoot, bicepRel, opts = {}) {
  const full = resolveInsideRoot(sourceRoot, join(sourceRoot, bicepRel));
  if (!full || !existsSync(full)) return 'flat';
  const maxBicepBytes = opts.maxBicepBytes ?? DEFAULT_MAX_BICEP_BYTES;
  const text = readTextBounded(full, maxBicepBytes, bicepRel);
  return /tags\[\?'Microsoft\.Resources\/resourceGroups'\]/.test(text) ? 'scoped-resourceGroups' : 'flat';
}

function extractAnfDefault(sourceRoot, opts = {}) {
  const full = resolveInsideRoot(sourceRoot, join(sourceRoot, ANF_POOL_BICEP));
  if (!full || !existsSync(full)) return null;
  const maxBicepBytes = opts.maxBicepBytes ?? DEFAULT_MAX_BICEP_BYTES;
  const text = readTextBounded(full, maxBicepBytes, ANF_POOL_BICEP);
  const m = /param\s+sizeTiB\s+int\s*=\s*(\d+)/.exec(text);
  return m ? Number(m[1]) : null;
}

function consumeWalkBudget(budget, relPath, sizeBytes) {
  if (!budget) return;
  budget.files += 1;
  budget.bytes += sizeBytes;
  if (budget.files > budget.maxFiles) {
    throw new Error(`Exceeded maxWalkedFiles (${budget.maxFiles}) while scanning ${relPath}`);
  }
  if (budget.bytes > budget.maxBytes) {
    throw new Error(`Exceeded maxWalkedBytes (${budget.maxBytes}) while scanning ${relPath}`);
  }
}

function walkBicepModules(sourceRoot, relPath, typesSet, visited, opts = {}) {
  const maxBicepBytes = opts.maxBicepBytes ?? DEFAULT_MAX_BICEP_BYTES;
  const budget = opts.walkBudget;
  const cache = opts.bicepCache;
  const full = resolveInsideRoot(sourceRoot, join(sourceRoot, relPath));
  if (!full || visited.has(full) || !existsSync(full)) return;
  visited.add(full);

  let parsed = cache?.get(full);
  if (!parsed) {
    const text = readTextBounded(full, maxBicepBytes, relPath);
    consumeWalkBudget(budget, relPath, Buffer.byteLength(text, 'utf8'));

    const resourceTypes = [];
    const resRe = /^[ \t]*resource[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+'([A-Za-z0-9.]+\/[A-Za-z0-9./-]+)@[^']+'[ \t]*=/gm;
    let m;
    while ((m = resRe.exec(text)) !== null) {
      resourceTypes.push(m[1]);
    }

    const childRels = [];
    const rootAbs = resolve(sourceRoot);
    const rootPrefix = rootAbs.endsWith(sep) ? rootAbs : `${rootAbs}${sep}`;
    const modRe = /^[ \t]*module[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+'([^']+\.bicep)'[ \t]*=/gm;
    while ((m = modRe.exec(text)) !== null) {
      const childAbs = resolveInsideRoot(sourceRoot, join(dirname(full), m[1]));
      if (childAbs && childAbs.startsWith(rootPrefix)) {
        childRels.push(childAbs.slice(rootPrefix.length).replace(/\\/g, '/'));
      }
    }

    parsed = { resourceTypes, childRels };
    cache?.set(full, parsed);
  }

  for (const rt of parsed.resourceTypes) {
    typesSet.add(rt);
  }
  for (const childRel of parsed.childRels) {
    walkBicepModules(sourceRoot, childRel, typesSet, visited, opts);
  }
}

function walkArmResources(resources, typesSet, sourceRoot, baseDir, visitedJson, opts = {}) {
  if (!resources || typeof resources !== 'object') return;
  const linkedCache = opts.linkedJsonCache;
  const stack = [resources];
  while (stack.length > 0) {
    const node = stack.pop();
    if (!node || typeof node !== 'object') continue;
    const items = Array.isArray(node) ? node : Object.values(node);
    for (const item of items) {
      if (!item || typeof item !== 'object') continue;
      if (typeof item.type === 'string' && item.type.trim()) {
        typesSet.add(item.type.trim());
      }
      if (item.resources && typeof item.resources === 'object') {
        stack.push(item.resources);
      }
      if (item.properties && typeof item.properties === 'object') {
        const tpl = item.properties.template;
        if (tpl && typeof tpl === 'object' && tpl.resources && typeof tpl.resources === 'object') {
          stack.push(tpl.resources);
        }
        const tplLink = item.properties.templateLink;
        if (tplLink && typeof tplLink === 'object') {
          const linkRel = typeof tplLink.relativePath === 'string'
            ? tplLink.relativePath
            : (typeof tplLink.uri === 'string' && !/^[a-z]+:/i.test(tplLink.uri) ? tplLink.uri : null);
          if (linkRel) {
            const linkedAbs = resolveInsideRoot(sourceRoot, join(baseDir, linkRel)) || resolveInsideRoot(sourceRoot, join(sourceRoot, linkRel));
            if (linkedAbs && !visitedJson.has(linkedAbs) && existsSync(linkedAbs)) {
              visitedJson.add(linkedAbs);
              let linkedResources;
              if (linkedCache?.has(linkedAbs)) {
                linkedResources = linkedCache.get(linkedAbs);
              } else {
                const linkedBytes = statSync(linkedAbs).size;
                consumeWalkBudget(opts.walkBudget, linkRel, linkedBytes);
                const linkedArm = readJsonBounded(linkedAbs, { ...opts, label: linkRel });
                linkedResources = linkedArm && linkedArm.resources ? linkedArm.resources : null;
                linkedCache?.set(linkedAbs, linkedResources);
              }
              if (linkedResources) {
                stack.push(linkedResources);
              }
            }
          }
        }
      }
    }
  }
}

function validateRef(ref) {
  if (!SHA40.test(String(ref || ''))) {
    throw new Error(`--ref must be an exact 40-character hex commit SHA; got "${ref}"`);
  }
  return String(ref).toLowerCase();
}

export function extractSnapshot(sourceRoot, ref, opts = {}) {
  const normRef = validateRef(ref);
  const templates = {};
  for (const t of V1_TEMPLATES) {
    const armPath = resolveInsideRoot(sourceRoot, join(sourceRoot, t.path));
    if (!armPath || !existsSync(armPath)) {
      throw new Error(`Missing template file: ${t.path}`);
    }
    const arm = readJsonBounded(armPath, { ...opts, label: t.path });
    const params = arm.parameters && typeof arm.parameters === 'object' ? arm.parameters : {};
    const defs = arm.definitions && typeof arm.definitions === 'object' ? arm.definitions : {};
    const names = Object.keys(params).sort();
    const requiredParams = names.filter((k) => !Object.prototype.hasOwnProperty.call(params[k], 'defaultValue'));
    const secureStringParams = names.filter((k) => {
      const resolved = resolveParamSchema(params[k], defs);
      return String(resolved.type || '').toLowerCase() === 'securestring';
    });
    const idResolved = params.identitySolution ? resolveParamSchema(params.identitySolution, defs) : null;
    const billedDefaults = {};
    for (const k of BILLED_DEFAULT_KEYS) {
      if (Object.prototype.hasOwnProperty.call(params, k) && Object.prototype.hasOwnProperty.call(params[k], 'defaultValue')) {
        billedDefaults[k] = params[k].defaultValue;
      }
    }
    const allowedValues = {};
    for (const k of ALLOWED_VALUE_KEYS) {
      if (Object.prototype.hasOwnProperty.call(params, k)) {
        const resolved = resolveParamSchema(params[k], defs);
        if (Array.isArray(resolved.allowedValues)) {
          allowedValues[k] = [...resolved.allowedValues];
        }
      }
    }
    const entry = {
      path: t.path,
      totalParams: names.length,
      requiredParams,
      secureStringParams,
      identitySolutionAllowed: idResolved && Array.isArray(idResolved.allowedValues) ? [...idResolved.allowedValues] : [],
      allowedValues,
      tagParamShape: detectTagParamShape(sourceRoot, t.bicep, opts),
      billedDefaults,
      outputs: Object.keys(arm.outputs || {}).sort(),
    };
    if (t.key === 'networking' && params.vnetAddressPrefixes && params.subnets) {
      const vp = resolveParamSchema(params.vnetAddressPrefixes, defs);
      const sp = resolveParamSchema(params.subnets, defs);
      entry.networkingShape = {
        vnetAddressPrefixesType: String(vp.type || '').toLowerCase(),
        subnetsType: String(sp.type || '').toLowerCase(),
        subnetPurposes: ['hosts', 'privateEndpoints', 'functionApp'],
      };
    }
    templates[t.key] = entry;
  }
  return {
    schema: 'federalavd-schema-snapshot/v1',
    source: 'https://github.com/Azure/FederalAVD',
    ref: normRef,
    anfPoolSizeTiBDefault: extractAnfDefault(sourceRoot, opts),
    templates,
  };
}

export function extractFullParamSnapshot(sourceRoot, ref, opts = {}) {
  const normRef = validateRef(ref);
  const walkOpts = {
    ...opts,
    walkBudget: opts.walkBudget || {
      files: 0,
      bytes: 0,
      maxFiles: opts.maxWalkedFiles ?? DEFAULT_MAX_WALKED_FILES,
      maxBytes: opts.maxWalkedBytes ?? DEFAULT_MAX_WALKED_BYTES,
    },
    bicepCache: opts.bicepCache || new Map(),
    linkedJsonCache: opts.linkedJsonCache || new Map(),
  };
  const templates = {};
  for (const t of V1_TEMPLATES) {
    const armPath = resolveInsideRoot(sourceRoot, join(sourceRoot, t.path));
    if (!armPath || !existsSync(armPath)) {
      throw new Error(`Missing template file: ${t.path}`);
    }
    const arm = readJsonBounded(armPath, { ...opts, label: t.path });
    const rawParams = arm.parameters && typeof arm.parameters === 'object' ? arm.parameters : {};
    const defs = arm.definitions && typeof arm.definitions === 'object' ? arm.definitions : {};
    const names = Object.keys(rawParams).sort();
    const requiredParams = [];
    const secureStringParams = [];
    const parameters = {};

    for (const name of names) {
      const raw = rawParams[name] && typeof rawParams[name] === 'object' ? rawParams[name] : {};
      const resolved = resolveParamSchema(raw, defs);
      const paramType = String(resolved.type || '').toLowerCase();
      const required = !Object.prototype.hasOwnProperty.call(raw, 'defaultValue');
      const secureString = paramType === 'securestring';
      if (required) requiredParams.push(name);
      if (secureString) secureStringParams.push(name);

      const entry = {
        type: paramType,
        required,
        secureString,
      };
      if (!secureString && Object.prototype.hasOwnProperty.call(raw, 'defaultValue')) {
        entry.defaultValue = raw.defaultValue;
      }
      if (Array.isArray(resolved.allowedValues)) {
        entry.allowedValues = [...resolved.allowedValues];
      }
      for (const boundKey of ['minValue', 'maxValue', 'minLength', 'maxLength']) {
        if (typeof resolved[boundKey] === 'number') {
          entry[boundKey] = resolved[boundKey];
        }
      }
      parameters[name] = entry;
    }

    const resourceTypesSet = new Set();
    const visitedJson = new Set([armPath]);
    walkArmResources(arm.resources, resourceTypesSet, sourceRoot, dirname(armPath), visitedJson, walkOpts);

    const visitedBicep = new Set();
    walkBicepModules(sourceRoot, t.bicep, resourceTypesSet, visitedBicep, walkOpts);
    if (ANF_LINKED_TEMPLATE_KEYS.has(t.key)) {
      walkBicepModules(sourceRoot, ANF_POOL_BICEP, resourceTypesSet, visitedBicep, walkOpts);
    }

    templates[t.key] = {
      path: t.path,
      tagParamShape: detectTagParamShape(sourceRoot, t.bicep, opts),
      totalParams: names.length,
      requiredParams,
      secureStringParams,
      outputs: Object.keys(arm.outputs || {}).sort(),
      resourceTypes: [...resourceTypesSet].sort(),
      parameters,
    };
  }

  return {
    schema: 'federalavd-template-params-snapshot/v1',
    source: 'https://github.com/Azure/FederalAVD',
    ref: normRef,
    anfPoolSizeTiBDefault: extractAnfDefault(sourceRoot, opts),
    templates,
  };
}

function parseArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i++) {
    const flag = argv[i];
    if (
      flag === '--source' ||
      flag === '--ref' ||
      flag === '--out' ||
      flag === '--check' ||
      flag === '--full-out' ||
      flag === '--full-check' ||
      flag === '--max-json-bytes' ||
      flag === '--max-depth' ||
      flag === '--max-bicep-bytes'
    ) {
      const key = flag.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      opts[key] = argv[++i];
    } else {
      throw new Error(`Unknown argument: ${flag}`);
    }
  }
  return opts;
}

function checkOrWrite(mode, targetPath, obj, label) {
  const rendered = `${JSON.stringify(obj, null, 2)}\n`;
  if (mode === 'check') {
    if (!existsSync(targetPath)) {
      console.error(`${label} missing: ${targetPath}`);
      process.exit(1);
    }
    const existing = readFileSync(targetPath, 'utf8').replace(/\r\n/g, '\n');
    if (existing !== rendered) {
      console.error(`${label} drift detected against ${targetPath}`);
      process.exit(1);
    }
    console.log(`OK ${label} matches ${obj.ref}`);
  } else {
    mkdirSync(dirname(targetPath), { recursive: true });
    writeFileSync(targetPath, rendered, 'utf8');
    console.log(`wrote ${targetPath}`);
  }
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1]);
if (isMain) {
  const opts = parseArgs(process.argv.slice(2));
  const hasSlim = Boolean(opts.out || opts.check);
  const hasFull = Boolean(opts.fullOut || opts.fullCheck);
  if (!opts.source || !opts.ref || (!hasSlim && !hasFull) || (opts.out && opts.check) || (opts.fullOut && opts.fullCheck)) {
    console.error('Usage: node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> (--out <path> | --check <path>) [--full-out <path> | --full-check <path>]');
    process.exit(2);
  }
  const extractOpts = {};
  if (opts.maxJsonBytes !== undefined) extractOpts.maxJsonBytes = Number(opts.maxJsonBytes);
  if (opts.maxDepth !== undefined) extractOpts.maxDepth = Number(opts.maxDepth);
  if (opts.maxBicepBytes !== undefined) extractOpts.maxBicepBytes = Number(opts.maxBicepBytes);

  if (opts.out) checkOrWrite('out', opts.out, extractSnapshot(opts.source, opts.ref, extractOpts), 'snapshot');
  if (opts.check) checkOrWrite('check', opts.check, extractSnapshot(opts.source, opts.ref, extractOpts), 'snapshot');
  if (opts.fullOut) checkOrWrite('out', opts.fullOut, extractFullParamSnapshot(opts.source, opts.ref, extractOpts), 'full snapshot');
  if (opts.fullCheck) checkOrWrite('check', opts.fullCheck, extractFullParamSnapshot(opts.source, opts.ref, extractOpts), 'full snapshot');
}
