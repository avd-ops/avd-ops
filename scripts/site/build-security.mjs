// Builds site/security.html (https://avd-ops.dev/security.html) from site/data/security-review.json (contract C20)
// and site/data/threat-register.json (contract C38, avd-threat-register/v1), both SHA-256 locked copies from
// avd-toolkit (standards/). avd-toolkit/standards is the map and register; this page only presents them, so changes are made there and
// arrive here with a pin bump (site/data/security-review.lock.json, site/data/threat-register.lock.json).
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/build-security.mjs           # write site/security.html
//   node scripts/site/build-security.mjs --check   # fail if site/security.html is out of date (CI)
//   node scripts/site/build-security.mjs --bundle  # write single-file offline bundle to dist/avd-ops-security-review.html
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, existsSync, mkdirSync, realpathSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { applyShell } from './apply-shell.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const OUT = 'site/security.html';
const DEFAULT_BUNDLE = 'dist/avd-ops-security-review.html';
const SITE_URL = 'https://avd-ops.dev/';

const readJson = (rel) => JSON.parse(readFileSync(join(root, rel), 'utf8'));

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const isExternalHttp = (url) => /^https?:\/\//i.test(url);
const link = (url, text) => (
  isExternalHttp(url)
    ? `<a href="${esc(url)}" rel="noopener noreferrer">${text}</a>`
    : `<a href="${esc(url)}">${text}</a>`
);

// Fail-closed URL validator for external evidence links: enforces ^https://, <= 512 chars,
// no whitespace/control chars, and zero userinfo (@, username, password) in the authority.
export function validateHttpsNoUserinfoUrl(rawUrl, context = 'URL') {
  if (typeof rawUrl !== 'string' || rawUrl.length === 0) {
    throw new Error(`${context}: expected non-empty https:// URL string`);
  }
  if (rawUrl.length > 512) {
    throw new Error(`${context}: URL exceeds 512 characters (${rawUrl.length})`);
  }
  if (/[\s\x00-\x1f\x7f]/.test(rawUrl)) {
    throw new Error(`${context}: URL contains whitespace or control characters`);
  }
  if (!rawUrl.startsWith('https://')) {
    throw new Error(`${context}: URL must start with https://`);
  }
  const rest = rawUrl.slice('https://'.length);
  const authority = rest.split(/[/?#]/, 1)[0];
  if (!authority || authority.includes('@')) {
    throw new Error(`${context}: URL must not include userinfo (@) or empty host`);
  }
  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch (err) {
    throw new Error(`${context}: invalid URL (${err.message})`);
  }
  if (parsed.protocol !== 'https:' || parsed.username !== '' || parsed.password !== '' || !parsed.hostname) {
    throw new Error(`${context}: URL failed strict https:// without userinfo check`);
  }
  return rawUrl;
}

export function verifyLockedJson(rawBytes, lock, label = 'locked JSON') {
  if (!lock || typeof lock !== 'object') {
    throw new Error(`${label}: lockfile must be an object`);
  }
  if (!/^[0-9a-f]{40}$/.test(lock.commit)) {
    throw new Error(`${label}: commit must be a 40-char SHA, got ${JSON.stringify(lock.commit)}`);
  }
  if (!/^[0-9a-f]{64}$/.test(lock.sha256)) {
    throw new Error(`${label}: sha256 must be a 64-char hex digest`);
  }
  validateHttpsNoUserinfoUrl(lock.source, `${label}.source`);
  const actual = createHash('sha256').update(rawBytes).digest('hex');
  if (actual !== lock.sha256) {
    throw new Error(`${label}: SHA-256 mismatch (lock ${lock.sha256}, actual ${actual})`);
  }
  return actual;
}

function readLockedJson(dataRel, lockRel) {
  const rawBytes = readFileSync(join(root, dataRel));
  const lock = readJson(lockRel);
  verifyLockedJson(rawBytes, lock, lockRel);
  return { data: JSON.parse(rawBytes.toString('utf8')), lock };
}

// A value the page has no label for stops the build by name, rather than rendering "undefined".
const known = (table, key, what) => {
  if (!(key in table)) throw new Error(`security data: unknown ${what} ${JSON.stringify(key)}; teach build-security.mjs its label`);
  return table[key];
};

const KIND = { lesson: 'Lesson', run: 'Run record', test: 'Test', ci: 'CI job', code: 'Code', license: 'License', decision: 'Decision', doc: 'Doc' };
const CITE = { ref: 'references', obs: 'observations', gap: 'gaps' };
const STANDING = {
  run: ['Run', 'A real run showed it: a lesson or a run record is in the evidence.'],
  guarded: ['Guarded', 'A check in CI fails if it breaks.'],
  built: ['Built', 'It is in the code; no test or real run was found for it.'],
  designed: ['Designed', 'Written down only: a spec or a proposed decision, not built or not run.'],
};
const MATURITY = { proven: ['Proven', 's-built'], 'pre-beta': ['Pre-beta', 's-slice'], design: ['Design', 's-design'] };

const TR_LAYER = {
  'identity-broker': 'Identity & broker',
  'rdp-boundary': 'RDP boundary',
  'host-os-execution': 'Host OS execution',
  'fslogix-data': 'FSLogix & data',
  'control-plane-ai': 'Control plane & AI',
};
const CLOUD_PROFILES = [
  ['commercial', 'Commercial'],
  ['azure-usgov', 'Azure US Gov'],
  ['m365-gcch', 'M365 GCC High'],
  ['dod', 'DoD'],
];
const PARITY_CLASS = {
  Documented: 'tr-par-doc',
  Verified: 'tr-par-ver',
  Partial: 'tr-par-part',
  Unsupported: 'tr-par-unsup',
  Unknown: 'tr-par-unk',
  'N/A': 'tr-par-na',
};
const PROOF_META = {
  not_assessed: ['not_assessed', 'tr-pf-none'],
  static_verified: ['static_verified', 'tr-pf-static'],
  lab_verified: ['lab_verified', 'tr-pf-lab'],
};
const EV_TYPE = { cve: 'CVE', kev: 'KEV', msrc: 'MSRC', dart: 'DART', learn: 'Learn', 'upstream-pr': 'Upstream' };

const table = (head, rows) => `<div class="tbl"><table class="stacked">
<thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead>
<tbody>
${rows.map((cells) => `<tr${cells.id ? ` id="${cells.id}"` : ''}>${cells.map((c, i) => (i ? `<td data-label="${head[i]}">${c}</td>` : `<th scope="row">${c}</th>`)).join('')}</tr>`).join('\n')}
</tbody></table></div>`;
const row = (id, cells) => Object.assign(cells, { id });

function renderRefOrUrl(value, context) {
  if (/^https?:\/\//i.test(value)) {
    validateHttpsNoUserinfoUrl(value, context);
    const short = value.split('/').slice(-2).join('/') || value;
    return link(value, `<span class="mono">${esc(short)}</span>`);
  }
  return `<span class="mono">${esc(value)}</span>`;
}

function renderProofCell(proof, tid, cloudKey) {
  const [label, cls] = known(PROOF_META, proof.status, `proof status for ${tid}.${cloudKey}`);
  const parts = [`<span class="tr-pill ${cls} mono">${esc(label)}</span>`];
  if (proof.status === 'static_verified') {
    if (proof.ciRef) parts.push(`<span class="tr-pf-detail">CI: ${renderRefOrUrl(proof.ciRef, `${tid}.${cloudKey}.ciRef`)}</span>`);
    if (proof.testRef) parts.push(`<span class="tr-pf-detail">Test: ${renderRefOrUrl(proof.testRef, `${tid}.${cloudKey}.testRef`)}</span>`);
  } else if (proof.status === 'lab_verified') {
    if (proof.observationRef) parts.push(`<span class="tr-pf-detail">Obs: <span class="mono">${esc(proof.observationRef)}</span></span>`);
    if (typeof proof.sampleCount === 'number') parts.push(`<span class="tr-pf-detail">N=${esc(proof.sampleCount)}</span>`);
    if (proof.verifiedUtc) parts.push(`<span class="tr-pf-detail">${esc(proof.verifiedUtc.slice(0, 10))}</span>`);
  }
  return parts.join(' ');
}

function renderAssessBlock(assess) {
  const rows = [
    ['C11', assess.c11Paths],
    ['C34', assess.c34CheckIds],
    ['Maester', assess.maesterIds],
    ['PSRule', assess.psruleIds],
  ].filter(([, list]) => list && list.length > 0);
  if (!rows.length) return '<p class="tr-empty">None mapped.</p>';
  return `<dl class="tr-kv">${rows.map(([k, list]) => `<div><dt>${esc(k)}</dt><dd>${list.map((x) => `<span class="mono">${esc(x)}</span>`).join(', ')}</dd></div>`).join('')}</dl>`;
}

function renderContainBlock(contain) {
  const items = [
    ['L1', contain.l1],
    ['L2', contain.l2Playbook],
    ['L3', contain.l3Checklist],
    ['Local', contain.localCheck],
  ];
  return `<dl class="tr-kv">${items.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v ? `<span class="mono">${esc(v)}</span>` : '<span class="tr-none">none</span>'}</dd></div>`).join('')}</dl>`;
}

function renderThreatRegisterSection(threatRegister, threatLock) {
  const threatSub = threatLock.path && threatLock.path.includes('/') ? threatLock.path.slice(0, threatLock.path.lastIndexOf('/') + 1) : '';
  const threatBlob = (path) => `${threatLock.source}/blob/${threatLock.commit}/${path}`;
  const threatSubBlob = (path) => threatBlob(`${threatSub}${path}`);
  if (!/^[0-9a-f]{40}$/.test(threatLock.commit)) {
    throw new Error(`threat-register.lock.json: commit must be a 40-char SHA, got ${JSON.stringify(threatLock.commit)}`);
  }
  if (!/^[0-9a-f]{64}$/.test(threatLock.sha256)) {
    throw new Error(`threat-register.lock.json: sha256 must be a 64-char hex digest`);
  }

  const cards = threatRegister.threats.map((t) => {
    const layerLabel = known(TR_LAYER, t.layer, `threat layer for ${t.id}`);
    const evItems = t.evidenceLinks.map((ev) => {
      validateHttpsNoUserinfoUrl(ev.url, `${t.id} evidenceLinks[${ev.id}]`);
      const typeLabel = known(EV_TYPE, ev.type, `evidenceLink type for ${t.id}.${ev.id}`);
      return `<li><span class="mono">${esc(typeLabel)}</span>: ${link(ev.url, `<span class="mono">${esc(ev.id)}</span>`)} (${esc(ev.addedUtc.slice(0, 10))}) &mdash; ${esc(ev.summary)}</li>`;
    }).join('');

    const cloudRows = CLOUD_PROFILES.map(([key, label]) => {
      const parity = t.cloudParity[key];
      const parityCls = known(PARITY_CLASS, parity, `cloudParity for ${t.id}.${key}`);
      const proof = t.proofByCloud[key];
      return `<tr><th scope="row">${esc(label)}</th><td><span class="tr-pill ${parityCls} mono">${esc(parity)}</span></td><td>${renderProofCell(proof, t.id, key)}</td></tr>`;
    }).join('');

    const controlsHtml = t.controls.map((c) => (
      `<li><span class="mono">${esc(c.controlId)}</span> <span class="tr-ctrl-meta">(${esc(c.applicability)} · ${c.waivable ? 'waivable' : 'non-waivable'} · ${esc(c.enforcementPath)} · ${esc(c.enforcementState)} · ${c.defaultEnabled ? 'default on' : 'default off'})</span> &rarr; <span class="mono">${esc(c.targetRef)}</span></li>`
    )).join('');

    return `<article class="card tr-card" id="tr-${esc(t.id)}">
<header class="tr-head">
<span class="tr-id mono">${esc(t.id)}</span>
<h3>${esc(t.title)}</h3>
<div class="tr-badges">
<span class="chip">${esc(t.status)}</span>
<span class="chip">${esc(layerLabel)} (<span class="mono">${esc(t.layer)}</span>)</span>
${t.deprecated ? `<span class="chip">deprecated since ${esc(t.deprecated.since)}</span>` : ''}
</div>
</header>
<p class="tr-tags">Applies to: ${t.appliesTo.map((a) => `<span class="mono">${esc(a)}</span>`).join(', ')} &middot; MITRE ATT&amp;CK: ${t.mitreAttack.map((m) => `<span class="mono">${esc(m)}</span>`).join(', ')}${t.aztIds && t.aztIds.length ? ` &middot; AZT: ${t.aztIds.map((z) => `<span class="mono">${esc(z)}</span>`).join(', ')}` : ''}</p>
<div class="tr-grid">
<div class="tr-pane">
<h4>Cloud parity &amp; proof status</h4>
<table class="tr-cloud-tbl">
<thead><tr><th scope="col">Profile</th><th scope="col">cloudParity</th><th scope="col">proofByCloud</th></tr></thead>
<tbody>${cloudRows}</tbody>
</table>
<p class="note">Secret / Top Secret: ${esc(t.cloudParity.secretTopSecretNote)}.</p>
</div>
<div class="tr-pane">
<h4>Controls</h4>
<ul class="tr-list-compact">${controlsHtml}</ul>
<div class="tr-ac">
<div><h4>Assess</h4>${renderAssessBlock(t.assess)}</div>
<div><h4>Contain</h4>${renderContainBlock(t.contain)}</div>
</div>
</div>
</div>
<div class="tr-ev">
<h4>Evidence</h4>
<ul class="ev">${evItems}</ul>
</div>
</article>`;
  }).join('\n');

  return `<h2 id="threat-register">Threat register matrix</h2>
<p>Pinned snapshot of ${link(threatSubBlob('threat-register.yaml'), 'threat-register.yaml')} (<span class="mono">${esc(threatRegister.schema)}</span>) from avd-toolkit standards. Each cloud profile reports its own <span class="mono">cloudParity</span> and <span class="mono">proofByCloud</span> status independently: <span class="mono">not_assessed</span> and <span class="mono">static_verified</span> are never collapsed into <span class="mono">lab_verified</span>, and no headline pass percentage or score is fabricated. Any estate waiver rollup across C38 controls is aggregate-only (<span class="mono">activeWaiverCount</span> and <span class="mono">expiredWaiverCount</span>; never per-control weakness maps).</p>
<dl class="tr-meta card">
<div><dt>c38Version</dt><dd class="mono">${esc(threatRegister.version)}</dd></div>
<div><dt>updated</dt><dd class="mono">${esc(threatRegister.updated)}</dd></div>
<div><dt>Pinned commit</dt><dd>${link(threatBlob(threatLock.path), `<span class="mono">${esc(threatLock.commit)}</span>`)}</dd></div>
<div><dt>c38Sha256</dt><dd class="mono tr-hash">${esc(threatLock.sha256)}</dd></div>
<div><dt>Data &amp; schema</dt><dd>${link('data/threat-register.json', 'threat-register.json')} &middot; ${link(threatSubBlob('contracts/schemas/threat-register.schema.json'), 'threat-register.schema.json')}</dd></div>
</dl>
<div class="tr-list">
${cards}
</div>`;
}

export function buildSecurityHtml({
  map = readJson('site/data/security-review.json'),
  lock = readJson('site/data/security-review.lock.json'),
  threatRegister = readJson('site/data/threat-register.json'),
  threatLock = readJson('site/data/threat-register.lock.json'),
  familyRepos = new Set(readJson('repos.json').repos.map((r) => r.name).filter((n) => n !== 'avd-ops')),
} = {}) {
  if (!/^[0-9a-f]{40}$/.test(lock.commit)) {
    throw new Error(`security-review.lock.json: commit must be a 40-char SHA, got ${JSON.stringify(lock.commit)}`);
  }
  if (!/^[0-9a-f]{64}$/.test(lock.sha256)) {
    throw new Error(`security-review.lock.json: sha256 must be a 64-char hex digest`);
  }
  validateHttpsNoUserinfoUrl(lock.source, 'security-review.lock.json.source');
  validateHttpsNoUserinfoUrl(threatLock.source, 'threat-register.lock.json.source');
  validateHttpsNoUserinfoUrl(map.maturity.source.url, 'security-review.json maturity.source.url');

  const secSub = lock.path && lock.path.includes('/') ? lock.path.slice(0, lock.path.lastIndexOf('/') + 1) : '';
  const threatSub = threatLock.path && threatLock.path.includes('/') ? threatLock.path.slice(0, threatLock.path.lastIndexOf('/') + 1) : '';
  const assess = (path) => validateHttpsNoUserinfoUrl(`${lock.source}/blob/${lock.commit}/${secSub}${path}`, `security-review assess(${path})`);
  const repoLink = (r) => (familyRepos.has(r) ? `<a href="family/${r}.html">${r}</a>` : `<a href="index.html">${r}</a>`);
  const evUrl = (ev, ctx = 'evidence.url') => (ev.url ? validateHttpsNoUserinfoUrl(ev.url, ctx) : assess(ev.path));
  const evLabel = (ev) => {
    const [path, anchor] = ev.path.split('#');
    const file = path.split('/').pop();
    return `${known(KIND, ev.kind, 'evidence kind')}: <span class="mono">${esc(file)}${anchor && /^L\d/.test(anchor) ? `:${esc(anchor.slice(1))}` : ''}</span>`;
  };
  const evidence = (list, cid) => `<ul class="ev">${list.map((ev, idx) => `<li>${link(evUrl(ev, `claim ${cid} evidence[${idx}]`), evLabel(ev))}</li>`).join('')}</ul>`;
  const citeUrl = (c) => {
    const [kind, rest] = c.split(':');
    const [id, claim] = rest.split('#');
    return assess(`${known(CITE, kind, 'citation kind')}/${id}.${kind === 'gap' ? 'md' : 'yaml'}`) + (claim && kind === 'gap' ? `#${claim}` : '');
  };
  const standing = (s) => `<span class="standing st-${s}">${known(STANDING, s, 'standing')[0]}</span>`;

  const claims = new Map(map.areas.flatMap((a) => a.claims.map((c) => [c.id, c])));
  const ops = new Map(map.operator.map((o) => [o.id, o]));
  const ref = (id) => {
    if (claims.has(id)) return `<a href="#c-${id}">${esc(id)}</a>`;
    if (ops.has(id)) return `<a href="#o-${id}">${esc(id)}</a>`;
    return link(citeUrl(id), esc(id));
  };
  const refs = (ids) => `<span class="refs">${ids.map(ref).join(', ')}</span>`;
  const formal = map.threats.filter((t) => t.formal !== 'none').map((t) => t.repo);
  const counts = Object.fromEntries(Object.keys(STANDING).map((s) => [s, [...claims.values()].filter((c) => c.standing === s).length]));

  const threatMatrixHtml = renderThreatRegisterSection(threatRegister, threatLock);

  const content = `<p class="eyebrow kicker">Security review</p>
<h1>What a security reviewer needs, in one map.</h1>
<p class="lede">Approving an Azure Virtual Desktop deployment built with the avd-ops repos? This page lists what each repo does for security, links the file that does it or proves it at a pinned commit, and says how strong that proof is, what you still own, and what is missing.</p>
<p>It is a map, not a copy and not an audit: every line points at the repo that holds the detail. The map itself lives in avd-toolkit standards (${link(assess('security-review.yaml'), 'security-review.yaml')}), and this page renders it at commit <span class="mono">${esc(lock.commit.slice(0, 7))}</span>, checked ${esc(map.checked)}. Nothing here is a security audit, a compliance attestation or a penetration test.</p>

<h2 id="maturity">How far each repo has been proven</h2>
<p>The owner's call, recorded in the ${link(map.maturity.source.url, 'roadmap spec')}. A claim below never makes its repo more proven than this.</p>
<div class="maturity">${Object.entries(map.maturity.repos).map(([r, m]) => `<div class="card"><b>${repoLink(r)}</b><span class="status ${known(MATURITY, m, 'maturity')[1]}">${MATURITY[m][0]}</span></div>`).join('')}</div>

<h2 id="standing">How strong the evidence is</h2>
<p>Each claim carries one standing, the strongest its evidence supports. Of ${claims.size} claims: ${Object.entries(counts).map(([s, n]) => `${n} ${STANDING[s][0].toLowerCase()}`).join(', ')}.</p>
<dl class="legend">${Object.entries(STANDING).map(([s, [, means]]) => `<div><dt>${standing(s)}</dt><dd>${esc(means)}</dd></div>`).join('')}</dl>

<h2 id="checklist">The reviewer's questions</h2>
<p>Each question is answered by the claims and the operator decisions it links.</p>
<ol class="checklist">
${map.checklist.map((q) => `<li id="q-${q.id}"><strong>${esc(q.ask)}</strong> ${refs(q.see)}</li>`).join('\n')}
</ol>

${map.areas.map((a) => `<h2 id="${a.id}">${esc(a.title)}</h2>
<p class="pillars">Standards: ${a.pillars.map((p) => `<span class="chip">${esc(p)}</span>`).join(' ')} in ${link(assess('pillars.yaml'), 'the avd-toolkit standards pillars')}.</p>
${table(['Claim', 'Repo', 'Standing', 'Evidence'], a.claims.map((c) => row(`c-${c.id}`, [
  `${esc(c.says)}${c.note ? `<span class="note">${esc(c.note)}</span>` : ''}`,
  repoLink(c.repo),
  standing(c.standing),
  evidence(c.evidence, c.id),
])))}`).join('\n')}

<h2 id="operator">What you still decide and own</h2>
<p>The repos make these choices visible; they don't make them for you. Microsoft's half of the shared responsibility is in the ${link(citeUrl('ref:avd-security-guide'), 'AVD security guide')}.</p>
${table(['Decision', 'See'], map.operator.map((o) => row(`o-${o.id}`, [esc(o.says), refs(o.see)])))}

<h2 id="threats">What each repo can touch</h2>
<p>A short summary per repo, not a formal threat model. ${formal.length ? `A formal review exists for ${formal.map(repoLink).join(', ')}; the others have none yet.` : 'No repo has a formal review yet.'} For the unified three-plane ecosystem threat model (maintainers, adopters, and tooling-to-estate seams, including agentic threats), see the ${link('docs/concepts/ecosystem-threat-model.html', 'published overview')} and the canonical spec at ${link('https://github.com/avd-ops/avd-ops/blob/main/docs/ecosystem-threat-model.md', 'docs/ecosystem-threat-model.md')}.</p>
<div class="credit-cards">
${map.threats.map((t) => `<div class="card"><h3>${repoLink(t.repo)}</h3><p>${esc(t.touches)}</p><p><b>Risks:</b> ${t.risks.map(esc).join('; ')}.</p><p><b>Limited by:</b> ${refs(t.limits)}</p>${t.formal === 'none' ? '<p class="note">No formal threat model yet.</p>' : `<p>${link(validateHttpsNoUserinfoUrl(t.formal.url, `threat ${t.repo} formal.url`), 'Red team review')}</p>`}</div>`).join('\n')}
</div>

${threatMatrixHtml}

<h2 id="standards">The standards</h2>
<p>To judge an estate rather than the tools, use the avd-toolkit standards ${link(assess(map.standards.method), 'security method')} and ${link(citeUrl(map.standards.scope), 'its scope')}, the pillars ${map.standards.pillars.map((p) => `<span class="chip">${esc(p)}</span>`).join(' ')}, and these pinned Microsoft sources: ${map.standards.references.map((r) => link(citeUrl(r), esc(r.slice(4)))).join(', ')}.</p>

<h2 id="gaps">What the review found missing</h2>
<p>Gaps the map found, each for the repos named to fix${map.gaps.some((g) => g.issue) ? '; an issue link means one is open' : ''}.</p>
${table(['Gap', 'Repos'], map.gaps.map((g) => row(`g-${g.id}`, [`${esc(g.says)}${g.issue ? ` ${link(validateHttpsNoUserinfoUrl(g.issue, `gap ${g.id} issue`), 'Issue')}` : ''}`, g.repos.map(repoLink).join(', ')])))}

<h2 id="report">Reporting a vulnerability</h2>
<p>Privately, through <strong>Report a vulnerability</strong> on the affected repo's Security tab. ${(() => { const g = map.gaps.find((x) => x.id === 'security-policy'); return g ? `Where a repo has no security policy yet (${g.repos.map(repoLink).join(', ')}) and the button isn't there, open an issue that asks for a private contact and holds no details.` : 'Each repo\'s <span class="mono">SECURITY.md</span> says how.'; })()} Never put secrets, IDs, names or estate data in a public issue.</p>

<h2 id="data">The map as data</h2>
<p>For tools: ${link('data/security-review.json', 'security-review.json')} (<span class="mono">${esc(map.schema)}</span>), byte-identical to avd-toolkit standards at <span class="mono">${esc(lock.commit.slice(0, 7))}</span>, with its ${link(assess('contracts/schemas/assess-security-review.schema.json'), 'schema')}; and ${link('data/threat-register.json', 'threat-register.json')} (<span class="mono">${esc(threatRegister.schema)}</span>, v${esc(threatRegister.version)}), byte-identical to avd-toolkit standards at <span class="mono">${esc(threatLock.commit.slice(0, 7))}</span>.</p>`;

  return applyShell(`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Security review | avd-ops</title>
<meta name="description" content="The map a security reviewer needs to approve deploying Azure Virtual Desktop with the avd-ops repos: what each repo does, the pinned evidence, what you still own and the gaps.">
<!-- shell:head --><!-- /shell:head -->
</head>
<body class="shell">
<!-- Generated by scripts/site/build-security.mjs from site/data/security-review.json and site/data/threat-register.json. Do not edit; change the map or register in avd-toolkit/standards and bump the pin. -->
<!-- shell:top --><!-- /shell:top -->
<main id="main" class="security">
${content}
<p class="built">This page is built from avd-toolkit standards' ${link(assess('security-review.yaml'), 'security review map')} and ${link(`${threatLock.source}/blob/${threatLock.commit}/${threatSub}threat-register.yaml`, 'threat register')}. Something wrong or missing? Open an issue or a pull request in ${link(`${lock.source}/issues`, 'avd-toolkit')}.</p>
</main>
<!-- shell:foot --><!-- /shell:foot -->
</body>
</html>
`, 'security.html');
}

function buildBundle({ lock, threatRegister, threatLock, html }) {
  const asset = (f) => readFileSync(join(root, 'site/assets', f), 'utf8');
  const inlineScript = (code) => code.replace(/<\/(script)/gi, '<\\/$1').replace(/<!--/g, '<\\!--');
  const dataUri = (f) => `data:image/svg+xml;base64,${Buffer.from(asset(f)).toString('base64')}`;
  const css = [
    asset('avd-ops.css').replace(/^@font-face\{[^\n]*\}\r?\n?/gm, '').trim(),
    asset('avd-ops-shell.css').trim(),
    asset('site.css').trim(),
  ].join('\n');
  const generatedUtc = new Date().toISOString();
  const builtDate = generatedUtc.slice(0, 10);
  const provenance = `<p class="note">Offline review bundle · built ${esc(builtDate)} · avd-toolkit commit <span class="mono">${esc(lock.commit.slice(0, 7))}</span> · generatedUtc <span class="mono">${esc(generatedUtc)}</span> · c38Version <span class="mono">${esc(threatRegister.version)}</span> · updated <span class="mono">${esc(threatRegister.updated)}</span> · c38Sha256 <span class="mono">${esc(threatLock.sha256)}</span> · opens from disk with no server or network requests.</p>`;
  return html
    .replace('<link rel="icon" href="assets/brand/favicon.svg" type="image/svg+xml">', () => `<link rel="icon" href="${dataUri('brand/favicon.svg')}" type="image/svg+xml">`)
    .replace('<link rel="stylesheet" href="assets/avd-ops.css">\n<link rel="stylesheet" href="assets/avd-ops-shell.css">\n<link rel="stylesheet" href="assets/site.css">', () => `<style>\n${css}\n</style>`)
    .replace('<script src="assets/theme.js"></script>', () => `<script>\n${inlineScript(asset('theme.js'))}\n</script>`)
    .replace('src="assets/brand/mark.svg"', () => `src="${dataUri('brand/mark.svg')}"`)
    .replace('<p class="eyebrow kicker">Security review</p>', () => `<p class="eyebrow kicker">Security review</p>\n${provenance}`)
    .replace(/<a\b([^>]*?)\bhref="([^"]+)"([^>]*)>/gi, (m, pre, href, post) => {
      if (/^(https?:|mailto:|data:|#)/i.test(href)) return m;
      const attrs = `${pre}href="${SITE_URL}${href}"${post}`;
      return /\brel=/i.test(attrs) ? `<a${attrs}>` : `<a${attrs} rel="noopener noreferrer">`;
    })
    .replace(/\bhref="([^"]+)"/g, (m, href) => (/^(https?:|mailto:|data:|#)/i.test(href) ? m : `href="${SITE_URL}${href}"`));
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const { data: map, lock } = readLockedJson('site/data/security-review.json', 'site/data/security-review.lock.json');
  const { data: threatRegister, lock: threatLock } = readLockedJson('site/data/threat-register.json', 'site/data/threat-register.lock.json');
  const html = buildSecurityHtml({ map, lock, threatRegister, threatLock });

  if (process.argv.includes('--bundle')) {
    const outIdx = process.argv.indexOf('--out');
    const bundlePath = outIdx !== -1 && process.argv[outIdx + 1]
      ? resolve(process.argv[outIdx + 1])
      : join(root, DEFAULT_BUNDLE);
    const bundled = buildBundle({ lock, threatRegister, threatLock, html });
    mkdirSync(dirname(bundlePath), { recursive: true });
    writeFileSync(bundlePath, bundled);
    console.log(`wrote ${bundlePath} (${Math.round(Buffer.byteLength(bundled) / 1024)} KB): offline single-file bundle`);
  } else if (process.argv.includes('--check')) {
    if (!existsSync(join(root, OUT)) || readFileSync(join(root, OUT), 'utf8') !== html) {
      console.error(`${OUT} is out of date; run node scripts/site/build-security.mjs`);
      process.exit(1);
    }
    console.log(`${OUT} is up to date`);
  } else {
    writeFileSync(join(root, OUT), html);
    console.log(`wrote ${OUT}`);
  }
}
