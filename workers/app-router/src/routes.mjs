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
    prefix: '/intake',
    upstream: 'https://avd-ops.github.io/avd-inspect/interrogate',
    rewriteAssetPrefix: '/inspect-assets/',
    title: 'Intake',
    repo: 'avd-inspect',
    summary: 'Run the zero-LLM deterministic AVD Design Intake & constraint checker (WebCrypto SHA-256 verified rule pack).'
  },
  {
    prefix: '/benchmark',
    upstream: 'https://avd-ops.github.io/avd-toolkit/benchmark',
    rewriteAssetPrefix: '/toolkit-assets/',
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
export const TOOLKIT_ASSET_UPSTREAM = 'https://avd-ops.github.io/avd-toolkit/assets';
export const INSPECT_ASSET_UPSTREAM = 'https://avd-ops.github.io/avd-inspect/assets';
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
  if (/\/\/|%2f%2f/i.test(rawPath) || decoded.includes('//')) return true;
  if (/(?:^|\/)\.\.(?:$|\/)/.test(decoded)) return true;
  if (rawPath.includes('%') && isRouteControlPath(decoded)) return true;
  return false;
}

function normalizeSingleLeadingSlash(rest) {
  const stripped = String(rest || '').replace(/^\/+/, '');
  return stripped ? `/${stripped}` : '/';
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
  const lower = pathname.toLowerCase();

  if (hostname === 'workbench.avd-ops.app') {
    if (lower.startsWith('/assets/')) {
      const rest = pathname.slice('/assets'.length);
      return { kind: 'proxy', assetCsp: 'minimal', targetUrl: `${TOOLKIT_ASSET_UPSTREAM}${rest}${search}` };
    }
    if (lower === '/privacy' || lower === '/privacy/' || lower === '/privacy.html') {
      return { kind: 'redirect', location: 'https://avd-ops.dev/privacy.html', status: 301 };
    }
    if (lower === '/legal' || lower === '/legal/' || lower === '/legal.html') {
      return { kind: 'redirect', location: 'https://avd-ops.dev/legal.html', status: 301 };
    }
    for (const prefix of ['/deploy', '/assess', '/status']) {
      const wbPrefix = `/workbench${prefix}`;
      if (lower === prefix || lower === `${prefix}/` || lower === wbPrefix || lower === `${wbPrefix}/`) {
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}/${search}`, status: 301, deployCsp: true };
      }
      if (lower.startsWith(`${prefix}/`)) {
        const rest = normalizeSingleLeadingSlash(pathname.slice(prefix.length));
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}${rest}${search}`, status: 301, deployCsp: true };
      }
      if (lower.startsWith(`${wbPrefix}/`)) {
        const rest = normalizeSingleLeadingSlash(pathname.slice(wbPrefix.length));
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}${rest}${search}`, status: 301, deployCsp: true };
      }
    }
    for (const prefix of ['/intake', '/benchmark', '/linecheck', '/customizer']) {
      if (lower === prefix || lower === `${prefix}/`) {
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}/${search}`, status: 301 };
      }
      if (lower.startsWith(`${prefix}/`)) {
        const rest = normalizeSingleLeadingSlash(pathname.slice(prefix.length));
        return { kind: 'redirect', location: `${APP_ORIGIN}${prefix}${rest}${search}`, status: 301 };
      }
    }
    if (lower === '/interrogate' || lower === '/interrogate/') {
      return { kind: 'redirect', location: `${APP_ORIGIN}/intake/${search}`, status: 301 };
    }
    if (lower.startsWith('/interrogate/')) {
      const rest = normalizeSingleLeadingSlash(pathname.slice('/interrogate'.length));
      return { kind: 'redirect', location: `${APP_ORIGIN}/intake${rest}${search}`, status: 301 };
    }
    if (lower === '/workbench' || lower === '/workbench/') {
      return { kind: 'redirect', location: `/${search}`, status: 301 };
    }
    if (lower.startsWith('/workbench/')) {
      const rest = normalizeSingleLeadingSlash(pathname.slice('/workbench'.length));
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

  if (lower.startsWith('/assets/')) {
    const rest = pathname.slice('/assets'.length);
    return { kind: 'proxy', targetUrl: `${ASSET_UPSTREAM}${rest}${search}` };
  }

  if (lower.startsWith('/inspect-assets/')) {
    const rest = pathname.slice('/inspect-assets'.length);
    return { kind: 'proxy', assetCsp: 'minimal', targetUrl: `${INSPECT_ASSET_UPSTREAM}${rest}${search}` };
  }

  if (lower.startsWith('/toolkit-assets/')) {
    const rest = pathname.slice('/toolkit-assets'.length);
    return { kind: 'proxy', assetCsp: 'minimal', targetUrl: `${TOOLKIT_ASSET_UPSTREAM}${rest}${search}` };
  }

  if (lower === '/customizer') {
    return { kind: 'redirect', location: `/customizer/${search}` };
  }

  if (lower === '/customizer/' || lower === '/customizer/index.html') {
    return { kind: 'customizer' };
  }

  if (lower === '/customizer/index.md') {
    return { kind: 'customizer_md' };
  }

  // Permanent 301 redirects for portals hosted on dedicated Zone A / Zone B origins.
  if (lower === '/interrogate' || lower === '/interrogate/') {
    return { kind: 'redirect', location: `/intake/${search}`, status: 301 };
  }

  if (lower.startsWith('/interrogate/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/interrogate'.length));
    return { kind: 'redirect', location: `/intake${rest}${search}`, status: 301 };
  }

  if (lower === '/assistant' || lower === '/assistant/') {
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}/${search}`, status: 301 };
  }

  if (lower.startsWith('/assistant/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/assistant'.length));
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}${rest}${search}`, status: 301 };
  }

  if (lower === '/workbench/deploy' || lower === '/workbench/deploy/') {
    return {
      kind: 'redirect',
      location: `/deploy/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/workbench/deploy/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/workbench/deploy'.length));
    return {
      kind: 'redirect',
      location: `/deploy${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower === '/workbench/assess' || lower === '/workbench/assess/') {
    return {
      kind: 'redirect',
      location: `/assess/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/workbench/assess/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/workbench/assess'.length));
    return {
      kind: 'redirect',
      location: `/assess${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower === '/workbench/status' || lower === '/workbench/status/') {
    return {
      kind: 'redirect',
      location: `/status/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/workbench/status/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/workbench/status'.length));
    return {
      kind: 'redirect',
      location: `/status${rest}${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower === '/workbench' || lower === '/workbench/') {
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}/${search}`, status: 301 };
  }

  if (lower.startsWith('/workbench/')) {
    const rest = normalizeSingleLeadingSlash(pathname.slice('/workbench'.length));
    return { kind: 'redirect', location: `${WORKBENCH_ORIGIN}${rest}${search}`, status: 301 };
  }

  if (lower === '/deploy') {
    return {
      kind: 'redirect',
      location: `/deploy/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/deploy/')) {
    const rest = pathname.slice('/deploy'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      targetUrl: `${DEPLOY_UPSTREAM}${rest}${search}`
    };
  }

  if (lower === '/assess') {
    return {
      kind: 'redirect',
      location: `/assess/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/assess/')) {
    const rest = pathname.slice('/assess'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      rewriteAssetPrefix: '/inspect-assets/',
      targetUrl: `${ASSESS_UPSTREAM}${rest}${search}`
    };
  }

  if (lower === '/status') {
    return {
      kind: 'redirect',
      location: `/status/${search}`,
      status: 301,
      deployCsp: true
    };
  }

  if (lower.startsWith('/status/')) {
    const rest = pathname.slice('/status'.length);
    return {
      kind: 'proxy',
      zone: 'A',
      rewriteAssetPrefix: '/inspect-assets/',
      targetUrl: `${STATUS_UPSTREAM}${rest}${search}`
    };
  }

  if (lower === '/privacy' || lower === '/privacy/' || lower === '/privacy.html') {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/privacy.html',
      status: 301
    };
  }

  if (lower === '/legal' || lower === '/legal/' || lower === '/legal.html') {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/legal.html',
      status: 301
    };
  }

  if (lower === '/migrate' || lower.startsWith('/migrate/')) {
    return {
      kind: 'redirect',
      location: 'https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html'
    };
  }

  for (const route of PORTAL_ROUTES) {
    if (!route.upstream || route.origin) continue;
    if (lower === route.prefix) {
      return { kind: 'redirect', location: `${route.prefix}/${search}` };
    }
    if (lower.startsWith(`${route.prefix}/`)) {
      const rest = pathname.slice(route.prefix.length);
      const result = { kind: 'proxy', targetUrl: `${route.upstream}${rest}${search}` };
      if (route.rewriteAssetPrefix) {
        result.rewriteAssetPrefix = route.rewriteAssetPrefix;
      }
      return result;
    }
  }

  return { kind: 'not_found' };
}
