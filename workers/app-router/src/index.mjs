// Cloudflare Worker for https://avd-ops.app/
// Routes the public demo hub and static portal proxies with zero auth and zero backend state.
// Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

import { resolveTarget } from './routes.mjs';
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
} from './agent.mjs';

const SECURITY_HEADERS = {
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-avd-ops-demo': 'static-sample'
};

const DEPLOY_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'";

function isDeployPath(pathname) {
  return pathname === '/deploy' || pathname.startsWith('/deploy/');
}

function withSecurityHeaders(headersInit, contentType, opts = {}) {
  const headers = new Headers(headersInit);
  headers.delete('set-cookie');
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  if (opts.deployCsp) {
    headers.set('content-security-policy', DEPLOY_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (contentType) headers.set('content-type', contentType);
  return headers;
}

function respondText(request, text, contentType, extraHeaders = {}) {
  const body = request.method === 'HEAD' ? null : text;
  return new Response(body, {
    status: 200,
    headers: withSecurityHeaders({ 'cache-control': 'public, max-age=300', ...extraHeaders }, contentType)
  });
}

export async function handleRequest(request, fetchImpl = fetch) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', {
      status: 405,
      headers: withSecurityHeaders({ allow: 'GET, HEAD' }, 'text/plain; charset=utf-8')
    });
  }

  const url = new URL(request.url);
  const resolved = resolveTarget(url);

  if (resolved.kind === 'hub') {
    if (prefersMarkdown(request)) {
      return respondText(request, renderHubMarkdown(), 'text/markdown; charset=utf-8', {
        vary: 'Accept',
        link: DISCOVERY_LINK_HEADER
      });
    }
    return respondText(request, renderHubHtml(), 'text/html; charset=utf-8', {
      vary: 'Accept',
      link: DISCOVERY_LINK_HEADER
    });
  }

  if (resolved.kind === 'hub_md') {
    return respondText(request, renderHubMarkdown(), 'text/markdown; charset=utf-8', {
      vary: 'Accept',
      link: DISCOVERY_LINK_HEADER
    });
  }

  if (resolved.kind === 'customizer') {
    if (prefersMarkdown(request)) {
      return respondText(request, renderCustomizerMarkdown(), 'text/markdown; charset=utf-8', {
        vary: 'Accept',
        link: CUSTOMIZER_LINK_HEADER
      });
    }
    return respondText(request, renderCustomizerHtml(), 'text/html; charset=utf-8', {
      vary: 'Accept',
      link: CUSTOMIZER_LINK_HEADER
    });
  }

  if (resolved.kind === 'customizer_md') {
    return respondText(request, renderCustomizerMarkdown(), 'text/markdown; charset=utf-8', {
      vary: 'Accept',
      link: CUSTOMIZER_LINK_HEADER
    });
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
    });
  }

  if (resolved.kind === 'ai_catalog') {
    return respondText(request, renderAiCatalogJson(), 'application/ai-catalog+json; charset=utf-8', {
      'access-control-allow-origin': '*'
    });
  }

  if (resolved.kind === 'redirect') {
    const location = new URL(resolved.location, url.origin).toString();
    return Response.redirect(location, 301);
  }

  if (resolved.kind === 'not_found') {
    return new Response('Not Found', {
      status: 404,
      headers: withSecurityHeaders({}, 'text/plain; charset=utf-8')
    });
  }

  const upstream = await fetchImpl(resolved.targetUrl, {
    method: request.method,
    headers: {
      accept: request.headers.get('accept') || '*/*'
    }
  });

  return new Response(request.method === 'HEAD' ? null : upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: withSecurityHeaders(upstream.headers, null, { deployCsp: isDeployPath(url.pathname) })
  });
}

export default {
  fetch(request) {
    return handleRequest(request);
  }
};
