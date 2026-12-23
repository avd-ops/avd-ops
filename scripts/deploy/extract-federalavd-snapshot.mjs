// Offline extractor for the pinned Azure/FederalAVD v1 template schema snapshot.
// Pure Node ESM with zero network access and zero runtime coupling to external repositories.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
// Usage:
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --out <path>
//   node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> --check <path>
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';

export const V1_TEMPLATES = [
  { key: 'networking', path: 'deployments/networking/networking.json', bicep: 'deployments/networking/networking.bicep' },
  { key: 'sharedServices', path: 'deployments/sharedServices/sharedServices.json', bicep: 'deployments/sharedServices/sharedServices.bicep' },
  { key: 'hostpoolPoc', path: 'deployments/hostpoolPoc/hostpoolPoc.json', bicep: 'deployments/hostpoolPoc/hostpoolPoc.bicep' },
  { key: 'hostpool', path: 'deployments/hostpools/hostpool.json', bicep: 'deployments/hostpools/hostpool.bicep' },
  { key: 'automatedHostPool', path: 'deployments/automatedHostPools/automatedHostPool.json', bicep: 'deployments/automatedHostPools/automatedHostPool.bicep' },
];

export const ANF_POOL_BICEP = 'deployments/shared/modules/resourceModules/netApp/netAppAccounts/capacityPools/deploy.bicep';
const SHA40 = /^[0-9a-f]{40}$/i;
const BILLED_DEFAULT_KEYS = [
  'defaultRouting',
  'deployFSLogixStorage',
  'keyVaultEnablePurgeProtection',
  'keyManagementDisks',
  'failedSessionHostCleanupPolicy',
  'enableMonitoring',
  'sessionHostCount',
  'virtualMachineSize',
];

function detectTagParamShape(sourceRoot, bicepRel) {
  const full = join(sourceRoot, bicepRel);
  if (!existsSync(full)) return 'flat';
  const text = readFileSync(full, 'utf8');
  return /tags\[\?'Microsoft\.Resources\/resourceGroups'\]/.test(text) ? 'scoped-resourceGroups' : 'flat';
}

function extractAnfDefault(sourceRoot) {
  const full = join(sourceRoot, ANF_POOL_BICEP);
  if (!existsSync(full)) return null;
  const text = readFileSync(full, 'utf8');
  const m = /param\s+sizeTiB\s+int\s*=\s*(\d+)/.exec(text);
  return m ? Number(m[1]) : null;
}

export function extractSnapshot(sourceRoot, ref) {
  if (!SHA40.test(String(ref || ''))) {
    throw new Error(`--ref must be an exact 40-character hex commit SHA; got "${ref}"`);
  }
  const templates = {};
  for (const t of V1_TEMPLATES) {
    const armPath = join(sourceRoot, t.path);
    if (!existsSync(armPath)) {
      throw new Error(`Missing template file: ${t.path}`);
    }
    const arm = JSON.parse(readFileSync(armPath, 'utf8'));
    const params = arm.parameters || {};
    const names = Object.keys(params).sort();
    const requiredParams = names.filter((k) => !Object.prototype.hasOwnProperty.call(params[k], 'defaultValue'));
    const secureStringParams = names.filter((k) => String(params[k].type || '').toLowerCase() === 'securestring');
    const idParam = params.identitySolution;
    const billedDefaults = {};
    for (const k of BILLED_DEFAULT_KEYS) {
      if (Object.prototype.hasOwnProperty.call(params, k) && Object.prototype.hasOwnProperty.call(params[k], 'defaultValue')) {
        billedDefaults[k] = params[k].defaultValue;
      }
    }
    templates[t.key] = {
      path: t.path,
      totalParams: names.length,
      requiredParams,
      secureStringParams,
      identitySolutionAllowed: idParam && Array.isArray(idParam.allowedValues) ? [...idParam.allowedValues] : [],
      tagParamShape: detectTagParamShape(sourceRoot, t.bicep),
      billedDefaults,
      outputs: Object.keys(arm.outputs || {}).sort(),
    };
  }
  return {
    schema: 'federalavd-schema-snapshot/v1',
    source: 'https://github.com/Azure/FederalAVD',
    ref: String(ref).toLowerCase(),
    anfPoolSizeTiBDefault: extractAnfDefault(sourceRoot),
    templates,
  };
}

function parseArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i++) {
    const flag = argv[i];
    if (flag === '--source' || flag === '--ref' || flag === '--out' || flag === '--check') {
      opts[flag.slice(2)] = argv[++i];
    } else {
      throw new Error(`Unknown argument: ${flag}`);
    }
  }
  return opts;
}

if (import.meta.url === `file:///${process.argv[1].replace(/\\/g, '/')}` || process.argv[1]?.endsWith('extract-federalavd-snapshot.mjs')) {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.source || !opts.ref || (!opts.out && !opts.check) || (opts.out && opts.check)) {
    console.error('Usage: node scripts/deploy/extract-federalavd-snapshot.mjs --source <dir> --ref <sha40> (--out <path> | --check <path>)');
    process.exit(2);
  }
  const snap = extractSnapshot(opts.source, opts.ref);
  const rendered = `${JSON.stringify(snap, null, 2)}\n`;
  if (opts.check) {
    if (!existsSync(opts.check)) {
      console.error(`Snapshot missing: ${opts.check}`);
      process.exit(1);
    }
    const existing = readFileSync(opts.check, 'utf8').replace(/\r\n/g, '\n');
    if (existing !== rendered) {
      console.error(`Snapshot drift detected against ${opts.check}`);
      process.exit(1);
    }
    console.log(`OK snapshot matches ${opts.ref}`);
  } else {
    mkdirSync(dirname(opts.out), { recursive: true });
    writeFileSync(opts.out, rendered, 'utf8');
    console.log(`wrote ${opts.out}`);
  }
}
