// Builds a self-contained multi-file static offline archive for site/deploy/ (ADR 0064).
// Keeps external JS/CSS/fonts so strict script-src 'self'; style-src 'self' remains valid offline.
// Explicitly excludes probe.js and theme.js (deploy-theme.js avoids dynamic <style> injection).
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/deploy/build-offline-archive.mjs --out <dir> [--zip <file.zip>]
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DEFAULT_APP_ORIGIN, parseHttpsOrigin } from '../site/origin.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const DEPLOY_SRC = join(root, 'site', 'deploy');
const ASSETS_SRC = join(root, 'site', 'assets');

const DEPLOY_FILES = [
  'deploy.css',
  'deploy-theme.js',
  'catalog-pin.js',
  'deploy-data.js',
  'missionlz-data.js',
  'deploy-core.js',
  'deploy-page.js',
  'deploy-contract.json',
  'deploy-contract.lock.json',
  'deploy-config.schema.json',
  'deploy-checkpoint.schema.json',
  'workload-plan.schema.json',
  'federalavd-schema-snapshot.json',
  'retail-prices.snapshot.json',
  'retail-prices.lock.json',
  'federalavd-handoff.schema.json',
  'federalavd-handoff.lock.json',
  'byo-deployer-handoff.schema.json',
  'caf-binding.schema.json',
  'caf-binding.lock.json',
  'federalavd-naming-snapshot.json',
  'missionlz-contract.json',
  'missionlz-contract.lock.json',
  'missionlz-config.schema.json',
  'missionlz-checkpoint.schema.json',
  'missionlz-schema-snapshot.json',
  'missionlz-retail-prices.snapshot.json',
  'missionlz-retail-prices.lock.json',
];

const ENGINE_FILES = [
  'core.js',
  'blocks.js',
  'runin.js',
  'statelines.js',
  'redact.js',
];

const DS_CSS_FILES = [
  'avd-ops.css',
  'avd-ops-portal.css',
  'avd-ops-shell.css',
];

const BRAND_FILES = [
  'mark.svg',
  'favicon.svg',
];

function crc32(buf) {
  let crc = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    crc ^= buf[i];
    for (let j = 0; j < 8; j++) {
      crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function walkFiles(dir, base = dir) {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    return statSync(full).isDirectory() ? walkFiles(full, base) : [relative(base, full).replace(/\\/g, '/')];
  }).sort();
}

// Pure Node stdlib uncompressed (method 0) ZIP writer.
function writeStoreZip(sourceDir, zipPath) {
  const relFiles = walkFiles(sourceDir);
  const localParts = [];
  const centralParts = [];
  let offset = 0;

  for (const rel of relFiles) {
    const nameBuf = Buffer.from(rel, 'utf8');
    const data = readFileSync(join(sourceDir, rel));
    const crc = crc32(data);

    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(0, 6);
    local.writeUInt16LE(0, 8); // STORE
    local.writeUInt16LE(0, 10);
    local.writeUInt16LE(0x0021, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(data.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    local.writeUInt16LE(0, 28);
    localParts.push(local, nameBuf, data);

    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE(20, 4);
    central.writeUInt16LE(20, 6);
    central.writeUInt16LE(0, 8);
    central.writeUInt16LE(0, 10); // STORE
    central.writeUInt16LE(0, 12);
    central.writeUInt16LE(0x0021, 14);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(data.length, 20);
    central.writeUInt32LE(data.length, 24);
    central.writeUInt16LE(nameBuf.length, 28);
    central.writeUInt16LE(0, 30);
    central.writeUInt16LE(0, 32);
    central.writeUInt16LE(0, 34);
    central.writeUInt16LE(0, 36);
    central.writeUInt32LE(0, 38);
    central.writeUInt32LE(offset, 42);
    centralParts.push(central, nameBuf);

    offset += local.length + nameBuf.length + data.length;
  }

  const centralBuf = Buffer.concat(centralParts);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(relFiles.length, 8);
  eocd.writeUInt16LE(relFiles.length, 10);
  eocd.writeUInt32LE(centralBuf.length, 12);
  eocd.writeUInt32LE(offset, 16);
  eocd.writeUInt16LE(0, 20);

  mkdirSync(dirname(zipPath), { recursive: true });
  writeFileSync(zipPath, Buffer.concat([...localParts, centralBuf, eocd]));
}

export function rewriteDeployAppOrigin(html, appOrigin = process.env.AVD_OPS_APP_ORIGIN) {
  const origin = parseHttpsOrigin(appOrigin, DEFAULT_APP_ORIGIN);
  if (origin === DEFAULT_APP_ORIGIN) return html;
  return html.replaceAll(`${DEFAULT_APP_ORIGIN}/linecheck/`, `${origin}/linecheck/`);
}

export function buildOfflineArchive(outDir, opts = {}) {
  rmSync(outDir, { recursive: true, force: true });
  mkdirSync(join(outDir, 'assets', 'engine'), { recursive: true });
  mkdirSync(join(outDir, 'assets', 'brand'), { recursive: true });
  mkdirSync(join(outDir, 'assets', 'fonts'), { recursive: true });

  // Rewrite ../assets/ to assets/ so the archive is fully self-contained, and remove self-referential zip links.
  const html = rewriteDeployAppOrigin(
    readFileSync(join(DEPLOY_SRC, 'index.html'), 'utf8'),
    opts.appOrigin ?? process.env.AVD_OPS_APP_ORIGIN
  )
    .replace(/\.\.\/assets\//g, 'assets/')
    .replace(
      /<a href="federalavd-deploy-offline\.zip" download="federalavd-deploy-offline\.zip">download the offline archive \(\.zip\)<\/a>/g,
      'run this local offline copy'
    )
    .replace(
      /<a class="btnlink secondary" href="federalavd-deploy-offline\.zip" download="federalavd-deploy-offline\.zip">Download offline archive \(\.zip\)<\/a>/g,
      '<span class="muted">You are viewing a local or offline copy.</span>'
    );
  if (/(?:href|src)="[^"]*(?:probe\.js|assets\/theme\.js)"/i.test(html)) {
    throw new Error('Offline archive HTML must not reference probe.js or site/assets/theme.js.');
  }
  writeFileSync(join(outDir, 'index.html'), html, 'utf8');

  mkdirSync(join(outDir, 'catalog-slices'), { recursive: true });
  for (const f of DEPLOY_FILES) {
    cpSync(join(DEPLOY_SRC, f), join(outDir, f));
  }
  const slicesSrc = join(DEPLOY_SRC, 'catalog-slices');
  if (existsSync(slicesSrc)) {
    for (const f of readdirSync(slicesSrc)) {
      if (f.endsWith('.js')) {
        cpSync(join(slicesSrc, f), join(outDir, 'catalog-slices', f));
      }
    }
  }
  for (const f of DS_CSS_FILES) {
    cpSync(join(ASSETS_SRC, f), join(outDir, 'assets', f));
  }
  for (const f of ENGINE_FILES) {
    cpSync(join(ASSETS_SRC, 'engine', f), join(outDir, 'assets', 'engine', f));
  }
  for (const f of BRAND_FILES) {
    cpSync(join(ASSETS_SRC, 'brand', f), join(outDir, 'assets', 'brand', f));
  }
  for (const f of readdirSync(join(ASSETS_SRC, 'fonts'))) {
    if (f.endsWith('.woff2') || f === 'LICENSE') {
      cpSync(join(ASSETS_SRC, 'fonts', f), join(outDir, 'assets', 'fonts', f));
    }
  }

  // Verify every relative href/src in archived index.html exists locally.
  for (const [, ref] of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
    if (/^(https?:|mailto:|#)/.test(ref)) continue;
    const clean = ref.split('#')[0].split('?')[0];
    if (!existsSync(join(outDir, clean))) {
      throw new Error(`Offline archive missing referenced asset: ${clean}`);
    }
  }

  if (opts.zipPath) {
    writeStoreZip(outDir, opts.zipPath);
  }
  return { outDir, fileCount: walkFiles(outDir).length, zipPath: opts.zipPath || null };
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  const args = process.argv.slice(2);
  const outIdx = args.indexOf('--out');
  const zipIdx = args.indexOf('--zip');
  if (outIdx === -1 || !args[outIdx + 1]) {
    console.error('Usage: node scripts/deploy/build-offline-archive.mjs --out <dir> [--zip <file.zip>]');
    process.exit(1);
  }
  const res = buildOfflineArchive(args[outIdx + 1], { zipPath: zipIdx !== -1 ? args[zipIdx + 1] : null });
  console.log(`Built offline archive (${res.fileCount} files) at ${res.outDir}${res.zipPath ? ` and ${res.zipPath}` : ''}`);
}
