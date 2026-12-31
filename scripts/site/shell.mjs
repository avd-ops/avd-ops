// The avd-ops app shell (docs/design-system.md, "Shell"): the brand bar with the Docs, Workbench, Intake,
// Benchmark and Blog switcher and the notice, the side list and the footer, as HTML strings. build-docs.mjs wraps every
// docs page in it, and apply-shell.mjs writes it into the hand-written pages between their shell markers, so
// every page on avd-ops.dev has one navigation. Pure: it takes a page's place and returns markup.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { renderNoticeHtml } from './disclaimer.mjs';
import { DEFAULT_APP_ORIGIN, getSiteOrigins } from './origin.mjs';

const WORKBENCH_APP_ORIGIN = 'https://workbench.avd-ops.app';

const resolvePortalHref = (href, appOrigin) => {
  if (typeof href !== 'string' || appOrigin === DEFAULT_APP_ORIGIN) return href;
  try {
    const parsed = new URL(href);
    if (parsed.origin === WORKBENCH_APP_ORIGIN) {
      return `${appOrigin}/workbench${parsed.pathname}${parsed.search}${parsed.hash}`;
    }
    if (parsed.origin === DEFAULT_APP_ORIGIN) {
      return `${appOrigin}${parsed.pathname}${parsed.search}${parsed.hash}`;
    }
  } catch {
    return href;
  }
  return href;
};

const root = fileURLToPath(new URL('../../', import.meta.url));
const family = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8'));
const portal = (name) => family.repos.find((r) => r.name === name)?.portal;

// The architectural layers the repos sit in (repos.json "layer"), in the order work flows through them: assess and
// benchmark, remediate and check, governed automation on top, and optional deployer overlays. The side list, the home
// page's system figure and its layer matrix all come from this list, so a repo shows up everywhere the moment it is in
// repos.json; a repo with a layer this list doesn't know fails the build.
export const LAYERS = [
  ['assess', 'Assess and benchmark', 'Discover any AVD estate, score against pinned standards, and measure live host performance.'],
  ['intelligence', 'Governed automation', 'Organizational estate memory and human-gated automation on top.'],
  ['build', 'Deployer overlays (maintenance)', 'Optional non-Azure control-plane overlays alongside Azure/FederalAVD or your existing IaC.'],
];
const OFF_LIST = new Set(['front-door']);
const isActive = (r) => r.maturity !== 'parked';
const activeRepos = family.repos.filter(isActive);
const archivedRepos = family.repos.filter((r) => !isActive(r));
const members = (id) => family.repos.filter((r) => r.layer === id).sort((a, b) => Number(!isActive(a)) - Number(!isActive(b)));
const title = (id) => LAYERS.find(([x]) => x === id)[1];
const count = (rs) => {
  const active = rs.filter(isActive).length;
  const archived = rs.length - active;
  if (active && archived) return `${active} active · ${archived} archived`;
  if (active) return `${active} active`;
  return `${archived} archived (in avd-toolkit)`;
};
for (const r of family.repos) {
  if (!OFF_LIST.has(r.layer) && !LAYERS.some(([id]) => id === r.layer)) throw new Error(`repos.json: ${r.name} has layer "${r.layer}"; use one of ${LAYERS.map(([id]) => id).join(', ')}`);
}

// The side list, the same on every page, in four tiers: the platform, the ecosystem (active repos vs archived stubs),
// governance and standards, and the system itself. Each tier holds groups of [label, path]; a group without a title sits
// straight under its tier. Paths are relative to site/.
const activeNavRepos = activeRepos.filter((r) => !OFF_LIST.has(r.layer)).map((r) => [r.name, `family/${r.name}.html`]);
const archivedNavRepos = archivedRepos.map((r) => [r.name, `family/${r.name}.html`]);
export const GROUPS = [
  ['Overview', [[null, [['Get started', 'index.html'], ['Architecture', 'architecture.html'], ['Blog', 'blog/index.html']]]]],
  ['Ecosystem', [[null, [['Repo guides', 'docs/repos/index.html']]], ['Active repositories', activeNavRepos], ['Archived stubs (ADR 0084)', archivedNavRepos]]],
  ['Governance and standards', [[null, [['Security review', 'security.html'], ['Standards library', 'standards/index.html'], ['Decisions', 'docs/decisions/index.html'], ['Roadmap', 'roadmap.html'], ['Docs roadmap', 'docs/roadmap.html'], ['Research projects', 'research.html']]]]],
  ['System', [[null, [['First principles', 'docs/concepts.html'], ['Design system', 'design/index.html'], ['Graph', 'docs/graph.html'], ['Story', 'story.html'], ['Release notes', 'releases.html'], ['Metrics', 'metrics.html'], ['Credits', 'credits.html'], ['Legal notice', 'legal.html'], ['Privacy', 'privacy.html']]]]],
];

// The switcher: the site, the standalone/consolidated portals each repo publishes (repos.json "portal"), and the blog.
export const SWITCHER = [['Docs', null], ['Workbench', portal('avd-toolkit')], ['Intake', portal('avd-inspect')], ['Benchmark', 'https://avd-ops.app/benchmark/'], ['Blog', 'blog/index.html']];

// Maturity as the pill says it: a ring that fills as a repo matures (avd-ops.css .mark-badge).
const MATURITY = { proven: 'Proven', 'pre-beta': 'Pre-beta', design: 'Design', parked: 'Parked' };
const badge = (m) => `<span class="mark-badge m-${m}">${MATURITY[m] || m}</span>`;
// A repo's role without the layer prefix the matrix already shows ("Control plane: ", "On top: ").
const role = (r) => r.role.replace(/^(Control plane|On top|Foundation): /, '').replace(/^./, (c) => c.toUpperCase());

// The home page's system figure: governed automation on top, the core measurement/remediation lifecycle under it,
// and optional deployer overlays over any AVD estate. Pure; apply-shell.mjs writes it between <!-- family:figure --> markers.
export function systemFigure(up) {
  return `<figure class="sys" aria-label="The avd-ops system architecture">
<svg class="sys-svg" viewBox="0 0 520 448" role="group" aria-label="The avd-ops system architecture: Inspect and benchmark feeds redacted facts upward to governed automation, which sends human-approved changes downward through deploy and remediate onto any AVD estate.">
<defs>
<marker id="sys-ah-accent" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path class="sys-ah-accent" d="M0,1 L9,5 L0,9 z"/></marker>
<marker id="sys-ah-muted" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path class="sys-ah-muted" d="M0,1 L9,5 L0,9 z"/></marker>
</defs>

<rect class="sys-head-dot" x="16" y="23" width="8" height="8" rx="2"/>
<text class="sys-head-lbl" x="31" y="31">See, then act</text>
<rect class="sys-hdr-pill" x="356" y="16" width="148" height="22" rx="11"/>
<text class="sys-hdr-pill-txt" x="430" y="30.5" text-anchor="middle">${activeRepos.length} active repos · MIT</text>

<a class="sys-node" href="${up}docs/repos/index.html#layer-intelligence" aria-label="Governed automation and estate memory">
<rect class="sys-card-top" x="16" y="50" width="488" height="108" rx="10"/>
<rect class="sys-icon-box" x="30" y="66" width="32" height="32" rx="8"/>
<path class="sys-icon" d="M46 73.5 L53 76.2 V81.8 C53 86.2 49.9 89.6 46 91 C42.1 89.6 39 86.2 39 81.8 V76.2 Z"/>
<path class="sys-icon" d="M43 82 L45.2 84.2 L49.4 79.8"/>
<text class="sys-title" x="74" y="82">Governed automation &amp; memory</text>
<text class="sys-sub" x="74" y="101">Estate memory, L0–L3 rubric &amp; kill switch</text>
<rect class="sys-chip" x="74" y="116" width="66" height="22" rx="5"/>
<text class="sys-chip-txt" x="107" y="130.5" text-anchor="middle">avd-ops</text>
<rect class="sys-chip" x="146" y="116" width="58" height="22" rx="5"/>
<text class="sys-chip-txt" x="175" y="130.5" text-anchor="middle">brain/</text>
<rect class="sys-chip" x="210" y="116" width="84" height="22" rx="5"/>
<text class="sys-chip-txt" x="252" y="130.5" text-anchor="middle">workbench/</text>
<text class="sys-ladder-lbl" x="431" y="74" text-anchor="middle">Autonomy tier</text>
<rect class="sys-ladder-on" x="374" y="108" width="24" height="16" rx="3"/>
<text class="sys-ladder-step-on" x="386" y="138" text-anchor="middle">L0</text>
<rect class="sys-ladder-off" x="404" y="100" width="24" height="24" rx="3"/>
<text class="sys-ladder-step" x="416" y="138" text-anchor="middle">L1</text>
<rect class="sys-ladder-off" x="434" y="92" width="24" height="32" rx="3"/>
<text class="sys-ladder-step" x="446" y="138" text-anchor="middle">L2</text>
<rect class="sys-ladder-opt" x="464" y="84" width="24" height="40" rx="3"/>
<text class="sys-ladder-step" x="476" y="138" text-anchor="middle">L3</text>
</a>

<path class="sys-edge-core" d="M133,216 V162" marker-end="url(#sys-ah-accent)"/>
<rect class="sys-pill" x="24" y="177" width="218" height="24" rx="12"/>
<text class="sys-pill-txt" x="133" y="192.5" text-anchor="middle">Redacted facts &amp; benchmarks</text>

<path class="sys-edge-gate" d="M387,158 V212" marker-end="url(#sys-ah-accent)"/>
<rect class="sys-pill-gate" x="286" y="177" width="202" height="24" rx="12"/>
<path class="sys-icon-gate" d="M303 189 L306 192 L312 186"/>
<text class="sys-pill-gate-txt" x="394" y="192.5" text-anchor="middle">Human approval gate</text>

<a class="sys-node" href="${up}docs/repos/index.html#layer-assess" aria-label="Inspect and benchmark">
<rect class="sys-card-core" x="16" y="218" width="234" height="116" rx="10"/>
<rect class="sys-bar-accent" x="28" y="218" width="210" height="3" rx="1.5"/>
<rect class="sys-icon-box-soft" x="30" y="232" width="26" height="26" rx="6"/>
<circle class="sys-icon" cx="42" cy="244" r="4.5"/>
<path class="sys-icon" d="M45.5 247.5 L49 251"/>
<text class="sys-title" x="64" y="250">Inspect &amp; benchmark</text>
<text class="sys-sub" x="30" y="275">Read-only discovery, posture</text>
<text class="sys-sub" x="30" y="291">scoring &amp; live host tests.</text>
<rect class="sys-chip" x="30" y="302" width="88" height="20" rx="5"/>
<text class="sys-chip-txt" x="74" y="315.5" text-anchor="middle">avd-inspect</text>
<rect class="sys-chip-good" x="124" y="302" width="76" height="20" rx="5"/>
<text class="sys-chip-good-txt" x="162" y="315.5" text-anchor="middle">Read-only</text>
</a>

<path class="sys-edge-muted" d="M251,276 H267" marker-end="url(#sys-ah-muted)"/>

<a class="sys-node" href="${up}docs/repos/index.html#layer-build" aria-label="Deploy and remediate">
<rect class="sys-card" x="270" y="218" width="234" height="116" rx="10"/>
<rect class="sys-icon-box-sunken" x="284" y="232" width="26" height="26" rx="6"/>
<path class="sys-icon-muted" d="M297 239 L304 242.5 L297 246 L290 242.5 Z"/>
<path class="sys-icon-muted" d="M290 246 L297 249.5 L304 246"/>
<path class="sys-icon-muted" d="M290 249.5 L297 253 L304 249.5"/>
<text class="sys-title" x="318" y="250">Deploy &amp; remediate</text>
<text class="sys-sub" x="284" y="275">Approved fixes, deploy/ overlays</text>
<text class="sys-sub" x="284" y="291">&amp; your existing IaC.</text>
<rect class="sys-chip" x="284" y="302" width="84" height="20" rx="5"/>
<text class="sys-chip-txt" x="326" y="315.5" text-anchor="middle">avd-toolkit</text>
<rect class="sys-chip-muted" x="374" y="302" width="82" height="20" rx="5"/>
<text class="sys-chip-muted-txt" x="415" y="315.5" text-anchor="middle">FederalAVD</text>
</a>

<path class="sys-edge-core" d="M133,370 V338" marker-end="url(#sys-ah-accent)"/>
<text class="sys-conn-lbl" x="143" y="357">Reads any estate</text>

<path class="sys-edge-muted-dash" d="M387,334 V366" marker-end="url(#sys-ah-muted)"/>
<text class="sys-conn-lbl" x="377" y="357" text-anchor="end">Applies changes</text>

<rect class="sys-ground-box" x="16" y="372" width="488" height="62" rx="10"/>
<path class="sys-ground-rule" d="M24,372 H496"/>
<text class="sys-ground-title" x="260" y="398" text-anchor="middle">Any AVD estate</text>
<text class="sys-ground-sub" x="260" y="418" text-anchor="middle">Azure · Entra ID · Intune · Microsoft 365 · Power Platform</text>
</svg>
</figure>`;
}

// The home page's layer matrix: one row per layer, every public repo in it with its role, its maturity and its
// portal when it has one. apply-shell.mjs writes it between <!-- family:matrix --> markers.
export function layerMatrix(up) {
  const { appOrigin } = getSiteOrigins();
  return `<div class="matrix">
${LAYERS.map(([id, name, what]) => {
    const rs = members(id);
    const rows = rs.map((r) => `<li><a class="rp" href="${up}family/${r.name}.html">${r.name}</a><span class="rl">${role(r)}</span>${badge(r.maturity)}${r.portal ? `<a class="go" href="${resolvePortalHref(r.portal, appOrigin)}" aria-label="Open the ${r.name} portal">Open the portal</a>` : '<span class="go none"></span>'}</li>`).join('\n');
    return `<section class="lyr" id="layer-${id}" aria-labelledby="lyr-${id}">
<div class="lh"><h3 id="lyr-${id}">${name}</h3><p>${what}</p><p class="num">${count(rs)}</p></div>
<ul class="lr">
${rows}
</ul>
</section>`;
  }).join('\n')}
</div>`;
}

// The pieces the starters in templates/ share with the site (scripts/site/build-kit.mjs).
export const brand = (href, src) => `<a class="brand" href="${href}"><img class="mark" src="${src}" alt="" width="44" height="44"><span class="name"><span class="word">avd-ops</span><span class="tag">See, then act</span></span></a>`;
export const SKIP = '<a class="skip" href="#main">Skip to content</a>';
export const TRADEMARKS = '<p>Every repo is open source, under MIT unless a folder says otherwise. Azure, Azure Virtual Desktop, Microsoft Entra, Intune and FSLogix are trademarks of Microsoft. Third-party product names and trademarks belong to their respective owners and appear for neutral technical identification only.</p>';
export const themeButton = () => `<button class="iconbtn theme" type="button" aria-label="Switch theme">${SUN}${MOON}</button>`;
export const customizeButton = (href) => `<button class="iconbtn customize" type="button" aria-label="Customize theme and palette" title="Customize theme and palette" aria-expanded="false" data-design-href="${href}">${GEAR}</button>`;
export const devButton = () => `<button class="iconbtn dev" type="button" aria-pressed="false" aria-label="Show contract and decision IDs (dev mode)" title="Show contract and decision IDs (dev mode)">${DEV}</button>`;

export const CREDIT = '<p class="credit">A <a href="https://prignano.ai/">prignano.ai</a> production</p>';

export const NOTICE = (up, opts) => renderNoticeHtml(up, opts);

export const SUN = '<svg class="sun" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="10" cy="10" r="3.5"/><path d="M10 1.8v2.2M10 16v2.2M1.8 10H4M16 10h2.2M4.2 4.2l1.6 1.6M14.2 14.2l1.6 1.6M4.2 15.8l1.6-1.6M14.2 5.8l1.6-1.6"/></svg>';
export const MOON = '<svg class="moon" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M16.5 12.4A7 7 0 0 1 7.6 3.5a7 7 0 1 0 8.9 8.9Z"/></svg>';
export const DEV = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6.5 6.5 3 10l3.5 3.5M13.5 6.5 17 10l-3.5 3.5M11.2 4.5 8.8 15.5"/></svg>';
export const GEAR = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="10" cy="10" r="2.7"/><path d="M10 2.2v1.9M10 15.9v1.9M2.2 10h1.9M15.9 10h1.9M4.5 4.5l1.3 1.3M14.2 14.2l1.3 1.3M4.5 15.5l1.3-1.3M14.2 5.8l1.3-1.3"/></svg>';
const MENU = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M3 5.5h14M3 10h14M3 14.5h14"/></svg>';

// up: the path from the page to site/ ('' or '../'); current: the page's path under site/.
export function shellHead(up) {
  return `<meta name="color-scheme" content="light dark">
<link rel="icon" href="${up}assets/brand/favicon.svg" type="image/svg+xml">
<link rel="describedby" href="${up}llms.txt" type="text/plain">
<link rel="ai-catalog" href="${up}.well-known/ai-catalog.json" type="application/ai-catalog+json">
<link rel="stylesheet" href="${up}assets/avd-ops.css">
<link rel="stylesheet" href="${up}assets/avd-ops-shell.css">
<link rel="stylesheet" href="${up}assets/site.css">
<script src="${up}assets/theme.js"></script>`;
}

// A page under docs/repos/ or docs/decisions/ marks its section's index as the place it belongs.
function mark(href, current) {
  if (href === current) return ' aria-current="page"';
  const dir = href.replace(/index\.html$/, '');
  return dir !== href && dir.split('/').length > 2 && current.startsWith(dir) ? ' aria-current="true"' : '';
}

export function shellTop(up, current) {
  const { appOrigin } = getSiteOrigins();
  const onBlog = current.startsWith('blog/');
  const switcher = SWITCHER.map(([t, href]) => {
    if (href === null) return `<a href="${up}index.html"${onBlog ? '' : ' aria-current="true"'}>${t}</a>`;
    if (/^https?:\/\//.test(href)) return `<a href="${resolvePortalHref(href, appOrigin)}">${t}</a>`;
    return `<a href="${up}${href}"${onBlog && href === 'blog/index.html' ? ' aria-current="true"' : ''}>${t}</a>`;
  }).join('');
  const links = (items) => items.map(([t, href]) => `<a href="${up}${href}"${mark(href, current)}>${t}</a>`).join('');
  const side = GROUPS.map(([tier, groups]) => {
    const total = groups.reduce((n, [, xs]) => n + xs.length, 0);
    const tierCount = tier === 'Ecosystem' ? `${activeRepos.length} active` : total;
    const inner = groups.map(([g, items]) => (g
      ? `<details class="side-group"><summary class="group">${g}<span class="side-count">${items.length}</span></summary><div class="side-links">${links(items)}</div></details>`
      : links(items))).join('');
    return `<details class="side-group tier-group"><summary class="tier">${tier}<span class="side-count">${tierCount}</span></summary><div class="side-links">${inner}</div></details>`;
  }).join('\n');
  return `${SKIP}
<header class="bar"><div class="bar-in">${brand(`${up}index.html`, `${up}assets/brand/mark.svg`)}
<nav class="switcher" aria-label="avd-ops tools">${switcher}</nav>
${NOTICE(up)}
<div class="tools">${themeButton()}<button class="iconbtn menu" type="button" aria-label="Pages" title="Pages" aria-expanded="false" aria-controls="side">${MENU}</button></div></div></header>
<div class="layout"><nav class="side" id="side" aria-label="Pages">
<div class="side-head"><strong>Pages</strong><button class="side-close" type="button" aria-label="Close the pages list">&times;</button></div>
${side}
</nav>`;
}

export function shellFoot(_extra, up = '') {
  return `</div>
<footer class="foot" id="contribute"><div class="in">
<div class="foot-open"><div><strong>Built in the open under MIT</strong><p>Fork a repo, run a lab, or open a pull request. See <a href="${up}credits.html#help-us">credits</a> for where research help is needed.</p></div>
<div class="actions"><a class="cta" href="${up}docs/repos/index.html">Browse active repos (${activeRepos.length})</a><a class="cta ghost" href="https://github.com/avd-ops">GitHub Organization</a></div></div>
<div class="foot-meta"><span class="foot-links"><a href="${up}legal.html">Legal notice &amp; trademarks</a><a href="${up}privacy.html">Privacy</a></span>${CREDIT}</div>
</div></footer>
<button class="backdrop" type="button" tabindex="-1" aria-label="Close the pages list"></button>`;
}
