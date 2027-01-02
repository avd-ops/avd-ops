// Offline tests for FederalAVD upstream drift watcher, hostile-input sanitization, and Job B workflow script.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { extractFullParamSnapshot, extractSnapshot } from '../scripts/deploy/extract-federalavd-snapshot.mjs';
import {
  CLASSIFICATIONS,
  classifyExtractorError,
  computeDriftHash,
  evaluateUpstreamDrift,
  renderDriftIssueBody,
  sanitizeIdentifier,
  UNSAFE_IDENTIFIER_TOKEN,
  validateWatcherVerdict,
} from '../scripts/deploy/watch-federalavd-drift.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

function runGit(cwd, args) {
  const nullDev = process.platform === 'win32' ? 'NUL' : '/dev/null';
  return execFileSync('git', ['-C', cwd, ...args], {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    env: {
      ...process.env,
      GIT_CONFIG_NOSYSTEM: '1',
      GIT_CONFIG_GLOBAL: nullDev,
      GIT_TERMINAL_PROMPT: '0',
    },
  }).trim();
}

function setupFixtureEnv(tempDir, opts = {}) {
  const repoDir = join(tempDir, 'upstream');
  const snapDir = join(tempDir, 'snapshots');
  cpSync(join(root, 'tests/fixtures/federalavd-snapshot'), repoDir, { recursive: true });
  runGit(repoDir, ['init', '-q']);
  runGit(repoDir, ['config', 'user.name', 'avdops-test']);
  runGit(repoDir, ['config', 'user.email', 'test@example.com']);
  runGit(repoDir, ['remote', 'add', 'origin', opts.originUrl || 'https://github.com/Azure/FederalAVD.git']);
  runGit(repoDir, ['add', '-A']);
  runGit(repoDir, ['commit', '-q', '-m', 'pinned baseline']);
  const pinnedSha40 = runGit(repoDir, ['rev-parse', 'HEAD']).toLowerCase();

  const slim = extractSnapshot(repoDir, pinnedSha40);
  const full = extractFullParamSnapshot(repoDir, pinnedSha40);
  cpSync(join(root, 'site/deploy/federalavd-schema-snapshot.json'), join(snapDir, 'slim.json'));
  writeFileSync(join(snapDir, 'slim.json'), `${JSON.stringify(slim, null, 2)}\n`, 'utf8');
  writeFileSync(join(snapDir, 'full.json'), `${JSON.stringify(full, null, 2)}\n`, 'utf8');

  return {
    repoDir,
    slimPath: join(snapDir, 'slim.json'),
    fullPath: join(snapDir, 'full.json'),
    pinnedSha40,
  };
}

function extractJobBNodeScript(wfText) {
  const m = /node - <<'EOF_JOB_B_RENDER'\r?\n([\s\S]*?)\r?\n\s+EOF_JOB_B_RENDER/.exec(wfText);
  assert.ok(m, 'Could not locate EOF_JOB_B_RENDER script in federalavd-upstream-watch.yml');
  const rawBlock = m[1];
  const lines = rawBlock.split(/\r?\n/);
  const nonEmptyIndents = lines.filter((l) => l.trim().length > 0).map((l) => l.match(/^\s*/)[0].length);
  const minIndent = Math.min(...nonEmptyIndents);
  return lines.map((l) => l.slice(minIndent)).join('\n');
}

function runJobBScript(nodeScript, tempDir, verdictObj) {
  const verdictPath = join(tempDir, 'verdict.json');
  const issueBodyOut = join(tempDir, 'issue-body.md');
  const githubOutput = join(tempDir, 'github-output.txt');
  writeFileSync(verdictPath, JSON.stringify(verdictObj, null, 2), 'utf8');
  writeFileSync(githubOutput, '', 'utf8');
  execFileSync(process.execPath, ['-e', nodeScript], {
    stdio: 'pipe',
    env: {
      ...process.env,
      VERDICT_PATH: verdictPath,
      ISSUE_BODY_OUT: issueBodyOut,
      GITHUB_OUTPUT: githubOutput,
    },
  });
  const body = readFileSync(issueBodyOut, 'utf8');
  const outputs = Object.fromEntries(
    readFileSync(githubOutput, 'utf8')
      .split(/\r?\n/)
      .filter(Boolean)
      .map((line) => {
        const idx = line.indexOf('=');
        return [line.slice(0, idx), line.slice(idx + 1)];
      })
  );
  return { body, outputs };
}

test('watcher classifies all 5 fail-closed states deterministically on offline fixture repos', () => {
  const td = mkdtempSync(join(tmpdir(), 'avdops-watch-5-'));
  try {
    const env = setupFixtureEnv(td);

    // 1. no-drift
    const vNoDrift = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vNoDrift.classification, 'no-drift');
    assert.equal(vNoDrift.pinnedSha40, env.pinnedSha40);
    assert.equal(vNoDrift.upstreamHeadSha40, env.pinnedSha40);
    assert.deepEqual(vNoDrift.changes, []);

    // 2. non-contract-change (metadata description edit + docs-only commit)
    const netPath = join(env.repoDir, 'deployments/networking/networking.json');
    const netJson = JSON.parse(readFileSync(netPath, 'utf8'));
    netJson.parameters.defaultRouting.metadata = { description: 'Non-contract doc tweak' };
    writeFileSync(netPath, `${JSON.stringify(netJson, null, 2)}\n`, 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', 'non-contract metadata edit']);
    const headNonContract = runGit(env.repoDir, ['rev-parse', 'HEAD']).toLowerCase();

    const vNonContract = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vNonContract.classification, 'non-contract-change');
    assert.equal(vNonContract.upstreamHeadSha40, headNonContract);
    assert.deepEqual(vNonContract.changes, []);

    // 3. contract-drift (billedDefault + allowedValues + resourceType + paramSchema min/max)
    const ssPath = join(env.repoDir, 'deployments/sharedServices/sharedServices.json');
    const ssJson = JSON.parse(readFileSync(ssPath, 'utf8'));
    ssJson.parameters.keyVaultRetentionInDays.defaultValue = 30;
    ssJson.parameters.keyVaultRetentionInDays.minValue = 14;
    ssJson.resources.bastion = { type: 'Microsoft.Network/bastionHosts', apiVersion: '2023-11-01' };
    writeFileSync(ssPath, `${JSON.stringify(ssJson, null, 2)}\n`, 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', 'contract change']);

    const vDrift1 = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vDrift1.classification, 'contract-drift');
    assert.ok(vDrift1.changes.some((c) => c.templateKey === 'sharedServices' && c.category === 'billedDefaults' && c.field === 'keyVaultRetentionInDays'));
    assert.ok(vDrift1.changes.some((c) => c.templateKey === 'sharedServices' && c.category === 'paramSchema' && c.field === 'keyVaultRetentionInDays'));
    assert.ok(vDrift1.changes.some((c) => c.templateKey === 'sharedServices' && c.category === 'resourceTypes' && c.field === 'Microsoft.Network/bastionHosts' && c.changeKind === 'added'));

    // Advancing HEAD with an unrelated non-contract commit preserves identical driftHash for dedupe.
    writeFileSync(join(env.repoDir, 'README.md'), 'docs-only bump\n', 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', 'second commit same semantic drift']);
    const vDrift2 = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vDrift2.classification, 'contract-drift');
    assert.notEqual(vDrift2.upstreamHeadSha40, vDrift1.upstreamHeadSha40);
    assert.equal(vDrift2.driftHash, vDrift1.driftHash);

    // H3: Adding or removing an optional parameter triggers contract-drift under paramSchema.
    netJson.parameters.optionalDocsNote2 = { type: 'string', defaultValue: 'v2' };
    writeFileSync(netPath, `${JSON.stringify(netJson, null, 2)}\n`, 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', 'add optional param']);
    const vOptAdded = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vOptAdded.classification, 'contract-drift');
    assert.ok(vOptAdded.changes.some((c) => c.templateKey === 'networking' && c.category === 'paramSchema' && c.field === 'optionalDocsNote2' && c.changeKind === 'added'));

    delete netJson.parameters.optionalDocsNote2;
    const removedOptKey = Object.keys(netJson.parameters).find((k) => Object.prototype.hasOwnProperty.call(netJson.parameters[k], 'defaultValue') && k !== 'defaultRouting');
    assert.ok(removedOptKey, 'Expected an optional parameter to remove');
    delete netJson.parameters[removedOptKey];
    writeFileSync(netPath, `${JSON.stringify(netJson, null, 2)}\n`, 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', 'remove optional param']);
    const vOptRemoved = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vOptRemoved.classification, 'contract-drift');
    assert.ok(vOptRemoved.changes.some((c) => c.templateKey === 'networking' && c.category === 'paramSchema' && c.field === removedOptKey && c.changeKind === 'removed'));

    // 4. pin-unreachable (missing dir, mismatched origin, unreachable pinned SHA)
    const vMissingDir = evaluateUpstreamDrift({
      upstreamDir: join(td, 'does-not-exist'),
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(vMissingDir.classification, 'pin-unreachable');
    assert.equal(vMissingDir.upstreamHeadSha40, null);

    const badOriginDir = join(td, 'bad-origin');
    const badOriginEnv = setupFixtureEnv(badOriginDir, { originUrl: 'https://github.com/contoso/FederalAVD.git' });
    const vBadOrigin = evaluateUpstreamDrift({
      upstreamDir: badOriginEnv.repoDir,
      slimSnapshotPath: badOriginEnv.slimPath,
      fullSnapshotPath: badOriginEnv.fullPath,
    });
    assert.equal(vBadOrigin.classification, 'pin-unreachable');
    assert.equal(vBadOrigin.upstreamHeadSha40, null);

    const orphanRepo = join(td, 'orphan-repo');
    const orphanEnv = setupFixtureEnv(orphanRepo);
    const vUnreachableSha = evaluateUpstreamDrift({
      upstreamDir: orphanEnv.repoDir,
      slimSnapshotPath: orphanEnv.slimPath,
      fullSnapshotPath: orphanEnv.fullPath,
      pinnedSha40: 'f'.repeat(40),
    });
    assert.equal(vUnreachableSha.classification, 'pin-unreachable');
    assert.equal(vUnreachableSha.changes[0].field, 'pinnedSha40');

    // 5. extractor-error (oversized, too deep, prototype pollution, missing file)
    const vOversized = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      maxJsonBytes: 64,
    });
    assert.equal(vOversized.classification, 'extractor-error');

    const vTooDeep = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      maxDepth: 2,
    });
    assert.equal(vTooDeep.classification, 'extractor-error');

    // L4: Mismatched slim vs full snapshot refs fail closed with extractor-error.
    const mismatchedFull = JSON.parse(readFileSync(env.fullPath, 'utf8'));
    mismatchedFull.ref = 'e'.repeat(40);
    const mismatchPath = join(td, 'full-mismatch.json');
    writeFileSync(mismatchPath, `${JSON.stringify(mismatchedFull, null, 2)}\n`, 'utf8');
    const vRefMismatch = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: mismatchPath,
    });
    assert.equal(vRefMismatch.classification, 'extractor-error');
    assert.ok(vRefMismatch.changes.some((c) => c.field === 'snapshot-ref-mismatch'));

    // M1: CLI writes valid extractor-error verdict even when evaluateUpstreamDrift throws on bad --pinned-sha.
    const errOut = join(td, 'cli-error-verdict.json');
    execFileSync(
      process.execPath,
      [
        join(root, 'scripts/deploy/watch-federalavd-drift.mjs'),
        '--upstream-dir', env.repoDir,
        '--slim', env.slimPath,
        '--full', env.fullPath,
        '--pinned-sha', 'not-a-sha',
        '--out', errOut,
      ],
      { stdio: 'pipe' }
    );
    const cliErrVerdict = JSON.parse(readFileSync(errOut, 'utf8'));
    assert.equal(cliErrVerdict.classification, 'extractor-error');
    assert.equal(validateWatcherVerdict(cliErrVerdict).classification, 'extractor-error');
    assert.ok(cliErrVerdict.changes.some((c) => c.field === 'evaluator-exception'));
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('hostile-input fixture triggers extractor-error on __proto__ and strips all @mentions, #123, HTML, and ${{ }} from issue body', () => {
  const hostile = JSON.parse(read('tests/deploy/fixtures/watcher-hostile-input.json'));
  const td = mkdtempSync(join(tmpdir(), 'avdops-watch-hostile-'));
  try {
    const env = setupFixtureEnv(td);

    // Inject hostile parameters, outputs, and commit message into upstream repo.
    const netPath = join(env.repoDir, 'deployments/networking/networking.json');
    const netJson = JSON.parse(readFileSync(netPath, 'utf8'));
    Object.assign(netJson.parameters, hostile.hostileTemplateParameters);
    Object.assign(netJson.outputs, hostile.hostileOutputs);
    writeFileSync(netPath, `${JSON.stringify(netJson, null, 2)}\n`, 'utf8');
    runGit(env.repoDir, ['add', '-A']);
    runGit(env.repoDir, ['commit', '-q', '-m', hostile.commitMessage]);

    const verdict = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
    });
    assert.equal(verdict.classification, 'contract-drift');
    assert.ok(verdict.changes.some((c) => c.field === UNSAFE_IDENTIFIER_TOKEN));

    const body = renderDriftIssueBody(verdict);
    assert.match(body, /<!-- federalavd-upstream-watch:marker -->/);
    assert.match(body, new RegExp(`<!-- federalavd-drift-hash:${verdict.driftHash} -->`));
    for (const bad of [...hostile.hostileTokens, hostile.commitMessage, 'Hostile description']) {
      assert.equal(body.includes(bad), false, `Rendered issue body leaked hostile token: ${bad}`);
    }
    assert.doesNotMatch(body, /@[a-z0-9_-]+/i);
    assert.doesNotMatch(body, /#\d+/);
    assert.doesNotMatch(body, /<(?!\!--)[a-z!/]/i);
    assert.doesNotMatch(body, /\$\{\{/);

    // Prototype pollution payloads in hostile fixture fail closed as extractor-error.
    for (const protoPayload of hostile.prototypePayloads) {
      const protoDir = mkdtempSync(join(td, 'proto-'));
      const protoEnv = setupFixtureEnv(protoDir);
      writeFileSync(join(protoEnv.repoDir, 'deployments/networking/networking.json'), protoPayload, 'utf8');
      runGit(protoEnv.repoDir, ['add', '-A']);
      runGit(protoEnv.repoDir, ['commit', '-q', '-m', 'proto payload']);
      const vProto = evaluateUpstreamDrift({
        upstreamDir: protoEnv.repoDir,
        slimSnapshotPath: protoEnv.slimPath,
        fullSnapshotPath: protoEnv.fullPath,
      });
      assert.equal(vProto.classification, 'extractor-error');
    }
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('validateWatcherVerdict rejects malformed SHAs, unknown classifications, unsafe characters, and tampered hashes', () => {
  const sha = 'a'.repeat(40);
  const validChanges = [{ templateKey: 'networking', category: 'billedDefaults', field: 'defaultRouting', changeKind: 'changed' }];
  const validHash = computeDriftHash('contract-drift', sha, validChanges);
  const base = {
    schema: 'federalavd-upstream-watch-verdict/v1',
    classification: 'contract-drift',
    pinnedSha40: sha,
    upstreamHeadSha40: 'b'.repeat(40),
    driftHash: validHash,
    changes: validChanges,
  };
  assert.doesNotThrow(() => validateWatcherVerdict(base));
  assert.throws(() => validateWatcherVerdict({ ...base, pinnedSha40: 'abc' }), /pinnedSha40/);
  assert.throws(() => validateWatcherVerdict({ ...base, upstreamHeadSha40: null }), /upstreamHeadSha40/);
  assert.throws(() => validateWatcherVerdict({ ...base, classification: 'unknown-state' }), /classification/);
  assert.throws(() => validateWatcherVerdict({ ...base, driftHash: '0'.repeat(64) }), /driftHash/);
  assert.throws(() => validateWatcherVerdict({ ...base, extra: true }), /Unexpected/);

  for (const unsafe of ['bad@octocat', 'bad#123', '<script>', '${{ x }}', 'has space', 'line\nbreak']) {
    assert.equal(sanitizeIdentifier(unsafe), UNSAFE_IDENTIFIER_TOKEN);
    const badChanges = [{ templateKey: 'networking', category: 'outputs', field: unsafe, changeKind: 'added' }];
    assert.throws(
      () => validateWatcherVerdict({
        ...base,
        changes: badChanges,
        driftHash: computeDriftHash('contract-drift', sha, badChanges),
      }),
      /unsafe/
    );
  }
});

test('Job B inline validator/renderer script extracted from federalavd-upstream-watch.yml handles all 5 states and hostile verdicts', () => {
  const wf = read('.github/workflows/federalavd-upstream-watch.yml');
  const jobBScript = extractJobBNodeScript(wf);
  const td = mkdtempSync(join(tmpdir(), 'avdops-jobb-'));
  try {
    const shaA = '1'.repeat(40);
    const shaB = '2'.repeat(40);
    const expectedActionable = {
      'no-drift': 'false',
      'non-contract-change': 'false',
      'contract-drift': 'true',
      'pin-unreachable': 'true',
      'extractor-error': 'true',
    };

    for (const cls of CLASSIFICATIONS) {
      const changes = cls === 'contract-drift'
        ? [{ templateKey: 'automatedHostPool', category: 'allowedValues', field: 'unsafe-identifier-omitted', changeKind: 'changed' }]
        : (cls === 'pin-unreachable'
          ? [{ templateKey: 'global', category: 'pin', field: 'pinnedSha40', changeKind: 'unreachable' }]
          : (cls === 'extractor-error'
            ? [{ templateKey: 'global', category: 'extractor', field: 'snapshot-extract', changeKind: 'error' }]
            : []));
      const verdict = {
        schema: 'federalavd-upstream-watch-verdict/v1',
        classification: cls,
        pinnedSha40: shaA,
        upstreamHeadSha40: (cls === 'pin-unreachable' || cls === 'extractor-error') ? null : shaB,
        driftHash: computeDriftHash(cls, shaA, changes),
        changes,
      };
      const subDir = mkdtempSync(join(td, `${cls}-`));
      const { body, outputs } = runJobBScript(jobBScript, subDir, verdict);
      assert.equal(outputs.actionable, expectedActionable[cls], `${cls} actionable`);
      assert.equal(outputs.classification, cls);
      assert.equal(outputs.drift_hash, verdict.driftHash);
      assert.equal(body, renderDriftIssueBody(verdict));
    }

    // Tampered verdict fails closed in Job B script
    const badDir = mkdtempSync(join(td, 'tampered-'));
    const badVerdict = {
      schema: 'federalavd-upstream-watch-verdict/v1',
      classification: 'contract-drift',
      pinnedSha40: shaA,
      upstreamHeadSha40: shaB,
      driftHash: '0'.repeat(64),
      changes: [{ templateKey: 'networking', category: 'outputs', field: '@octocat', changeKind: 'added' }],
    };
    assert.throws(() => runJobBScript(jobBScript, badDir, badVerdict));
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('classifyExtractorError maps known errors to closed static codes without leaking hostile text', () => {
  assert.equal(classifyExtractorError(new Error('Exceeded maxWalkedFiles (500) while scanning foo.bicep')), 'max-walked-files');
  assert.equal(classifyExtractorError(new Error('Exceeded maxWalkedBytes (16777216) while scanning bar.bicep')), 'max-walked-bytes');
  assert.equal(classifyExtractorError(new Error('File exceeds maximum size (999 > 64 bytes): x.json')), 'max-file-bytes');
  assert.equal(classifyExtractorError(new Error('JSON exceeds maximum depth (2) in x.json')), 'max-json-depth');
  assert.equal(classifyExtractorError(new Error('Disallowed JSON key "__proto__" in x.json')), 'disallowed-json-key');
  assert.equal(classifyExtractorError(new Error('UTF BOM is disallowed: x.json')), 'utf-bom');
  assert.equal(classifyExtractorError(new Error('Invalid UTF-8 in x.json: bad byte')), 'invalid-utf8');
  assert.equal(classifyExtractorError(new Error('Missing template file: deployments/networking/networking.json')), 'missing-template');

  const hostileCode = classifyExtractorError(new Error('@octocat #123 ${{ secrets.X }} /tmp/evil'));
  assert.equal(hostileCode, 'extractor-exception');
  assert.equal(classifyExtractorError(null), 'extractor-exception');

  const td = mkdtempSync(join(tmpdir(), 'avdops-errcode-'));
  try {
    const env = setupFixtureEnv(td);
    const seen = [];
    const vOversizedSnap = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      maxJsonBytes: 64,
      onExtractorError: (code) => seen.push(code),
    });
    assert.equal(vOversizedSnap.classification, 'extractor-error');
    const vTooDeepSnap = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      maxDepth: 2,
      onExtractorError: (code) => seen.push(code),
    });
    assert.equal(vTooDeepSnap.classification, 'extractor-error');

    const netPath = join(env.repoDir, 'deployments/networking/networking.json');
    writeFileSync(netPath, '{"__proto__":{"polluted":true}}', 'utf8');
    const vProto = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      onExtractorError: (code) => seen.push(code),
    });
    assert.equal(vProto.classification, 'extractor-error');

    rmSync(netPath);
    const vMissing = evaluateUpstreamDrift({
      upstreamDir: env.repoDir,
      slimSnapshotPath: env.slimPath,
      fullSnapshotPath: env.fullPath,
      onExtractorError: (code) => seen.push(code),
    });
    assert.equal(vMissing.classification, 'extractor-error');
    assert.deepEqual(seen, ['max-file-bytes', 'max-json-depth', 'disallowed-json-key', 'missing-template']);
  } finally {
    rmSync(td, { recursive: true, force: true });
  }
});

test('federalavd-upstream-watch.yml enforces non-PR triggers, two-job least privilege, SHA pins, and zero ${{ in run blocks', () => {
  const wf = read('.github/workflows/federalavd-upstream-watch.yml');
  const familyWf = read('.github/workflows/family.yml');

  assert.doesNotMatch(wf, /^\s*pull_request(?:_target)?:/m);
  assert.doesNotMatch(wf, /^\s*push:/m);
  assert.match(wf, /^\s*schedule:/m);
  assert.match(wf, /^\s*workflow_dispatch:/m);
  assert.match(wf, /^permissions:\s*\{\s*\}/m);
  assert.match(wf, /^concurrency:\r?\n\s+group:\s*federalavd-upstream-watch\r?\n\s+cancel-in-progress:\s*false/m);

  // Every action must be 40-char SHA-pinned; checkout/setup-node must match family.yml pins.
  const familyCheckout = /actions\/checkout@([0-9a-f]{40})/.exec(familyWf)?.[1];
  const familySetupNode = /actions\/setup-node@([0-9a-f]{40})/.exec(familyWf)?.[1];
  assert.ok(familyCheckout && familySetupNode);
  for (const [, action, ref] of wf.matchAll(/uses:\s*(actions\/[a-z0-9-]+)@([^\s#]+)/gi)) {
    assert.match(ref, /^[0-9a-f]{40}$/, `Action not SHA-pinned: ${action}@${ref}`);
    if (action === 'actions/checkout') assert.equal(ref, familyCheckout);
    if (action === 'actions/setup-node') assert.equal(ref, familySetupNode);
  }

  // Split Job A vs Job B checks
  const [, jobsRest] = wf.split(/\n\s{2}detect-drift:/);
  const [jobA, jobB] = (jobsRest || '').split(/\n\s{2}report-drift:/);
  assert.ok(jobA && jobB, 'Expected detect-drift and report-drift jobs');
  assert.match(jobA, /timeout-minutes:\s*10/);
  assert.match(jobA, /permissions:\r?\n\s+contents:\s*read/);
  assert.doesNotMatch(jobA, /issues:\s*write/);
  assert.match(jobA, /persist-credentials:\s*false/);
  assert.match(jobA, /--filter=blob:none/);
  assert.doesNotMatch(jobA, /--depth[= ]1\b/);
  assert.match(jobA, /core\.hooksPath=\/dev\/null/);
  assert.match(jobA, /GIT_CONFIG_NOSYSTEM=1/);
  assert.match(jobA, /GIT_CONFIG_GLOBAL=\/dev\/null/);
  assert.match(jobA, /GIT_TERMINAL_PROMPT=0/);
  assert.match(jobA, /--no-recurse-submodules/);

  assert.match(jobB, /needs:\s*detect-drift/);
  assert.match(jobB, /timeout-minutes:\s*5/);
  assert.match(jobB, /permissions:\r?\n\s+issues:\s*write/);
  assert.doesNotMatch(jobB, /contents:\s*read/);
  assert.doesNotMatch(jobB, /actions\/checkout/);
  assert.doesNotMatch(jobB, /\bgit\s+clone\b/);
  for (const line of jobB.split(/\r?\n/)) {
    if (/\bgh\s+(?:label|issue)\b/.test(line)) {
      assert.match(line, /--repo\s+"\$GITHUB_REPOSITORY"|^\s*gh\s+(?:label|issue)\b/, 'gh command line');
    }
  }
  assert.equal((jobB.match(/--repo\s+"\$GITHUB_REPOSITORY"/g) || []).length, 4);

  // Zero ${{ inside run: blocks
  const runBlocks = wf.split(/\n\s+run:\s*\|?\s*\n/).slice(1).map((block) => {
    const lines = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.trim() === '' || /^\s{10,}/.test(line)) lines.push(line);
      else break;
    }
    return lines.join('\n');
  });
  assert.ok(runBlocks.length >= 4);
  for (const block of runBlocks) {
    assert.doesNotMatch(block, /\$\{\{/, 'Must not interpolate ${{ }} directly inside run: block');
  }
});
