/* Client-side click-triggered live refresh, layer/maturity filtering, and sort controls on site/metrics.html.
   Initial load fetches only same-origin data/metrics.json. api.github.com is contacted only when the user clicks
   #metrics-refresh (credentials omitted, referrer disabled, rate-limit cooldown in memory only). */
import { createMetricsController, isValidFullName } from './metrics-core.js';

function initMetricsPage() {
  if (typeof document === 'undefined') return;
  const root = document.querySelector('[data-metrics-filters]');
  const list = document.querySelector('[data-metrics-list]');
  if (!root || !list) return;

  const ledeEl = document.querySelector('[data-metrics-lede]');
  const kpisEl = document.querySelector('[data-metrics-kpis]');
  const podiumEl = document.querySelector('[data-metrics-podium]');
  const layersEl = document.querySelector('[data-metrics-layers]');
  const refreshBtn = document.getElementById('metrics-refresh');
  const refreshStatus = document.getElementById('metrics-status');
  const status = root.querySelector('[data-filter-summary]');
  const statusBox = root.querySelector('.rm-filter-status');
  const resetBtn = root.querySelector('[data-filter-reset]');

  const state = { layer: 'all', maturity: 'all', sort: 'score' };
  const MATURITY = { proven: 'Proven', 'pre-beta': 'Pre-beta', design: 'Design', parked: 'Parked' };
  const LAYER_LABELS = {
    assess: 'Assess and plan',
    build: 'Build and change',
    control: 'Control planes',
    operate: 'Operate and support',
    intelligence: 'Intelligence, on top',
    'front-door': 'Front door',
  };

  const esc = (s) => String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

  const repoGuideHref = (name) => (name === 'avd-ops' ? 'docs/index.html' : `family/${encodeURIComponent(name)}.html`);

  const ciChip = (conclusion) => {
    if (conclusion === 'success') return '<span class="chip mx-ci-pass">CI passing</span>';
    if (conclusion === 'failure') return '<span class="chip mx-ci-fail">CI failing</span>';
    return '<span class="chip">CI unknown</span>';
  };

  const getCards = () => [...list.querySelectorAll('[data-metrics-card]')];

  const syncButtons = (attr, value) => {
    for (const btn of root.querySelectorAll(`[${attr}]`)) {
      btn.setAttribute('aria-pressed', String(btn.getAttribute(attr) === value));
    }
  };

  const apply = () => {
    const cards = getCards();
    if (!cards.length) return;
    const sorted = [...cards].sort((a, b) => Number(b.dataset[state.sort] || 0) - Number(a.dataset[state.sort] || 0));
    for (const card of sorted) list.appendChild(card);

    let shown = 0;
    for (const card of sorted) {
      const matchLayer = state.layer === 'all' || card.dataset.layer === state.layer;
      const matchMaturity = state.maturity === 'all' || card.dataset.maturity === state.maturity;
      const visible = matchLayer && matchMaturity;
      card.hidden = !visible;
      if (visible) shown += 1;
    }
    const filtered = state.layer !== 'all' || state.maturity !== 'all';
    if (statusBox) statusBox.hidden = !filtered;
    if (status) status.textContent = `Showing ${shown} of ${cards.length} repositor${cards.length === 1 ? 'y' : 'ies'}`;
  };

  root.addEventListener('click', (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    if (btn.hasAttribute('data-filter-layer')) {
      state.layer = btn.getAttribute('data-filter-layer');
      syncButtons('data-filter-layer', state.layer);
      apply();
    } else if (btn.hasAttribute('data-filter-maturity')) {
      state.maturity = btn.getAttribute('data-filter-maturity');
      syncButtons('data-filter-maturity', state.maturity);
      apply();
    } else if (btn.hasAttribute('data-sort')) {
      state.sort = btn.getAttribute('data-sort');
      syncButtons('data-sort', state.sort);
      apply();
    } else if (btn === resetBtn) {
      state.layer = 'all';
      state.maturity = 'all';
      state.sort = 'score';
      syncButtons('data-filter-layer', 'all');
      syncButtons('data-filter-maturity', 'all');
      syncButtons('data-sort', 'score');
      apply();
    }
  });

  const render = (metricsDoc, liveCheckedAt) => {
    const totals = metricsDoc.totals || {};
    const repos = metricsDoc.repos || [];
    const layers = metricsDoc.layers || [];
    const repoCount = totals.repos ?? repos.length;

    if (ledeEl) {
      const suffix = liveCheckedAt
        ? `snapshot as of ${esc(metricsDoc.fetchedAt || 'unknown')}; live GitHub check ${esc(liveCheckedAt)}`
        : `snapshot as of ${esc(metricsDoc.fetchedAt || 'unknown')}`;
      ledeEl.innerHTML = `Live 30-day engineering velocity, release cadence, and CI health across all ${esc(repoCount)} public repositories (${suffix}).`;
    }

    if (kpisEl) {
      kpisEl.innerHTML = [
        `<article class="card rm-mat-card"><span class="rm-role">Platform XP (30d)</span><b>${esc(totals.totalScore ?? 0)} XP</b></article>`,
        `<article class="card rm-mat-card"><span class="rm-role">Merged PRs (30d)</span><b>${esc(totals.mergedPrs30d ?? 0)}</b></article>`,
        `<article class="card rm-mat-card"><span class="rm-role">Commits (30d)</span><b>${esc(totals.commits30d ?? 0)}</b></article>`,
        `<article class="card rm-mat-card"><span class="rm-role">Published Releases</span><b>${esc(totals.releasesCount ?? 0)}</b></article>`,
        `<article class="card rm-mat-card"><span class="rm-role">Green CI Rate</span><b>${esc(totals.greenCiPct ?? 0)}% (${esc(totals.greenCiCount ?? 0)}/${esc(repoCount)})</b></article>`,
        `<article class="card rm-mat-card"><span class="rm-role">Active Repos (7d)</span><b>${esc(totals.active7dCount ?? 0)} of ${esc(repoCount)}</b></article>`,
      ].join('\n');
    }

    if (podiumEl && repos.length) {
      podiumEl.innerHTML = repos.slice(0, 3).map((r) => {
        const badgeHtml = (r.badges || []).map((b) => `<span class="chip">${esc(b)}</span>`).join(' ');
        return `<article class="card rm-card mx-podium-card">
<div class="rm-top"><span class="mx-rank">#${esc(r.rank)}</span> <span class="chip mono">${esc(r.score)} XP</span> ${ciChip(r.ciConclusion)}</div>
<h3><a class="mono" href="${repoGuideHref(r.name)}">${esc(r.name)}</a></h3>
<p class="rm-meta">${esc(r.mergedPrs30d)} merged PRs &middot; ${esc(r.commits30d)} commits &middot; ${esc(r.releasesCount)} release${r.releasesCount === 1 ? '' : 's'}</p>
<div class="rm-top">${badgeHtml}</div>
</article>`;
      }).join('\n');
    }

    if (layersEl && layers.length) {
      const maxLayerScore = Math.max(1, ...layers.map((l) => l.score));
      layersEl.innerHTML = layers.map((l) => `<article class="card rm-repo-card">
<div class="rm-top"><span class="mx-rank">#${esc(l.rank)}</span> <strong>${esc(LAYER_LABELS[l.layer] || l.layer)}</strong> <span class="chip mono">${esc(l.score)} XP</span></div>
<progress max="${esc(maxLayerScore)}" value="${esc(l.score)}"></progress>
<p class="rm-meta">${esc(l.repoCount)} repo${l.repoCount === 1 ? '' : 's'} &middot; ${esc(l.mergedPrs30d)} PRs &middot; ${esc(l.commits30d)} commits &middot; ${esc(l.releasesCount)} releases</p>
</article>`).join('\n');
    }

    if (repos.length) {
      list.innerHTML = repos.map((r) => {
        const badges = (r.badges || []).map((b) => `<span class="chip">${esc(b)}</span>`).join(' ');
        const relText = r.latestRelease ? `Latest: <code>${esc(r.latestRelease)}</code>` : 'No release yet';
        const ghLink = isValidFullName(r.repo) ? ` <a class="rm-meta" href="https://github.com/${esc(r.repo)}">GitHub</a>` : '';
        return `<article class="card rm-card" data-metrics-card data-layer="${esc(r.layer)}" data-maturity="${esc(r.maturity)}" data-score="${esc(r.score)}" data-prs="${esc(r.mergedPrs30d)}" data-commits="${esc(r.commits30d)}" data-releases="${esc(r.releasesCount)}">
<div class="rm-top"><span class="mx-rank">#${esc(r.rank)}</span> <a class="mono" href="${repoGuideHref(r.name)}"><strong>${esc(r.name)}</strong></a> <span class="mark-badge m-${esc(r.maturity)}">${esc(MATURITY[r.maturity] || r.maturity)}</span> <span class="chip">${esc(LAYER_LABELS[r.layer] || r.layer)}</span> ${ciChip(r.ciConclusion)} <span class="chip mono">${esc(r.score)} XP</span></div>
<p class="rm-meta"><strong>30d:</strong> ${esc(r.mergedPrs30d)} merged PRs (${esc(r.mergedPrs7d)} in 7d) &middot; ${esc(r.commits30d)} commits &middot; ${esc(r.releasesCount)} published release${r.releasesCount === 1 ? '' : 's'} (${relText}) &middot; ${esc(r.openIssues)} open issues</p>
<div class="rm-top">${badges}${ghLink}</div>
</article>`;
      }).join('\n');
      apply();
    }
  };

  const controller = createMetricsController({
    onRender: render,
    onStatus: (msg) => {
      if (refreshStatus) refreshStatus.textContent = msg;
    },
    onBusy: (busy) => {
      if (refreshBtn) refreshBtn.disabled = busy;
    },
  });

  if (refreshBtn) {
    refreshBtn.addEventListener('click', () => {
      controller.refreshLive();
    });
  }

  controller.loadSnapshot();
}

initMetricsPage();
