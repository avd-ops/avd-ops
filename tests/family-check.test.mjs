// Offline unit tests for scripts/family-check.mjs hygiene and mojibake helpers (decision 0046).
// Run: node --test "tests/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkEncodingBuffer, checkHygieneWorkflow, checkKbCaptureWorkflow, findMojibake } from '../scripts/family-check.mjs';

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
