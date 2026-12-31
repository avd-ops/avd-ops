// Builds site/llms.txt (rewriting repo-local docs/knowledge/ links to live avd-ops.dev Markdown URLs
// or GitHub links for unpublished files) and site/llms-full.txt (concatenated Markdown for all
// published docs pages plus site/index.md).
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/build-llms.mjs           # write site/llms.txt and site/llms-full.txt
//   node scripts/site/build-llms.mjs --check   # fail if out of date (CI)
import { existsSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { getSiteOrigins } from './origin.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const SITE = resolve(root, 'site');
const DOCS = resolve(SITE, 'docs');
const REPO_BLOB = 'https://github.com/avd-ops/avd-ops/blob/main/';

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

// Mirrors urlOf() in scripts/site/build-docs.mjs so published KB pages map to live .md companions.
function docMdRelForSource(kbRel) {
  if (kbRel === 'getting-started/README.md') return 'index.md';
  if (/^(concepts|roadmap)\/README\.md$/.test(kbRel)) return `${kbRel.split('/')[0]}.md`;
  return kbRel.replace(/README\.md$/, 'index.md');
}

function rewriteKbLink(href, siteOrigin) {
  const [pathPart, hash] = href.split('#');
  if (!pathPart.startsWith('docs/knowledge/')) return href;
  const kbRel = pathPart.slice('docs/knowledge/'.length);
  const candidateMd = docMdRelForSource(kbRel);
  if (kbRel.endsWith('.md') && existsSync(join(DOCS, candidateMd))) {
    return `${siteOrigin}/docs/${candidateMd}${hash ? `#${hash}` : ''}`;
  }
  return `${REPO_BLOB}${pathPart}${hash ? `#${hash}` : ''}`;
}

export function renderSiteLlmsTxt() {
  const { siteOrigin, appOrigin } = getSiteOrigins();
  const raw = readFileSync(resolve(root, 'llms.txt'), 'utf8');
  const lines = raw.split(/\r?\n/);
  const rewritten = lines.map((line) => line.replace(/\]\((docs\/knowledge\/[^)\s]+)\)/g, (_, href) => `](${rewriteKbLink(href, siteOrigin)})`));

  const discoveryBlock = [
    `Base URL: ${siteOrigin}/`,
    '',
    '## Agent discovery',
    '',
    `- [Homepage (Markdown)](${siteOrigin}/index.md): Overview, repositories by layer, and links to static Contoso demos`,
    `- [Full published documentation](${siteOrigin}/llms-full.txt): Concatenated Markdown for all published docs pages`,
    `- [Agent Skills discovery index](${siteOrigin}/.well-known/agent-skills/index.json): RFC v0.2.0 skill index with SHA-256 digests`,
    `- [ARD AI Catalog manifest](${siteOrigin}/.well-known/ai-catalog.json): Agentic Resource Discovery manifest for avd-ops.dev`,
    `- [XML sitemap](${siteOrigin}/sitemap.xml): Canonical URLs across avd-ops.dev`,
    `- [Public demo hub (avd-ops.app)](${appOrigin}/llms.txt): Static Contoso interactive browser portals`,
    '',
  ];

  // Insert Base URL and Agent discovery right after the tagline blockquote (first blank line after '> ').
  let insertAt = rewritten.findIndex((line) => line.startsWith('## '));
  if (insertAt === -1) insertAt = rewritten.length;
  rewritten.splice(insertAt, 0, ...discoveryBlock);
  return `${rewritten.join('\n').trimEnd()}\n`;
}

export function renderSiteLlmsFullTxt() {
  const { siteOrigin } = getSiteOrigins();
  const parts = [];
  const indexMdPath = join(SITE, 'index.md');
  if (existsSync(indexMdPath)) {
    parts.push(`<!-- source: ${siteOrigin}/index.md -->\n${readFileSync(indexMdPath, 'utf8').trim()}`);
  }
  const docMds = walk(DOCS)
    .filter((f) => f.endsWith('.md'))
    .map((f) => ({ full: f, rel: relative(DOCS, f).replace(/\\/g, '/') }))
    .sort((a, b) => a.rel.localeCompare(b.rel));
  for (const { full, rel } of docMds) {
    parts.push(`<!-- source: ${siteOrigin}/docs/${rel} -->\n${readFileSync(full, 'utf8').trim()}`);
  }
  return `# avd-ops: full published documentation\n\nBase URL: ${siteOrigin}/\n\n${parts.join('\n\n---\n\n')}\n`;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const outputs = new Map([
    ['llms.txt', renderSiteLlmsTxt()],
    ['llms-full.txt', renderSiteLlmsFullTxt()],
  ]);
  const check = process.argv.includes('--check');
  const stale = [];
  for (const [rel, content] of outputs) {
    const target = resolve(SITE, rel);
    if (!existsSync(target) || readFileSync(target, 'utf8') !== content) stale.push(rel);
  }
  if (check) {
    if (stale.length) {
      console.error(`site/${stale.join(', site/')} is out of date; run node scripts/site/build-llms.mjs`);
      process.exit(1);
    }
    console.log('site/llms.txt and site/llms-full.txt are up to date');
  } else {
    for (const [rel, content] of outputs) {
      writeFileSync(resolve(SITE, rel), content, 'utf8');
    }
    console.log('wrote site/llms.txt and site/llms-full.txt');
  }
}
