// UI, CSP, zero-network, CLI-bridge, and offline-archive tests for site/deploy/ (ADR 0064).
// Run: node --test tests/deploy-ui.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { assertDeployDataBudget, DEPLOY_DATA_MAX_BYTES } from '../scripts/deploy/build-deploy-data.mjs';
import { buildOfflineArchive } from '../scripts/deploy/build-offline-archive.mjs';
import { DISCLAIMER } from '../scripts/site/disclaimer.mjs';

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL('../', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

function stripJsComments(src) {
  return src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1');
}

test('deploy-data.js matches contracts, schemas, and snapshots (build-deploy-data.mjs --check) within 160 KiB budget', () => {
  execFileSync(process.execPath, [join(root, 'scripts/deploy/build-deploy-data.mjs'), '--check'], { stdio: 'pipe' });
  const deployDataPath = join(root, 'site/deploy/deploy-data.js');
  const size = statSync(deployDataPath).size;
  assert.ok(size <= DEPLOY_DATA_MAX_BYTES, `deploy-data.js (${size}) exceeds ${DEPLOY_DATA_MAX_BYTES} bytes`);
  assert.equal(DEPLOY_DATA_MAX_BYTES, 163840);
  assert.throws(() => assertDeployDataBudget('x'.repeat(DEPLOY_DATA_MAX_BYTES + 1)), /exceeds bundle budget/);
  const rawDeployData = read('site/deploy/deploy-data.js');
  assert.equal(rawDeployData.includes('federalavd-template-params-snapshot/v1'), false);
  assert.equal(rawDeployData.includes('"resourceTypes"'), false);
  const data = require(deployDataPath);
  assert.equal(data.contract.schema, 'avdops-deploy-contract/v1');
  assert.equal(data.configSchema.$id, 'https://avd-ops.dev/schemas/deploy-config/v1.json');
  assert.equal(data.checkpointSchema.$id, 'https://avd-ops.dev/schemas/deploy-checkpoint/v1.json');
  assert.equal(data.snapshot.schema, 'federalavd-schema-snapshot/v1');
  assert.equal(data.retailPrices.schema, 'federalavd-retail-prices/v1');
});

test('site/deploy/index.html enforces strict CSP, DS 3.1.0 wizard layout, CLI bridge controls, and valid local links', () => {
  const html = read('site/deploy/index.html');
  assert.match(html, /<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'self'; object-src 'none'">/);
  assert.match(html, /<meta name="referrer" content="no-referrer">/);
  assert.match(html, /<meta name="color-scheme" content="light dark">/);
  assert.match(html, /<ol class="wz-progress" id="steps-bar"/);
  for (const phrase of [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.labOnly, DISCLAIMER.warranty, DISCLAIMER.contribute]) {
    assert.ok(html.includes(phrase), `site/deploy/index.html is missing ${phrase}`);
  }
  assert.match(html, /https:\/\/avd-ops\.github\.io\/avd-landing-zone\/portal\//);
  assert.match(html, /id="public-host-banner"/);

  for (let i = 0; i <= 7; i++) {
    assert.match(html, new RegExp(`data-step="${i}"`), `missing step ${i}`);
  }

  // CLI export bridge, hardened Cloud Shell snippet, defaultRouting (nat/nva/default), and azureFiles
  assert.match(html, /id="dl-cli-config"/);
  assert.match(html, /id="cmd-cli-local"/);
  assert.match(html, /Invoke-FederalAvdDeploy\.ps1 -ConfigFile \.\/deploy-config\.json/);
  assert.match(html, /id="cmd-cli-cloudshell"/);
  assert.match(html, /GIT_CONFIG_NOSYSTEM/);
  assert.match(html, /core\.hooksPath=/);
  assert.doesNotMatch(html, /include\.path=/);
  assert.match(html, /<select id="cfg-storage">[\s\S]*?<option value="azureFiles" selected>/);
  assert.doesNotMatch(html, /<option value="azurefiles"/);
  assert.match(html, /<select id="cfg-routing">[\s\S]*?<option value="nat" selected>[\s\S]*?<option value="nva">[\s\S]*?<option value="default">/);
  assert.match(html, /<input[^>]*id="cfg-nva-ip"[^>]*autocomplete="off"/i);

  // No inline styles, inline scripts, event handlers, probe.js, or site/assets/theme.js
  assert.doesNotMatch(html, /<style\b/i);
  assert.doesNotMatch(html, /\sstyle="/i);
  assert.doesNotMatch(html, /\son[a-z]+\s*=/i);
  assert.doesNotMatch(html, /(?:href|src|action)\s*=\s*["']?\s*(?:javascript:|data:text\/html)/i);
  assert.doesNotMatch(html, /probe\.js/i);
  assert.doesNotMatch(html, /\.\.\/assets\/theme\.js/i);
  assert.doesNotMatch(html, /class="iconbtn customize"/i);

  for (const [tag] of html.matchAll(/<script\b[^>]*>/gi)) {
    assert.match(tag, /^<script src="[a-z0-9./_-]+\.js">$/i, `disallowed script tag: ${tag}`);
  }

  // Native <dialog> sheets must not duplicate role="dialog" or aria-modal
  for (const [dlg] of html.matchAll(/<dialog\b[^>]*>/gi)) {
    assert.doesNotMatch(dlg, /\brole="dialog"/i);
    assert.doesNotMatch(dlg, /\baria-modal=/i);
  }

  // Every relative href/src resolves on disk (federalavd-deploy-offline.zip is built at publish time in pages.yml).
  const pagesWf = read('.github/workflows/pages.yml');
  assert.match(pagesWf, /build-offline-archive\.mjs --out [^\n]+ --zip site\/deploy\/federalavd-deploy-offline\.zip/);
  assert.match(html, /href="federalavd-deploy-offline\.zip"/);
  for (const [, ref] of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
    if (/^(https?:|mailto:|#)/.test(ref)) continue;
    const clean = ref.split('#')[0].split('?')[0];
    if (clean === 'federalavd-deploy-offline.zip') continue;
    const target = join(root, dirname('site/deploy/index.html'), clean);
    assert.ok(existsSync(target), `broken relative link in site/deploy/index.html: ${ref}`);
  }
  // All paste boxes and approved-subs textarea disable browser autocomplete.
  for (const [ta] of html.matchAll(/<textarea\b[^>]*class="[^"]*paste[^"]*"[^>]*>/gi)) {
    assert.match(ta, /\bautocomplete="off"/i, `paste textarea missing autocomplete="off": ${ta}`);
  }
  assert.match(html, /<textarea[^>]*id="cfg-approved-subs"[^>]*autocomplete="off"/i);
});

test('site/deploy/deploy.css uses design tokens only with zero raw hex colors or external URLs', () => {
  const css = read('site/deploy/deploy.css').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b/i, 'raw hex color found in deploy.css');
  assert.doesNotMatch(css, /url\(\s*['"]?https?:/i, 'external URL found in deploy.css');
  assert.match(css, /dialog\.sheet\[open\]/);
  assert.match(css, /overscroll-behavior:\s*contain/);
});

test('site/deploy scripts make zero network calls, zero unsafe DOM sinks, and never persist IDs in localStorage', () => {
  const scripts = ['deploy-theme.js', 'deploy-data.js', 'deploy-core.js', 'deploy-page.js'];
  const banned = [
    /\bfetch\s*\(/,
    /\bXMLHttpRequest\b/,
    /\bWebSocket\b/,
    /\bEventSource\b/,
    /\bsendBeacon\s*\(/,
    /\beval\s*\(/,
    /\bnew\s+Function\b/,
    /\.innerHTML\b/,
    /\.outerHTML\b/,
    /\.insertAdjacentHTML\b/,
    /document\.write\b/,
    /probe\.js/i,
  ];
  for (const name of scripts) {
    const code = stripJsComments(read(`site/deploy/${name}`));
    for (const re of banned) {
      assert.equal(re.test(code), false, `${name} matched banned pattern ${re}`);
    }
    // Check localStorage.setItem keys are strictly non-sensitive UI preferences
    for (const [, arg] of code.matchAll(/localStorage\.setItem\s*\(\s*([^,]+),/g)) {
      const trimmed = arg.trim();
      assert.match(trimmed, /^(?:THEME_KEY|DEV_KEY|RUNIN_PREF_KEY|'avd-ops-theme'|'avd-ops-devmode'|'avd-ops-deploy-runin')$/, `${name}: unexpected localStorage key ${trimmed}`);
    }
  }
});

test('buildOfflineArchive creates a self-contained multi-file archive including contracts/schemas and zero probe.js/theme.js', () => {
  const tmp = mkdtempSync(join(tmpdir(), 'avdops-deploy-archive-'));
  try {
    const outDir = join(tmp, 'offline');
    const zipPath = join(tmp, 'offline.zip');
    const res = buildOfflineArchive(outDir, { zipPath });
    assert.ok(res.fileCount >= 28, `expected >= 28 files, got ${res.fileCount}`);
    assert.ok(existsSync(join(outDir, 'index.html')));
    assert.ok(existsSync(join(outDir, 'deploy-contract.json')));
    assert.ok(existsSync(join(outDir, 'deploy-config.schema.json')));
    assert.ok(existsSync(join(outDir, 'deploy-checkpoint.schema.json')));
    assert.ok(existsSync(join(outDir, 'assets/avd-ops.css')));
    assert.ok(existsSync(join(outDir, 'assets/engine/core.js')));
    assert.ok(existsSync(join(outDir, 'assets/engine/redact.js')));
    assert.equal(existsSync(join(outDir, 'assets/engine/probe.js')), false);
    assert.equal(existsSync(join(outDir, 'assets/theme.js')), false);

    const archivedHtml = readFileSync(join(outDir, 'index.html'), 'utf8');
    assert.doesNotMatch(archivedHtml, /\.\.\/assets\//);
    assert.doesNotMatch(archivedHtml, /href="federalavd-deploy-offline\.zip"/);
    for (const [, ref] of archivedHtml.matchAll(/(?:href|src)="([^"]+)"/g)) {
      if (/^(https?:|mailto:|#)/.test(ref)) continue;
      const clean = ref.split('#')[0].split('?')[0];
      assert.ok(existsSync(join(outDir, clean)), `archive missing ${clean}`);
    }

    const zipBuf = readFileSync(zipPath);
    assert.equal(zipBuf.subarray(0, 4).toString('binary'), 'PK\x03\x04');
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
});

test('deploy-page.js scrubs sensitive fields on pagehide, wires CLI export, and issue-guard workflows stay SHA-pinned and injection-safe', () => {
  const pageJs = read('site/deploy/deploy-page.js');
  assert.match(pageJs, /addEventListener\('pagehide'/);
  assert.match(pageJs, /cfg-nva-ip/);
  assert.match(pageJs, /dl-cli-config/);
  assert.match(pageJs, /buildDeployConfig/);
  assert.match(pageJs, /report-preview'\)\.addEventListener\('input'/);

  for (const wfPath of ['.github/workflows/reusable-issue-guard.yml', '.github/workflows/issue-guard.yml']) {
    const wf = read(wfPath);
    for (const [, ref] of wf.matchAll(/uses:\s*actions\/[a-z0-9-]+@([^\s#]+)/gi)) {
      assert.match(ref, /^[0-9a-f]{40}$/, `${wfPath}: action not SHA-pinned (${ref})`);
    }
    if (wfPath.includes('reusable-issue-guard')) {
      assert.match(wf, /persist-credentials:\s*false/);
    }
    const runBlocks = wf.split(/\n\s+run:\s*\|?\s*\n/).slice(1).map((block) => {
      const lines = [];
      for (const line of block.split('\n')) {
        if (line.trim() === '' || /^\s{10,}/.test(line)) lines.push(line);
        else break;
      }
      return lines.join('\n');
    });
    for (const block of runBlocks) {
      assert.doesNotMatch(block, /\$\{\{/, `${wfPath}: expression interpolated directly in run:`);
    }
  }
});
