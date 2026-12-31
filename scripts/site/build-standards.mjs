// Builds the AVD Reference Atlas & standards library (https://avd-ops.dev/standards/) from site/data/standards/,
// a pinned copy of avd-toolkit's standards/ published files: index.json (contract C20: references, claims, observations, gaps),
// map.json (205 dimensions, 23 pillars, goldStandards, designTracks, designConstraints), endpoints.json (42 endpoints),
// routing.yaml (25 task/symptom routes), method.json (checks), contracts/fact-register.json, and methods/*.md.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/build-standards.mjs                                                   # write site/standards/ and site/data/library.json
//   node scripts/site/build-standards.mjs --check                                           # fail if any of them is out of date (CI)
//   node scripts/site/build-standards.mjs --pin <avd-toolkit> [--subdir standards] [--ref <sha>]  # copy files at ref/HEAD and lock them
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, rmSync, copyFileSync } from 'node:fs';
import { join, dirname, posix } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { marked } from 'marked';
import { applyShell } from './apply-shell.mjs';
import { parseRoutingYaml } from './routing-yaml.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const DATA = 'site/data/standards';
const LOCK = `${DATA}/standards.lock.json`;
const FILES = ['index.json', 'method.json', 'contracts/fact-register.json', 'map.json', 'endpoints.json', 'routing.yaml'];
// The security page renders another avd-toolkit standards/ file; one edition for the whole site, so --pin moves both.
const SECURITY = { file: 'security-review.json', to: 'site/data/security-review.json', lock: 'site/data/security-review.lock.json' };
const shaBuf = (buf) => createHash('sha256').update(buf).digest('hex');
const sha = (f) => shaBuf(readFileSync(f));

// --pin: take standards files at --ref <commit-ish> (via git show/ls-tree, read-only) or clean HEAD working tree.
const pinAt = process.argv.indexOf('--pin');
if (pinAt > -1) {
  const src = process.argv[pinAt + 1];
  if (!src || src.startsWith('--')) throw new Error('--pin needs the path of an avd-toolkit checkout');
  const refAt = process.argv.indexOf('--ref');
  const ref = refAt > -1 ? process.argv[refAt + 1] : null;
  if (refAt > -1 && (!ref || ref.startsWith('--'))) throw new Error('--ref needs a commit-ish');
  const subdirAt = process.argv.indexOf('--subdir');
  let subdir = subdirAt > -1 ? process.argv[subdirAt + 1] : null;
  if (subdirAt > -1 && (subdir === undefined || subdir.startsWith('--'))) throw new Error('--subdir needs a subdirectory path');

  const git = (...a) => execFileSync('git', ['-C', src, ...a], { encoding: 'utf8' }).trim();
  const gitBuf = (...a) => execFileSync('git', ['-C', src, ...a], { maxBuffer: 64 * 1024 * 1024 });

  if (ref) {
    const commit = git('rev-parse', '--verify', `${ref}^{commit}`);
    const date = git('log', '-1', '--format=%cd', '--date=short', commit);
    if (subdir === null) {
      try {
        git('cat-file', '-e', `${commit}:standards/index.json`);
        subdir = 'standards';
      } catch {
        subdir = '';
      }
    }
    const cleanSubdir = subdir.replace(/^\/+|\/+$/g, '');
    const subPrefix = cleanSubdir ? `${cleanSubdir}/` : '';
    const methods = git('ls-tree', '--name-only', commit, `${subPrefix}methods/`)
      .split(/\r?\n/)
      .filter((f) => f.endsWith('.md'))
      .map((f) => (subPrefix && f.startsWith(subPrefix) ? f.slice(subPrefix.length) : f))
      .sort();
    if (!methods.length) throw new Error(`${src}@${commit.slice(0, 7)}: ${subPrefix}methods/ has no .md files`);

    // Read and verify all required blobs before modifying site/data/.
    const blobs = new Map();
    for (const f of [...FILES, ...methods, SECURITY.file]) {
      try {
        blobs.set(f, gitBuf('show', `${commit}:${subPrefix}${f}`));
      } catch {
        throw new Error(`${src}@${commit.slice(0, 7)}: missing ${subPrefix}${f}; is it avd-toolkit?`);
      }
    }

    rmSync(join(root, DATA), { recursive: true, force: true });
    const files = {};
    for (const f of [...FILES, ...methods]) {
      const to = join(root, DATA, f.replace(/^contracts\//, ''));
      mkdirSync(dirname(to), { recursive: true });
      const buf = blobs.get(f);
      writeFileSync(to, buf);
      files[f] = shaBuf(buf);
    }
    const lock = {
      description: 'site/data/standards/ holds byte-identical copies of these avd-toolkit standards/ files at commit (contracts/fact-register.json is stored as fact-register.json); tests/standards.test.mjs checks every hash. To update, run node scripts/site/build-standards.mjs --pin <avd-toolkit checkout> [--subdir standards] [--ref <commit>], then node scripts/site/build-standards.mjs, in one PR.',
      source: 'https://github.com/avd-ops/avd-toolkit',
      subdir: cleanSubdir,
      commit,
      date,
      files,
    };
    writeFileSync(join(root, LOCK), `${JSON.stringify(lock, null, 2)}\n`);
    const secBuf = blobs.get(SECURITY.file);
    writeFileSync(join(root, SECURITY.to), secBuf);
    const sec = JSON.parse(readFileSync(join(root, SECURITY.lock), 'utf8'));
    writeFileSync(join(root, SECURITY.lock), `${JSON.stringify({ ...sec, source: lock.source, path: `${subPrefix}${SECURITY.file}`, commit: lock.commit, sha256: shaBuf(secBuf) }, null, 2)}\n`);
    console.log(`pinned avd-toolkit ${lock.commit.slice(0, 7)} from ref ${ref} (${Object.keys(files).length} files); now run node scripts/site/build-standards.mjs and node scripts/site/build-security.mjs`);
    process.exit(0);
  }

  if (subdir === null) subdir = existsSync(join(src, 'standards', 'index.json')) ? 'standards' : '';
  const cleanSubdir = subdir.replace(/^\/+|\/+$/g, '');
  const subPrefix = cleanSubdir ? `${cleanSubdir}/` : '';
  const srcRoot = cleanSubdir ? join(src, cleanSubdir) : src;
  if (!existsSync(join(srcRoot, 'index.json'))) throw new Error('--pin needs the path of an avd-toolkit checkout');
  if (git('status', '--porcelain')) throw new Error(`${src} has uncommitted changes; pin a clean commit or pass --ref <commit>`);
  for (const f of [...FILES, 'methods', SECURITY.file]) if (!existsSync(join(srcRoot, f))) throw new Error(`${srcRoot}: no ${f}; is it avd-toolkit?`);
  const methods = readdirSync(join(srcRoot, 'methods')).filter((f) => f.endsWith('.md')).sort().map((f) => `methods/${f}`);
  if (!methods.length) throw new Error(`${srcRoot}: methods/ has no .md files`);
  rmSync(join(root, DATA), { recursive: true, force: true });
  const files = {};
  for (const f of [...FILES, ...methods]) {
    const to = join(root, DATA, f.replace(/^contracts\//, ''));
    mkdirSync(dirname(to), { recursive: true });
    copyFileSync(join(srcRoot, f), to);
    files[f] = sha(to);
  }
  const lock = {
    description: 'site/data/standards/ holds byte-identical copies of these avd-toolkit standards/ files at commit (contracts/fact-register.json is stored as fact-register.json); tests/standards.test.mjs checks every hash. To update, run node scripts/site/build-standards.mjs --pin <avd-toolkit checkout> [--subdir standards] [--ref <commit>], then node scripts/site/build-standards.mjs, in one PR.',
    source: 'https://github.com/avd-ops/avd-toolkit',
    subdir: cleanSubdir,
    commit: git('rev-parse', 'HEAD'),
    date: git('log', '-1', '--format=%cd', '--date=short'),
    files,
  };
  writeFileSync(join(root, LOCK), `${JSON.stringify(lock, null, 2)}\n`);
  copyFileSync(join(srcRoot, SECURITY.file), join(root, SECURITY.to));
  const sec = JSON.parse(readFileSync(join(root, SECURITY.lock), 'utf8'));
  writeFileSync(join(root, SECURITY.lock), `${JSON.stringify({ ...sec, source: lock.source, path: `${subPrefix}${SECURITY.file}`, commit: lock.commit, sha256: sha(join(root, SECURITY.to)) }, null, 2)}\n`);
  console.log(`pinned avd-toolkit ${lock.commit.slice(0, 7)} (${Object.keys(files).length} files); now run node scripts/site/build-standards.mjs and node scripts/site/build-security.mjs`);
  process.exit(0);
}

const lock = JSON.parse(readFileSync(join(root, LOCK), 'utf8'));
const local = (f) => join(root, DATA, f.replace(/^contracts\//, ''));
const json = (f) => JSON.parse(readFileSync(local(f), 'utf8'));
const index = json('index.json');
const method = json('method.json');
const register = json('contracts/fact-register.json');
const mapData = json('map.json');
const endpointsData = json('endpoints.json');
const routing = parseRoutingYaml(readFileSync(local('routing.yaml'), 'utf8'));
const securityReview = existsSync(join(root, SECURITY.to)) ? JSON.parse(readFileSync(join(root, SECURITY.to), 'utf8')) : null;
const SHORT = lock.commit.slice(0, 7);
const SUB_DIR = lock.subdir ? String(lock.subdir).replace(/^\/+|\/+$/g, '') : '';
const SUB_PREFIX = SUB_DIR ? `${SUB_DIR}/` : '';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const xmlEsc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&apos;');
const assess = (path) => `${lock.source}/blob/${lock.commit}/${SUB_PREFIX}${path}`;
const assessTree = (sub = '') => `${lock.source}/tree/${lock.commit}${SUB_DIR ? `/${SUB_DIR}` : ''}${sub ? `/${sub}` : ''}`;
const assessCommits = (sub = '') => `${lock.source}/commits/${lock.commit}${SUB_DIR ? `/${SUB_DIR}` : ''}${sub ? `/${sub}` : ''}`;
const pinAssessUrl = (u) => String(u).replace(/^https:\/\/github\.com\/[^/]+\/avd-(?:assess|toolkit)\/(blob|tree|commits)\/[0-9a-f]{40}\/(?:standards\/)?/i, `${lock.source}/$1/${lock.commit}/${SUB_PREFIX}`);
const cite = (path, id) => `avd-toolkit@${SHORT}:${SUB_PREFIX}${path}${id ? `#${id}` : ''}`;
const known = (table, key, what) => {
  if (!(key in table)) throw new Error(`standards: unknown ${what} ${JSON.stringify(key)}; teach build-standards.mjs its label`);
  return table[key];
};
const uniq = (arr) => [...new Set(arr.filter(Boolean))];
const rfc822 = (dateStr) => new Date(`${dateStr}T00:00:00Z`).toUTCString();

// The records, by ID.
const refs = new Map(index.references.map((r) => [r.id, r]));
const obs = new Map(index.observations.map((o) => [o.id, o]));
const gaps = new Map(index.gaps.map((g) => [g.id, g]));
const facts = new Map(register.facts.map((f) => [f.id, f]));
const pillarsById = new Map(mapData.pillars.map((p) => [p.id, p]));
const validPillarIds = new Set(pillarsById.keys());
const dimsById = new Map(mapData.dimensions.map((d) => [d.id, d]));
const epListsById = new Map(endpointsData.lists.map((l) => [l.id, l]));
const methodIds = Object.keys(lock.files).filter((f) => f.startsWith('methods/')).map((f) => f.slice(8, -3));

// A citation token as avd-assess writes it: ref:<source>[#<claim>], obs:<id> or gap:<id>[#<anchor>].
const TOKEN = /`(ref|obs|gap):([A-Za-z0-9._-]+)(?:#([A-Za-z0-9.:_-]+))?`/g;
const INLINE_TOKEN = /\b(ref|obs|gap):([A-Za-z0-9._-]+)(?:#([A-Za-z0-9.:_-]+))?/g;
const resolve = (kind, id, claim, where) => {
  const table = { ref: refs, obs, gap: gaps }[kind];
  if (!table.has(id)) throw new Error(`${where}: ${kind}:${id} is not in avd-toolkit standards index.json at ${SHORT}`);
  if (kind === 'ref' && claim && !refs.get(id).claims.some((c) => c.id === claim)) throw new Error(`${where}: ref:${id}#${claim} names no claim of ${id}`);
};

// Who cites what: method pages (by reading them), observations and checks.
const citedBy = new Map(); // "source#claim" or "source" -> [{ id, title }]
const gapMethods = new Map(); // gapId -> [methodId]
const methods = methodIds.map((id) => {
  const md = readFileSync(local(`methods/${id}.md`), 'utf8');
  const title = (md.match(/^# (.+)$/m) || [, id])[1];
  const body = md.replace(/^[\s\S]*?^# .+\n+/m, '');
  for (const [, kind, ref, claim] of md.matchAll(TOKEN)) {
    resolve(kind, ref, claim, `methods/${id}.md`);
    if (kind === 'gap') {
      if (!gapMethods.has(ref)) gapMethods.set(ref, []);
      if (!gapMethods.get(ref).includes(id)) gapMethods.get(ref).push(id);
      continue;
    }
    if (kind !== 'ref') continue;
    const key = claim ? `${ref}#${claim}` : ref;
    if (!citedBy.has(key)) citedBy.set(key, []);
    if (!citedBy.get(key).some((m) => m.id === id)) citedBy.get(key).push({ id, title });
  }
  return { id, title, md, body };
});
const obsOn = new Map(); // "source#claim" or "source" -> [observation]
for (const o of index.observations) {
  const [, id, claim] = o.claim.match(/^ref:([^#]+)(?:#(.+))?$/) || [];
  if (!id) continue;
  resolve('ref', id, claim, `observations/${o.id}.yaml`);
  const key = claim ? `${id}#${claim}` : id;
  if (!obsOn.has(key)) obsOn.set(key, []);
  obsOn.get(key).push(o);
}
const checksOn = new Map(); // "source#claim" -> [check]
for (const c of method.checks) for (const cl of c.claims) {
  const m = cl.match(/^ref:([^#]+)#(.+)$/);
  if (!m) continue;
  const key = `${m[1]}#${m[2]}`;
  if (!checksOn.has(key)) checksOn.set(key, []);
  checksOn.get(key).push(c);
}

// Epistemology axes & states.
const VERDICT = { agrees: 'agrees', extends: 'extends', 'not-yet-tested': 'not yet tested', disagrees: 'disagrees' };
const EVIDENCE_KIND = { design: 'design', operational: 'operational', measured: 'measured', none: 'untested' };
const REPLICATION = { none: 'none', single: 'single', replicated: 'replicated', 'multi-estate': 'multi-estate' };
const KIND = { published: 'published', guidance: 'guidance', prior: 'prior estimate' };
const BASELINE_STANDING = { published: 'published', guidance: 'guidance', prior: 'prior estimate', owned: 'owned', gap: 'gap' };
const EP_VERDICT = { required: 'required', optional: 'optional', informational: 'informational', recommended: 'recommended' };
const SEVERITY = { critical: 'critical', high: 'high', medium: 'medium', low: 'low', info: 'info' };
const GOLD_STANDING = { gold: 'gold', candidate: 'candidate', baseline: 'baseline', prior: 'prior', deprecated: 'deprecated', retired: 'retired' };
const PLANE_LABEL = { azure: 'Azure', entra: 'Entra ID', intune: 'Intune', m365: 'Microsoft 365', 'power-platform': 'Power Platform' };
const CLOUD_LABEL = { commercial: 'Azure Commercial', usgov: 'Azure Government' };
const TRACK_LABEL = { 'near-zero': 'Near-Zero', e5: 'E5', e7: 'E7 Frontier', enterprise: 'Enterprise' };
const STANDING_LABEL = {
  validated: 'Validated',
  observed: 'Observed',
  disputed: 'Disputed',
  gap: 'Gap',
  implemented: 'Implemented (IaC)',
  measurable: 'Measurable',
  'help-wanted': 'Help wanted',
  mapped: 'Mapped',
};

const obsAxes = (o) => {
  if (o.evidenceKind && o.replication && o.evidenceKind in EVIDENCE_KIND && o.replication in REPLICATION) {
    return { evidenceKind: o.evidenceKind, replication: o.replication };
  }
  if (o.verdict === 'not-yet-tested') return { evidenceKind: 'none', replication: 'none' };
  const evs = (o.evidence || []).map(String);
  if (evs.some((u) => /\/evidence\/(?:[^/]+\/)?bm-[0-9]{8}-[a-z0-9-]+\.json$|\/(?:run-records\/[^/]+|run\.json)$/.test(u))) {
    return { evidenceKind: 'measured', replication: 'single' };
  }
  if (evs.some((u) => /lessons\//.test(u))) return { evidenceKind: 'operational', replication: 'single' };
  return { evidenceKind: 'design', replication: 'none' };
};

const isCheckMeasurable = (c) => c.facts.length > 0 && c.facts.every((f) => facts.get(f)?.status === 'built');

const stateOf = (source, claim) => {
  const key = `${source}#${claim}`;
  const checks = checksOn.get(key) || [];
  const os = obsOn.get(key) || [];
  const pos = os.filter((o) => (o.verdict === 'agrees' || o.verdict === 'extends') && o.evidence?.length);
  return {
    mapped: true,
    measurable: checks.some(isCheckMeasurable),
    implemented: pos.some((o) => obsAxes(o).evidenceKind === 'design'),
    observed: pos.some((o) => {
      const a = obsAxes(o);
      return a.evidenceKind === 'operational' || (a.evidenceKind === 'measured' && a.replication === 'single');
    }),
    validated: pos.some((o) => {
      const a = obsAxes(o);
      return a.evidenceKind === 'measured' && (a.replication === 'replicated' || a.replication === 'multi-estate');
    }),
    disputed: os.some((o) => o.verdict === 'disagrees'),
    helpWanted: os.some((o) => o.verdict === 'not-yet-tested'),
  };
};

// Deterministic facet derivation (matching site/assets/standards-core.js 1:1).
const WAF_TO_PILLAR = { cost: 'finops', security: 'security-posture', reliability: 'reliability', performance: 'capacity', operations: 'monitoring' };
const METHOD_TO_PILLAR = {
  'use-cases': 'use-cases',
  'targets-benchmarks': 'capacity',
  'baseline-profile': 'capacity',
  'tune-rightsize': 'capacity',
  'sample-check': 'ux-measurement',
  security: 'security-posture',
  finops: 'finops',
  'design-tracks': 'finops',
  reliability: 'reliability',
  remediation: 'review-plan',
  assessment: 'review-plan',
  scoring: 'review-plan',
  diagnostics: 'diagnostics',
  intune: 'intune',
  entra: 'identity',
  network: 'networking-azure',
  'remote-protocols': 'protocol',
  m365: 'app-delivery',
  'desktop-devops': 'app-delivery',
  'power-platform': 'governance',
  collection: 'monitoring',
};
const AREA_TO_PILLAR = { benchmarks: 'capacity', collection: 'monitoring', scoring: 'review-plan', assessment: 'governance' };
const METHOD_TO_PLANE = { entra: 'entra', intune: 'intune', m365: 'm365', 'power-platform': 'power-platform' };

const RE_M365 = /\b(?:m365|onedrive|teams|office)\b/i;
const RE_TRACK = {
  'near-zero': /\b(?:near-zero|lasr|autoscale|startvmonconnect|ephemeral|f3|f1|floor)\b/i,
  e5: /\b(?:e5|mde-p2|mdca|purview|entra-p2|sentinel-e5|security-copilot)\b/i,
  e7: /\b(?:e7|frontier|gsa|agent-365|entra-suite|copilot-sam)\b/i,
  enterprise: /\b(?:enterprise|private-link|private-endpoint|firewall|hub|anf|sentinel|multi-region|cleanroom)\b/i,
};
const ALL_TRACKS = ['near-zero', 'e5', 'e7', 'enterprise'];

function buildClaimTracksMap(map) {
  const ct = new Map();
  const add = (cl, t) => {
    if (!ct.has(cl)) ct.set(cl, new Set());
    ct.get(cl).add(t);
  };
  for (const q of map.designTracks?.quadrants || []) {
    const ts = [];
    if (q.licenseTier === 'floor') ts.push('near-zero');
    if (q.licenseTier === 'e5') ts.push('e5');
    if (q.infraPosture === 'near-zero') ts.push('near-zero');
    if (q.infraPosture === 'enterprise') ts.push('enterprise');
    if ((q.claims || []).some((c) => c.includes('e7'))) ts.push('e7');
    for (const cl of q.claims || []) for (const t of ts) add(cl, t);
  }
  for (const tr of map.designTracks?.traps || []) {
    for (const [t, re] of Object.entries(RE_TRACK)) {
      if (re.test(`${tr.id} ${tr.rule}`)) for (const cl of tr.claims || []) add(cl, t);
    }
  }
  for (const ec of map.designTracks?.e5Controls || []) {
    for (const cl of ec.claims || []) if (ec.tier) add(cl, ec.tier);
  }
  for (const rule of map.designConstraints?.rules || []) {
    for (const [t, re] of Object.entries(RE_TRACK)) {
      if (re.test(`${rule.id} ${rule.summary}`)) for (const cl of rule.claims || []) add(cl, t);
    }
  }
  return ct;
}
const claimTrackHints = buildClaimTracksMap(mapData);

function tracksFromTextAndClaims(text, claimRefs = [], extra = []) {
  const s = new Set(extra);
  for (const [t, re] of Object.entries(RE_TRACK)) {
    if (re.test(text)) s.add(t);
  }
  for (const cl of claimRefs) {
    for (const t of claimTrackHints.get(cl) || []) s.add(t);
  }
  return ALL_TRACKS.filter((t) => s.has(t));
}

function standingsFromObs(obsList) {
  const s = new Set();
  for (const o of obsList) {
    if (o.verdict === 'disagrees') s.add('disputed');
    else if (o.verdict === 'not-yet-tested') s.add('help-wanted');
    else if (o.verdict === 'agrees' || o.verdict === 'extends') {
      const a = obsAxes(o);
      if (a.evidenceKind === 'measured' && (a.replication === 'replicated' || a.replication === 'multi-estate')) s.add('validated');
      else if (a.evidenceKind === 'operational' || (a.evidenceKind === 'measured' && a.replication === 'single')) s.add('observed');
      else s.add('implemented');
    }
  }
  return [...s];
}

function resolveDimensionChecks(d, checks) {
  const map = new Map(checks.map((c) => [c.id, c]));
  const out = [];
  const seen = new Set();
  const push = (c) => {
    if (c && !seen.has(c.id)) { seen.add(c.id); out.push(c); }
  };
  for (const cid of d.home?.checks || []) push(map.get(cid));
  for (const c of checks) {
    if (d.home?.decision && (c.informs || []).includes(d.home.decision)) push(c);
  }
  const dimRefClaims = new Set((d.baseline?.claims || []).filter((cl) => cl.startsWith('ref:')));
  if (dimRefClaims.size) {
    for (const c of checks) {
      if ((c.claims || []).some((cl) => dimRefClaims.has(cl))) push(c);
    }
  }
  return out;
}

function resolveDimensionObservations(d) {
  const out = [];
  const seen = new Set();
  const push = (o) => {
    if (o && !seen.has(o.id)) { seen.add(o.id); out.push(o); }
  };
  for (const token of d.observations || []) {
    push(obs.get(token.replace(/^obs:/, '')));
  }
  for (const cl of d.baseline?.claims || []) {
    const m = cl.match(/^ref:([^#]+)(?:#(.+))?$/);
    if (!m) continue;
    for (const o of obsOn.get(`${m[1]}#${m[2]}`) || []) push(o);
  }
  return out;
}

// Precompute reference pillars from raw r.pillars, referencing dimensions, checks, citedBy methods, or areas.
const refDimPillars = new Map();
for (const d of mapData.dimensions) {
  for (const cl of d.baseline?.claims || []) {
    const m = cl.match(/^ref:([^#]+)/);
    if (!m) continue;
    if (!refDimPillars.has(m[1])) refDimPillars.set(m[1], []);
    if (!refDimPillars.get(m[1]).includes(d.pillar)) refDimPillars.get(m[1]).push(d.pillar);
  }
}
const refCheckPillars = new Map();
for (const c of method.checks) {
  const wp = WAF_TO_PILLAR[c.pillar];
  if (!wp) continue;
  for (const cl of c.claims || []) {
    const m = cl.match(/^ref:([^#]+)/);
    if (!m) continue;
    if (!refCheckPillars.has(m[1])) refCheckPillars.set(m[1], []);
    if (!refCheckPillars.get(m[1]).includes(wp)) refCheckPillars.get(m[1]).push(wp);
  }
}
function resolveRefPillars(r) {
  const explicit = (r.pillars || []).filter((p) => validPillarIds.has(p));
  if (explicit.length) return uniq(explicit);
  const fromDims = refDimPillars.get(r.id) || [];
  if (fromDims.length) return uniq(fromDims);
  const fromChecks = refCheckPillars.get(r.id) || [];
  if (fromChecks.length) return uniq(fromChecks);
  const fromMethods = [];
  for (const c of r.claims) {
    for (const m of citedBy.get(`${r.id}#${c.id}`) || []) {
      if (METHOD_TO_PILLAR[m.id]) fromMethods.push(METHOD_TO_PILLAR[m.id]);
    }
  }
  for (const m of citedBy.get(r.id) || []) {
    if (METHOD_TO_PILLAR[m.id]) fromMethods.push(METHOD_TO_PILLAR[m.id]);
  }
  if (fromMethods.length) return uniq(fromMethods);
  const fromAreas = (r.areas || []).map((a) => AREA_TO_PILLAR[a]).filter(Boolean);
  return fromAreas.length ? uniq(fromAreas) : ['governance'];
}

const refPillarsMap = new Map(index.references.map((r) => [r.id, resolveRefPillars(r)]));
const learnUpdatedAt = (r) => r.pin.match(/updated_at (\d{4}-\d{2}-\d{2})/)?.[1] || null;
const refClouds = (r) => (Array.isArray(r.clouds) && r.clouds.length ? uniq(r.clouds) : ['commercial']);
const claimClouds = (r, c) => (Array.isArray(c.clouds) && c.clouds.length ? uniq(c.clouds) : refClouds(r));

function planesFromPillarFallback(pillars, text) {
  const planes = new Set();
  for (const p of pillars) {
    if (p === 'identity') planes.add('entra');
    else if (p === 'intune') planes.add('intune');
    else if (p === 'app-delivery') {
      planes.add(RE_M365.test(text) ? 'm365' : 'azure');
    } else planes.add('azure');
  }
  return planes.size ? [...planes] : ['azure'];
}

function claimPlanes(r, c, rPillars) {
  const planes = new Set();
  const key = `${r.id}#${c.id}`;
  for (const chk of checksOn.get(key) || []) planes.add(chk.plane);
  for (const m of citedBy.get(key) || []) if (METHOD_TO_PLANE[m.id]) planes.add(METHOD_TO_PLANE[m.id]);
  for (const m of citedBy.get(r.id) || []) if (METHOD_TO_PLANE[m.id]) planes.add(METHOD_TO_PLANE[m.id]);
  if (!planes.size) {
    for (const pl of planesFromPillarFallback(rPillars, `${r.id} ${c.id} ${c.says}`)) planes.add(pl);
  }
  return [...planes];
}

function claimStandings(s) {
  const out = [];
  if (s.validated) out.push('validated');
  if (s.observed) out.push('observed');
  if (s.disputed) out.push('disputed');
  if (s.implemented) out.push('implemented');
  if (s.measurable) out.push('measurable');
  if (s.helpWanted) out.push('help-wanted');
  if (s.mapped) out.push('mapped');
  return out;
}

// How a source reads in a reference list: who published it, where, and which version we read.
function publisher(r) {
  const u = new URL(r.url);
  if (u.hostname === 'learn.microsoft.com') return 'Microsoft Learn';
  if (u.hostname === 'github.com') return `GitHub, ${u.pathname.split('/').slice(1, 3).join('/')}`;
  return u.hostname.replace(/^www\./, '');
}
function pinText(r) {
  const learn = r.pin.match(/git_commit_id ([0-9a-f]{7,40}), updated_at (\d{4}-\d{2}-\d{2})/);
  if (learn) return `git_commit_id <span class="mono">${learn[1].slice(0, 7)}</span>, updated ${learn[2]}`;
  const gh = r.pin.match(/^https:\/\/github\.com\/[^/]+\/[^/]+\/(?:blob|tree|commit)\/([0-9a-f]{40})/);
  if (gh) return `commit <a class="mono" href="${esc(r.pin)}">${gh[1].slice(0, 7)}</a>`;
  return esc(r.pin);
}
const isLearn = (r) => /git_commit_id/.test(r.pin);
const entry = (r) => `${esc(publisher(r))}. <cite>${esc(r.title)}</cite>. Pinned at ${pinText(r)}; read ${esc(r.read)}.`;

// 1-click GitHub issue URL builder (< 2,000 chars, pinned Edition only).
function issueUrl(kind, targetId, meta = {}) {
  const params = new URLSearchParams();
  const refLine = meta.refLine ? `${meta.refLine}\n` : '';
  const safety = '<!-- Keep public-safe: never include tenant IDs, subscription IDs, domains, IPs, emails, or secrets. -->';
  if (kind === 'drift') {
    params.set('labels', 'drift');
    params.set('title', `Drift: ${targetId}`);
    params.set('body', `Target: ${targetId}\nEdition: avd-toolkit@${SHORT}\n${refLine}What changed or drifted:\n\n${safety}`);
  } else if (kind === 'obs') {
    params.set('labels', 'evidence');
    params.set('title', `Observation: ${targetId}`);
    params.set('body', `Claim/Target: ${targetId}\nVerdict: agrees | extends | disagrees\nEvidenceKind: design | operational | measured\nReplication: none | single | replicated\nEdition: avd-toolkit@${SHORT}\n${refLine}Summary of what your lab or run showed:\n\n${safety}`);
  } else if (kind === 'gap') {
    params.set('labels', 'gap');
    params.set('title', `Gap: ${targetId}`);
    params.set('body', `Target: ${targetId}\nEdition: avd-toolkit@${SHORT}\n${refLine}What is missing:\n\n${safety}`);
  } else {
    throw new Error(`unknown issue kind: ${kind}`);
  }
  const url = `${lock.source}/issues/new?${params.toString()}`;
  if (url.length >= 2000) throw new Error(`issue URL exceeded 2000 chars (${url.length}) for ${targetId}`);
  return url;
}

const issueLinks = (targetId, meta = {}) => `<span class="contrib-links"><a href="${esc(issueUrl('drift', targetId, meta))}">Report drift</a> &middot; <a href="${esc(issueUrl('obs', targetId, meta))}">Add lab observation</a> &middot; <a href="${esc(issueUrl('gap', targetId, meta))}">Flag a gap</a></span>`;

function resolveInlineTokens(text, where, relPrefix = '') {
  let out = '';
  let last = 0;
  for (const m of String(text).matchAll(INLINE_TOKEN)) {
    out += esc(text.slice(last, m.index));
    const [full, kind, id, claim] = m;
    resolve(kind, id, claim, where);
    if (kind === 'ref') {
      out += `<a href="${relPrefix}sources/${esc(id)}.html${claim ? `#${esc(claim)}` : ''}">${esc(full)}</a>`;
    } else if (kind === 'obs') {
      out += `<a href="${relPrefix}field-reality.html#obs-${esc(id)}">${esc(full)}</a>`;
    } else {
      out += `<a href="${esc(assess(`gaps/${id}.md`) + (claim ? `#${claim}` : ''))}">${esc(full)}</a>`;
    }
    last = m.index + full.length;
  }
  out += esc(text.slice(last));
  return out;
}

function linkToken(token, where, relPrefix = '') {
  const m = String(token).match(/^(ref|obs|gap):([A-Za-z0-9._-]+)(?:#([A-Za-z0-9.:_-]+))?$/);
  if (!m) return esc(token);
  const [, kind, id, anchor] = m;
  resolve(kind, id, anchor, where);
  if (kind === 'ref') return `<a href="${relPrefix}sources/${esc(id)}.html${anchor ? `#${esc(anchor)}` : ''}">${esc(token)}</a>`;
  if (kind === 'obs') return `<a href="${relPrefix}field-reality.html#obs-${esc(id)}">${esc(token)}</a>`;
  return `<a href="${esc(assess(`gaps/${id}.md`) + (anchor ? `#${anchor}` : ''))}">${esc(token)}</a>`;
}

// Markdown from avd-assess: citations become numbered references, links stay inside the library or go to
// avd-assess at the pinned commit, never a branch.
function render(m) {
  const order = []; const oOrder = []; const gOrder = [];
  const num = (list, id) => (list.includes(id) ? list.indexOf(id) : list.push(id) - 1) + 1;
  let md = m.body;
  md = md.replace(TOKEN, (_, kind, id, claim) => {
    if (kind === 'ref') {
      const n = num(order, id);
      const c = claim && refs.get(id).claims.find((x) => x.id === claim);
      return `<a class="cite" href="../sources/${id}.html${claim ? `#${esc(claim)}` : ''}"${c ? ` title="${esc(c.says)}"` : ''}>[${n}${claim ? `, ${esc(claim)}` : ''}]</a>`;
    }
    if (kind === 'obs') return `<a class="cite obs" href="#obs-${id}" title="${esc(obs.get(id).observed)}">[O${num(oOrder, id)}]</a>`;
    return `<a class="cite gap" href="#gap-${id}" title="Our own method: ${esc(gaps.get(id).title)}">[G${num(gOrder, id)}]</a>`;
  });
  const renderer = new marked.Renderer();
  renderer.link = function ({ href, title, tokens }) {
    let to = href;
    const [file, anchor] = href.split('#');
    if (/^(https?:|mailto:|#)/.test(href)) to = href;
    else if (methodIds.includes(file.replace(/^\.\//, '').replace(/\.md$/, '')) && file.endsWith('.md')) to = `${file.replace(/^\.\//, '').replace(/\.md$/, '.html')}${anchor ? `#${anchor}` : ''}`;
    else to = assess(posix.normalize(posix.join('methods', file))) + (anchor ? `#${anchor}` : '');
    return `<a href="${esc(to)}"${title ? ` title="${esc(title)}"` : ''}>${this.parser.parseInline(tokens)}</a>`;
  };
  const html = marked.parse(md, { renderer, gfm: true });
  const [lead, ...rest] = html.split(/(?=<h2)/);
  return { lead, body: rest.join(''), order, oOrder, gOrder };
}

const citeBox = (text, up = '../') => `<div class="card cite-box"><p class="eyebrow">Cite this</p><p class="cite-line"><code>${esc(text)}</code></p>
<p class="note">Cite a claim as <span class="mono">avd-toolkit@&lt;commit&gt;:standards/references/&lt;source&gt;.yaml#&lt;claim&gt;</span>. <a href="${up}how-to-cite.html">How to cite</a></p></div>`;
const edition = (up, file) => `<p class="edition">${file ? `<a class="mono" href="${esc(assess(file))}">${esc(file)}</a> &middot; ` : ''}Edition <a class="mono" href="${esc(assessTree())}">${SHORT}</a> of avd-toolkit standards, ${esc(lock.date)}. <a href="${up}changes.html">What changed</a></p>`;
const marks = (s) => `<span class="states" aria-label="Node state">${[
  ['mapped', s.mapped, 'A pinned source states it'],
  ['measurable', s.measurable, 'A check reads it from built facts'],
  ['validated', s.validated, 'Replicated empirical evidence backs it'],
].map(([t, on, why]) => `<span class="state${on ? ' on' : ''}" title="${why}">${on ? '&#10003;' : '&#9675;'} ${t}</span>`).join('')}${s.observed ? '<span class="kind" title="Observed in an operational case or single run; awaiting replication">observed (single)</span>' : ''}${s.implemented && !s.observed && !s.validated ? '<span class="kind" title="Adopted in IaC or configuration; not empirically measured">adopted in IaC</span>' : ''}${s.disputed ? '<span class="verdict v-disagrees">disputed by a run</span>' : ''}${s.helpWanted ? '<span class="verdict v-help">help wanted: not yet tested</span>' : ''}</span>`;
const verdict = (v) => `<span class="verdict v-${v}">${known(VERDICT, v, 'verdict')}</span>`;
const axesBadge = (o) => {
  const a = obsAxes(o);
  return `<span class="kind">${esc(known(EVIDENCE_KIND, a.evidenceKind, 'evidenceKind'))} / ${esc(known(REPLICATION, a.replication, 'replication'))}</span>`;
};

function page(path, title, description, main, extraHead = '') {
  return applyShell(`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${title === 'Standards library' ? 'Standards library | avd-ops' : `${esc(title)} | Standards library | avd-ops`}</title>
<meta name="description" content="${esc(description)}">
${extraHead}<!-- shell:head --><!-- /shell:head -->
</head>
<body class="shell">
<!-- Generated by scripts/site/build-standards.mjs from site/data/standards/ (avd-toolkit at ${SHORT}). Do not edit; change avd-toolkit/standards and bump the pin. -->
<!-- shell:top --><!-- /shell:top -->
<main id="main" class="standards">
${main}
<p class="built">Built from avd-toolkit standards at <a class="mono" href="${esc(assessTree())}">${SHORT}</a>. Something wrong or missing? Open an issue or a pull request in <a href="${esc(lock.source)}/issues">avd-toolkit</a>.</p>
</main>
<!-- shell:foot --><!-- /shell:foot -->
</body>
</html>
`, path);
}

// Build enriched library structures first so HTML pages & library.json share identical resolved facets/links.
const libReferences = index.references.map((s) => {
  const rPillars = refPillarsMap.get(s.id);
  const rClouds = refClouds(s);
  return {
    id: s.id,
    title: s.title,
    url: s.url,
    publisher: publisher(s),
    pin: s.pin,
    read: s.read,
    license: s.license,
    pillars: rPillars,
    clouds: rClouds,
    deprecated: s.deprecated || null,
    learnUpdatedAt: learnUpdatedAt(s),
    claims: s.claims.map((c) => {
      const state = stateOf(s.id, c.id);
      const by = (citedBy.get(`${s.id}#${c.id}`) || []).map((m) => m.id);
      const planes = claimPlanes(s, c, rPillars);
      const clouds = claimClouds(s, c);
      const tracks = tracksFromTextAndClaims(`${s.id} ${c.id} ${c.says}`, [`ref:${s.id}#${c.id}`]);
      return { id: c.id, says: c.says, kind: c.kind, state, citedBy: by, clouds, planes, tracks };
    }),
  };
});
const libRefById = new Map(libReferences.map((r) => [r.id, r]));
const libClaimByKey = new Map();
for (const r of libReferences) for (const c of r.claims) libClaimByKey.set(`ref:${r.id}#${c.id}`, { ref: r, claim: c });

const libObservations = index.observations.map((o) => {
  const a = obsAxes(o);
  const parent = libClaimByKey.get(o.claim) || (o.claim.startsWith('ref:') ? { ref: libRefById.get(o.claim.slice(4).split('#')[0]), claim: null } : null);
  const pillars = parent?.ref?.pillars?.length ? parent.ref.pillars : ['monitoring'];
  const clouds = Array.isArray(o.clouds) && o.clouds.length ? uniq(o.clouds) : (parent?.claim?.clouds || parent?.ref?.clouds || ['commercial']);
  const planes = parent?.claim?.planes?.length ? parent.claim.planes : planesFromPillarFallback(pillars, `${o.id} ${o.observed}`);
  const tracks = tracksFromTextAndClaims(`${o.id} ${o.claim} ${o.observed}`, [o.claim, `obs:${o.id}`]);
  return {
    id: o.id,
    claim: o.claim,
    verdict: o.verdict,
    evidenceKind: a.evidenceKind,
    replication: a.replication,
    date: o.date,
    evidence: o.evidence,
    observed: o.observed,
    clouds,
    pillars,
    planes,
    tracks,
  };
});
const libObsById = new Map(libObservations.map((o) => [o.id, o]));

const libChecks = method.checks.map((c) => {
  const claimEntries = c.claims.map((cl) => libClaimByKey.get(cl)).filter(Boolean);
  const linkedDims = mapData.dimensions.filter((d) => (d.home?.checks || []).includes(c.id) || (d.home?.decision && (c.informs || []).includes(d.home.decision)));
  const pillars = uniq([
    ...claimEntries.flatMap((e) => e.ref.pillars),
    ...linkedDims.map((d) => d.pillar),
  ]);
  if (!pillars.length && WAF_TO_PILLAR[c.pillar]) pillars.push(WAF_TO_PILLAR[c.pillar]);
  if (!pillars.length) pillars.push('monitoring');
  const clouds = uniq(claimEntries.flatMap((e) => e.claim.clouds));
  const finalClouds = clouds.length ? clouds : ['commercial'];
  const tracks = tracksFromTextAndClaims(`${c.id} ${c.title}`, c.claims);
  const standing = isCheckMeasurable(c) ? 'measurable' : 'mapped';
  return {
    id: c.id,
    title: c.title,
    claims: c.claims,
    facts: c.facts,
    plane: c.plane,
    pillar: c.pillar,
    pillars,
    severity: c.severity,
    informs: c.informs || [],
    remediation: c.remediation || null,
    clouds: finalClouds,
    tracks,
    standing,
  };
});
const libCheckById = new Map(libChecks.map((c) => [c.id, c]));

// Pre-resolve dimension facets strictly from (library, mapData) so standards-core.js achieves 1:1 parity.
const dimensionsFacets = {};
for (const d of mapData.dimensions) {
  const dChecks = resolveDimensionChecks(d, libChecks);
  const dObs = resolveDimensionObservations(d);
  const dClaims = d.baseline?.claims || [];
  const pillars = uniq([d.pillar]);
  const planeSet = new Set(dChecks.map((c) => c.plane));
  for (const cl of dClaims) {
    const entry = libClaimByKey.get(cl);
    if (!entry) continue;
    for (const m of entry.claim.citedBy || []) {
      if (METHOD_TO_PLANE[m]) planeSet.add(METHOD_TO_PLANE[m]);
    }
  }
  const planes = planeSet.size ? [...planeSet] : planesFromPillarFallback(pillars, `${d.id} ${d.title} ${d.decides}`);
  const clouds = uniq([
    ...dClaims.flatMap((cl) => libClaimByKey.get(cl)?.claim.clouds || []),
    ...dObs.flatMap((o) => libObsById.get(o.id)?.clouds || []),
  ]);
  const finalClouds = clouds.length ? clouds : ['commercial'];

  const standingSet = new Set();
  if (d.baseline?.standing === 'gap' || dClaims.some((x) => x.startsWith('gap:'))) standingSet.add('gap');
  for (const st of standingsFromObs(dObs)) standingSet.add(st);
  for (const cl of dClaims) {
    const st = libClaimByKey.get(cl)?.claim.state;
    if (!st) continue;
    if (st.observed) standingSet.add('observed');
    if (st.validated) standingSet.add('validated');
    if (st.implemented) standingSet.add('implemented');
  }
  if (d.landingZone?.length) standingSet.add('implemented');
  if (dChecks.some((c) => c.standing === 'measurable')) standingSet.add('measurable');
  if (dClaims.some((x) => x.startsWith('ref:'))) standingSet.add('mapped');

  const extraTracks = d.id.startsWith('finops.design-track-') ? ALL_TRACKS : [];
  const tracks = tracksFromTextAndClaims(
    `${d.id} ${d.title} ${d.decides} ${d.baseline?.says || ''} ${(d.landingZone || []).join(' ')} ${d.note || ''}`,
    dClaims,
    extraTracks,
  );

  dimensionsFacets[d.id] = {
    pillars,
    planes,
    clouds: finalClouds,
    standings: [...standingSet],
    tracks,
    checks: dChecks.map((c) => c.id),
    observations: dObs.map((o) => o.id),
  };
}

const libGaps = index.gaps.map((g) => {
  const token = `gap:${g.id}`;
  const refDims = mapData.dimensions.filter((d) => (d.baseline?.claims || []).includes(token));
  const mIds = gapMethods.get(g.id) || [];
  const pillars = uniq([
    ...refDims.map((d) => d.pillar),
    ...mIds.map((m) => METHOD_TO_PILLAR[m]).filter(Boolean),
  ]);
  if (!pillars.length) pillars.push('governance');
  const planes = uniq([
    ...refDims.flatMap((d) => dimensionsFacets[d.id]?.planes || []),
    ...mIds.map((m) => METHOD_TO_PLANE[m]).filter(Boolean),
  ]);
  const finalPlanes = planes.length ? planes : planesFromPillarFallback(pillars, `${g.id} ${g.title}`);
  const clouds = uniq(refDims.flatMap((d) => dimensionsFacets[d.id]?.clouds || []));
  const finalClouds = clouds.length ? clouds : ['commercial'];
  const tracks = g.id === 'design-tracks' ? [...ALL_TRACKS] : tracksFromTextAndClaims(`${g.id} ${g.title}`, [token]);
  return { id: g.id, title: g.title, pillars, planes: finalPlanes, clouds: finalClouds, tracks };
});

// Endpoint probe views lookup & enriched endpoints[].
const epCoverage = new Map();
for (const [viewName, view] of Object.entries(endpointsData.views || {})) {
  for (const eid of view.probe || []) {
    if (!epCoverage.has(eid)) epCoverage.set(eid, { probe: [], notTested: [] });
    epCoverage.get(eid).probe.push(viewName);
  }
  for (const eid of view.notTested || []) {
    if (!epCoverage.has(eid)) epCoverage.set(eid, { probe: [], notTested: [] });
    epCoverage.get(eid).notTested.push(viewName);
  }
}

const libEndpoints = endpointsData.endpoints.map((e) => {
  const list = epListsById.get(e.list);
  const dimId = list?.dimension || null;
  const dim = dimId ? dimsById.get(dimId) : null;
  const dimFacets = dimId ? dimensionsFacets[dimId] : null;
  const pillars = uniq([...(dim ? [dim.pillar] : []), 'endpoints']);
  const sourceClaim = e.source?.claim;
  const claimChecks = sourceClaim ? (checksOn.get(sourceClaim.replace(/^ref:/, '')) || []).map((c) => c.id) : [];
  const checkIds = uniq([...claimChecks, ...(dimFacets?.checks || [])]);
  const claimObs = sourceClaim ? (obsOn.get(sourceClaim.replace(/^ref:/, '')) || []).map((o) => o.id) : [];
  const obsIds = uniq([...claimObs, ...(dimFacets?.observations || [])]);
  const epObsObjs = obsIds.map((id) => obs.get(id)).filter(Boolean);
  const epCheckObjs = checkIds.map((id) => libCheckById.get(id)).filter(Boolean);
  const planes = uniq([...epCheckObjs.map((c) => c.plane), ...(dimFacets?.planes || ['azure'])]);
  const standings = uniq([
    'mapped',
    ...standingsFromObs(epObsObjs),
    ...(epCheckObjs.some((c) => c.standing === 'measurable') ? ['measurable'] : []),
  ]);
  const tracks = tracksFromTextAndClaims(
    `${e.id} ${e.host || ''} ${e.purpose} ${e.note || ''} ${e.serviceTag || ''}`,
    [sourceClaim, ...(dim?.baseline?.claims || [])].filter(Boolean),
  );
  return {
    id: e.id,
    list: e.list,
    kind: e.kind,
    host: e.host || null,
    protocol: e.protocol,
    port: e.port,
    purpose: e.purpose,
    verdict: e.verdict,
    probeFrom: e.probeFrom || [],
    serviceTag: e.serviceTag || null,
    note: e.note || null,
    source: e.source,
    dimension: dimId,
    pillars,
    planes,
    clouds: ['commercial'],
    standing: standings[0] || 'mapped',
    standings,
    tracks,
    checks: checkIds,
    observations: obsIds,
  };
});

const out = new Map(); // path under site/ -> text

// Method pages.
for (const m of methods) {
  const r = render(m);
  const used = r.order.map((id) => refs.get(id));
  const claimsCited = (id) => [...new Set([...m.md.matchAll(TOKEN)].filter(([, k, s, c]) => k === 'ref' && s === id && c).map(([, , , c]) => c))];
  out.set(`standards/methods/${m.id}.html`, page(`standards/methods/${m.id}.html`, m.title, `${m.title} from the avd-toolkit standards, with every citation numbered and linked to its pinned source.`, `<nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Standards library</a> / Methods</nav>
<h1>${esc(m.title)}</h1>
${edition('../', `methods/${m.id}.md`)}
<div class="abstract prose">${r.lead}</div>
<div class="article prose">${r.body}</div>
<h2 id="references">References</h2>
<ol class="refs">
${used.map((s, i) => { const cs = claimsCited(s.id); return `<li id="r-${s.id}"><span class="n">[${i + 1}]</span><span>${entry(s)}${cs.length ? ` Claims cited: ${cs.map((c) => `<a href="../sources/${s.id}.html#${esc(c)}">${esc(c)}</a>`).join(', ')}.` : ''} <a href="${esc(s.url)}">Source</a> &middot; <a href="../sources/${s.id}.html">Entry</a></span></li>`; }).join('\n')}
</ol>
${r.oOrder.length ? `<h2 id="observations">Our observations</h2>
<p>What our own runs showed about a cited claim. Evidence links are public and pinned.</p>
<ol class="refs">
${r.oOrder.map((id, i) => { const o = obs.get(id); const [, s, c] = o.claim.match(/^ref:([^#]+)(?:#(.+))?$/) || []; return `<li id="obs-${id}"><span class="n">[O${i + 1}]</span><span>${verdict(o.verdict)} ${axesBadge(o)} <a href="../field-reality.html#obs-${esc(id)}">${esc(id)}</a> (<a href="${esc(assess(`observations/${id}.yaml`))}">YAML</a>), on ${s ? `<a href="../sources/${s}.html${c ? `#${esc(c)}` : ''}">${esc(s)}${c ? `#${esc(c)}` : ''}</a>` : esc(o.claim)}, ${esc(o.date)}. ${esc(o.observed)}</span></li>`; }).join('\n')}
</ol>` : ''}
${r.gOrder.length ? `<h2 id="gaps">Our own method (gaps)</h2>
<p>Where no published source covers a step, avd-toolkit standards write the method and say what was searched and not found.</p>
<ol class="refs">
${r.gOrder.map((id, i) => `<li id="gap-${id}"><span class="n">[G${i + 1}]</span><span><a href="${esc(assess(`gaps/${id}.md`))}">${esc(id)}</a>: ${esc(gaps.get(id).title)}.</span></li>`).join('\n')}
</ol>` : ''}
${citeBox(cite(`methods/${m.id}.md`))}`));
}

// Source pages.
for (const s of index.references) {
  out.set(`standards/sources/${s.id}.html`, page(`standards/sources/${s.id}.html`, s.title, `${s.title}: the claims avd-toolkit standards take from it, in its own words, with the pin and read date.`, `<nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Standards library</a> / <a href="index.html">Sources</a></nav>
<h1>${esc(s.title)}</h1>
${edition('../', `references/${s.id}.yaml`)}
<p class="prose">${entry(s)} ${esc(s.license)}. We keep one line in our own words per claim and link the source; its text stays with its publisher.${s.notes ? ` ${esc(s.notes)}` : ''}</p>
${s.deprecated ? `<p class="note"><strong>Deprecated (${esc(s.deprecated.since)}):</strong> ${s.deprecated.replacedBy ? `Replaced by ${esc(s.deprecated.replacedBy)}.` : 'No direct replacement named.'}</p>` : ''}
<p class="actions"><a class="cta" href="${esc(s.url)}">Read the source</a></p>
<p class="note contrib-bar">${issueLinks(`ref:${s.id}`, { refLine: `Source: ${s.url}` })}</p>
${isLearn(s) ? '<p class="note">The Learn pin names the version we read; Microsoft does not publish that commit, so the pin is a record, not a readable copy. The live page may have changed since the read date.</p>' : ''}
<h2 id="claims">Claims (${s.claims.length})</h2>
${s.claims.map((c) => {
  const key = `${s.id}#${c.id}`;
  const by = citedBy.get(key) || [];
  const os = obsOn.get(key) || [];
  const cs = checksOn.get(key) || [];
  return `<section class="claim" id="${esc(c.id)}">
<p class="claim-head"><a class="mono" href="#${esc(c.id)}">#${esc(c.id)}</a> ${c.kind ? `<span class="kind">${esc(known(KIND, c.kind, 'claim kind'))}</span>` : ''}</p>
<p class="prose says">${esc(c.says)}</p>
${marks(stateOf(s.id, c.id))}
<p class="note">${by.length ? `Cited by ${by.map((m) => `<a href="../methods/${m.id}.html">${esc(m.title)}</a>`).join(', ')}.` : 'Not cited by a method yet.'}${cs.length ? ` Checks: ${cs.map((k) => `<a class="mono" href="${esc(assess('method.json'))}">${esc(k.id)}</a>`).join(', ')}.` : ''}${os.length ? ` Observations: ${os.map((o) => `${verdict(o.verdict)} ${axesBadge(o)} <a href="../field-reality.html#obs-${esc(o.id)}">${esc(o.id)}</a>`).join(', ')}.` : ''} Cite: <span class="mono">${esc(cite(`references/${s.id}.yaml`, c.id))}</span></p>
<p class="note contrib-bar">${issueLinks(`ref:${s.id}#${c.id}`, { refLine: `Source: ${s.url}` })}</p>
</section>`;
}).join('\n')}
${(citedBy.get(s.id) || []).length ? `<p class="note">The source as a whole is cited by ${citedBy.get(s.id).map((m) => `<a href="../methods/${m.id}.html">${esc(m.title)}</a>`).join(', ')}.</p>` : ''}
${citeBox(cite(`references/${s.id}.yaml`))}`));
}

// All sources, as a bibliography.
const claimCount = index.references.reduce((n, r) => n + r.claims.length, 0);
const sorted = [...index.references].sort((a, b) => a.title.localeCompare(b.title));
out.set('standards/sources/index.html', page('standards/sources/index.html', 'Sources', `Every source the avd-toolkit standards cite: ${index.references.length} pinned sources and ${claimCount} claims.`, `<nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Standards library</a> / Sources</nav>
<h1>Sources</h1>
${edition('../')}
<p class="lede">${index.references.length} published sources, each pinned to the version we read, with ${claimCount} claims taken from them in our own words. Sorted by title.</p>
<ol class="refs bib">
${sorted.map((s) => `<li><span>${entry(s)} <a href="${s.id}.html">${s.claims.length} claim${s.claims.length === 1 ? '' : 's'}</a></span></li>`).join('\n')}
</ol>`));

// How to cite.
const exRef = index.references.find((r) => r.claims.length);
const ex = [
  ['A claim from a source', 'avd-toolkit@&lt;commit&gt;:standards/references/&lt;source&gt;.yaml#&lt;claim&gt;', exRef && cite(`references/${exRef.id}.yaml`, exRef.claims[0].id)],
  ['An observation', 'avd-toolkit@&lt;commit&gt;:standards/observations/&lt;id&gt;.yaml', index.observations[0] && cite(`observations/${index.observations[0].id}.yaml`)],
  ['A gap (our own method)', 'avd-toolkit@&lt;commit&gt;:standards/gaps/&lt;id&gt;.md', index.gaps[0] && cite(`gaps/${index.gaps[0].id}.md`)],
  ['A check', 'avd-toolkit@&lt;commit&gt;:standards/method.json#&lt;check&gt;', method.checks[0] && cite('method.json', method.checks[0].id)],
  ['A method', 'avd-toolkit@&lt;commit&gt;:standards/methods/&lt;id&gt;.md', methods[0] && cite(`methods/${methods[0].id}.md`)],
];
out.set('standards/how-to-cite.html', page('standards/how-to-cite.html', 'How to cite', 'How to cite the avd-toolkit standards: a claim, an observation, a gap or a check, at a commit.', `<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Standards library</a> / How to cite</nav>
<h1>How to cite</h1>
${edition('')}
<p class="lede">Cite avd-toolkit standards at a commit, so a reader sees exactly what the standard said when you read it. This edition is <span class="mono">${SHORT}</span>.</p>
<h2 id="forms">Forms</h2>
<div class="tbl"><table>
<thead><tr><th scope="col">What</th><th scope="col">Form</th><th scope="col">Example</th></tr></thead>
<tbody>
${ex.map(([what, form, eg]) => `<tr><th scope="row">${what}</th><td class="mono">${form}</td><td class="mono">${eg ? esc(eg) : 'none in this edition'}</td></tr>`).join('\n')}
</tbody></table></div>
<h2 id="upstream">Citing the sources themselves</h2>
<p>Our claims are one line in our own words. When your point rests on what Microsoft or another publisher says, cite their page too, with the pin and read date from its entry here, and read it yourself: the live page may have changed since we read it.</p>
<h2 id="data">As data</h2>
<p>For tools: <a href="../data/library.json">library.json</a> holds every source, claim, observation, gap, endpoint, route, check, and pre-resolved dimension facet of this edition, and the pinned avd-toolkit files it is built from are in <a href="${esc(assessTree())}">avd-toolkit standards at ${SHORT}</a> (contract C20).</p>`));

// Docs vs. Field Reality view.
const dimsByObs = new Map();
for (const d of mapData.dimensions) {
  for (const oid of dimensionsFacets[d.id].observations) {
    if (!dimsByObs.has(oid)) dimsByObs.set(oid, []);
    dimsByObs.get(oid).push(d);
  }
}
const obsByVerdict = {
  disagrees: index.observations.filter((o) => o.verdict === 'disagrees'),
  extends: index.observations.filter((o) => o.verdict === 'extends'),
  agrees: index.observations.filter((o) => o.verdict === 'agrees'),
  'not-yet-tested': index.observations.filter((o) => o.verdict === 'not-yet-tested'),
};
const renderObsCard = (o, split) => {
  const claimInfo = libClaimByKey.get(o.claim);
  const linkedDims = dimsByObs.get(o.id) || [];
  const linkedChecks = o.claim.startsWith('ref:') ? (checksOn.get(o.claim.slice(4)) || []) : [];
  const evLinks = (o.evidence || []).map((u) => {
    const pinned = pinAssessUrl(u);
    const label = pinned.split('/').slice(-2).join('/');
    return `<a class="mono" href="${esc(pinned)}">${esc(label)}</a>`;
  });
  const officialHtml = claimInfo
    ? `<p class="fr-label">Official SOT claim (<code>ref:</code>)</p><p>${linkToken(o.claim, `observations/${o.id}.yaml`)} &mdash; <a href="sources/${esc(claimInfo.ref.id)}.html">${esc(claimInfo.ref.title)}</a></p><p class="prose">${esc(claimInfo.claim.says)}</p>`
    : `<p class="fr-label">Official SOT claim (<code>ref:</code>)</p><p>${linkToken(o.claim, `observations/${o.id}.yaml`)}</p>`;
  const realityHtml = `<p class="fr-label">Field / lab reality (<code>obs:</code>)</p><p class="prose">${esc(o.observed)}</p>${evLinks.length ? `<p class="note">Evidence: ${evLinks.join(', ')}</p>` : ''}`;
  const metaHtml = `<p class="note">${linkedDims.length ? `Dimensions: ${linkedDims.map((d) => `<a href="index.html#dim-${esc(d.id)}">${esc(d.id)}</a>`).join(', ')}. ` : ''}${linkedChecks.length ? `Checks: ${linkedChecks.map((c) => `<a class="mono" href="${esc(assess('method.json'))}">${esc(c.id)}</a>`).join(', ')}. ` : ''}<a href="${esc(assess(`observations/${o.id}.yaml`))}">YAML</a></p>
<p class="note contrib-bar">${issueLinks(o.claim, { refLine: `Observation: obs:${o.id}` })}</p>`;

  return `<article class="card fr-card" id="obs-${esc(o.id)}">
<div class="fr-head"><a class="mono" href="#obs-${esc(o.id)}">obs:${esc(o.id)}</a> ${verdict(o.verdict)} ${axesBadge(o)} <span class="mono">${esc(o.date)}</span></div>
${split ? `<div class="fr-split"><div class="fr-side fr-sot">${officialHtml}</div><div class="fr-side fr-real">${realityHtml}</div></div>` : `${officialHtml}${realityHtml}`}
${metaHtml}
</article>`;
};

out.set('standards/field-reality.html', page('standards/field-reality.html', 'Docs vs. Field Reality', 'Where empirical AVD lab runs and field observations agree with, extend, disagree with, or still need testing against Microsoft official documentation.', `<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Standards library</a> / Docs vs. Field Reality</nav>
<h1>Docs vs. Field Reality</h1>
${edition('')}
<p class="lede">Published documentation states the baseline; empirical runs and field notes test whether reality matches, extends, or contradicts it. ${index.observations.length} observations in this edition: ${obsByVerdict.disagrees.length} disagrees, ${obsByVerdict.extends.length} extends, ${obsByVerdict.agrees.length} agrees, and ${obsByVerdict['not-yet-tested'].length} not yet tested.</p>
<nav class="atlas-nav" aria-label="Observation verdicts"><a href="#disagrees">Disagrees (${obsByVerdict.disagrees.length})</a><a href="#extends">Extends (${obsByVerdict.extends.length})</a><a href="#agrees">Agrees (${obsByVerdict.agrees.length})</a><a href="#help-wanted">Not yet tested (${obsByVerdict['not-yet-tested'].length})</a></nav>
<section id="disagrees" aria-labelledby="disagrees-h">
<h2 id="disagrees-h">Disagrees with Official Docs (${obsByVerdict.disagrees.length})</h2>
<p class="note">Claims where lab runs or operational evidence directly contradict the published Microsoft documentation.</p>
<div class="fr-list">
${obsByVerdict.disagrees.map((o) => renderObsCard(o, true)).join('\n')}
</div>
</section>
<section id="extends" aria-labelledby="extends-h">
<h2 id="extends-h">Extends Official Docs (${obsByVerdict.extends.length})</h2>
<p class="note">Cases where official docs hold, and field evidence adds quantitative thresholds, edge conditions, or operational constraints.</p>
<div class="fr-list">
${obsByVerdict.extends.map((o) => renderObsCard(o, true)).join('\n')}
</div>
</section>
<section id="agrees" aria-labelledby="agrees-h">
<h2 id="agrees-h">Agrees with Official Docs (${obsByVerdict.agrees.length})</h2>
<div class="fr-list">
${obsByVerdict.agrees.map((o) => renderObsCard(o, false)).join('\n')}
</div>
</section>
<section id="help-wanted" aria-labelledby="help-wanted-h">
<h2 id="help-wanted-h">Not Yet Tested / Help Wanted (${obsByVerdict['not-yet-tested'].length})</h2>
<p class="note">Claims awaiting an empirical lab run or multi-estate observation. Use <strong>Add lab observation</strong> on any entry to contribute public evidence.</p>
<div class="fr-list">
${obsByVerdict['not-yet-tested'].map((o) => renderObsCard(o, false)).join('\n')}
</div>
</section>`));

// Upstream AVD SOT Changelog (changes.html + changes.xml RSS 2.0).
const sortedObs = [...libObservations].sort((a, b) => b.date.localeCompare(a.date) || a.id.localeCompare(b.id));
const sortedRefsByDate = [...libReferences]
  .map((r) => ({ ...r, activityDate: r.learnUpdatedAt && r.learnUpdatedAt > r.read ? r.learnUpdatedAt : r.read }))
  .sort((a, b) => b.activityDate.localeCompare(a.activityDate) || a.id.localeCompare(b.id));
const deprecatedRefs = libReferences.filter((r) => r.deprecated);

const changesHead = '<link rel="alternate" type="application/rss+xml" title="avd-ops Upstream AVD SOT Changelog" href="changes.xml">\n';
out.set('standards/changes.html', page('standards/changes.html', 'Upstream AVD SOT Changelog', 'Gold-standard transitions, empirical field observations, and upstream Microsoft Learn pin updates in this edition of avd-toolkit standards.', `<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Standards library</a> / What changed</nav>
<h1>Upstream AVD SOT Changelog</h1>
${edition('')}
<p class="lede">Pinned edition <span class="mono">${SHORT}</span> (${esc(lock.date)}), security review checked ${esc(securityReview?.checked || lock.date)}: ${index.references.length} sources, ${claimCount} claims, ${mapData.dimensions.length} dimensions, ${index.observations.length} observations, ${index.gaps.length} gaps, ${endpointsData.endpoints.length} endpoints, ${method.checks.length} checks. <a href="changes.xml">RSS 2.0 feed</a> &middot; <a href="field-reality.html">Docs vs. Field Reality</a></p>
<nav class="atlas-nav" aria-label="Changelog sections"><a href="#gold-standards">Gold standards (${mapData.goldStandards.length})</a><a href="#observations-log">Observations (${sortedObs.length})</a><a href="#sources-log">Source pins (${sortedRefsByDate.length})</a><a href="changes.xml">RSS feed (XML)</a></nav>

<section id="gold-standards" aria-labelledby="gs-h">
<h2 id="gs-h">Gold-standard standing transitions (${mapData.goldStandards.length})</h2>
<div class="tbl"><table class="stacked">
<thead><tr><th scope="col">Metric</th><th scope="col">Standing</th><th scope="col">Since</th><th scope="col">Claim</th><th scope="col">History &amp; rationale</th></tr></thead>
<tbody>
${mapData.goldStandards.map((g) => {
  const hist = (g.history || []).map((h) => `<span class="note">${esc(known(GOLD_STANDING, h.standing, 'gold standing'))} (${esc(h.since)}&ndash;${esc(h.until || 'present')}): ${esc(h.why)}</span>`).join(' ');
  return `<tr><th scope="row" class="mono">${esc(g.metric)}</th><td data-label="Standing"><span class="kind">${esc(known(GOLD_STANDING, g.standing, 'gold standing'))}</span></td><td data-label="Since" class="mono">${esc(g.since)}</td><td data-label="Claim">${linkToken(g.claim, 'map.json#goldStandards')}</td><td data-label="History &amp; rationale">${esc(g.why)}${hist ? ` ${hist}` : ''}</td></tr>`;
}).join('\n')}
</tbody></table></div>
</section>

<section id="observations-log" aria-labelledby="obs-log-h">
<h2 id="obs-log-h">Field observations timeline (${sortedObs.length})</h2>
<ol class="cl-timeline">
${sortedObs.map((o) => `<li><time class="mono" datetime="${esc(o.date)}">${esc(o.date)}</time> ${verdict(o.verdict)} ${axesBadge(o)} <a href="field-reality.html#obs-${esc(o.id)}">obs:${esc(o.id)}</a> on ${linkToken(o.claim, `observations/${o.id}.yaml`)}: ${esc(o.observed)}</li>`).join('\n')}
</ol>
</section>

<section id="sources-log" aria-labelledby="src-log-h">
<h2 id="src-log-h">Upstream SOT pin updates &amp; read log (${sortedRefsByDate.length})</h2>
<p class="note">${deprecatedRefs.length} deprecated upstream source${deprecatedRefs.length === 1 ? '' : 's'} flagged in this edition. Sorted by latest Learn <span class="mono">updated_at</span> or read date.</p>
<div class="tbl"><table class="stacked">
<thead><tr><th scope="col">Source</th><th scope="col">Read</th><th scope="col">Learn updated</th><th scope="col">Pin</th><th scope="col">Status</th></tr></thead>
<tbody>
${sortedRefsByDate.map((r) => `<tr><th scope="row"><a href="sources/${esc(r.id)}.html">${esc(r.title)}</a></th><td data-label="Read" class="mono">${esc(r.read)}</td><td data-label="Learn updated" class="mono">${esc(r.learnUpdatedAt || 'n/a')}</td><td data-label="Pin">${pinText(r)}</td><td data-label="Status">${r.deprecated ? `<span class="verdict v-disagrees">deprecated ${esc(r.deprecated.since)}</span>` : '<span class="kind">active</span>'}</td></tr>`).join('\n')}
</tbody></table></div>
</section>

<h2 id="history">Repository commit history</h2>
<ul>
<li><a href="${esc(assessCommits())}">avd-toolkit standards history up to ${SHORT}</a>: sources added or re-pinned, claims changed, observations and gaps.</li>
<li><a href="${esc(assessCommits('references'))}">Changes to the sources</a> and <a href="${esc(assessCommits('gold-standards.yaml'))}">to the gold-standard registry</a>.</li>
</ul>`, changesHead));

// Build deterministic RSS 2.0 feed (changes.xml).
const feedCandidates = [
  {
    date: lock.date,
    sortKey: `0-edition-${lock.commit}`,
    guid: `urn:avd-ops:standards:edition:${lock.commit}`,
    title: `avd-toolkit standards edition ${SHORT} (${lock.date})`,
    link: 'https://avd-ops.dev/standards/changes.html',
    description: `Pinned avd-toolkit standards at ${SHORT}: ${index.references.length} sources, ${claimCount} claims, ${mapData.dimensions.length} dimensions, ${index.observations.length} observations, ${index.gaps.length} gaps, ${endpointsData.endpoints.length} endpoints, ${method.checks.length} checks.`,
  },
  ...mapData.goldStandards.map((g, i) => ({
    date: g.since,
    sortKey: `1-gs-${g.metric}-${i}`,
    guid: `urn:avd-ops:standards:gold:${g.metric}:${g.standing}:${g.since}:${i}`,
    title: `Gold standard ${g.metric}: ${g.standing}`,
    link: 'https://avd-ops.dev/standards/changes.html#gold-standards',
    description: `${g.claim} -> ${g.standing} since ${g.since}. ${g.why}`,
  })),
  ...sortedObs.map((o) => ({
    date: o.date,
    sortKey: `2-obs-${o.id}`,
    guid: `urn:avd-ops:standards:obs:${o.id}:${o.date}`,
    title: `Observation ${o.id} (${o.verdict})`,
    link: `https://avd-ops.dev/standards/field-reality.html#obs-${o.id}`,
    description: `${o.claim} (${o.evidenceKind}/${o.replication}): ${o.observed}`,
  })),
  ...sortedRefsByDate.slice(0, 30).map((r) => ({
    date: r.activityDate,
    sortKey: `3-ref-${r.id}`,
    guid: `urn:avd-ops:standards:ref:${r.id}:${r.activityDate}`,
    title: `${r.deprecated ? '[Deprecated] ' : ''}Source pin: ${r.title}`,
    link: `https://avd-ops.dev/standards/sources/${r.id}.html`,
    description: `${r.publisher}. Read ${r.read}${r.learnUpdatedAt ? `, Learn updated ${r.learnUpdatedAt}` : ''}. Pin: ${r.pin}`,
  })),
]
  .sort((a, b) => b.date.localeCompare(a.date) || a.sortKey.localeCompare(b.sortKey))
  .slice(0, 50);

const changesXml = `<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>avd-ops Upstream AVD SOT Changelog</title>
    <link>https://avd-ops.dev/standards/changes.html</link>
    <description>Gold-standard transitions, field observations, and upstream Microsoft Learn pin updates from avd-toolkit standards (${SHORT}).</description>
    <language>en-us</language>
    <lastBuildDate>${xmlEsc(rfc822(lock.date))}</lastBuildDate>
    <atom:link href="https://avd-ops.dev/standards/changes.xml" rel="self" type="application/rss+xml"/>
${feedCandidates.map((item) => `    <item>
      <title>${xmlEsc(item.title)}</title>
      <link>${xmlEsc(item.link)}</link>
      <guid isPermaLink="false">${xmlEsc(item.guid)}</guid>
      <pubDate>${xmlEsc(rfc822(item.date))}</pubDate>
      <description>${xmlEsc(item.description)}</description>
    </item>`).join('\n')}
  </channel>
</rss>
`;
out.set('standards/changes.xml', changesXml);

// Build AVD Reference Atlas front page (standards/index.html).
const counts = {
  sources: index.references.length,
  claims: claimCount,
  dimensions: mapData.dimensions.length,
  observations: index.observations.length,
  gaps: index.gaps.length,
  endpoints: endpointsData.endpoints.length,
  checks: method.checks.length,
};
const totalRecords = counts.claims + counts.dimensions + counts.observations + counts.gaps + counts.endpoints + counts.checks;
const allStates = index.references.flatMap((s) => s.claims.map((c) => stateOf(s.id, c.id)));
const nState = (k) => allStates.filter((s) => s[k]).length;
const abstract = (m) => esc(m.body.split(/\n\n/)[0]
  .replace(/\s*\((?:\s*`(?:ref|obs|gap):[^`]+`[,;]?)+\s*\)/g, '')
  .replace(TOKEN, '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/\*\*|`/g, '').replace(/\s+([,.;])/g, '$1'));
const byTitle = [...methods].sort((a, b) => a.title.localeCompare(b.title));

const linkRoutePosFile = (file) => {
  if (file.startsWith('methods/') && file.endsWith('.md')) {
    const mid = file.slice(8, -3);
    if (methodIds.includes(mid)) return `<a href="methods/${esc(mid)}.html">${esc(file)}</a>`;
  }
  return `<a href="${esc(assess(file))}">${esc(file)}</a>`;
};

const taskCardsHtml = routing.routes.map((r) => {
  const posLinks = (r.position_files || []).map(linkRoutePosFile).join(', ');
  const sotLinks = (r.sot_references || []).map((t) => linkToken(t, `routing.yaml#${r.id}`)).join(', ');
  const chkChips = (r.method_checks || []).map((cid) => `<a class="chip mono" href="${esc(assess('method.json'))}">${esc(cid)}</a>`).join(' ');
  const routeQuery = (r.keywords && r.keywords[0]) || r.id;
  return `<article class="card atlas-task-card" id="task-${esc(r.id)}">
<div class="atlas-task-head"><span class="mono atlas-route-id">${esc(r.id)}</span><button class="cta ghost atlas-route-btn" type="button" data-route-query="${esc(routeQuery)}">Filter Atlas</button></div>
<h3>${esc(r.intent)}</h3>
${r.keywords?.length ? `<div class="chips" aria-label="Keywords">${r.keywords.slice(0, 6).map((k) => `<span class="chip">${esc(k)}</span>`).join('')}</div>` : ''}
${posLinks ? `<p class="note"><strong>Methods &amp; specs:</strong> ${posLinks}</p>` : ''}
${sotLinks ? `<p class="note"><strong>Pinned SOT:</strong> ${sotLinks}</p>` : ''}
${chkChips ? `<div class="atlas-task-checks"><span class="note"><strong>Checks (${r.method_checks.length}):</strong></span> ${chkChips}</div>` : ''}
</article>`;
}).join('\n');

const dimRowsHtml = mapData.dimensions.map((d) => {
  const df = dimensionsFacets[d.id];
  const pTitle = pillarsById.get(d.pillar)?.title || d.pillar;
  const dObs = df.observations.map((id) => obs.get(id)).filter(Boolean);
  const dChecks = df.checks.map((id) => libCheckById.get(id)).filter(Boolean);
  const claimsHtml = (d.baseline?.claims || []).map((cl) => linkToken(cl, `map.json#dim:${d.id}`)).join(', ');
  const standingBadge = d.baseline?.standing ? `<span class="kind">${esc(known(BASELINE_STANDING, d.baseline.standing, 'baseline standing'))}</span>` : '';
  const obsHtml = dObs.length
    ? `<ul class="atlas-cell-list">${dObs.map((o) => `<li>${verdict(o.verdict)} ${axesBadge(o)} <a href="field-reality.html#obs-${esc(o.id)}">obs:${esc(o.id)}</a> &mdash; ${esc(o.observed)}</li>`).join('')}</ul>`
    : '<span class="note">None logged yet</span>';
  const chkHtml = dChecks.length
    ? `<ul class="atlas-cell-list">${dChecks.map((c) => `<li><a class="mono" href="${esc(assess('method.json'))}">${esc(c.id)}</a> <span class="kind">${esc(c.plane)}</span> <span class="kind">${esc(known(SEVERITY, c.severity, 'check severity'))}</span>${c.standing === 'measurable' ? ' <span class="kind">measurable</span>' : ''}</li>`).join('')}</ul>`
    : '<span class="kind">Manual / intake</span>';
  const lzHtml = d.landingZone?.length
    ? `<div class="chips">${d.landingZone.map((p) => `<code class="chip mono">${esc(p)}</code>`).join('')}</div>`
    : '<span class="note">None mapped</span>';
  return `<tr id="dim-${esc(d.id)}" data-atlas-row="dimension" data-id="${esc(d.id)}">
<th scope="row"><strong>${esc(d.title)}</strong><span class="mono atlas-subid">${esc(d.id)}</span><span class="atlas-cell-copy">${esc(d.decides)}</span><span class="atlas-badges"><span class="kind">${esc(pTitle)}</span>${d.measure ? ` <span class="kind">${esc(d.measure)}</span>` : ''}${d.seeAlso ? ` <a href="${esc(pinAssessUrl(d.seeAlso))}">Method doc</a>` : ''}</span>${d.home?.decision ? `<span class="note">Decision: <code class="mono">${esc(d.home.decision)}</code></span>` : ''}${d.home?.facts?.length ? `<span class="note">Facts: ${d.home.facts.map((f) => `<code class="mono">${esc(f)}</code>`).join(', ')}</span>` : ''}</th>
<td data-label="Official SOT pin">${standingBadge}${d.baseline?.says ? `<span class="atlas-cell-copy">${esc(d.baseline.says)}</span>` : ''}${claimsHtml ? `<span class="note">Claims: ${claimsHtml}</span>` : ''}</td>
<td data-label="Field reality (obs:)">${obsHtml}</td>
<td data-label="Automated check">${chkHtml}</td>
<td data-label="IaC parameter">${lzHtml}${d.note ? `<span class="note">${esc(d.note)}</span>` : ''}<span class="note contrib-bar">${issueLinks(`dimension:${d.id}`, { refLine: `Decision: ${d.home?.decision || d.id}` })}</span></td>
</tr>`;
}).join('\n');

const epRowsHtml = libEndpoints.map((e) => {
  const hostDisplay = e.host || `${e.kind}: ${e.protocol.toUpperCase()}/${e.port} (${e.purpose})`;
  const dim = e.dimension ? dimsById.get(e.dimension) : null;
  const cov = epCoverage.get(e.id);
  const epObs = e.observations.map((id) => obs.get(id)).filter(Boolean);
  const epChecks = e.checks.map((id) => libCheckById.get(id)).filter(Boolean);
  const obsHtml = epObs.length
    ? `<ul class="atlas-cell-list">${epObs.map((o) => `<li>${verdict(o.verdict)} ${axesBadge(o)} <a href="field-reality.html#obs-${esc(o.id)}">obs:${esc(o.id)}</a></li>`).join('')}</ul>`
    : '<span class="note">None logged yet</span>';
  const chkHtml = epChecks.length
    ? `<ul class="atlas-cell-list">${epChecks.map((c) => `<li><a class="mono" href="${esc(assess('method.json'))}">${esc(c.id)}</a> <span class="kind">${esc(c.plane)}</span></li>`).join('')}</ul>`
    : '<span class="kind">Probe / network</span>';
  const covHtml = cov
    ? `<span class="note">${cov.probe.length ? `Probed: ${cov.probe.map(esc).join(', ')}. ` : ''}${cov.notTested.length ? `Not tested: ${cov.notTested.map(esc).join(', ')}.` : ''}</span>`
    : '';
  const lzHtml = dim?.landingZone?.length
    ? `<div class="chips">${dim.landingZone.map((p) => `<code class="chip mono">${esc(p)}</code>`).join('')}</div>`
    : '';
  return `<tr id="ep-${esc(e.id)}" data-atlas-row="endpoint" data-id="${esc(e.id)}">
<th scope="row"><strong class="mono">${esc(hostDisplay)}</strong><span class="mono atlas-subid">${esc(e.id)}</span><span class="atlas-badges"><span class="kind">${esc(e.list)}</span> <span class="kind">${esc(e.protocol.toUpperCase())}/${esc(e.port)}</span> <span class="kind">${esc(e.purpose)}</span>${e.serviceTag ? ` <span class="kind">${esc(e.serviceTag)}</span>` : ''}</span></th>
<td data-label="Official SOT pin"><span class="kind">${esc(known(EP_VERDICT, e.verdict, 'endpoint verdict'))}</span>${e.source?.claim ? `<span class="note">${linkToken(e.source.claim, `endpoints.json#${e.id}`)}</span>` : ''}${e.source?.pin ? `<span class="note">${esc(e.source.pin)}</span>` : ''}</td>
<td data-label="Field reality (obs:)">${obsHtml}${e.probeFrom?.length ? `<span class="note">Probe from: ${e.probeFrom.map((p) => `<span class="kind">${esc(p)}</span>`).join(' ')}</span>` : ''}${e.note ? `<span class="note">${resolveInlineTokens(e.note, `endpoints.json#${e.id}`)}</span>` : ''}</td>
<td data-label="Automated check">${chkHtml}${covHtml}</td>
<td data-label="IaC parameter">${dim ? `<span class="note">Dimension: <a href="#dim-${esc(dim.id)}">${esc(dim.id)}</a></span>` : ''}${lzHtml}${dim?.note ? `<span class="note">${esc(dim.note)}</span>` : ''}<span class="note contrib-bar">${issueLinks(`endpoint:${e.id}`, { refLine: `Dimension: dimension:${e.dimension || 'network.required-endpoints'}\nClaim: ${e.source?.claim || ''}` })}</span></td>
</tr>`;
}).join('\n');

const totalAtlasCount = counts.claims + counts.dimensions + counts.observations + counts.gaps + counts.endpoints + counts.checks;
const atlasHead = '<script type="module" src="../assets/standards.js" defer></script>\n';
out.set('standards/index.html', page('standards/index.html', 'Standards library', `AVD Reference Atlas: task routing, instant search across ${totalAtlasCount.toLocaleString('en-US')} AVD standards records, ${counts.dimensions}-row Dimension Atlas, ${counts.endpoints}-row Endpoint Matrix, and ${methods.length} method essays from avd-toolkit standards.`, `<h1>AVD Reference Atlas &mdash; Standards library</h1>
${edition('')}
<p class="lede">Every Azure Virtual Desktop design decision mapped from task or symptom to pinned Microsoft documentation, empirical field reality, automated checks, and IaC parameters.</p>
<p>Built from <a href="${esc(assessTree())}">avd-toolkit standards</a> at commit <span class="mono">${SHORT}</span>; these pages present the pinned standards without adding unpinned claims. Explore <a href="field-reality.html">Docs vs. Field Reality</a> or follow the <a href="changes.html">Upstream AVD SOT Changelog</a> (<a href="changes.xml">RSS</a>).</p>

<div class="atlas-kpis" aria-label="Edition summary">
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.sources}</span><span class="atlas-kpi-l">Pinned sources</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.claims}</span><span class="atlas-kpi-l">Claims</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.dimensions}</span><span class="atlas-kpi-l">Dimensions</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.observations}</span><span class="atlas-kpi-l">Observations</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.gaps}</span><span class="atlas-kpi-l">Method gaps</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.endpoints}</span><span class="atlas-kpi-l">Endpoints</span></div>
<div class="card atlas-kpi"><span class="atlas-kpi-n">${counts.checks}</span><span class="atlas-kpi-l">Checks</span></div>
</div>

<nav class="atlas-nav" aria-label="Atlas sections">
<a href="#tasks">Tasks (${routing.routes.length})</a>
<a href="#search">Search (${totalRecords})</a>
<a href="#dimensions">Dimension Atlas (${counts.dimensions})</a>
<a href="#endpoints">Endpoint Matrix (${counts.endpoints})</a>
<a href="#methods">Methods (${methods.length})</a>
<a href="field-reality.html">Docs vs. Field Reality</a>
<a href="changes.html">Changelog</a>
<a href="sources/index.html">All sources</a>
</nav>

<section id="tasks" aria-labelledby="tasks-h">
<h2 id="tasks-h">Start by task or symptom (${routing.routes.length})</h2>
<p class="note">Routed directly from <a class="mono" href="${esc(assess('routing.yaml'))}">routing.yaml</a>. Choose a task to read its method essays and pinned sources, or filter the Atlas.</p>
<div class="atlas-task-grid">
${taskCardsHtml}
</div>
</section>

<section id="search" class="atlas-search" data-atlas-search aria-labelledby="search-h">
<h2 id="search-h">Instant Atlas search &amp; facet filters</h2>
<div class="atlas-search-bar">
<label class="atlas-search-field"><span>Search</span><input type="search" data-atlas-query placeholder="Search ${totalRecords} records (claims, dimensions, observations, gaps, endpoints, checks)..." aria-label="Search claims, dimensions, observations, gaps, endpoints, and checks"></label>
<button class="chip rm-chip-btn" type="button" data-atlas-reset>Clear filters</button>
</div>
<div class="atlas-type-tabs" role="group" aria-label="Record type">
<button class="rm-chip-btn" type="button" data-facet-type="all" aria-pressed="true">All (${totalRecords})</button>
<button class="rm-chip-btn" type="button" data-facet-type="dimension" aria-pressed="false">Dimensions (${counts.dimensions})</button>
<button class="rm-chip-btn" type="button" data-facet-type="claim" aria-pressed="false">Claims (${counts.claims})</button>
<button class="rm-chip-btn" type="button" data-facet-type="observation" aria-pressed="false">Observations (${counts.observations})</button>
<button class="rm-chip-btn" type="button" data-facet-type="gap" aria-pressed="false">Gaps (${counts.gaps})</button>
<button class="rm-chip-btn" type="button" data-facet-type="endpoint" aria-pressed="false">Endpoints (${counts.endpoints})</button>
<button class="rm-chip-btn" type="button" data-facet-type="check" aria-pressed="false">Checks (${counts.checks})</button>
</div>
<div class="atlas-facets">
<label><span>Pillar</span><select data-facet-pillar aria-label="Filter by pillar">
<option value="all">All pillars (${mapData.pillars.length})</option>
${mapData.pillars.map((p) => `<option value="${esc(p.id)}">${esc(p.title)}</option>`).join('\n')}
</select></label>
<label><span>Control plane</span><select data-facet-plane aria-label="Filter by control plane">
<option value="all">All planes (5)</option>
${Object.entries(PLANE_LABEL).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('\n')}
</select></label>
<label><span>Cloud</span><select data-facet-cloud aria-label="Filter by cloud">
<option value="all">All clouds (2)</option>
${Object.entries(CLOUD_LABEL).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('\n')}
</select></label>
<label><span>Standing</span><select data-facet-standing aria-label="Filter by standing">
<option value="all">All standings</option>
${Object.entries(STANDING_LABEL).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('\n')}
</select></label>
<label><span>Track</span><select data-facet-track aria-label="Filter by design track">
<option value="all">All tracks (4)</option>
${Object.entries(TRACK_LABEL).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('\n')}
</select></label>
</div>
<p class="atlas-summary" data-atlas-summary aria-live="polite">Showing all ${counts.dimensions} dimensions and ${counts.endpoints} endpoints below. Enter a query or pick a facet to filter all ${totalRecords} records.</p>
<div class="atlas-results" data-atlas-results hidden></div>
</section>

<section id="dimensions" aria-labelledby="dimensions-h">
<h2 id="dimensions-h">Dimension Atlas (${counts.dimensions})</h2>
<p class="note">Every assessment dimension from <a class="mono" href="${esc(assess('map.json'))}">map.json</a> answering: Decision &rarr; Official SOT pin &rarr; Field reality (<code>obs:</code>) &rarr; Automated check &rarr; IaC parameter.</p>
<div class="tbl"><table class="stacked atlas-table" data-atlas-table="dimensions">
<thead><tr><th scope="col">Decision</th><th scope="col">Official SOT pin</th><th scope="col">Field reality (obs:)</th><th scope="col">Automated check</th><th scope="col">IaC parameter</th></tr></thead>
<tbody>
${dimRowsHtml}
</tbody></table></div>
</section>

<section id="endpoints" aria-labelledby="endpoints-h">
<h2 id="endpoints-h">Endpoint Matrix (${counts.endpoints})</h2>
<p class="note">Every required client, session host, and Azure platform endpoint from <a class="mono" href="${esc(assess('endpoints.json'))}">endpoints.json</a>.</p>
<div class="tbl"><table class="stacked atlas-table" data-atlas-table="endpoints">
<thead><tr><th scope="col">Decision</th><th scope="col">Official SOT pin</th><th scope="col">Field reality (obs:)</th><th scope="col">Automated check</th><th scope="col">IaC parameter</th></tr></thead>
<tbody>
${epRowsHtml}
</tbody></table></div>
</section>

<h2 id="methods">Methods (${methods.length})</h2>
<ul class="method-list">
${byTitle.map((m) => `<li><a href="methods/${m.id}.html">${esc(m.title)}</a><span class="prose">${abstract(m)}</span></li>`).join('\n')}
</ul>
<h2 id="states">How far each claim is proven</h2>
<p>Every claim carries three primary marks plus its observation axes (evidence kind and replication). Of ${counts.claims} claims, ${nState('mapped')} are mapped, ${nState('measurable')} measurable, ${nState('observed')} observed (single operational case or single run), ${nState('implemented')} adopted in IaC, and ${nState('validated')} validated by replicated empirical evidence; ${nState('helpWanted')} are waiting on a run that tests them.</p>
<dl class="legend">
<div><dt>${marks({ mapped: true })}</dt><dd>A pinned source states it.</dd></div>
<div><dt><span class="states"><span class="state on">&#10003; measurable</span></span></dt><dd>A check in method.json reads it, and every fact the check needs is collected today.</dd></div>
<div><dt><span class="states"><span class="state on">&#10003; validated</span></span></dt><dd>Replicated or multi-estate quantitative empirical evidence agrees with it or extends it (single observations and IaC adoption appear as separate neutral badges).</dd></div>
</dl>
<h2 id="more">More</h2>
<ul>
<li><a href="field-reality.html">Docs vs. Field Reality</a>: where empirical runs agree, extend, or disagree with official docs.</li>
<li><a href="changes.html">Upstream AVD SOT Changelog</a> and <a href="changes.xml">RSS 2.0 feed</a>.</li>
<li><a href="sources/index.html">All sources</a>, as a bibliography.</li>
<li><a href="how-to-cite.html">How to cite</a> a claim, an observation, a gap or a check.</li>
<li><a href="https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md">Research thesis</a> and <a href="https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md">pre-registered research design</a> on GitHub.</li>
</ul>`, atlasHead));

// The enriched data file for Atlas search, tools, and credits.
const library = {
  $comment: 'Generated by scripts/site/build-standards.mjs from avd-toolkit standards at edition.commit. Do not edit.',
  schema: 'avd-ops-library/v1',
  edition: { source: lock.source, subdir: SUB_DIR, commit: lock.commit, date: lock.date },
  references: libReferences,
  observations: libObservations,
  gaps: libGaps,
  checks: libChecks,
  methods: methods.map((m) => ({ id: m.id, title: m.title })),
  dimensionsFacets,
  endpoints: libEndpoints,
  routes: routing.routes,
  pillars: mapData.pillars.map((p) => ({
    id: p.id,
    title: p.title,
    scope: p.scope,
    method: p.method || null,
    checklist: p.checklist || [],
    status: p.status,
  })),
  designTracks: {
    axes: mapData.designTracks?.axes || {},
    quadrants: mapData.designTracks?.quadrants || [],
    traps: mapData.designTracks?.traps || [],
    e5Controls: mapData.designTracks?.e5Controls || [],
  },
};
out.set('data/library.json', `${JSON.stringify(library)}\n`);

// Write, or check. Pages/feeds no longer produced are removed (or reported).
const produced = new Set(out.keys());
const existing = ['standards', 'standards/methods', 'standards/sources'].flatMap((d) => (existsSync(join(root, 'site', d)) ? readdirSync(join(root, 'site', d)).filter((f) => f.endsWith('.html') || f.endsWith('.xml')).map((f) => `${d}/${f}`) : []));
const stale = [...out].filter(([p, text]) => !existsSync(join(root, 'site', p)) || readFileSync(join(root, 'site', p), 'utf8') !== text).map(([p]) => p);
const orphan = existing.filter((p) => !produced.has(p));
if (process.argv.includes('--check')) {
  for (const [f, h] of Object.entries(lock.files)) if (sha(local(f)) !== h) { console.error(`${DATA}: ${f} does not match the lock; copy it from avd-toolkit with --pin, never edit it`); process.exit(1); }
  if (stale.length || orphan.length) {
    console.error(`the standards library is out of date (${[...stale, ...orphan].slice(0, 5).join(', ')}${stale.length + orphan.length > 5 ? ', ...' : ''}); run node scripts/site/build-standards.mjs`);
    process.exit(1);
  }
  console.log(`the standards library is up to date (${out.size} files, avd-toolkit ${SHORT})`);
} else {
  for (const p of orphan) rmSync(join(root, 'site', p));
  for (const p of stale) { mkdirSync(dirname(join(root, 'site', p)), { recursive: true }); writeFileSync(join(root, 'site', p), out.get(p)); }
  console.log(`wrote ${stale.length} of ${out.size} files and removed ${orphan.length} under site/ (avd-toolkit ${SHORT})`);
}
