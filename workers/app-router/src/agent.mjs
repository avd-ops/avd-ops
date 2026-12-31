// Agent Readiness helpers and static machine-readable responses for https://avd-ops.app/.
// Pure functions using Web Crypto so both Cloudflare Workers and Node tests execute identically.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

import { PORTAL_ROUTES, WORKBENCH_ORIGIN } from './routes.mjs';
import { DISCLAIMER, renderMarkdownNotice } from '../../../scripts/site/disclaimer.mjs';

export const APP_ORIGIN = 'https://avd-ops.app';
export const DEV_ORIGIN = 'https://avd-ops.dev';

function portalHref(route) {
  return route.origin ? `${route.origin}/` : `${APP_ORIGIN}${route.prefix}/`;
}

export const DISCOVERY_LINK_HEADER =
  '</llms.txt>; rel="describedby"; type="text/plain", </.well-known/ai-catalog.json>; rel="ai-catalog"; type="application/ai-catalog+json", </index.md>; rel="alternate"; type="text/markdown"';

export const CUSTOMIZER_LINK_HEADER =
  '</llms.txt>; rel="describedby"; type="text/plain", </.well-known/ai-catalog.json>; rel="ai-catalog"; type="application/ai-catalog+json", </customizer/index.md>; rel="alternate"; type="text/markdown"';

const AI_SEARCH_BOTS = [
  'OAI-SearchBot',
  'Claude-SearchBot',
  'PerplexityBot',
  'Amzn-SearchBot',
  'DuckAssistBot',
  'Meta-WebIndexer',
];

const AI_TRAINING_BOTS = [
  'GPTBot',
  'ClaudeBot',
  'Google-Extended',
  'Applebot-Extended',
  'CCBot',
  'Bytespider',
  'Amazonbot',
];

function parseMediaQuality(acceptHeader, targetType) {
  if (!acceptHeader) return -1;
  let best = -1;
  for (const part of acceptHeader.split(',')) {
    const tokens = part.trim().split(';').map((t) => t.trim());
    const type = (tokens[0] || '').toLowerCase();
    if (type !== targetType) continue;
    let q = 1;
    for (const param of tokens.slice(1)) {
      const m = param.match(/^q\s*=\s*([0-9]*\.?[0-9]+)$/i);
      if (m) {
        const parsed = Number(m[1]);
        if (!Number.isNaN(parsed)) q = Math.min(1, Math.max(0, parsed));
      }
    }
    if (q > best) best = q;
  }
  return best;
}

/**
 * Returns true only when Accept explicitly requests text/markdown with q > 0
 * and q >= any explicit text/html (or application/xhtml+xml) quality.
 * Never matches wildcard media ranges as Markdown.
 */
export function prefersMarkdown(request) {
  const accept = request.headers.get('accept') || '';
  const mdQ = parseMediaQuality(accept, 'text/markdown');
  if (mdQ <= 0) return false;
  const htmlQ = Math.max(
    parseMediaQuality(accept, 'text/html'),
    parseMediaQuality(accept, 'application/xhtml+xml')
  );
  return mdQ >= htmlQ;
}

export function renderRobotsTxt() {
  const signal = 'Content-Signal: ai-train=yes, search=yes, ai-input=yes';
  const lines = [
    '# Open-source MIT research project. Search, AI grounding, and training are permitted.',
    'User-agent: *',
    signal,
    'Allow: /',
    '',
    '# AI search crawlers',
    ...AI_SEARCH_BOTS.flatMap((bot) => [`User-agent: ${bot}`, signal, 'Allow: /', '']),
    '# AI training crawlers',
    ...AI_TRAINING_BOTS.flatMap((bot) => [`User-agent: ${bot}`, signal, 'Allow: /', '']),
    `Sitemap: ${APP_ORIGIN}/sitemap.xml`,
    `Agentmap: ${APP_ORIGIN}/.well-known/ai-catalog.json`,
  ];
  return `${lines.join('\n')}\n`;
}

export function renderSitemapXml() {
  const urls = [
    `${APP_ORIGIN}/`,
    ...PORTAL_ROUTES.filter((r) => !r.origin).map((r) => `${APP_ORIGIN}${r.prefix}/`),
  ];
  const entries = urls.map((loc) => `  <url>\n    <loc>${loc}</loc>\n  </url>`).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${entries}\n</urlset>\n`;
}

export function renderHubMarkdown() {
  const portalLines = PORTAL_ROUTES.map(
    (r) => `- [${r.title}](${portalHref(r)}) (\`${r.repo}\`) — ${r.summary}`
  ).join('\n');
  return `---
title: "avd-ops public demo"
description: "Public interactive demo hub for avd-ops using static Contoso sample data. Zero auth, no user data is stored by the app, zero Azure spend."
canonical: ${APP_ORIGIN}/
---

# avd-ops public demo

${renderMarkdownNotice([DISCLAIMER.demoNote])}

Explore the browser portals on static Contoso sample data. Nothing authenticates to Azure, no user data is stored by the app, and no cloud resources are created.

## Interactive portals

${portalLines}

## Documentation and discovery

- [Project documentation (${DEV_ORIGIN})](${DEV_ORIGIN}/)
- [Documentation LLM index](${DEV_ORIGIN}/llms.txt)
- [Demo hub LLM index](${APP_ORIGIN}/llms.txt)
- [Adopter Theme Customizer (Markdown)](${APP_ORIGIN}/customizer/index.md)
- [Agent Skills discovery index](${APP_ORIGIN}/.well-known/agent-skills/index.json)
- [ARD AI Catalog manifest](${APP_ORIGIN}/.well-known/ai-catalog.json)
`;
}

export function renderCustomizerMarkdown() {
  return `---
title: "Adopter Theme Customizer | avd-ops"
description: "Customize color palettes, typography pairings, and brand marks for avd-ops forks and portals, and export adopter-theme.css."
canonical: ${APP_ORIGIN}/customizer/
---

# Adopter Theme Customizer

Override only CSS custom properties in an optional \`adopter-theme.css\` layer loaded after \`avd-ops.css\`, keeping core v3 stylesheets untouched and upgradable. The research-only notice, license, and attribution remain intact.

## Capabilities

1. **Color palette presets and custom accents** with live WCAG AA contrast verification for light and dark themes.
2. **Zero-CDN typography pairings** using self-hosted or system fonts.
3. **Logo and brand slot overrides** (44x44 mark, wordmark, and optional tagline), sanitized locally and never uploaded.
4. **Export** generated \`adopter-theme.css\` and a 3-line HTML drop-in snippet.

## WebMCP browser tools

When opened in a WebMCP-compatible browser, this page exposes \`list_theme_presets\` and \`generate_adopter_theme_css\` for client-side read-only theme generation.

## Links

- [Back to demo hub](${APP_ORIGIN}/)
- [Demo hub LLM index](${APP_ORIGIN}/llms.txt)
- [avd-ops design system](${DEV_ORIGIN}/design/index.html)
`;
}

export function renderLlmsTxt() {
  const portalLines = PORTAL_ROUTES.map(
    (r) => `- [${r.title}](${portalHref(r)}): ${r.summary} (repo: https://github.com/avd-ops/${r.repo})`
  ).join('\n');
  return `# avd-ops public demo

> Unified public interactive demo hub for avd-ops on static Contoso sample data. Zero auth, no user data is stored by the app, zero Azure spend.

Base URL: ${APP_ORIGIN}/

## Agent discovery

- [Demo hub (Markdown)](${APP_ORIGIN}/index.md): Overview and portal directory
- [Adopter Theme Customizer (Markdown)](${APP_ORIGIN}/customizer/index.md): Theme preset and CSS customizer overview
- [Agent Skills discovery index](${APP_ORIGIN}/.well-known/agent-skills/index.json): RFC v0.2.0 skill index with SHA-256 digests
- [ARD AI Catalog manifest](${APP_ORIGIN}/.well-known/ai-catalog.json): Agentic Resource Discovery manifest for avd-ops.app
- [Workbench deploy manifest](${APP_ORIGIN}/.well-known/workbench-deploy-manifest.json): Tier 0 Trust Zone A/B deploy and CSP manifest
- [XML sitemap](${APP_ORIGIN}/sitemap.xml): Canonical demo hub routes
- [Project docs (avd-ops.dev)](${DEV_ORIGIN}/llms.txt): Full documentation, architecture decisions, and repo guides

## Interactive portals

${portalLines}
`;
}

export function renderDemoHubSkillMd() {
  return `---
name: avd-ops-demo-hub
description: Navigate the zero-auth avd-ops.app public demo portals and customize adopter-theme.css safely using static Contoso sample data.
---

# avd-ops Public Demo Hub

Use this skill when exploring or automating browser interactions on \`https://avd-ops.app/\`.

## Guarantees

- Every portal runs on static Contoso sample data in the browser.
- Zero sign-in, no user data is stored by the app, zero Azure spend, and read-only HTTP (\`GET\` / \`HEAD\`).
- ${DISCLAIMER.summaryLong} ${DISCLAIMER.oneLine}

## Available portals

${PORTAL_ROUTES.map((r) => `- \`${portalHref(r)}\` — **${r.title}**: ${r.summary}`).join('\n')}

## Machine-readable endpoints

- Send \`Accept: text/markdown\` to \`/\` or \`/customizer/\` (or fetch \`/index.md\` and \`/customizer/index.md\`).
- In WebMCP-enabled browsers, use \`list_demo_portals\`, \`get_site_discovery\`, \`list_theme_presets\`, and \`generate_adopter_theme_css\`.
- For project architecture, governance decisions, and source docs, fetch \`${DEV_ORIGIN}/llms.txt\`.
`;
}

async function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function renderAgentSkillsIndex() {
  const skillMd = renderDemoHubSkillMd();
  const doc = {
    $schema: 'https://schemas.agentskills.io/discovery/0.2.0/schema.json',
    skills: [
      {
        name: 'avd-ops-demo-hub',
        type: 'skill-md',
        description: 'Navigate the zero-auth avd-ops.app public demo portals and customize adopter-theme.css safely using static Contoso sample data.',
        url: '/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md',
        digest: `sha256:${await sha256Hex(skillMd)}`,
      },
    ],
  };
  return `${JSON.stringify(doc, null, 2)}\n`;
}

export function renderAiCatalogJson() {
  const doc = {
    specVersion: '0.9',
    host: {
      displayName: 'avd-ops public demo',
      identifier: 'did:web:avd-ops.app',
    },
    entries: [
      {
        identifier: 'urn:air:avd-ops.app:agent-skills:index',
        displayName: 'avd-ops Demo Hub Agent Skills',
        type: 'application/json',
        url: `${APP_ORIGIN}/.well-known/agent-skills/index.json`,
        representativeQueries: [
          'how do I use the avd-ops.app static demo portals',
          'list agent skills published by avd-ops.app',
          'verify zero-auth guarantees for avd-ops demos',
        ],
      },
      {
        identifier: 'urn:air:avd-ops.app:llms:index',
        displayName: 'avd-ops Public Demo LLM Index',
        type: 'text/plain',
        url: `${APP_ORIGIN}/llms.txt`,
        representativeQueries: [
          'list interactive AVD demo portals on avd-ops.app',
          'where is the avd-ops adopter theme customizer',
          'find the link from avd-ops.app to avd-ops.dev docs',
        ],
      },
      {
        identifier: 'urn:air:avd-ops.app:customizer:markdown',
        displayName: 'Adopter Theme Customizer Overview',
        type: 'text/markdown',
        url: `${APP_ORIGIN}/customizer/index.md`,
        representativeQueries: [
          'how to export adopter-theme.css for an avd-ops fork',
          'what WCAG AA theme presets are supported',
          'how WebMCP tools work on the customizer page',
        ],
      },
      {
        identifier: 'urn:air:avd-ops.app:workbench:deploy-manifest',
        displayName: 'AVD Workbench Tier 0 Deploy Manifest',
        type: 'application/json',
        url: `${APP_ORIGIN}/.well-known/workbench-deploy-manifest.json`,
        representativeQueries: [
          'what trust zones and CSP headers does avd-ops.app enforce',
          'where is the AVD Workbench Tier 0 deploy manifest',
          'which permanent redirects route folded portals into /workbench/',
        ],
      },
    ],
  };
  return `${JSON.stringify(doc, null, 2)}\n`;
}

export function renderWorkbenchDeployManifestJson({ deployCsp, workbenchCsp }) {
  const doc = {
    schemaVersion: 'workbench-deploy-manifest/v1',
    tier: 0,
    trustZone: 'A+B',
    canonicalOrigin: APP_ORIGIN,
    workbenchOrigin: WORKBENCH_ORIGIN,
    soakRedirects: [],
    permanentRedirects: [
      {
        from: '/assistant/*',
        to: `${WORKBENCH_ORIGIN}/*`,
        status: 301,
      },
      {
        from: '/workbench/*',
        to: `${WORKBENCH_ORIGIN}/*`,
        status: 301,
      },
      {
        from: '/workbench/deploy/*',
        to: '/deploy/*',
        status: 301,
      },
      {
        from: '/workbench/assess/*',
        to: '/assess/*',
        status: 301,
      },
      {
        from: '/workbench/status/*',
        to: '/status/*',
        status: 301,
      },
    ],
    cspProfiles: {
      zoneA: {
        routes: ['/deploy/*', '/assess/*', '/status/*'],
        contentSecurityPolicy: deployCsp,
      },
      zoneB: {
        routes: [`${WORKBENCH_ORIGIN}/*`],
        contentSecurityPolicy: workbenchCsp,
      },
    },
  };
  return `${JSON.stringify(doc, null, 2)}\n`;
}
