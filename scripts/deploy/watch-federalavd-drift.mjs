// Offline/CI evaluator and fixed-template issue renderer for Azure/FederalAVD upstream drift.
// Pure Node ESM with zero external dependencies and zero upstream code execution.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
// Usage:
//   node scripts/deploy/watch-federalavd-drift.mjs --upstream-dir <dir> --out <verdict.json>
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  DEFAULT_MAX_DEPTH,
  DEFAULT_MAX_JSON_BYTES,
  extractFullParamSnapshot,
  extractSnapshot,
  readJsonBounded,
} from './extract-federalavd-snapshot.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const DEFAULT_SLIM_SNAPSHOT_PATH = join(root, 'site', 'deploy', 'federalavd-schema-snapshot.json');
const DEFAULT_FULL_SNAPSHOT_PATH = join(root, 'tests', 'deploy', 'fixtures', 'federalavd-template-params.snapshot.json');

export const VERDICT_SCHEMA = 'federalavd-upstream-watch-verdict/v1';
export const CLASSIFICATIONS = Object.freeze([
  'no-drift',
  'non-contract-change',
  'contract-drift',
  'pin-unreachable',
  'extractor-error',
]);
export const TEMPLATE_KEYS = Object.freeze([
  'global',
  'networking',
  'sharedServices',
  'hostpoolPoc',
  'hostpool',
  'automatedHostPool',
]);
export const CATEGORIES = Object.freeze([
  'anfDefault',
  'tagParamShape',
  'requiredParams',
  'secureStringParams',
  'allowedValues',
  'billedDefaults',
  'outputs',
  'resourceTypes',
  'paramSchema',
  'pin',
  'extractor',
]);
export const CHANGE_KINDS = Object.freeze([
  'added',
  'removed',
  'changed',
  'unreachable',
  'error',
]);
export const MAX_CHANGES = 200;
export const UNSAFE_IDENTIFIER_TOKEN = 'unsafe-identifier-omitted';
export const SAFE_IDENTIFIER_RE = /^[A-Za-z0-9._:/-]{1,128}$/;
const SHA40_LOWER_RE = /^[0-9a-f]{40}$/;
const SHA64_LOWER_RE = /^[0-9a-f]{64}$/;
const ORIGIN_URL_RE = /^https:\/\/github\.com\/Azure\/FederalAVD(?:\.git)?$/;
const MODEL_TEMPLATE_KEYS = ['networking', 'sharedServices', 'hostpoolPoc', 'hostpool', 'automatedHostPool'];

export function classifyExtractorError(err) {
  const msg = typeof err?.message === 'string' ? err.message : '';
  if (/Exceeded maxWalkedFiles/i.test(msg)) return 'max-walked-files';
  if (/Exceeded maxWalkedBytes/i.test(msg)) return 'max-walked-bytes';
  if (/exceeds maximum size/i.test(msg)) return 'max-file-bytes';
  if (/exceeds maximum depth/i.test(msg)) return 'max-json-depth';
  if (/Disallowed JSON key/i.test(msg)) return 'disallowed-json-key';
  if (/UTF BOM is disallowed/i.test(msg)) return 'utf-bom';
  if (/Invalid UTF-8/i.test(msg)) return 'invalid-utf8';
  if (/Missing template file/i.test(msg)) return 'missing-template';
  return 'extractor-exception';
}

export function sanitizeIdentifier(raw) {
  if (typeof raw !== 'string') return UNSAFE_IDENTIFIER_TOKEN;
  if (raw.includes('${{') || raw.includes('..') || !SAFE_IDENTIFIER_RE.test(raw)) {
    return UNSAFE_IDENTIFIER_TOKEN;
  }
  return raw;
}

export function computeDriftHash(classification, pinnedSha40, changes) {
  const canonical = JSON.stringify({
    classification,
    pinnedSha40,
    changes: (changes || []).map((c) => ({
      templateKey: c.templateKey,
      category: c.category,
      field: c.field,
      changeKind: c.changeKind,
    })),
  });
  return createHash('sha256').update(canonical, 'utf8').digest('hex');
}

export function validateWatcherVerdict(verdict) {
  if (!verdict || typeof verdict !== 'object' || Array.isArray(verdict)) {
    throw new Error('Verdict must be a JSON object');
  }
  const allowedTop = new Set(['schema', 'classification', 'pinnedSha40', 'upstreamHeadSha40', 'driftHash', 'changes']);
  for (const k of Object.keys(verdict)) {
    if (!allowedTop.has(k)) {
      throw new Error(`Unexpected verdict property: ${k}`);
    }
  }
  if (verdict.schema !== VERDICT_SCHEMA) {
    throw new Error(`Invalid verdict schema: ${verdict.schema}`);
  }
  if (!CLASSIFICATIONS.includes(verdict.classification)) {
    throw new Error(`Invalid classification: ${verdict.classification}`);
  }
  if (typeof verdict.pinnedSha40 !== 'string' || !SHA40_LOWER_RE.test(verdict.pinnedSha40)) {
    throw new Error(`Invalid pinnedSha40: ${verdict.pinnedSha40}`);
  }
  const allowNullHead = verdict.classification === 'pin-unreachable' || verdict.classification === 'extractor-error';
  if (verdict.upstreamHeadSha40 === null) {
    if (!allowNullHead) {
      throw new Error(`upstreamHeadSha40 cannot be null for classification ${verdict.classification}`);
    }
  } else if (typeof verdict.upstreamHeadSha40 !== 'string' || !SHA40_LOWER_RE.test(verdict.upstreamHeadSha40)) {
    throw new Error(`Invalid upstreamHeadSha40: ${verdict.upstreamHeadSha40}`);
  }
  if (!Array.isArray(verdict.changes) || verdict.changes.length > MAX_CHANGES) {
    throw new Error(`Verdict changes must be an array of <= ${MAX_CHANGES} items`);
  }
  for (let i = 0; i < verdict.changes.length; i++) {
    const c = verdict.changes[i];
    if (!c || typeof c !== 'object' || Array.isArray(c)) {
      throw new Error(`changes[${i}] must be an object`);
    }
    if (!TEMPLATE_KEYS.includes(c.templateKey)) {
      throw new Error(`changes[${i}].templateKey invalid: ${c.templateKey}`);
    }
    if (!CATEGORIES.includes(c.category)) {
      throw new Error(`changes[${i}].category invalid: ${c.category}`);
    }
    if (!CHANGE_KINDS.includes(c.changeKind)) {
      throw new Error(`changes[${i}].changeKind invalid: ${c.changeKind}`);
    }
    if (typeof c.field !== 'string' || !SAFE_IDENTIFIER_RE.test(c.field) || c.field.includes('${{')) {
      throw new Error(`changes[${i}].field unsafe or invalid`);
    }
  }
  if (typeof verdict.driftHash !== 'string' || !SHA64_LOWER_RE.test(verdict.driftHash)) {
    throw new Error(`Invalid driftHash: ${verdict.driftHash}`);
  }
  const expectedHash = computeDriftHash(verdict.classification, verdict.pinnedSha40, verdict.changes);
  if (verdict.driftHash !== expectedHash) {
    throw new Error('Verdict driftHash mismatch');
  }
  return verdict;
}

function ordinalCompare(a, b) {
  return a < b ? -1 : a > b ? 1 : 0;
}

function buildVerdict(classification, pinnedSha40, upstreamHeadSha40, rawChanges) {
  const deduped = new Map();
  for (const c of rawChanges) {
    const item = {
      templateKey: c.templateKey,
      category: c.category,
      field: sanitizeIdentifier(c.field),
      changeKind: c.changeKind,
    };
    const key = `${item.templateKey}|${item.category}|${item.field}|${item.changeKind}`;
    if (!deduped.has(key)) deduped.set(key, item);
  }
  const changes = [...deduped.values()]
    .sort((a, b) =>
      ordinalCompare(a.templateKey, b.templateKey) ||
      ordinalCompare(a.category, b.category) ||
      ordinalCompare(a.field, b.field) ||
      ordinalCompare(a.changeKind, b.changeKind)
    )
    .slice(0, MAX_CHANGES);
  const driftHash = computeDriftHash(classification, pinnedSha40, changes);
  return validateWatcherVerdict({
    schema: VERDICT_SCHEMA,
    classification,
    pinnedSha40,
    upstreamHeadSha40,
    driftHash,
    changes,
  });
}

function runGitReadonly(repoDir, args) {
  const nullDev = process.platform === 'win32' ? 'NUL' : '/dev/null';
  const out = execFileSync(
    'git',
    [
      '-C',
      repoDir,
      '-c',
      'core.hooksPath=/dev/null',
      '-c',
      'core.fsmonitor=false',
      '-c',
      'core.symlinks=false',
      '-c',
      'submodule.recurse=false',
      '-c',
      'fetch.recurseSubmodules=false',
      ...args,
    ],
    {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
      env: {
        ...process.env,
        GIT_CONFIG_NOSYSTEM: '1',
        GIT_CONFIG_GLOBAL: nullDev,
        GIT_TERMINAL_PROMPT: '0',
      },
    }
  );
  return out.trim();
}

function jsonEqual(a, b) {
  return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
}

function diffSets(changes, templateKey, category, oldList, newList) {
  const oldSet = new Set(Array.isArray(oldList) ? oldList : []);
  const newSet = new Set(Array.isArray(newList) ? newList : []);
  for (const item of oldSet) {
    if (!newSet.has(item)) {
      changes.push({ templateKey, category, field: item, changeKind: 'removed' });
    }
  }
  for (const item of newSet) {
    if (!oldSet.has(item)) {
      changes.push({ templateKey, category, field: item, changeKind: 'added' });
    }
  }
}

function diffMaps(changes, templateKey, category, oldMap, newMap) {
  const a = oldMap && typeof oldMap === 'object' ? oldMap : {};
  const b = newMap && typeof newMap === 'object' ? newMap : {};
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  for (const k of keys) {
    const inA = Object.prototype.hasOwnProperty.call(a, k);
    const inB = Object.prototype.hasOwnProperty.call(b, k);
    if (inA && !inB) {
      changes.push({ templateKey, category, field: k, changeKind: 'removed' });
    } else if (!inA && inB) {
      changes.push({ templateKey, category, field: k, changeKind: 'added' });
    } else if (!jsonEqual(a[k], b[k])) {
      changes.push({ templateKey, category, field: k, changeKind: 'changed' });
    }
  }
}

export function evaluateUpstreamDrift(opts = {}) {
  const slimSnapshotPath = opts.slimSnapshotPath || DEFAULT_SLIM_SNAPSHOT_PATH;
  const fullSnapshotPath = opts.fullSnapshotPath || DEFAULT_FULL_SNAPSHOT_PATH;
  const maxJsonBytes = opts.maxJsonBytes ?? DEFAULT_MAX_JSON_BYTES;
  const maxDepth = opts.maxDepth ?? DEFAULT_MAX_DEPTH;

  let slimSnap;
  let fullSnap;
  let pinnedSha40 = typeof opts.pinnedSha40 === 'string' ? opts.pinnedSha40.toLowerCase() : '';
  try {
    slimSnap = readJsonBounded(slimSnapshotPath, { maxJsonBytes, maxDepth, label: 'slimSnapshot' });
    if (!pinnedSha40 && typeof slimSnap?.ref === 'string') {
      pinnedSha40 = slimSnap.ref.toLowerCase();
    }
    fullSnap = readJsonBounded(fullSnapshotPath, { maxJsonBytes, maxDepth, label: 'fullSnapshot' });
  } catch (err) {
    if (typeof opts.onExtractorError === 'function') {
      opts.onExtractorError(classifyExtractorError(err));
    }
    if (!SHA40_LOWER_RE.test(pinnedSha40)) {
      pinnedSha40 = '0'.repeat(40);
    }
    return buildVerdict('extractor-error', pinnedSha40, null, [
      { templateKey: 'global', category: 'extractor', field: 'committed-snapshots', changeKind: 'error' },
    ]);
  }

  if (!SHA40_LOWER_RE.test(pinnedSha40)) {
    throw new Error(`pinnedSha40 must be a 40-character lowercase hex SHA; got "${pinnedSha40}"`);
  }

  const slimRef = typeof slimSnap?.ref === 'string' ? slimSnap.ref.toLowerCase() : '';
  const fullRef = typeof fullSnap?.ref === 'string' ? fullSnap.ref.toLowerCase() : '';
  if (!SHA40_LOWER_RE.test(slimRef) || !SHA40_LOWER_RE.test(fullRef) || slimRef !== fullRef) {
    return buildVerdict('extractor-error', pinnedSha40, null, [
      { templateKey: 'global', category: 'extractor', field: 'snapshot-ref-mismatch', changeKind: 'error' },
    ]);
  }

  const upstreamDir = opts.upstreamDir;
  if (!upstreamDir || !existsSync(upstreamDir) || !statSync(upstreamDir).isDirectory()) {
    return buildVerdict('pin-unreachable', pinnedSha40, null, [
      { templateKey: 'global', category: 'pin', field: 'upstream-dir', changeKind: 'unreachable' },
    ]);
  }

  let originUrl = '';
  let headSha = '';
  try {
    originUrl = runGitReadonly(upstreamDir, ['remote', 'get-url', 'origin']);
    if (!ORIGIN_URL_RE.test(originUrl)) {
      return buildVerdict('pin-unreachable', pinnedSha40, null, [
        { templateKey: 'global', category: 'pin', field: 'origin-url', changeKind: 'unreachable' },
      ]);
    }
    const rawHead = runGitReadonly(upstreamDir, ['rev-parse', 'HEAD']).toLowerCase();
    if (!SHA40_LOWER_RE.test(rawHead)) {
      return buildVerdict('pin-unreachable', pinnedSha40, null, [
        { templateKey: 'global', category: 'pin', field: 'head-sha', changeKind: 'unreachable' },
      ]);
    }
    headSha = rawHead;
    runGitReadonly(upstreamDir, ['cat-file', '-e', `${pinnedSha40}^{commit}`]);
  } catch {
    return buildVerdict('pin-unreachable', pinnedSha40, headSha || null, [
      { templateKey: 'global', category: 'pin', field: 'pinnedSha40', changeKind: 'unreachable' },
    ]);
  }

  let headSlim;
  let headFull;
  try {
    headSlim = extractSnapshot(upstreamDir, headSha, { maxJsonBytes, maxDepth });
    headFull = extractFullParamSnapshot(upstreamDir, headSha, { maxJsonBytes, maxDepth });
  } catch (err) {
    if (typeof opts.onExtractorError === 'function') {
      opts.onExtractorError(classifyExtractorError(err));
    }
    return buildVerdict('extractor-error', pinnedSha40, headSha, [
      { templateKey: 'global', category: 'extractor', field: 'snapshot-extract', changeKind: 'error' },
    ]);
  }

  const changes = [];
  if (slimSnap.anfPoolSizeTiBDefault !== headSlim.anfPoolSizeTiBDefault || fullSnap.anfPoolSizeTiBDefault !== headFull.anfPoolSizeTiBDefault) {
    changes.push({ templateKey: 'global', category: 'anfDefault', field: 'anfPoolSizeTiBDefault', changeKind: 'changed' });
  }

  for (const tKey of MODEL_TEMPLATE_KEYS) {
    const slimOld = slimSnap.templates?.[tKey];
    const slimNew = headSlim.templates?.[tKey];
    const fullOld = fullSnap.templates?.[tKey];
    const fullNew = headFull.templates?.[tKey];
    if (!slimOld || !slimNew || !fullOld || !fullNew) {
      return buildVerdict('extractor-error', pinnedSha40, headSha, [
        { templateKey: tKey, category: 'extractor', field: 'template-entry', changeKind: 'error' },
      ]);
    }

    if (slimOld.tagParamShape !== slimNew.tagParamShape || fullOld.tagParamShape !== fullNew.tagParamShape) {
      changes.push({ templateKey: tKey, category: 'tagParamShape', field: 'tagParamShape', changeKind: 'changed' });
    }

    diffSets(changes, tKey, 'requiredParams', fullOld.requiredParams, fullNew.requiredParams);
    diffSets(changes, tKey, 'requiredParams', slimOld.requiredParams, slimNew.requiredParams);
    diffSets(changes, tKey, 'secureStringParams', fullOld.secureStringParams, fullNew.secureStringParams);
    diffSets(changes, tKey, 'secureStringParams', slimOld.secureStringParams, slimNew.secureStringParams);

    if (!jsonEqual(slimOld.identitySolutionAllowed, slimNew.identitySolutionAllowed)) {
      changes.push({ templateKey: tKey, category: 'allowedValues', field: 'identitySolution', changeKind: 'changed' });
    }
    diffMaps(changes, tKey, 'allowedValues', slimOld.allowedValues, slimNew.allowedValues);
    diffMaps(changes, tKey, 'billedDefaults', slimOld.billedDefaults, slimNew.billedDefaults);
    diffSets(changes, tKey, 'outputs', fullOld.outputs, fullNew.outputs);
    diffSets(changes, tKey, 'outputs', slimOld.outputs, slimNew.outputs);
    diffSets(changes, tKey, 'resourceTypes', fullOld.resourceTypes, fullNew.resourceTypes);

    const oldParams = fullOld.parameters && typeof fullOld.parameters === 'object' ? fullOld.parameters : {};
    const newParams = fullNew.parameters && typeof fullNew.parameters === 'object' ? fullNew.parameters : {};
    diffSets(changes, tKey, 'paramSchema', Object.keys(oldParams), Object.keys(newParams));
    for (const pName of Object.keys(oldParams)) {
      if (!Object.prototype.hasOwnProperty.call(newParams, pName)) continue;
      const oldP = oldParams[pName];
      const newP = newParams[pName];
      if (
        oldP.type !== newP.type ||
        (oldP.minValue ?? null) !== (newP.minValue ?? null) ||
        (oldP.maxValue ?? null) !== (newP.maxValue ?? null) ||
        (oldP.minLength ?? null) !== (newP.minLength ?? null) ||
        (oldP.maxLength ?? null) !== (newP.maxLength ?? null)
      ) {
        changes.push({ templateKey: tKey, category: 'paramSchema', field: pName, changeKind: 'changed' });
      }
      if (!jsonEqual(oldP.allowedValues ?? null, newP.allowedValues ?? null)) {
        const ck = oldP.allowedValues && !newP.allowedValues ? 'removed' : (!oldP.allowedValues && newP.allowedValues ? 'added' : 'changed');
        changes.push({ templateKey: tKey, category: 'allowedValues', field: pName, changeKind: ck });
      }
    }
  }

  const classification = changes.length > 0
    ? 'contract-drift'
    : (headSha !== pinnedSha40 ? 'non-contract-change' : 'no-drift');

  return buildVerdict(classification, pinnedSha40, headSha, changes);
}

export function renderDriftIssueBody(verdict) {
  const v = validateWatcherVerdict(verdict);
  const headText = v.upstreamHeadSha40 || 'unavailable';
  const rows = v.changes.length > 0
    ? v.changes.map((c) => `| \`${c.templateKey}\` | \`${c.category}\` | \`${c.field}\` | \`${c.changeKind}\` |`)
    : ['| `global` | `pin` | `none` | `unchanged` |'];

  return [
    '<!-- federalavd-upstream-watch:marker -->',
    `<!-- federalavd-drift-hash:${v.driftHash} -->`,
    '',
    '# Azure/FederalAVD Upstream Contract Watch',
    '',
    `- **Classification:** \`${v.classification}\``,
    `- **Pinned SHA:** \`${v.pinnedSha40}\``,
    `- **Upstream HEAD SHA:** \`${headText}\``,
    `- **Drift Hash:** \`${v.driftHash}\``,
    '',
    '## Sanitized Contract Summary',
    '',
    '| Template | Category | Field | Change |',
    '| --- | --- | --- | --- |',
    ...rows,
    '',
    'Review the pinned commit vs. upstream `Azure/FederalAVD` in a local branch before updating `site/deploy/federalavd-schema-snapshot.json` or `tests/deploy/fixtures/federalavd-template-params.snapshot.json`.',
    '',
  ].join('\n');
}

function parseArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i++) {
    const flag = argv[i];
    if (
      flag === '--upstream-dir' ||
      flag === '--slim' ||
      flag === '--full' ||
      flag === '--pinned-sha' ||
      flag === '--max-json-bytes' ||
      flag === '--max-depth' ||
      flag === '--out'
    ) {
      const key = flag.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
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
  if (!opts.out) {
    console.error('Usage: node scripts/deploy/watch-federalavd-drift.mjs --upstream-dir <dir> --out <verdict.json>');
    process.exit(2);
  }
  let verdict;
  try {
    verdict = evaluateUpstreamDrift({
      upstreamDir: opts.upstreamDir,
      slimSnapshotPath: opts.slim,
      fullSnapshotPath: opts.full,
      pinnedSha40: opts.pinnedSha,
      maxJsonBytes: opts.maxJsonBytes !== undefined ? Number(opts.maxJsonBytes) : undefined,
      maxDepth: opts.maxDepth !== undefined ? Number(opts.maxDepth) : undefined,
      onExtractorError: (code) => console.error(`Extractor error code: ${code}`),
    });
  } catch (err) {
    const safePin = typeof opts.pinnedSha === 'string' && SHA40_LOWER_RE.test(opts.pinnedSha.toLowerCase())
      ? opts.pinnedSha.toLowerCase()
      : '0'.repeat(40);
    console.error(`Extractor error code: ${classifyExtractorError(err)}`);
    verdict = buildVerdict('extractor-error', safePin, null, [
      { templateKey: 'global', category: 'extractor', field: 'evaluator-exception', changeKind: 'error' },
    ]);
  }
  mkdirSync(dirname(opts.out), { recursive: true });
  writeFileSync(opts.out, `${JSON.stringify(verdict, null, 2)}\n`, 'utf8');
  console.log(`verdict=${verdict.classification} driftHash=${verdict.driftHash} changes=${verdict.changes.length}`);
}
