// The family check: every public repo in repos.json presents as part of avd-ops, carries the
// community research notice and ## How it connects interlinks, names no project outside the
// family it shouldn't (decision 0002), contains only valid UTF-8 without Windows-1252 mojibake,
// and (for active repos) calls the SHA-pinned reusable-hygiene.yml workflow (decision 0046).
// Reads each repo's default branch with an anonymous shallow clone, so it needs no token.
// Run by .github/workflows/family.yml weekly and by hand.
// Community research project. Use at your own risk. No warranty.
//
//   node scripts/family-check.mjs              # clone each repo into a temp folder and check it
//   node scripts/family-check.mjs --dir DIR    # check clones already in DIR/<name>
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, mkdtempSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DISCLAIMER } from './site/disclaimer.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const noticePhrase = DISCLAIMER.summaryLong;
const PROFILE_MAP = { 'lab-only': 'labOnly', readonly: 'readonly' };
const utf8Strict = new TextDecoder('utf-8', { fatal: true });

export function resolveNoticeProfile(repoMeta) {
  const raw = repoMeta.notice_profile ?? 'lab-only';
  if (!Object.hasOwn(PROFILE_MAP, raw)) {
    throw new Error(`${repoMeta.name}: unknown notice_profile "${raw}"`);
  }
  return PROFILE_MAP[raw];
}

function findRetiredNoticePhrases(text, profileKey) {
  const normalized = text.replace(/\s+/g, ' ').toLowerCase();
  const banned = [
    ...(DISCLAIMER.retiredPhrases?.any || []),
    ...(DISCLAIMER.retiredPhrases?.[profileKey] || []),
  ];
  return banned.filter((phrase) => normalized.includes(phrase.toLowerCase()));
}

export function checkReadmeNotice(readmeText, repoMeta, { hasVendoredDisclaimer = false } = {}) {
  const problems = [];
  const warnings = [];
  if (repoMeta.maturity === 'parked') {
    if (!readmeText.includes(noticePhrase)) {
      problems.push(`${repoMeta.name}: README.md: missing notice "${noticePhrase}"`);
    }
    return { problems, warnings };
  }
  const profileKey = resolveNoticeProfile(repoMeta);
  const expectedSummary = DISCLAIMER.profiles[profileKey].summaryLong;
  const strict = repoMeta.name === 'avd-ops' || hasVendoredDisclaimer;
  if (strict) {
    if (!readmeText.includes(expectedSummary)) {
      problems.push(`${repoMeta.name}: README.md: missing notice "${expectedSummary}"`);
    }
    for (const phrase of findRetiredNoticePhrases(readmeText, profileKey)) {
      problems.push(`${repoMeta.name}: README.md: contains retired or wrong-profile phrase "${phrase}"`);
    }
  } else {
    if (!readmeText.includes(expectedSummary) && !readmeText.includes(noticePhrase)) {
      problems.push(`${repoMeta.name}: README.md: missing notice "${expectedSummary}"`);
    } else if (!readmeText.includes(expectedSummary)) {
      warnings.push(`${repoMeta.name}: README.md: pending migration to profile "${profileKey}" notice "${expectedSummary}"`);
    }
    for (const phrase of findRetiredNoticePhrases(readmeText, profileKey)) {
      warnings.push(`${repoMeta.name}: README.md: pending removal of retired or wrong-profile phrase "${phrase}"`);
    }
  }
  return { problems, warnings };
}

export function checkVendoredDisclaimer(repoPath, repoMeta, canonicalSha256) {
  const problems = [];
  const warnings = [];
  if (repoMeta.name === 'avd-ops') return { problems, warnings };
  const copyPath = join(repoPath, 'site', 'assets', 'disclaimer.json');
  if (!existsSync(copyPath)) return { problems, warnings };
  const lockPath = join(repoPath, 'site', 'assets', 'disclaimer.lock.json');
  if (!existsSync(lockPath)) {
    problems.push(`${repoMeta.name}: site/assets/disclaimer.json present without site/assets/disclaimer.lock.json`);
    return { problems, warnings };
  }
  let lock;
  try {
    lock = JSON.parse(readFileSync(lockPath, 'utf8'));
  } catch (err) {
    problems.push(`${repoMeta.name}: invalid site/assets/disclaimer.lock.json (${err.message})`);
    return { problems, warnings };
  }
  if (!/^[0-9a-f]{40}$/.test(lock.commit || '')) {
    problems.push(`${repoMeta.name}: site/assets/disclaimer.lock.json commit must be a 40-char lowercase SHA`);
  }
  if (!/^[0-9a-f]{64}$/.test(lock.sha256 || '')) {
    problems.push(`${repoMeta.name}: site/assets/disclaimer.lock.json sha256 must be a 64-char lowercase hex digest`);
  }
  const actualSha = createHash('sha256').update(readFileSync(copyPath)).digest('hex');
  if (/^[0-9a-f]{64}$/.test(lock.sha256 || '') && actualSha !== lock.sha256) {
    problems.push(`${repoMeta.name}: site/assets/disclaimer.json sha256 does not match disclaimer.lock.json`);
  }
  if (canonicalSha256 && actualSha !== canonicalSha256) {
    warnings.push(`${repoMeta.name}: site/assets/disclaimer.json lags avd-ops main (pinned ${actualSha.slice(0, 12)}, main ${canonicalSha256.slice(0, 12)})`);
  }
  return { problems, warnings };
}

export const TEXT_EXTENSIONS = new Set([
  '.md', '.ps1', '.psm1', '.psd1', '.json', '.js', '.mjs',
  '.html', '.css', '.yml', '.yaml', '.py', '.bicep', '.bicepparam',
]);

// Construct markers from code points so this script never matches itself.
export const MOJIBAKE_MARKERS = [
  ['em-dash mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x201d)],
  ['en-dash mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x201c)],
  ['right single quote mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x2122)],
  ['left double quote mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x0153)],
  ['bullet mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x00a2)],
  ['ellipsis mojibake', String.fromCharCode(0x00e2, 0x20ac, 0x00a6)],
  ['middle-dot mojibake', String.fromCharCode(0x00c2, 0x00b7)],
  ['NBSP mojibake', String.fromCharCode(0x00c2, 0x00a0)],
];

const LOCAL_HYGIENE_RE = /uses:\s*["']?\.\/\.github\/workflows\/reusable-hygiene\.yml["']?(?:\s|$|#)/m;
const PINNED_HYGIENE_RE = /uses:\s*["']?avd-ops\/avd-ops\/\.github\/workflows\/reusable-hygiene\.yml@[0-9a-fA-F]{40}["']?(?:\s|$|#)/m;
const ANY_HYGIENE_RE = /uses:\s*["']?[^\s"']*reusable-hygiene\.yml[^\s"']*["']?/m;

const LOCAL_KB_CAPTURE_RE = /uses:\s*["']?\.\/\.github\/workflows\/reusable-kb-capture\.yml["']?(?:\s|$|#)/m;
const PINNED_KB_CAPTURE_RE = /uses:\s*["']?avd-ops\/avd-ops\/\.github\/workflows\/reusable-kb-capture\.yml@[0-9a-fA-F]{40}["']?(?:\s|$|#)/m;
const ANY_KB_CAPTURE_RE = /uses:\s*["']?[^\s"']*reusable-kb-capture\.yml[^\s"']*["']?/m;
const CHECK_LIFECYCLE_TRUE_RE = /^[ \t]*check-lifecycle:\s*true\b/m;

function loadLifecycleMap() {
  const path = join(root, 'lifecycle.json');
  if (!existsSync(path)) return new Map();
  const doc = JSON.parse(readFileSync(path, 'utf8'));
  const map = new Map();
  for (const entry of doc.repos || []) {
    if (entry?.name) map.set(entry.name, entry);
  }
  return map;
}

function resolveLifecycle(repoMeta, lifecycleEntry) {
  if (lifecycleEntry?.lifecycle) return lifecycleEntry.lifecycle;
  return repoMeta.maturity === 'parked' ? 'archived' : 'active';
}

function hasPullRequestEditedType(yamlText) {
  const cleanLines = yamlText
    .replace(/\r\n/g, '\n')
    .split('\n')
    .map((line) => line.replace(/#.*$/, ''));
  const clean = cleanLines.join('\n');

  if (/\bon:\s*\[[^\]]*\bpull_request\b[^\]]*\]/.test(clean)) {
    return false;
  }

  for (let i = 0; i < cleanLines.length; i += 1) {
    const m = cleanLines[i].match(/^([ \t]*)pull_request:[ \t]*(.*)$/);
    if (!m) continue;
    const baseIndent = m[1].length;
    const rest = m[2].trim();
    if (rest && !rest.startsWith('{')) {
      return false;
    }
    if (rest.startsWith('{')) {
      const tm = rest.match(/\btypes:\s*\[([^\]]*)\]/);
      if (!tm) return false;
      const items = tm[1].split(',').map((s) => s.trim().replace(/^['"]|['"]$/g, ''));
      return items.includes('edited');
    }

    const blockLines = [];
    for (let j = i + 1; j < cleanLines.length; j += 1) {
      const ln = cleanLines[j];
      if (!ln.trim()) continue;
      const ind = ln.length - ln.trimStart().length;
      if (ind <= baseIndent) break;
      blockLines.push(ln);
    }
    const block = blockLines.join('\n');
    const inlineTypes = block.match(/^[ \t]*types:\s*\[([^\]]*)\]/m);
    if (inlineTypes) {
      const items = inlineTypes[1].split(',').map((s) => s.trim().replace(/^['"]|['"]$/g, ''));
      return items.includes('edited');
    }
    const seqHeader = blockLines.findIndex((ln) => /^[ \t]*types:[ \t]*$/.test(ln));
    if (seqHeader !== -1) {
      const typesIndent = blockLines[seqHeader].length - blockLines[seqHeader].trimStart().length;
      const items = [];
      for (let k = seqHeader + 1; k < blockLines.length; k += 1) {
        const ln = blockLines[k];
        if (!ln.trim()) continue;
        const ind = ln.length - ln.trimStart().length;
        if (ind < typesIndent) break;
        const sm = ln.match(/^[ \t]*-\s*['"]?([A-Za-z0-9_-]+)['"]?/);
        if (sm) items.push(sm[1]);
        else if (ind === typesIndent) break;
      }
      return items.includes('edited');
    }
    return false;
  }
  return false;
}

export function findMojibake(text) {
  const hits = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    for (const [name, marker] of MOJIBAKE_MARKERS) {
      if (lines[i].includes(marker)) {
        hits.push({ line: i + 1, name });
      }
    }
  }
  return hits;
}

export function checkHygieneWorkflow(repoPath, repoMeta, lifecycleEntry = null) {
  if (resolveLifecycle(repoMeta, lifecycleEntry) === 'archived') return null;
  const wfDir = join(repoPath, '.github', 'workflows');
  if (!existsSync(wfDir)) {
    return `${repoMeta.name}: missing .github/workflows/ calling reusable-hygiene.yml (decision 0046)`;
  }
  const files = readdirSync(wfDir).filter((f) => f.endsWith('.yml') || f.endsWith('.yaml'));
  let sawUnpinned = false;
  for (const f of files) {
    let text;
    try { text = readFileSync(join(wfDir, f), 'utf8'); } catch { continue; }
    const matched = repoMeta.name === 'avd-ops'
      ? LOCAL_HYGIENE_RE.test(text)
      : PINNED_HYGIENE_RE.test(text);
    if (matched) {
      if (CHECK_LIFECYCLE_TRUE_RE.test(text) && !hasPullRequestEditedType(text)) {
        return `${repoMeta.name}: ${f} enables check-lifecycle: true without 'edited' in pull_request.types`;
      }
      return null;
    }
    if (repoMeta.name !== 'avd-ops' && ANY_HYGIENE_RE.test(text)) sawUnpinned = true;
  }
  if (sawUnpinned) {
    return `${repoMeta.name}: calls reusable-hygiene.yml without a 40-char commit SHA pin (decision 0046)`;
  }
  return `${repoMeta.name}: active repo missing SHA-pinned reusable-hygiene.yml caller (decision 0046)`;
}

export function checkKbCaptureWorkflow(repoPath, repoMeta, lifecycleEntry = null) {
  if (resolveLifecycle(repoMeta, lifecycleEntry) === 'archived') return null;
  const wfDir = join(repoPath, '.github', 'workflows');
  const kbWf = join(wfDir, 'kb-capture.yml');
  const kbScript = join(repoPath, 'scripts', 'kb', 'capture_check.py');
  if (!existsSync(kbWf) && !existsSync(kbScript)) return null;
  if (!existsSync(wfDir)) {
    return `${repoMeta.name}: has capture_check.py without .github/workflows/ calling reusable-kb-capture.yml (decision 0046)`;
  }
  const files = readdirSync(wfDir).filter((f) => f.endsWith('.yml') || f.endsWith('.yaml'));
  let sawUnpinned = false;
  for (const f of files) {
    let text;
    try { text = readFileSync(join(wfDir, f), 'utf8'); } catch { continue; }
    if (repoMeta.name === 'avd-ops') {
      if (LOCAL_KB_CAPTURE_RE.test(text)) return null;
    } else {
      if (PINNED_KB_CAPTURE_RE.test(text)) return null;
      if (ANY_KB_CAPTURE_RE.test(text)) sawUnpinned = true;
    }
  }
  if (sawUnpinned) {
    return `${repoMeta.name}: calls reusable-kb-capture.yml without a 40-char commit SHA pin (decision 0046)`;
  }
  return `${repoMeta.name}: uses legacy kb-capture copy instead of SHA-pinned reusable-kb-capture.yml (decision 0046)`;
}

export function checkAgentInstructions(repoPath, repoMeta, lifecycleByName) {
  const getEntry = (name) => (lifecycleByName instanceof Map ? lifecycleByName.get(name) : lifecycleByName?.[name]);
  const lcEntry = getEntry(repoMeta.name);
  const lifecycle = resolveLifecycle(repoMeta, lcEntry);
  if (lifecycle === 'archived') return null;

  const agentsPath = join(repoPath, 'AGENTS.md');
  if (!existsSync(agentsPath)) {
    return `${repoMeta.name}: missing AGENTS.md`;
  }
  const text = readFileSync(agentsPath, 'utf8');
  const lines = text.split(/\r?\n/);

  if (lifecycle === 'maintenance') {
    const top30 = lines.slice(0, 30).join('\n');
    if (!/maintenance mode/i.test(top30) || !/(lifecycle\.json|ADR\s*0053|decision\s*0053)/i.test(top30)) {
      return `${repoMeta.name}: AGENTS.md top 30 lines must declare maintenance mode and cite lifecycle.json or ADR 0053`;
    }
  }

  const famStart = lines.findIndex((l) => /^## The family\b/i.test(l));
  if (famStart !== -1) {
    let famEnd = lines.length;
    for (let i = famStart + 1; i < lines.length; i += 1) {
      if (/^##\s+/.test(lines[i])) {
        famEnd = i;
        break;
      }
    }
    const famLines = lines.slice(famStart + 1, famEnd);
    const entries = lifecycleByName instanceof Map
      ? [...lifecycleByName.entries()]
      : Object.entries(lifecycleByName || {});
    for (const [name, entry] of entries) {
      if (entry?.lifecycle !== 'archived') continue;
      const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const nameRe = new RegExp(`(?<![\\w-])${escaped}(?![\\w-])`, 'i');
      for (const ln of famLines) {
        if (nameRe.test(ln) && !/\b(?:archived|retired)\b/i.test(ln)) {
          return `${repoMeta.name}: AGENTS.md ## The family lists archived repo '${name}' without 'archived' or 'retired' marker`;
        }
      }
    }
  }
  return null;
}

export function checkEncodingBuffer(raw, relPath) {
  if (raw.includes(0)) return [];
  let text;
  try {
    text = utf8Strict.decode(raw);
  } catch {
    return [`${relPath}: invalid UTF-8`];
  }
  return findMojibake(text).map((h) => `${relPath}:${h.line}: ${h.name}`);
}

export function runFamilyCheck(dirArg, { strictAgents = false } = {}) {
  const family = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8'));
  const lifecycleByName = loadLifecycleMap();
  const dir = dirArg || mkdtempSync(join(tmpdir(), 'avd-family-'));
  const banned = new RegExp(`(?<![\\w-])(${family.banned.map((b) => b.replace(/[.*+?^${}()|[\]\\-]/g, '\\$&')).join('|')})(?![\\w-])`, 'i');
  const canonicalSha256 = createHash('sha256').update(readFileSync(join(root, 'disclaimer.json'))).digest('hex');

  const problems = [];
  const warnings = [];
  for (const r of family.repos) {
    const lcEntry = lifecycleByName.get(r.name) || null;
    if (resolveLifecycle(r, lcEntry) === 'archived') continue;

    const repoPath = r.name === 'avd-ops' ? root : join(dir, r.name);
    if (!existsSync(join(repoPath, '.git'))) {
      execFileSync('git', ['clone', '-q', '--depth', '1', '--branch', r.branch, `https://github.com/${r.repo}.git`, repoPath]);
    }
    const readmeText = readFileSync(join(repoPath, 'README.md'), 'utf8');
    const readme = readmeText.split(/\r?\n/);
    const h1 = readme.findIndex((l) => l.startsWith('# '));
    const next = readme.slice(h1 + 1).find((l) => l.trim());
    if (r.name !== 'avd-ops') {
      if (next?.trim() !== family.brand_line) {
        problems.push(`${r.name}: README.md: the line under the title isn't the avd-ops brand line`);
      }
      if (!readmeText.includes('## How it connects')) {
        problems.push(`${r.name}: README.md: missing ## How it connects interlink section`);
      }
    }
    const hasVendoredDisclaimer = r.name !== 'avd-ops' && existsSync(join(repoPath, 'site', 'assets', 'disclaimer.json'));
    const noticeRes = checkReadmeNotice(readmeText, r, { hasVendoredDisclaimer });
    problems.push(...noticeRes.problems);
    warnings.push(...noticeRes.warnings);

    const vendorRes = checkVendoredDisclaimer(repoPath, r, canonicalSha256);
    problems.push(...vendorRes.problems);
    warnings.push(...vendorRes.warnings);

    const hygieneProblem = checkHygieneWorkflow(repoPath, r, lcEntry);
    if (hygieneProblem) problems.push(hygieneProblem);

    const kbCaptureProblem = checkKbCaptureWorkflow(repoPath, r, lcEntry);
    if (kbCaptureProblem) problems.push(kbCaptureProblem);

    const agentProblem = checkAgentInstructions(repoPath, r, lifecycleByName);
    if (agentProblem) {
      if (r.name === 'avd-ops' || strictAgents) problems.push(agentProblem);
      else warnings.push(agentProblem);
    }

    const files = execFileSync('git', ['-C', repoPath, 'ls-files'], { encoding: 'utf8' }).split('\n').filter(Boolean)
      .filter((f) => !(r.generated || []).some((g) => f.startsWith(g)));
    for (const f of files) {
      let raw;
      try { raw = readFileSync(join(repoPath, f)); } catch { continue; }
      if (raw.includes(0)) continue;

      if (TEXT_EXTENSIONS.has(extname(f).toLowerCase())) {
        for (const p of checkEncodingBuffer(raw, `${r.name}: ${f}`)) problems.push(p);
      }

      let text;
      try { text = utf8Strict.decode(raw); } catch { continue; }
      let scanText = text;
      if (r.name === 'avd-ops' && f === 'repos.json') {
        try {
          const parsed = JSON.parse(text);
          if (parsed && typeof parsed === 'object') {
            const { banned: _omitted, ...rest } = parsed;
            scanText = JSON.stringify(rest, null, 2);
          }
        } catch {
          scanText = text;
        }
      }
      scanText.split(/\r?\n/).forEach((line, i) => {
        if (banned.test(line)) problems.push(`${r.name}: ${f}:${i + 1}: names ${line.match(banned)[1]}`);
      });
    }
  }
  return { problems, warnings, count: family.repos.length };
}

const isMain = process.argv[1] && resolve(process.argv[1]) === resolve(fileURLToPath(import.meta.url));
if (isMain) {
  const at = process.argv.indexOf('--dir');
  const dirArg = at > 0 ? process.argv[at + 1] : undefined;
  const strictAgents = process.argv.includes('--strict-agents');
  const { problems, warnings, count } = runFamilyCheck(dirArg, { strictAgents });
  for (const w of warnings) console.log(`::warning::${w}`);
  for (const p of problems) console.log(`::error::${p}`);
  console.log(problems.length ? `${problems.length} problem(s) in the family` : `all ${count} repos present as avd-ops`);
  process.exit(problems.length ? 1 : 0);
}
