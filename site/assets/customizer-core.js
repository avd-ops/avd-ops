/* avd-ops Adopter Theme Customizer core (v4.0.0): pure presets, WCAG 2.1 contrast math, token derivation,
   SVG sanitization, and adopter-theme.css generation. No DOM, no network, no storage, so tests/customizer.test.mjs
   runs offline.
   Community research project, not for production, as is; not affiliated with the author's employer or Microsoft. */

export const CUSTOMIZER_VERSION = '4.0.0';

export const LIGHT_BG = '#f5f7f7';
export const LIGHT_SURFACE = '#ffffff';
export const DARK_BG = '#0a0f11';
export const DARK_SURFACE = '#10171a';

export const PALETTE_PRESETS = [
  {
    id: 'teal',
    name: 'avd-ops Teal (Default)',
    light: {
      accent: '#0b7a6e',
      accentHover: '#075f56',
      onAccent: '#ffffff',
      accentSoft: '#e1f2ef',
      accentLine: '#a9dbd3',
      focus: '#0b7a6e',
      brand: '#1ca998',
      shell: '#ffffff',
      shellFg: '#0f1c1e',
      shellMuted: '#4e5e62',
      shellLine: '#dae1e2',
      shellHover: '#edf1f1',
      shellTag: '#0b7a6e',
    },
    dark: {
      accent: '#3cc8b4',
      accentHover: '#7fe0d2',
      onAccent: '#06110f',
      accentSoft: '#0f2e2b',
      accentLine: '#1f5a52',
      focus: '#7fe0d2',
      brand: '#1ca998',
      shell: '#070a0c',
      shellFg: '#e8f1f0',
      shellMuted: '#93a6ad',
      shellLine: '#1a2328',
      shellHover: '#12191d',
      shellTag: '#1ca998',
    },
  },
  {
    id: 'cobalt',
    name: 'Azure Cobalt',
    light: {
      accent: '#1d4ed8',
      brand: '#2563eb',
      shell: '#ffffff',
      shellFg: '#0f1c1e',
      shellMuted: '#4e5e62',
      shellLine: '#dae1e2',
      shellHover: '#edf1f1',
      shellTag: '#1d4ed8',
    },
    dark: {
      accent: '#60a5fa',
      brand: '#3b82f6',
      shell: '#070b14',
      shellTag: '#60a5fa',
    },
  },
  {
    id: 'slate',
    name: 'Slate Monochrome',
    light: {
      accent: '#334155',
      brand: '#475569',
      shell: '#ffffff',
      shellFg: '#0f1c1e',
      shellMuted: '#4e5e62',
      shellLine: '#dae1e2',
      shellHover: '#edf1f1',
      shellTag: '#334155',
    },
    dark: {
      accent: '#cbd5e1',
      brand: '#94a3b8',
      shell: '#090d16',
      shellTag: '#cbd5e1',
    },
  },
  {
    id: 'forest',
    name: 'Forest',
    light: {
      accent: '#166534',
      brand: '#16a34a',
      shell: '#ffffff',
      shellFg: '#0f1c1e',
      shellMuted: '#4e5e62',
      shellLine: '#dae1e2',
      shellHover: '#edf1f1',
      shellTag: '#166534',
    },
    dark: {
      accent: '#4ade80',
      brand: '#22c55e',
      shell: '#060c08',
      shellTag: '#4ade80',
    },
  },
  {
    id: 'amber',
    name: 'Amber',
    light: {
      accent: '#9a5b12',
      brand: '#d97706',
      shell: '#ffffff',
      shellFg: '#0f1c1e',
      shellMuted: '#4e5e62',
      shellLine: '#dae1e2',
      shellHover: '#edf1f1',
      shellTag: '#9a5b12',
    },
    dark: {
      accent: '#f59e0b',
      brand: '#f59e0b',
      shell: '#0b0905',
      shellTag: '#f59e0b',
    },
  },
];

export const FONT_PRESETS = [
  {
    id: 'grotesk-inter',
    name: 'Grotesk + Inter (Default)',
    display: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
    body: '"Inter","Segoe UI",system-ui,-apple-system,sans-serif',
    mono: '"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    wordmark: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
  },
  {
    id: 'grotesk-plex',
    name: 'Grotesk + IBM Plex Mono',
    display: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
    body: '"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    mono: '"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    wordmark: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
  },
  {
    id: 'system-sans',
    name: 'System Sans + System Mono',
    display: 'system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif',
    body: 'system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif',
    mono: 'ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    wordmark: 'system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif',
  },
  {
    id: 'editorial-serif',
    name: 'Editorial Serif + Mono',
    display: '"Source Serif 4",Georgia,"Times New Roman",serif',
    body: '"Source Serif 4",Georgia,"Times New Roman",serif',
    mono: '"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    wordmark: '"Source Serif 4",Georgia,"Times New Roman",serif',
  },
  {
    id: 'grotesk-sans',
    name: 'Grotesk + System Sans',
    display: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
    body: 'system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif',
    mono: '"IBM Plex Mono",ui-monospace,"Cascadia Mono",SFMono-Regular,Menlo,Consolas,monospace',
    wordmark: '"Schibsted Grotesk","Segoe UI",system-ui,sans-serif',
  },
];

export function normalizeHex(hex) {
  if (typeof hex !== 'string') return null;
  const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return null;
  const raw = m[1].length === 3 ? m[1].replace(/./g, '$&$&') : m[1];
  return `#${raw.toLowerCase()}`;
}

export function hexToRgb(hex) {
  const norm = normalizeHex(hex);
  if (!norm) return null;
  return [
    parseInt(norm.slice(1, 3), 16),
    parseInt(norm.slice(3, 5), 16),
    parseInt(norm.slice(5, 7), 16),
  ];
}

export function rgbToHex(r, g, b) {
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
  return `#${[clamp(r), clamp(g), clamp(b)].map((n) => n.toString(16).padStart(2, '0')).join('')}`;
}

export function mixHex(hexA, hexB, weightA) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  if (!a || !b) return null;
  const w = Math.max(0, Math.min(1, weightA));
  return rgbToHex(
    a[0] * w + b[0] * (1 - w),
    a[1] * w + b[1] * (1 - w),
    a[2] * w + b[2] * (1 - w),
  );
}

export function relativeLuminance(hex) {
  const rgb = hexToRgb(hex);
  if (!rgb) return null;
  const lin = rgb.map((c) => {
    const v = c / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}

export function contrastRatio(fgHex, bgHex) {
  const l1 = relativeLuminance(fgHex);
  const l2 = relativeLuminance(bgHex);
  if (l1 === null || l2 === null) return null;
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

export function pickOnColor(bgHex, lightCandidate = '#ffffff', darkCandidate = '#06110f') {
  const rLight = contrastRatio(lightCandidate, bgHex) ?? 0;
  const rDark = contrastRatio(darkCandidate, bgHex) ?? 0;
  return rLight >= rDark ? lightCandidate : darkCandidate;
}

export function deriveAccentTokens(accentHex, isDark, overrides = {}) {
  const accent = normalizeHex(accentHex) || (isDark ? '#3cc8b4' : '#0b7a6e');
  const accentHover = normalizeHex(overrides.accentHover)
    || (isDark ? mixHex(accent, '#ffffff', 0.65) : mixHex(accent, '#000000', 0.78));
  const onAccent = normalizeHex(overrides.onAccent) || pickOnColor(accent, '#ffffff', '#06110f');
  const accentSoft = normalizeHex(overrides.accentSoft)
    || (isDark ? mixHex(accent, DARK_BG, 0.18) : mixHex(accent, '#ffffff', 0.12));
  const accentLine = normalizeHex(overrides.accentLine)
    || (isDark ? mixHex(accent, DARK_BG, 0.38) : mixHex(accent, '#ffffff', 0.35));
  const focus = normalizeHex(overrides.focus) || (isDark ? accentHover : accent);
  return { accent, accentHover, onAccent, accentSoft, accentLine, focus };
}

export function deriveShellTokens(shellHex, isDark, overrides = {}) {
  const baseShell = normalizeHex(shellHex) || (isDark ? '#070a0c' : '#0d1015');
  const shell = normalizeHex(overrides.shell)
    || (isDark ? mixHex(baseShell, '#000000', 0.65) : baseShell);
  const shellFg = normalizeHex(overrides.shellFg) || pickOnColor(shell, '#e8f1f0', '#0f1c1e');
  const shellMuted = normalizeHex(overrides.shellMuted) || mixHex(shellFg, shell, 0.68);
  const shellLine = normalizeHex(overrides.shellLine) || mixHex(shellFg, shell, 0.14);
  const shellHover = normalizeHex(overrides.shellHover) || mixHex(shellFg, shell, 0.08);
  const shellTag = normalizeHex(overrides.shellTag) || null;
  return { shell, shellFg, shellMuted, shellLine, shellHover, shellTag };
}

export function resolveThemeTokens(config = {}) {
  const preset = PALETTE_PRESETS.find((p) => p.id === config.presetId) || PALETTE_PRESETS[0];
  const font = FONT_PRESETS.find((f) => f.id === config.fontId) || FONT_PRESETS[0];

  const lightAccentInput = normalizeHex(config.lightAccent) || preset.light.accent;
  const darkAccentInput = normalizeHex(config.darkAccent)
    || (config.lightAccent ? mixHex(lightAccentInput, '#ffffff', 0.55) : preset.dark.accent);
  const brandInput = normalizeHex(config.brand) || preset.light.brand;
  const lightShellInput = normalizeHex(config.shell) || preset.light.shell;
  const darkShellInput = normalizeHex(config.darkShell)
    || (config.shell ? mixHex(lightShellInput, '#000000', 0.65) : preset.dark.shell);

  const usePresetExact = !config.lightAccent && !config.darkAccent && !config.brand && !config.shell && !config.darkShell;
  const lightAccent = deriveAccentTokens(lightAccentInput, false, usePresetExact ? preset.light : {});
  const darkAccent = deriveAccentTokens(darkAccentInput, true, usePresetExact ? preset.dark : {});
  const lightShell = deriveShellTokens(lightShellInput, false, usePresetExact ? preset.light : {});
  const darkShell = deriveShellTokens(darkShellInput, true, usePresetExact ? preset.dark : {});

  return {
    preset,
    font,
    light: {
      '--accent': lightAccent.accent,
      '--accent-hover': lightAccent.accentHover,
      '--on-accent': lightAccent.onAccent,
      '--accent-soft': lightAccent.accentSoft,
      '--accent-line': lightAccent.accentLine,
      '--focus': lightAccent.focus,
      '--brand': brandInput,
      '--shell': lightShell.shell,
      '--shell-fg': lightShell.shellFg,
      '--shell-muted': lightShell.shellMuted,
      '--shell-line': lightShell.shellLine,
      '--shell-hover': lightShell.shellHover,
      '--shell-tag': lightShell.shellTag || lightAccent.accent,
    },
    dark: {
      '--accent': darkAccent.accent,
      '--accent-hover': darkAccent.accentHover,
      '--on-accent': darkAccent.onAccent,
      '--accent-soft': darkAccent.accentSoft,
      '--accent-line': darkAccent.accentLine,
      '--focus': darkAccent.focus,
      '--brand': normalizeHex(config.darkBrand) || (usePresetExact ? preset.dark.brand : brandInput),
      '--shell': darkShell.shell,
      '--shell-fg': darkShell.shellFg,
      '--shell-muted': darkShell.shellMuted,
      '--shell-line': darkShell.shellLine,
      '--shell-hover': darkShell.shellHover,
      '--shell-tag': darkShell.shellTag || darkAccent.accent,
    },
    fonts: {
      '--display': font.display,
      '--body': font.body,
      '--mono': font.mono,
      '--wordmark': font.wordmark,
    },
  };
}

export function wcagLevel(ratio) {
  if (ratio === null) return 'invalid';
  if (ratio >= 7) return 'AAA';
  if (ratio >= 4.5) return 'AA';
  if (ratio >= 3) return 'AA Large';
  return 'Fails';
}

export function evaluatePaletteContrast(resolved) {
  const pairs = [
    { id: 'light-accent-bg', label: 'Light --accent on --bg', fg: resolved.light['--accent'], bg: LIGHT_BG, min: 4.5 },
    { id: 'light-accent-surface', label: 'Light --accent on --surface', fg: resolved.light['--accent'], bg: LIGHT_SURFACE, min: 4.5 },
    { id: 'light-on-accent', label: 'Light --on-accent on --accent', fg: resolved.light['--on-accent'], bg: resolved.light['--accent'], min: 4.5 },
    { id: 'light-shell', label: 'Light --shell-fg on --shell', fg: resolved.light['--shell-fg'], bg: resolved.light['--shell'], min: 4.5 },
    { id: 'dark-accent-bg', label: 'Dark --accent on --bg', fg: resolved.dark['--accent'], bg: DARK_BG, min: 4.5 },
    { id: 'dark-accent-surface', label: 'Dark --accent on --surface', fg: resolved.dark['--accent'], bg: DARK_SURFACE, min: 4.5 },
    { id: 'dark-on-accent', label: 'Dark --on-accent on --accent', fg: resolved.dark['--on-accent'], bg: resolved.dark['--accent'], min: 4.5 },
    { id: 'dark-shell', label: 'Dark --shell-fg on --shell', fg: resolved.dark['--shell-fg'], bg: resolved.dark['--shell'], min: 4.5 },
  ];

  const checks = pairs.map((p) => {
    const ratio = contrastRatio(p.fg, p.bg) ?? 0;
    return {
      ...p,
      ratio,
      level: wcagLevel(ratio),
      passAA: ratio >= p.min,
      passLarge: ratio >= 3,
    };
  });

  const warnings = checks
    .filter((c) => !c.passAA)
    .map((c) => `${c.label}: ${c.ratio.toFixed(1)}:1 (${c.passLarge ? 'large text/UI only, below 4.5:1 AA' : 'fails WCAG 3:1'})`);

  return {
    ok: warnings.length === 0,
    warnings,
    checks,
  };
}

const SVG_MAX_BYTES = 128 * 1024;
const SVG_ALLOWED_ELEMENTS = new Set([
  'svg', 'g', 'path', 'circle', 'ellipse', 'rect', 'line', 'polyline', 'polygon',
  'title', 'desc', 'defs', 'lineargradient', 'radialgradient', 'stop', 'clippath',
]);
const SVG_ALLOWED_ATTRS = new Set([
  'xmlns', 'viewbox', 'width', 'height', 'preserveaspectratio', 'role', 'aria-hidden', 'aria-label', 'focusable',
  'id', 'class', 'd', 'x', 'y', 'x1', 'y1', 'x2', 'y2', 'cx', 'cy', 'r', 'rx', 'ry', 'points', 'transform',
  'fill', 'fill-opacity', 'fill-rule', 'clip-rule', 'stroke', 'stroke-width', 'stroke-opacity',
  'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'stroke-dashoffset', 'stroke-miterlimit',
  'opacity', 'stop-color', 'stop-opacity', 'offset', 'gradientunits', 'gradienttransform', 'spreadmethod',
  'fx', 'fy',
]);
const SVG_DANGEROUS_TAG_RE = /<(?:script|foreignObject|use|style|animate|animateTransform|animateMotion|set|iframe|object|embed|image|feImage|link|meta)\b/i;
const SVG_DANGEROUS_VAL_RE = /javascript:|vbscript:|data:|https?:|\/\/|expression\s*\(|@import|<|>|&#/i;

function isSafeSvgAttrValue(name, value) {
  if (name === 'xmlns') return value === 'http://www.w3.org/2000/svg';
  if (SVG_DANGEROUS_VAL_RE.test(value)) return false;
  // Permit only local fragment references in url(...) (e.g. fill="url(#grad1)").
  for (const m of value.matchAll(/url\s*\(([^)]*)\)/gi)) {
    if (!/^#[\w-]+$/.test(m[1].trim())) return false;
  }
  return true;
}

export function sanitizeSvg(svgText) {
  if (typeof svgText !== 'string') return '';
  const trimmed = svgText.trim();
  if (!trimmed || trimmed.length > SVG_MAX_BYTES) return '';
  if (!/^<svg[\s>]/i.test(trimmed) || !/<\/svg\s*>$/i.test(trimmed)) return '';

  // Reject XML declarations, DOCTYPE/ENTITY, processing instructions, and known dangerous elements upfront.
  if (/<!(?:doctype|entity)\b|<\?|&#/i.test(trimmed)) return '';
  if (SVG_DANGEROUS_TAG_RE.test(trimmed)) return '';

  // Strip HTML comments iteratively before allowlist tokenization so comments cannot hide payloads.
  let stripped = trimmed;
  while (true) {
    const start = stripped.indexOf('<!--');
    if (start === -1) break;
    const end = stripped.indexOf('-->', start + 4);
    if (end === -1) return '';
    stripped = stripped.slice(0, start) + stripped.slice(end + 3);
  }
  stripped = stripped.trim();
  if (stripped.includes('<!--') || stripped.includes('-->')) return '';
  if (!/^<svg[\s>]/i.test(stripped) || !/<\/svg\s*>$/i.test(stripped)) return '';

  const tokenRe = /<(\/?)([A-Za-z][A-Za-z0-9:-]*)([^>]*?)(\/?)>/g;
  const stack = [];
  let lastIndex = 0;
  let sawRoot = false;
  let match;

  while ((match = tokenRe.exec(stripped)) !== null) {
    const between = stripped.slice(lastIndex, match.index);
    if (/[<>]/.test(between)) return '';
    if (between.trim() && stack[stack.length - 1] !== 'title' && stack[stack.length - 1] !== 'desc') {
      return '';
    }
    lastIndex = tokenRe.lastIndex;

    const isClose = match[1] === '/';
    const tagName = match[2].toLowerCase();
    const rawAttrs = match[3] || '';
    const isSelfClose = match[4] === '/';

    if (!SVG_ALLOWED_ELEMENTS.has(tagName)) return '';

    if (isClose) {
      if (isSelfClose || rawAttrs.trim() !== '') return '';
      if (stack.pop() !== tagName) return '';
      continue;
    }

    if (!sawRoot) {
      if (tagName !== 'svg') return '';
      sawRoot = true;
    } else if (stack.length === 0) {
      // Only a single root <svg> element is permitted.
      return '';
    }

    // Parse and strictly allowlist every attribute.
    const seenAttrs = new Set();
    let attrPos = 0;
    const attrRe = /\s+([A-Za-z][A-Za-z0-9:_-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
    let attrMatch;
    while ((attrMatch = attrRe.exec(rawAttrs)) !== null) {
      if (attrMatch.index !== attrPos) return '';
      attrPos = attrRe.lastIndex;
      const attrName = attrMatch[1].toLowerCase();
      const attrVal = attrMatch[2] !== undefined ? attrMatch[2] : attrMatch[3];
      if (attrName.startsWith('on') || attrName.startsWith('xlink:') || !SVG_ALLOWED_ATTRS.has(attrName)) return '';
      if (seenAttrs.has(attrName)) return '';
      seenAttrs.add(attrName);
      if (!isSafeSvgAttrValue(attrName, attrVal)) return '';
    }
    if (rawAttrs.slice(attrPos).trim() !== '') return '';

    if (!isSelfClose) stack.push(tagName);
  }

  if (!sawRoot || stack.length !== 0 || stripped.slice(lastIndex).trim() !== '') return '';
  return stripped;
}

export function svgToDataUri(svgText) {
  const clean = sanitizeSvg(svgText);
  if (!clean) return null;
  return `data:image/svg+xml;utf8,${encodeURIComponent(clean)}`;
}

function sanitizeCssCommentText(value, fallback) {
  const cleaned = String(value ?? '')
    .replace(/[\x00-\x1f\x7f]/g, '')
    .replace(/<\/style/gi, '')
    .replace(/\*\//g, '')
    .replace(/[\\<>"'\r\n]/g, '')
    .trim()
    .slice(0, 80);
  return cleaned || fallback;
}

function sanitizeCssValue(value) {
  return String(value ?? '')
    .replace(/[\x00-\x1f\x7f]/g, '')
    .replace(/<\/style/gi, '')
    .replace(/\*\//g, '')
    .replace(/[\\<>\r\n]/g, '');
}

function formatDeclBlock(entries) {
  return Object.entries(entries)
    .map(([k, v]) => `  ${k}: ${sanitizeCssValue(v)};`)
    .join('\n');
}

export function generateAdopterCss(config = {}) {
  const resolved = resolveThemeTokens(config);
  const wordmark = sanitizeCssCommentText(config.wordmark, 'avd-ops');
  const tagline = sanitizeCssCommentText(config.tagline, 'See, then act');
  const brandNote = wordmark !== 'avd-ops' || tagline !== 'See, then act'
    ? `\n/* Brand slot HTML (header.bar .brand): replace .word (${wordmark}) and .tag (${tagline}), and point img.mark at your 44x44 mark.svg. Keep details.notice and footer.foot intact. */\n`
    : '';

  return `/* avd-ops adopter-theme.css (v${CUSTOMIZER_VERSION}) — token-only override layer.
   Load AFTER avd-ops.css (and before avd-ops-portal.css / avd-ops-shell.css).
   Keeps core stylesheets untouched and upgradable. Zero external requests.
   Community research project, not for production, as is; not affiliated with the author's employer or Microsoft. */

:root {
${formatDeclBlock(resolved.light)}
${formatDeclBlock(resolved.fonts)}
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
${formatDeclBlock(resolved.dark)}
  }
}

:root[data-theme="dark"] {
${formatDeclBlock(resolved.dark)}
}
${brandNote}`;
}

export function generateDropInSnippet() {
  return `<!-- 1. Save adopter-theme.css next to avd-ops.css in assets/ -->
<link rel="stylesheet" href="assets/avd-ops.css">
<link rel="stylesheet" href="assets/adopter-theme.css">
<link rel="stylesheet" href="assets/avd-ops-shell.css">`;
}
