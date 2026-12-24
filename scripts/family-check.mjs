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
import { readFileSync, readdirSync, mkdtempSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DISCLAIMER } from './site/disclaimer.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const noticePhrase = DISCLAIMER.summaryLong;
const utf8Strict = new TextDecoder('utf-8', { fatal: true });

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

export function checkHygieneWorkflow(repoPath, repoMeta) {
  if (repoMeta.maturity === 'parked') return null;
  const wfDir = join(repoPath, '.github', 'workflows');
  if (!existsSync(wfDir)) {
    return `${repoMeta.name}: missing .github/workflows/ calling reusable-hygiene.yml (decision 0046)`;
  }
  const files = readdirSync(wfDir).filter((f) => f.endsWith('.yml') || f.endsWith('.yaml'));
  let sawUnpinned = false;
  for (const f of files) {
    let text;
    try { text = readFileSync(join(wfDir, f), 'utf8'); } catch { continue; }
    if (repoMeta.name === 'avd-ops') {
      if (LOCAL_HYGIENE_RE.test(text)) return null;
    } else {
      if (PINNED_HYGIENE_RE.test(text)) return null;
      if (ANY_HYGIENE_RE.test(text)) sawUnpinned = true;
    }
  }
  if (sawUnpinned) {
    return `${repoMeta.name}: calls reusable-hygiene.yml without a 40-char commit SHA pin (decision 0046)`;
  }
  return `${repoMeta.name}: active repo missing SHA-pinned reusable-hygiene.yml caller (decision 0046)`;
}

export function checkKbCaptureWorkflow(repoPath, repoMeta) {
  if (repoMeta.maturity === 'parked') return null;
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

export function runFamilyCheck(dirArg) {
  const family = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8'));
  const dir = dirArg || mkdtempSync(join(tmpdir(), 'avd-family-'));
  const banned = new RegExp(`(?<![\\w-])(${family.banned.map((b) => b.replace(/[.*+?^${}()|[\]\\-]/g, '\\$&')).join('|')})(?![\\w-])`, 'i');

  const problems = [];
  for (const r of family.repos) {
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
    if (!readmeText.includes(noticePhrase)) {
      problems.push(`${r.name}: README.md: missing notice "${noticePhrase}"`);
    }

    const hygieneProblem = checkHygieneWorkflow(repoPath, r);
    if (hygieneProblem) problems.push(hygieneProblem);

    const kbCaptureProblem = checkKbCaptureWorkflow(repoPath, r);
    if (kbCaptureProblem) problems.push(kbCaptureProblem);

    const files = execFileSync('git', ['-C', repoPath, 'ls-files'], { encoding: 'utf8' }).split('\n').filter(Boolean)
      .filter((f) => !(r.generated || []).some((g) => f.startsWith(g)))
      .filter((f) => !(r.name === 'avd-ops' && f === 'repos.json'));   // the banned list itself
    for (const f of files) {
      let raw;
      try { raw = readFileSync(join(repoPath, f)); } catch { continue; }
      if (raw.includes(0)) continue;

      if (TEXT_EXTENSIONS.has(extname(f).toLowerCase())) {
        for (const p of checkEncodingBuffer(raw, `${r.name}: ${f}`)) problems.push(p);
      }

      let text;
      try { text = utf8Strict.decode(raw); } catch { continue; }
      text.split(/\r?\n/).forEach((line, i) => {
        if (banned.test(line)) problems.push(`${r.name}: ${f}:${i + 1}: names ${line.match(banned)[1]}`);
      });
    }
  }
  return { problems, count: family.repos.length };
}

const isMain = process.argv[1] && resolve(process.argv[1]) === resolve(fileURLToPath(import.meta.url));
if (isMain) {
  const at = process.argv.indexOf('--dir');
  const dirArg = at > 0 ? process.argv[at + 1] : undefined;
  const { problems, count } = runFamilyCheck(dirArg);
  for (const p of problems) console.log(`::error::${p}`);
  console.log(problems.length ? `${problems.length} problem(s) in the family` : `all ${count} repos present as avd-ops`);
  process.exit(problems.length ? 1 : 0);
}
