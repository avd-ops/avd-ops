// Syncs disclaimer.json into brand/profile.json, README.md, site/legal.html, and the standalone portal pages
// between their generated/shell disclaimer markers.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/sync-disclaimer.mjs           # update all targets
//   node scripts/site/sync-disclaimer.mjs --check   # fail if any target is out of date (CI)
import { existsSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';
import {
  DISCLAIMER,
  renderLegalSectionHtml,
  renderNoticeHtml,
  renderNoticePlainText,
  renderPortalFooterCore,
  renderReadmeFooterLine,
  renderReadmeWarning,
} from './disclaimer.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));

function replaceBetween(text, begin, end, body, label) {
  const eol = text.includes('\r\n') ? '\r\n' : '\n';
  const start = text.indexOf(begin);
  const stop = text.indexOf(end);
  if (start === -1 || stop === -1 || stop < start) {
    throw new Error(`${label}: missing ${begin} / ${end} markers`);
  }
  const normalized = body.replace(/\r?\n/g, eol);
  return `${text.slice(0, start)}${begin}${eol}${normalized}${eol}${text.slice(stop)}`;
}

function syncProfile(raw) {
  const eol = raw.includes('\r\n') ? '\r\n' : '\n';
  const trailingNewline = raw.endsWith('\n');
  const profile = JSON.parse(raw);
  profile.sourceOfTruth = {
    ...(profile.sourceOfTruth || {}),
    disclaimer: 'disclaimer.json',
  };
  const noticeEntry = (profile.required || []).find((r) => r.id === 'notice');
  if (!noticeEntry) {
    throw new Error('brand/profile.json: missing required entry with id "notice"');
  }
  noticeEntry.text = renderNoticePlainText();
  const formatted = JSON.stringify(profile, null, 1).replace(/\n/g, eol);
  return trailingNewline ? `${formatted}${eol}` : formatted;
}

function syncReadme(raw) {
  let out = replaceBetween(
    raw,
    '<!-- generated:disclaimer begin -->',
    '<!-- generated:disclaimer end -->',
    renderReadmeWarning(),
    'README.md',
  );
  out = replaceBetween(
    out,
    '<!-- generated:disclaimer-line begin -->',
    '<!-- generated:disclaimer-line end -->',
    renderReadmeFooterLine(),
    'README.md',
  );
  return out;
}

function syncLegal(raw) {
  return replaceBetween(
    raw,
    '<!-- shell:legal-disclaimer -->',
    '<!-- /shell:legal-disclaimer -->',
    `<p class="lede">${DISCLAIMER.summaryLong}</p>\n\n${renderLegalSectionHtml()}`,
    'site/legal.html',
  );
}

function syncDeploy(raw) {
  let out = replaceBetween(
    raw,
    '<!-- shell:notice -->',
    '<!-- /shell:notice -->',
    renderNoticeHtml('https://avd-ops.dev/', { id: 'disclaimer' }),
    'site/deploy/index.html',
  );
  out = replaceBetween(
    out,
    '<!-- shell:disclaimer-footer -->',
    '<!-- /shell:disclaimer-footer -->',
    `${renderPortalFooterCore()} Zero network egress (<code>connect-src 'none'</code>). <a href="https://github.com/avd-ops/avd-toolkit/tree/main/deploy">avd-toolkit deploy</a> &middot; <a href="https://avd-ops.dev/docs/decisions/0064-federalavd-paste-back-deploy-stepper.html">ADR 0064</a>.`,
    'site/deploy/index.html',
  );
  return out;
}

function syncLinecheck(raw) {
  let out = replaceBetween(
    raw,
    '<!-- shell:notice -->',
    '<!-- /shell:notice -->',
    renderNoticeHtml('https://avd-ops.dev/', { id: 'disclaimer', extraBullets: [DISCLAIMER.linecheckNote] }),
    'site/linecheck/index.html',
  );
  out = replaceBetween(
    out,
    '<!-- shell:disclaimer-footer -->',
    '<!-- /shell:disclaimer-footer -->',
    `${renderPortalFooterCore()} ${DISCLAIMER.contribute} <a href="https://github.com/avd-ops/avd-ops">avd-ops on GitHub</a>.`,
    'site/linecheck/index.html',
  );
  return out;
}

function syncLinecheckSteps(raw) {
  let out = replaceBetween(
    raw,
    '<!-- shell:notice -->',
    '<!-- /shell:notice -->',
    renderNoticeHtml('https://avd-ops.dev/', { id: 'disclaimer', extraBullets: [DISCLAIMER.linecheckNote] }),
    'site/linecheck/steps/index.html',
  );
  out = replaceBetween(
    out,
    '<!-- shell:disclaimer-footer -->',
    '<!-- /shell:disclaimer-footer -->',
    `${renderPortalFooterCore()} Screenshots of Microsoft products, when present, are used unmodified except for resizing under Microsoft's published screenshot permissions, with no endorsement implied. ${DISCLAIMER.contribute} <a href="https://github.com/avd-ops/avd-ops">avd-ops on GitHub</a>.`,
    'site/linecheck/steps/index.html',
  );
  return out;
}

const TARGETS = [
  ['site/assets/disclaimer.json', () => readFileSync(join(root, 'disclaimer.json'), 'utf8')],
  ['brand/profile.json', syncProfile],
  ['README.md', syncReadme],
  ['site/legal.html', syncLegal],
  ['site/deploy/index.html', syncDeploy],
  ['site/linecheck/index.html', syncLinecheck],
  ['site/linecheck/steps/index.html', syncLinecheckSteps],
];

export function syncAllDisclaimers(checkOnly = false) {
  const stale = [];
  for (const [rel, fn] of TARGETS) {
    const abs = join(root, rel);
    const before = existsSync(abs) ? readFileSync(abs, 'utf8') : null;
    const after = fn(before ?? '');
    if (before === null || after !== before) {
      stale.push(rel);
      if (!checkOnly) {
        mkdirSync(dirname(abs), { recursive: true });
        writeFileSync(abs, after, 'utf8');
      }
    }
  }
  return stale;
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const check = process.argv.includes('--check');
  const stale = syncAllDisclaimers(check);
  if (check && stale.length) {
    console.error(`disclaimer is out of date in ${stale.join(', ')}; run node scripts/site/sync-disclaimer.mjs`);
    process.exit(1);
  }
  console.log(check ? 'disclaimers are up to date' : `synced disclaimer in ${stale.length} of ${TARGETS.length} files`);
}
