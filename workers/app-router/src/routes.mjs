// Route table and target URL resolver for avd-ops.app.
// Pure functions so both the Cloudflare Worker and Node tests can import it.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

export const PORTAL_ROUTES = [
  {
    prefix: '/workbench',
    origin: 'https://workbench.avd-ops.app',
    upstream: 'https://avd-ops.github.io/avd-toolkit/workbench',
    title: 'AVD Workbench',
    repo: 'avd-toolkit',
    summary: 'Single-pane-of-glass AVD operations workbench (Posture, Plan & Gate, Evidence, plus Zone A Deploy, Assess, and Status portals).'
  },
  {
    prefix: '/interrogate',
    upstream: 'https://avd-ops.github.io/avd-inspect/interrogate',
    title: 'Interrogate',
    repo: 'avd-inspect',
    summary: 'Run the zero-LLM deterministic AVD design interrogation workbench (WebCrypto SHA-256 verified rule pack).'
  },
  {
    prefix: '/benchmark',
    upstream: 'https://avd-ops.github.io/avd-toolkit/benchmark',
    title: 'Benchmark',
    repo: 'avd-toolkit',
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

export const APP_ORIGIN = 'https://avd-ops.app';
export const WORKBENCH_ORIGIN = 'https://workbench.avd-ops.app';
export const ASSET_UPSTREAM = 'https://avd-ops.dev/assets';
export const DEPLOY_UPSTREAM = 'https://avd-ops.dev/deploy';
export const ASSESS_UPSTREAM = 'https://avd-ops.github.io/avd-inspect/portal';
export const STATUS_UPSTREAM = 'https://avd-ops.github.io/avd-inspect/status';
export const WORKBENCH_UPSTREAM = 'https://avd-ops.github.io/avd-toolkit/workbench';

const ROUTE_CONTROL_PREFIXES = ['/workbench', '/assess', '/status', '/deploy'];

export function isRouteControlPath(pathname) {
  const lower = pathname.toLowerCase();
  return ROUTE_CONTROL_PREFIXES.some(
    (prefix) => lower === prefix || lower.startsWith(`${prefix}/`)
  );
}

export function extractRawPathname(rawUrl) {
  if (typeof rawUrl !== 'string' || rawUrl.length === 0) return null;
  let start = 0;
  const schemeIdx = rawUrl.indexOf('://');
  if (schemeIdx !== -1) {
    const afterScheme = schemeIdx + 3;
    const slashIdx = rawUrl.indexOf('/', afterScheme);
    const queryIdx = rawUrl.indexOf('?', afterScheme);
    const hashIdx = rawUrl.indexOf('#', afterScheme);
    const stops = [queryIdx, hashIdx].filter((i) => i !== -1);
    const firstStop = stops.length ? Math.min(...stops) : rawUrl.length;
    if (slashIdx === -1 || slashIdx > firstStop) return '/';
    start = slashIdx;
  }
  const endCandidates = [rawUrl.indexOf('?', start), rawUrl.indexOf('#', start)].filter((i) => i !== -1);
  const end = endCandidates.length ? Math.min(...endCandidates) : rawUrl.length;
  return rawUrl.slice(start, end) || '/';
}

export function hasUnsafeRawPath(rawUrl) {
  const rawPath = extractRawPathname(rawUrl);
  if (rawPath === null) return true;
  if (/%(?![0-9a-fA-F]{2})/.test(rawPath)) return true;
  if (/%25/i.test(rawPath)) return true;
  if (/%00|\0/.test(rawPath)) return true;
  if (/\\|%5c/i.test(rawPath)) return true;
  if (/(?:^|\/)(?:\.|%2e){2}(?:$|\/)/i.test(rawPath)) return true;
  let decoded;
  try {
    decoded = decodeURIComponent(rawPath);
  } catch {
    return true;
  }
  if (decoded.includes('\0') || decoded.includes('\\')) return true;
  if (/(?:^|\/)\.\.(?:$|\/)/.test(decoded)) return true;
  if (rawPath.includes('%') && isRouteControlPath(decoded)) return true;
  return false;
}

/**
 * Resolve an incoming request URL on avd-ops.app to an action:
 * - { kind: 'hub' } for / and /index.html
 * - { kind: 'redirect', location } when a portal prefix lacks its trailing slash
 * - { kind: 'proxy', targetUrl } for portal subpaths and /assets/*
 * - { kind: 'not_found' } otherwise
 */
export function resolveTarget(url) {
  const { hostname, pathname, search } = url;

  if (hostname === 'workbench.avd-ops.app') {
    if (pathname.startsWith('/assets/')) {
      const rest = pathname.slice('/assets'.length);
      return { kind: 'proxy', targetUrl: `${ASSET_UPSTREAM}${rest}${search}` };
    }
    if (pathname === '/privacy' || pathname === '/privacy/' || pathname === '/privacy.html') {
      return { kind: 'redirect', location: 'https://avd-ops.dev/privacy.html', status: 301 };
    }
    if (pathname === '/legal' || pathname === '/legal/' || pathname === '/legal.html') {
      return { kind: 'redirect', location: 'https://avd-ops.dev/legal.html', status: 301 };
    }
    for (const prefix of ['/deploy', '/assess', '/status']) {
      const wbPrefix = `/workbench${prefix}`;
      if (pathname === prefix || pathname === `${prefix}/` || pathname === wbPrefix || pathname === `${wbPrefix}/`) {
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}/${search}`, status: 301, deployCsp: true };
      }
      if (pathname.startsWith(`${prefix}/`)) {
        const rest = pathname.slice(prefix.length);
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}${rest}${search}`, status: 301, deployCsp: true };
      }
      if (pathname.startsWith(`${wbPrefix}/`)) {
        const rest = pathname.slice(wbPrefix.length);
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}${rest}${search}`, status: 301, deployCsp: true };
      }
    }
    for (const prefix of ['/interrogate', '/benchmark', '/linecheck', '/customizer']) {
      if (pathname === prefix || pathname === `${prefix}/`) {
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}/${search}`, status: 301 };
      }
      if (pathname.startsWith(`${prefix}/`)) {
        return { kind: 'redirect', location: `${APP_ORIGIN}${pathname}${search}`, status: 301 };
      }
    }
    if (pathname === '/workbench' || pathname === '/workbench/') {
      return { kind: 'redirect', location: `/${search}`, status: 301 };
    }
    if (pathname.startsWith('/workbench/')) {
      const rest = pathname.slice('/workbench'.length);
      return { kind: 'redirect', location: `${rest}${search}`, status: 301 };
    }
    return { kind: 'proxy', zone: 'B', targetUrl: `${WORKBENCH_UPSTREAM}${pathname}${search}` };
  }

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

  // Permanent 301 redirects for portals hosted on dedicated Zone A / Zone B origins.
  if (pathname === '/assistant' || pathname === '/assistant/') {
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}/${search}`, status: 301 };
  }

  if (pathname.startsWith('/assistant/')) {
    const rest = pathname.slice('/assistant'.length);
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}${rest}${search}`, status: 301 };
  }

  if (pathname === '/workbench/deploy' || pathname === '/workbench/deploy/') {
    return {
      kind: 'redirect',
      location: `/deploy/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/workbench/deploy/')) {
    const rest = pathname.slice('/workbench/deploy'.length);
    return {
      kind: 'redirect',
      location: `/deploy${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname === '/workbench/assess' || pathname === '/workbench/assess/') {
    return {
      kind: 'redirect',
      location: `/assess/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/workbench/assess/')) {
    const rest = pathname.slice('/workbench/assess'.length);
    return {
      kind: 'redirect',
      location: `/assess${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname === '/workbench/status' || pathname === '/workbench/status/') {
    return {
      kind: 'redirect',
      location: `/status/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/workbench/status/')) {
    const rest = pathname.slice('/workbench/status'.length);
    return {
      kind: 'redirect',
      location: `/status${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname === '/workbench' || pathname === '/workbench/') {
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}/${search}`, status: 301 };
  }

  if (pathname.startsWith('/workbench/')) {
    const rest = pathname.slice('/workbench'.length);
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}${rest}${search}`, status: 301 };
  }

  if (pathname === '/deploy') {
    return {
      kind: 'redirect',
      location: `/deploy/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/deploy/')) {
    const rest = pathname.slice('/deploy'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      targetUrl: `${DEPLOY_UPSTREAM}${rest}${search}`
    };
  }

  if (pathname === '/assess') {
    return {
      kind: 'redirect',
      location: `/assess/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/assess/')) {
    const rest = pathname.slice('/assess'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      targetUrl: `${ASSESS_UPSTREAM}${rest}${search}`
    };
  }

  if (pathname === '/status') {
    return {
      kind: 'redirect',
      location: `/status/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (pathname.startsWith('/status/')) {
    const rest = pathname.slice('/status'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      targetUrl: `${STATUS_UPSTREAM}${rest}${search}`
    };
  }

  if (pathname === '/privacy' || pathname === '/privacy/' || pathname === '/privacy.html') {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/privacy.html',
      status: 301
    };
  }

  if (pathname === '/legal' || pathname === '/legal/' || pathname === '/legal.html') {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/legal.html',
      status: 301
    };
  }

  if (pathname === '/migrate' || pathname.startsWith('/migrate/')) {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
    };
  }

  for (const route of PORTAL_ROUTES) {
    if (!route.upstream || route.origin) continue;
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
