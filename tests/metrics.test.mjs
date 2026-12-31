// Tests for the activity & leaderboard metrics page (scripts/site/fetch-metrics.mjs and scripts/site/build-metrics.mjs).
// Run: node --test tests/metrics.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { computeRepoScore, computeBadges, summarizeMetrics } from '../scripts/site/fetch-metrics.mjs';
import { filterActiveRepos, parseNextLink } from '../scripts/site/fetch-releases.mjs';
import { buildMetricsHtml } from '../scripts/site/build-metrics.mjs';
import {
  GITHUB_REPOS_URL,
  isValidFullName,
  mergeLiveRepos,
  createMetricsController,
} from '../site/assets/metrics-core.js';

const root = fileURLToPath(new URL('../', import.meta.url));

test('site/metrics.html is up to date (scripts/site/build-metrics.mjs --check)', () => {
  execFileSync(process.execPath, [join(root, 'scripts/site/build-metrics.mjs'), '--check'], { stdio: 'pipe' });
  assert.ok(existsSync(join(root, 'site/metrics.html')), 'site/metrics.html');
});

test('computeRepoScore and computeBadges calculate XP and achievements', () => {
  const score = computeRepoScore({ mergedPrs30d: 6, commits30d: 10, releasesCount: 2, ciConclusion: 'success' });
  assert.equal(score, 6 * 10 + 10 * 2 + 2 * 25 + 50);

  const badges = computeBadges({
    maturity: 'proven',
    mergedPrs30d: 6,
    releasesCount: 1,
    ciConclusion: 'success',
    openIssues: 0,
  });
  assert.deepEqual(badges, ['Proven', 'Green CI', 'Shipped', 'High Velocity', 'Zero Backlog']);
});

test('summarizeMetrics ranks repos and aggregates layers', () => {
  const summary = summarizeMetrics([
    { name: 'repo-a', repo: 'avd-ops/repo-a', layer: 'assess', maturity: 'proven', mergedPrs30d: 5, mergedPrs7d: 2, commits30d: 10, commits7d: 3, releasesCount: 1, ciConclusion: 'success', score: 145, badges: ['Proven'] },
    { name: 'repo-b', repo: 'avd-ops/repo-b', layer: 'build', maturity: 'pre-beta', mergedPrs30d: 1, mergedPrs7d: 0, commits30d: 2, commits7d: 0, releasesCount: 0, ciConclusion: 'failure', score: 14, badges: [] },
  ], '2026-11-20');

  assert.equal(summary.schema, 'avd-ops-metrics/v1');
  assert.equal(summary.repos[0].rank, 1);
  assert.equal(summary.repos[0].name, 'repo-a');
  assert.equal(summary.totals.greenCiCount, 1);
  assert.equal(summary.totals.greenCiPct, 50);
  assert.equal(summary.totals.active7dCount, 1);
  assert.equal(summary.layers[0].layer, 'assess');
});

test('buildMetricsHtml renders scoreboard, podium, layers, and all active repos', () => {
  const reposDoc = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8'));
  const lifecycleDoc = JSON.parse(readFileSync(join(root, 'lifecycle.json'), 'utf8'));
  const activeRepos = filterActiveRepos(reposDoc.repos, lifecycleDoc);
  const metricsDoc = JSON.parse(readFileSync(join(root, 'site/data/metrics.json'), 'utf8'));
  const html = buildMetricsHtml(metricsDoc);

  assert.match(html, /data-metrics-lede/);
  assert.match(html, /data-metrics-kpis/);
  assert.match(html, /data-metrics-podium/);
  assert.match(html, /data-metrics-layers/);
  assert.match(html, /data-metrics-filters/);
  assert.match(html, /Top 3 repositories/);
  for (const r of activeRepos) {
    assert.ok(html.includes(r.name), `metrics.html includes ${r.name}`);
  }
  assert.match(html, /<script type="module" src="assets\/metrics\.js"><\/script>/);
  assert.match(html, /id="metrics-refresh"/);
  assert.match(html, /id="metrics-status" aria-live="polite"/);
  assert.match(html, /api\.github\.com/);
});

test('filterActiveRepos and parseNextLink filter archived/parked repos and paginate Link headers', () => {
  const filtered = filterActiveRepos(
    [
      { name: 'avd-inspect', maturity: 'proven' },
      { name: 'avd-toolkit', maturity: 'proven' },
      { name: 'avd-assess', maturity: 'parked' },
      { name: 'avd-old', maturity: 'pre-beta' },
    ],
    {
      repos: [
        { name: 'avd-inspect', lifecycle: 'active' },
        { name: 'avd-toolkit', lifecycle: 'active' },
        { name: 'avd-old', lifecycle: 'archived' },
      ],
    },
  );
  assert.deepEqual(filtered.map((r) => r.name), ['avd-inspect', 'avd-toolkit']);
  assert.equal(
    parseNextLink('<https://api.github.com/repos/avd-ops/avd-toolkit/releases?page=2>; rel="next", <https://api.github.com/repos/avd-ops/avd-toolkit/releases?page=5>; rel="last"'),
    'https://api.github.com/repos/avd-ops/avd-toolkit/releases?page=2',
  );
  assert.equal(parseNextLink('<https://api.github.com/repos/avd-ops/avd-toolkit/releases?page=1>; rel="prev"'), null);
});

test('metrics-core loadSnapshot makes zero external fetch calls and uses cache no-cache', async () => {
  const calls = [];
  const fetchImpl = async (url, opts) => {
    calls.push({ url, opts });
    return {
      ok: true,
      status: 200,
      headers: new Map(),
      json: async () => ({ fetchedAt: '2026-12-27', totals: { repos: 1 }, layers: [], repos: [] }),
    };
  };
  let rendered = false;
  const ctrl = createMetricsController({ fetchImpl, onRender: () => { rendered = true; } });
  const res = await ctrl.loadSnapshot();
  assert.equal(res.ok, true);
  assert.equal(rendered, true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'data/metrics.json');
  assert.equal(calls[0].opts.cache, 'no-cache');
  const isGitHubApiUrl = (rawUrl) => {
    try {
      return new URL(String(rawUrl), 'https://avd-ops.dev').hostname === 'api.github.com';
    } catch {
      return false;
    }
  };
  assert.ok(!calls.some((c) => isGitHubApiUrl(c.url)), 'zero api.github.com calls on load');
});

test('metrics-core refreshLive omits credentials and referrer, toggles busy, and honors 403/429 cooldown', async () => {
  const calls = [];
  const busyEvents = [];
  const statuses = [];
  let clock = 1_700_000_000_000;
  const resetSec = Math.floor(clock / 1000) + 600;

  const fetchImpl = async (url, opts) => {
    calls.push({ url, opts });
    if (url === 'data/metrics.json') {
      return { ok: true, status: 200, headers: new Map(), json: async () => ({ fetchedAt: '2026-12-27', totals: {}, layers: [], repos: [] }) };
    }
    return {
      ok: false,
      status: 429,
      headers: new Map([['x-ratelimit-remaining', '0'], ['x-ratelimit-reset', String(resetSec)]]),
      json: async () => ({}),
    };
  };

  const ctrl = createMetricsController({
    fetchImpl,
    now: () => clock,
    onBusy: (b) => busyEvents.push(b),
    onStatus: (m) => statuses.push(m),
  });
  await ctrl.loadSnapshot();
  const r1 = await ctrl.refreshLive();
  assert.equal(r1.ok, false);
  assert.equal(r1.reason, 'rate-limited');
  assert.equal(calls[1].url, GITHUB_REPOS_URL);
  assert.equal(calls[1].opts.credentials, 'omit');
  assert.equal(calls[1].opts.referrerPolicy, 'no-referrer');
  assert.deepEqual(busyEvents, [true, false]);
  assert.match(statuses.at(-1), /429/);

  // Immediate retry during cooldown must not issue another network request.
  const r2 = await ctrl.refreshLive();
  assert.equal(r2.ok, false);
  assert.equal(r2.reason, 'cooldown');
  assert.equal(calls.length, 2);

  // After 403 with no reset header, fallback cooldown blocks immediate retry too.
  let c403 = 0;
  const ctrl403 = createMetricsController({
    fetchImpl: async (url) => {
      c403 += 1;
      if (url === 'data/metrics.json') return { ok: true, status: 200, headers: new Map(), json: async () => ({ totals: {}, layers: [], repos: [] }) };
      return { ok: false, status: 403, headers: new Map(), json: async () => ({}) };
    },
    now: () => clock,
    onStatus: (m) => statuses.push(m),
  });
  const r403 = await ctrl403.refreshLive();
  assert.equal(r403.reason, 'rate-limited');
  assert.match(statuses.at(-1), /403/);
  const r403Retry = await ctrl403.refreshLive();
  assert.equal(r403Retry.reason, 'cooldown');
  assert.equal(c403, 2);
});

test('metrics-core validates full_name strictly and rejects malformed entries in mergeLiveRepos', () => {
  assert.equal(isValidFullName('avd-ops/avd-ops'), true);
  assert.equal(isValidFullName('org_1/repo-2.0'), true);
  for (const bad of ['', 'no-slash', 'a/b/c', 'javascript:alert(1)/x', 'org/<script>', 'https://evil.example/a/b', 'org/repo name', null]) {
    assert.equal(isValidFullName(bad), false, `expected invalid: ${String(bad)}`);
  }

  const merged = mergeLiveRepos(
    { totals: {}, layers: [], repos: [] },
    [
      { name: 'valid-repo', full_name: 'avd-ops/valid-repo', archived: false, fork: false, private: false, open_issues_count: 1, pushed_at: '2026-12-27T00:00:00Z' },
      { name: 'bad-repo', full_name: 'avd-ops/bad" onclick="x', archived: false, fork: false, private: false, open_issues_count: 0, pushed_at: '2026-12-27T00:00:00Z' },
    ],
    Date.parse('2026-12-27T12:00:00Z'),
  );
  assert.deepEqual(merged.repos.map((r) => r.repo), ['avd-ops/valid-repo']);
});
