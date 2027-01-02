// UI, CSP, zero-network, CLI-bridge, and offline-archive tests for site/deploy/ (ADR 0064).
// Run: node --test tests/deploy-ui.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { webcrypto } from 'node:crypto';
import { createRequire } from 'node:module';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import { gzipSync } from 'node:zlib';
import { assertDeployDataBudget, DEPLOY_DATA_MAX_BYTES } from '../scripts/deploy/build-deploy-data.mjs';
import { assertMissionLzDataBudget, MISSIONLZ_DATA_MAX_BYTES } from '../scripts/deploy/build-missionlz-data.mjs';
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
  assert.equal(data.configSchema.$id, 'https://assess.avd-ops.dev/schemas/deploy-config/v2.json');
  assert.equal(data.checkpointSchema.$id, 'https://avd-ops.dev/schemas/deploy-checkpoint/v1.json');
  assert.equal(data.snapshot.schema, 'federalavd-schema-snapshot/v1');
  assert.equal(data.retailPrices.schema, 'federalavd-retail-prices/v1');

  // Verify Wave 2 catalog-pin.js + catalog-slices/*.js + deploy-data.js stay <= 80 KB gzipped (81920 bytes).
  const sliceFiles = readdirSync(join(root, 'site/deploy/catalog-slices')).filter((f) => f.endsWith('.js')).sort();
  assert.ok(sliceFiles.includes('retail-prices.js'));
  assert.ok(sliceFiles.includes('catalog-meta.js'));
  let dataAndCatalogGz = gzipSync(readFileSync(deployDataPath)).length
    + gzipSync(readFileSync(join(root, 'site/deploy/catalog-pin.js'))).length;
  for (const sf of sliceFiles) {
    dataAndCatalogGz += gzipSync(readFileSync(join(root, 'site/deploy/catalog-slices', sf))).length;
  }
  assert.ok(dataAndCatalogGz <= 81920, `catalog/data JS gz (${dataAndCatalogGz}) exceeds 80 KB (81920 bytes)`);
  assert.equal(rawDeployData.includes('avd-caf-binding/v1'), false);
  assert.equal(rawDeployData.includes('federalavd-naming-snapshot/v1'), false);

  execFileSync(process.execPath, [join(root, 'scripts/deploy/build-missionlz-data.mjs'), '--check'], { stdio: 'pipe' });
  const mlzDataPath = join(root, 'site/deploy/missionlz-data.js');
  const mlzSize = statSync(mlzDataPath).size;
  assert.ok(mlzSize <= MISSIONLZ_DATA_MAX_BYTES, `missionlz-data.js (${mlzSize}) exceeds ${MISSIONLZ_DATA_MAX_BYTES} bytes`);
  assert.equal(MISSIONLZ_DATA_MAX_BYTES, 262144);
  assert.throws(() => assertMissionLzDataBudget('x'.repeat(MISSIONLZ_DATA_MAX_BYTES + 1)), /exceeds bundle budget/);
  const mlzData = require(mlzDataPath);
  assert.equal(mlzData.contract.schema, 'avdops-missionlz-contract/v1');
  assert.equal(mlzData.retailPrices.schema, 'missionlz-retail-prices/v1');
});

test('site/deploy/index.html enforces strict CSP, DS 3.1.0 wizard layout, CLI bridge controls, and valid local links', () => {
  const html = read('site/deploy/index.html');
  assert.match(html, /<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'">/);
  assert.match(html, /<meta name="referrer" content="no-referrer">/);
  assert.match(html, /<meta name="color-scheme" content="light dark">/);
  assert.match(html, /<ol class="wz-progress" id="steps-bar"/);
  for (const phrase of [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.labOnly, DISCLAIMER.warranty, DISCLAIMER.contribute]) {
    assert.ok(html.includes(phrase), `site/deploy/index.html is missing ${phrase}`);
  }
  assert.match(html, /https:\/\/github\.com\/avd-ops\/avd-toolkit\/tree\/main\/deploy/);
  assert.doesNotMatch(html, /avd-ops\.github\.io\/avd-landing-zone\/portal/);
  assert.match(html, /id="public-host-banner"/);

  for (let i = 0; i <= 7; i++) {
    assert.match(html, new RegExp(`data-step="${i}"`), `missing step ${i}`);
  }

  // CLI export bridge, hardened Cloud Shell snippet, defaultRouting (nat/nva/default), and azureFiles
  assert.match(html, /id="dl-cli-config"/);
  assert.match(html, /id="cmd-cli-local"/);
  assert.match(html, /deploy\/scripts\/deploy\/Invoke-FederalAvdDeploy\.ps1 -ConfigFile \.\/deploy-config\.json/);
  assert.match(html, /id="cmd-cli-cloudshell"/);
  assert.match(html, /https:\/\/github\.com\/avd-ops\/avd-toolkit\.git/);
  assert.match(html, /<code>avd-toolkit<\/code> release notes \/ SLSA attestation/);
  assert.doesNotMatch(html, /signed <code>avd-ops<\/code>|from-signed-release/i);
  assert.doesNotMatch(html, /https:\/\/github\.com\/avd-ops\/avd-ops\.git/);
  assert.match(html, /GIT_CONFIG_NOSYSTEM/);
  assert.match(html, /core\.hooksPath=/);
  assert.doesNotMatch(html, /include\.path=/);
  assert.match(html, /<select id="cfg-storage">[\s\S]*?<option value="azureFiles" selected>/);
  assert.doesNotMatch(html, /<option value="azurefiles"/);
  assert.match(html, /<select id="cfg-routing">[\s\S]*?<option value="nat" selected>[\s\S]*?<option value="nva">[\s\S]*?<option value="default">/);
  assert.match(html, /<select id="cfg-disk-keys">[\s\S]*?<option value="PlatformManaged">[\s\S]*?<option value="CustomerManaged">[\s\S]*?<option value="CustomerManagedHSM">/);
  assert.match(html, /id="hsm-warning"[\s\S]*?CustomerManaged[\s\S]*?keyVaults\.bicep:134/);
  assert.match(html, /<input[^>]*id="cfg-nva-ip"[^>]*autocomplete="off"/i);

  // No inline styles, inline scripts, event handlers, probe.js, or site/assets/theme.js
  assert.doesNotMatch(html, /<style\b/i);
  assert.doesNotMatch(html, /\sstyle="/i);
  assert.doesNotMatch(html, /\son[a-z]+\s*=/i);
  assert.doesNotMatch(html, /(?:href|src|action)\s*=\s*["']?\s*(?:javascript:|data:text\/html)/i);
  assert.doesNotMatch(html, /probe\.js/i);
  assert.doesNotMatch(html, /\.\.\/assets\/theme\.js/i);
  assert.doesNotMatch(html, /class="iconbtn customize"/i);

  const scriptSrcs = [];
  for (const [tag] of html.matchAll(/<script\b[^>]*>/gi)) {
    assert.match(tag, /^<script src="[a-z0-9./_-]+\.js">$/i, `disallowed script tag: ${tag}`);
    assert.doesNotMatch(tag, /\b(?:defer|type="module"|crossorigin)\b/i, `classic script invariant violated: ${tag}`);
    const m = tag.match(/src="([^"]+)"/i);
    if (m) scriptSrcs.push(m[1]);
  }
  assert.ok(scriptSrcs.includes('catalog-pin.js'), 'index.html must load catalog-pin.js');
  assert.ok(scriptSrcs.includes('catalog-slices/retail-prices.js'), 'index.html must load catalog-slices/retail-prices.js');
  assert.ok(scriptSrcs.includes('catalog-slices/catalog-meta.js'), 'index.html must load catalog-slices/catalog-meta.js');
  for (const sf of readdirSync(join(root, 'site/deploy/catalog-slices')).filter((f) => f.endsWith('.js'))) {
    assert.ok(scriptSrcs.includes(`catalog-slices/${sf}`), `index.html missing classic <script> for catalog-slices/${sf}`);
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
  const sliceScripts = readdirSync(join(root, 'site/deploy/catalog-slices'))
    .filter((f) => f.endsWith('.js'))
    .sort()
    .map((f) => `catalog-slices/${f}`);
  const scripts = ['deploy-theme.js', 'catalog-pin.js', ...sliceScripts, 'deploy-data.js', 'missionlz-data.js', 'deploy-core.js', 'deploy-page.js'];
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
    assert.ok(res.fileCount >= 38, `expected >= 38 files, got ${res.fileCount}`);
    assert.ok(existsSync(join(outDir, 'index.html')));
    assert.ok(existsSync(join(outDir, 'missionlz-data.js')));
    assert.ok(existsSync(join(outDir, 'deploy-contract.json')));
    assert.ok(existsSync(join(outDir, 'deploy-config.schema.json')));
    assert.ok(existsSync(join(outDir, 'deploy-checkpoint.schema.json')));
    assert.ok(existsSync(join(outDir, 'workload-plan.schema.json')));
    assert.ok(existsSync(join(outDir, 'catalog-pin.js')));
    for (const sf of readdirSync(join(root, 'site/deploy/catalog-slices')).filter((f) => f.endsWith('.js'))) {
      assert.ok(existsSync(join(outDir, 'catalog-slices', sf)), `archive missing catalog-slices/${sf}`);
    }
    assert.ok(existsSync(join(outDir, 'federalavd-handoff.schema.json')));
    assert.ok(existsSync(join(outDir, 'byo-deployer-handoff.schema.json')));
    assert.ok(existsSync(join(outDir, 'caf-binding.schema.json')));
    assert.ok(existsSync(join(outDir, 'caf-binding.lock.json')));
    assert.ok(existsSync(join(outDir, 'federalavd-naming-snapshot.json')));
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
  assert.match(pageJs, /addEventListener\('pageshow'/);
  assert.match(pageJs, /event\.persisted/);
  assert.match(pageJs, /parseCafBinding/);
  assert.match(pageJs, /mergeCafBindings/);
  assert.match(pageJs, /cafOrgBinding/);
  assert.match(pageJs, /cafStampBinding/);
  assert.match(pageJs, /cfg-nva-ip/);
  assert.match(pageJs, /dl-cli-config/);
  assert.match(pageJs, /buildDeployConfig/);
  assert.match(pageJs, /report-preview'\)\.addEventListener\('input'/);

  const html = read('site/deploy/index.html');
  for (const id of [
    'caf-org-file', 'caf-stamp-file', 'caf-preview', 'caf-kv', 'caf-error', 'caf-clear',
    'cfg-caf-workload', 'cfg-caf-env', 'cfg-caf-delimiter', 'cfg-caf-req-tags', 'cfg-caf-tags',
    'cfg-rg-overrides', 'cfg-mon-sub', 'cfg-dns-sub', 'cfg-ro-subs', 'cfg-audit-retention',
    'cfg-ingestion-gb', 'caf-config-error',
  ]) {
    assert.match(html, new RegExp(`id="${id}"`), `index.html missing C37 element #${id}`);
  }
  for (const textId of [
    'cfg-caf-workload', 'cfg-caf-env', 'cfg-caf-req-tags', 'cfg-caf-tags',
    'cfg-rg-overrides', 'cfg-mon-sub', 'cfg-dns-sub', 'cfg-ro-subs',
  ]) {
    assert.match(html, new RegExp(`id="${textId}"[^>]*autocomplete="off"`, 'i'), `#${textId} missing autocomplete="off"`);
    assert.match(html, new RegExp(`id="${textId}"[^>]*spellcheck="false"`, 'i'), `#${textId} missing spellcheck="false"`);
  }

  for (const id of [
    'cfg-sub', 'cfg-tenant', 'cfg-approved-subs', 'cfg-existing-vnet', 'cfg-subnet-id',
    'cfg-nva-ip', 'cfg-appgroups', 'cfg-kv-name', 'cfg-kv-admin-user', 'cfg-kv-admin-pass',
    'cfg-caf-workload', 'cfg-caf-env', 'cfg-caf-req-tags', 'cfg-caf-tags', 'cfg-rg-overrides',
    'cfg-mon-sub', 'cfg-dns-sub', 'cfg-ro-subs', 'cfg-audit-retention', 'cfg-ingestion-gb',
    'intake-file', 'state-load-file', 'caf-org-file', 'caf-stamp-file', 'workload-plan-file',
    'workload-plan-file-name', 'workload-plan-error', 'workload-plan-export-status',
    'workload-plan-kv', 'workload-plan-badges', 'workload-plan-cohorts', 'workload-plan-preview',
  ]) {
    assert.ok(pageJs.includes(`'${id}'`), `deploy-page.js missing pagehide wipe for ${id}`);
  }

  assert.ok(pageJs.includes('cfg-host-placement'), 'deploy-page.js missing cfg-host-placement wiring/wipe');
  assert.ok(pageJs.includes("document.createElement('a')"), 'deploy-page.js must create learnLinks via createElement("a")');
  assert.ok(pageJs.includes("'noopener noreferrer'"), 'deploy-page.js must set rel="noopener noreferrer" on learnLinks');

  for (const wfPath of [
    '.github/workflows/reusable-issue-guard.yml',
    '.github/workflows/reusable-pr-text-guard.yml',
    '.github/workflows/issue-guard.yml',
    '.github/workflows/pr-text-guard.yml',
  ]) {
    const wf = read(wfPath);
    for (const [, ref] of wf.matchAll(/uses:\s*actions\/[a-z0-9-]+@([^\s#]+)/gi)) {
      assert.match(ref, /^[0-9a-f]{40}$/, `${wfPath}: action not SHA-pinned (${ref})`);
    }
    if (wfPath.includes('reusable-')) {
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

test('deploy-page.js C37 import, inline auditRetentionDays error resilience, public-redacted scrubbing, and pagehide/pageshow wipe', async () => {
  const html = read('site/deploy/index.html');
  const elements = new Map();
  const docListeners = new Map();
  const winListeners = new Map();

  const makeMockEl = (tag, id = '') => {
    const classes = new Set();
    const attrs = new Map();
    const listeners = new Map();
    const children = [];
    const el = {
      tagName: tag.toUpperCase(),
      id,
      type: '',
      value: '',
      checked: false,
      disabled: false,
      textContent: '',
      dataset: {},
      options: [],
      children,
      validity: { valid: true },
      set innerHTML(_v) {
        throw new Error('Forbidden innerHTML write detected in DOM rendering');
      },
      get firstChild() { return children[0] || null; },
      get nextElementSibling() { return null; },
      classList: {
        add: (...cs) => cs.forEach((c) => classes.add(c)),
        remove: (...cs) => cs.forEach((c) => classes.delete(c)),
        toggle: (c, force) => (force === undefined ? (classes.has(c) ? classes.delete(c) : classes.add(c)) : (force ? classes.add(c) : classes.delete(c))),
        contains: (c) => classes.has(c),
      },
      setAttribute: (k, v) => { attrs.set(k, String(v)); },
      getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
      removeAttribute: (k) => { attrs.delete(k); },
      hasAttribute: (k) => attrs.has(k),
      appendChild: (ch) => { children.push(ch); return ch; },
      removeChild: (ch) => {
        const idx = children.indexOf(ch);
        if (idx >= 0) children.splice(idx, 1);
        return ch;
      },
      addEventListener: (evt, fn) => {
        if (!listeners.has(evt)) listeners.set(evt, []);
        listeners.get(evt).push(fn);
      },
      dispatchEvent: async (eventObj) => {
        const ev = eventObj || {};
        if (!ev.target) ev.target = el;
        for (const fn of (listeners.get(ev.type) || [])) {
          await fn(ev);
        }
      },
      querySelector: (sel) => diskOptions[sel] || null,
      querySelectorAll: () => [],
      matches: () => false,
      click: () => {},
      remove: () => {},
      focus: () => {},
    };
    return el;
  };
  const diskOptions = {
    'option[value="PlatformManaged"]': makeMockEl('option'),
    'option[value="CustomerManaged"]': makeMockEl('option'),
  };

  for (const [, fullTag, tagName, attrs] of html.matchAll(/(<([a-z0-9-]+)\b([^>]*\bid="([^"]+)"[^>]*)>)/gi)) {
    const idMatch = attrs.match(/\bid="([^"]+)"/i);
    const id = idMatch && idMatch[1];
    if (!id || elements.has(id)) continue;
    const el = makeMockEl(tagName, id);
    const typeMatch = attrs.match(/\btype="([^"]+)"/i);
    if (typeMatch) el.type = typeMatch[1];
    if (id === 'cfg-cloud') el.options = [{ value: 'commercial', disabled: false }, { value: 'usgov', disabled: false }];
    if (id === 'cfg-identity') {
      el.options = ['ActiveDirectoryDomainServices', 'EntraDomainServices', 'EntraKerberos-Hybrid', 'EntraKerberos-CloudOnly', 'EntraId']
        .map((value) => ({ value, disabled: false }));
    }
    elements.set(id, el);
  }
  const makeRadio = (value) => Object.assign(makeMockEl('input'), { value });
  const radioMap = {
    'input[name="deploy-path"][value="standard"]': makeRadio('standard'),
    'input[name="deploy-path"][value="poc"]': makeRadio('poc'),
    'input[name="deploy-path"][value="automated"]': makeRadio('automated'),
    'input[name="runin"][value="cloudshell-pwsh"]': makeRadio('cloudshell-pwsh'),
  };

  let lastDownloaded = null;
  const mockBlob = class {
    constructor(parts) {
      this.textContent = parts.join('');
    }
  };
  const ctxObj = {
    console,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
    Uint8Array,
    ArrayBuffer,
    DataView,
    TextEncoder,
    TextDecoder,
    crypto: webcrypto,
    Blob: mockBlob,
    URL: {
      createObjectURL: (blob) => { lastDownloaded = blob.textContent; return 'blob:mock'; },
      revokeObjectURL: () => {},
    },
    localStorage: { getItem: () => null, setItem: () => {} },
    HTMLButtonElement: function HTMLButtonElement() {},
    HTMLDialogElement: function HTMLDialogElement() {},
    CSS: { supports: () => true },
    document: {
      getElementById: (id) => elements.get(id) || null,
      createElement: (tag) => makeMockEl(tag),
      querySelector: (sel) => radioMap[sel] || null,
      querySelectorAll: (sel) => (sel === 'input[name="deploy-path"]'
        ? [
            radioMap['input[name="deploy-path"][value="standard"]'],
            radioMap['input[name="deploy-path"][value="poc"]'],
            radioMap['input[name="deploy-path"][value="automated"]'],
          ]
        : []),
      addEventListener: (evt, fn) => {
        if (!docListeners.has(evt)) docListeners.set(evt, []);
        docListeners.get(evt).push(fn);
      },
      body: { appendChild: () => {} },
    },
  };
  ctxObj.window = ctxObj;
  ctxObj.self = ctxObj;
  ctxObj.location = { protocol: 'http:', hostname: 'localhost' };
  ctxObj.scrollTo = () => {};
  ctxObj.addEventListener = (evt, fn) => {
    if (!winListeners.has(evt)) winListeners.set(evt, []);
    winListeners.get(evt).push(fn);
  };
  const context = vm.createContext(ctxObj);
  const catalogSliceRels = readdirSync(join(root, 'site/deploy/catalog-slices'))
    .filter((f) => f.endsWith('.js'))
    .sort()
    .map((f) => `site/deploy/catalog-slices/${f}`);
  for (const rel of [
    'site/assets/engine/core.js',
    'site/assets/engine/blocks.js',
    'site/assets/engine/runin.js',
    'site/assets/engine/statelines.js',
    'site/assets/engine/redact.js',
    'site/deploy/catalog-pin.js',
    ...catalogSliceRels,
    'site/deploy/deploy-data.js',
    'site/deploy/missionlz-data.js',
    'site/deploy/deploy-core.js',
    'site/deploy/deploy-page.js',
  ]) {
    vm.runInContext(read(rel), context, { filename: rel });
  }
  for (let i = 0; i < 200; i++) {
    const cfgErr = elements.get('caf-config-error').textContent || '';
    const costErr = (elements.get('cost-error') && elements.get('cost-error').textContent) || '';
    const priced = (elements.get('cost-priced') && elements.get('cost-priced').textContent) || '';
    if (priced !== '' && !/verification pending/i.test(cfgErr) && !/verification pending/i.test(costErr)) break;
    await new Promise((r) => setTimeout(r, 10));
  }

  const SUB = '11111111-1111-1111-1111-111111111111';
  const RO_SUB = '44444444-4444-4444-4444-444444444444';
  const TEN = '22222222-2222-2222-2222-222222222222';

  const orgDoc = {
    schema: 'avd-caf-binding/v1',
    layer: 'org',
    profileName: 'contoso-secret-org',
    tenantId: TEN,
    approvedSubscriptions: [SUB],
    monitoringSubscription: { subscriptionId: RO_SUB, readOnlyPlatformSubscription: true },
    naming: {
      components: ['resourceType', 'workload', 'purpose', 'environment', 'location'],
      delimiter: '-',
      workload: 'secretwork',
      environment: 'prod',
    },
    tagging: {
      requiredTagKeys: ['owner'],
      standardTags: { owner: 'SecretOwnerTag' },
    },
  };
  const stampDoc = {
    schema: 'avd-caf-binding/v1',
    layer: 'stamp',
    profileName: 'contoso-stamp',
    tenantId: TEN,
    targetSubscriptionId: SUB,
    identifier: 'avd01',
    virtualMachineNamePrefix: 'avdvm',
    resourceGroups: {
      strategy: 'layered',
      overrides: { vnetResourceGroupName: 'rg-secret-vnet' },
    },
  };

  await elements.get('caf-org-file').dispatchEvent({
    type: 'change',
    target: {
      files: [{ name: 'org.json', size: 100, text: async () => JSON.stringify(orgDoc) }],
      value: 'C:\\fakepath\\org.json',
    },
  });
  await elements.get('caf-stamp-file').dispatchEvent({
    type: 'change',
    target: {
      files: [{ name: 'stamp.json', size: 100, text: async () => JSON.stringify(stampDoc) }],
      value: 'C:\\fakepath\\stamp.json',
    },
  });

  assert.equal(elements.get('caf-error').textContent, '');
  assert.equal(elements.get('caf-preview').classList.contains('hidden'), false);
  assert.equal(elements.get('cfg-sub').value, SUB);
  assert.equal(elements.get('cfg-tenant').value, TEN);
  assert.equal(elements.get('cfg-caf-workload').value, 'secretwork');
  assert.equal(elements.get('cfg-mon-sub').value, RO_SUB);

  // Trigger auditRetentionDays > 31 in lab mode -> must render inline error without throwing, including during handlePaste
  elements.get('cfg-audit-retention').value = '90';
  await elements.get('cfg-audit-retention').dispatchEvent({ type: 'input', target: elements.get('cfg-audit-retention') });
  assert.match(elements.get('caf-config-error').textContent, /caf-audit-retention-gate/);
  assert.match(elements.get('spend-gate-status').textContent, /Blocked:.*31/);

  const preflightStateLine = `<<<AVDOPS-STATE ${JSON.stringify({
    v: 1,
    stage: 'predeploy',
    status: 'ready',
    path: 'standard',
    cloud: 'commercial',
    templateRef: '83fd7b29e25311a0761f48c06b45209946de55cf',
    outputs: { subscriptionIds: [SUB], createdResourceGroups: [], labRunId: 'lab-001' },
    errors: [],
    warnings: [],
  })} AVDOPS-STATE>>>`;
  elements.get('paste-preflight').value = preflightStateLine;
  await elements.get('parse-preflight').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('paste-preflight').value, '');
  assert.ok(elements.get('reply-preflight').children.length > 0);
  assert.equal(elements.get('reply-preflight').classList.contains('hidden'), false);

  // Trigger consolidatedResourceGroupName in lab mode -> must pre-surface caf-rg-lab-ban in #caf-config-error during renderCost()
  const prevAuditRetention = elements.get('cfg-audit-retention').value;
  const prevRgOverrides = elements.get('cfg-rg-overrides').value;
  elements.get('cfg-audit-retention').value = '';
  await elements.get('cfg-audit-retention').dispatchEvent({ type: 'input', target: elements.get('cfg-audit-retention') });
  elements.get('cfg-rg-overrides').value = 'consolidatedResourceGroupName=rg-lab-consolidated';
  await elements.get('cfg-rg-overrides').dispatchEvent({ type: 'input', target: elements.get('cfg-rg-overrides') });
  assert.match(elements.get('caf-config-error').textContent, /caf-rg-lab-ban/);
  assert.match(elements.get('spend-gate-status').textContent, /Blocked:.*consolidatedResourceGroupName/);

  // Clearing override in lab mode clears #caf-config-error immediately
  elements.get('cfg-rg-overrides').value = prevRgOverrides;
  await elements.get('cfg-rg-overrides').dispatchEvent({ type: 'input', target: elements.get('cfg-rg-overrides') });
  assert.equal(elements.get('caf-config-error').textContent, '');

  // Turning isLab off also allows consolidatedResourceGroupName without error
  elements.get('cfg-rg-overrides').value = 'consolidatedResourceGroupName=rg-prod-consolidated';
  elements.get('cfg-is-lab').checked = false;
  await elements.get('cfg-is-lab').dispatchEvent({ type: 'change', target: elements.get('cfg-is-lab') });
  assert.equal(elements.get('caf-config-error').textContent, '');

  // Restore lab mode and prior override/retention values for remaining checks
  elements.get('cfg-is-lab').checked = true;
  await elements.get('cfg-is-lab').dispatchEvent({ type: 'change', target: elements.get('cfg-is-lab') });
  elements.get('cfg-rg-overrides').value = prevRgOverrides;
  await elements.get('cfg-rg-overrides').dispatchEvent({ type: 'input', target: elements.get('cfg-rg-overrides') });
  elements.get('cfg-audit-retention').value = prevAuditRetention;
  await elements.get('cfg-audit-retention').dispatchEvent({ type: 'input', target: elements.get('cfg-audit-retention') });

  // Switch off lab mode and add monthly ingestion GB -> gate clears and CLI export produces valid deploy-config/v1
  elements.get('cfg-is-lab').checked = false;
  await elements.get('cfg-is-lab').dispatchEvent({ type: 'change', target: elements.get('cfg-is-lab') });
  elements.get('cfg-ingestion-gb').value = '10';
  await elements.get('cfg-ingestion-gb').dispatchEvent({ type: 'input', target: elements.get('cfg-ingestion-gb') });
  assert.equal(elements.get('caf-config-error').textContent, '');
  assert.ok(elements.get('cmd-preflight').textContent.includes(SUB));

  await elements.get('dl-cli-config').dispatchEvent({ type: 'click' });
  const exported = JSON.parse(lastDownloaded);
  assert.equal(exported.schema, 'deploy-config/v2');
  assert.equal(exported.namingConvention.workload, 'secretwork');
  assert.equal(exported.monitoringSubscriptionId, RO_SUB);
  assert.equal(exported.auditRetentionDays, 90);
  assert.equal(exported.unknownCeilings['logAnalytics:ExtendedRetention'], 1.0);

  // public-redacted handoff export scrubs C37 workload, tags, RG overrides, and GUIDs
  await elements.get('dl-handoff').dispatchEvent({ type: 'click' });
  for (const leaked of [SUB, RO_SUB, TEN, 'secretwork', 'SecretOwnerTag', 'rg-secret-vnet']) {
    assert.equal(lastDownloaded.includes(leaked), false, `public-redacted handoff leaked ${leaked}`);
  }

  // Trigger pagehide -> ALL transient fields, reply-* nodes, cmd-* <pre> blocks, & state wiped, then pageshow persisted -> DOM synced clean
  for (const fn of (winListeners.get('pagehide') || [])) fn({ type: 'pagehide' });
  for (const id of [
    'cfg-sub', 'cfg-tenant', 'cfg-caf-workload', 'cfg-caf-env', 'cfg-caf-tags',
    'cfg-rg-overrides', 'cfg-mon-sub', 'cfg-ro-subs', 'cfg-audit-retention', 'cfg-ingestion-gb',
  ]) {
    assert.equal(elements.get(id).value, '', `pagehide did not wipe #${id}`);
  }
  assert.equal(elements.get('caf-preview').classList.contains('hidden'), true);
  assert.equal(elements.get('reply-preflight').children.length, 0, 'pagehide did not clear reply-preflight children');
  assert.equal(elements.get('reply-preflight').classList.contains('hidden'), true);
  for (const cmdId of ['cmd-preflight', 'cmd-resume-3', 'cmd-resume-4', 'cmd-resume-5', 'cmd-networking', 'cmd-shared', 'cmd-hostpool', 'cmd-teardown']) {
    assert.equal(elements.get(cmdId).textContent, '', `pagehide did not wipe #${cmdId}`);
  }
  for (const fn of (winListeners.get('pageshow') || [])) fn({ type: 'pageshow', persisted: true });
  for (let i = 0; i < 200; i++) {
    const cfgErr = elements.get('caf-config-error').textContent || '';
    const costErr = (elements.get('cost-error') && elements.get('cost-error').textContent) || '';
    const priced = (elements.get('cost-priced') && elements.get('cost-priced').textContent) || '';
    if (priced !== '' && !/verification pending/i.test(cfgErr) && !/verification pending/i.test(costErr)) break;
    await new Promise((r) => setTimeout(r, 10));
  }
  assert.equal(elements.get('cfg-sub').value, '');
  assert.equal(elements.get('cfg-caf-workload').value, '');
  assert.equal(elements.get('cfg-host-placement').value, 'azure');

  // Wave 2 workload-plan UI flow: textContent-only rendering (no innerHTML XSS), apply seed, and pagehide/pageshow scrub
  const catalogPin = require(join(root, 'site/deploy/catalog-pin.js'));
  const deployCore = require(join(root, 'site/deploy/deploy-core.js'));
  const xssPlan = {
    schema: 'avd-workload-plan/v1',
    exportMode: 'public-redacted',
    exportable: true,
    pricingCatalogSha256: catalogPin.CATALOG_SHA256,
    pricedAtUtc: catalogPin.CATALOG_PRICED_AT_UTC,
    stalePriceSnapshot: false,
    pricingBasis: 'retail-list',
    customOverridesApplied: false,
    hasSuppressedSmallCohorts: false,
    cloudEnvironment: 'commercial',
    region: 'eastus2',
    inputConfidence: 'observed',
    tcoDisclosure: {
      includedForPreset: 'none',
      includedLicensingLayer: true,
      includedDualRunLayer: true,
      includedPhysicalPcBaseline: false,
      excludedMeters: [],
      unknownMeters: [],
      ceilingGateSeparate: true,
      survivingCohortsOnly: true,
      forStandingScope: 'landing-zone-estate',
    },
    cohorts: [
      {
        cohortId: 'xss12345',
        personaId: 'knowledge-worker',
        inputConfidence: 'observed',
        regionalCapacityStatus: 'available',
        eliminatedTargets: [],
        candidates: [
          {
            candidateId: '<img src=x onerror=alert(1)>',
            target: 'avd-pooled',
            status: 'priced',
            isParetoOptimal: true,
            opsOverheadTier: 'azure-iaas-managed',
            sizing: { valid: true, sku: 'Standard_D4ads_v5', vcpu: 4, memoryGiB: 16, hosts: 2, densityBasis: 'prior' },
            recurringMonthlyTco: 245.52,
            costBreakdown: {
              compute: 188.0,
              computeMeterName: 'ahbHourly',
              osDisk: 39.42,
              profileStorage: 18.1,
              profileStorageFloor: 18.1,
              backup: 0.0,
              licensingDelta: 0.0,
              externalUserAccess: 0.0,
              dualRunOneTime: 0.0,
              physicalPcBaseline: 0.0,
            },
          },
        ],
        recommendation: {
          primaryCandidateId: '<img src=x onerror=alert(1)>',
          primaryStatus: 'priced',
          rationale: '<script>alert(1)</script> & [link](javascript:alert(1))',
          runnerUpCandidateIds: [],
          runnerUpSimplicityCallouts: [],
        },
        handoff: {
          type: 'deploy-config-seed',
          seedRef: '<svg onload=alert(1)>',
          target: 'avd-pooled',
          cloudEnvironment: 'commercial',
          region: 'eastus2',
          vmSku: 'Standard_D4ads_v5',
          hostCount: 2,
          deployer: 'FederalAVD',
        },
      },
    ],
  };
  xssPlan.planFingerprint = deployCore.computePlanFingerprint(xssPlan);
  const xssPlanBytes = Buffer.from(JSON.stringify(xssPlan), 'utf8');
  await elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: {
      files: [{
        name: 'xss-plan.json',
        size: xssPlanBytes.length,
        arrayBuffer: async () => xssPlanBytes.buffer.slice(xssPlanBytes.byteOffset, xssPlanBytes.byteOffset + xssPlanBytes.byteLength),
      }],
      value: 'C:\\fakepath\\xss-plan.json',
    },
  });
  assert.equal(elements.get('workload-plan-error').textContent, '');
  assert.equal(elements.get('workload-plan-preview').classList.contains('hidden'), false);
  assert.equal(elements.get('workload-plan-cohorts').children.length, 1);
  assert.ok(elements.get('workload-plan-cohorts').children[0].textContent.includes('<img src=x onerror=alert(1)>'));
  assert.equal(elements.get('workload-plan-apply').disabled, false);

  await elements.get('dl-workload-plan-md').dispatchEvent({ type: 'click' });
  assert.equal(/<img|<script|<svg/i.test(lastDownloaded), false, 'exported Markdown must escape HTML tags');
  assert.ok(lastDownloaded.includes('&lt;img src=x onerror=alert(1)&gt;'));

  for (const fn of (winListeners.get('pagehide') || [])) fn({ type: 'pagehide' });
  assert.equal(elements.get('workload-plan-file').value, '');
  assert.equal(elements.get('workload-plan-file-name').textContent, '');
  assert.equal(elements.get('workload-plan-error').textContent, '');
  assert.equal(elements.get('workload-plan-export-status').textContent, '');
  assert.equal(elements.get('workload-plan-kv').children.length, 0);
  assert.equal(elements.get('workload-plan-badges').children.length, 0);
  assert.equal(elements.get('workload-plan-cohorts').children.length, 0);
  assert.equal(elements.get('workload-plan-preview').classList.contains('hidden'), true);

  // Verify state.workloadPlan was wiped so export fails closed and apply is a no-op after pagehide + pageshow.
  await elements.get('dl-workload-plan-json').dispatchEvent({ type: 'click' });
  assert.match(elements.get('workload-plan-export-status').textContent, /Export blocked/);
  const prevVmSize = elements.get('cfg-vmsize').value;
  await elements.get('workload-plan-apply').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('cfg-vmsize').value, prevVmSize);
  for (const fn of (winListeners.get('pageshow') || [])) fn({ type: 'pageshow', persisted: true });
  for (let i = 0; i < 200; i++) {
    const cfgErr = elements.get('caf-config-error').textContent || '';
    const costErr = (elements.get('cost-error') && elements.get('cost-error').textContent) || '';
    const priced = (elements.get('cost-priced') && elements.get('cost-priced').textContent) || '';
    if (priced !== '' && !/verification pending/i.test(cfgErr) && !/verification pending/i.test(costErr)) break;
    await new Promise((r) => setTimeout(r, 10));
  }
  assert.equal(elements.get('workload-plan-preview').classList.contains('hidden'), true);

  // Wave 2 PR #532 UI regressions: centralus regional-slice-only SKU succeeds on first import,
  // unbundled region fails closed, and GCC-Gov loads usgov slice + sets cloud=usgov.
  const makeUiPlan = (opts) => {
    const p = {
      schema: 'avd-workload-plan/v1',
      exportMode: 'public-redacted',
      exportable: true,
      pricingCatalogSha256: catalogPin.CATALOG_SHA256,
      pricedAtUtc: catalogPin.CATALOG_PRICED_AT_UTC,
      stalePriceSnapshot: false,
      pricingBasis: 'retail-list',
      customOverridesApplied: false,
      hasSuppressedSmallCohorts: false,
      cloudEnvironment: opts.cloudEnvironment,
      region: opts.region,
      inputConfidence: 'observed',
      tcoDisclosure: {
        includedForPreset: 'none',
        includedLicensingLayer: false,
        includedDualRunLayer: false,
        includedPhysicalPcBaseline: false,
        excludedMeters: [],
        unknownMeters: [],
        ceilingGateSeparate: true,
        survivingCohortsOnly: true,
        forStandingScope: 'landing-zone-estate',
      },
      cohorts: [{
        cohortId: 'ui123456',
        personaId: 'knowledge-worker',
        inputConfidence: 'observed',
        regionalCapacityStatus: 'available',
        eliminatedTargets: [],
        candidates: [{
          candidateId: `avd-pooled:${opts.sku}`,
          target: 'avd-pooled',
          status: 'priced',
          isParetoOptimal: true,
          opsOverheadTier: 'azure-iaas-managed',
          sizing: { valid: true, sku: opts.sku, vcpu: 4, memoryGiB: 16, hosts: 2, densityBasis: 'prior' },
          recurringMonthlyTco: 260.0,
          costBreakdown: {
            compute: 202.48,
            computeMeterName: opts.computeMeterName || 'ahbHourly',
            osDisk: 39.42,
            profileStorage: 18.1,
            profileStorageFloor: 18.1,
            backup: 0.0,
            licensingDelta: 0.0,
            externalUserAccess: 0.0,
            dualRunOneTime: 0.0,
            physicalPcBaseline: 0.0,
          },
        }],
        recommendation: {
          primaryCandidateId: `avd-pooled:${opts.sku}`,
          primaryStatus: 'priced',
          rationale: 'Lowest recurring TCO.',
          runnerUpCandidateIds: [],
          runnerUpSimplicityCallouts: [],
        },
        handoff: {
          type: 'deploy-config-seed',
          seedRef: `ui123456:avd-pooled:${opts.sku}`,
          target: 'avd-pooled',
          cloudEnvironment: opts.cloudEnvironment,
          region: opts.region,
          vmSku: opts.sku,
          hostCount: 2,
          deployer: 'FederalAVD',
        },
      }],
    };
    p.planFingerprint = deployCore.computePlanFingerprint(p);
    return Buffer.from(JSON.stringify(p), 'utf8');
  };

  const centralBytes = makeUiPlan({ cloudEnvironment: 'commercial', region: 'centralus', sku: 'Standard_D4as_v6' });
  await elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: { files: [{ name: 'centralus.json', size: centralBytes.length, arrayBuffer: async () => centralBytes.buffer.slice(centralBytes.byteOffset, centralBytes.byteOffset + centralBytes.byteLength) }], value: '' },
  });
  assert.equal(elements.get('workload-plan-error').textContent, '');
  assert.equal(elements.get('workload-plan-preview').classList.contains('hidden'), false);

  const westBytes = makeUiPlan({ cloudEnvironment: 'commercial', region: 'westus2', sku: 'Standard_D4ads_v5' });
  await elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: { files: [{ name: 'westus2.json', size: westBytes.length, arrayBuffer: async () => westBytes.buffer.slice(westBytes.byteOffset, westBytes.byteOffset + westBytes.byteLength) }], value: '' },
  });
  assert.match(elements.get('workload-plan-error').textContent, /commercial:westus2/);

  const gccGovBytes = makeUiPlan({ cloudEnvironment: 'gcc', region: 'usgovvirginia', sku: 'Standard_D4ads_v5' });
  await elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: { files: [{ name: 'gccgov.json', size: gccGovBytes.length, arrayBuffer: async () => gccGovBytes.buffer.slice(gccGovBytes.byteOffset, gccGovBytes.byteOffset + gccGovBytes.byteLength) }], value: '' },
  });
  assert.equal(elements.get('workload-plan-error').textContent, '');
  await elements.get('workload-plan-apply').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('cfg-cloud').value, 'usgov');

  // Async import race guard: slow plan A (or slow rejection) must NOT overwrite newer plan B.
  let resolveSlowA;
  const slowA = new Promise((res) => { resolveSlowA = res; });
  const slowBytesA = makeUiPlan({ cloudEnvironment: 'commercial', region: 'eastus2', sku: 'Standard_D4ads_v5' });
  const fastBytesB = makeUiPlan({ cloudEnvironment: 'commercial', region: 'centralus', sku: 'Standard_D4as_v6' });
  const pA = elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: { files: [{ name: 'slow-plan-A.json', size: slowBytesA.length, arrayBuffer: async () => { await slowA; return slowBytesA.buffer.slice(slowBytesA.byteOffset, slowBytesA.byteOffset + slowBytesA.byteLength); } }], value: '' },
  });
  const pB = elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: { files: [{ name: 'fast-plan-B.json', size: fastBytesB.length, arrayBuffer: async () => fastBytesB.buffer.slice(fastBytesB.byteOffset, fastBytesB.byteOffset + fastBytesB.byteLength) }], value: '' },
  });
  await pB;
  assert.match(elements.get('workload-plan-file-name').textContent, /fast-plan-B\.json/);
  resolveSlowA();
  await pA;
  assert.match(elements.get('workload-plan-file-name').textContent, /fast-plan-B\.json/);
  assert.equal(elements.get('workload-plan-error').textContent, '');

  // Wizard location change triggers bundled regional slice verification (e.g. usgovarizona -> usgov slice).
  elements.get('cfg-cloud').value = 'usgov';
  await elements.get('cfg-cloud').dispatchEvent({ type: 'change', target: { value: 'usgov' } });
  elements.get('cfg-location').value = 'usgovarizona';
  await elements.get('cfg-location').dispatchEvent({ type: 'change', target: { value: 'usgovarizona' } });
  await new Promise((r) => setTimeout(r, 40));
  assert.equal(elements.get('cfg-location').value, 'usgovarizona');

  // Wave 2A BYO-Deployer UI flow: non-Azure hostPlacement locks deploy-config export, renders static learnLinks, and scrubs on pagehide
  elements.get('cfg-host-placement').value = 'azure-local';
  await elements.get('cfg-host-placement').dispatchEvent({ type: 'change', target: elements.get('cfg-host-placement') });
  assert.equal(elements.get('byo-handoff-panel').classList.contains('hidden'), false);
  assert.equal(elements.get('dl-cli-config').disabled, true);
  assert.equal(elements.get('byo-billing-list').children.length, 5);
  assert.equal(elements.get('byo-teardown-list').children.length, 10);
  const linkChildren = elements.get('byo-learn-links').children;
  assert.ok(linkChildren.length >= 1);
  for (const li of linkChildren) {
    const a = li.children[0];
    assert.equal(a.tagName, 'A');
    assert.equal(a.getAttribute('rel'), 'noopener noreferrer');
    assert.ok(a.getAttribute('href').startsWith('https://learn.microsoft.com/'));
  }
  await elements.get('dl-byo-handoff').dispatchEvent({ type: 'click' });
  const byoExported = JSON.parse(lastDownloaded);
  assert.equal(byoExported.schema, 'byo-deployer-handoff/v1');
  assert.equal(byoExported.deployerContract, 'none');
  assert.equal(byoExported.hostPlacement, 'azure-local');
  for (const fn of (winListeners.get('pagehide') || [])) fn({ type: 'pagehide' });
  assert.equal(elements.get('cfg-host-placement').value, 'azure');
  assert.equal(elements.get('byo-handoff-panel').classList.contains('hidden'), true);

  // Option 2 PR #1: deploy-page.js enables CustomerManaged on automated, preserves selection until path switches to poc, and disables PlatformManaged on automated
  elements.get('cfg-host-placement').value = 'azure';
  await elements.get('cfg-host-placement').dispatchEvent({ type: 'change', target: elements.get('cfg-host-placement') });
  radioMap['input[name="deploy-path"][value="automated"]'].checked = true;
  radioMap['input[name="deploy-path"][value="standard"]'].checked = false;
  await radioMap['input[name="deploy-path"][value="automated"]'].dispatchEvent({ type: 'change', target: radioMap['input[name="deploy-path"][value="automated"]'] });
  assert.equal(elements.get('cfg-disk-keys').value, 'CustomerManagedHSM');
  assert.equal(diskOptions['option[value="PlatformManaged"]'].disabled, true);
  assert.equal(diskOptions['option[value="CustomerManaged"]'].disabled, false);
  assert.equal(elements.get('hsm-warning').classList.contains('hidden'), false);

  elements.get('cfg-disk-keys').value = 'CustomerManaged';
  await elements.get('cfg-disk-keys').dispatchEvent({ type: 'change', target: elements.get('cfg-disk-keys') });
  assert.equal(elements.get('cfg-disk-keys').value, 'CustomerManaged');
  assert.equal(elements.get('hsm-warning').classList.contains('hidden'), true);

  radioMap['input[name="deploy-path"][value="poc"]'].checked = true;
  radioMap['input[name="deploy-path"][value="automated"]'].checked = false;
  await radioMap['input[name="deploy-path"][value="poc"]'].dispatchEvent({ type: 'change', target: radioMap['input[name="deploy-path"][value="poc"]'] });
  assert.equal(elements.get('cfg-disk-keys').value, 'PlatformManaged');
  assert.equal(diskOptions['option[value="CustomerManaged"]'].disabled, true);
});

test('deploy-page.js PR #532 round 3 regressions: stale snapshot fails closed in UI and unbundled region never borrows cross-region VM rates', async () => {
  const createUiHarness = async (fixedIsoNow) => {
    const html = read('site/deploy/index.html');
    const elements = new Map();
    const docListeners = new Map();
    const winListeners = new Map();
    let lastDownloaded = '';

    const makeMockEl = (tag, id = '') => {
      const classes = new Set();
      const attrs = new Map();
      const listeners = new Map();
      const children = [];
      const el = {
        tagName: tag.toUpperCase(),
        id,
        type: '',
        value: '',
        checked: false,
        disabled: false,
        textContent: '',
        dataset: {},
        options: [],
        children,
        validity: { valid: true },
        set innerHTML(_v) { throw new Error('Forbidden innerHTML write'); },
        get firstChild() { return children[0] || null; },
        get nextElementSibling() { return null; },
        classList: {
          add: (...cs) => cs.forEach((c) => classes.add(c)),
          remove: (...cs) => cs.forEach((c) => classes.delete(c)),
          toggle: (c, force) => (force === undefined ? (classes.has(c) ? classes.delete(c) : classes.add(c)) : (force ? classes.add(c) : classes.delete(c))),
          contains: (c) => classes.has(c),
        },
        setAttribute: (k, v) => { attrs.set(k, String(v)); },
        getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
        removeAttribute: (k) => { attrs.delete(k); },
        hasAttribute: (k) => attrs.has(k),
        appendChild: (ch) => { children.push(ch); return ch; },
        removeChild: (ch) => {
          const idx = children.indexOf(ch);
          if (idx >= 0) children.splice(idx, 1);
          return ch;
        },
        addEventListener: (evt, fn) => {
          if (!listeners.has(evt)) listeners.set(evt, []);
          listeners.get(evt).push(fn);
        },
        dispatchEvent: async (eventObj) => {
          const ev = eventObj || {};
          if (!ev.target) ev.target = el;
          for (const fn of (listeners.get(ev.type) || [])) await fn(ev);
        },
        querySelector: (sel) => diskOptions[sel] || null,
        querySelectorAll: () => [],
        matches: () => false,
        click: () => {},
        remove: () => {},
        focus: () => {},
      };
      return el;
    };
    const diskOptions = {
      'option[value="PlatformManaged"]': makeMockEl('option'),
      'option[value="CustomerManaged"]': makeMockEl('option'),
      'option[value="CustomerManagedHSM"]': makeMockEl('option'),
    };

    for (const [, fullTag, tagName, attrs] of html.matchAll(/(<([a-z0-9-]+)\b([^>]*\bid="([^"]+)"[^>]*)>)/gi)) {
      const idMatch = attrs.match(/\bid="([^"]+)"/i);
      const id = idMatch && idMatch[1];
      if (!id || elements.has(id)) continue;
      const el = makeMockEl(tagName, id);
      const typeMatch = attrs.match(/\btype="([^"]+)"/i);
      if (typeMatch) el.type = typeMatch[1];
      if (id === 'cfg-cloud') el.options = [{ value: 'commercial', disabled: false }, { value: 'usgov', disabled: false }];
      if (id === 'cfg-identity') {
        el.options = ['ActiveDirectoryDomainServices', 'EntraDomainServices', 'EntraKerberos-Hybrid', 'EntraKerberos-CloudOnly', 'EntraId']
          .map((value) => ({ value, disabled: false }));
      }
      elements.set(id, el);
    }
    const radioMap = {
      'input[name="deploy-path"][value="standard"]': Object.assign(makeMockEl('input'), { value: 'standard', checked: true }),
      'input[name="deploy-path"][value="poc"]': Object.assign(makeMockEl('input'), { value: 'poc', checked: false }),
      'input[name="deploy-path"][value="automated"]': Object.assign(makeMockEl('input'), { value: 'automated', checked: false }),
      'input[name="runin"][value="cloudshell-pwsh"]': Object.assign(makeMockEl('input'), { value: 'cloudshell-pwsh' }),
    };
    const RealDate = Date;
    const FixedMs = RealDate.parse(fixedIsoNow);
    class FakeDate extends RealDate {
      constructor(...args) {
        if (args.length === 0) super(FixedMs);
        else super(...args);
      }
      static now() { return FixedMs; }
    }
    const mockBlob = class MockBlob {
      constructor(parts) { this.textContent = parts.map(String).join(''); }
    };
    const ctxObj = {
      console,
      setTimeout,
      clearTimeout,
      requestAnimationFrame: (fn) => fn(),
      Date: FakeDate,
      Uint8Array,
      ArrayBuffer,
      DataView,
      TextEncoder,
      TextDecoder,
      crypto: webcrypto,
      Blob: mockBlob,
      URL: {
        createObjectURL: (blob) => { lastDownloaded = blob.textContent; return 'blob:mock'; },
        revokeObjectURL: () => {},
      },
      localStorage: { getItem: () => null, setItem: () => {} },
      HTMLButtonElement: function HTMLButtonElement() {},
      HTMLDialogElement: function HTMLDialogElement() {},
      CSS: { supports: () => true },
      document: {
        getElementById: (id) => elements.get(id) || null,
        createElement: (tag) => makeMockEl(tag),
        querySelector: (sel) => radioMap[sel] || null,
        querySelectorAll: (sel) => (sel === 'input[name="deploy-path"]'
          ? [
              radioMap['input[name="deploy-path"][value="standard"]'],
              radioMap['input[name="deploy-path"][value="poc"]'],
              radioMap['input[name="deploy-path"][value="automated"]'],
            ]
          : []),
        addEventListener: (evt, fn) => {
          if (!docListeners.has(evt)) docListeners.set(evt, []);
          docListeners.get(evt).push(fn);
        },
        body: { appendChild: () => {} },
      },
    };
    ctxObj.window = ctxObj;
    ctxObj.self = ctxObj;
    ctxObj.location = { protocol: 'http:', hostname: 'localhost' };
    ctxObj.scrollTo = () => {};
    ctxObj.addEventListener = (evt, fn) => {
      if (!winListeners.has(evt)) winListeners.set(evt, []);
      winListeners.get(evt).push(fn);
    };
    const context = vm.createContext(ctxObj);
    const catalogSliceRels = readdirSync(join(root, 'site/deploy/catalog-slices'))
      .filter((f) => f.endsWith('.js'))
      .sort()
      .map((f) => `site/deploy/catalog-slices/${f}`);
    for (const rel of [
      'site/assets/engine/core.js',
      'site/assets/engine/blocks.js',
      'site/assets/engine/runin.js',
      'site/assets/engine/statelines.js',
      'site/assets/engine/redact.js',
      'site/deploy/catalog-pin.js',
      ...catalogSliceRels,
      'site/deploy/deploy-data.js',
      'site/deploy/deploy-core.js',
      'site/deploy/deploy-page.js',
    ]) {
      vm.runInContext(read(rel), context, { filename: rel });
    }
    for (let i = 0; i < 200; i++) {
      const cfgErr = elements.get('caf-config-error').textContent || '';
      const costErr = (elements.get('cost-error') && elements.get('cost-error').textContent) || '';
      const priced = (elements.get('cost-priced') && elements.get('cost-priced').textContent) || '';
      if (priced !== '' && !/verification pending/i.test(cfgErr) && !/verification pending/i.test(costErr)) break;
      await new Promise((r) => setTimeout(r, 10));
    }
    return { elements, getLastDownloaded: () => lastDownloaded };
  };

  // 1. Stale snapshot (> 30d old): UI shows 'unknown (stale)' totals, zero 'priced' line pills, and Blocked gate.
  const staleHarness = await createUiHarness('2027-02-15T00:00:00Z');
  assert.equal(staleHarness.elements.get('cost-priced').textContent, 'unknown (stale)');
  assert.equal(staleHarness.elements.get('cost-overrun').textContent, 'unknown (stale)');
  assert.equal(staleHarness.elements.get('cost-total').textContent, 'unknown (stale)');
  assert.match(staleHarness.elements.get('spend-gate-status').textContent, /^Blocked:.*> 30d/);
  const collectTexts = (node) => {
    const out = [node.textContent || ''];
    for (const ch of (node.children || [])) out.push(...collectTexts(ch));
    return out;
  };
  const allStaleTexts = collectTexts(staleHarness.elements.get('cost-rows'));
  assert.equal(allStaleTexts.includes('priced'), false, 'stale cost table must not render priced pill');
  assert.equal(allStaleTexts.includes('unknown'), true, 'stale cost table must render unknown pills');

  // 2. Unbundled region (westus2): cost comparison must NOT borrow eastus2 VM rates.
  const freshHarness = await createUiHarness('2026-12-28T12:00:00Z');
  freshHarness.elements.get('cfg-cloud').value = 'commercial';
  freshHarness.elements.get('cfg-location').value = 'westus2';
  await freshHarness.elements.get('cfg-location').dispatchEvent({ type: 'input', target: { value: 'westus2' } });
  await freshHarness.elements.get('cfg-location').dispatchEvent({ type: 'change', target: { value: 'westus2' } });
  await new Promise((r) => setTimeout(r, 20));
  await freshHarness.elements.get('dl-cost-comparison').dispatchEvent({ type: 'click' });
  const cmpRaw = freshHarness.getLastDownloaded();
  assert.ok(cmpRaw.length > 0, 'expected cost-comparison.json download');
  const cmp = JSON.parse(cmpRaw);
  assert.equal(cmp.models.find((m) => m.id === 'payg').hourlyPerHostUsd, 'unavailable');
  const westRows = freshHarness.elements.get('cost-rows').children;
  const vmRow = westRows.find((tr) => tr.children[0] && tr.children[0].textContent === 'vm:Standard_D4ads_v5');
  assert.ok(vmRow, 'expected vm:Standard_D4ads_v5 row');
  assert.equal(vmRow.children[3].textContent, 'unknown');

  // 3. Stale workload-plan import masks Step 2 ceiling as 'unknown (stale)' (never '$...').
  const makeUiPlanFixture = (buildCohorts) => {
    const core = require(join(root, 'site/deploy/deploy-core.js'));
    const pin = require(join(root, 'site/deploy/catalog-pin.js'));
    const parsedEast = JSON.parse(require(join(root, 'site/deploy/catalog-slices/commercial-eastus2.js')));
    const makeCohort = (cohortId, sku, hosts) => {
      const vmSpec = parsedEast.regionData.vms[sku];
      const rate = vmSpec.ahbHourly.value;
      const monthly = core.roundUsd(rate * hosts * 202);
      const tco = core.roundUsd(monthly + 39.42 + 18.1);
      return {
        cohortId,
        personaId: 'knowledge-worker',
        inputConfidence: 'observed',
        regionalCapacityStatus: 'available',
        eliminatedTargets: [],
        candidates: [{
          candidateId: `avd-pooled:${sku}`,
          target: 'avd-pooled',
          status: 'priced',
          isParetoOptimal: true,
          opsOverheadTier: 'azure-iaas-managed',
          sizing: { valid: true, sku, vcpu: vmSpec.vcpu, memoryGiB: vmSpec.memoryGiB, hosts, densityBasis: 'prior' },
          osDisk: { diskType: 'managed', sku: 'P10_LRS', osImageGiB: 128, persistent24x7Billing: true },
          autoscaleSchedule: {
            totalHostHours: hosts * 730,
            activeHostHours: hosts * 202,
            deallocatedHostHours: hosts * 528,
            autoscaleDutyCyclePct: 27.67,
            activeHoursPerUserMonth: 180,
            offHoursMonth: 202,
            businessDays: 22,
            scheduleSource: 'default',
            minActiveHosts: 1,
            minActiveHostsOffhours: 0,
          },
          costModels: {
            computeMeterName: 'ahbHourly',
            ahubEligibleAttested: true,
            autoscaleDutyCyclePct: 27.67,
            models: {
              payg: {
                status: 'priced',
                effectiveHourlyUsd: core.roundUnitHour(rate),
                commitmentHourlyUsd: core.roundUnitHour(rate),
                monthlyUsd: monthly,
                annualUsd: core.roundUsd(monthly * 12),
                breakEvenUtilizationPct: 100.0,
                riTrapDetected: false,
              },
              sp1y: { status: 'unavailable' },
              sp3y: { status: 'unavailable' },
              ri1y: { status: 'unavailable' },
              ri3y: { status: 'unavailable' },
            },
          },
          recurringMonthlyTco: tco,
          costBreakdown: { compute: monthly, computeMeterName: 'ahbHourly', osDisk: 39.42, profileStorage: 18.1, profileStorageFloor: 18.1, backup: 0, licensingDelta: 0, externalUserAccess: 0, dualRunOneTime: 0, physicalPcBaseline: 0 },
        }],
        recommendation: { primaryCandidateId: `avd-pooled:${sku}`, primaryStatus: 'priced', rationale: 'Lowest recurring TCO across evaluated feasible targets.', runnerUpCandidateIds: [], runnerUpSimplicityCallouts: [] },
        handoff: {
          type: 'deploy-config-seed',
          seedRef: `${cohortId}:avd-pooled:${sku}`,
          target: 'avd-pooled',
          cloudEnvironment: 'commercial',
          region: 'eastus2',
          vmSku: sku,
          hostCount: hosts,
          maxSessionLimit: 12,
          osDiskType: 'managed',
          osDiskSku: 'P10_LRS',
          deployer: 'FederalAVD',
        },
      };
    };
    const cohorts = buildCohorts(makeCohort);
    const total = core.roundUsd(cohorts.reduce((s, c) => s + c.candidates[0].recurringMonthlyTco, 0));
    const plan = {
      schema: 'avd-workload-plan/v1',
      exportMode: 'public-redacted',
      exportable: true,
      pricingCatalogSha256: pin.CATALOG_SHA256,
      pricedAtUtc: pin.CATALOG_PRICED_AT_UTC,
      stalePriceSnapshot: false,
      pricingBasis: 'retail-list',
      customOverridesApplied: false,
      hasSuppressedSmallCohorts: false,
      cloudEnvironment: 'commercial',
      region: 'eastus2',
      inputConfidence: 'observed',
      designPhilosophy: {
        forStandingPreset: 'none',
        ahubEligibleAttested: true,
        isReusedWorkspace: false,
        defaultRouting: 'nat',
      },
      tcoDisclosure: {
        includedForPreset: 'none',
        includedLicensingLayer: false,
        includedDualRunLayer: false,
        includedPhysicalPcBaseline: false,
        excludedMeters: [],
        unknownMeters: [],
        ceilingGateSeparate: true,
        survivingCohortsOnly: true,
        forStandingScope: 'landing-zone-estate',
      },
      cohorts,
      estateSummary: {
        pricedCompleteTotalUsd: total,
        partialSubtotalUsd: total,
        unpricedCohortCount: 0,
        forStandingLandingZoneMonthlyUsd: 0,
        hasQuoteRequiredTargets: false,
        hasUnknownMeters: false,
        dualRunPeakMonthUsd: 0,
        writtenCostEstimateCeiling744Ref: 'step2',
      },
    };
    plan.planFingerprint = core.computePlanFingerprint(plan);
    return plan;
  };

  const singleStalePlan = makeUiPlanFixture((mk) => [mk('ab12cd34', 'Standard_D4ads_v5', 2)]);
  await staleHarness.elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: {
      files: [{ name: 'stale.json', size: 100, text: async () => JSON.stringify(singleStalePlan) }],
      value: 'stale.json',
    },
  });
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(staleHarness.elements.get('workload-plan-error').textContent, '', 'stale plan should import cleanly');
  const staleKvTexts = collectTexts(staleHarness.elements.get('workload-plan-kv'));
  assert.ok(staleKvTexts.includes('unknown (stale)'), `expected unknown (stale) in ${JSON.stringify(staleKvTexts)}`);
  assert.equal(staleKvTexts.some((t) => /^\$\d/.test(t)), false, `stale preview must not show dollar ceiling: ${JSON.stringify(staleKvTexts)}`);

  // 4. Multi-seed workload-plan import requires explicit cohort selection before Apply.
  const multiPlan = makeUiPlanFixture((mk) => [
    mk('aa11bb22', 'Standard_D4ads_v5', 2),
    mk('cc33dd44', 'Standard_D2ads_v5', 3),
  ]);
  await freshHarness.elements.get('workload-plan-file').dispatchEvent({
    type: 'change',
    target: {
      files: [{ name: 'multi.json', size: 200, text: async () => JSON.stringify(multiPlan) }],
      value: 'multi.json',
    },
  });
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(freshHarness.elements.get('workload-plan-error').textContent, '', 'multi-seed plan should import cleanly');
  const seedWrap = freshHarness.elements.get('workload-plan-seed-wrap');
  const seedSel = freshHarness.elements.get('workload-plan-seed-select');
  const applyBtn = freshHarness.elements.get('workload-plan-apply');
  assert.equal(seedWrap.classList.contains('hidden'), false, 'multi-seed selector should be visible');
  assert.equal(applyBtn.disabled, true, 'Apply must be disabled until a seed cohort is chosen');
  const badgeTexts = collectTexts(freshHarness.elements.get('workload-plan-badges'));
  assert.ok(badgeTexts.some((t) => /Multiple IaaS seeds \(2 cohorts\)/.test(t)));

  // Clicking Apply with no selection must not mutate cfg-vmsize / cfg-hostcount.
  freshHarness.elements.get('cfg-vmsize').value = 'Standard_D4ads_v5';
  freshHarness.elements.get('cfg-hostcount').value = '2';
  await applyBtn.dispatchEvent({ type: 'click' });
  assert.match(freshHarness.elements.get('workload-plan-export-status').textContent, /Select a single IaaS seed cohort/);
  assert.equal(freshHarness.elements.get('cfg-hostcount').value, '2');

  // Selecting the 2nd cohort enables Apply and applies Standard_D2ads_v5 x 3.
  seedSel.value = '1';
  await seedSel.dispatchEvent({ type: 'change', target: { value: '1' } });
  assert.equal(applyBtn.disabled, false);
  await applyBtn.dispatchEvent({ type: 'click' });
  assert.equal(freshHarness.elements.get('cfg-vmsize').value, 'Standard_D2ads_v5');
  assert.equal(freshHarness.elements.get('cfg-hostcount').value, '3');
  assert.match(freshHarness.elements.get('workload-plan-export-status').textContent, /2 of 2 IaaS cohorts/);
});

test('dedicated site/deploy/ HTML, URI, and JS XSS sink scan covers all site/deploy files (ADR 0069)', () => {
  const deployDir = join(root, 'site', 'deploy');
  const sliceDir = join(deployDir, 'catalog-slices');
  const files = [
    ...readdirSync(deployDir).filter((f) => f.endsWith('.html') || f.endsWith('.js')),
    ...readdirSync(sliceDir).filter((f) => f.endsWith('.js')).map((f) => `catalog-slices/${f}`),
  ];
  assert.ok(files.includes('index.html'));
  assert.ok(files.includes('catalog-pin.js'));
  assert.ok(files.includes('catalog-slices/retail-prices.js'));
  assert.ok(files.includes('catalog-slices/catalog-meta.js'));
  assert.ok(files.includes('deploy-core.js'));
  assert.ok(files.includes('deploy-page.js'));
  const bannedJsSinks = [
    /\.innerHTML\b/,
    /\.outerHTML\b/,
    /\.insertAdjacentHTML\b/,
    /document\.write\b/,
    /\beval\s*\(/,
    /\bnew\s+Function\b/,
    /javascript:/i,
    /data:text\/html/i,
  ];
  for (const f of files) {
    const raw = read(`site/deploy/${f}`);
    if (f.endsWith('.html')) {
      assert.doesNotMatch(raw, /<style\b/i, `${f}: inline <style>`);
      assert.doesNotMatch(raw, /\sstyle\s*=/i, `${f}: inline style=`);
      assert.doesNotMatch(raw, /\son[a-z]+\s*=/i, `${f}: inline event handler`);
      assert.doesNotMatch(raw, /javascript:|data:text\/html/i, `${f}: unsafe URI scheme`);
      for (const [tag] of raw.matchAll(/<a\b[^>]*target="_blank"[^>]*>/gi)) {
        assert.match(tag, /\brel="[^"]*\bnoopener\b[^"]*\bnoreferrer\b[^"]*"/i, `${f}: missing noopener noreferrer on ${tag}`);
      }
    } else {
      const code = stripJsComments(raw);
      for (const re of bannedJsSinks) {
        assert.equal(re.test(code), false, `${f}: matched banned XSS/URI sink ${re}`);
      }
    }
  }
});

test('PR 3: MissionLZ mode switch, 4-step wizard, IL5/IDPS gates, paste-back, isLab handoff refusal, hub bindings, and pagehide wipe', async () => {
  const html = read('site/deploy/index.html');
  assert.match(html, /role="tablist" aria-label="Deployment layer"/);
  assert.match(html, /role="tab"[^>]*id="mode-tab-mlz"/);
  assert.match(html, /role="tab"[^>]*id="mode-tab-avd"/);
  assert.match(html, /20-minute Azure Cloud Shell timeout advisory/i);
  assert.match(html, /<script src="missionlz-data\.js"><\/script>/);

  const elements = new Map();
  const makeMockEl = (tag, id = '') => {
    const classes = new Set();
    const attrs = new Map();
    const listeners = new Map();
    const children = [];
    const el = {
      tagName: tag.toUpperCase(),
      id,
      type: '',
      value: '',
      checked: false,
      disabled: false,
      textContent: '',
      dataset: {},
      options: [],
      children,
      validity: { valid: true },
      get firstChild() { return children[0] || null; },
      get nextElementSibling() { return null; },
      classList: {
        add: (...cs) => cs.forEach((c) => classes.add(c)),
        remove: (...cs) => cs.forEach((c) => classes.delete(c)),
        toggle: (c, force) => (force === undefined ? (classes.has(c) ? classes.delete(c) : classes.add(c)) : (force ? classes.add(c) : classes.delete(c))),
        contains: (c) => classes.has(c),
      },
      setAttribute: (k, v) => { attrs.set(k, String(v)); },
      getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
      removeAttribute: (k) => { attrs.delete(k); },
      hasAttribute: (k) => attrs.has(k),
      appendChild: (ch) => { children.push(ch); return ch; },
      removeChild: (ch) => {
        const idx = children.indexOf(ch);
        if (idx >= 0) children.splice(idx, 1);
        return ch;
      },
      addEventListener: (evt, fn) => {
        if (!listeners.has(evt)) listeners.set(evt, []);
        listeners.get(evt).push(fn);
      },
      dispatchEvent: async (ev) => {
        const eventObj = ev || {};
        if (!eventObj.target) eventObj.target = el;
        for (const fn of (listeners.get(eventObj.type) || [])) await fn(eventObj);
      },
      querySelector: (sel) => optionMap[`${id}:${sel}`] || null,
      querySelectorAll: () => [],
      matches: () => false,
      click: () => {},
      remove: () => {},
      focus: () => {},
    };
    return el;
  };
  const optionMap = {
    'mlz-env:option[value="prod"]': makeMockEl('option'),
    'mlz-policy:option[value="IL5"]': makeMockEl('option'),
    'cfg-disk-keys:option[value="PlatformManaged"]': makeMockEl('option'),
    'cfg-disk-keys:option[value="CustomerManaged"]': makeMockEl('option'),
  };
  for (const [, , tagName, attrs] of html.matchAll(/(<([a-z0-9-]+)\b([^>]*\bid="([^"]+)"[^>]*)>)/gi)) {
    const id = (attrs.match(/\bid="([^"]+)"/i) || [])[1];
    if (!id || elements.has(id)) continue;
    const el = makeMockEl(tagName, id);
    const typeMatch = attrs.match(/\btype="([^"]+)"/i);
    if (typeMatch) el.type = typeMatch[1];
    if (id === 'cfg-cloud') el.options = [{ value: 'commercial', disabled: false }, { value: 'usgov', disabled: false }];
    if (id === 'cfg-identity') {
      el.options = ['ActiveDirectoryDomainServices', 'EntraDomainServices', 'EntraKerberos-Hybrid', 'EntraKerberos-CloudOnly', 'EntraId']
        .map((value) => ({ value, disabled: false }));
    }
    if (id === 'mlz-identifier') el.value = 'mlz01';
    if (id === 'mlz-location') el.value = 'eastus2';
    if (id === 'mlz-is-lab') el.checked = true;
    elements.set(id, el);
  }
  const winListeners = new Map();
  let revokedUrls = 0;
  let lastBlobText = '';
  const ctxObj = {
    console,
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
    Blob: class { constructor(parts) { this.textContent = parts.join(''); } },
    URL: {
      createObjectURL: (b) => { lastBlobText = b.textContent; return 'blob:mock-1'; },
      revokeObjectURL: () => { revokedUrls += 1; },
    },
    localStorage: { getItem: () => null, setItem: () => {} },
    HTMLButtonElement: function HTMLButtonElement() {},
    HTMLDialogElement: function HTMLDialogElement() {},
    CSS: { supports: () => true },
    document: {
      getElementById: (id) => elements.get(id) || null,
      createElement: (tag) => makeMockEl(tag),
      querySelector: () => null,
      querySelectorAll: () => [],
      addEventListener: () => {},
      body: { appendChild: () => {} },
    },
  };
  ctxObj.window = ctxObj;
  ctxObj.self = ctxObj;
  ctxObj.location = { protocol: 'http:', hostname: 'localhost' };
  ctxObj.scrollTo = () => {};
  ctxObj.addEventListener = (evt, fn) => {
    if (!winListeners.has(evt)) winListeners.set(evt, []);
    winListeners.get(evt).push(fn);
  };
  const context = vm.createContext(ctxObj);
  for (const rel of [
    'site/assets/engine/core.js',
    'site/assets/engine/blocks.js',
    'site/assets/engine/runin.js',
    'site/assets/engine/statelines.js',
    'site/assets/engine/redact.js',
    'site/deploy/deploy-data.js',
    'site/deploy/missionlz-data.js',
    'site/deploy/deploy-core.js',
    'site/deploy/deploy-page.js',
  ]) {
    vm.runInContext(read(rel), context, { filename: rel });
  }

  const HUB_SUB = '33333333-3333-3333-3333-333333333333';
  const TEN = '22222222-2222-2222-2222-222222222222';
  const hubVnet = `/subscriptions/${HUB_SUB}/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub`;

  // Switch to Platform LZ mode
  await elements.get('mode-tab-mlz').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('mode-tab-mlz').getAttribute('aria-selected'), 'true');
  assert.equal(elements.get('mlz-workspace').classList.contains('hidden'), false);
  assert.equal(elements.get('main').classList.contains('hidden'), true);

  // IL5 disabled on commercial; IDPS disabled on Standard
  assert.equal(optionMap['mlz-policy:option[value="IL5"]'].disabled, true);
  assert.equal(elements.get('mlz-idps').disabled, true);
  assert.equal(optionMap['mlz-env:option[value="prod"]'].disabled, true);

  // Switch cloud to usgov -> IL5 enabled, location shifts to usgovvirginia
  elements.get('mlz-cloud').value = 'usgov';
  await elements.get('mlz-cloud').dispatchEvent({ type: 'change', target: elements.get('mlz-cloud') });
  assert.equal(optionMap['mlz-policy:option[value="IL5"]'].disabled, false);
  assert.equal(elements.get('mlz-location').value, 'usgovvirginia');

  // Fill tenant + hub sub, paste secret (rejected), then valid output (accepted)
  elements.get('mlz-tenant').value = TEN;
  await elements.get('mlz-tenant').dispatchEvent({ type: 'input', target: elements.get('mlz-tenant') });
  elements.get('mlz-hub-sub').value = HUB_SUB;
  await elements.get('mlz-hub-sub').dispatchEvent({ type: 'input', target: elements.get('mlz-hub-sub') });

  elements.get('mlz-paste-output').value = '{"sharedKey":"secret123"}';
  await elements.get('mlz-parse-paste').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('mlz-paste-output').value, '');
  assert.match(elements.get('mlz-paste-status').textContent, /secret/i);

  // Copilot #5: goToMlzStep(3)/(4) blocked until informed consent is checked
  await elements.get('mlz-step-btn-3').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('mlz-step-3').classList.contains('hidden'), true);
  assert.match(elements.get('mlz-cost-missing-error').textContent, /informed-consent/i);
  elements.get('mlz-consent').checked = true;
  await elements.get('mlz-consent').dispatchEvent({ type: 'change', target: elements.get('mlz-consent') });
  await elements.get('mlz-step-btn-3').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('mlz-step-3').classList.contains('hidden'), false);

  const mlzDataLoaded = require(join(root, 'site/deploy/missionlz-data.js'));
  const govZones = {};
  for (const [zk, zName] of Object.entries(mlzDataLoaded.contract.privateDnsZoneNameTemplates.usgov)) {
    govZones[zk] = `/subscriptions/${HUB_SUB}/resourceGroups/rg-hub/providers/Microsoft.Network/privateDnsZones/${zName}`;
  }
  elements.get('mlz-paste-output').value = JSON.stringify({
    hubVnetResourceId: hubVnet,
    nvaIpAddress: '10.0.128.4',
    privateDnsZoneResourceIds: govZones,
  });
  await elements.get('mlz-parse-paste').dispatchEvent({ type: 'click' });
  assert.match(elements.get('mlz-paste-status').textContent, /Parsed/);

  // 1-click handoff with isLab: true MUST refuse silent override until confirmed
  await elements.get('mlz-load-into-avd').dispatchEvent({ type: 'click' });
  assert.match(elements.get('mlz-handoff-status').textContent, /Refused silent org-default override/);
  assert.match(elements.get('mlz-handoff-status').textContent, new RegExp(HUB_SUB));
  assert.equal(elements.get('mode-tab-mlz').getAttribute('aria-selected'), 'true');

  // Confirm lab handoff -> switches to AVD Workload Step 0 with target sub, approved subs, isLab, hub/nva/DNS pre-wired (Copilot #2)
  const AVD_TARGET_SUB = '44444444-4444-4444-4444-444444444444';
  elements.get('mlz-avd-target-sub').value = AVD_TARGET_SUB;
  await elements.get('mlz-avd-target-sub').dispatchEvent({ type: 'input', target: elements.get('mlz-avd-target-sub') });
  elements.get('mlz-confirm-lab-handoff').checked = true;
  await elements.get('mlz-confirm-lab-handoff').dispatchEvent({ type: 'change', target: elements.get('mlz-confirm-lab-handoff') });
  await elements.get('mlz-load-into-avd').dispatchEvent({ type: 'click' });
  assert.equal(elements.get('mode-tab-avd').getAttribute('aria-selected'), 'true');
  assert.equal(elements.get('cfg-sub').value, AVD_TARGET_SUB);
  assert.match(elements.get('cfg-approved-subs').value, new RegExp(AVD_TARGET_SUB));
  assert.equal(elements.get('cfg-hub-vnet-id').value, hubVnet);
  assert.equal(elements.get('cfg-nva-ip').value, '10.0.128.4');
  assert.equal(elements.get('cfg-custom-dns-servers').value, '10.0.128.4');
  assert.equal(elements.get('cfg-routing').value, 'nva');

  // Trigger a download so a blob URL is tracked, then verify pagehide revokes & wipes everything
  await elements.get('mlz-dl-config').dispatchEvent({ type: 'click' });
  assert.match(lastBlobText, /"schema": "missionlz-config\/v1"/);
  for (const fn of (winListeners.get('pagehide') || [])) fn({ type: 'pagehide' });
  assert.ok(revokedUrls >= 1, 'pagehide must revoke active blob URLs');
  for (const id of [
    'cfg-hub-vnet-id', 'cfg-custom-dns-servers', 'mlz-tenant', 'mlz-hub-sub', 'mlz-avd-target-sub',
    'mlz-paste-output', 'mlz-cmd-preflight', 'mlz-cmd-deploy-local', 'mlz-cmd-pause', 'mlz-cmd-teardown-exec',
  ]) {
    const el = elements.get(id);
    assert.equal('value' in el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') ? el.value : el.textContent, '', `pagehide failed to wipe #${id}`);
  }
  assert.equal(elements.get('cfg-include-avd-bypass').checked, false);
  assert.equal(elements.get('mlz-confirm-lab-handoff').checked, false);
  assert.equal(elements.get('mode-tab-avd').getAttribute('aria-selected'), 'true');
});
