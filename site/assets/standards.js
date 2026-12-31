/* avd-ops AVD Reference Atlas browser controller (site/standards/index.html).
   Fetches library.json + map.json in parallel, builds the pure atlas index, and drives instant search,
   facet filtering, task-card routing, safe DOM result rendering, and table row filtering.
   Community research project, not for production, as is; not affiliated with the author's employer or Microsoft. */
import { buildAtlasIndex, filterAtlas, buildIssueUrl } from './standards-core.js';

const PAGE_LIMIT = 60;

const TYPE_LABELS = {
  all: 'All',
  dimension: 'Dimension',
  claim: 'Claim',
  observation: 'Observation',
  gap: 'Gap',
  endpoint: 'Endpoint',
  check: 'Check',
};

const PLANE_LABELS = {
  azure: 'Azure',
  entra: 'Entra ID',
  intune: 'Intune',
  m365: 'Microsoft 365',
  'power-platform': 'Power Platform',
};

const CLOUD_LABELS = {
  commercial: 'Commercial',
  usgov: 'US Government',
};

const STANDING_LABELS = {
  validated: 'Validated',
  observed: 'Observed',
  disputed: 'Disputed',
  gap: 'Gap',
  implemented: 'Adopted in IaC',
  measurable: 'Measurable',
  'help-wanted': 'Help wanted',
  mapped: 'Mapped',
};

const TRACK_LABELS = {
  'near-zero': 'Near-Zero',
  e5: 'E5',
  e7: 'E7 Frontier',
  enterprise: 'Enterprise',
};

const safeHref = (href) => {
  const s = String(href || '').trim();
  if (!s || /^\s*(?:javascript|data|vbscript):/i.test(s)) return '#';
  return s;
};

const el = (tag, attrs = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'href') node.setAttribute('href', safeHref(v));
    else node.setAttribute(k, String(v));
  }
  for (const kid of kids) {
    if (kid != null) node.append(kid);
  }
  return node;
};

function hydrateSelect(select, values, labelMap, allLabel) {
  if (!select) return;
  const current = select.value || 'all';
  const existingAll = select.querySelector('option[value="all"]');
  const firstText = existingAll ? existingAll.textContent : allLabel;
  select.replaceChildren(el('option', { value: 'all', text: firstText }));
  for (const val of values) {
    select.append(el('option', { value: val, text: labelMap[val] || val }));
  }
  select.value = values.includes(current) ? current : 'all';
}

function renderCard(item) {
  const badges = el('div', { class: 'chips atlas-card-badges' },
    el('span', { class: `chip atlas-type atlas-type-${item.type}`, text: TYPE_LABELS[item.type] || item.type }),
    ...item.planes.slice(0, 2).map((pl) => el('span', { class: 'chip', text: PLANE_LABELS[pl] || pl })),
    ...item.standings.slice(0, 2).map((st) => el('span', { class: 'chip', text: STANDING_LABELS[st] || st })),
    ...item.tracks.slice(0, 2).map((tr) => el('span', { class: 'chip', text: TRACK_LABELS[tr] || tr })),
  );

  const issueHref = buildIssueUrl('drift', item.issueTarget, item.issueMeta || {});
  const head = el('div', { class: 'atlas-card-head' },
    el('a', { class: 'atlas-card-title', href: item.href, text: item.title }),
    el('span', { class: 'atlas-card-id mono', text: item.id }),
  );

  const body = item.subtitle ? el('p', { class: 'atlas-card-sub', text: item.subtitle }) : null;
  const foot = el('div', { class: 'atlas-card-foot' },
    badges,
    el('a', { class: 'atlas-issue-link', href: issueHref, target: '_blank', rel: 'noopener noreferrer', text: 'Report drift' }),
  );

  return el('article', { class: 'card atlas-card' }, head, body, foot);
}

async function init() {
  const root = document.querySelector('[data-atlas-search]');
  if (!root) return;

  const queryInput = root.querySelector('[data-atlas-query]');
  const typeBtns = [...root.querySelectorAll('button[data-facet-type]')];
  const typeSelect = root.querySelector('select[data-facet-type]');
  const pillarSelect = root.querySelector('select[data-facet-pillar]');
  const planeSelect = root.querySelector('select[data-facet-plane]');
  const cloudSelect = root.querySelector('select[data-facet-cloud]');
  const standingSelect = root.querySelector('select[data-facet-standing]');
  const trackSelect = root.querySelector('select[data-facet-track]');
  const resetBtn = root.querySelector('[data-atlas-reset]');
  const summaryEl = root.querySelector('[data-atlas-summary]') || document.querySelector('[data-atlas-summary]');
  const resultsEl = root.querySelector('[data-atlas-results]') || document.querySelector('[data-atlas-results]');

  const dimRows = [...document.querySelectorAll('[data-atlas-row="dimension"]')];
  const epRows = [...document.querySelectorAll('[data-atlas-row="endpoint"]')];
  const routeBtns = [...document.querySelectorAll('[data-route-query]')];

  let library;
  let map;
  try {
    const [libRes, mapRes] = await Promise.all([
      fetch('../data/library.json'),
      fetch('../data/standards/map.json'),
    ]);
    if (!libRes.ok) throw new Error(`library.json returned HTTP ${libRes.status}`);
    if (!mapRes.ok) throw new Error(`map.json returned HTTP ${mapRes.status}`);
    [library, map] = await Promise.all([libRes.json(), mapRes.json()]);
  } catch (err) {
    if (summaryEl) {
      summaryEl.textContent = `Search index unavailable offline (${err.message}). Browse the static Dimension Atlas and Endpoint Matrix below.`;
    }
    return;
  }

  const atlasIndex = buildAtlasIndex(library, map);
  const pillarLabels = Object.fromEntries((map.pillars || []).map((p) => [p.id, p.title]));
  const pillarFacetList = [...new Set([...(map.pillars || []).map((p) => p.id), ...atlasIndex.facets.pillars])];
  const standingFacetList = [...new Set(['validated', 'observed', 'disputed', 'gap', ...atlasIndex.facets.standings])];

  hydrateSelect(pillarSelect, pillarFacetList, pillarLabels, 'All pillars');
  hydrateSelect(planeSelect, atlasIndex.facets.planes, PLANE_LABELS, 'All planes');
  hydrateSelect(cloudSelect, atlasIndex.facets.clouds, CLOUD_LABELS, 'All clouds');
  hydrateSelect(standingSelect, standingFacetList, STANDING_LABELS, 'All standings');
  hydrateSelect(trackSelect, atlasIndex.facets.tracks, TRACK_LABELS, 'All tracks');

  const state = {
    query: queryInput?.value || '',
    type: typeSelect?.value || 'all',
    pillar: pillarSelect?.value || 'all',
    plane: planeSelect?.value || 'all',
    cloud: cloudSelect?.value || 'all',
    standing: standingSelect?.value || 'all',
    track: trackSelect?.value || 'all',
  };
  let showAll = false;

  const syncTypeControls = () => {
    for (const btn of typeBtns) {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-facet-type') === state.type));
    }
    if (typeSelect) typeSelect.value = state.type;
  };

  const isFiltered = () => Boolean(
    state.query.trim()
    || state.type !== 'all'
    || state.pillar !== 'all'
    || state.plane !== 'all'
    || state.cloud !== 'all'
    || state.standing !== 'all'
    || state.track !== 'all',
  );

  const apply = () => {
    const active = isFiltered();
    if (!active) {
      for (const row of dimRows) row.hidden = false;
      for (const row of epRows) row.hidden = false;
      if (summaryEl) {
        const c = atlasIndex.counts;
        summaryEl.textContent = `Indexed ${c.total.toLocaleString()} records (${c.dimension} dimensions, ${c.claim.toLocaleString()} claims, ${c.observation} observations, ${c.gap} gaps, ${c.endpoint} endpoints, ${c.check} checks). Enter a keyword or select a facet to filter.`;
      }
      if (resultsEl) {
        resultsEl.hidden = true;
        resultsEl.replaceChildren();
      }
      return;
    }

    const res = filterAtlas(atlasIndex, state);
    for (const row of dimRows) {
      row.hidden = !res.matchedDimIds.has(row.getAttribute('data-id'));
    }
    for (const row of epRows) {
      row.hidden = !res.matchedEndpointIds.has(row.getAttribute('data-id'));
    }

    if (summaryEl) {
      const parts = Object.entries(res.countsByType)
        .filter(([, n]) => n > 0)
        .map(([k, n]) => `${n} ${k}${n === 1 ? '' : 's'}`);
      summaryEl.textContent = res.total
        ? `${res.total.toLocaleString()} match${res.total === 1 ? '' : 'es'}${parts.length ? ` (${parts.join(', ')})` : ''}.`
        : '0 matches for the active search and facet filters.';
    }

    if (resultsEl) {
      resultsEl.hidden = false;
      if (!res.total) {
        resultsEl.replaceChildren(el('p', { class: 'atlas-empty', text: 'No records match the current search and facet filters.' }));
        return;
      }
      const limit = showAll ? res.matches.length : Math.min(PAGE_LIMIT, res.matches.length);
      const frag = document.createDocumentFragment();
      for (let i = 0; i < limit; i += 1) {
        frag.append(renderCard(res.matches[i]));
      }
      if (!showAll && res.matches.length > PAGE_LIMIT) {
        const moreBtn = el('button', {
          type: 'button',
          class: 'cta ghost atlas-show-all',
          text: `Show all ${res.matches.length.toLocaleString()} results`,
        });
        moreBtn.addEventListener('click', () => {
          showAll = true;
          apply();
        });
        frag.append(moreBtn);
      }
      resultsEl.replaceChildren(frag);
    }
  };

  queryInput?.addEventListener('input', () => {
    state.query = queryInput.value;
    showAll = false;
    apply();
  });

  for (const btn of typeBtns) {
    btn.addEventListener('click', () => {
      state.type = btn.getAttribute('data-facet-type') || 'all';
      showAll = false;
      syncTypeControls();
      apply();
    });
  }

  typeSelect?.addEventListener('change', () => {
    state.type = typeSelect.value || 'all';
    showAll = false;
    syncTypeControls();
    apply();
  });

  for (const [sel, key] of [
    [pillarSelect, 'pillar'],
    [planeSelect, 'plane'],
    [cloudSelect, 'cloud'],
    [standingSelect, 'standing'],
    [trackSelect, 'track'],
  ]) {
    sel?.addEventListener('change', () => {
      state[key] = sel.value || 'all';
      showAll = false;
      apply();
    });
  }

  resetBtn?.addEventListener('click', () => {
    state.query = '';
    state.type = 'all';
    state.pillar = 'all';
    state.plane = 'all';
    state.cloud = 'all';
    state.standing = 'all';
    state.track = 'all';
    showAll = false;
    if (queryInput) queryInput.value = '';
    if (pillarSelect) pillarSelect.value = 'all';
    if (planeSelect) planeSelect.value = 'all';
    if (cloudSelect) cloudSelect.value = 'all';
    if (standingSelect) standingSelect.value = 'all';
    if (trackSelect) trackSelect.value = 'all';
    syncTypeControls();
    apply();
  });

  for (const btn of routeBtns) {
    btn.addEventListener('click', () => {
      const q = btn.getAttribute('data-route-query') || '';
      state.query = q;
      state.type = 'all';
      showAll = false;
      if (queryInput) queryInput.value = q;
      syncTypeControls();
      apply();
      root.scrollIntoView({ behavior: 'smooth', block: 'start' });
      queryInput?.focus({ preventScroll: true });
    });
  }

  syncTypeControls();
  apply();
}

init();
