// Offline tests for FederalAVD schema snapshot extraction, hash-locked handoff schema, and static security rules.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { extractSnapshot } from '../scripts/deploy/extract-federalavd-snapshot.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

test('hash-locked federalavd-handoff.schema.json matches avd-assess pin byte for byte', () => {
  const lock = JSON.parse(read('site/deploy/federalavd-handoff.lock.json'));
  assert.match(lock.commit, /^[0-9a-f]{40}$/);
  assert.equal(lock.source, 'https://github.com/avd-ops/avd-assess');
  const raw = readFileSync(join(root, 'site/deploy/federalavd-handoff.schema.json'));
  const sha = createHash('sha256').update(raw).digest('hex');
  assert.equal(sha, lock.sha256);
});

test('extract-federalavd-snapshot runs strictly offline on committed fixtures and detects drift', () => {
  const fixtureRoot = join(root, 'tests/fixtures/federalavd-snapshot');
  const sha40 = '83fd7b29e25311a0761f48c06b45209946de55cf';
  const snap = extractSnapshot(fixtureRoot, sha40);
  assert.equal(snap.schema, 'federalavd-schema-snapshot/v1');
  assert.equal(snap.anfPoolSizeTiBDefault, 4);
  assert.equal(snap.templates.sharedServices.tagParamShape, 'scoped-resourceGroups');
  assert.equal(snap.templates.networking.tagParamShape, 'flat');
  assert.ok(snap.templates.hostpool.outputs.includes('hostResouceGroupId'));
  assert.deepEqual(snap.templates.automatedHostPool.identitySolutionAllowed.includes('EntraId'), false);
  assert.throws(() => extractSnapshot(fixtureRoot, '83fd7b29'), /40-character/);

  const td = mkdtempSync(join(tmpdir(), 'avdops-snap-'));
  try {
    const outPath = join(td, 'snap.json');
    execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--out', outPath]);
    execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--check', outPath]);
    writeFileSync(outPath, `${readFileSync(outPath, 'utf8')}// drift\n`, 'utf8');
    assert.throws(() => execFileSync(process.execPath, [join(root, 'scripts/deploy/extract-federalavd-snapshot.mjs'), '--source', fixtureRoot, '--ref', sha40, '--check', outPath], { stdio: 'pipe' }));
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('committed federalavd-schema-snapshot.json carries expected v1 template invariants', () => {
  const snap = JSON.parse(read('site/deploy/federalavd-schema-snapshot.json'));
  assert.equal(snap.ref, '83fd7b29e25311a0761f48c06b45209946de55cf');
  assert.equal(snap.anfPoolSizeTiBDefault, 4);
  assert.deepEqual(Object.keys(snap.templates).sort(), ['automatedHostPool', 'hostpool', 'hostpoolPoc', 'networking', 'sharedServices']);
  assert.equal(snap.templates.networking.tagParamShape, 'flat');
  for (const key of ['sharedServices', 'hostpoolPoc', 'hostpool', 'automatedHostPool']) {
    assert.equal(snap.templates[key].tagParamShape, 'scoped-resourceGroups', `${key} tag shape`);
  }
  assert.equal(snap.templates.hostpool.outputs.includes('hostResouceGroupId'), true);
  assert.equal(snap.templates.automatedHostPool.identitySolutionAllowed.length, 4);
  assert.equal(snap.templates.automatedHostPool.identitySolutionAllowed.includes('EntraId'), false);
  assert.equal(snap.templates.hostpool.identitySolutionAllowed.includes('EntraId'), true);
  assert.equal(snap.templates.automatedHostPool.billedDefaults.keyManagementDisks, 'CustomerManagedHSM');
  assert.equal(snap.templates.automatedHostPool.billedDefaults.failedSessionHostCleanupPolicy, 'KeepOne');
  assert.equal(snap.templates.hostpoolPoc.billedDefaults.deployFSLogixStorage, true);
  assert.equal(snap.templates.hostpoolPoc.secureStringParams.length, 2);
});

test('deploy-core.js passes static zero-network, zero-DOM-sink, zero-localStorage guards', () => {
  const raw = read('site/deploy/deploy-core.js');
  // Strip block and line comments before scanning code tokens.
  const code = raw.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '');
  const forbidden = [
    /\bfetch\s*\(/,
    /\bXMLHttpRequest\b/,
    /\bWebSocket\b/,
    /\bEventSource\b/,
    /\beval\s*\(/,
    /\bnew\s+Function\b/,
    /\binnerHTML\b/,
    /\bouterHTML\b/,
    /\bdocument\.write\b/,
    /probe\.js/,
    /\blocalStorage\b/,
  ];
  for (const re of forbidden) {
    assert.equal(re.test(code), false, `deploy-core.js must not match ${re}`);
  }
});
