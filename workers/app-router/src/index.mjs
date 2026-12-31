// Cloudflare Worker for https://avd-ops.app/
// Routes the public demo hub and static portal proxies with zero auth and zero backend state.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

import { hasUnsafeRawPath, resolveTarget } from './routes.mjs';
import { renderHubHtml } from './hub.mjs';
import { renderCustomizerHtml } from './customizer.mjs';
import {
  CUSTOMIZER_LINK_HEADER,
  DISCOVERY_LINK_HEADER,
  prefersMarkdown,
  renderAgentSkillsIndex,
  renderAiCatalogJson,
  renderCustomizerMarkdown,
  renderDemoHubSkillMd,
  renderHubMarkdown,
  renderLlmsTxt,
  renderRobotsTxt,
  renderSitemapXml,
  renderWorkbenchDeployManifestJson,
} from './agent.mjs';

const SECURITY_HEADERS = {
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'strict-transport-security': 'max-age=31536000; includeSubDomains',
  'permissions-policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()',
  'x-avd-ops-demo': 'static-sample'
};

export const HUB_CUSTOMIZER_CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

const MINIMAL_CSP = "default-src 'none'; frame-ancestors 'none'";

export const DEPLOY_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

export const WORKBENCH_CSP = "default-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; font-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; require-trusted-types-for 'script'; trusted-types default";

export const INTERROGATE_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

export const BENCHMARK_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

function isDeployPath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/deploy' || lower.startsWith('/deploy/');
}

function isAssessOrStatusPath(pathname) {
  const lower = pathname.toLowerCase();
  return (
    lower === '/assess' ||
    lower.startsWith('/assess/') ||
    lower === '/status' ||
    lower.startsWith('/status/')
  );
}

function isWorkbenchZoneAPath(pathname) {
  const lower = pathname.toLowerCase();
  return (
    lower === '/workbench/deploy' ||
    lower.startsWith('/workbench/deploy/') ||
    lower === '/workbench/assess' ||
    lower.startsWith('/workbench/assess/') ||
    lower === '/workbench/status' ||
    lower.startsWith('/workbench/status/')
  );
}

export function isZoneAPath(pathname) {
  return isDeployPath(pathname) || isAssessOrStatusPath(pathname) || isWorkbenchZoneAPath(pathname);
}

function isWorkbenchPath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/workbench' || lower.startsWith('/workbench/');
}

function isInterrogatePath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/interrogate' || lower.startsWith('/interrogate/');
}

function isBenchmarkPath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/benchmark' || lower.startsWith('/benchmark/');
}

export function enforceFrameAncestorsNone(upstreamCsp) {
  if (!upstreamCsp || typeof upstreamCsp !== 'string' || !upstreamCsp.trim()) {
    return "frame-ancestors 'none'";
  }
  const directives = upstreamCsp
    .split(';')
    .map((d) => d.trim())
    .filter(Boolean);
  let hasFrameAncestors = false;
  const updated = [];
  for (const d of directives) {
    if (/^frame-ancestors(?:\s|$)/i.test(d)) {
      if (!hasFrameAncestors) {
        updated.push("frame-ancestors 'none'");
        hasFrameAncestors = true;
      }
      continue;
    }
    updated.push(d);
  }
  if (!hasFrameAncestors) {
    updated.push("frame-ancestors 'none'");
  }
  return updated.join('; ');
}

function withSecurityHeaders(headersInit, contentType, opts = {}) {
  const headers = new Headers(headersInit);
  const upstreamCsp = headers.get('content-security-policy');
  headers.delete('set-cookie');
  headers.delete('service-worker-allowed');
  headers.delete('content-security-policy');
  headers.delete('content-security-policy-report-only');
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  if (opts.csp) {
    headers.set('content-security-policy', opts.csp);
  }
  if (opts.preserveUpstreamCsp) {
    headers.set('content-security-policy', enforceFrameAncestorsNone(upstreamCsp));
  }
  if (opts.deployCsp) {
    headers.set('content-security-policy', DEPLOY_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.workbenchCsp) {
    headers.set('content-security-policy', WORKBENCH_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.interrogateCsp) {
    headers.set('content-security-policy', INTERROGATE_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.benchmarkCsp) {
    headers.set('content-security-policy', BENCHMARK_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (contentType) headers.set('content-type', contentType);
  return headers;
}

function respondText(request, text, contentType, extraHeaders = {}, opts = {}) {
  const body = request.method === 'HEAD' ? null : text;
  return new Response(body, {
    status: 200,
    headers: withSecurityHeaders({ 'cache-control': 'public, max-age=300', ...extraHeaders }, contentType, opts)
  });
}

export async function handleRequest(request, fetchImpl = fetch) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', {
      status: 405,
      headers: withSecurityHeaders({ allow: 'GET, HEAD' }, 'text/plain; charset=utf-8', { csp: MINIMAL_CSP })
    });
  }

  if (hasUnsafeRawPath(request.url)) {
    return new Response('Bad Request', {
      status: 400,
      headers: withSecurityHeaders(
        { 'cache-control': 'no-store' },
        'text/plain; charset=utf-8',
        { deployCsp: true }
      )
    });
  }

  const url = new URL(request.url);
  const resolved = resolveTarget(url);

  if (resolved.kind === 'hub') {
    if (prefersMarkdown(request)) {
      return respondText(request, renderHubMarkdown(), 'text/markdown; charset=utf-8', {
        vary: 'Accept',
        link: DISCOVERY_LINK_HEADER
      }, { csp: MINIMAL_CSP });
    }
    return respondText(request, renderHubHtml(), 'text/html; charset=utf-8', {
      vary: 'Accept',
      link: DISCOVERY_LINK_HEADER
    }, { csp: HUB_CUSTOMIZER_CSP });
  }

  if (resolved.kind === 'hub_md') {
    return respondText(request, renderHubMarkdown(), 'text/markdown; charset=utf-8', {
      vary: 'Accept',
      link: DISCOVERY_LINK_HEADER
    }, { csp: MINIMAL_CSP });
  }

  if (resolved.kind === 'customizer') {
    if (prefersMarkdown(request)) {
      return respondText(request, renderCustomizerMarkdown(), 'text/markdown; charset=utf-8', {
        vary: 'Accept',
        link: CUSTOMIZER_LINK_HEADER
      }, { csp: MINIMAL_CSP });
    }
    return respondText(request, renderCustomizerHtml(), 'text/html; charset=utf-8', {
      vary: 'Accept',
      link: CUSTOMIZER_LINK_HEADER
    }, { csp: HUB_CUSTOMIZER_CSP });
  }

  if (resolved.kind === 'customizer_md') {
    return respondText(request, renderCustomizerMarkdown(), 'text/markdown; charset=utf-8', {
      vary: 'Accept',
      link: CUSTOMIZER_LINK_HEADER
    }, { csp: MINIMAL_CSP });
  }

  if (resolved.kind === 'robots') {
    return respondText(request, renderRobotsTxt(), 'text/plain; charset=utf-8');
  }

  if (resolved.kind === 'sitemap') {
    return respondText(request, renderSitemapXml(), 'application/xml; charset=utf-8');
  }

  if (resolved.kind === 'llms') {
    return respondText(request, renderLlmsTxt(), 'text/plain; charset=utf-8');
  }

  if (resolved.kind === 'agent_skills_index') {
    return respondText(request, await renderAgentSkillsIndex(), 'application/json; charset=utf-8', {
      'access-control-allow-origin': '*'
    });
  }

  if (resolved.kind === 'agent_skill_md') {
    return respondText(request, renderDemoHubSkillMd(), 'text/markdown; charset=utf-8', {
      'access-control-allow-origin': '*'
    }, { csp: MINIMAL_CSP });
  }

  if (resolved.kind === 'ai_catalog') {
    return respondText(request, renderAiCatalogJson(), 'application/ai-catalog+json; charset=utf-8', {
      'access-control-allow-origin': '*'
    });
  }

  if (resolved.kind === 'workbench_manifest') {
    return respondText(
      request,
      renderWorkbenchDeployManifestJson({ deployCsp: DEPLOY_CSP, workbenchCsp: WORKBENCH_CSP }),
      'application/json; charset=utf-8',
      { 'access-control-allow-origin': '*' }
    );
  }

  if (resolved.kind === 'redirect') {
    const status = resolved.status || 301;
    const resolvedTarget = new URL(resolved.location, url.origin);
    const allowedOrigins = new Set([
      url.origin,
      'https://avd-ops.app',
      'https://workbench.avd-ops.app',
      'https://avd-ops.dev'
    ]);
    if (!allowedOrigins.has(resolvedTarget.origin)) {
      return new Response('Bad Request', {
        status: 400,
        headers: withSecurityHeaders(
          { 'cache-control': 'no-store' },
          'text/plain; charset=utf-8',
          { deployCsp: true }
        )
      });
    }
    const location = resolvedTarget.toString();
    const cacheControl = resolved.noStore
      ? 'no-store'
      : status === 301
        ? 'public, max-age=86400'
        : 'no-store';
    return new Response(null, {
      status,
      headers: withSecurityHeaders(
        { location, 'cache-control': cacheControl },
        null,
        { deployCsp: Boolean(resolved.deployCsp) }
      )
    });
  }

  if (resolved.kind === 'not_found') {
    return new Response('Not Found', {
      status: 404,
      headers: withSecurityHeaders({}, 'text/plain; charset=utf-8', { csp: MINIMAL_CSP })
    });
  }

  const upstream = await fetchImpl(resolved.targetUrl, {
    method: request.method,
    headers: {
      accept: request.headers.get('accept') || '*/*'
    }
  });

  const zoneA = resolved.zone === 'A' || (url.hostname !== 'workbench.avd-ops.app' && isZoneAPath(url.pathname));
  const isWorkbench = resolved.zone === 'B';
  const isInterrogate = url.hostname !== 'workbench.avd-ops.app' && isInterrogatePath(url.pathname);
  const isBenchmark = url.hostname !== 'workbench.avd-ops.app' && isBenchmarkPath(url.pathname);
  const preserveUpstreamCsp = !zoneA && !isWorkbench && !isInterrogate && !isBenchmark && (
    url.pathname.startsWith('/linecheck/') ||
    url.pathname.startsWith('/assets/')
  );
  return new Response(request.method === 'HEAD' ? null : upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: withSecurityHeaders(upstream.headers, null, {
      deployCsp: zoneA,
      workbenchCsp: isWorkbench,
      interrogateCsp: isInterrogate,
      benchmarkCsp: isBenchmark,
      preserveUpstreamCsp
    })
  });
}

export default {
  fetch(request) {
    return handleRequest(request);
  }
};
