// Interactive docs graph on avd-ops.dev/docs/graph.html using vendored MIT force-graph v1.52.1.
// Reads graph.json (written by scripts/site/build-docs.mjs), maps live design-system CSS tokens,
// supports pan/zoom, search jump, topic filtering, and collision-free zoom/focus-gated labels.
(() => {
  const box = document.querySelector('.graph');
  if (!box || typeof window.ForceGraph !== 'function') return;

  const statusEl = document.querySelector('.graph-status');
  const searchEl = document.querySelector('.graph-search');
  const datalistEl = document.getElementById('graph-pages-list');
  const topicButtons = [...document.querySelectorAll('.gl-item[data-topic]')];
  const actionButtons = [...document.querySelectorAll('.graph-btn[data-action]')];
  const DEFAULT_STATUS = 'Scroll to zoom · Drag to pan · Hover a node to trace links · Click to open';

  const readPalette = () => {
    const cs = getComputedStyle(document.documentElement);
    const v = (name, fallback) => cs.getPropertyValue(name).trim() || fallback;
    return {
      start: v('--accent', 'teal'),
      repos: v('--brand', 'teal'),
      concepts: v('--info', 'steelblue'),
      decisions: v('--muted', 'slategray'),
      roadmap: v('--tier', 'peru'),
      accent: v('--accent', 'teal'),
      accentHover: v('--accent-hover', 'teal'),
      accentLine: v('--accent-line', 'teal'),
      fg: v('--fg', 'black'),
      raised: v('--raised', 'white'),
      surface: v('--surface', 'white'),
      lineStrong: v('--line-strong', 'gray'),
      bodyFont: v('--body', 'system-ui, sans-serif'),
    };
  };

  let palette = readPalette();
  const nodeColor = (topic) => palette[topic] || palette.accent;
  const nodeRadius = (node) => 4.2 + Math.min(node.deg || 0, 14) * 0.45;
  const shorten = (text, max) => (text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text);

  const roundRect = (ctx, x, y, w, h, r) => {
    const rad = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.lineTo(x + w - rad, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
    ctx.lineTo(x + w, y + h - rad);
    ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
    ctx.lineTo(x + rad, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
    ctx.lineTo(x, y + rad);
    ctx.quadraticCurveTo(x, y, x + rad, y);
    ctx.closePath();
  };

  fetch(box.dataset.src).then((r) => r.json()).then((raw) => {
    const allNodes = raw.nodes.map((n) => Object.assign({}, n, { deg: 0 }));
    const byId = new Map(allNodes.map((n) => [n.id, n]));
    const neighborsById = new Map(allNodes.map((n) => [n.id, new Set()]));
    const allLinks = [];

    for (const l of raw.links) {
      const s = byId.get(l.source);
      const t = byId.get(l.target);
      if (!s || !t) continue;
      s.deg++;
      t.deg++;
      neighborsById.get(s.id).add(t.id);
      neighborsById.get(t.id).add(s.id);
      allLinks.push({ source: s, target: t });
    }

    if (datalistEl) {
      for (const n of [...allNodes].sort((a, b) => a.title.localeCompare(b.title))) {
        const opt = document.createElement('option');
        opt.value = n.title;
        datalistEl.appendChild(opt);
      }
    }

    const activeTopics = new Set(topicButtons.map((b) => b.dataset.topic));
    let visibleNodes = allNodes.slice();
    let visibleNodeIds = new Set(visibleNodes.map((n) => n.id));
    let visibleLinks = allLinks.slice();
    let hoverId = null;
    let pinnedId = null;
    let initialFitDone = false;

    const getFocusId = () => hoverId || pinnedId;
    const endId = (ref) => (typeof ref === 'object' && ref ? ref.id : ref);

    const setStatus = (text, openNode = null) => {
      if (!statusEl) return;
      statusEl.textContent = text;
      if (openNode) {
        const sep = document.createTextNode(' · ');
        const a = document.createElement('a');
        a.href = openNode.url;
        a.textContent = 'Open page';
        statusEl.append(sep, a);
      }
    };

    const fg = new window.ForceGraph(box)
      .width(box.clientWidth || 920)
      .height(box.clientHeight || 600)
      .backgroundColor('transparent')
      .nodeId('id')
      .nodeLabel(() => '')
      .nodeRelSize(5)
      .autoPauseRedraw(false)
      .warmupTicks(40)
      .cooldownTicks(160)
      .linkWidth((link) => {
        const focusId = getFocusId();
        if (!focusId) return 0.9;
        return endId(link.source) === focusId || endId(link.target) === focusId ? 2 : 0.6;
      })
      .linkColor((link) => {
        const focusId = getFocusId();
        if (!focusId) return palette.lineStrong;
        return endId(link.source) === focusId || endId(link.target) === focusId ? palette.accent : palette.lineStrong;
      })
      .linkCanvasObjectMode(() => 'replace')
      .linkCanvasObject((link, ctx, globalScale) => {
        const s = link.source;
        const t = link.target;
        if (!s || !t || !Number.isFinite(s.x) || !Number.isFinite(t.x)) return;
        const focusId = getFocusId();
        const isHit = focusId && (s.id === focusId || t.id === focusId);
        ctx.save();
        ctx.globalAlpha = focusId ? (isHit ? 0.92 : 0.08) : 0.36;
        ctx.strokeStyle = isHit ? palette.accent : palette.lineStrong;
        ctx.lineWidth = (isHit ? 1.9 : 0.9) / Math.max(Math.sqrt(globalScale), 0.75);
        ctx.beginPath();
        ctx.moveTo(s.x, s.y);
        ctx.lineTo(t.x, t.y);
        ctx.stroke();
        ctx.restore();
      })
      .nodeCanvasObject((node, ctx, globalScale) => {
        if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) return;
        const focusId = getFocusId();
        const neighbors = focusId ? neighborsById.get(focusId) : null;
        const isFocus = focusId === node.id;
        const isNeighbor = Boolean(neighbors && neighbors.has(node.id));
        const r = nodeRadius(node);

        ctx.save();
        ctx.globalAlpha = focusId ? (isFocus || isNeighbor ? 1 : 0.14) : 1;

        if (node.section || isFocus) {
          ctx.beginPath();
          ctx.arc(node.x, node.y, r + 3.6, 0, Math.PI * 2);
          ctx.strokeStyle = isFocus ? palette.accentHover : palette.accentLine;
          ctx.lineWidth = (isFocus ? 2 : 1.4) / Math.max(Math.sqrt(globalScale), 0.75);
          if (node.section && !isFocus) ctx.setLineDash([3, 2]);
          ctx.stroke();
          ctx.setLineDash([]);
        }

        ctx.beginPath();
        ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
        ctx.fillStyle = isFocus ? palette.accentHover : nodeColor(node.topic);
        ctx.fill();
        ctx.lineWidth = 1.6 / Math.max(Math.sqrt(globalScale), 0.75);
        ctx.strokeStyle = palette.surface;
        ctx.stroke();
        ctx.restore();
      })
      .nodePointerAreaPaint((node, color, ctx) => {
        if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) return;
        const r = nodeRadius(node) + 4;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
        ctx.fill();
      })
      .onRenderFramePost((ctx, globalScale) => {
        const focusId = getFocusId();
        const placed = [];
        const overlaps = (rect) => placed.some(
          (p) => rect.x1 < p.x2 && rect.x2 > p.x1 && rect.y1 < p.y2 && rect.y2 > p.y1
        );

        const drawPillLabel = (node, text, priority) => {
          if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) return false;
          const fontSize = Math.max((priority ? 12.5 : 11) / globalScale, 3.4);
          const padX = 5 / globalScale;
          const padY = 2.5 / globalScale;
          const r = nodeRadius(node);
          ctx.font = `${priority ? 700 : 600} ${fontSize}px ${palette.bodyFont}`;
          const tw = ctx.measureText(text).width;
          const w = tw + padX * 2;
          const h = fontSize + padY * 2;
          const offset = r + (priority ? 7 : 5) / globalScale;
          const cx = node.x;
          const candidates = [
            { x1: cx - w / 2, y1: node.y - offset - h, x2: cx + w / 2, y2: node.y - offset },
            { x1: cx - w / 2, y1: node.y + offset, x2: cx + w / 2, y2: node.y + offset + h },
          ];
          const chosen = priority
            ? candidates[0]
            : candidates.find((c) => !overlaps(c));
          if (!chosen) return false;

          const padGap = 2 / globalScale;
          placed.push({
            x1: chosen.x1 - padGap,
            y1: chosen.y1 - padGap,
            x2: chosen.x2 + padGap,
            y2: chosen.y2 + padGap,
          });

          ctx.save();
          roundRect(ctx, chosen.x1, chosen.y1, w, h, 4 / globalScale);
          ctx.fillStyle = palette.raised;
          ctx.globalAlpha = priority ? 0.96 : 0.9;
          ctx.fill();
          ctx.strokeStyle = priority ? palette.accent : palette.lineStrong;
          ctx.lineWidth = (priority ? 1.4 : 0.8) / globalScale;
          ctx.stroke();

          ctx.globalAlpha = 1;
          ctx.fillStyle = palette.fg;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(text, (chosen.x1 + chosen.x2) / 2, (chosen.y1 + chosen.y2) / 2);
          ctx.restore();
          return true;
        };

        if (focusId) {
          const focusNode = byId.get(focusId);
          if (focusNode && visibleNodeIds.has(focusNode.id)) {
            drawPillLabel(focusNode, shorten(focusNode.title, 42), true);
            const nIds = neighborsById.get(focusId) || new Set();
            const neighbors = [...nIds]
              .filter((id) => visibleNodeIds.has(id))
              .map((id) => byId.get(id))
              .filter(Boolean)
              .sort((a, b) => (b.deg || 0) - (a.deg || 0))
              .slice(0, 12);
            for (const n of neighbors) drawPillLabel(n, shorten(n.title, 28), false);
          }
          return;
        }

        const candidates = globalScale < 1.35
          ? visibleNodes.filter((n) => n.section).sort((a, b) => (b.deg || 0) - (a.deg || 0))
          : [...visibleNodes].sort((a, b) => Number(Boolean(b.section)) - Number(Boolean(a.section)) || (b.deg || 0) - (a.deg || 0));

        const maxLen = globalScale < 1.35 ? 24 : 28;
        const limit = globalScale < 1.35 ? 10 : 32;
        let drawn = 0;
        for (const n of candidates) {
          if (drawn >= limit) break;
          if (drawPillLabel(n, shorten(n.title, maxLen), Boolean(n.section))) drawn++;
        }
      })
      .onNodeHover((node) => {
        hoverId = node ? node.id : null;
        box.classList.toggle('is-pointer', Boolean(node));
        if (node) {
          setStatus(`${node.title} · ${node.deg} links`, node);
        } else if (pinnedId) {
          const p = byId.get(pinnedId);
          setStatus(p ? `${p.title} · ${p.deg} links` : DEFAULT_STATUS, p || null);
        } else {
          setStatus(DEFAULT_STATUS);
        }
      })
      .onNodeClick((node) => {
        if (node && node.url) window.location.href = node.url;
      })
      .onEngineStop(() => {
        if (!initialFitDone) {
          initialFitDone = true;
          fg.zoomToFit(350, 56);
        }
      })
      .graphData({ nodes: visibleNodes, links: visibleLinks });

    const charge = fg.d3Force('charge');
    if (charge && typeof charge.strength === 'function') charge.strength(-180);
    const linkForce = fg.d3Force('link');
    if (linkForce && typeof linkForce.distance === 'function') linkForce.distance(62);

    const applyTopicFilter = () => {
      visibleNodes = allNodes.filter((n) => activeTopics.has(n.topic));
      visibleNodeIds = new Set(visibleNodes.map((n) => n.id));
      visibleLinks = allLinks.filter((l) => visibleNodeIds.has(endId(l.source)) && visibleNodeIds.has(endId(l.target)));
      if (pinnedId && !visibleNodeIds.has(pinnedId)) pinnedId = null;
      if (hoverId && !visibleNodeIds.has(hoverId)) hoverId = null;
      fg.graphData({ nodes: visibleNodes, links: visibleLinks });
      setStatus(`Showing ${visibleNodes.length} of ${allNodes.length} pages · ${visibleLinks.length} links`);
      window.setTimeout(() => fg.zoomToFit(320, 56), 120);
    };

    for (const btn of topicButtons) {
      btn.addEventListener('click', () => {
        const topic = btn.dataset.topic;
        const nextOn = !activeTopics.has(topic);
        if (nextOn) {
          activeTopics.add(topic);
        } else if (activeTopics.size > 1) {
          activeTopics.delete(topic);
        } else {
          return;
        }
        btn.classList.toggle('is-on', nextOn);
        btn.setAttribute('aria-pressed', String(nextOn));
        applyTopicFilter();
      });
    }

    const focusSearchMatch = (query) => {
      const q = query.trim().toLowerCase();
      if (!q) {
        pinnedId = null;
        setStatus(DEFAULT_STATUS);
        return;
      }
      const pool = visibleNodes;
      const exact = pool.find((n) => n.title.toLowerCase() === q || n.id.toLowerCase() === q);
      const match = exact || pool.find((n) => n.title.toLowerCase().includes(q) || n.id.toLowerCase().includes(q));
      if (!match) {
        pinnedId = null;
        setStatus(`No visible page matches "${query.trim()}"`);
        return;
      }
      pinnedId = match.id;
      setStatus(`${match.title} · ${match.deg} links`, match);
      const nIds = neighborsById.get(match.id) || new Set();
      const visibleNeighborCount = [...nIds].filter((id) => visibleNodeIds.has(id)).length;
      if (visibleNeighborCount > 0) {
        fg.zoomToFit(400, 88, (n) => n.id === match.id || nIds.has(n.id));
      } else if (Number.isFinite(match.x) && Number.isFinite(match.y)) {
        fg.centerAt(match.x, match.y, 400);
        fg.zoom(2.2, 400);
      }
    };

    if (searchEl) {
      searchEl.addEventListener('input', () => focusSearchMatch(searchEl.value));
      searchEl.addEventListener('change', () => focusSearchMatch(searchEl.value));
    }

    for (const btn of actionButtons) {
      btn.addEventListener('click', () => {
        const action = btn.dataset.action;
        if (action === 'zoom-in') {
          fg.zoom(Math.min(fg.zoom() * 1.4, 8), 250);
        } else if (action === 'zoom-out') {
          fg.zoom(Math.max(fg.zoom() / 1.4, 0.2), 250);
        } else if (action === 'fit') {
          fg.zoomToFit(350, 56);
        } else if (action === 'reset') {
          pinnedId = null;
          hoverId = null;
          if (searchEl) searchEl.value = '';
          activeTopics.clear();
          for (const tb of topicButtons) {
            activeTopics.add(tb.dataset.topic);
            tb.classList.add('is-on');
            tb.setAttribute('aria-pressed', 'true');
          }
          visibleNodes = allNodes.slice();
          visibleNodeIds = new Set(visibleNodes.map((n) => n.id));
          visibleLinks = allLinks.slice();
          fg.graphData({ nodes: visibleNodes, links: visibleLinks });
          setStatus(DEFAULT_STATUS);
          window.setTimeout(() => fg.zoomToFit(350, 56), 80);
        }
      });
    }

    const syncTheme = () => {
      palette = readPalette();
    };
    const observer = new MutationObserver(syncTheme);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (mq && typeof mq.addEventListener === 'function') mq.addEventListener('change', syncTheme);

    if (typeof window.ResizeObserver === 'function') {
      const ro = new ResizeObserver(() => {
        if (box.clientWidth > 0 && box.clientHeight > 0) {
          fg.width(box.clientWidth).height(box.clientHeight);
        }
      });
      ro.observe(box);
    }
  });
})();
