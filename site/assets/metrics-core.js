/* Pure and dependency-injected client logic for site/metrics.html (GDPR/ePrivacy ADR 0070).
   Initial page load reads ONLY same-origin data/metrics.json. api.github.com is fetched ONLY when the user
   clicks Refresh, with credentials omitted and referrer disabled, and rate-limit state kept in memory only.
   Community research project, not for production, as is; not affiliated with the author's employer or Microsoft. */

export const GITHUB_REPOS_URL = 'https://api.github.com/orgs/avd-ops/repos?per_page=100&type=public';
export const FULL_NAME_RE = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
export const MIN_COOLDOWN_MS = 60 * 1000;

export function isValidFullName(fullName) {
  return typeof fullName === 'string' && FULL_NAME_RE.test(fullName);
}

export function readRateLimit(getHeader) {
  if (typeof getHeader !== 'function') return null;
  const rawRem = getHeader('x-ratelimit-remaining');
  const rawReset = getHeader('x-ratelimit-reset');
  if (rawRem === null || rawReset === null || rawRem === '' || rawReset === '') return null;
  const remaining = Number(rawRem);
  const reset = Number(rawReset);
  return Number.isFinite(remaining) && Number.isFinite(reset) ? { remaining, reset } : null;
}

export function cooldownUntilFromRate(rate, status, now = Date.now()) {
  const resetMs = rate && rate.reset > 0 ? rate.reset * 1000 : 0;
  if (rate && rate.remaining === 0 && resetMs > now) return resetMs;
  if (status === 403 || status === 429) return resetMs > now ? resetMs : now + MIN_COOLDOWN_MS;
  return 0;
}

export function formatCooldownTime(ms) {
  try {
    return new Date(ms).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  } catch {
    return 'later';
  }
}

export function mergeLiveRepos(doc, ghRepos, now = Date.now()) {
  if (!Array.isArray(ghRepos)) return doc;
  const publicRepos = ghRepos.filter((r) => r && !r.archived && !r.fork && !r.private && isValidFullName(r.full_name) && typeof r.name === 'string' && r.name.length > 0);
  if (!publicRepos.length) return doc;
  const sevenDaysAgo = now - 7 * 86400 * 1000;
  const ghByName = new Map(publicRepos.map((r) => [r.name, r]));
  const existing = new Map((doc.repos || []).map((r) => [r.name, r]));
  const merged = [];

  for (const r of doc.repos || []) {
    const gh = ghByName.get(r.name);
    if (!gh && ghByName.size > 0) continue;
    merged.push(r);
  }
  for (const gh of publicRepos) {
    if (existing.has(gh.name)) continue;
    merged.push({
      name: gh.name,
      repo: gh.full_name,
      layer: 'front-door',
      maturity: 'design',
      mergedPrs30d: 0,
      mergedPrs7d: 0,
      commits30d: 0,
      commits7d: 0,
      releasesCount: 0,
      latestRelease: null,
      ciConclusion: 'unknown',
      openIssues: gh.open_issues_count || 0,
      score: 0,
      badges: [],
    });
  }

  merged.sort((a, b) => b.score - a.score || b.mergedPrs30d - a.mergedPrs30d || b.commits30d - a.commits30d || a.name.localeCompare(b.name));
  merged.forEach((r, idx) => { r.rank = idx + 1; });

  const active7dCount = merged.filter((r) => {
    const gh = ghByName.get(r.name);
    return (gh && Date.parse(gh.pushed_at) >= sevenDaysAgo) || r.mergedPrs7d > 0 || r.commits7d > 0;
  }).length;
  const greenCiCount = merged.filter((r) => r.ciConclusion === 'success').length;

  return {
    ...doc,
    totals: {
      ...(doc.totals || {}),
      repos: merged.length,
      greenCiCount,
      greenCiPct: merged.length ? Math.round((greenCiCount / merged.length) * 100) : 0,
      active7dCount,
    },
    repos: merged,
  };
}

export function createMetricsController({
  fetchImpl = (...args) => globalThis.fetch(...args),
  now = () => Date.now(),
  onRender = () => {},
  onStatus = () => {},
  onBusy = () => {},
} = {}) {
  let currentDoc = null;
  let cooldownUntil = 0;
  let busy = false;
  let liveCheckedAt = null;

  async function loadSnapshot() {
    try {
      const res = await fetchImpl('data/metrics.json', { cache: 'no-cache' });
      if (!res.ok) return { ok: false, status: res.status };
      currentDoc = await res.json();
      onRender(currentDoc, liveCheckedAt);
      return { ok: true, doc: currentDoc };
    } catch {
      return { ok: false, reason: 'network' };
    }
  }

  async function refreshLive() {
    if (busy) return { ok: false, reason: 'busy' };
    const t = now();
    if (cooldownUntil > t) {
      const msg = `GitHub rate-limit cooldown active until ${formatCooldownTime(cooldownUntil)}. Showing current snapshot.`;
      onStatus(msg);
      return { ok: false, reason: 'cooldown', cooldownUntil };
    }

    busy = true;
    onBusy(true);
    onStatus('Refreshing live GitHub stats...');
    try {
      if (!currentDoc) {
        await loadSnapshot();
      }
      const ghRes = await fetchImpl(GITHUB_REPOS_URL, {
        credentials: 'omit',
        referrerPolicy: 'no-referrer',
        headers: { Accept: 'application/vnd.github+json' },
      });
      const rate = readRateLimit((h) => ghRes.headers?.get?.(h) ?? null);
      const nextCooldown = cooldownUntilFromRate(rate, ghRes.status, now());
      if (nextCooldown > 0) cooldownUntil = nextCooldown;

      if (ghRes.status === 403 || ghRes.status === 429) {
        const msg = cooldownUntil > now()
          ? `GitHub rate limit reached (HTTP ${ghRes.status}). Try again after ${formatCooldownTime(cooldownUntil)}.`
          : `GitHub rate limit reached (HTTP ${ghRes.status}). Keeping current snapshot.`;
        onStatus(msg);
        return { ok: false, reason: 'rate-limited', status: ghRes.status, cooldownUntil };
      }
      if (!ghRes.ok) {
        onStatus(`GitHub returned HTTP ${ghRes.status}. Keeping current snapshot.`);
        return { ok: false, reason: 'http', status: ghRes.status };
      }

      const ghRepos = await ghRes.json();
      if (!Array.isArray(ghRepos) || !ghRepos.length) {
        onStatus('GitHub returned no repositories. Keeping current snapshot.');
        return { ok: false, reason: 'empty' };
      }

      currentDoc = mergeLiveRepos(currentDoc || { totals: {}, layers: [], repos: [] }, ghRepos, now());
      liveCheckedAt = new Date(now()).toISOString().slice(0, 10);
      onRender(currentDoc, liveCheckedAt);
      const rateNote = rate && Number.isFinite(rate.remaining) ? ` (${rate.remaining} unauthenticated requests remaining this hour)` : '';
      onStatus(`Live GitHub check complete (${liveCheckedAt})${rateNote}.`);
      return { ok: true, doc: currentDoc, liveCheckedAt, cooldownUntil };
    } catch {
      onStatus('Could not reach api.github.com. Keeping current snapshot.');
      return { ok: false, reason: 'network' };
    } finally {
      busy = false;
      onBusy(false);
    }
  }

  return {
    loadSnapshot,
    refreshLive,
    getState: () => ({ busy, cooldownUntil, liveCheckedAt, doc: currentDoc }),
  };
}
