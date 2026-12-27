// Route table and target URL resolver for avd-ops.app.
// Pure functions so both the Cloudflare Worker and Node tests can import it.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

export const PORTAL_ROUTES = [
  {
    prefix: '/workbench',
    upstream: 'https://avd-ops.github.io/avd-swarm',
    title: 'AVD Workbench',
    repo: 'avd-swarm',
    summary: 'Single-pane-of-glass AVD operations workbench (0-token-first posture, plan & gate, and evidence views).'
  },
  {
    prefix: '/deploy',
    upstream: 'https://avd-ops.dev/deploy',
    title: 'Deploy',
    repo: 'avd-ops',
    summary: 'Zero-credential Azure/FederalAVD paste-back deployment stepper (Cloud Shell first, spend gate, and multi-RG teardown).'
  },
  {
    prefix: '/assess',
    upstream: 'https://avd-ops.github.io/avd-current-state/portal',
    title: 'Assess',
    repo: 'avd-current-state',
    summary: 'Inspect a Contoso sample estate across Entra, Intune, M365, Azure, and Power Platform.'
  },
  {
    prefix: '/interrogate',
    upstream: 'https://avd-ops.github.io/avd-current-state/interrogate',
    title: 'Interrogate',
    repo: 'avd-current-state',
    summary: 'Run the zero-LLM deterministic AVD design interrogation workbench (WebCrypto SHA-256 verified rule pack).'
  },
  {
    prefix: '/status',
    upstream: 'https://avd-ops.github.io/avd-current-state/status',
    title: 'Status',
    repo: 'avd-current-state',
    summary: 'View the redacted five-plane estate status dashboard on static sample data.'
  },
  {
    prefix: '/benchmark',
    upstream: 'https://avd-ops.github.io/avd-benchmark/portal',
    title: 'Benchmark',
    repo: 'avd-benchmark',
    summary: 'Explore Tier 1 AVD benchmark profiles and reference corpus results.'
  },
  {
    prefix: '/linecheck',
    upstream: 'https://avd-ops.dev/linecheck',
    title: 'Linecheck',
    repo: 'avd-ops',
    summary: 'Run the browser-only network reachability, RTT, jitter, and download check.'
  },
  {
    prefix: '/customizer',
    upstream: null,
    title: 'Customizer',
    repo: 'avd-ops',
    summary: 'Customize color palettes, typography pairings, and brand marks, then export adopter-theme.css.'
  }
];

export const ASSET_UPSTREAM = 'https://avd-ops.dev/assets';

/**
 * Resolve an incoming request URL on avd-ops.app to an action:
 * - { kind: 'hub' } for / and /index.html
 * - { kind: 'redirect', location } when a portal prefix lacks its trailing slash
 * - { kind: 'proxy', targetUrl } for portal subpaths and /assets/*
 * - { kind: 'not_found' } otherwise
 */
export function resolveTarget(url) {
  const { pathname, search } = url;

  if (pathname === '/' || pathname === '/index.html') {
    return { kind: 'hub' };
  }

  if (pathname === '/index.md') {
    return { kind: 'hub_md' };
  }

  if (pathname === '/robots.txt') {
    return { kind: 'robots' };
  }

  if (pathname === '/sitemap.xml') {
    return { kind: 'sitemap' };
  }

  if (pathname === '/llms.txt') {
    return { kind: 'llms' };
  }

  if (pathname === '/.well-known/agent-skills/index.json') {
    return { kind: 'agent_skills_index' };
  }

  if (pathname === '/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md') {
    return { kind: 'agent_skill_md' };
  }

  if (pathname === '/.well-known/ai-catalog.json' || pathname === '/.well-known/ard.json') {
    return { kind: 'ai_catalog' };
  }

  if (pathname === '/.well-known/workbench-deploy-manifest.json') {
    return { kind: 'workbench_manifest' };
  }

  if (pathname.startsWith('/assets/')) {
    const rest = pathname.slice('/assets'.length);
    return { kind: 'proxy', targetUrl: `${ASSET_UPSTREAM}${rest}${search}` };
  }

  if (pathname === '/customizer') {
    return { kind: 'redirect', location: `/customizer/${search}` };
  }

  if (pathname === '/customizer/' || pathname === '/customizer/index.html') {
    return { kind: 'customizer' };
  }

  if (pathname === '/customizer/index.md') {
    return { kind: 'customizer_md' };
  }

  // Temporary 302 soak with no-store until live parity completes so rollback is instantaneous.
  if (pathname === '/assistant' || pathname === '/assistant/') {
    return { kind: 'redirect', location: `/workbench/${search}`, status: 302, noStore: true };
  }

  if (pathname.startsWith('/assistant/')) {
    const rest = pathname.slice('/assistant'.length);
    return { kind: 'redirect', location: `/workbench${rest}${search}`, status: 302, noStore: true };
  }

  if (pathname === '/workbench/deploy') {
    return {
      kind: 'redirect',
      location: `/workbench/deploy/${search}`,
      status: 302,
      noStore: true,
      deployCsp: true
    };
  }

  if (pathname === '/migrate' || pathname.startsWith('/migrate/')) {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
    };
  }

  for (const route of PORTAL_ROUTES) {
    if (!route.upstream) continue;
    if (pathname === route.prefix) {
      return { kind: 'redirect', location: `${route.prefix}/${search}` };
    }
    if (pathname.startsWith(`${route.prefix}/`)) {
      const rest = pathname.slice(route.prefix.length);
      return { kind: 'proxy', targetUrl: `${route.upstream}${rest}${search}` };
    }
  }

  return { kind: 'not_found' };
}
