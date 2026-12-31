// Zero-dependency parser for avd-assess's routing.yaml (schema: avd-brain-routing/v1).
// Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.

function stripComment(line) {
  let quote = null;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quote) {
      if (ch === '\\' && quote === '"') { i++; continue; }
      if (ch === quote) quote = null;
    } else if (ch === '\'' || ch === '"') {
      quote = ch;
    } else if (ch === '#' && (i === 0 || /\s/.test(line[i - 1]))) {
      return line.slice(0, i);
    }
  }
  return line;
}

function unquote(s) {
  const t = s.trim();
  if (t.length >= 2 && t.startsWith('"') && t.endsWith('"')) {
    return t.slice(1, -1).replace(/\\(["\\nrt])/g, (_, c) => ({ '"': '"', '\\': '\\', n: '\n', r: '\r', t: '\t' }[c] || c));
  }
  if (t.length >= 2 && t.startsWith('\'') && t.endsWith('\'')) {
    return t.slice(1, -1).replace(/''/g, '\'');
  }
  return t;
}

function parseInlineArray(raw) {
  const inner = raw.slice(1, -1).trim();
  if (!inner) return [];
  const items = [];
  let cur = '';
  let quote = null;
  for (let i = 0; i < inner.length; i++) {
    const ch = inner[i];
    if (quote) {
      if (ch === '\\' && quote === '"') { cur += ch + (inner[++i] || ''); continue; }
      if (ch === quote) quote = null;
      cur += ch;
    } else if (ch === '\'' || ch === '"') {
      quote = ch;
      cur += ch;
    } else if (ch === ',') {
      const v = unquote(cur);
      if (v) items.push(v);
      cur = '';
    } else {
      cur += ch;
    }
  }
  const last = unquote(cur);
  if (last) items.push(last);
  return items;
}

export function parseRoutingYaml(text) {
  const clean = String(text).replace(/^\uFEFF/, '');
  const doc = { routes: [] };
  let inRoutes = false;
  let currentRoute = null;
  let currentListKey = null;

  for (const rawLine of clean.split(/\r?\n/)) {
    const noComment = stripComment(rawLine).replace(/\s+$/, '');
    if (!noComment.trim()) continue;
    const indent = noComment.length - noComment.trimStart().length;
    const trimmed = noComment.trim();

    if (indent === 0) {
      currentListKey = null;
      if (trimmed === 'routes:') {
        inRoutes = true;
        continue;
      }
      inRoutes = false;
      const idx = trimmed.indexOf(':');
      if (idx === -1) throw new Error(`routing.yaml: invalid top-level line: ${trimmed}`);
      const key = trimmed.slice(0, idx).trim();
      const val = trimmed.slice(idx + 1).trim();
      doc[key] = unquote(val);
      continue;
    }

    if (!inRoutes) continue;

    if (trimmed.startsWith('- ')) {
      const rest = trimmed.slice(2).trim();
      if (indent <= 2 || !currentRoute || (rest.includes(':') && !currentListKey)) {
        const idx = rest.indexOf(':');
        if (idx === -1) throw new Error(`routing.yaml: invalid route entry: ${trimmed}`);
        const key = rest.slice(0, idx).trim();
        const val = rest.slice(idx + 1).trim();
        currentRoute = {};
        doc.routes.push(currentRoute);
        currentListKey = null;
        if (val.startsWith('[') && val.endsWith(']')) currentRoute[key] = parseInlineArray(val);
        else if (val === '') { currentRoute[key] = []; currentListKey = key; }
        else currentRoute[key] = unquote(val);
      } else {
        if (!Array.isArray(currentRoute[currentListKey])) currentRoute[currentListKey] = [];
        currentRoute[currentListKey].push(unquote(rest));
      }
      continue;
    }

    const idx = trimmed.indexOf(':');
    if (idx === -1 || !currentRoute) throw new Error(`routing.yaml: invalid route property: ${trimmed}`);
    const key = trimmed.slice(0, idx).trim();
    const val = trimmed.slice(idx + 1).trim();
    if (val === '') {
      currentRoute[key] = [];
      currentListKey = key;
    } else if (val.startsWith('[') && val.endsWith(']')) {
      currentRoute[key] = parseInlineArray(val);
      currentListKey = null;
    } else {
      currentRoute[key] = unquote(val);
      currentListKey = null;
    }
  }

  if (doc.schema !== 'avd-brain-routing/v1') {
    throw new Error(`routing.yaml: unexpected schema ${JSON.stringify(doc.schema)}; expected "avd-brain-routing/v1"`);
  }
  if (!Array.isArray(doc.routes) || doc.routes.length === 0) {
    throw new Error('routing.yaml: routes must be a non-empty array');
  }
  for (const r of doc.routes) {
    if (!r.id || !r.intent) throw new Error(`routing.yaml: route missing id or intent: ${JSON.stringify(r)}`);
  }
  return doc;
}
