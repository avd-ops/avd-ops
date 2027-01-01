// Tests for the top-level math/ research collection (scripts/math/build_math.py).
// Run: node --test tests/math.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));

function runPython(args) {
  const candidates = process.platform === 'win32'
    ? [['py', ['-3', ...args]], ['python3', args]]
    : [['python3', args], ['python', args]];
  let lastErr = null;
  for (const [cmd, cmdArgs] of candidates) {
    try {
      return execFileSync(cmd, cmdArgs, { cwd: root, encoding: 'utf8', stdio: 'pipe' });
    } catch (err) {
      lastErr = err;
      if (err && err.code === 'ENOENT') continue;
      throw err;
    }
  }
  throw lastErr || new Error('No python3 interpreter found');
}

test('math/ catalog, verifiers, and CONTENTS.md are valid and up to date', () => {
  const out = runPython(['scripts/math/build_math.py', '--check']);
  assert.match(out, /math\/ is up to date/);
});

test('math/ keeps scoped licensing, metadata files, and stays off site/', () => {
  for (const rel of [
    'math/LICENSE',
    'math/README.md',
    'math/CONTENTS.md',
    'math/history.md',
    'math/catalog.yaml',
    'math/schema/catalog.schema.json',
  ]) {
    assert.ok(existsSync(join(root, rel)), `${rel} exists`);
  }
  const lic = readFileSync(join(root, 'math/LICENSE'), 'utf8');
  assert.match(lic, /CC BY-SA 4\.0/);
  assert.match(lic, /https:\/\/creativecommons\.org\/licenses\/by-sa\/4\.0\//);
  assert.match(lic, /MIT License/i);
  assert.match(lic, /math\/catalog\.yaml/);
  assert.match(lic, /math\/schema\//);
  assert.match(lic, /verify\.py/);
  assert.match(lic, /lean\//);
  assert.equal(existsSync(join(root, 'site/math')), false, 'math/ stays off published site/');
});
