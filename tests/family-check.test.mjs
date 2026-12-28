// Offline unit tests for scripts/family-check.mjs hygiene and mojibake helpers (decision 0046).
// Run: node --test "tests/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  checkEncodingBuffer,
  checkHygieneWorkflow,
  checkKbCaptureWorkflow,
  checkReadmeNotice,
  checkVendoredDisclaimer,
  findMojibake,
  resolveNoticeProfile,
} from '../scripts/family-check.mjs';

test('checkEncodingBuffer passes clean UTF-8 and rejects invalid UTF-8 and mojibake', () => {
  assert.deepEqual(checkEncodingBuffer(Buffer.from('Clean \u2014 middle dot \u00b7 ok.\n', 'utf8'), 'README.md'), []);
  assert.deepEqual(checkEncodingBuffer(Buffer.from([0x00, 0xff, 0xfe]), 'bin.dat'), []);

  const invalid = checkEncodingBuffer(Buffer.from([0x68, 0x69, 0xff, 0xfe]), 'bad.md');
  assert.equal(invalid.length, 1);
  assert.match(invalid[0], /invalid UTF-8/);

  const badEmDash = String.fromCharCode(0x00e2, 0x20ac, 0x201d);
  const hits = findMojibake(`line one\nline two ${badEmDash}\n`);
  assert.deepEqual(hits, [{ line: 2, name: 'em-dash mojibake' }]);
});

test('checkHygieneWorkflow enforces SHA-pinned callers on active repos and exempts parked repos', () => {
  const dir = mkdtempSync(join(tmpdir(), 'avd-family-test-'));
  try {
    // Parked repo exempt even with no workflows directory
    assert.equal(checkHygieneWorkflow(dir, { name: 'avd-hcl', maturity: 'parked' }), null);

    // Active repo missing .github/workflows
    assert.match(
      checkHygieneWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }),
      /missing \.github\/workflows/,
    );

    const wfDir = join(dir, '.github', 'workflows');
    mkdirSync(wfDir, { recursive: true });

    // Unpinned caller flagged
    writeFileSync(
      join(wfDir, 'hygiene.yml'),
      'jobs:\n  hygiene:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@main\n',
    );
    assert.match(
      checkHygieneWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }),
      /without a 40-char commit SHA pin/,
    );

    // Properly SHA-pinned caller passes
    writeFileSync(
      join(wfDir, 'hygiene.yml'),
      'jobs:\n  hygiene:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@0123456789abcdef0123456789abcdef01234567 # main\n',
    );
    assert.equal(checkHygieneWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }), null);

    // avd-ops itself uses local caller
    writeFileSync(
      join(wfDir, 'hygiene.yml'),
      'jobs:\n  hygiene:\n    uses: ./.github/workflows/reusable-hygiene.yml\n',
    );
    assert.equal(checkHygieneWorkflow(dir, { name: 'avd-ops', maturity: 'pre-beta' }), null);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('checkKbCaptureWorkflow enforces SHA-pinned callers where kb-capture is enabled', () => {
  const dir = mkdtempSync(join(tmpdir(), 'avd-family-kb-test-'));
  try {
    // Parked repo and repos without kb-capture are exempt
    assert.equal(checkKbCaptureWorkflow(dir, { name: 'avd-hcl', maturity: 'parked' }), null);
    assert.equal(checkKbCaptureWorkflow(dir, { name: 'avd-remediate', maturity: 'pre-beta' }), null);

    const wfDir = join(dir, '.github', 'workflows');
    mkdirSync(wfDir, { recursive: true });

    // Legacy inline kb-capture.yml flagged
    writeFileSync(
      join(wfDir, 'kb-capture.yml'),
      'jobs:\n  kb-capture:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 scripts/kb/capture_check.py pr\n',
    );
    assert.match(
      checkKbCaptureWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }),
      /legacy kb-capture copy/,
    );

    // Unpinned reusable caller flagged
    writeFileSync(
      join(wfDir, 'kb-capture.yml'),
      'jobs:\n  kb-capture:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-kb-capture.yml@main\n',
    );
    assert.match(
      checkKbCaptureWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }),
      /without a 40-char commit SHA pin/,
    );

    // SHA-pinned caller passes
    writeFileSync(
      join(wfDir, 'kb-capture.yml'),
      'jobs:\n  kb-capture:\n    uses: avd-ops/avd-ops/.github/workflows/reusable-kb-capture.yml@0123456789abcdef0123456789abcdef01234567 # main\n',
    );
    assert.equal(checkKbCaptureWorkflow(dir, { name: 'avd-demo', maturity: 'pre-beta' }), null);

    // avd-ops uses local caller
    writeFileSync(
      join(wfDir, 'kb-capture.yml'),
      'jobs:\n  kb-capture:\n    uses: ./.github/workflows/reusable-kb-capture.yml\n',
    );
    assert.equal(checkKbCaptureWorkflow(dir, { name: 'avd-ops', maturity: 'pre-beta' }), null);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('resolveNoticeProfile maps kebab-case profiles and fails closed on unknown values', () => {
  assert.equal(resolveNoticeProfile({ name: 'avd-demo' }), 'labOnly');
  assert.equal(resolveNoticeProfile({ name: 'avd-demo', notice_profile: 'lab-only' }), 'labOnly');
  assert.equal(resolveNoticeProfile({ name: 'avd-current-state', notice_profile: 'readonly' }), 'readonly');
  assert.throws(() => resolveNoticeProfile({ name: 'avd-demo', notice_profile: 'bogus' }), /unknown notice_profile/);
});

test('checkReadmeNotice enforces profiles strictly on migrated repos and exempts parked repos', () => {
  // Parked repo exempt from retired phrase bans
  const parked = checkReadmeNotice(
    'Community research project. Use at your own risk. No warranty.\nDeploy quietly.\n',
    { name: 'avd-hcl', maturity: 'parked' },
  );
  assert.deepEqual(parked, { problems: [], warnings: [] });

  // Strict avd-ops fails on wrong-profile and retired phrases (including wrapped whitespace)
  const strictFail = checkReadmeNotice(
    'Read-only community tool. Use at your own risk. No warranty.\nDeploy\nquietly.\n',
    { name: 'avd-ops', maturity: 'pre-beta', notice_profile: 'lab-only' },
  );
  assert.ok(strictFail.problems.some((p) => p.includes('missing notice')));
  assert.ok(strictFail.problems.some((p) => p.includes('Deploy quietly')));
  assert.ok(strictFail.problems.some((p) => p.includes('Read-only community tool')));

  // Unmigrated active sibling warns without failing when legacy notice is present
  const rolloutWarn = checkReadmeNotice(
    'Community research project. Use at your own risk. No warranty.\nDeploy quietly.\n',
    { name: 'avd-current-state', maturity: 'proven', notice_profile: 'readonly' },
    { hasVendoredDisclaimer: false },
  );
  assert.deepEqual(rolloutWarn.problems, []);
  assert.ok(rolloutWarn.warnings.some((w) => w.includes('pending migration')));
  assert.ok(rolloutWarn.warnings.some((w) => w.includes('Deploy quietly')));

  // Migrated active sibling fails strictly on wrong-profile notice
  const strictReadonly = checkReadmeNotice(
    'Community research project. Use at your own risk. No warranty. Not for production.\n',
    { name: 'avd-current-state', maturity: 'proven', notice_profile: 'readonly' },
    { hasVendoredDisclaimer: true },
  );
  assert.ok(strictReadonly.problems.some((p) => p.includes('missing notice')));
  assert.ok(strictReadonly.problems.some((p) => p.includes('Not for production')));
});

test('checkVendoredDisclaimer validates lockfile sha256 and only warns on pin lag', () => {
  const dir = mkdtempSync(join(tmpdir(), 'avd-family-disclaimer-'));
  try {
    const assetsDir = join(dir, 'site', 'assets');
    mkdirSync(assetsDir, { recursive: true });
    const body = '{"schemaVersion":2}\n';
    const sha = createHash('sha256').update(body).digest('hex');
    writeFileSync(join(assetsDir, 'disclaimer.json'), body);

    // Missing lockfile fails
    const missingLock = checkVendoredDisclaimer(dir, { name: 'avd-current-state' }, sha);
    assert.ok(missingLock.problems.some((p) => p.includes('without site/assets/disclaimer.lock.json')));

    // Valid lock matching canonical sha passes cleanly
    writeFileSync(
      join(assetsDir, 'disclaimer.lock.json'),
      JSON.stringify({ commit: '0123456789abcdef0123456789abcdef01234567', sha256: sha }),
    );
    assert.deepEqual(checkVendoredDisclaimer(dir, { name: 'avd-current-state' }, sha), { problems: [], warnings: [] });

    // Pin lag vs avd-ops main warns only
    const lag = checkVendoredDisclaimer(dir, { name: 'avd-current-state' }, 'f'.repeat(64));
    assert.deepEqual(lag.problems, []);
    assert.ok(lag.warnings.some((w) => w.includes('lags avd-ops main')));

    // Tampered copy fails
    writeFileSync(join(assetsDir, 'disclaimer.json'), '{"schemaVersion":9}\n');
    const tampered = checkVendoredDisclaimer(dir, { name: 'avd-current-state' }, sha);
    assert.ok(tampered.problems.some((p) => p.includes('does not match disclaimer.lock.json')));
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
