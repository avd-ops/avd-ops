// Builds agent-readiness artifacts published on https://avd-ops.dev/:
//   - site/robots.txt
//   - site/sitemap.xml
//   - site/index.md
//   - site/.well-known/agent-skills/avd-ops-docs/SKILL.md
//   - site/.well-known/agent-skills/avd-ops-lab-workflow/SKILL.md
//   - site/.well-known/agent-skills/index.json
//   - site/.well-known/ai-catalog.json
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
//
//   node scripts/site/build-agent-readiness.mjs           # write artifacts
//   node scripts/site/build-agent-readiness.mjs --check   # fail if out of date (CI)
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { LAYERS } from './shell.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const SITE = join(root, 'site');
const ORIGIN = 'https://avd-ops.dev';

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

const sha256 = (text) => `sha256:${createHash('sha256').update(text, 'utf8').digest('hex')}`;

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

function renderRobotsTxt() {
  const signal = 'Content-Signal: ai-train=yes, search=yes, ai-input=yes';
  const blocks = [
    '# Open-source MIT research project. Search, AI grounding, and training are permitted.',
    'User-agent: *',
    signal,
    'Allow: /',
    '',
    '# AI search crawlers',
    ...AI_SEARCH_BOTS.flatMap((bot) => [`User-agent: ${bot}`, signal, 'Allow: /', '']),
    '# AI training crawlers',
    ...AI_TRAINING_BOTS.flatMap((bot) => [`User-agent: ${bot}`, signal, 'Allow: /', '']),
    `Sitemap: ${ORIGIN}/sitemap.xml`,
    `Agentmap: ${ORIGIN}/.well-known/ai-catalog.json`,
  ];
  return `${blocks.join('\n')}\n`;
}

function urlForSiteHtml(relPath) {
  const normalized = relPath.replace(/\\/g, '/');
  if (normalized === 'index.html') return `${ORIGIN}/`;
  if (normalized.endsWith('/index.html')) {
    return `${ORIGIN}/${normalized.slice(0, -'index.html'.length)}`;
  }
  return `${ORIGIN}/${normalized}`;
}

function xmlEscape(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&apos;');
}

function renderSitemapXml() {
  const htmlFiles = walk(SITE)
    .map((f) => relative(SITE, f).replace(/\\/g, '/'))
    .filter((f) => f.endsWith('.html') && !f.includes('thesis'))
    .sort((a, b) => a.localeCompare(b));
  const urls = htmlFiles.map((rel) => `  <url>\n    <loc>${xmlEscape(urlForSiteHtml(rel))}</loc>\n  </url>`).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;
}

function renderIndexMarkdown() {
  const family = JSON.parse(readFileSync(join(root, 'repos.json'), 'utf8'));
  const layerSections = LAYERS.map(([id, title, summary]) => {
    const members = family.repos.filter((r) => r.layer === id);
    const items = members.map((r) => {
      const portal = r.portal ? ` | Demo: ${r.portal}` : '';
      return `- [${r.name}](https://github.com/${r.repo}) (${r.maturity}) — ${r.role}${portal} | [Guide](${ORIGIN}/family/${r.name}.html)`;
    }).join('\n');
    return `### ${title}\n\n${summary}\n\n${items}`;
  }).join('\n\n');

  return `---
title: "avd-ops"
description: "Open-source measurement, benchmarking, validation, and governed automation for any Azure Virtual Desktop estate."
canonical: ${ORIGIN}/
---

# avd-ops

> Community research project. Use at your own risk. No warranty. Not affiliated with, endorsed by or supported by my employer, Liquidware, ServiceNow or Microsoft. Don't run any of it in production or against tenants that matter. Test in a dedicated lab subscription and tenant first. Contributions and forks are welcome and encouraged.

Open-source toolkit for measuring, validating, benchmarking, and safely automating any Azure Virtual Desktop (AVD) estate alongside Azure/FederalAVD or existing infrastructure code.

## Agent discovery

- [LLM documentation index](${ORIGIN}/llms.txt)
- [Full published documentation](${ORIGIN}/llms-full.txt)
- [Agent Skills discovery index](${ORIGIN}/.well-known/agent-skills/index.json)
- [ARD AI Catalog manifest](${ORIGIN}/.well-known/ai-catalog.json)
- [XML sitemap](${ORIGIN}/sitemap.xml)
- [Public static demo hub (avd-ops.app)](https://avd-ops.app/llms.txt)

## Interactive demos (static Contoso sample data)

- [Demo hub](https://avd-ops.app/) — zero sign-in, zero backend storage, zero Azure spend
- [Assessment portal](https://avd-ops.app/assess/)
- [Benchmark explorer](https://avd-ops.app/benchmark/)
- [Estate status dashboard](https://avd-ops.app/status/)
- [Deploy portal](https://avd-ops.app/deploy/)
- [Client network check](https://avd-ops.app/linecheck/)
- [Assistant simulation](https://avd-ops.app/assistant/)

## Repositories by layer

${layerSections}

## Key documentation

- [Repository guides](${ORIGIN}/docs/repos/index.md)
- [First principles](${ORIGIN}/docs/concepts.md)
- [Architecture decisions](${ORIGIN}/docs/decisions/index.md)
- [Lab walkthrough](${ORIGIN}/docs/getting-started/lab-walkthrough.md)
- [Cloud Shell conventions](${ORIGIN}/docs/getting-started/cloud-shell.md)
- [Security review](${ORIGIN}/security.html)
- [Legal notice and trademarks](${ORIGIN}/legal.html)
`;
}

function renderDocsSkillMd() {
  return `---
name: avd-ops-docs
description: Navigate avd-ops documentation, architecture decisions, and repository guides using token-efficient Markdown indexes and companions.
---

# Navigate avd-ops Documentation

Use this skill when answering questions about the \`avd-ops\` open-source Azure Virtual Desktop toolkit, its repositories, contracts, or architecture decisions.

## Preferred read order

1. Start with \`https://avd-ops.dev/llms.txt\` to locate the exact page you need.
2. Fetch the Markdown companion (\`*.md\`) for any docs page instead of parsing the HTML shell (for example, \`https://avd-ops.dev/docs/concepts.md\` or \`https://avd-ops.dev/docs/decisions/index.md\`).
3. Use \`https://avd-ops.dev/llms-full.txt\` when you need broad cross-page context across the entire published knowledge base in one request.
4. For interactive zero-auth demo portals backed by static Contoso sample data, inspect \`https://avd-ops.app/llms.txt\`.

## Source of truth rules

- \`avd-ops.dev\` explains and links each repository; each public repository under \`https://github.com/avd-ops/\` is the source of truth for its own code and implementation lessons.
- Treat pages marked \`status: plan\` as intended design, not deployed reality, and claims marked \`unverified\` as unconfirmed.
- Respect the research-only notice: never recommend running these scripts directly against production tenants.
`;
}

function renderLabWorkflowSkillMd() {
  return `---
name: avd-ops-lab-workflow
description: Follow the safe read-only-first avd-ops lab workflow across discovery, posture assessment, benchmarking, and human-approved remediation.
---

# avd-ops Lab Workflow

Use this skill when guiding an operator through evaluating or testing \`avd-ops\` in a dedicated lab subscription and tenant.

## Safety guardrails

- Community research project provided "as is" under MIT without warranty. Not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.
- Never run against production environments or tenants that matter.
- Never request, print, or store tenant IDs, secrets, tokens, or private estate exports in public issues or pull requests.
- Never initiate cloud spend without explicit owner approval of the written cost estimate, and tear down time-billed resources after testing.

## Recommended sequence

1. **Read-only discovery (\`avd-current-state\`):** Collect redacted \`C11\` estate facts across Entra, Intune, M365, Azure, and Power Platform.
2. **Standards assessment (\`avd-assess\`):** Compare facts against pinned, versioned standards and shared contracts (\`C11\`, \`C21\`, \`C25\`, \`C26\`, \`C34\`).
3. **Empirical validation (\`avd-benchmark\`):** Run offline or lab benchmarks and validate \`C25\` evidence before sizing changes.
4. **Client network check (\`avd-linecheck\`):** Test user reachability, RTT, jitter, and download throughput in the browser with zero sign-in.
5. **Human-gated remediation (\`avd-remediate\` / \`avd-swarm\`):** Review plans before any state change; use \`Azure/FederalAVD\` or existing IaC as the deployer.

## References

- [Get started](https://avd-ops.dev/docs/repos/index.md)
- [Cloud Shell conventions](https://avd-ops.dev/docs/getting-started/cloud-shell.md)
- [Lab walkthrough](https://avd-ops.dev/docs/getting-started/lab-walkthrough.md)
- [Decision 0053: Recenter on measurement, benchmarking, and governed automation](https://avd-ops.dev/docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)
`;
}

function renderAgentSkillsIndex(skills) {
  const doc = {
    $schema: 'https://schemas.agentskills.io/discovery/0.2.0/schema.json',
    skills: skills.map(({ name, description, url, content }) => ({
      name,
      type: 'skill-md',
      description,
      url,
      digest: sha256(content),
    })),
  };
  return `${JSON.stringify(doc, null, 2)}\n`;
}

function renderAiCatalogJson() {
  const doc = {
    specVersion: '0.9',
    host: {
      displayName: 'avd-ops',
      identifier: 'did:web:avd-ops.dev',
    },
    entries: [
      {
        identifier: 'urn:air:avd-ops.dev:agent-skills:index',
        displayName: 'avd-ops Agent Skills Index',
        type: 'application/json',
        url: `${ORIGIN}/.well-known/agent-skills/index.json`,
        representativeQueries: [
          'how do I navigate avd-ops documentation as an AI agent',
          'what is the safe avd-ops lab workflow for discovery and benchmarking',
          'list agent skills published by avd-ops.dev',
        ],
      },
      {
        identifier: 'urn:air:avd-ops.dev:llms:index',
        displayName: 'avd-ops LLM Documentation Index',
        type: 'text/plain',
        url: `${ORIGIN}/llms.txt`,
        representativeQueries: [
          'find the avd-ops architecture decisions and repo guides index',
          'list markdown documentation URLs for Azure Virtual Desktop toolkit',
          'where are the avd-ops getting started guides',
        ],
      },
      {
        identifier: 'urn:air:avd-ops.dev:llms:full',
        displayName: 'avd-ops Full Published Documentation',
        type: 'text/plain',
        url: `${ORIGIN}/llms-full.txt`,
        representativeQueries: [
          'read the complete published avd-ops knowledge base in one file',
          'get full text of avd-ops concepts, repos, and decisions',
          'bulk ingest avd-ops markdown documentation',
        ],
      },
    ],
  };
  return `${JSON.stringify(doc, null, 2)}\n`;
}

function buildFiles() {
  const docsSkill = renderDocsSkillMd();
  const labSkill = renderLabWorkflowSkillMd();
  const skills = [
    {
      name: 'avd-ops-docs',
      description: 'Navigate avd-ops documentation, architecture decisions, and repository guides using token-efficient Markdown indexes and companions.',
      url: '/.well-known/agent-skills/avd-ops-docs/SKILL.md',
      content: docsSkill,
    },
    {
      name: 'avd-ops-lab-workflow',
      description: 'Follow the safe read-only-first avd-ops lab workflow across discovery, posture assessment, benchmarking, and human-approved remediation.',
      url: '/.well-known/agent-skills/avd-ops-lab-workflow/SKILL.md',
      content: labSkill,
    },
  ];

  const out = new Map();
  out.set('robots.txt', renderRobotsTxt());
  out.set('sitemap.xml', renderSitemapXml());
  out.set('index.md', renderIndexMarkdown());
  for (const s of skills) {
    out.set(s.url.slice(1), s.content);
  }
  out.set('.well-known/agent-skills/index.json', renderAgentSkillsIndex(skills));
  out.set('.well-known/ai-catalog.json', renderAiCatalogJson());
  return out;
}

const files = buildFiles();
const check = process.argv.includes('--check');
const stale = [];
for (const [rel, content] of files) {
  const target = join(SITE, rel);
  if (!existsSync(target) || readFileSync(target, 'utf8') !== content) stale.push(rel);
}
if (check) {
  if (stale.length) {
    console.error(`site agent-readiness artifacts are out of date (${stale.join(', ')}); run node scripts/site/build-agent-readiness.mjs`);
    process.exit(1);
  }
  console.log('site agent-readiness artifacts are up to date');
} else {
  for (const [rel, content] of files) {
    const target = join(SITE, rel);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, content, 'utf8');
  }
  console.log(`wrote ${files.size} agent-readiness files to site/`);
}
