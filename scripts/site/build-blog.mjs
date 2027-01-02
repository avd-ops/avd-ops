// Builds site/blog/ (https://avd-ops.dev/blog/), SVG cover cards (site/blog/covers/*.svg),
// and site/blog/feed.xml from docs/blog/*.md.
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/build-blog.mjs           # write site/blog/
//   node scripts/site/build-blog.mjs --check   # fail if site/blog/ is out of date (CI)
import { readFileSync, writeFileSync, readdirSync, mkdirSync, rmSync, existsSync, realpathSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import { join } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { marked } from 'marked';
import katex from 'katex';
import { applyShell } from './apply-shell.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const SRC_DIR = join(root, 'docs/blog');
const OUT_DIR = join(root, 'site/blog');
const COVERS_DIR = join(OUT_DIR, 'covers');
const PROFILE = JSON.parse(readFileSync(join(root, 'brand/profile.json'), 'utf8'));
const MARK_SVG_INNER = readFileSync(join(root, 'site/assets/brand/mark.svg'), 'utf8')
  .replace(/^[\s\S]*?<svg[^>]*>/, '')
  .replace(/<\/svg>\s*$/, '')
  .split(/\r?\n/)
  .filter((l) => l.trim() && !l.includes('<!--'))
  .join('\n');

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const CATEGORY_ACCENT = {
  Architecture: PROFILE.colors['--brand'].dark,
  Benchmark: PROFILE.colors['--info'].dark,
  Governance: PROFILE.colors['--good'].dark,
  Announcement: PROFILE.colors['--accent-hover'].dark,
  Digest: PROFILE.colors['--tier'].dark,
  Engineering: PROFILE.colors['--brand'].dark,
  Math: PROFILE.colors['--accent-hover'].dark,
};

export const STANDARDS_REF_RE = /^(ref|obs|gap):[A-Za-z0-9][A-Za-z0-9._-]*(?:#[A-Za-z0-9][A-Za-z0-9._:-]*)?$/;

export function loadValidStandardsIds(indexPath = join(root, 'site/data/standards/index.json')) {
  if (!indexPath || !existsSync(indexPath)) {
    throw new Error(`standards index snapshot not found: ${indexPath}`);
  }
  let parsed;
  try {
    parsed = JSON.parse(readFileSync(indexPath, 'utf8'));
  } catch (err) {
    throw new Error(`invalid standards index JSON (${indexPath}): ${err.message}`);
  }
  if (!parsed || typeof parsed !== 'object' || !Array.isArray(parsed.references)) {
    throw new Error(`invalid standards index structure (${indexPath}): missing references array`);
  }
  const validIds = new Set();
  const deprecatedIds = new Set();
  const isDeprecated = (val) => val === true || (typeof val === 'object' && val !== null);
  for (const ref of parsed.references) {
    if (!ref || typeof ref.id !== 'string' || !ref.id) {
      throw new Error(`invalid reference entry in standards index (${indexPath})`);
    }
    const refId = `ref:${ref.id}`;
    validIds.add(refId);
    const refDeprecated = isDeprecated(ref.deprecated);
    if (refDeprecated) deprecatedIds.add(refId);
    if (ref.claims !== undefined && !Array.isArray(ref.claims)) {
      throw new Error(`invalid claims array for ${refId} in standards index (${indexPath})`);
    }
    for (const claim of ref.claims || []) {
      if (!claim || typeof claim.id !== 'string' || !claim.id) {
        throw new Error(`invalid claim entry for ${refId} in standards index (${indexPath})`);
      }
      const claimId = `${refId}#${claim.id}`;
      validIds.add(claimId);
      if (refDeprecated || isDeprecated(claim.deprecated)) deprecatedIds.add(claimId);
    }
  }
  if (parsed.observations !== undefined && !Array.isArray(parsed.observations)) {
    throw new Error(`invalid observations array in standards index (${indexPath})`);
  }
  for (const obs of parsed.observations || []) {
    if (!obs || typeof obs.id !== 'string' || !obs.id) {
      throw new Error(`invalid observation entry in standards index (${indexPath})`);
    }
    const obsId = `obs:${obs.id}`;
    validIds.add(obsId);
    if (isDeprecated(obs.deprecated)) deprecatedIds.add(obsId);
  }
  if (parsed.gaps !== undefined && !Array.isArray(parsed.gaps)) {
    throw new Error(`invalid gaps array in standards index (${indexPath})`);
  }
  for (const gap of parsed.gaps || []) {
    if (!gap || typeof gap.id !== 'string' || !gap.id) {
      throw new Error(`invalid gap entry in standards index (${indexPath})`);
    }
    const gapId = `gap:${gap.id}`;
    validIds.add(gapId);
    if (isDeprecated(gap.deprecated)) deprecatedIds.add(gapId);
  }
  return { validIds, deprecatedIds };
}

export function validateStandardsRefsExist(
  refs,
  validIds,
  { context = 'standardsRefs', allowDeprecated = false, deprecatedIds = new Set() } = {},
) {
  if (!Array.isArray(refs)) {
    throw new Error(`${context}: must be an array`);
  }
  if (!(validIds instanceof Set)) {
    throw new Error(`${context}: validIds must be a Set`);
  }
  for (const item of refs) {
    if (typeof item !== 'string' || !validIds.has(item)) {
      throw new Error(`${context}: unknown standards reference ID "${item}"`);
    }
    if (!allowDeprecated && deprecatedIds instanceof Set && deprecatedIds.has(item)) {
      throw new Error(`${context}: deprecated standards reference ID "${item}"`);
    }
  }
  return refs;
}

export function parseStandardsRefs(rawVal, context = 'standardsRefs') {
  let parsed;
  try {
    parsed = JSON.parse(rawVal);
  } catch {
    throw new Error(`${context}: must be a valid JSON array of ref:/obs:/gap: strings`);
  }
  if (!Array.isArray(parsed)) {
    throw new Error(`${context}: must be a JSON array`);
  }
  const seen = new Set();
  for (const item of parsed) {
    if (typeof item !== 'string' || !item) {
      throw new Error(`${context}: every entry must be a non-empty string`);
    }
    if (item.includes('..') || item.includes('//') || !STANDARDS_REF_RE.test(item)) {
      throw new Error(`${context}: invalid standards reference ID "${item}"`);
    }
    if (seen.has(item)) {
      throw new Error(`${context}: duplicate standards reference ID "${item}"`);
    }
    seen.add(item);
  }
  return parsed;
}

export function parseFrontMatter(raw) {
  const m = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/);
  const meta = {};
  if (m) {
    for (const line of m[1].split(/\r?\n/)) {
      const kv = line.match(/^(\w[\w-]*):\s*(.+)$/);
      if (!kv) continue;
      const key = kv[1];
      let val = kv[2].trim();
      if (key === 'standardsRefs') {
        meta[key] = parseStandardsRefs(val);
        continue;
      }
      if (val.startsWith('[') && val.endsWith(']')) {
        try {
          const parsed = JSON.parse(val);
          if (Array.isArray(parsed)) {
            meta[key] = parsed.map((s) => String(s).trim()).filter(Boolean);
            continue;
          }
        } catch {
          // Fall through to legacy flat-array parsing.
        }
        meta[key] = val.slice(1, -1).split(',').map((s) => s.trim().replace(/^"(.*)"$/, '$1')).filter(Boolean);
      } else if (val.startsWith('"') && val.endsWith('"')) {
        try {
          meta[key] = String(JSON.parse(val));
        } catch {
          meta[key] = val.replace(/^"(.*)"$/, '$1').replace(/\\"/g, '"');
        }
      } else {
        meta[key] = val;
      }
    }
  }
  return { meta, body: m ? raw.slice(m[0].length) : raw };
}

export function inferAutoTags(slug, body) {
  const tags = new Set();
  if (slug.includes('weekly-digest')) tags.add('weekly-digest');
  else if (slug.includes('daily-update')) tags.add('daily-digest');
  if (/^##\s+Releases\b/m.test(body)) tags.add('release');
  if (/^##\s+Features\b/m.test(body)) tags.add('features');
  if (/^##\s+Findings\b/m.test(body)) tags.add('findings');
  if (/^##\s+Fixes\b/m.test(body)) tags.add('fixes');
  if (!tags.size) tags.add('note');
  return [...tags];
}

export function inferAutoRepos(body, knownRepos) {
  const found = [];
  for (const name of knownRepos) {
    if (new RegExp(`\\b${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(body)) found.push(name);
  }
  return found;
}

export function computeReadTime(markdownBody) {
  const stripped = String(markdownBody || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`]*`/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/[#>*_|~-]+/g, ' ');
  const words = stripped.split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 220));
}

export function classifyKind(slug, tags) {
  if (slug.includes('weekly-digest') || slug.includes('daily-update')) return 'digest';
  if (tags.includes('weekly-digest') || tags.includes('daily-digest')) return 'digest';
  return 'story';
}

export function inferPrimaryCategory(meta, kind, tags) {
  if (meta.category && String(meta.category).trim()) return String(meta.category).trim();
  if (kind === 'digest') return 'Digest';
  if (tags.some((t) => ['architecture', 'landscape', 'ecosystem'].includes(t))) return 'Architecture';
  if (tags.some((t) => ['benchmark', 'benchmarks'].includes(t))) return 'Benchmark';
  if (tags.some((t) => ['governance', 'security', 'decision'].includes(t))) return 'Governance';
  if (tags.some((t) => ['math', 'mathematics', 'formal-methods'].includes(t))) return 'Math';
  if (tags.includes('announcement')) return 'Announcement';
  return 'Engineering';
}

function initialsFromName(name) {
  const parts = String(name || 'AVD').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'AV';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function toList(val) {
  if (Array.isArray(val)) return val.map((s) => String(s).trim()).filter(Boolean);
  if (typeof val === 'string' && val.trim()) return [val.trim()];
  return [];
}

function formatNameList(names) {
  if (names.length === 0) return '';
  if (names.length === 1) return names[0];
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names.slice(0, -1).join(', ')}, and ${names[names.length - 1]}`;
}

function lowerFirst(s) {
  const str = String(s || '');
  return /^[A-Z][a-z]/.test(str) ? str[0].toLowerCase() + str.slice(1) : str;
}

function renderAuthorLink(author, authorUrl) {
  if (authorUrl && /^(?:https?:\/\/|\/|[a-z0-9._-]+\/)/i.test(authorUrl)) {
    return `<a class="blog-author" href="${esc(authorUrl)}">${esc(author)}</a>`;
  }
  return `<span class="blog-author">${esc(author)}</span>`;
}

export function formatByline(post) {
  if (post.customByline) {
    return { text: post.customByline, html: esc(post.customByline) };
  }
  const writers = toList(post.writtenBy);
  const helpers = toList(post.assistedBy);
  const assistText = helpers.length ? ` (with help from ${formatNameList(helpers)})` : '';
  const authorLink = renderAuthorLink(post.author, post.authorUrl);
  if (!writers.length || (writers.length === 1 && writers[0].toLowerCase() === String(post.author || '').toLowerCase())) {
    const text = `${post.writtenRole} ${post.author}${assistText}.`;
    const html = `${esc(post.writtenRole)} ${authorLink}${esc(assistText)}.`;
    return { text, html };
  }
  const writerNames = formatNameList(writers);
  const roleLabel = lowerFirst(post.authorRole);
  const text = `${post.writtenRole} ${writerNames}; ${roleLabel} ${post.author}${assistText}.`;
  const html = `${esc(post.writtenRole)} <strong class="blog-writer">${esc(writerNames)}</strong>; ${esc(roleLabel)} ${authorLink}${esc(assistText)}.`;
  return { text, html };
}

function wrapCoverTitle(title, maxChars = 28, maxLines = 3) {
  const words = String(title || '').trim().split(/\s+/).filter(Boolean);
  const lines = [];
  let current = '';
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length <= maxChars || !current) {
      current = candidate;
    } else {
      lines.push(current);
      current = word;
      if (lines.length === maxLines - 1) break;
    }
  }
  const usedWords = lines.join(' ').split(/\s+/).filter(Boolean).length;
  const remaining = words.slice(usedWords).join(' ');
  if (remaining) {
    if (remaining.length <= maxChars + 2) {
      lines.push(remaining);
    } else {
      lines.push(`${remaining.slice(0, maxChars - 1).trimEnd()}...`);
    }
  }
  return lines.slice(0, maxLines);
}

export function renderCoverSvg(post) {
  const bg = PROFILE.colors['--brand-ink'].dark;
  const grid = PROFILE.colors['--grid'].dark;
  const fg = PROFILE.colors['--shell-fg'].dark;
  const muted = PROFILE.colors['--shell-muted'].dark;
  const hairline = PROFILE.colors['--accent-line'].dark;
  const accent = CATEGORY_ACCENT[post.primaryCategory] || PROFILE.colors['--brand'].dark;
  const normalizedTitle = String(post.title || '').trim().split(/\s+/).filter(Boolean).join(' ');
  const lines3 = wrapCoverTitle(post.title, 28, 3);
  const needsCompactWrap = lines3.join(' ') !== normalizedTitle;
  const titleLines = needsCompactWrap ? wrapCoverTitle(post.title, 34, 4) : lines3;
  const fontSize = needsCompactWrap ? 44 : titleLines.length >= 3 ? 52 : 58;
  const lineHeight = needsCompactWrap ? 54 : titleLines.length >= 3 ? 64 : 72;
  const startY = needsCompactWrap
    ? (titleLines.length >= 4 ? 230 : 258)
    : titleLines.length === 1 ? 305 : titleLines.length === 2 ? 275 : 245;
  const pillText = post.primaryCategory;
  const pillWidth = Math.max(120, Math.round(pillText.length * 12 + 38));
  const titleSpans = titleLines
    .map((line, i) => `<tspan x="80" y="${startY + i * lineHeight}">${esc(line)}</tspan>`)
    .join('');

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" role="img" aria-label="${esc(post.title)}">
  <defs>
    <pattern id="g" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" fill="none" stroke="${grid}" stroke-width="1"/>
    </pattern>
  </defs>
  <rect width="1200" height="630" fill="${bg}"/>
  <rect width="1200" height="630" fill="url(#g)"/>
  <rect x="0" y="0" width="1200" height="8" fill="${accent}"/>
  <g transform="translate(80 72) scale(0.56)">
    ${MARK_SVG_INNER}
  </g>
  <text x="152" y="109" fill="${fg}" font-family="'Schibsted Grotesk','Segoe UI',system-ui,sans-serif" font-size="30" font-weight="700" letter-spacing="-0.4">avd-ops</text>
  <rect x="${1120 - pillWidth}" y="78" width="${pillWidth}" height="44" rx="22" fill="${bg}" stroke="${accent}" stroke-width="2"/>
  <text x="${1120 - pillWidth / 2}" y="107" fill="${accent}" text-anchor="middle" font-family="'IBM Plex Mono',ui-monospace,monospace" font-size="18" font-weight="600">${esc(pillText)}</text>
  <text fill="${fg}" font-family="'Schibsted Grotesk','Segoe UI',system-ui,sans-serif" font-size="${fontSize}" font-weight="700" letter-spacing="-1.2">${titleSpans}</text>
  <line x1="80" y1="516" x2="1120" y2="516" stroke="${hairline}" stroke-width="1.5"/>
  <text x="80" y="562" fill="${muted}" font-family="'IBM Plex Mono',ui-monospace,monospace" font-size="21">${esc(post.date)}  ·  ${esc(post.readTimeLabel)}</text>
  <text x="1120" y="562" fill="${accent}" text-anchor="end" font-family="'IBM Plex Mono',ui-monospace,monospace" font-size="21" font-weight="600">avd-ops.dev/blog</text>
</svg>
`;
}

const VALID_MATH_TIERS = new Set(['machine-checked-lean', 'verified-numeric', 'proof-sketch', 'open-problem']);
const MATH_NOTE_RE = /^math\/[a-z0-9][a-z0-9-]{2,63}$/;

function loadMathCatalogIndex() {
  const catalogPath = join(root, 'math/catalog.yaml');
  const index = new Map();
  if (!existsSync(catalogPath)) return index;
  const text = readFileSync(catalogPath, 'utf8');
  const entries = text.split(/\r?\n  - id:\s*/).slice(1);
  for (const block of entries) {
    const dir = (block.match(/^\s*dir:\s*"?([^"\r\n]+)"?/m) || [])[1]?.trim();
    const tier = (block.match(/^\s*verificationTier:\s*"?([^"\r\n]+)"?/m) || [])[1]?.trim();
    const paper = (block.match(/^\s*paper:\s*"?([^"\r\n]+)"?/m) || [])[1]?.trim();
    const verifier = (block.match(/^\s*verifier:\s*"?([^"\r\n]+)"?/m) || [])[1]?.trim();
    if (dir) index.set(dir, { dir, verificationTier: tier || '', paper: paper || '', verifier: verifier || '' });
  }
  return index;
}

function makeSentinel(text) {
  let token = '';
  do {
    token = `AVD_TOK_${randomBytes(8).toString('hex')}`;
  } while (text.includes(token));
  return token;
}

function renderKatexMathml(latex, displayMode, contextLabel = 'blog') {
  let rendered;
  try {
    rendered = katex.renderToString(latex.trim(), {
      output: 'mathml',
      displayMode,
      trust: false,
      maxExpand: 1000,
      maxSize: 10,
      throwOnError: true,
    });
  } catch (err) {
    const snippet = latex.trim().slice(0, 80);
    throw new Error(`KaTeX render failed in ${contextLabel} (${snippet}): ${err.message}`);
  }
  if (/<style\b|\bstyle\s*=\s*["']/i.test(rendered)) {
    throw new Error(`KaTeX emitted forbidden inline style in ${contextLabel}: ${latex.trim().slice(0, 80)}`);
  }
  // Escape invisible MathML operator characters so generated HTML stays ASCII-safe
  // and passes check_hygiene.py without loosening its invisible-character guard.
  return rendered.replace(/[\u2061-\u2064]/g, (ch) => `&#x${ch.codePointAt(0).toString(16)};`);
}

export function renderMarkdownWithMath(markdown, contextLabel = 'blog') {
  let text = String(markdown || '');
  const sentinel = makeSentinel(text);
  const codeTokens = [];
  const stashCode = (match) => {
    const idx = codeTokens.length;
    codeTokens.push(match);
    return `${sentinel}_C${idx}_`;
  };

  // 1a. Shield CommonMark fenced code blocks (closing fence same char, length >= opening).
  const lines = text.split(/\r?\n/);
  const outLines = [];
  let i = 0;
  while (i < lines.length) {
    const open = lines[i].match(/^([ \t]{0,3})(`{3,}|~{3,})(.*)$/);
    if (open) {
      const fenceChar = open[2][0];
      const fenceLen = open[2].length;
      const block = [lines[i]];
      i += 1;
      while (i < lines.length) {
        block.push(lines[i]);
        const close = lines[i].match(/^[ \t]{0,3}(`+|~+)[ \t]*$/);
        if (close && close[1][0] === fenceChar && close[1].length >= fenceLen) {
          i += 1;
          break;
        }
        i += 1;
      }
      outLines.push(stashCode(block.join('\n')));
      continue;
    }
    // 1b. Shield 4-space / tab indented code blocks preceded by start or blank line.
    const prevBlank = outLines.length === 0 || outLines[outLines.length - 1].trim() === '';
    if (prevBlank && /^(?: {4}|\t)/.test(lines[i]) && lines[i].trim() !== '') {
      const block = [lines[i]];
      i += 1;
      while (i < lines.length && (lines[i].trim() === '' || /^(?: {4}|\t)/.test(lines[i]))) {
        block.push(lines[i]);
        i += 1;
      }
      outLines.push(stashCode(block.join('\n')));
      continue;
    }
    outLines.push(lines[i]);
    i += 1;
  }
  text = outLines.join('\n');

  // 1c. Shield inline backtick code spans (multi-backtick aware) before raw HTML so
  // placeholders like `<id>` or `<!-- ... -->` inside code spans take CommonMark precedence.
  text = text.replace(/(`+)([^\r\n]*?)\1/g, (m) => stashCode(m));

  // 1d. Shield raw HTML comments, raw <pre>/<code>/<script>/<style> blocks, and HTML tags.
  text = text.replace(/<!--[\s\S]*?-->/g, stashCode);
  text = text.replace(/<(pre|code|script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, stashCode);
  text = text.replace(/<\/?[A-Za-z][A-Za-z0-9-]*(?:\s(?:"[^"]*"|'[^']*'|[^>"'])*)?\/?>/g, stashCode);

  // 2. Render and shield display math $$...$$.
  const mathTokens = [];
  const stashMath = (latex, displayMode) => {
    const rendered = renderKatexMathml(latex, displayMode, contextLabel);
    const wrapped = displayMode ? `<div class="math-display">${rendered}</div>` : rendered;
    const idx = mathTokens.length;
    mathTokens.push(wrapped);
    return displayMode ? `\n\n${sentinel}_M${idx}_\n\n` : `${sentinel}_M${idx}_`;
  };

  text = text.replace(/\$\$([\s\S]+?)\$\$/g, (full, inner) => {
    if (!inner.trim()) return full;
    return stashMath(inner, true);
  });

  // 3. Scan inline math $...$ with currency-safe advance (rejected '$' advances by 1 char only).
  let scanned = '';
  let pos = 0;
  while (pos < text.length) {
    const ch = text[pos];
    if (ch !== '$') {
      scanned += ch;
      pos += 1;
      continue;
    }
    const prev = pos > 0 ? text[pos - 1] : '';
    const next = pos + 1 < text.length ? text[pos + 1] : '';
    if (prev === '\\' || /[A-Za-z0-9$]/.test(prev) || !next || /\s/.test(next) || next === '$') {
      scanned += ch;
      pos += 1;
      continue;
    }
    // Find nearest valid closing '$' before a blank line.
    let close = -1;
    for (let j = pos + 1; j < text.length; j += 1) {
      if (text[j] === '\n' && j + 1 < text.length && /^[ \t]*\n/.test(text.slice(j + 1))) break;
      if (text[j] === '$' && text[j - 1] !== '\\') {
        close = j;
        break;
      }
    }
    if (close === -1) {
      scanned += ch;
      pos += 1;
      continue;
    }
    const inner = text.slice(pos + 1, close);
    const afterClose = close + 1 < text.length ? text[close + 1] : '';
    const looksLikeCurrency =
      /^[0-9][0-9,._]*\s+[A-Za-z]/.test(inner) ||
      /^[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{2})?$/.test(inner) ||
      /^[0-9][0-9,._]*[-–][0-9][0-9,._]*$/.test(inner);
    if (!inner || /\s$/.test(inner) || /\\$/.test(inner) || /[0-9$]/.test(afterClose) || looksLikeCurrency) {
      // Advance ONLY past the opening '$' so a later formula on the same line still parses!
      scanned += ch;
      pos += 1;
      continue;
    }
    scanned += stashMath(inner, false);
    pos = close + 1;
  }
  text = scanned;

  const codeRe = new RegExp(`${sentinel}_C(\\d+)_`, 'g');
  const mathBlockRe = new RegExp(`<p>\\s*${sentinel}_M(\\d+)_\\s*<\\/p>`, 'g');
  const mathInlineRe = new RegExp(`${sentinel}_M(\\d+)_`, 'g');

  // 4. Restore code tokens BEFORE Marked parses markdown so code blocks/inline code render normally.
  text = text.replace(codeRe, (m, idxStr) => {
    const idx = Number(idxStr);
    return idx < codeTokens.length ? codeTokens[idx] : m;
  });

  // 5. Parse Markdown with Marked (GFM).
  let html = marked.parse(text, { gfm: true });

  // 6. Restore math HTML5 MathML tokens with bounds checking.
  html = html.replace(mathBlockRe, (m, idxStr) => {
    const idx = Number(idxStr);
    return idx < mathTokens.length ? mathTokens[idx] : m;
  });
  html = html.replace(mathInlineRe, (m, idxStr) => {
    const idx = Number(idxStr);
    return idx < mathTokens.length ? mathTokens[idx] : m;
  });
  return html;
}

export function loadPosts(srcDir = SRC_DIR, { standardsIndexPath = join(root, 'site/data/standards/index.json') } = {}) {
  if (!existsSync(srcDir)) return [];
  const knownRepos = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8')).repos.map((r) => r.name);
  const mathCatalog = loadMathCatalogIndex();
  let standardsIndex = null;
  const posts = [];
  for (const file of readdirSync(srcDir).sort()) {
    if (!file.endsWith('.md') || file === 'README.md') continue;
    const raw = readFileSync(join(srcDir, file), 'utf8');
    const { meta, body } = parseFrontMatter(raw);
    const slug = file.replace(/\.md$/, '');
    const dateMatch = slug.match(/^(\d{4}-\d{2}-\d{2})/);
    const date = meta.date || (dateMatch ? dateMatch[1] : '1970-01-01');
    const title = meta.title || (body.match(/^# (.+)$/m) || [, slug])[1];
    const summary = meta.summary || '';
    const repos = Array.isArray(meta.repos) && meta.repos.length ? meta.repos : inferAutoRepos(body, knownRepos);
    const tags = Array.isArray(meta.tags) && meta.tags.length ? meta.tags : inferAutoTags(slug, body);
    const cleanBody = body.replace(/^# .+\r?\n+/, '');
    const readTime = computeReadTime(cleanBody);
    const readTimeLabel = `${readTime} min read`;
    const kind = classifyKind(slug, tags);
    const primaryCategory = inferPrimaryCategory(meta, kind, tags);
    const author = meta.author || 'Nick Prignano';
    const authorUrl = meta.authorUrl || 'https://github.com/nickprignano';
    const writtenByList = toList(meta.writtenBy);
    const writtenBy = writtenByList.length ? writtenByList : [kind === 'digest' ? 'avd-ops auto-blog' : 'Gemini'];
    const writtenRole = meta.writtenRole || (kind === 'digest' ? 'Generated by' : 'Researched & written by');
    const authorRole = meta.role || meta.reviewedRole || (kind === 'digest' ? 'reviewed by' : 'proposed, edited & reviewed by');
    const assistedBy = toList(meta.assistedBy);
    const customByline = meta.byline ? String(meta.byline).trim() : '';
    const byline = formatByline({ author, authorUrl, authorRole, writtenBy, writtenRole, assistedBy, customByline });
    const series = meta.series !== undefined && meta.series !== null ? String(meta.series).trim() : '';
    const seriesPart = meta.seriesPart !== undefined && meta.seriesPart !== null ? String(meta.seriesPart).trim() : '';
    const rawMathNote = meta.mathNote !== undefined && meta.mathNote !== null ? String(meta.mathNote).trim() : '';
    const rawMathStatus = meta.mathStatus !== undefined && meta.mathStatus !== null ? String(meta.mathStatus).trim() : '';
    if (rawMathNote) {
      if (!MATH_NOTE_RE.test(rawMathNote)) {
        throw new Error(`${file}: invalid mathNote path ${JSON.stringify(rawMathNote)}`);
      }
      const catalogEntry = mathCatalog.get(rawMathNote);
      if (!catalogEntry) {
        throw new Error(`${file}: mathNote ${JSON.stringify(rawMathNote)} not found in math/catalog.yaml`);
      }
      if (rawMathStatus && rawMathStatus !== catalogEntry.verificationTier) {
        throw new Error(`${file}: mathStatus ${JSON.stringify(rawMathStatus)} != catalog tier ${JSON.stringify(catalogEntry.verificationTier)}`);
      }
    }
    if (rawMathStatus && !VALID_MATH_TIERS.has(rawMathStatus)) {
      throw new Error(`${file}: invalid mathStatus ${JSON.stringify(rawMathStatus)}`);
    }
    const mathNote = rawMathNote;
    const mathStatus = rawMathStatus;
    const standardsRefs = Array.isArray(meta.standardsRefs) ? meta.standardsRefs : [];
    if (standardsRefs.length) {
      if (!standardsIndex) {
        standardsIndex = loadValidStandardsIds(standardsIndexPath);
      }
      validateStandardsRefsExist(standardsRefs, standardsIndex.validIds, {
        context: `${file} standardsRefs`,
        deprecatedIds: standardsIndex.deprecatedIds,
      });
    }
    const htmlBody = renderMarkdownWithMath(cleanBody, slug);
    posts.push({
      file,
      slug,
      url: `${slug}.html`,
      coverUrl: `covers/${slug}.svg`,
      date,
      title,
      summary,
      repos,
      tags,
      standardsRefs,
      readTime,
      readTimeLabel,
      kind,
      primaryCategory,
      author,
      authorRole,
      authorUrl,
      writtenBy,
      writtenRole,
      assistedBy,
      customByline,
      byline,
      series,
      seriesPart,
      mathNote,
      mathStatus,
      image: meta.image,
      imageAlt: meta.imageAlt,
      htmlBody,
    });
  }
  posts.sort((a, b) => b.date.localeCompare(a.date) || b.slug.localeCompare(a.slug));
  return posts;
}

function socialHead({ title, description, url, type = 'website', publishedDate = null, image: file = 'social-1200x630.png', imageAlt = 'avd-ops' }) {
  const image = esc(`https://avd-ops.dev/assets/${file}`);
  return `<link rel="canonical" href="${esc(url)}">
<meta property="og:type" content="${esc(type)}">
<meta property="og:site_name" content="avd-ops">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(description)}">
<meta property="og:url" content="${esc(url)}">
<meta property="og:image" content="${image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${esc(imageAlt)}">
${publishedDate ? `<meta property="article:published_time" content="${esc(publishedDate)}">\n` : ''}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(title)}">
<meta name="twitter:description" content="${esc(description)}">
<meta name="twitter:image" content="${image}">
`;
}

function wrapPage({ title, description, current, bodyHtml, extraHead = '', mainClass = 'blog-page' }) {
  const shell = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${esc(title)} | avd-ops</title>
<meta name="description" content="${esc(description)}">
${extraHead}<!-- shell:head -->
<!-- /shell:head -->
</head>
<body class="shell">
<!-- Generated by scripts/site/build-blog.mjs from docs/blog/. Do not edit; rebuild instead. -->
<!-- shell:top -->
<!-- /shell:top -->
<main id="main" class="${mainClass}">
${bodyHtml}
</main>
<!-- shell:foot -->
<!-- /shell:foot -->
</body>
</html>
`;
  return applyShell(shell, current);
}

function renderCardAttrs(p) {
  return `data-blog-card data-kind="${esc(p.kind)}" data-category="${esc(p.primaryCategory)}" data-repos="${esc(p.repos.join(','))}"`;
}

export function buildIndexHtml(posts) {
  const categories = [...new Set(posts.map((p) => p.primaryCategory))].sort();
  const allRepos = [...new Set(posts.flatMap((p) => p.repos))].sort();
  const storyCount = posts.filter((p) => p.kind === 'story').length;
  const digestCount = posts.filter((p) => p.kind === 'digest').length;
  const featured = posts.find((p) => p.kind === 'story') || posts[0] || null;
  const gridPosts = featured ? posts.filter((p) => p.slug !== featured.slug) : [];

  const filtersHtml = posts.length
    ? `<div class="blog-toolbar" data-blog-filters>
<div class="blog-kind-tabs" role="group" aria-label="Post type">
<button class="blog-kind-btn" type="button" data-filter-kind="all" aria-pressed="true">All <span class="num">${posts.length}</span></button>
<button class="blog-kind-btn" type="button" data-filter-kind="story" aria-pressed="false">Stories <span class="num">${storyCount}</span></button>
<button class="blog-kind-btn" type="button" data-filter-kind="digest" aria-pressed="false">Digests <span class="num">${digestCount}</span></button>
</div>
<div class="blog-topic-pills" role="group" aria-label="Filter by topic">
<button class="chip rm-chip-btn" type="button" data-filter-category="all" aria-pressed="true">All topics</button>
${categories.map((c) => `<button class="chip rm-chip-btn" type="button" data-filter-category="${esc(c)}" aria-pressed="false">${esc(c)}</button>`).join('\n')}
</div>
<label class="blog-repo-filter"><span>Repo</span><select data-filter-repo aria-label="Filter by repository">
<option value="all">All repos</option>
${allRepos.map((r) => `<option value="${esc(r)}">${esc(r)}</option>`).join('\n')}
</select></label>
<div class="rm-filter-status" hidden>
<span class="rm-filter-summary" data-filter-summary></span>
<button class="chip rm-chip-btn" type="button" data-filter-reset>Clear filters</button>
</div>
</div>`
    : '';

  const featuredHtml = featured
    ? `<article class="blog-featured" id="post-${esc(featured.slug)}" ${renderCardAttrs(featured)}>
<a class="blog-cover-link" href="${esc(featured.url)}" tabindex="-1" aria-hidden="true"><img class="blog-cover" src="${esc(featured.coverUrl)}" alt="" width="1200" height="630"></a>
<div class="blog-featured-body">
<div class="blog-meta"><span class="blog-cat">${esc(featured.primaryCategory)}</span><span class="blog-badge">Featured</span></div>
<h2><a href="${esc(featured.url)}">${esc(featured.title)}</a></h2>
${featured.summary ? `<p class="blog-summary">${esc(featured.summary)}</p>` : ''}
<p class="blog-date"><time datetime="${esc(featured.date)}">${esc(featured.date)}</time> &middot; ${esc(featured.readTimeLabel)}</p>
</div>
</article>`
    : '';

  const gridCards = gridPosts
    .map(
      (p) => `<article class="blog-card" id="post-${esc(p.slug)}" ${renderCardAttrs(p)}>
<a class="blog-cover-link" href="${esc(p.url)}" tabindex="-1" aria-hidden="true"><img class="blog-cover" src="${esc(p.coverUrl)}" alt="" width="1200" height="630" loading="lazy"></a>
<div class="blog-card-body">
<div class="blog-meta"><span class="blog-cat">${esc(p.primaryCategory)}</span><time datetime="${esc(p.date)}">${esc(p.date)}</time><span>${esc(p.readTimeLabel)}</span></div>
<h3><a href="${esc(p.url)}">${esc(p.title)}</a></h3>
${p.summary ? `<p class="blog-summary">${esc(p.summary)}</p>` : ''}
</div>
</article>`
    )
    .join('\n');

  const bodyHtml = `<header class="blog-head">
<div class="blog-head-row">
<h1>Engineering notes, releases, and digests.</h1>
<a class="blog-feed-link" href="feed.xml">Atom feed</a>
</div>
<p class="lede">Stories, architecture notes, and weekly digests from public releases, merged pull requests, and decision records across the avd-ops repositories.</p>
</header>
${filtersHtml}
<section aria-label="Blog posts">
${featuredHtml}
${gridCards ? `<div class="blog-grid">\n${gridCards}\n</div>` : ''}
${posts.length ? '<p class="blog-empty" data-blog-empty hidden>No posts match the current filters.</p>' : '<p>No blog posts yet.</p>'}
</section>`;

  const title = 'Blog & updates';
  const description = 'Engineering notes, architecture deep dives, and weekly digests across the avd-ops repositories.';
  return wrapPage({
    title,
    description,
    current: 'blog/index.html',
    extraHead: `${socialHead({ title, description, url: 'https://avd-ops.dev/blog/', type: 'website' })}<link rel="alternate" type="application/atom+xml" title="avd-ops blog" href="feed.xml">\n<script src="../assets/blog.js" defer></script>\n`,
    bodyHtml,
  });
}

export function renderSeriesBox(post) {
  if (!post.series && !post.mathNote) return '';
  const parts = [];
  if (post.series) {
    const partLabel = post.seriesPart !== '' && post.seriesPart !== undefined && post.seriesPart !== null
      ? ` &middot; Part ${esc(post.seriesPart)}`
      : '';
    parts.push(`<strong class="blog-series-title">${esc(post.series)}${partLabel}</strong>`);
  }
  if (post.mathStatus) {
    parts.push(`<span class="blog-badge blog-math-tier">${esc(post.mathStatus)}</span>`);
  }
  const links = [];
  if (post.mathNote && MATH_NOTE_RE.test(post.mathNote)) {
    const base = `https://github.com/avd-ops/avd-ops/blob/main/${post.mathNote}`;
    if (existsSync(join(root, post.mathNote, 'paper.md'))) {
      links.push(`<a href="${esc(base)}/paper.md">paper.md</a>`);
    }
    if (existsSync(join(root, post.mathNote, 'verify.py'))) {
      links.push(`<a href="${esc(base)}/verify.py">verify.py</a>`);
    }
    if (links.length) {
      links.push('<span class="blog-series-license">prose CC BY-SA 4.0; code MIT</span>');
    }
  }
  const linksHtml = links.length ? `<span class="blog-series-links">${links.join(' &middot; ')}</span>` : '';
  return `<aside class="blog-series-box" aria-label="Series and verification">
<div class="blog-series-meta">${parts.join(' ')}</div>
${linksHtml}
</aside>`;
}

export function buildPostHtml(post) {
  const repoChips = post.repos.map((r) => `<span class="chip mono">${esc(r)}</span>`).join(' ');
  const tagChips = post.tags.map((t) => `<span class="chip">${esc(t)}</span>`).join(' ');
  const initials = initialsFromName(post.author);
  const seriesBox = renderSeriesBox(post);

  const bodyHtml = `<article class="blog-article">
<p class="blog-back"><a href="index.html">&larr; All posts</a></p>
<header class="blog-post-head">
<div class="blog-meta"><span class="blog-cat">${esc(post.primaryCategory)}</span><time datetime="${esc(post.date)}">${esc(post.date)}</time><span>${esc(post.readTimeLabel)}</span></div>
<h1>${esc(post.title)}</h1>
${post.summary ? `<p class="lede">${esc(post.summary)}</p>` : ''}
<div class="blog-byline">
<span class="blog-avatar" aria-hidden="true">${esc(initials)}</span>
<p class="blog-byline-text">${post.byline.html}</p>
</div>
</header>
${seriesBox ? `${seriesBox}\n` : ''}<figure class="blog-post-cover"><img src="${esc(post.coverUrl)}" alt="" width="1200" height="630"></figure>
<div class="blog-post">
${post.htmlBody}
</div>
<footer class="blog-foot">
${repoChips ? `<div class="blog-foot-group"><span class="blog-foot-lbl">Repositories</span><div class="chips">${repoChips}</div></div>` : ''}
${tagChips ? `<div class="blog-foot-group"><span class="blog-foot-lbl">Topics</span><div class="chips">${tagChips}</div></div>` : ''}
<p class="blog-foot-links"><a href="index.html">&larr; Back to all posts</a> &middot; <a href="feed.xml">Atom feed</a></p>
</footer>
</article>`;

  const description = post.summary || post.title;
  return wrapPage({
    title: post.title,
    description,
    current: `blog/${post.url}`,
    extraHead: `${socialHead({ title: post.title, description, url: `https://avd-ops.dev/blog/${post.url}`, type: 'article', publishedDate: post.date, image: post.image, imageAlt: post.imageAlt })}<link rel="alternate" type="application/atom+xml" title="avd-ops blog" href="feed.xml">\n`,
    bodyHtml,
  });
}

export function buildFeedXml(posts) {
  const latest = posts.slice(0, 20);
  const updated = latest[0]?.date ? `${latest[0].date}T00:00:00Z` : '2026-01-01T00:00:00Z';
  const entries = latest.map((p) => `  <entry>
    <title>${esc(p.title)}</title>
    <link href="https://avd-ops.dev/blog/${esc(p.url)}"/>
    <id>https://avd-ops.dev/blog/${esc(p.url)}</id>
    <updated>${esc(p.date)}T00:00:00Z</updated>
    <author>
      <name>${esc(p.byline.text.replace(/\.$/, ''))}</name>${p.authorUrl ? `\n      <uri>${esc(p.authorUrl)}</uri>` : ''}
    </author>
    <summary>${esc(p.summary || p.title)}</summary>
    <content type="html">${esc(p.htmlBody.replace(/<annotation encoding="application\/x-tex">[\s\S]*?<\/annotation>/g, ''))}</content>
  </entry>`).join('\n');

  return `<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>avd-ops blog</title>
  <subtitle>Major updates, features and findings across the avd-ops repositories.</subtitle>
  <link href="https://avd-ops.dev/blog/feed.xml" rel="self"/>
  <link href="https://avd-ops.dev/blog/"/>
  <id>https://avd-ops.dev/blog/</id>
  <updated>${esc(updated)}</updated>
${entries}
</feed>
`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const check = process.argv.includes('--check');
  const posts = loadPosts();
  const expected = new Map([
    ['index.html', buildIndexHtml(posts)],
    ['feed.xml', buildFeedXml(posts)],
    ...posts.map((p) => [p.url, buildPostHtml(p)]),
  ]);
  const expectedCovers = new Map(posts.map((p) => [`${p.slug}.svg`, renderCoverSvg(p)]));

  if (check) {
    if (!existsSync(OUT_DIR)) {
      console.error('site/blog/ does not exist; run node scripts/site/build-blog.mjs');
      process.exit(1);
    }
    const existingFiles = new Set(readdirSync(OUT_DIR).filter((name) => name !== 'covers'));
    const stale = [];
    for (const [name, content] of expected) {
      const target = join(OUT_DIR, name);
      if (!existsSync(target) || readFileSync(target, 'utf8') !== content) stale.push(name);
      existingFiles.delete(name);
    }
    for (const extra of existingFiles) stale.push(`extra:${extra}`);

    if (!existsSync(COVERS_DIR)) {
      stale.push('covers/');
    } else {
      const existingCovers = new Set(readdirSync(COVERS_DIR));
      for (const [name, content] of expectedCovers) {
        const target = join(COVERS_DIR, name);
        if (!existsSync(target) || readFileSync(target, 'utf8') !== content) stale.push(`covers/${name}`);
        existingCovers.delete(name);
      }
      for (const extra of existingCovers) stale.push(`extra:covers/${extra}`);
    }

    if (stale.length) {
      console.error(`site/blog/ is out of date (${stale.join(', ')}); run node scripts/site/build-blog.mjs`);
      process.exit(1);
    }
    console.log(`site/blog/ is up to date (${posts.length} posts, ${expectedCovers.size} covers)`);
    process.exit(0);
  }

  mkdirSync(COVERS_DIR, { recursive: true });
  for (const existing of readdirSync(OUT_DIR)) {
    if (existing === 'covers') continue;
    if (!expected.has(existing)) rmSync(join(OUT_DIR, existing), { force: true });
  }
  for (const [name, content] of expected) {
    writeFileSync(join(OUT_DIR, name), content);
  }
  for (const existing of readdirSync(COVERS_DIR)) {
    if (!expectedCovers.has(existing)) rmSync(join(COVERS_DIR, existing), { force: true });
  }
  for (const [name, content] of expectedCovers) {
    writeFileSync(join(COVERS_DIR, name), content);
  }
  console.log(`wrote site/blog/ (${posts.length} posts, ${expectedCovers.size} covers)`);
}
