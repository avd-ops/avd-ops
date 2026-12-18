// Offline single-file bundle test for scripts/site/build-security.mjs --bundle.
// Run: node --test "tests/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');

test('security review --bundle writes a self-contained offline HTML file with zero external asset links', () => {
  const dir = mkdtempSync(join(tmpdir(), 'avd-ops-bundle-'));
  const out = join(dir, 'avd-ops-security-review.html');
  try {
    execFileSync(process.execPath, [join(root, 'scripts/site/build-security.mjs'), '--bundle', '--out', out], { stdio: 'pipe' });
    const size = statSync(out).size;
    assert.ok(size > 20 * 1024 && size < 512 * 1024, `unexpected bundle size: ${size}`);
    const html = readFileSync(out, 'utf8');
    assert.doesNotMatch(html, /<link rel="stylesheet"/, 'no external stylesheet links');
    assert.doesNotMatch(html, /(?:href|src)="assets\//, 'no relative asset links');
    assert.doesNotMatch(html, /@font-face/, 'no @font-face font fetches');
    assert.doesNotMatch(html, /fonts\.(googleapis|gstatic)\.com/, 'no external font hosts');
    assert.match(html, /--bg:#f5f7f7/, 'design tokens inlined');
    assert.match(html, /var KEY = 'avd-ops-theme';/, 'theme.js inlined');
    assert.match(html, /data:image\/svg\+xml;base64,/, 'SVG brand assets inlined');
    assert.match(html, /Community research project\. Use at your own risk\. No warranty\./, 'research notice present');

    const lock = JSON.parse(read('site/data/security-review.lock.json'));
    const map = JSON.parse(read('site/data/security-review.json'));
    assert.match(html, new RegExp(`Offline review bundle · built \\d{4}-\\d{2}-\\d{2} · avd-assess commit <span class="mono">${lock.commit.slice(0, 7)}<\\/span>`), 'offline provenance note');
    for (const area of map.areas) {
      for (const claim of area.claims) {
        assert.ok(html.includes(`id="c-${claim.id}"`), `claim ${claim.id} present in bundle`);
      }
    }
    for (const [, href] of html.matchAll(/\bhref="([^"]+)"/g)) {
      assert.match(href, /^(https?:\/\/|mailto:|data:|#)/i, `non-absolute href left in bundle: ${href}`);
    }
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
