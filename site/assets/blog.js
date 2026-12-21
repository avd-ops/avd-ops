/* Client-side view, topic, and repository filtering on site/blog/index.html. */
(() => {
  const root = document.querySelector('[data-blog-filters]');
  const cards = [...document.querySelectorAll('[data-blog-card]')];
  if (!root || !cards.length) return;

  const state = { kind: 'all', category: 'all', repo: 'all' };
  const status = root.querySelector('[data-filter-summary]');
  const statusBox = root.querySelector('.rm-filter-status');
  const resetBtn = root.querySelector('[data-filter-reset]');
  const repoSelect = root.querySelector('select[data-filter-repo]');
  const emptyMsg = document.querySelector('[data-blog-empty]');

  const syncButtons = (attr, value) => {
    for (const btn of root.querySelectorAll(`button[${attr}]`)) {
      btn.setAttribute('aria-pressed', String(btn.getAttribute(attr) === value));
    }
  };

  const apply = () => {
    let shown = 0;
    for (const card of cards) {
      const kind = card.dataset.kind || '';
      const category = card.dataset.category || '';
      const repos = (card.dataset.repos || '').split(',').filter(Boolean);
      const matchKind = state.kind === 'all' || kind === state.kind;
      const matchCat = state.category === 'all' || category === state.category;
      const matchRepo = state.repo === 'all' || repos.includes(state.repo);
      const visible = matchKind && matchCat && matchRepo;
      card.hidden = !visible;
      if (visible) shown += 1;
    }
    const filtered = state.kind !== 'all' || state.category !== 'all' || state.repo !== 'all';
    if (statusBox) statusBox.hidden = !filtered;
    if (status) status.textContent = `Showing ${shown} of ${cards.length} post${cards.length === 1 ? '' : 's'}`;
    if (emptyMsg) emptyMsg.hidden = shown > 0;
  };

  root.addEventListener('click', (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    if (btn.hasAttribute('data-filter-kind')) {
      state.kind = btn.getAttribute('data-filter-kind');
      syncButtons('data-filter-kind', state.kind);
      apply();
    } else if (btn.hasAttribute('data-filter-category')) {
      state.category = btn.getAttribute('data-filter-category');
      syncButtons('data-filter-category', state.category);
      apply();
    } else if (btn === resetBtn) {
      state.kind = 'all';
      state.category = 'all';
      state.repo = 'all';
      syncButtons('data-filter-kind', 'all');
      syncButtons('data-filter-category', 'all');
      if (repoSelect) repoSelect.value = 'all';
      apply();
    }
  });

  if (repoSelect) {
    repoSelect.addEventListener('change', () => {
      state.repo = repoSelect.value || 'all';
      apply();
    });
  }
})();
