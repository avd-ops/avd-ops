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

export const HUB_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

export const HUB_CUSTOMIZER_CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

const MINIMAL_CSP = "default-src 'none'; frame-ancestors 'none'";

export const ASSET_MINIMAL_CSP = "default-src 'none'; script-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

const MAX_REWRITE_BYTES = 1024 * 1024;
const RAW_TEXT_TAGS = new Set(['script', 'style', 'textarea', 'pre']);
const ASSET_PREFIX_RE = /^\/[a-z0-9-]+\/$/i;
const SRI_ASSET_PATH_RE = /\.(?:css|m?js)$/i;
const SRI_CONTENT_TYPE_RE = /^(?:text\/css|text\/javascript|application\/(?:x-)?javascript)\b/i;
export const SRI_ASSET_CACHE_CONTROL = 'public, max-age=0, must-revalidate';

export const DEPLOY_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'";

export const WORKBENCH_CSP = "default-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; font-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; require-trusted-types-for 'script'; trusted-types default";

export const INTAKE_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

export const INTERROGATE_CSP = INTAKE_CSP;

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

function isIntakePath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/intake' || lower.startsWith('/intake/');
}

function isBenchmarkPath(pathname) {
  const lower = pathname.toLowerCase();
  return lower === '/benchmark' || lower.startsWith('/benchmark/');
}

function rewriteTagAssetAttrs(tag, assetPrefix) {
  let i = 0;
  const len = tag.length;
  while (i < len && tag[i] !== ' ' && tag[i] !== '\t' && tag[i] !== '\n' && tag[i] !== '\r' && tag[i] !== '>' && tag[i] !== '/') {
    i += 1;
  }
  let out = tag.slice(0, i);
  while (i < len) {
    const wsStart = i;
    while (i < len && /\s/.test(tag[i])) i += 1;
    out += tag.slice(wsStart, i);
    if (i >= len || tag[i] === '>' || tag[i] === '/') {
      out += tag.slice(i);
      break;
    }
    const nameStart = i;
    while (i < len && !/[\s=/>]/.test(tag[i])) i += 1;
    const attrName = tag.slice(nameStart, i);
    out += attrName;
    const afterNameStart = i;
    while (i < len && /\s/.test(tag[i])) i += 1;
    if (tag[i] !== '=') {
      out += tag.slice(afterNameStart, i);
      continue;
    }
    i += 1;
    while (i < len && /\s/.test(tag[i])) i += 1;
    out += tag.slice(afterNameStart, i);
    if (i >= len) break;
    const quote = tag[i] === '"' || tag[i] === "'" ? tag[i] : '';
    const isTargetAttr = /^(?:href|src)$/i.test(attrName);
    if (quote) {
      i += 1;
      const valStart = i;
      while (i < len && tag[i] !== quote) i += 1;
      const val = tag.slice(valStart, i);
      const rewritten =
        isTargetAttr && val.startsWith('../assets/') && !/(?:^|\/)\.\.(?:\/|$)/.test(val.slice('../assets/'.length))
          ? `${assetPrefix}${val.slice('../assets/'.length)}`
          : val;
      out += `${quote}${rewritten}${i < len ? quote : ''}`;
      if (i < len) i += 1;
    } else {
      const valStart = i;
      while (i < len && !/[\s>]/.test(tag[i])) i += 1;
      out += tag.slice(valStart, i);
    }
  }
  return out;
}

async function readTextWithLimit(response, maxBytes) {
  if (!response.body || typeof response.body.getReader !== 'function') {
    const text = await response.text();
    return new TextEncoder().encode(text).byteLength > maxBytes ? null : text;
  }
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(merged);
}

export function rewriteAssetRefs(html, assetPrefix) {
  if (typeof assetPrefix !== 'string' || !ASSET_PREFIX_RE.test(assetPrefix)) {
    throw new RangeError(`Invalid assetPrefix: ${assetPrefix}`);
  }
  let out = '';
  let i = 0;
  const len = html.length;
  while (i < len) {
    const lt = html.indexOf('<', i);
    if (lt === -1) {
      out += html.slice(i);
      break;
    }
    out += html.slice(i, lt);
    if (html.startsWith('<!--', lt)) {
      const endComment = html.indexOf('-->', lt + 4);
      if (endComment === -1) {
        out += html.slice(lt);
        break;
      }
      out += html.slice(lt, endComment + 3);
      i = endComment + 3;
      continue;
    }
    const nameMatch = /^<([a-zA-Z][a-zA-Z0-9-]*)(?=[\s/>])/.exec(html.slice(lt, lt + 32));
    if (!nameMatch) {
      out += '<';
      i = lt + 1;
      continue;
    }
    const tagName = nameMatch[1].toLowerCase();
    let j = lt + nameMatch[0].length;
    let quote = '';
    while (j < len) {
      const ch = html[j];
      if (quote) {
        if (ch === quote) quote = '';
      } else if (ch === '"' || ch === "'") {
        quote = ch;
      } else if (ch === '>') {
        break;
      }
      j += 1;
    }
    if (j >= len) {
      out += html.slice(lt);
      break;
    }
    const rawTag = html.slice(lt, j + 1);
    const shouldRewriteTag = tagName === 'link' || tagName === 'script' || tagName === 'img';
    out += shouldRewriteTag ? rewriteTagAssetAttrs(rawTag, assetPrefix) : rawTag;
    i = j + 1;
    if (RAW_TEXT_TAGS.has(tagName) && !rawTag.endsWith('/>')) {
      const closeRe = new RegExp(`</${tagName}\\s*>`, 'gi');
      closeRe.lastIndex = i;
      const closeMatch = closeRe.exec(html);
      if (!closeMatch) {
        out += html.slice(i);
        break;
      }
      out += html.slice(i, closeMatch.index + closeMatch[0].length);
      i = closeMatch.index + closeMatch[0].length;
    }
  }
  return out;
}

export function rewriteInspectAssetRefs(html) {
  return rewriteAssetRefs(html, '/inspect-assets/');
}

export function enforceFrameAncestorsNone(upstreamCsp, fallbackCsp = "frame-ancestors 'none'") {
  if (!upstreamCsp || typeof upstreamCsp !== 'string' || !upstreamCsp.trim()) {
    return fallbackCsp;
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
  if (opts.stripUpstreamCors) {
    headers.delete('access-control-allow-origin');
    headers.delete('access-control-allow-credentials');
    headers.delete('access-control-expose-headers');
    headers.delete('access-control-allow-methods');
    headers.delete('access-control-allow-headers');
  }
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  if (opts.csp) {
    headers.set('content-security-policy', opts.csp);
  }
  if (opts.preserveUpstreamCsp && !opts.minimalCsp) {
    headers.set(
      'content-security-policy',
      enforceFrameAncestorsNone(upstreamCsp, opts.absentCspFallback || "frame-ancestors 'none'")
    );
  }
  if (opts.deployCsp) {
    headers.set('content-security-policy', DEPLOY_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.workbenchCsp) {
    headers.set('content-security-policy', WORKBENCH_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.intakeCsp) {
    headers.set('content-security-policy', INTAKE_CSP);
    headers.set('referrer-policy', 'no-referrer');
  }
  if (opts.minimalCsp) {
    headers.set('content-security-policy', ASSET_MINIMAL_CSP);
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
    }, { csp: HUB_CSP });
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

  const minimalCsp = resolved.assetCsp === 'minimal';
  const lowerPath = url.pathname.toLowerCase();
  const isAssetRoute = minimalCsp || lowerPath.startsWith('/assets/');
  const isSriAssetPath = SRI_ASSET_PATH_RE.test(lowerPath);
  const fetchHeaders = {
    accept: request.headers.get('accept') || '*/*'
  };
  if (isSriAssetPath) {
    const ifNoneMatch = request.headers.get('if-none-match');
    const ifModifiedSince = request.headers.get('if-modified-since');
    if (ifNoneMatch) fetchHeaders['if-none-match'] = ifNoneMatch;
    if (ifModifiedSince) fetchHeaders['if-modified-since'] = ifModifiedSince;
  }
  const fetchInit = {
    method: request.method,
    headers: fetchHeaders,
    redirect: 'manual'
  };
  if (isSriAssetPath) {
    fetchInit.cf = { cacheTtlByStatus: { '200-299': 0, '400-599': 0 } };
  } else if (isAssetRoute) {
    fetchInit.cf = { cacheTtlByStatus: { '400-599': 0 } };
  }
  const upstream = await fetchImpl(resolved.targetUrl, fetchInit);
  const contentType = upstream.headers.get('content-type') || '';
  const isSriSubresource = isSriAssetPath || SRI_CONTENT_TYPE_RE.test(contentType);

  const zoneA = resolved.zone === 'A' || (url.hostname !== 'workbench.avd-ops.app' && isZoneAPath(url.pathname));
  const isWorkbench = resolved.zone === 'B';
  const isIntake = url.hostname !== 'workbench.avd-ops.app' && isIntakePath(url.pathname);
  const isBenchmark = url.hostname !== 'workbench.avd-ops.app' && isBenchmarkPath(url.pathname);

  if (upstream.status >= 300 && upstream.status < 400 && upstream.status !== 304) {
    const rawLoc = upstream.headers.get('location');
    if (rawLoc && !url.pathname.endsWith('/')) {
      let targetObj;
      let locObj;
      try {
        targetObj = new URL(resolved.targetUrl);
        locObj = new URL(rawLoc, targetObj);
      } catch {
        targetObj = null;
        locObj = null;
      }
      if (
        targetObj &&
        locObj &&
        locObj.protocol === 'https:' &&
        locObj.origin === targetObj.origin &&
        locObj.pathname === `${targetObj.pathname}/`
      ) {
        return new Response(null, {
          status: upstream.status,
          headers: withSecurityHeaders(
            {
              location: `${url.origin}${url.pathname}/${url.search}`,
              'cache-control': 'no-store'
            },
            null,
            {
              deployCsp: zoneA,
              workbenchCsp: isWorkbench,
              intakeCsp: isIntake,
              benchmarkCsp: isBenchmark,
              minimalCsp,
              stripUpstreamCors: true
            }
          )
        });
      }
    }
    return new Response('Bad Gateway', {
      status: 502,
      headers: withSecurityHeaders(
        { 'cache-control': 'no-store' },
        'text/plain; charset=utf-8',
        { csp: MINIMAL_CSP }
      )
    });
  }

  const preserveUpstreamCsp = !zoneA && !isWorkbench && !isIntake && !isBenchmark && !minimalCsp && (
    lowerPath.startsWith('/linecheck/') ||
    lowerPath.startsWith('/assets/')
  );
  const absentCspFallback = lowerPath.startsWith('/assets/') && !minimalCsp
    ? ASSET_MINIMAL_CSP
    : undefined;
  const headers = withSecurityHeaders(upstream.headers, null, {
    deployCsp: zoneA,
    workbenchCsp: isWorkbench,
    intakeCsp: isIntake,
    benchmarkCsp: isBenchmark,
    minimalCsp,
    preserveUpstreamCsp,
    absentCspFallback,
    stripUpstreamCors: true
  });
  if ((isAssetRoute || isSriAssetPath) && upstream.status >= 400) {
    headers.set('cache-control', 'no-store');
    headers.delete('etag');
    headers.delete('expires');
  } else if (isSriSubresource && (upstream.status === 200 || upstream.status === 304)) {
    headers.set('cache-control', SRI_ASSET_CACHE_CONTROL);
    headers.delete('expires');
  }
  if (resolved.rewriteAssetPrefix && upstream.status === 200 && /^text\/html\b/i.test(contentType)) {
    const rawLen = upstream.headers.get('content-length');
    if (rawLen !== null && Number(rawLen) > MAX_REWRITE_BYTES) {
      return new Response('Bad Gateway', {
        status: 502,
        headers: withSecurityHeaders({ 'cache-control': 'no-store' }, 'text/plain; charset=utf-8', { csp: MINIMAL_CSP })
      });
    }
    headers.delete('content-length');
    headers.delete('content-encoding');
    headers.delete('etag');
    headers.delete('content-md5');
    headers.delete('content-digest');
    headers.delete('repr-digest');
    headers.delete('content-location');
    headers.delete('link');
    if (request.method === 'HEAD') {
      return new Response(null, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers
      });
    }
    const text = await readTextWithLimit(upstream, MAX_REWRITE_BYTES);
    if (text === null) {
      return new Response('Bad Gateway', {
        status: 502,
        headers: withSecurityHeaders({ 'cache-control': 'no-store' }, 'text/plain; charset=utf-8', { csp: MINIMAL_CSP })
      });
    }
    return new Response(rewriteAssetRefs(text, resolved.rewriteAssetPrefix), {
      status: upstream.status,
      statusText: upstream.statusText,
      headers
    });
  }
  return new Response(request.method === 'HEAD' || upstream.status === 304 ? null : upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers
  });
}

export default {
  fetch(request) {
    return handleRequest(request);
  }
};
