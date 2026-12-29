// Offline/CI evaluator for Azure/missionlz upstream contract drift.
// Pure Node ESM with zero external dependencies and zero upstream code execution.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
// Usage:
//   node scripts/deploy/watch-missionlz-drift.mjs --upstream-dir <dir> --out <verdict.json>
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { extractMissionLzSnapshot, parseJsonBounded } from './extract-missionlz-snapshot.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const DEFAULT_SNAPSHOT_PATH = join(root, 'site', 'deploy', 'missionlz-schema-snapshot.json');
export const VERDICT_SCHEMA = 'missionlz-upstream-watch-verdict/v1';
const SHA40_LOWER_RE = /^[0-9a-f]{40}$/;
const ORIGIN_URL_RE = /^https:\/\/github\.com\/Azure\/missionlz(?:\.git)?$/;
const TEMPLATE_KEYS = ['mlzCore', 'natGateway', 'vpnGateway'];

function jsonEqual(a, b) {
  return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
}

function runGitReadonly(repoDir, args) {
  const nullDev = process.platform === 'win32' ? 'NUL' : '/dev/null';
  return execFileSync(
    'git',
    ['-C', repoDir, '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', '-c', 'core.symlinks=false', ...args],
    {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, GIT_CONFIG_NOSYSTEM: '1', GIT_CONFIG_GLOBAL: nullDev, GIT_TERMINAL_PROMPT: '0' },
    }
  ).trim();
}

function diffSets(changes, templateKey, category, oldList, newList) {
  const oldSet = new Set(Array.isArray(oldList) ? oldList : []);
  const newSet = new Set(Array.isArray(newList) ? newList : []);
  for (const item of oldSet) if (!newSet.has(item)) changes.push({ templateKey, category, field: item, changeKind: 'removed' });
  for (const item of newSet) if (!oldSet.has(item)) changes.push({ templateKey, category, field: item, changeKind: 'added' });
}

function diffMaps(changes, templateKey, category, oldMap, newMap) {
  const a = oldMap && typeof oldMap === 'object' ? oldMap : {};
  const b = newMap && typeof newMap === 'object' ? newMap : {};
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    const inA = Object.prototype.hasOwnProperty.call(a, k);
    const inB = Object.prototype.hasOwnProperty.call(b, k);
    if (inA && !inB) changes.push({ templateKey, category, field: k, changeKind: 'removed' });
    else if (!inA && inB) changes.push({ templateKey, category, field: k, changeKind: 'added' });
    else if (!jsonEqual(a[k], b[k])) changes.push({ templateKey, category, field: k, changeKind: 'changed' });
  }
}

function buildVerdict(classification, pinnedSha40, upstreamHeadSha40, changes) {
  const sorted = [...changes].sort((x, y) =>
    `${x.templateKey}|${x.category}|${x.field}|${x.changeKind}`.localeCompare(
      `${y.templateKey}|${y.category}|${y.field}|${y.changeKind}`
    )
  );
  const driftHash = createHash('sha256')
    .update(JSON.stringify({ classification, pinnedSha40, changes: sorted }), 'utf8')
    .digest('hex');
  return {
    schema: VERDICT_SCHEMA,
    classification,
    pinnedSha40,
    upstreamHeadSha40,
    driftHash,
    changes: sorted,
  };
}

export function diffMissionLzSnapshots(oldSnap, newSnap) {
  const changes = [];
  for (const tKey of TEMPLATE_KEYS) {
    const a = oldSnap.templates?.[tKey];
    const b = newSnap.templates?.[tKey];
    if (!a || !b) {
      changes.push({ templateKey: tKey, category: 'extractor', field: 'template-entry', changeKind: 'error' });
      continue;
    }
    if ((a.totalParams ?? null) !== (b.totalParams ?? null)) {
      changes.push({ templateKey: tKey, category: 'totalParams', field: 'totalParams', changeKind: 'changed' });
    }
    diffSets(changes, tKey, 'paramNames', a.paramNames, b.paramNames);
    diffSets(changes, tKey, 'requiredParams', a.requiredParams, b.requiredParams);
    diffSets(changes, tKey, 'secureStringParams', a.secureStringParams, b.secureStringParams);
    diffMaps(changes, tKey, 'allowedValues', a.allowedValues, b.allowedValues);
    diffMaps(changes, tKey, 'billedDefaults', a.billedDefaults, b.billedDefaults);
    diffSets(changes, tKey, 'outputs', a.outputs, b.outputs);
  }
  if (!jsonEqual(oldSnap.natGatewayQuirk, newSnap.natGatewayQuirk)) {
    changes.push({ templateKey: 'natGateway', category: 'natGatewayQuirk', field: 'hubVirtualNetworkResourceId', changeKind: 'changed' });
  }
  if (!jsonEqual(oldSnap.defaultFirewallCollectionGroup, newSnap.defaultFirewallCollectionGroup)) {
    changes.push({ templateKey: 'mlzCore', category: 'firewallRules', field: 'MLZ-DefaultCollectionGroup', changeKind: 'changed' });
  }
  if (!jsonEqual(oldSnap.privateDnsZones, newSnap.privateDnsZones)) {
    diffSets(changes, 'mlzCore', 'privateDnsZones', oldSnap.privateDnsZones?.keys, newSnap.privateDnsZones?.keys);
  }
  if (!jsonEqual(oldSnap.cmkInvariants, newSnap.cmkInvariants)) {
    changes.push({ templateKey: 'mlzCore', category: 'cmkInvariants', field: 'customer-managed-keys', changeKind: 'changed' });
  }
  return changes;
}

export function evaluateMissionLzDrift(opts = {}) {
  const snapshotPath = opts.snapshotPath || DEFAULT_SNAPSHOT_PATH;
  let oldSnap;
  let pinnedSha40 = typeof opts.pinnedSha40 === 'string' ? opts.pinnedSha40.toLowerCase() : '';
  try {
    oldSnap = parseJsonBounded(readFileSync(snapshotPath, 'utf8'), { label: 'missionlz-schema-snapshot' });
    if (!pinnedSha40 && typeof oldSnap?.ref === 'string') pinnedSha40 = oldSnap.ref.toLowerCase();
  } catch {
    return buildVerdict('extractor-error', SHA40_LOWER_RE.test(pinnedSha40) ? pinnedSha40 : '0'.repeat(40), null, [
      { templateKey: 'global', category: 'extractor', field: 'committed-snapshot', changeKind: 'error' },
    ]);
  }

  const upstreamDir = opts.upstreamDir;
  if (!upstreamDir || !existsSync(upstreamDir) || !statSync(upstreamDir).isDirectory()) {
    return buildVerdict('pin-unreachable', pinnedSha40, null, [
      { templateKey: 'global', category: 'pin', field: 'upstream-dir', changeKind: 'unreachable' },
    ]);
  }

  let headSha = null;
  try {
    if (!opts.skipOriginCheck) {
      const originUrl = runGitReadonly(upstreamDir, ['remote', 'get-url', 'origin']);
      if (!ORIGIN_URL_RE.test(originUrl)) {
        return buildVerdict('pin-unreachable', pinnedSha40, null, [
          { templateKey: 'global', category: 'pin', field: 'origin-url', changeKind: 'unreachable' },
        ]);
      }
    }
    headSha = opts.headShaOverride || runGitReadonly(upstreamDir, ['rev-parse', 'HEAD']).toLowerCase();
    if (!SHA40_LOWER_RE.test(headSha)) throw new Error('Invalid HEAD SHA');
  } catch {
    return buildVerdict('pin-unreachable', pinnedSha40, headSha, [
      { templateKey: 'global', category: 'pin', field: 'head-sha', changeKind: 'unreachable' },
    ]);
  }

  let newSnap;
  try {
    newSnap = extractMissionLzSnapshot(upstreamDir, headSha);
  } catch {
    return buildVerdict('extractor-error', pinnedSha40, headSha, [
      { templateKey: 'global', category: 'extractor', field: 'snapshot-extract', changeKind: 'error' },
    ]);
  }

  const changes = diffMissionLzSnapshots(oldSnap, newSnap);
  const classification = changes.length > 0
    ? 'contract-drift'
    : (headSha !== pinnedSha40 ? 'non-contract-change' : 'no-drift');
  return buildVerdict(classification, pinnedSha40, headSha, changes);
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1]);
if (isMain) {
  const args = process.argv.slice(2);
  const outIdx = args.indexOf('--out');
  const dirIdx = args.indexOf('--upstream-dir');
  if (outIdx === -1 || !args[outIdx + 1]) {
    console.error('Usage: node scripts/deploy/watch-missionlz-drift.mjs --upstream-dir <dir> --out <verdict.json>');
    process.exit(2);
  }
  const verdict = evaluateMissionLzDrift({
    upstreamDir: dirIdx !== -1 ? args[dirIdx + 1] : undefined,
  });
  mkdirSync(dirname(args[outIdx + 1]), { recursive: true });
  writeFileSync(args[outIdx + 1], `${JSON.stringify(verdict, null, 2)}\n`, 'utf8');
  console.log(`verdict=${verdict.classification} driftHash=${verdict.driftHash} changes=${verdict.changes.length}`);
}
