// Tests for the auto-blog (scripts/site/draft-blog.mjs and scripts/site/build-blog.mjs).
// Run: node --test tests/blog.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, existsSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  isBotOrNoisePr,
  classifyPr,
  sanitizeText,
  formatDigestMarkdown,
  shiftIsoDate,
  isValidIsoDate,
  parseDigestRange,
  listDigestWindows,
  latestDigestEndDate,
  defaultDigestRange,
  fetchPages,
} from '../scripts/site/draft-blog.mjs';
import {
  loadPosts,
  loadValidStandardsIds,
  buildFeedXml,
  buildPostHtml,
  inferAutoTags,
  inferAutoRepos,
  inferPrimaryCategory,
  formatByline,
  parseFrontMatter,
  renderCoverSvg,
  renderMarkdownWithMath,
  renderSeriesBox,
  STANDARDS_REF_RE,
  validateStandardsRefsExist,
} from '../scripts/site/build-blog.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));

test('site/blog/ is up to date with docs/blog/ (scripts/site/build-blog.mjs --check)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-blog.mjs'), '--check'], { stdio: 'pipe' });
  assert.ok(existsSync(join(root, 'site/blog/index.html')), 'site/blog/index.html');
  assert.ok(existsSync(join(root, 'site/blog/feed.xml')), 'site/blog/feed.xml');
});

test('blog posts, cover SVGs, index UI, and Atom feed render with required metadata', () => {
  const posts = loadPosts();
  assert.ok(posts.length >= 1, 'at least one blog post exists');
  const feed = readFileSync(join(root, 'site/blog/feed.xml'), 'utf8');
  assert.match(feed, /^<\?xml version="1\.0" encoding="utf-8"\?>/);
  assert.match(feed, /<feed xmlns="http:\/\/www\.w3\.org\/2005\/Atom">/);
  assert.ok(existsSync(join(root, 'site/assets/social-1200x630.png')), 'site/assets/social-1200x630.png');

  const indexHtml = readFileSync(join(root, 'site/blog/index.html'), 'utf8');
  assert.match(indexHtml, /class="blog-featured"/, 'featured card rendered on index');
  assert.match(indexHtml, /class="blog-grid"/, '2-column grid rendered on index');
  assert.match(indexHtml, /data-filter-kind="story"/, 'story filter button');
  assert.match(indexHtml, /data-filter-kind="digest"/, 'digest filter button');
  assert.match(indexHtml, /data-filter-category="all"/, 'category filter pills');
  assert.match(indexHtml, /<select data-filter-repo/, 'compact repo dropdown');
  assert.doesNotMatch(indexHtml, /class="blog-byline"/, 'bylines stay off index cards');

  const feedPosts = posts.slice(0, 20);
  assert.equal((feed.match(/<entry>/g) || []).length, feedPosts.length, 'feed entry count matches 20-post cap');
  for (const p of feedPosts) {
    assert.ok(feed.includes(`https://avd-ops.dev/blog/${p.url}`), `feed includes ${p.url}`);
    const expectedAuthorName = p.byline.text.replace(/\.$/, '').replace(/&/g, '&amp;');
    assert.ok(feed.includes(`<author>\n      <name>${expectedAuthorName}</name>`), `feed includes author for ${p.url}`);
  }

  for (const p of posts) {
    assert.ok(p.readTime >= 1, `${p.url}: positive readTime`);
    assert.ok(p.kind === 'story' || p.kind === 'digest', `${p.url}: valid kind`);
    assert.ok(p.primaryCategory, `${p.url}: primaryCategory`);
    assert.ok(existsSync(join(root, 'site/blog/covers', `${p.slug}.svg`)), `${p.url}: cover SVG exists`);
    const html = readFileSync(join(root, 'site/blog', p.url), 'utf8');
    assert.match(html, /class="blog-byline"/, `${p.url}: author byline`);
    assert.match(html, /class="blog-foot"/, `${p.url}: post footer`);
    assert.match(html, /<link rel="canonical" href="https:\/\/avd-ops\.dev\/blog\//, `${p.url}: canonical`);
    assert.match(html, /<meta property="og:title" content="/, `${p.url}: og:title`);
    assert.match(html, /<meta property="og:description" content="/, `${p.url}: og:description`);
    const image = p.image || 'social-1200x630.png';
    assert.ok(existsSync(join(root, 'site/assets', image)), `${p.url}: site/assets/${image} exists`);
    assert.ok(html.includes(`<meta property="og:image" content="https://avd-ops.dev/assets/${image}">`), `${p.url}: og:image`);
    assert.ok(html.includes(`<meta name="twitter:image" content="https://avd-ops.dev/assets/${image}">`), `${p.url}: twitter:image`);
    assert.match(html, /<meta name="twitter:card" content="summary_large_image">/, `${p.url}: twitter:card`);
    const beforeArticle = html.split('<div class="blog-post">')[0];
    assert.doesNotMatch(beforeArticle, /class="chip mono"/, `${p.url}: repo chips moved out of header to footer`);
  }
  const landscapeHtml = readFileSync(join(root, 'site/blog/2026-12-21-avd-deployment-landscape.html'), 'utf8');
  assert.ok(
    landscapeHtml.includes('Researched &amp; written by <strong class="blog-writer">Gemini</strong>; proposed, edited &amp; reviewed by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a> (with help from Claude).'),
    'landscape post credits Gemini, Nick Prignano, and Claude'
  );
  const autoBlogHtml = readFileSync(join(root, 'site/blog/2026-11-20-auto-blog-launch.html'), 'utf8');
  assert.ok(
    autoBlogHtml.includes('Researched &amp; written by <strong class="blog-writer">Gemini</strong>; proposed, edited &amp; reviewed by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a>.'),
    'auto-blog launch post uses default Gemini + Nick byline'
  );
  assert.doesNotMatch(autoBlogHtml, /with help from/, 'auto-blog launch post does not show helper suffix');
  const w365Html = readFileSync(join(root, 'site/blog/2026-12-28-windows-365-iac-landscape.html'), 'utf8');
  assert.ok(
    w365Html.includes('Researched &amp; written by <strong class="blog-writer">Gemini</strong>; proposed, edited &amp; reviewed by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a> (with help from Claude and Grok).'),
    'Windows 365 IaC post credits Gemini, Nick Prignano, Claude, and Grok'
  );
  const digestHtml = readFileSync(join(root, 'site/blog/2026-12-17-weekly-digest.html'), 'utf8');
  assert.ok(
    digestHtml.includes('Generated by <strong class="blog-writer">avd-ops auto-blog</strong>; reviewed by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a>.'),
    'digest post uses auto-blog + Nick byline'
  );

  const emptyFeed = buildFeedXml([]);
  assert.match(emptyFeed, /<updated>2026-01-01T00:00:00Z<\/updated>/);
});

test('formatByline and parseFrontMatter handle roles, helpers, overrides, and URL safety', () => {
  const storyDefault = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    authorRole: 'proposed, edited & reviewed by',
    writtenBy: ['Gemini'],
    writtenRole: 'Researched & written by',
    assistedBy: [],
  });
  assert.equal(storyDefault.text, 'Researched & written by Gemini; proposed, edited & reviewed by Nick Prignano.');
  assert.equal(
    storyDefault.html,
    'Researched &amp; written by <strong class="blog-writer">Gemini</strong>; proposed, edited &amp; reviewed by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a>.'
  );

  const oneHelper = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    authorRole: 'Proposed, edited & reviewed by',
    writtenBy: 'Gemini',
    writtenRole: 'Researched & written by',
    assistedBy: ['Claude'],
  });
  assert.equal(oneHelper.text, 'Researched & written by Gemini; proposed, edited & reviewed by Nick Prignano (with help from Claude).');

  const multiHelper = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    authorRole: 'proposed, edited & reviewed by',
    writtenBy: ['Gemini'],
    writtenRole: 'Researched & written by',
    assistedBy: ['Claude', 'Codex'],
  });
  assert.equal(multiHelper.text, 'Researched & written by Gemini; proposed, edited & reviewed by Nick Prignano (with help from Claude and Codex).');

  const multiWriter = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    authorRole: 'proposed, edited & reviewed by',
    writtenBy: ['Gemini', 'Claude'],
    writtenRole: 'Researched & written by',
    assistedBy: ['Codex', 'Copilot', 'Grok'],
  });
  assert.equal(multiWriter.text, 'Researched & written by Gemini and Claude; proposed, edited & reviewed by Nick Prignano (with help from Codex, Copilot, and Grok).');

  const soloAuthor = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    authorRole: 'proposed, edited & reviewed by',
    writtenBy: ['Nick Prignano'],
    writtenRole: 'Written by',
    assistedBy: [],
  });
  assert.equal(soloAuthor.text, 'Written by Nick Prignano.');
  assert.equal(soloAuthor.html, 'Written by <a class="blog-author" href="https://github.com/nickprignano">Nick Prignano</a>.');

  const custom = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'https://github.com/nickprignano',
    customByline: 'Custom <byline> & credit.',
  });
  assert.equal(custom.text, 'Custom <byline> & credit.');
  assert.equal(custom.html, 'Custom &lt;byline&gt; &amp; credit.');

  const unsafeUrl = formatByline({
    author: 'Nick Prignano',
    authorUrl: 'javascript:alert(1)',
    authorRole: 'reviewed by',
    writtenBy: ['Gemini'],
    writtenRole: 'Written by',
  });
  assert.doesNotMatch(unsafeUrl.html, /<a\b/);
  assert.ok(unsafeUrl.html.includes('<span class="blog-author">Nick Prignano</span>'));

  const parsed = parseFrontMatter('---\ntitle: "Quote \\"and\\" \\\\ slash"\nassistedBy: ["Claude, Opus", "Codex"]\n---\nBody\n');
  assert.equal(parsed.meta.title, 'Quote "and" \\ slash');
  assert.deepEqual(parsed.meta.assistedBy, ['Claude, Opus', 'Codex']);
  assert.equal(parsed.body, 'Body\n');
});

test('draft-blog filters bot/noise PRs and classifies updates', () => {
  assert.equal(isBotOrNoisePr({ user: { login: 'dependabot[bot]' }, title: 'Bump marked' }), true);
  assert.equal(isBotOrNoisePr({ user: { login: 'nickprignano' }, title: 'blog: daily digest 2026-11-20' }), true);
  assert.equal(isBotOrNoisePr({ user: { login: 'nickprignano' }, title: 'Add C26 sovereign checks', head: { ref: 'feat/c26' } }), false);

  assert.equal(classifyPr({ title: 'fix: handle empty snapshot', labels: [] }), 'fixes');
  assert.equal(classifyPr({ title: 'Add benchmark finding', labels: [{ name: 'finding' }] }), 'findings');
  assert.equal(classifyPr({ title: 'feat: add auto-blog', labels: [] }), 'features');
});

test('draft-blog sanitizes banned terms and normalizes family wording', () => {
  const clean = sanitizeText('Update for AVD family and banned-term and Nerdio', ['banned-term']);
  assert.doesNotMatch(clean, /\bbanned-term\b/i);
  assert.match(clean, /Nerdio/);
  assert.doesNotMatch(clean, /AVD family/i);

  const md = formatDigestMarkdown({
    date: '2026-11-20',
    banned: ['banned-term'],
    items: [
      { repo: 'avd-assess', kind: 'releases', title: 'v1.2.0', url: 'https://github.com/avd-ops/avd-assess/releases/tag/v1.2.0', note: 'release' },
      { repo: 'avd-ops', kind: 'features', title: 'Add blog (#99)', url: 'https://github.com/avd-ops/avd-ops/pull/99', note: 'merged PR' },
      { repo: 'avd-current-state', kind: 'findings', title: 'Probe timeout finding (#12)', url: 'https://github.com/avd-ops/avd-current-state/issues/12', note: 'research' },
      { repo: 'avd-landing-zone', kind: 'fixes', title: 'Fix NSG rule (#45)', url: 'https://github.com/avd-ops/avd-landing-zone/pull/45', note: 'merged PR' },
    ],
  });
  assert.match(md, /^---\ntitle: "Daily update: 2026-11-20"\ndate: "2026-11-20"/);
  assert.match(md, /writtenBy: "avd-ops auto-blog"/);
  assert.match(md, /author: "Nick Prignano"/);
  assert.match(md, /## Releases/);
  assert.match(md, /## Features and updates/);
  assert.match(md, /## Findings and decisions/);
  assert.match(md, /## Fixes and hardening/);

  const weeklyMd = formatDigestMarkdown({
    start: '2026-11-13',
    end: '2026-11-19',
    items: [
      { date: '2026-11-15', repo: 'avd-ops', kind: 'features', title: 'Add blog (#99)', url: 'https://github.com/avd-ops/avd-ops/pull/99', note: 'merged PR' },
    ],
  });
  assert.match(weeklyMd, /title: "Weekly digest: 2026-11-13 to 2026-11-19"/);
  assert.match(weeklyMd, /tags: \["weekly-digest", "features"\]/);

  assert.deepEqual(inferAutoTags('2026-11-19-weekly-digest', '## Releases\n## Fixes\n'), ['weekly-digest', 'release', 'fixes']);
  assert.deepEqual(inferAutoTags('2026-11-21-deep-dive', 'Plain prose note.'), ['note']);
  assert.deepEqual(inferAutoRepos('Updated avd-assess and avd-ops.', ['avd-assess', 'avd-ops', 'avd-learn']), ['avd-assess', 'avd-ops']);
});

test('draft-blog date helpers and contiguous defaultDigestRange handle gaps, catch-ups, and up-to-date state', () => {
  assert.equal(shiftIsoDate('2026-12-31', 1), '2027-01-01');
  assert.equal(shiftIsoDate('2024-02-28', 1), '2024-02-29');
  assert.equal(shiftIsoDate('2026-03-01', -1), '2026-02-28');
  assert.equal(isValidIsoDate('2026-12-21'), true);
  assert.equal(isValidIsoDate('2024-02-29'), true);
  assert.equal(isValidIsoDate('2026-02-30'), false);
  assert.equal(isValidIsoDate('2026-13-01'), false);
  assert.equal(isValidIsoDate('not-a-date'), false);

  assert.deepEqual(
    parseDigestRange(
      '2026-12-21-weekly-digest.md',
      '---\ntitle: "Weekly digest: 2026-12-18 to 2026-12-21"\ndate: "2026-12-21"\n---\n',
    ),
    {
      filename: '2026-12-21-weekly-digest.md',
      kind: 'weekly-digest',
      start: '2026-12-18',
      end: '2026-12-21',
      fileDate: '2026-12-21',
      frontMatterDate: '2026-12-21',
    },
  );
  assert.deepEqual(
    parseDigestRange(
      '2026-11-20-daily-update.md',
      '---\ntitle: "Daily update: 2026-11-20"\ndate: "2026-11-20"\n---\n',
    ),
    {
      filename: '2026-11-20-daily-update.md',
      kind: 'daily-update',
      start: '2026-11-20',
      end: '2026-11-20',
      fileDate: '2026-11-20',
      frontMatterDate: '2026-11-20',
    },
  );
  assert.equal(parseDigestRange('2026-12-21-some-story.md', '---\ntitle: "Story"\n---\n'), null);

  const now = new Date('2026-12-29T13:00:00Z');
  const tmp = mkdtempSync(join(tmpdir(), 'avd-ops-digest-test-'));
  try {
    // Empty directory falls back to 7-day range ending yesterday UTC.
    assert.equal(latestDigestEndDate(tmp), null);
    assert.deepEqual(defaultDigestRange(now, tmp), {
      start: '2026-12-22',
      end: '2026-12-28',
      upToDate: false,
      prevEnd: null,
    });

    // Prior digest ending 7 days ago advances contiguously by +1 day.
    writeFileSync(
      join(tmp, '2026-12-21-weekly-digest.md'),
      '---\ntitle: "Weekly digest: 2026-12-15 to 2026-12-21"\ndate: "2026-12-21"\n---\n',
    );
    assert.equal(latestDigestEndDate(tmp), '2026-12-21');
    assert.deepEqual(defaultDigestRange(now, tmp), {
      start: '2026-12-22',
      end: '2026-12-28',
      upToDate: false,
      prevEnd: '2026-12-21',
    });

    // Missed cron (prior digest ending 11 days ago) catches up with zero gap.
    rmSync(join(tmp, '2026-12-21-weekly-digest.md'));
    writeFileSync(
      join(tmp, '2026-12-17-weekly-digest.md'),
      '---\ntitle: "Weekly digest: 2026-12-12 to 2026-12-17"\ndate: "2026-12-17"\n---\n',
    );
    assert.deepEqual(defaultDigestRange(now, tmp), {
      start: '2026-12-18',
      end: '2026-12-28',
      upToDate: false,
      prevEnd: '2026-12-17',
    });

    // Stray daily update past latest weekly digest does not skip uncovered gap days.
    writeFileSync(
      join(tmp, '2026-12-20-daily-update.md'),
      '---\ntitle: "Daily update: 2026-12-20"\ndate: "2026-12-20"\n---\n',
    );
    assert.equal(latestDigestEndDate(tmp), '2026-12-17');
    assert.deepEqual(defaultDigestRange(now, tmp), {
      start: '2026-12-18',
      end: '2026-12-28',
      upToDate: false,
      prevEnd: '2026-12-17',
    });
    rmSync(join(tmp, '2026-12-20-daily-update.md'));

    // Prior digest ending yesterday marks upToDate: true.
    writeFileSync(
      join(tmp, '2026-12-28-weekly-digest.md'),
      '---\ntitle: "Weekly digest: 2026-12-18 to 2026-12-28"\ndate: "2026-12-28"\n---\n',
    );
    assert.deepEqual(defaultDigestRange(now, tmp), {
      start: '2026-12-29',
      end: '2026-12-28',
      upToDate: true,
      prevEnd: '2026-12-28',
    });
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
});

test('published weekly digests are non-overlapping and contiguous from 2026-11-19 onward', () => {
  const weekly = listDigestWindows().filter((w) => w.kind === 'weekly-digest');
  assert.ok(weekly.length >= 1, 'at least one weekly digest exists');

  for (const w of weekly) {
    assert.ok(isValidIsoDate(w.start) && isValidIsoDate(w.end), `${w.filename}: valid ISO dates`);
    assert.ok(w.start <= w.end, `${w.filename}: start (${w.start}) <= end (${w.end})`);
    assert.equal(w.end, w.fileDate, `${w.filename}: end date matches filename`);
    assert.equal(w.end, w.frontMatterDate, `${w.filename}: end date matches front matter date`);
  }

  for (let i = 1; i < weekly.length; i++) {
    const prev = weekly[i - 1];
    const curr = weekly[i];
    assert.ok(prev.end < curr.start, `overlap between ${prev.filename} (end ${prev.end}) and ${curr.filename} (start ${curr.start})`);
    if (prev.end >= '2026-11-19') {
      assert.equal(
        curr.start,
        shiftIsoDate(prev.end, 1),
        `gap between ${prev.filename} (end ${prev.end}) and ${curr.filename} (start ${curr.start})`,
      );
    }
  }
});

test('fetchPages fails closed when maxPages is exhausted before stopWhen fires', async () => {
  const fullPage = Array.from({ length: 100 }, (_, i) => ({ id: i }));
  await assert.rejects(
    () => fetchPages('https://example.invalid/pulls', {}, { maxPages: 2, fetchPage: async () => fullPage }),
    /pagination cap \(2 pages\)/,
  );

  let calls = 0;
  const stopped = await fetchPages('https://example.invalid/pulls', {}, {
    maxPages: 2,
    stopWhen: () => calls === 2,
    fetchPage: async () => {
      calls += 1;
      return fullPage;
    },
  });
  assert.equal(stopped.length, 200);
});

test('renderMarkdownWithMath emits pure HTML5 MathML and preserves currency and code', () => {
  const md = [
    'Inline formula $p_{\\min} = 2^{1-N}$ works.',
    '',
    '$$',
    '0 \\le s \\le \\frac{R}{2} \\cdot \\begin{cases} \\sqrt{\\frac{n}{n-1}} & n \\text{ even} \\\\ \\sqrt{\\frac{n+1}{n}} & n \\text{ odd} \\end{cases}',
    '$$',
    '',
    'Currency stays literal: $0 floor, $20 budget, range $100–$200, and `go batch <id> $<total>`.',
    '',
    'Inline code `$x + y$` stays untouched.',
    '',
    '```sh',
    'echo "$HOME and $x$"',
    '```',
  ].join('\n');
  const html = renderMarkdownWithMath(md);
  assert.match(html, /<math\b/);
  assert.match(html, /<div class="math-display"><span class="katex"><math\b/);
  assert.doesNotMatch(html, /\bstyle\s*=/i, 'no inline style attributes in MathML');
  assert.doesNotMatch(html, /<script\b/i, 'no script tags in MathML');
  assert.doesNotMatch(renderMarkdownWithMath('$p_{\\min} = \\min(1, \\Pr(A))$'), /[\u2061-\u2064]/, 'invisible MathML operators escaped as HTML entities');
  assert.ok(html.includes('$0 floor, $20 budget, range $100–$200'), 'currency literals preserved');
  assert.ok(html.includes('go batch &lt;id&gt; $&lt;total&gt;'), 'batch placeholder preserved');
  assert.ok(html.includes('<code>$x + y$</code>'), 'inline code preserved');
  assert.ok(html.includes('echo &quot;$HOME and $x$&quot;'), 'fenced code block preserved');

  assert.equal(inferPrimaryCategory({}, 'story', ['math', 'statistics']), 'Math');
  assert.equal(inferPrimaryCategory({ category: 'Math' }, 'story', ['note']), 'Math');

  const box = renderSeriesBox({
    series: 'The Math of AVD Operations',
    seriesPart: '1',
    mathNote: 'math/001-small-n-exact-validation',
    mathStatus: 'verified-numeric',
  });
  assert.match(box, /class="blog-series-box"/);
  assert.match(box, /The Math of AVD Operations &middot; Part 1/);
  assert.match(box, /verified-numeric/);
  assert.match(box, /math\/001-small-n-exact-validation\/paper\.md/);
  assert.match(box, /math\/001-small-n-exact-validation\/verify\.py/);

  const postHtml = buildPostHtml({
    slug: '2027-01-01-test-math',
    url: '2027-01-01-test-math.html',
    coverUrl: 'covers/2027-01-01-test-math.svg',
    date: '2027-01-01',
    title: 'Test Math',
    summary: 'Summary',
    repos: ['avd-ops'],
    tags: ['math'],
    readTimeLabel: '2 min read',
    primaryCategory: 'Math',
    author: 'Nick Prignano',
    byline: { text: 'By Nick.', html: 'By Nick.' },
    series: 'The Math of AVD Operations',
    seriesPart: '1',
    mathNote: 'math/001-small-n-exact-validation',
    mathStatus: 'verified-numeric',
    htmlBody: html,
  });
  assert.match(postHtml, /class="blog-series-box"/);
  assert.match(postHtml, /<math\b/);

  // Regression tests for Grok & red-team findings:
  // 1. Rejected currency '$' must NOT swallow a later formula on the same line.
  const mixed = renderMarkdownWithMath('The $0 floor and bound $p_{\\min} = 2^{1-N}$ hold alongside $1,000$ and $100-200$.');
  assert.ok(mixed.includes('The $0 floor and bound '), 'leading currency preserved');
  assert.match(mixed, /<math\b/, 'later formula still rendered');
  assert.ok(mixed.includes('$1,000$ and $100-200$'), 'comma/range currency preserved');

  // 2. Indented 4-space code blocks, raw <pre>, and longer closing fences stay untouched.
  const codeHtml = renderMarkdownWithMath([
    'Intro paragraph.',
    '',
    '    const price = "$x + y$";',
    '',
    '<pre>$a + b$</pre>',
    '',
    '<!-- comment $c + d$ --> and <span title="$e + f$">label</span>',
    '',
    '```sh',
    'echo "$z$"',
    '````',
    '',
    'Literal `@@AVDMATH0@@` and link [x](https://example.com/?q=@@AVDMATH0@@).',
  ].join('\n'));
  assert.doesNotMatch(codeHtml, /<math\b/, 'no math rendered inside indented/raw/fenced code');
  assert.ok(codeHtml.includes('@@AVDMATH0@@'), 'literal sentinel-shaped text stays intact');

  // 3. seriesPart "0" is preserved and KaTeX errors include context.
  const zeroBox = renderSeriesBox({ series: 'Test', seriesPart: '0' });
  assert.match(zeroBox, /Part 0/);
  assert.throws(
    () => renderMarkdownWithMath('$\\invalidcommand$', 'unit-test-post'),
    /unit-test-post/,
  );
  assert.throws(
    () => renderMarkdownWithMath('$\\fcolorbox{red}{blue}{x}$', 'style-test'),
    /inline style/,
  );
});

test('standardsRefs front matter is strictly validated and exposed on loadPosts()', () => {
  const valid = parseFrontMatter(
    '---\ntitle: "Test"\nstandardsRefs: ["ref:avd-service-limits#hosts-per-pool", "ref:waf-cost-optimization-checklist#CO:02", "obs:fslogix-cloud-only-users-work", "gap:scale-and-sharding"]\n---\n# Test\n',
  );
  assert.deepEqual(valid.meta.standardsRefs, [
    'ref:avd-service-limits#hosts-per-pool',
    'ref:waf-cost-optimization-checklist#CO:02',
    'obs:fslogix-cloud-only-users-work',
    'gap:scale-and-sharding',
  ]);

  const invalidCases = [
    'not-an-array',
    '["ref:ok",]',
    '[123]',
    '[""]',
    '["ref:foo", "ref:foo"]',
    '["ref:../escape"]',
    '["ref:a//b"]',
    '["ref:foo#"]',
    '["ref:#bar"]',
    '["dim:capacity.service-limits"]',
  ];
  for (const bad of invalidCases) {
    assert.throws(
      () => parseFrontMatter(`---\ntitle: "Bad"\nstandardsRefs: ${bad}\n---\n# Bad\n`),
      /standardsRefs/,
      `expected rejection for standardsRefs: ${bad}`,
    );
  }

  for (const p of loadPosts()) {
    assert.ok(Array.isArray(p.standardsRefs), `${p.url}: standardsRefs must be an array`);
    const seen = new Set();
    for (const ref of p.standardsRefs) {
      assert.equal(typeof ref, 'string', `${p.url}: standardsRef must be string`);
      assert.match(ref, STANDARDS_REF_RE, `${p.url}: invalid standardsRef ${ref}`);
      assert.ok(!seen.has(ref), `${p.url}: duplicate standardsRef ${ref}`);
      seen.add(ref);
    }
  }
});

test('standardsRefs existence validation resolves pinned index.json IDs and fails closed on unknown, deprecated, or missing index', () => {
  const { validIds, deprecatedIds } = loadValidStandardsIds();
  assert.ok(validIds.has('ref:avd-service-limits'));
  assert.ok(validIds.has('ref:avd-service-limits#hosts-per-pool'));
  assert.ok(validIds.has('ref:waf-cost-optimization-checklist#CO:02'));
  assert.ok(validIds.has('obs:fslogix-cloud-only-users-work'));
  assert.ok(validIds.has('gap:scale-and-sharding'));
  assert.ok(deprecatedIds.has('ref:caf-avd-assess'));
  assert.ok(deprecatedIds.has('ref:caf-avd-assess#persona-to-host-pool'));
  assert.ok(deprecatedIds.has('ref:win365-gov#anc-required-no-mhn'));

  const validRefs = [
    'ref:avd-service-limits',
    'ref:avd-service-limits#hosts-per-pool',
    'ref:waf-cost-optimization-checklist#CO:02',
    'obs:fslogix-cloud-only-users-work',
    'gap:scale-and-sharding',
  ];
  assert.deepEqual(
    validateStandardsRefsExist(validRefs, validIds, { context: 'unit-test', deprecatedIds }),
    validRefs,
  );

  for (const badId of [
    'ref:nonexistent-id',
    'ref:avd-service-limits#nonexistent-claim',
    'obs:nonexistent',
    'gap:nonexistent',
  ]) {
    assert.throws(
      () => validateStandardsRefsExist([badId], validIds, { context: 'unit-test', deprecatedIds }),
      /unknown standards reference ID/,
      `expected unknown rejection for ${badId}`,
    );
  }

  for (const depId of ['ref:caf-avd-assess#persona-to-host-pool', 'ref:win365-gov#anc-required-no-mhn']) {
    assert.throws(
      () => validateStandardsRefsExist([depId], validIds, { context: 'unit-test', deprecatedIds }),
      /deprecated standards reference ID/,
    );
  }
  assert.deepEqual(
    validateStandardsRefsExist(['ref:caf-avd-assess#persona-to-host-pool'], validIds, {
      context: 'unit-test',
      allowDeprecated: true,
      deprecatedIds,
    }),
    ['ref:caf-avd-assess#persona-to-host-pool'],
  );

  assert.throws(
    () => loadValidStandardsIds(join(root, 'site/data/standards/does-not-exist.json')),
    /not found/,
  );

  const tmp = mkdtempSync(join(tmpdir(), 'avd-ops-blog-sot-'));
  try {
    const badIndexPath = join(tmp, 'bad-index.json');
    writeFileSync(badIndexPath, '{not-json', 'utf8');
    assert.throws(() => loadValidStandardsIds(badIndexPath), /invalid standards index JSON/);

    const postsDir = join(tmp, 'posts');
    mkdirSync(postsDir);
    writeFileSync(
      join(postsDir, '2027-01-01-valid-refs.md'),
      '---\ntitle: "Valid"\nstandardsRefs: ["ref:avd-service-limits#hosts-per-pool", "obs:fslogix-cloud-only-users-work", "gap:scale-and-sharding"]\n---\n# Valid\nBody.\n',
      'utf8',
    );
    const loaded = loadPosts(postsDir);
    assert.equal(loaded.length, 1);
    assert.deepEqual(loaded[0].standardsRefs, [
      'ref:avd-service-limits#hosts-per-pool',
      'obs:fslogix-cloud-only-users-work',
      'gap:scale-and-sharding',
    ]);
    assert.throws(
      () => loadPosts(postsDir, { standardsIndexPath: join(tmp, 'missing-index.json') }),
      /standards index snapshot not found/,
    );

    const unknownDir = join(tmp, 'unknown-posts');
    mkdirSync(unknownDir);
    writeFileSync(
      join(unknownDir, '2027-01-01-unknown-ref.md'),
      '---\ntitle: "Unknown"\nstandardsRefs: ["ref:does-not-exist#nope"]\n---\n# Unknown\nBody.\n',
      'utf8',
    );
    assert.throws(() => loadPosts(unknownDir), /unknown standards reference ID/);

    const deprecatedDir = join(tmp, 'deprecated-posts');
    mkdirSync(deprecatedDir);
    writeFileSync(
      join(deprecatedDir, '2027-01-01-deprecated-ref.md'),
      '---\ntitle: "Deprecated"\nstandardsRefs: ["ref:caf-avd-assess#persona-to-host-pool"]\n---\n# Deprecated\nBody.\n',
      'utf8',
    );
    assert.throws(() => loadPosts(deprecatedDir), /deprecated standards reference ID/);
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
});

test('every mathNote blog post opens with a math-free Plain-language abstract section', () => {
  const mathPosts = loadPosts().filter((p) => p.mathNote);
  assert.ok(mathPosts.length >= 2, 'expected at least 2 mathNote blog posts');
  for (const p of mathPosts) {
    const raw = readFileSync(join(root, 'docs/blog', p.file), 'utf8');
    const { body } = parseFrontMatter(raw);
    const headings = [...body.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim());
    assert.ok(headings.length >= 1, `${p.file}: must contain at least one ## heading`);
    assert.equal(headings[0], 'Plain-language abstract', `${p.file}: first ## heading must be "Plain-language abstract"`);

    const sectionMatch = body.match(/^##\s+Plain-language abstract[ \t]*\r?\n([\s\S]*?)(?=^##\s|(?![\s\S]))/m);
    assert.ok(sectionMatch, `${p.file}: missing Plain-language abstract section body`);
    const section = sectionMatch[1].trim();
    const blocks = section.split(/\r?\n\r?\n/).map((b) => b.trim()).filter(Boolean);
    assert.ok(blocks.length >= 1, `${p.file}: Plain-language abstract must start with a lead sentence`);
    const lead = blocks[0];
    assert.ok(!lead.startsWith('- '), `${p.file}: Plain-language abstract must start with a lead paragraph, not a bullet`);
    assert.ok(lead.length <= 200, `${p.file}: Plain-language abstract lead must be <= 200 chars (got ${lead.length})`);

    const bullets = section.split(/\r?\n/).filter((line) => /^- /.test(line));
    const expectedLabels = [
      '- **What the math does:** ',
      '- **Why it matters:** ',
      '- **What it does not replace:** ',
    ];
    assert.equal(
      bullets.length,
      expectedLabels.length,
      `${p.file}: Plain-language abstract must include exactly ${expectedLabels.length} bullets (got ${bullets.length})`,
    );
    for (let i = 0; i < expectedLabels.length; i++) {
      assert.ok(
        bullets[i].startsWith(expectedLabels[i]),
        `${p.file}: Plain-language abstract bullet ${i + 1} must start with "${expectedLabels[i]}"`,
      );
    }

    const htmlMatch = p.htmlBody.match(/<h2>Plain-language abstract<\/h2>([\s\S]*?)(?=<h2>|$)/);
    assert.ok(htmlMatch, `${p.file}: rendered HTML missing <h2>Plain-language abstract</h2>`);
    assert.doesNotMatch(htmlMatch[1], /<math\b/i, `${p.file}: Plain-language abstract must not contain rendered math`);
  }
});

test('renderCoverSvg falls back to compact 44px wrap only when 28-char 3-line wrap would truncate', () => {
  const part3Svg = renderCoverSvg({
    title: 'The Math of AVD Operations, Part 3: UX-Bounded FinOps and AVD vs. Windows 365 Crossover Geometry',
    primaryCategory: 'Math',
    date: '2027-01-02',
    readTimeLabel: '8 min read',
  });
  assert.match(part3Svg, /font-size="44"/, 'Part 3 title uses 44px fallback');
  assert.doesNotMatch(part3Svg, /\.\.\.<\/tspan>/, 'Part 3 title does not truncate with ellipsis');
  const part3Tspans = [...part3Svg.matchAll(/<tspan x="80" y="(\d+)">([^<]+)<\/tspan>/g)];
  assert.ok(part3Tspans.length >= 3 && part3Tspans.length <= 4, `Part 3 wraps into 3-4 lines (got ${part3Tspans.length})`);
  for (const [, yStr] of part3Tspans) {
    const y = Number(yStr);
    assert.ok(y >= 200 && y <= 480, `tspan y=${y} stays within safe vertical bounds`);
  }

  const veryLongSvg = renderCoverSvg({
    title: 'Extended Four-Line Architecture Analysis Covering Remote Display Transport Physics, Loss Recovery, and Sovereign Cloud Boundaries',
    primaryCategory: 'Architecture',
    date: '2027-01-02',
    readTimeLabel: '12 min read',
  });
  assert.match(veryLongSvg, /font-size="44"/, 'very long title uses 44px fallback');
  assert.doesNotMatch(veryLongSvg, /\.\.\.<\/tspan>/, 'very long title does not truncate with ellipsis');
  const veryLongTspans = [...veryLongSvg.matchAll(/<tspan x="80" y="(\d+)">([^<]+)<\/tspan>/g)];
  assert.equal(veryLongTspans.length, 4, 'very long title wraps into 4 lines');
  for (const [, yStr] of veryLongTspans) {
    const y = Number(yStr);
    assert.ok(y >= 200 && y <= 480, `tspan y=${y} stays within safe vertical bounds`);
  }

  const shortSvg = renderCoverSvg({
    title: 'Short Blog Title',
    primaryCategory: 'Architecture',
    date: '2027-01-02',
    readTimeLabel: '3 min read',
  });
  assert.match(shortSvg, /font-size="58"/, 'short single-line title keeps 58px');

  const threeLineSvg = renderCoverSvg({
    title: 'Why We Recentered avd-ops on Measurement, Benchmarking, and Governed Automation',
    primaryCategory: 'Governance',
    date: '2026-12-21',
    readTimeLabel: '6 min read',
  });
  assert.match(threeLineSvg, /font-size="52"/, 'non-truncating 3-line title keeps 52px');
});
