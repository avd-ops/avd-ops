// The avd-ops site (site/, published at https://avd-ops.dev/ by .github/workflows/pages.yml).
// Every page keeps the research-only notice and the invitation to contribute and fork, every relative link
// resolves, and private repo names stay off the site (decision 0036 allows neutral third-party vendor names).
// Run: node --test "tests/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { syncFamilyReadme } from '../scripts/build-family-readme.mjs';
import { DISCLAIMER } from '../scripts/site/disclaimer.mjs';
import { buildSecurityHtml, validateHttpsNoUserinfoUrl } from '../scripts/site/build-security.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const walk = (d) => readdirSync(join(root, d)).flatMap((f) => (statSync(join(root, d, f)).isDirectory() ? walk(`${d}/${f}`) : [`${d}/${f}`]));
const pages = walk('site').filter((f) => f.endsWith('.html') && !f.startsWith('site/linecheck/') && !f.startsWith('site/deploy/'));
assert.ok(pages.includes('site/design/index.html'), 'the design system reference page');
const read = (f) => readFileSync(join(root, f), 'utf8');

test('the site has a page for each public repo in the family', () => {
  for (const r of JSON.parse(read('repos.json')).repos.filter((x) => x.name !== 'avd-ops').map((x) => x.name)) {
    assert.ok(pages.includes(`site/family/${r}.html`), r);
  }
});

test('every page carries the avd-ops name', () => {
  for (const f of pages) {
    assert.match(read(f), /<a class="brand" href="[^"]*index\.html"><img class="mark" src="[^"]*assets\/brand\/mark\.svg" alt=""[^>]*><span class="name"><span class="word">avd-ops<\/span><span class="tag">See, then act<\/span><\/span><\/a>/, f);
    assert.doesNotMatch(read(f), /AVD (repo )?family/i, f);
  }
});

test('every page shows the notice before its first section', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/sync-disclaimer.mjs'), '--check'], { stdio: 'pipe' });
  const required = [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.labOnly, DISCLAIMER.warranty, DISCLAIMER.contribute];
  for (const f of pages) {
    const top = read(f).split('<h2')[0];
    for (const phrase of required) {
      assert.ok(top.includes(phrase), `${f} is missing ${phrase}`);
    }
  }
});

test('every page uses the shared design system and nothing else (docs/design-system.md)', () => {
  for (const f of pages) {
    const h = read(f);
    assert.match(h, /<link rel="stylesheet" href="(\.\.\/)*assets\/avd-ops\.css">/, `${f}: no avd-ops.css`);
    assert.match(h, /<link rel="stylesheet" href="(\.\.\/)*assets\/avd-ops-shell\.css">/, `${f}: no avd-ops-shell.css`);
    assert.match(h, /<script src="(\.\.\/)*assets\/theme\.js"><\/script>/, `${f}: no theme.js`);
    assert.match(h, /<body class="shell">/, `${f}: not in the shell`);
    assert.match(h, /<link rel="icon" href="(\.\.\/)*assets\/brand\/favicon\.svg"/, `${f}: no favicon`);
    assert.doesNotMatch(h, /<style\b|\bstyle\s*=\s*["']/i, `${f}: inline styles belong in assets/`);
    assert.doesNotMatch(h, /fonts\.(googleapis|gstatic)\.com/, `${f}: fonts are served from assets/fonts`);
  }
});

test('the design system defines every token for light and dark and serves its own fonts', () => {
  const css = read('site/assets/avd-ops.css');
  assert.match(css, /^\/\* avd-ops design system v\d+\.\d+\.\d+ /, 'version line');
  const block = (re) => (css.match(re) || [, ''])[1];
  const names = (b) => [...b.matchAll(/(--[\w-]+):/g)].map((m) => m[1]).sort();
  const light = names(block(/\n:root\{([\s\S]*?)\n\}/));
  const darkMedia = names(block(/:root:not\(\[data-theme="light"\]\)\{([\s\S]*?)\}\}/));
  const darkAttr = names(block(/:root\[data-theme="dark"\]\{([\s\S]*?)\}/));
  const colors = light.filter((n) => /#[0-9a-f]{3,6}\b|rgba/.test(css.match(new RegExp(`\\n:root\\{[\\s\\S]*?${n}:([^;]+);`))[1]));
  assert.ok(colors.length > 20, 'color tokens');
  for (const n of colors) {
    assert.ok(darkMedia.includes(n), `${n} has no dark value (prefers-color-scheme)`);
    assert.ok(darkAttr.includes(n), `${n} has no dark value (data-theme)`);
  }
  assert.deepEqual(darkMedia, darkAttr, 'the two dark blocks match');
  for (const [, src] of css.matchAll(/url\("([^"]+)"\)/g)) assert.ok(existsSync(join(root, 'site/assets', src)), src);
  assert.ok(existsSync(join(root, 'site/assets/fonts/LICENSE')), 'font licenses');
  assert.ok(existsSync(join(root, 'site/assets/brand/mark.svg')), 'the mark');
  // Colors live in tokens only: no hex outside the token blocks, in the shared file or the site's own.
  const rest = css.replace(/\n:root\{[\s\S]*?\n\}|@media \(prefers-color-scheme:dark\)\{[\s\S]*?\}\}|:root\[data-theme="dark"\]\{[\s\S]*?\}/g, '');
  assert.doesNotMatch(rest, /#[0-9a-fA-F]{3,6}\b/, 'hex outside the tokens in avd-ops.css');
  assert.doesNotMatch(read('site/assets/site.css'), /#[0-9a-fA-F]{3,6}\b/, 'hex in site.css');
});

test('the portal components share the version, use only tokens and touch only .portal pages', () => {
  const base = read('site/assets/avd-ops.css');
  const css = read('site/assets/avd-ops-portal.css');
  const v = (t, re) => (t.match(re) || [])[1];
  const version = v(base, /^\/\* avd-ops design system (v\d+\.\d+\.\d+) /);
  assert.equal(v(css, /^\/\* avd-ops portal components (v\d+\.\d+\.\d+) /), version, 'one version for both files');
  assert.doesNotMatch(css, /#[0-9a-fA-F]{3,6}\b|rgba?\(|:root|@font-face/, 'colors and fonts come from avd-ops.css');
  const defined = new Set([...base.matchAll(/(--[\w-]+):/g)].map((m) => m[1]));
  for (const [, t] of css.matchAll(/var\((--[\w-]+)/g)) assert.ok(defined.has(t), `${t} is not an avd-ops token`);
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, '').replace(/@media[^{]+\{/g, '').split('}').map((r) => r.split('{')[0].trim()).filter(Boolean);
  for (const sel of rules.flatMap((r) => r.split(/,(?![^(]*\))/))) assert.match(sel.trim(), /^(body)?\.portal\b/, `unscoped selector: ${sel.trim()}`);
  for (const f of pages) assert.doesNotMatch(read(f), /class="portal"/, `${f}: the avd-ops.dev pages are not portals`);
});

test('every page opens in the one shell: same side list, switcher, notice and credit (scripts/site/shell.mjs)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/apply-shell.mjs'), '--check'], { stdio: 'pipe' });
  const strip = (h) => h.replace(/ aria-current="(page|true)"/g, '').replace(/href="(\.\.\/)+/g, 'href="');
  const nav = (h) => strip((h.match(/<nav class="side"[\s\S]*?<\/nav>/) || [''])[0]);
  const first = nav(read('site/index.html'));
  assert.ok(first.includes('family/avd-landing-zone.html'), 'the side list');
  for (const n of JSON.parse(read('site/docs/graph.json')).nodes.filter((x) => x.section)) assert.ok(first.includes(`href="docs/${n.url}"`), `the side list has no link to the docs section ${n.url}`);
  for (const f of pages) {
    const h = read(f);
    assert.equal(nav(h), first, `${f}: a different side list`);
    const expectedSwitcher = f.startsWith('site/blog/')
      ? /<nav class="switcher"[^>]*><a href="[^"]*index\.html">Docs<\/a><a href="https:\/\/workbench\.avd-ops\.app\/">Workbench<\/a><a href="https:\/\/avd-ops\.app\/intake\/">Intake<\/a><a href="https:\/\/avd-ops\.app\/benchmark\/">Benchmark<\/a><a href="[^"]*blog\/index\.html" aria-current="true">Blog<\/a><\/nav>/
      : /<nav class="switcher"[^>]*><a href="[^"]*index\.html" aria-current="true">Docs<\/a><a href="https:\/\/workbench\.avd-ops\.app\/">Workbench<\/a><a href="https:\/\/avd-ops\.app\/intake\/">Intake<\/a><a href="https:\/\/avd-ops\.app\/benchmark\/">Benchmark<\/a><a href="[^"]*blog\/index\.html">Blog<\/a><\/nav>/;
    assert.match(h, expectedSwitcher, `${f}: switcher`);
    assert.equal((h.match(/aria-current="page"/g) || []).length <= 1, true, `${f}: more than one current page`);
    assert.match((h.match(/<header class="bar">[\s\S]*?<\/header>/) || [''])[0], /<details class="notice">/, `${f}: the notice sits in the brand bar`);
    assert.match(h, /<p class="credit">A <a href="https:\/\/prignano\.ai\/">prignano\.ai<\/a> production<\/p>/, `${f}: credit line`);
  }
});

test('the shell and theme.js share the version, use only tokens and touch only .shell pages', () => {
  const base = read('site/assets/avd-ops.css');
  const version = (base.match(/^\/\* avd-ops design system (v\d+\.\d+\.\d+) /) || [])[1];
  const css = read('site/assets/avd-ops-shell.css');
  assert.equal((css.match(/^\/\* avd-ops app shell (v\d+\.\d+\.\d+) /) || [])[1], version, 'shell version');
  assert.equal((read('site/assets/theme.js').match(/^\/\* avd-ops theme and drawer (v\d+\.\d+\.\d+) /) || [])[1], version, 'theme.js version');
  assert.doesNotMatch(css, /#[0-9a-fA-F]{3,6}\b|rgba?\(|@font-face/, 'colors and fonts come from avd-ops.css');
  const defined = new Set([...base.matchAll(/(--[\w-]+):/g)].map((m) => m[1]));
  for (const [, t] of css.matchAll(/var\((--[\w-]+)/g)) assert.ok(defined.has(t), `${t} is not an avd-ops token`);
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, '').replace(/@media[^{]+\{/g, '').split('}').map((r) => r.split('{')[0].trim()).filter(Boolean);
  for (const sel of rules.flatMap((r) => r.split(/,(?![^(]*\))/))) {
    assert.match(sel.trim(), /^((html(:not\(\.js\))?|\.js|:root(:not\(\[data-theme="light"\]\)|\[data-theme="dark"\])?) )?\.shell\b/, `unscoped selector: ${sel.trim()}`);
  }
  assert.doesNotMatch(read('site/assets/theme.js').replace(/\/\*[\s\S]*?\*\//g, ''), /fetch\(|XMLHttpRequest|https?:\/\//, 'theme.js makes no requests');
});

test('touch targets in the shell are at least 44px and the side list fits a phone', () => {
  const base = read('site/assets/avd-ops.css');
  assert.match(base, /--tap:44px/, '--tap');
  const css = read('site/assets/avd-ops-shell.css');
  assert.match(css, /\.shell header\.bar \.iconbtn\{width:var\(--tap\);height:var\(--tap\)/, 'icon buttons');
  assert.match(base, /@media \(pointer:coarse\)\{\.segmented span\{min-height:var\(--tap\)\}\}/, 'segmented choices on touch');
  assert.match(css, /@media \(pointer:coarse\)\{\.shell \.side a\{min-height:var\(--tap\)\}/, 'side list rows on touch');
  assert.match(css, /width:min\(20rem,86vw\)/, 'drawer width');
  assert.match(css, /@media \(pointer:coarse\)\{\.shell \.side a\{min-height:var\(--tap\)\} \.shell \.switcher a\{min-height:var\(--tap\)\}\}/, 'switcher tabs on touch');
  assert.match(css, /@media \(max-width:60rem\)\{[\s\S]*?\.shell \.switcher a\{flex:1 1 0;min-height:var\(--tap\)/, 'switcher tabs on its own row on narrow screens');
});

test('the home page shows the system figure and the repo guides list every public repo by layer', () => {
  const home = read('site/index.html');
  const figure = (home.match(/<!-- family:figure -->([\s\S]*?)<!-- \/family:figure -->/) || [])[1] || '';
  assert.ok(figure, 'the system figure is written between its markers');
  assert.ok(figure.includes('<svg'), 'system figure renders inline SVG');
  assert.ok(!/archived/i.test(figure), 'system figure omits archived repo clutter');
  for (const target of ['architecture.html', 'docs/repos/avd-inspect.html', 'docs/repos/avd-toolkit.html']) {
    assert.ok(figure.includes(`href="${target}"`), `system figure links ${target}`);
  }
  assert.ok(!figure.includes('0 repos'), 'system figure has no empty 0 repos layer');
  const side = (home.match(/<nav class="side"[\s\S]*?<\/nav>/) || [''])[0];
  for (const t of ['Overview', 'Ecosystem', 'Governance and standards', 'System']) {
    assert.ok(side.includes(`>${t}<`) || side.includes(`>${t}</span>`), `side list tier ${t}`);
  }
  const reposDoc = read('site/docs/repos/index.html');
  for (const r of JSON.parse(read('repos.json')).repos.filter((x) => x.name !== 'avd-ops')) {
    assert.ok(reposDoc.includes(`${r.name}.html`) || reposDoc.includes(`>${r.name}<`), `${r.name} in docs/repos/index.html`);
  }
});

test('generated site HTML and SVGs contain no inline scripts, event handlers, or dangerous URIs', () => {
  const htmlFiles = walk('site').filter((f) => f.endsWith('.html') && !f.startsWith('site/linecheck/') && !f.startsWith('site/deploy/'));
  const svgFiles = walk('site').filter((f) => f.endsWith('.svg'));
  assert.ok(htmlFiles.length > 0 && svgFiles.length > 0, 'site has HTML and SVG files');
  for (const f of htmlFiles) {
    const html = read(f);
    for (const [tag] of html.matchAll(/<script\b[^>]*>/gi)) {
      assert.match(tag, /^<script(?: type="module")? src="(?:\.\.\/)*assets\/[a-z0-9-]+\.js"(?: defer)?>$/i, `${f}: disallowed script tag ${tag}`);
    }
    assert.doesNotMatch(html, /\son[a-z]+\s*=/i, `${f}: inline event handler`);
    assert.doesNotMatch(html, /(?:href|src|action)\s*=\s*["']?\s*(?:javascript:|data:text\/html)/i, `${f}: dangerous URI`);
  }
  for (const f of svgFiles) {
    const svg = read(f);
    assert.doesNotMatch(svg, /<script\b/i, `${f}: SVG script tag`);
    assert.doesNotMatch(svg, /<foreignObject\b/i, `${f}: SVG foreignObject tag`);
    assert.doesNotMatch(svg, /\son[a-z]+\s*=/i, `${f}: SVG inline event handler`);
    assert.doesNotMatch(svg, /(?:xlink:)?href\s*=\s*["']?\s*javascript:/i, `${f}: SVG javascript URI`);
  }
});

test('the design system manifest lists every vendored file with its hash (scripts/site/design-manifest.mjs)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/design-manifest.mjs'), '--check'], { stdio: 'pipe' });
  const m = JSON.parse(read('site/assets/MANIFEST.json'));
  assert.equal(`v${m.version}`, (read('site/assets/avd-ops.css').match(/^\/\* avd-ops design system (v\d+\.\d+\.\d+) /) || [])[1]);
  for (const f of ['avd-ops.css', 'avd-ops-shell.css', 'avd-ops-portal.css', 'theme.js', 'brand/mark.svg', 'fonts/LICENSE']) assert.match(m.files[f] || '', /^[0-9a-f]{64}$/, f);
  assert.equal('disclaimer.json' in m.files, false, 'disclaimer.json stays outside ds-v3.1.0 MANIFEST.json (pinned via disclaimer.lock.json)');
});

test('disclaimer.json Schema v2 stays consistent and mirrored to site/assets/disclaimer.json', () => {
  const raw = read('disclaimer.json');
  assert.doesNotMatch(raw, /[^\x00-\x7e]/, 'disclaimer.json must be pure ASCII');
  assert.equal(raw.includes('\r'), false, 'disclaimer.json must use LF line endings');
  assert.equal(read('site/assets/disclaimer.json'), raw, 'site/assets/disclaimer.json must match root disclaimer.json byte-for-byte');
  const d = JSON.parse(raw);
  const profile = JSON.parse(read('brand/profile.json'));
  assert.equal(d.schemaVersion, 2);
  assert.equal(d.tagline, profile.tagline);
  for (const [top, prof] of [
    ['summaryLong', 'summaryLong'],
    ['summaryShort', 'summaryShort'],
    ['oneLine', 'oneLine'],
    ['affiliation', 'affiliation'],
    ['labOnly', 'scope'],
    ['warranty', 'warranty'],
    ['contribute', 'contribute'],
  ]) {
    assert.equal(d[top], d.profiles.labOnly[prof], `top-level ${top} must match profiles.labOnly.${prof}`);
  }
  assert.ok(d.profiles.readonly.summaryLong && d.profiles.readonly.dataHandling && d.profiles.readonly.dataHandlingUnredacted);
});

test('relative links resolve to files in site/', () => {
  for (const f of pages) {
    for (const [, href] of read(f).matchAll(/(?:href|src)="([^"]+)"/g)) {
      if (/^(https?:|mailto:|#)/.test(href)) continue;
      const target = join(root, dirname(f), href.split('#')[0]);
      assert.ok(existsSync(target), `${f}: ${href}`);
    }
  }
});

test('docs/thesis stays off the published site and holds no vendor comparison tables (M5 scoped boundary)', () => {
  assert.ok(!pages.some((p) => p.includes('thesis')), 'docs/thesis/ is never published into site/');
  const thesisFiles = readdirSync(join(root, 'docs/thesis')).filter((f) => f.endsWith('.md'));
  assert.ok(thesisFiles.includes('thesis.md') && thesisFiles.includes('research-design.md'), 'expected thesis markdown files');
  for (const f of thesisFiles) {
    const md = read(`docs/thesis/${f}`);
    // Vendor names may appear neutrally in scholarly prose under M5/0036, never in markdown feature-comparison tables.
    for (const row of md.split(/\r?\n/).filter((l) => /^\s*\|/.test(l))) {
      assert.doesNotMatch(row, /liquidware|nerdio|login ?vsi|goliath|citrix|omnissa|controlup|lakeside/i, `docs/thesis/${f}: no vendor comparison table row`);
    }
  }
});

test('the site keeps third-party trademark neutrality and implies no vendor endorsement or SLA (decision 0036)', () => {
  assert.match(read('site/legal.html'), /third-party product names or trademarks mentioned belong to their respective owners/i, 'site/legal.html: missing third-party trademark notice');
  for (const t of ['templates/page.html', 'templates/artifact.html']) {
    assert.match(read(t), /Third-party product names and trademarks belong to their respective owners/, `${t}: missing third-party trademark notice`);
  }
  for (const f of pages) {
    const html = read(f);
    assert.doesNotMatch(html, /\b(?:official partner|certified partner|SLA guarantee)\b/i, `${f}: prohibited endorsement/SLA wording`);
  }
});

test('every command block stands alone in Cloud Shell (build/lessons/0015)', () => {
  for (const f of pages) {
    for (const [, block] of read(f).matchAll(/<pre>([\s\S]*?)<\/pre>/g)) {
      if (f === 'site/releases.html' && /gh attestation verify|sha256sum -c/.test(block)) {
        assert.doesNotMatch(block, /\.\.\.|\\\n/, `${f}: placeholder or bash line continuation`);
        continue;
      }
      assert.match(block, /git clone https:\/\/github\.com\/(?:avd-ops|nickprignano)\/[\w-]+\.git/, `${f}: no clone`);
      assert.match(block, /Set-Location ~\/[\w-]+; git checkout -q \w+; git pull -q --ff-only/, `${f}: no Set-Location`);
      assert.doesNotMatch(block, /\.\.\.|\\\n/, `${f}: placeholder or bash line continuation`);
    }
  }
});

test('README and LICENSE keep the community research notice', () => {
  assert.match(read('LICENSE'), /^MIT License[\s\S]*PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND/);
  const top = read('README.md').split('\n## ')[0];
  for (const phrase of [DISCLAIMER.summaryLong, DISCLAIMER.affiliation, DISCLAIMER.labOnly, DISCLAIMER.warranty, DISCLAIMER.contribute]) {
    assert.ok(top.includes(phrase), `README intro is missing ${phrase}`);
  }
});

test('scoped licensing reserves brand artwork, keeps research prose CC BY-SA 4.0, and keeps docs/blog MIT', () => {
  const trademarks = read('TRADEMARKS.md');
  for (const phrase of ['avd-ops', 'See, then act', 'site/assets/brand/', 'grants no trademark rights']) {
    assert.ok(trademarks.includes(phrase), `TRADEMARKS.md missing: ${phrase}`);
  }
  const brandLicense = read('brand/LICENSE');
  assert.match(brandLicense, /All rights reserved/i);
  assert.match(brandLicense, /brand\/profile\.schema\.json.*MIT/i);
  for (const rel of ['docs/thesis/LICENSE', 'docs/research/LICENSE', 'math/LICENSE']) {
    const txt = read(rel);
    assert.ok(txt.includes('CC BY-SA 4.0'), `${rel} missing CC BY-SA 4.0`);
    assert.ok(txt.includes('https://creativecommons.org/licenses/by-sa/4.0/'), `${rel} missing CC license URL`);
    assert.match(txt, /MIT License/i, `${rel} missing MIT carve-out for code/YAML`);
  }
  assert.match(read('docs/thesis/LICENSE'), /theses\.yaml/);
  assert.match(read('math/LICENSE'), /math\/catalog\.yaml/);
  assert.equal(existsSync(join(root, 'site/math')), false, 'math/ stays off published site/');
  assert.equal(existsSync(join(root, 'docs/blog/LICENSE')), false, 'docs/blog/ stays under root MIT');
  assert.equal(existsSync(join(root, 'site/assets/brand/LICENSE')), false, 'do not add extra files to site/assets/brand/');
  const legal = read('site/legal.html');
  assert.ok(legal.includes('TRADEMARKS.md'), 'site/legal.html missing TRADEMARKS.md');
  assert.ok(legal.includes('CC BY-SA 4.0'), 'site/legal.html missing CC BY-SA 4.0');
});

test('README family table is generated from repos.json (scripts/build-family-readme.mjs --check)', () => {
  assert.ok(syncFamilyReadme(true), 'README.md family table is out of date; run: node scripts/build-family-readme.mjs');
});

test('the docs are built from docs/knowledge and up to date (scripts/site/build-docs.mjs)', () => {
  assert.ok(pages.includes('site/docs/repos/index.html') && pages.includes('site/docs/graph.html'), 'docs repos index and graph');
  execFileSync(process.execPath, [join(root, 'scripts/site/build-docs.mjs'), '--check'], { stdio: 'pipe' });
  const graph = JSON.parse(read('site/docs/graph.json'));
  const ids = new Set(graph.nodes.map((n) => n.id));
  for (const l of graph.links) assert.ok(ids.has(l.source) && ids.has(l.target), `${l.source} -> ${l.target}`);
  const linked = new Set(graph.links.flatMap((l) => [l.source, l.target]));
  for (const n of graph.nodes) assert.ok(linked.has(n.id), `${n.id} is an orphan: link it from another page`);
});

// The text of an HTML fragment, by a scan (as build-docs.mjs does), so no half-stripped tag is left.
function plain(html) {
  let out = '';
  let inTag = false;
  for (const c of html) {
    if (c === '<') inTag = true;
    else if (c === '>') inTag = false;
    else if (!inTag) out += c;
  }
  return out;
}

test('every docs page reads one screen at a time, bottom line first (docs/design-system.md, "One screen at a time")', () => {
  const docs = pages.filter((f) => f.startsWith('site/docs/') && f !== 'site/docs/graph.html');
  assert.ok(docs.length > 10, 'docs pages');
  const js = read('site/assets/docs.js');
  assert.doesNotMatch(js.replace(/\/\*[\s\S]*?\*\//g, ''), /fetch\(|XMLHttpRequest|localStorage|https?:\/\//, 'docs.js makes no requests and stores nothing');
  for (const f of docs) {
    const h = read(f);
    assert.match(h, /<script src="(\.\.\/)*assets\/docs\.js" defer><\/script>/, `${f}: no docs.js`);
    const screens = [...h.matchAll(/<section class="screen" id="([^"]+)">\n<h([12]) tabindex="-1">/g)];
    assert.ok(screens.length >= 1 && screens[0][2] === '1', `${f}: the title opens the first screen`);
    assert.equal(new Set(screens.map((m) => m[1])).size, screens.length, `${f}: screen ids are unique`);
    if (screens.length > 1) for (const [, id] of screens) assert.ok(h.includes(`<a href="#${id}"`), `${f}: the step list has no #${id}`);
    assert.match(h, /<nav class="sc-nav" aria-label="Back and next">/, `${f}: Back and Next`);
    for (const [, id, open] of h.matchAll(/<section class="screen" id="([^"]+)">\n<h[12][^>]*>[\s\S]*?<\/h[12]>\n(.{0,16})/g)) {
      assert.ok(open.startsWith('<p class="bl">'), `${f}: #${id} opens without a bottom line`);
    }
    for (const [, bl] of h.matchAll(/<p class="bl">([\s\S]*?)<\/p>/g)) {
      const text = plain(bl).replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
      assert.ok(text.length <= 200, `${f}: a bottom line is one or two short sentences, not ${text.length} characters: "${text.slice(0, 60)}..."`);
    }
  }
});

test('the credits page is built from credits.json and up to date (scripts/site/build-credits.mjs)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-credits.mjs'), '--check'], { stdio: 'pipe' });
  const credits = JSON.parse(read('credits.json'));
  assert.match(credits.checked, /^\d{4}-\d{2}-\d{2}$/, 'checked date');
  const entries = [...credits.adopted, ...credits.tooling, ...credits.prior_art];
  const seen = new Set();
  for (const e of entries) {
    assert.ok(e.name && e.license && (e.job || e.why || e.use), `${e.name}: name, license and what we use it for`);
    assert.match(e.url, /^https:\/\//, `${e.name}: https link`);
    assert.ok(!seen.has(e.url), `${e.name}: listed twice`);
    seen.add(e.url);
  }
  // An open-source credit names a license the repo's file states, never a guess.
  for (const e of [...credits.adopted, ...credits.tooling]) assert.match(e.license, /^(MIT|Apache-2\.0|OFL-1\.1|MIT OR CC0-1\.0)$/, e.name);
  const repoNames = new Set(JSON.parse(read('repos.json')).repos.map((r) => r.name));
  for (const e of credits.adopted) for (const r of e.in) assert.ok(repoNames.has(r), `${e.name}: ${r} is not in repos.json`);
  for (const i of [...credits.give_back, ...credits.help_wanted]) assert.match(i.url, new RegExp(`^https://github\\.com/${credits.org}/`), `${i.title}: points at the ${credits.org} repos`);
  assert.match(read('site/index.html'), /href="credits\.html#help-us"/, 'Contribute links the credits page');
});

test('the security page renders avd-toolkit standards security review map at its pin, and nothing of its own (scripts/site/build-security.mjs)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-security.mjs'), '--check'], { stdio: 'pipe' });
  // The map lives in avd-toolkit/standards; this copy must be the file at the locked commit, byte for byte.
  const lock = JSON.parse(read('site/data/security-review.lock.json'));
  assert.match(lock.commit, /^[0-9a-f]{40}$/, 'lock pins a full commit');
  assert.match(lock.source, /^https:\/\/github\.com\/[\w-]+\/avd-toolkit$/, 'lock names avd-toolkit');
  const hash = createHash('sha256').update(readFileSync(join(root, 'site/data/security-review.json'))).digest('hex');
  assert.equal(hash, lock.sha256, 'site/data/security-review.json matches the lock; copy it from avd-toolkit, never edit it');
  const map = JSON.parse(read('site/data/security-review.json'));
  assert.equal(map.schema, 'avd-assess-security-review/v1');
  const html = read('site/security.html');
  for (const a of map.areas) for (const c of a.claims) {
    assert.ok(html.includes(`id="c-${c.id}"`), `claim ${c.id} rendered`);
    assert.match(c.standing, /^(run|guarded|built|designed)$/, `${c.id}: standing`);
    for (const ev of c.evidence) if (ev.repo !== 'avd-assess') assert.match(ev.url, /^https:\/\/github\.com\/avd-ops\/[a-z0-9-]+\/blob\/[0-9a-f]{40}\//, `${c.id}: evidence pinned to a commit`);
  }
  const pinned = /^https:\/\/github\.com\/avd-ops\/[a-z0-9-]+\/blob\/[0-9a-f]{40}\//;
  assert.match(map.maturity.source.url, pinned, 'maturity source pinned');
  for (const t of map.threats) if (t.formal !== 'none') assert.match(t.formal.url, pinned, `${t.repo}: formal review pinned`);
  for (const g of map.gaps) if (g.issue) assert.match(g.issue, /^https:\/\/github\.com\/avd-ops\/[a-z0-9-]+\/issues\/\d+$/, `${g.id}: issue link`);
  for (const o of map.operator) assert.ok(html.includes(`id="o-${o.id}"`), `operator item ${o.id} rendered`);
  for (const q of map.checklist) assert.ok(html.includes(`id="q-${q.id}"`), `question ${q.id} rendered`);
  // avd-toolkit standards files are linked at the locked commit, never at a branch.
  assert.ok(!/github\.com\/avd-ops\/avd-toolkit\/(blob|tree)\/main\//.test(html), 'no unpinned avd-toolkit link');
  assert.match(read('.github/dependabot.yml'), /package-ecosystem:\s*"github-actions"/);
  const sbom = JSON.parse(read('sbom.spdx.json'));
  assert.equal(sbom.spdxVersion, 'SPDX-2.3');
  assert.ok(Array.isArray(sbom.packages) && sbom.packages.length > 1);
});

test('the threat register matrix on site/security.html is SHA-256 locked and fails closed on unsafe evidence URLs', () => {
  const threatLock = JSON.parse(read('site/data/threat-register.lock.json'));
  assert.match(threatLock.commit, /^[0-9a-f]{40}$/, 'threat-register lock pins a full 40-char commit');
  assert.match(threatLock.source, /^https:\/\/github\.com\/[\w-]+\/avd-toolkit$/, 'threat-register lock names avd-toolkit');
  assert.equal(threatLock.path, 'standards/threat-register.json', 'threat-register lock path');
  const threatHash = createHash('sha256').update(readFileSync(join(root, 'site/data/threat-register.json'))).digest('hex');
  assert.equal(threatHash, threatLock.sha256, 'site/data/threat-register.json matches the lock; copy it from avd-toolkit, never edit it');

  const reg = JSON.parse(read('site/data/threat-register.json'));
  assert.equal(reg.schema, 'avd-threat-register/v1');
  assert.equal(reg.threats.length, 18);

  const html = read('site/security.html');
  assert.ok(html.includes('id="threat-register"'), 'threat-register section rendered');
  assert.ok(html.includes(reg.version), 'c38Version rendered');
  assert.ok(html.includes(threatLock.sha256), 'c38Sha256 rendered');
  assert.ok(html.includes(reg.updated), 'updated date rendered');
  assert.ok(html.includes(`${threatLock.source}/blob/${threatLock.commit}/${threatLock.path}`), 'pinned commit link rendered');
  assert.ok(!/github\.com\/avd-ops\/avd-toolkit\/(blob|tree)\/main\//.test(html), 'no unpinned avd-toolkit link');
  assert.doesNotMatch(html, /<pre\b/i, 'security.html has no <pre> blocks');

  for (const t of reg.threats) {
    assert.ok(html.includes(`id="tr-${t.id}"`), `${t.id} rendered`);
    for (const profile of ['commercial', 'azure-usgov', 'm365-gcch', 'dod']) {
      assert.ok(t.cloudParity[profile], `${t.id}: cloudParity.${profile}`);
      assert.ok(t.proofByCloud[profile], `${t.id}: proofByCloud.${profile}`);
    }
    assert.equal(t.cloudParity.secretTopSecretNote, 'not publicly documented -- verify with Microsoft account team');
  }
  for (const label of ['Commercial', 'Azure US Gov', 'M365 GCC High', 'DoD', 'not_assessed', 'activeWaiverCount', 'expiredWaiverCount']) {
    assert.ok(html.includes(label), `security.html includes ${label}`);
  }

  const mainHtml = (html.match(/<main id="main" class="security">[\s\S]*?<\/main>/) || [''])[0];
  assert.ok(mainHtml.length > 0, 'main.security present');
  for (const [tag] of mainHtml.matchAll(/<a\b[^>]*\bhref="https?:\/\/[^"]+"[^>]*>/gi)) {
    assert.match(tag, /\brel="noopener noreferrer"/i, `external link missing rel="noopener noreferrer": ${tag}`);
  }

  // Fail-closed URL validation checks (dynamically assembled to avoid static literals).
  const httpUrl = ['http', '://learn.microsoft.com/azure/virtual-desktop/'].join('');
  const userinfoUrl = ['https://', 'reviewer', '@learn.microsoft.com/azure/virtual-desktop/'].join('');
  const jsUrl = ['javascript', ':alert(1)'].join('');
  assert.throws(() => validateHttpsNoUserinfoUrl(httpUrl, 'test-http'), /https:\/\//);
  assert.throws(() => validateHttpsNoUserinfoUrl(userinfoUrl, 'test-userinfo'), /userinfo/);
  assert.throws(() => validateHttpsNoUserinfoUrl(jsUrl, 'test-js'), /https:\/\//);
  assert.equal(validateHttpsNoUserinfoUrl('https://learn.microsoft.com/azure/virtual-desktop/set-up-mfa', 'valid'), 'https://learn.microsoft.com/azure/virtual-desktop/set-up-mfa');

  const map = JSON.parse(read('site/data/security-review.json'));
  const lock = JSON.parse(read('site/data/security-review.lock.json'));
  const badHttpReg = structuredClone(reg);
  badHttpReg.threats[0].evidenceLinks[0].url = httpUrl;
  assert.throws(() => buildSecurityHtml({ map, lock, threatRegister: badHttpReg, threatLock }), /https:\/\//);

  const badUserinfoReg = structuredClone(reg);
  badUserinfoReg.threats[0].evidenceLinks[0].url = userinfoUrl;
  assert.throws(() => buildSecurityHtml({ map, lock, threatRegister: badUserinfoReg, threatLock }), /userinfo/);
});

test('repos.json lists every public repo with a docs page, and every page links its repo or archive/successor', () => {
  const family = JSON.parse(read('repos.json'));
  for (const r of family.repos) {
    assert.ok(existsSync(join(root, r.docs)), `${r.name}: ${r.docs}`);
    if (r.name === 'avd-ops') continue;
    if (r.maturity === 'parked') {
      assert.match(read(r.docs), new RegExp(`https://github\\.com/(?:${r.repo}|avd-ops/avd-(?:archive|inspect|toolkit|ops))`), r.name);
    } else {
      assert.match(read(r.docs), new RegExp(`https://github\\.com/${r.repo}`), r.name);
    }
  }
});

test('avd-ops names no project outside the family it shouldn\'t (repos.json banned)', () => {
  const { banned } = JSON.parse(read('repos.json'));
  const re = new RegExp(`(?<![\\w-])(${banned.join('|')})(?![\\w-])`, 'i');
  const files = execFileSync('git', ['-C', root, 'ls-files', '--cached', '--others', '--exclude-standard'], { encoding: 'utf8' }).split('\n').filter(Boolean);
  for (const f of files) {
    if (!existsSync(join(root, f)) || statSync(join(root, f)).isDirectory()) continue;
    const text = readFileSync(join(root, f), 'utf8');
    if (text.includes('\u0000')) continue;
    if (f === 'repos.json') {
      const { banned: _omitted, ...rest } = JSON.parse(text);
      assert.doesNotMatch(JSON.stringify(rest, null, 2), re, f);
      continue;
    }
    assert.doesNotMatch(text, re, f);
  }
  assert.doesNotMatch(read('lifecycle.json'), re, 'lifecycle.json');
});

test('lifecycle.json cross-validates against repos.json, ADRs, and ADR 0071 bottom lines', () => {
  const reposDoc = JSON.parse(read('repos.json'));
  const lcDoc = JSON.parse(read('lifecycle.json'));
  assert.equal(lcDoc.schema, 'avd-ops-lifecycle/v1');
  assert.ok(Array.isArray(lcDoc.repos) && lcDoc.repos.length >= 13);

  const lcByName = new Map(lcDoc.repos.map((e) => [e.name, e]));
  assert.equal(lcByName.size, lcDoc.repos.length, 'lifecycle.json repo names are unique');

  const reposByName = new Map(reposDoc.repos.map((r) => [r.name, r]));
  for (const r of reposDoc.repos) {
    const lc = lcByName.get(r.name);
    assert.ok(lc, `${r.name} in repos.json must exist in lifecycle.json`);
    assert.equal(lc.repo, r.repo, `${r.name}: repo slug matches`);
    assert.equal(lc.branch, r.branch, `${r.name}: branch matches`);
    assert.equal(lc.in_repos_json, true, `${r.name}: in_repos_json must be true`);
    if (lc.lifecycle === 'archived') {
      assert.equal(r.maturity, 'parked', `${r.name}: archived repo must have maturity === 'parked'`);
    }
  }

  const decisionsDir = join(root, 'docs/knowledge/decisions');
  const decisionFiles = readdirSync(decisionsDir).filter((f) => f.endsWith('.md'));

  for (const lc of lcDoc.repos) {
    assert.match(lc.lifecycle, /^(active|maintenance|dormant|archived)$/, `${lc.name}: valid lifecycle`);
    assert.equal(lc.github_archived, lc.lifecycle === 'archived', `${lc.name}: github_archived matches lifecycle`);
    if (lc.in_repos_json) {
      assert.ok(reposByName.has(lc.name), `${lc.name}: in_repos_json=true must exist in repos.json`);
    } else {
      assert.ok(!reposByName.has(lc.name), `${lc.name}: in_repos_json=false must not exist in repos.json`);
    }

    for (const adrField of ['lifecycle_adr', 'superseded_adr']) {
      const adr = lc[adrField];
      if (!adr) continue;
      const match = decisionFiles.find((f) => f.startsWith(`${adr}-`));
      assert.ok(match, `${lc.name}: ${adrField} ${adr} file exists under docs/knowledge/decisions/`);
      const md = read(`docs/knowledge/decisions/${match}`);
      const fm = (md.match(/^---\r?\n([\s\S]*?)\r?\n---/) || [])[1] || '';
      assert.match(fm, /^status:\s*accepted\b/m, `${match}: status must be accepted`);
    }
  }

  assert.doesNotMatch(read('lifecycle.json'), /avd-benchmark\/bicep\/runner\//, 'no nonexistent avd-benchmark/bicep/runner/ ref');
  const adr0071Md = 'docs/knowledge/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.md';
  assert.ok(existsSync(join(root, adr0071Md)), 'ADR 0071 markdown exists');
  assert.doesNotMatch(read(adr0071Md), /avd-benchmark\/bicep\/runner\//, 'ADR 0071 has no nonexistent avd-benchmark/bicep/runner/ ref');

  const adr0071Html = 'site/docs/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.html';
  assert.ok(pages.includes(adr0071Html), 'ADR 0071 site page exists');
  const blMatches = [...read(adr0071Html).matchAll(/<p class="bl">([\s\S]*?)<\/p>/g)];
  assert.ok(blMatches.length >= 1, 'ADR 0071 has bottom line paragraphs');
  for (const [, bl] of blMatches) {
    const text = plain(bl).replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
    assert.ok(text.length <= 200, `ADR 0071 bottom line exceeds 200 chars (${text.length})`);
  }
});

test('the architecture page renders logical, network, traffic and Bicep DAG diagrams with SVG, Mermaid and Draw.io exports (scripts/site/build-diagrams.mjs)', async () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-diagrams.mjs'), '--check'], { stdio: 'pipe' });
  const { INLINE_SVGS } = await import('../scripts/site/build-diagrams.mjs');
  const html = read('site/architecture.html');
  for (const id of ['logical-diagram', 'network-diagram', 'traffic-diagram', 'dag-diagram']) {
    assert.ok(html.includes(`id="${id}"`), `architecture.html has #${id}`);
  }
  const mainHtml = (html.match(/<main id="main"[\s\S]*?<\/main>/) || [''])[0];
  const inlineSvgs = [...mainHtml.matchAll(/<svg\b[\s\S]*?<\/svg>/g)].map((m) => m[0]);
  const expectedSlugs = ['avd-logical-control-planes', 'avd-network-topology', 'avd-traffic-flows', 'avd-bicep-dag'];
  assert.equal(inlineSvgs.length, expectedSlugs.length, 'architecture.html has 4 inline diagram SVGs');
  expectedSlugs.forEach((slug, i) => {
    assert.equal(inlineSvgs[i], INLINE_SVGS[slug], `site/architecture.html inline SVG #${i + 1} (${slug}) matches build-diagrams.mjs INLINE_SVGS`);
    for (const ext of ['svg', 'mmd', 'drawio']) {
      const rel = `assets/diagrams/${slug}.${ext}`;
      assert.ok(html.includes(`href="${rel}"`), `architecture.html links ${rel}`);
      assert.ok(existsSync(join(root, 'site', rel)), `site/${rel} exists`);
    }
  });
});

test('retiring repo blob/<sha> archival URLs only appear in allowlisted historical/pinned locations', () => {
  const retiringBlobRe = /https:\/\/github\.com\/avd-ops\/avd-(?:current-state|assess|benchmark|swarm|landing-zone)\/blob\/[0-9a-f]{40}\//i;
  const allowlistedPrefixes = [
    'docs/blog/',
    'docs/research/',
    'docs/thesis/',
    'brain/',
    'migration-factory/contracts/pinned/',
    'site/blog/',
    'site/linecheck/packs/',
    'site/data/',
    'site/standards/',
  ];
  const allowlistedExact = new Set(['site/security.html']);
  const files = execFileSync('git', ['-C', root, 'ls-files', '--cached', '--others', '--exclude-standard'], { encoding: 'utf8' })
    .split(/\r?\n/)
    .filter(Boolean);
  for (const rawPath of files) {
    const f = rawPath.replace(/\\/g, '/');
    if (allowlistedExact.has(f) || allowlistedPrefixes.some((p) => f.startsWith(p))) continue;
    if (!existsSync(join(root, f)) || statSync(join(root, f)).isDirectory()) continue;
    const text = readFileSync(join(root, f), 'utf8');
    if (text.includes('\u0000')) continue;
    assert.doesNotMatch(text, retiringBlobRe, `${f}: retiring repo blob/<sha> URL outside archival allowlist`);
  }
});

