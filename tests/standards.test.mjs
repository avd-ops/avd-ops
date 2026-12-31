// The standards library & AVD Reference Atlas (site/standards/, built by scripts/site/build-standards.mjs from
// a pinned copy of avd-toolkit/standards in site/data/standards/). The copy is avd-toolkit's standards files byte for byte, every
// record has its page/row, every citation resolves, and avd-toolkit is only ever linked at the pinned commit.
// Run: node --test tests/standards.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';
import { parseRoutingYaml } from '../scripts/site/routing-yaml.mjs';
import { buildAtlasIndex, filterAtlas, buildIssueUrl } from '../site/assets/standards-core.js';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = (f) => readFileSync(join(root, f), 'utf8');
const lock = JSON.parse(read('site/data/standards/standards.lock.json'));
const data = (f) => `site/data/standards/${f.replace(/^contracts\//, '')}`;
const index = JSON.parse(read(data('index.json')));
const method = JSON.parse(read(data('method.json')));
const map = JSON.parse(read(data('map.json')));
const endpointsData = JSON.parse(read(data('endpoints.json')));
const routing = parseRoutingYaml(read(data('routing.yaml')));
const pages = ['standards', 'standards/methods', 'standards/sources'].flatMap((d) =>
  readdirSync(join(root, 'site', d))
    .filter((f) => f.endsWith('.html'))
    .map((f) => `site/${d}/${f}`)
);

const EXPECTED_COMMIT = '0d847a10b828ce3948f8deaf4a776754654a7346';
const EXPECTED_COUNTS = {
  references: 352,
  claims: 1305,
  observations: 59,
  gaps: 55,
  dimensions: 205,
  pillars: 23,
  endpoints: 42,
  checks: 81,
  routes: 25,
  methods: 22,
  totalAtlasItems: 1747,
};

const escHtml = (s) =>
  String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const HTML_ENTITIES = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'" };
const decodeHref = (href) => href.replace(/&(?:amp|lt|gt|quot|#39);/g, (m) => HTML_ENTITIES[m]);

function stripTags(html) {
  let out = '';
  let depth = 0;
  for (let i = 0; i < html.length; i += 1) {
    const ch = html[i];
    if (ch === '<') depth += 1;
    else if (ch === '>') depth = Math.max(0, depth - 1);
    else if (depth === 0) out += ch;
  }
  return out;
}

function extractIssueLinks(html) {
  const links = [];
  for (const [, rawHref, rawText] of html.matchAll(/<a\b[^>]*\bhref="(https:\/\/github\.com\/avd-ops\/avd-toolkit\/issues\/new\?[^"]+)"[^>]*>([\s\S]*?)<\/a>/gi)) {
    const urlStr = decodeHref(rawHref);
    const parsed = new URL(urlStr);
    const text = stripTags(rawText).trim();
    links.push({
      href: urlStr,
      text,
      labels: parsed.searchParams.get('labels') || '',
      title: parsed.searchParams.get('title') || '',
      body: parsed.searchParams.get('body') || '',
    });
  }
  return links;
}

function assertContributionLinks(html, requiredSubstring, contextLabel) {
  const links = extractIssueLinks(html);
  const byLabel = new Map();
  for (const link of links) {
    assert.ok(link.href.length < 2000, `${contextLabel}: issue URL exceeds 2000 chars (${link.href.length})`);
    assert.doesNotMatch(
      link.href,
      /github\.com\/[\w-]+\/avd-toolkit\/(?:blob|tree|commits)\/(?:main|master)\b/,
      `${contextLabel}: issue URL references unpinned main/master branch`
    );
    assert.doesNotMatch(
      link.body,
      /github\.com\/[\w-]+\/avd-toolkit\/(?:blob|tree|commits)\/(?:main|master)\b/,
      `${contextLabel}: issue body references unpinned main/master branch`
    );
    if (!byLabel.has(link.labels)) byLabel.set(link.labels, []);
    byLabel.get(link.labels).push(link);
  }
  for (const label of ['drift', 'evidence', 'gap']) {
    const group = byLabel.get(label) || [];
    assert.ok(group.length >= 1, `${contextLabel}: missing 1-click issue link for label=${label}`);
    assert.ok(
      group.some((l) => l.title.includes(requiredSubstring) || l.body.includes(requiredSubstring)),
      `${contextLabel}: label=${label} issue link missing target "${requiredSubstring}"`
    );
  }
  return links;
}

const sorted = (arr) => [...(arr || [])].sort();

test('the library is built from the locked avd-toolkit standards files and is up to date', () => {
  assert.equal(lock.commit, EXPECTED_COMMIT, 'lock pins expected avd-toolkit commit');
  assert.match(lock.commit, /^[0-9a-f]{40}$/, 'lock pins a full commit');
  assert.match(lock.source, /^https:\/\/github\.com\/[\w-]+\/avd-toolkit$/, 'lock names avd-toolkit');
  assert.equal(lock.subdir, 'standards', 'lock pins standards subdir');
  assert.match(lock.date, /^\d{4}-\d{2}-\d{2}$/, 'lock dates the edition');

  const requiredFiles = [
    'index.json',
    'method.json',
    'contracts/fact-register.json',
    'map.json',
    'endpoints.json',
    'routing.yaml',
  ];
  for (const f of requiredFiles) assert.ok(f in lock.files, `${f} is locked`);

  const methodFiles = Object.keys(lock.files).filter((p) => p.startsWith('methods/') && p.endsWith('.md'));
  assert.equal(methodFiles.length, EXPECTED_COUNTS.methods, 'all 22 methods/*.md are locked');

  for (const [f, hash] of Object.entries(lock.files)) {
    assert.equal(
      createHash('sha256').update(readFileSync(join(root, data(f)))).digest('hex'),
      hash,
      `${f} matches the lock; copy it with --pin, never edit it`
    );
  }

  // The security page and the library show one edition of avd-toolkit standards.
  const secLock = JSON.parse(read('site/data/security-review.lock.json'));
  assert.equal(secLock.commit, lock.commit, 'one avd-toolkit pin for the site');
  assert.equal(
    createHash('sha256').update(readFileSync(join(root, 'site/data/security-review.json'))).digest('hex'),
    secLock.sha256,
    'security-review.json matches security-review.lock.json SHA-256'
  );

  // Verify pinned dataset cardinalities.
  const claimCount = index.references.reduce((n, r) => n + r.claims.length, 0);
  assert.equal(index.references.length, EXPECTED_COUNTS.references, `${EXPECTED_COUNTS.references} references`);
  assert.equal(claimCount, EXPECTED_COUNTS.claims, `${EXPECTED_COUNTS.claims} claims`);
  assert.equal(index.observations.length, EXPECTED_COUNTS.observations, `${EXPECTED_COUNTS.observations} observations`);
  assert.equal(index.gaps.length, EXPECTED_COUNTS.gaps, `${EXPECTED_COUNTS.gaps} gaps`);
  assert.equal(map.dimensions.length, EXPECTED_COUNTS.dimensions, `${EXPECTED_COUNTS.dimensions} dimensions`);
  assert.equal(map.pillars.length, EXPECTED_COUNTS.pillars, `${EXPECTED_COUNTS.pillars} pillars`);
  assert.equal(endpointsData.endpoints.length, EXPECTED_COUNTS.endpoints, `${EXPECTED_COUNTS.endpoints} endpoints`);
  assert.equal(method.checks.length, EXPECTED_COUNTS.checks, `${EXPECTED_COUNTS.checks} checks`);
  assert.equal(routing.routes.length, EXPECTED_COUNTS.routes, `${EXPECTED_COUNTS.routes} routing.yaml routes`);

  // pages.yml stays npm-free of build-standards.mjs (verified via --check in CI).
  assert.doesNotMatch(read('.github/workflows/pages.yml'), /build-standards\.mjs/, 'pages.yml stays free of build-standards.mjs');

  execFileSync(process.execPath, [join(root, 'scripts/site/build-standards.mjs'), '--check'], { stdio: 'pipe' });
});

test('routing.yaml parser handles colons in scalar values and validates schema', () => {
  assert.equal(routing.schema, 'avd-brain-routing/v1');
  for (const r of routing.routes) {
    assert.ok(r.id && r.intent, `route ${r.id} has id and intent`);
    assert.ok(Array.isArray(r.keywords) && r.keywords.length > 0, `route ${r.id} has keywords`);
  }
  const withColon = parseRoutingYaml(
    'schema: avd-brain-routing/v1\nroutes:\n  - id: r1\n    intent: Step one: verify DNS # inline comment\n    keywords: [dns, test]\n'
  );
  assert.equal(withColon.routes[0].intent, 'Step one: verify DNS');
  assert.deepEqual(withColon.routes[0].keywords, ['dns', 'test']);
  assert.throws(() => parseRoutingYaml('schema: wrong/v1\nroutes: []\n'), /schema|route/i);
});

test('every method and every source has its page, and every claim its anchor', () => {
  for (const f of Object.keys(lock.files).filter((p) => p.startsWith('methods/'))) {
    assert.ok(pages.includes(`site/standards/${f.replace('.md', '.html')}`), f);
  }
  assert.ok(pages.includes('site/standards/changes.html'), 'changes.html exists');
  assert.ok(pages.includes('site/standards/field-reality.html'), 'field-reality.html exists');
  assert.ok(existsSync(join(root, 'site/standards/changes.xml')), 'changes.xml exists');

  for (const r of index.references) {
    const html = read(`site/standards/sources/${r.id}.html`);
    assert.ok(html.includes(`href="${r.url.replace(/&/g, '&amp;')}"`), `${r.id}: links its source`);
    for (const c of r.claims) assert.ok(html.includes(`<section class="claim" id="${c.id}">`), `${r.id}#${c.id}`);
  }
});

test('citations are numbered references that resolve, and none is left raw', () => {
  for (const f of pages.filter((p) => p.includes('/methods/'))) {
    const html = read(f);
    assert.doesNotMatch(html, /<code>(ref|obs|gap):/, `${f}: a citation was not resolved`);
    for (const [, src, claim] of html.matchAll(/class="cite" href="\.\.\/sources\/([\w.-]+)\.html(?:#([\w.:-]+))?"/g)) {
      assert.ok(html.includes(`id="r-${src}"`), `${f}: [${src}] is in its reference list`);
      if (claim) assert.ok(read(`site/standards/sources/${src}.html`).includes(`id="${claim}"`), `${f}: ${src}#${claim}`);
    }
    for (const [, id] of html.matchAll(/class="cite (?:obs|gap)" href="#((?:obs|gap)-[\w.-]+)"/g)) {
      assert.ok(html.includes(`id="${id}"`), `${f}: ${id} is listed`);
    }
  }
});

test('avd-toolkit is linked only at the pinned commit, and every page states its edition', () => {
  for (const f of pages) {
    const html = read(f);
    assert.ok(!/github\.com\/[\w-]+\/avd-toolkit\/(blob|tree|commits)\/(main|master)\b/.test(html), `${f}: unpinned avd-toolkit link`);
    for (const [, sha] of html.matchAll(/github\.com\/[\w-]+\/avd-toolkit\/(?:blob|tree|commits)\/([^/"#]+)/g)) {
      assert.equal(sha, lock.commit, `${f}: links avd-toolkit at ${sha}`);
    }
    assert.match(html, new RegExp(`Edition <a class="mono" href="[^"]+">${lock.commit.slice(0, 7)}</a> of avd-toolkit standards`), `${f}: edition stamp`);
  }
  const rss = read('site/standards/changes.xml');
  assert.doesNotMatch(rss, /github\.com\/[\w-]+\/avd-toolkit\/(?:blob|tree|commits)\/(?:main|master)\b/, 'changes.xml: unpinned avd-toolkit link');
  for (const [, sha] of rss.matchAll(/github\.com\/[\w-]+\/avd-toolkit\/(?:blob|tree|commits)\/([^/"#<]+)/g)) {
    assert.equal(sha, lock.commit, `changes.xml: links avd-toolkit at ${sha}`);
  }
});

test('/standards/index.html opens with routing.yaml task cards above #methods, 205-row Dimension Atlas, and 42-row Endpoint Matrix', () => {
  const html = read('site/standards/index.html');
  assert.match(html, /<script type="module" src="\.\.\/assets\/standards\.js" defer><\/script>/, 'loads standards.js module');
  assert.match(html, /docs\/thesis\/thesis\.md/);
  assert.match(html, /docs\/thesis\/research-design\.md/);
  assert.match(read('scripts/site/shell.mjs'), /\['Standards library', 'standards\/index\.html'\]/, 'the side list links the library');

  // Section ordering: Task cards, Search, Dimension Atlas, and Endpoint Matrix all appear above #methods.
  const tasksPos = html.indexOf('id="tasks"');
  const searchPos = html.indexOf('id="search"');
  const dimsPos = html.indexOf('id="dimensions"');
  const epsPos = html.indexOf('id="endpoints"');
  const methodsPos = html.indexOf('id="methods"');
  assert.ok(tasksPos > 0 && searchPos > 0 && dimsPos > 0 && epsPos > 0 && methodsPos > 0, 'all atlas sections present');
  assert.ok(tasksPos < methodsPos, '#tasks appears above #methods');
  assert.ok(dimsPos < methodsPos, '#dimensions appears above #methods');
  assert.ok(epsPos < methodsPos, '#endpoints appears above #methods');

  // 25 Task / Symptom Entry Cards from routing.yaml.
  const tasksSection = html.slice(tasksPos, searchPos);
  const routeQueryButtons = [...tasksSection.matchAll(/data-route-query="([^"]*)"/g)];
  assert.equal(routeQueryButtons.length, EXPECTED_COUNTS.routes, '25 task cards with data-route-query');
  for (const r of routing.routes) {
    assert.ok(tasksSection.includes(escHtml(r.intent)), `task card displays intent for ${r.id}`);
    assert.ok(tasksSection.includes('href="'), `task card for ${r.id} includes links`);
  }

  // Search and facet controls.
  const searchSection = html.slice(searchPos, dimsPos);
  for (const attr of [
    'data-atlas-search',
    'data-atlas-query',
    'data-facet-type',
    'data-facet-pillar',
    'data-facet-plane',
    'data-facet-cloud',
    'data-facet-standing',
    'data-facet-track',
    'data-atlas-reset',
    'data-atlas-summary',
    'data-atlas-results',
  ]) {
    assert.ok(searchSection.includes(attr), `#search contains ${attr}`);
  }

  // 205-row Dimension Atlas with exact 5 columns and zero "undefined".
  const dimSection = html.slice(dimsPos, epsPos);
  assert.match(dimSection, /data-atlas-table="dimensions"/);
  const dimHeads = [...(dimSection.match(/<thead>[\s\S]*?<\/thead>/)?.[0] || '').matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].map((m) =>
    stripTags(m[1]).trim()
  );
  assert.deepEqual(
    dimHeads,
    ['Decision', 'Official SOT pin', 'Field reality (obs:)', 'Automated check', 'IaC parameter'],
    'Dimension Atlas has exact 5 required columns'
  );
  const dimRows = [...dimSection.matchAll(/<tr\b[^>]*data-atlas-row="dimension"[^>]*>[\s\S]*?<\/tr>/g)].map((m) => m[0]);
  assert.equal(dimRows.length, EXPECTED_COUNTS.dimensions, '205 Dimension Atlas rows');
  assert.doesNotMatch(dimSection, /\bundefined\b/, 'Dimension Atlas has zero "undefined" literals');
  for (const d of map.dimensions) {
    const row = dimRows.find((r) => r.includes(`id="dim-${d.id}"`) || r.includes(`data-id="${d.id}"`));
    assert.ok(row, `Dimension Atlas includes row for ${d.id}`);
    const cellCount = (row.match(/<t[dh]\b/g) || []).length;
    assert.equal(cellCount, 5, `dim:${d.id} row has 5 columns`);
    assertContributionLinks(row, `dimension:${d.id}`, `Dimension row ${d.id}`);
  }

  // 42-row Endpoint Matrix with exact 5 columns, clean host-less rows, and zero "undefined".
  const epSection = html.slice(epsPos, methodsPos);
  assert.match(epSection, /data-atlas-table="endpoints"/);
  const epHeads = [...(epSection.match(/<thead>[\s\S]*?<\/thead>/)?.[0] || '').matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].map((m) =>
    stripTags(m[1]).trim()
  );
  assert.deepEqual(
    epHeads,
    ['Decision', 'Official SOT pin', 'Field reality (obs:)', 'Automated check', 'IaC parameter'],
    'Endpoint Matrix has exact 5 required columns'
  );
  const epRows = [...epSection.matchAll(/<tr\b[^>]*data-atlas-row="endpoint"[^>]*>[\s\S]*?<\/tr>/g)].map((m) => m[0]);
  assert.equal(epRows.length, EXPECTED_COUNTS.endpoints, '42 Endpoint Matrix rows');
  assert.doesNotMatch(epSection, /\bundefined\b/, 'Endpoint Matrix has zero "undefined" literals');

  const epListDim = new Map((endpointsData.lists || []).map((l) => [l.id, l.dimension]));
  for (const e of endpointsData.endpoints) {
    const row = epRows.find((r) => r.includes(`id="ep-${e.id}"`) || r.includes(`data-id="${e.id}"`));
    assert.ok(row, `Endpoint Matrix includes row for ${e.id}`);
    const cellCount = (row.match(/<t[dh]\b/g) || []).length;
    assert.equal(cellCount, 5, `endpoint:${e.id} row has 5 columns`);
    const linkedDim = epListDim.get(e.list);
    assertContributionLinks(row, linkedDim ? `dimension:${linkedDim}` : e.id, `Endpoint row ${e.id}`);
  }

  // Host-less range/address endpoints render cleanly with protocol/port/purpose.
  for (const [id, proto, port, purpose] of [
    ['client.relay', 'UDP', '3478', 'relay'],
    ['host.relay', 'UDP', '3478', 'relay'],
    ['platform.metadata', 'TCP', '80', 'platform'],
    ['platform.wireserver', 'TCP', '80', 'platform'],
  ]) {
    const row = epRows.find((r) => r.includes(id));
    assert.ok(row, `host-less endpoint ${id} rendered`);
    assert.match(row, new RegExp(`${proto}.*${port}|${port}.*${proto}`, 'i'), `${id} renders ${proto}/${port}`);
    assert.match(row, new RegExp(purpose, 'i'), `${id} renders purpose ${purpose}`);
  }

  // CSS keeps [hidden] rows hidden on <= 44rem mobile viewports.
  const siteCss = read('site/assets/site.css');
  assert.match(siteCss, /\.standards\s+\.atlas-table\s+tr\[hidden\][\s\S]*?display:\s*none/, 'site.css hides filtered atlas rows at mobile width');
});

test('changes.html and changes.xml render deterministic SOT changelog and valid RSS 2.0 feed', () => {
  const html = read('site/standards/changes.html');
  assert.match(
    html,
    /<link rel="alternate" type="application\/rss\+xml"[^>]*href="changes\.xml"/,
    'changes.html advertises RSS autodiscovery link'
  );
  assert.ok(html.includes(lock.date), 'changes.html displays lock date');
  assert.ok(html.includes(lock.commit.slice(0, 7)), 'changes.html displays short commit');
  assert.ok(html.includes('href="changes.xml"'), 'changes.html links changes.xml');

  const secReview = JSON.parse(read('site/data/security-review.json'));
  if (secReview.checked) assert.ok(html.includes(secReview.checked), 'changes.html displays security-review checked date');

  // Gold-standard transitions, observations timeline, and upstream SOT read log entries.
  for (const g of map.goldStandards || []) {
    const gsId = g.metric || g.id;
    assert.ok(html.includes(escHtml(gsId)), `changes.html includes gold standard ${gsId}`);
  }
  for (const o of index.observations) {
    assert.ok(html.includes(escHtml(o.id)) && html.includes(o.date), `changes.html includes observation ${o.id} (${o.date})`);
  }
  const latestRead = [...index.references].sort((a, b) => b.read.localeCompare(a.read))[0];
  assert.ok(html.includes(latestRead.read), 'changes.html includes upstream SOT read dates');

  // RSS 2.0 XML validation.
  const xml = read('site/standards/changes.xml');
  assert.match(xml, /^<\?xml version="1\.0" encoding="utf-8"\?>\s*<rss version="2\.0" xmlns:atom="http:\/\/www\.w3\.org\/2005\/Atom">/);
  assert.match(xml, /<atom:link href="https:\/\/avd-ops\.dev\/standards\/changes\.xml" rel="self" type="application\/rss\+xml"\s*\/>/);
  const expectedBuildDate = new Date(`${lock.date}T00:00:00Z`).toUTCString();
  assert.ok(xml.includes(`<lastBuildDate>${expectedBuildDate}</lastBuildDate>`), 'lastBuildDate matches deterministic lock.date UTC RFC 822');
  assert.match(xml, /<\/channel>\s*<\/rss>\s*$/);
  assert.doesNotMatch(xml, /&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)/, 'changes.xml has no unescaped ampersands');

  const items = [...xml.matchAll(/<item>([\s\S]*?)<\/item>/g)].map((m) => m[1]);
  assert.ok(items.length >= 10 && items.length <= 50, `changes.xml has bounded deterministic items (${items.length})`);
  const guids = new Set();
  for (const item of items) {
    assert.match(item, /<title>[^<]+<\/title>/, 'RSS item has title');
    assert.match(item, /<link>https:\/\/avd-ops\.dev\/standards\/[^<]+<\/link>/, 'RSS item has link');
    const guid = (item.match(/<guid isPermaLink="false">([^<]+)<\/guid>/) || [])[1];
    assert.ok(guid && !guids.has(guid), `RSS item has unique deterministic guid (${guid})`);
    guids.add(guid);
    const pubDate = (item.match(/<pubDate>([^<]+)<\/pubDate>/) || [])[1];
    assert.ok(pubDate && !Number.isNaN(Date.parse(pubDate)) && pubDate.endsWith('GMT'), `RSS item has RFC 822 GMT pubDate (${pubDate})`);
    assert.match(item, /<description>[\s\S]*?<\/description>/, 'RSS item has description');
  }
});

test('field-reality.html spotlights disagrees and extends observations side-by-side with agrees and untested', () => {
  const indexHtml = read('site/standards/index.html');
  assert.ok(indexHtml.includes('href="field-reality.html"'), '/standards/index.html links field-reality.html');

  const html = read('site/standards/field-reality.html');
  assert.ok(html.includes('id="obs-fslogix-cloud-only-users-work"'), 'spotlights disagrees observation obs:fslogix-cloud-only-users-work');
  assert.match(html, /disagrees/i);
  assert.match(html, /extends/i);

  const extendsObs = index.observations.filter((o) => o.verdict === 'extends');
  assert.equal(extendsObs.length, 33, '33 extends observations');
  for (const o of index.observations) {
    assert.ok(html.includes(`id="obs-${o.id}"`), `field-reality.html renders obs-${o.id}`);
  }
  const links = extractIssueLinks(html);
  assert.ok(links.length >= index.observations.length * 3, 'field-reality.html includes 1-click issue links per observation');
});

test('every source page header and claim section carries 1-click contribution links under 2,000 chars', () => {
  let totalClaimSections = 0;
  for (const r of index.references) {
    const html = read(`site/standards/sources/${r.id}.html`);
    const headerHtml = html.split('<h2 id="claims">')[0];
    assertContributionLinks(headerHtml, `ref:${r.id}`, `Source header ${r.id}`);

    const sections = [...html.matchAll(/<section class="claim" id="([^"]+)">([\s\S]*?)<\/section>/g)];
    assert.equal(sections.length, r.claims.length, `${r.id}: claim section count matches index.json`);
    for (const [, claimId, body] of sections) {
      totalClaimSections += 1;
      assertContributionLinks(body, `ref:${r.id}#${claimId}`, `Claim ${r.id}#${claimId}`);
    }
  }
  assert.equal(totalClaimSections, EXPECTED_COUNTS.claims, 'verified all 1,231 claim sections');
});

test('library.json and standards-core.js provide 1:1 facet parity and < 50 ms search/filtering across all 1,663 records', () => {
  const coreJs = read('site/assets/standards-core.js').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(coreJs, /\b(fetch|XMLHttpRequest|document|window)\b/, 'standards-core.js is pure with zero network or DOM calls');

  const lib = JSON.parse(read('site/data/library.json'));
  assert.equal(lib.schema, 'avd-ops-library/v1');
  assert.equal(lib.edition.commit, lock.commit);
  assert.equal(lib.references.length, index.references.length);
  for (const r of lib.references) {
    for (const c of r.claims) {
      for (const k of ['mapped', 'measurable', 'implemented', 'observed', 'validated', 'disputed', 'helpWanted']) {
        assert.equal(typeof c.state[k], 'boolean', `${r.id}#${c.id}: ${k}`);
      }
      assert.ok(!(c.state.validated && !c.state.mapped), `${r.id}#${c.id}: validated implies mapped`);
    }
  }
  const repClaims = new Set(
    lib.observations
      .filter(
        (o) =>
          o.evidenceKind === 'measured' &&
          (o.replication === 'replicated' || o.replication === 'multi-estate') &&
          (o.verdict === 'agrees' || o.verdict === 'extends')
      )
      .map((o) => o.claim)
  );
  for (const r of lib.references) {
    for (const c of r.claims) {
      assert.equal(
        c.state.validated,
        repClaims.has(`ref:${r.id}#${c.id}`),
        `${r.id}#${c.id}: validated requires measured replicated or multi-estate observation`
      );
    }
  }

  const atlas = buildAtlasIndex(lib, map);
  assert.equal(atlas.items.length, EXPECTED_COUNTS.totalAtlasItems, '1,689 total indexed atlas items');
  assert.equal(atlas.counts.claim, EXPECTED_COUNTS.claims);
  assert.equal(atlas.counts.dimension, EXPECTED_COUNTS.dimensions);
  assert.equal(atlas.counts.observation, EXPECTED_COUNTS.observations);
  assert.equal(atlas.counts.gap, EXPECTED_COUNTS.gaps);
  assert.equal(atlas.counts.endpoint, EXPECTED_COUNTS.endpoints);
  assert.equal(atlas.counts.check, EXPECTED_COUNTS.checks);

  // 1:1 exact-order facet parity between buildAtlasIndex(library, map) and library.dimensionsFacets.
  assert.ok(lib.dimensionsFacets && typeof lib.dimensionsFacets === 'object', 'library.json exposes dimensionsFacets');
  assert.equal(Object.keys(lib.dimensionsFacets).length, EXPECTED_COUNTS.dimensions, 'dimensionsFacets covers all 205 dimensions');
  for (const d of map.dimensions) {
    const expected = lib.dimensionsFacets[d.id];
    const actual = atlas.dimensionsFacets[d.id];
    assert.ok(expected && actual, `parity entry exists for ${d.id}`);
    for (const key of ['pillars', 'planes', 'clouds', 'standings', 'tracks', 'checks', 'observations']) {
      assert.deepEqual(actual[key], expected[key], `dimension ${d.id} exact-order parity for ${key}`);
    }
  }

  // 1:1 facet parity for gaps, observations, checks, and endpoints.
  const atlasGaps = new Map(atlas.byType.gap.map((g) => [g.id, g]));
  for (const g of lib.gaps) {
    const actual = atlasGaps.get(g.id);
    assert.ok(actual, `gap parity entry exists for ${g.id}`);
    for (const key of ['pillars', 'planes', 'clouds', 'tracks']) {
      assert.deepEqual(sorted(actual[key]), sorted(g[key]), `gap ${g.id} parity for ${key}`);
    }
  }
  assert.deepEqual(sorted(atlasGaps.get('app-delivery-scope').planes), ['azure', 'm365']);
  assert.deepEqual(sorted(atlasGaps.get('endpoints-scope').planes), ['azure', 'intune']);

  const atlasObs = new Map(atlas.byType.observation.map((o) => [o.id, o]));
  for (const o of lib.observations) {
    const actual = atlasObs.get(o.id);
    assert.ok(actual, `observation parity entry exists for ${o.id}`);
    for (const key of ['pillars', 'planes', 'clouds', 'tracks']) {
      assert.deepEqual(sorted(actual[key]), sorted(o[key]), `observation ${o.id} parity for ${key}`);
    }
  }

  const atlasChecks = new Map(atlas.byType.check.map((c) => [c.id, c]));
  for (const c of lib.checks) {
    const actual = atlasChecks.get(c.id);
    assert.ok(actual, `check parity entry exists for ${c.id}`);
    for (const key of ['pillars', 'clouds', 'tracks']) {
      assert.deepEqual(sorted(actual[key]), sorted(c[key]), `check ${c.id} parity for ${key}`);
    }
  }

  const atlasEndpoints = new Map(atlas.byType.endpoint.map((e) => [e.id, e]));
  for (const e of lib.endpoints) {
    const actual = atlasEndpoints.get(e.id);
    assert.ok(actual, `endpoint parity entry exists for ${e.id}`);
    for (const key of ['pillars', 'planes', 'clouds', 'standings', 'tracks']) {
      assert.deepEqual(sorted(actual[key]), sorted(e[key]), `endpoint ${e.id} parity for ${key}`);
    }
  }

  // Facet filtering across all dimensions of the filter UI.
  for (const t of ['claim', 'dimension', 'observation', 'gap', 'endpoint', 'check']) {
    const res = filterAtlas(atlas, { type: t });
    assert.equal(res.total, EXPECTED_COUNTS[t === 'claim' ? 'claims' : `${t}s`], `type=${t} count`);
  }
  for (const plane of ['azure', 'entra', 'intune', 'm365', 'power-platform']) {
    const res = filterAtlas(atlas, { plane });
    assert.ok(res.total > 0, `plane=${plane} returns matches`);
    assert.ok(res.matches.every((m) => m.planes.includes(plane)));
  }
  for (const cloud of ['commercial', 'usgov']) {
    const res = filterAtlas(atlas, { cloud });
    assert.ok(res.total > 0, `cloud=${cloud} returns matches`);
    assert.ok(res.matches.every((m) => m.clouds.includes(cloud)));
  }
  const indexHtml = read('site/standards/index.html');
  const standingSelect = (indexHtml.match(/<select\b[^>]*data-facet-standing[\s\S]*?<\/select>/) || [''])[0];
  for (const standing of ['validated', 'observed', 'disputed', 'gap']) {
    assert.ok(standingSelect.includes(`value="${standing}"`), `standing select offers option ${standing}`);
  }
  const validatedRes = filterAtlas(atlas, { standing: 'validated' });
  assert.equal(validatedRes.total, 0, 'standing=validated matches 0 items at f8bb90a (0 replicated measured obs)');
  for (const standing of ['observed', 'disputed', 'gap', 'implemented', 'measurable', 'help-wanted', 'mapped']) {
    const res = filterAtlas(atlas, { standing });
    assert.ok(res.total > 0, `standing=${standing} returns matches`);
    assert.ok(res.matches.every((m) => m.standings.includes(standing)));
  }
  for (const track of ['near-zero', 'e5', 'e7', 'enterprise']) {
    const res = filterAtlas(atlas, { track });
    assert.ok(res.total > 0, `track=${track} returns matches`);
    assert.ok(res.matches.every((m) => m.tracks.includes(track)));
  }
  for (const pillar of ['protocol', 'identity', 'networking-azure', 'finops', 'endpoints']) {
    const res = filterAtlas(atlas, { pillar });
    assert.ok(res.total > 0, `pillar=${pillar} returns matches`);
    assert.ok(res.matches.every((m) => m.pillars.includes(pillar)));
  }

  // matchedDimIds and matchedEndpointIds match the filtered items.
  const protoRes = filterAtlas(atlas, { query: 'shortpath', pillar: 'protocol' });
  assert.ok(protoRes.total > 0, 'combined query + pillar matches');
  const dimSet = new Set(protoRes.matchedDimIds);
  const epSet = new Set(protoRes.matchedEndpointIds);
  assert.equal(dimSet.size, protoRes.matches.filter((m) => m.type === 'dimension').length);
  assert.equal(epSet.size, protoRes.matches.filter((m) => m.type === 'endpoint').length);

  // buildIssueUrl contract.
  for (const [kind, expectedLabel] of [
    ['drift', 'drift'],
    ['evidence', 'evidence'],
    ['gap', 'gap'],
  ]) {
    const url = buildIssueUrl(kind, 'dimension:protocol.graphics-encoding', { commit: lock.commit });
    assert.ok(url.startsWith('https://github.com/avd-ops/avd-toolkit/issues/new?'));
    assert.ok(url.length < 2000, `${kind} URL under 2000 chars`);
    const parsed = new URL(url);
    assert.equal(parsed.searchParams.get('labels'), expectedLabel);
    assert.ok(parsed.searchParams.get('body').includes('dimension:protocol.graphics-encoding'));
    assert.doesNotMatch(url, /\/main\b|\/master\b/);
  }

  // Performance budget: < 50 ms on representative queries across all 1,663 records.
  filterAtlas(atlas, { query: 'fslogix' }); // 1-call JIT warmup
  const queries = [
    { query: 'fslogix' },
    { query: 'shortpath udp' },
    { pillar: 'identity', plane: 'entra', cloud: 'usgov' },
    { standing: 'disputed', type: 'all' },
    { query: 'kerberos', track: 'enterprise', standing: 'observed' },
  ];
  for (const q of queries) {
    const t0 = performance.now();
    const res = filterAtlas(atlas, q);
    const dt = performance.now() - t0;
    assert.ok(res.total >= 0);
    assert.ok(dt < 50, `filterAtlas(${JSON.stringify(q)}) took ${dt.toFixed(2)} ms (must be < 50 ms)`);
  }
});
