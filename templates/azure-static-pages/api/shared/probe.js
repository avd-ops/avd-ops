/* Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT. */
'use strict';

const MAX_SINK_BYTES = 16 * 1024 * 1024;
const ECHO_PATHS = new Set(['/echo', '/api/echo']);
const SINK_PATHS = new Set(['/sink', '/api/sink']);

const SECURITY_HEADERS = Object.freeze({
  'Timing-Allow-Origin': '*',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'Strict-Transport-Security': 'max-age=31536000'
});

function parseAllowedOrigin(raw) {
  if (typeof raw !== 'string' || raw.trim() === '') return null;
  try {
    const parsed = new URL(raw);
    if (
      parsed.protocol === 'https:' &&
      parsed.origin === raw &&
      !parsed.username &&
      !parsed.password
    ) {
      return parsed.origin;
    }
  } catch {
    return null;
  }
  return null;
}

function buildHeaders(allowedOrigin, extra = {}) {
  const headers = { ...SECURITY_HEADERS };
  if (allowedOrigin) {
    headers['Access-Control-Allow-Origin'] = allowedOrigin;
    headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS';
    headers['Access-Control-Allow-Headers'] = 'Content-Type';
    headers['Vary'] = 'Origin';
  }
  return { ...headers, ...extra };
}

function jsonResponse(body, status, allowedOrigin, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: buildHeaders(allowedOrigin, {
      'Content-Type': 'application/json; charset=utf-8',
      ...extraHeaders
    })
  });
}

function getHeader(headers, name) {
  if (!headers) return null;
  if (typeof headers.get === 'function') return headers.get(name);
  const target = name.toLowerCase();
  for (const [k, v] of Object.entries(headers)) {
    if (k.toLowerCase() === target) return v === undefined || v === null ? null : String(v);
  }
  return null;
}

async function handleProbeRequest(request, opts = {}) {
  const rawAllowedOrigin = opts && Object.hasOwn(opts, 'allowedOrigin')
    ? opts.allowedOrigin
    : (typeof process !== 'undefined' && process.env ? process.env.LINECHECK_ALLOWED_ORIGIN : undefined);
  const allowedOrigin = parseAllowedOrigin(rawAllowedOrigin);

  try {
    if (!request || typeof request.url !== 'string') {
      return jsonResponse({ ok: false, error: 'bad-request' }, 400, allowedOrigin);
    }

    let url;
    try {
      url = new URL(request.url);
    } catch {
      return jsonResponse({ ok: false, error: 'bad-request' }, 400, allowedOrigin);
    }

    const isEcho = ECHO_PATHS.has(url.pathname);
    const isSink = SINK_PATHS.has(url.pathname);
    if (!isEcho && !isSink) {
      return jsonResponse({ ok: false, error: 'not-found' }, 404, allowedOrigin);
    }

    const method = String(request.method || 'GET').toUpperCase();
    const allowHeader = isEcho ? 'GET, OPTIONS' : 'POST, OPTIONS';

    if (method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: buildHeaders(allowedOrigin)
      });
    }

    if (isEcho) {
      if (method !== 'GET') {
        return jsonResponse({ ok: false, error: 'method-not-allowed' }, 405, allowedOrigin, { Allow: allowHeader });
      }
      return jsonResponse({
        schema: 'avd-linecheck-echo/v1',
        ok: true,
        status: 200
      }, 200, allowedOrigin);
    }

    if (method !== 'POST') {
      return jsonResponse({ ok: false, error: 'method-not-allowed' }, 405, allowedOrigin, { Allow: allowHeader });
    }

    if (!allowedOrigin) {
      const secFetchSite = getHeader(request.headers, 'sec-fetch-site');
      if (secFetchSite !== null && secFetchSite.trim().toLowerCase() === 'cross-site') {
        return jsonResponse({
          schema: 'avd-linecheck-sink/v1',
          ok: false,
          error: 'cross-site-disallowed'
        }, 400, allowedOrigin);
      }

      const contentTypeRaw = getHeader(request.headers, 'content-type') || '';
      const mediaType = contentTypeRaw.split(';')[0].trim().toLowerCase();
      if (mediaType !== 'application/octet-stream') {
        return jsonResponse({
          schema: 'avd-linecheck-sink/v1',
          ok: false,
          error: 'unsupported-content-type'
        }, 400, allowedOrigin);
      }
    }

    const contentLengthHeader = getHeader(request.headers, 'content-length');
    if (contentLengthHeader !== null) {
      if (!/^\d+$/.test(contentLengthHeader)) {
        return jsonResponse({
          schema: 'avd-linecheck-sink/v1',
          ok: false,
          error: 'invalid-content-length'
        }, 400, allowedOrigin);
      }
      const declaredBytes = Number(contentLengthHeader);
      if (!Number.isSafeInteger(declaredBytes) || declaredBytes > MAX_SINK_BYTES) {
        return jsonResponse({
          schema: 'avd-linecheck-sink/v1',
          ok: false,
          error: 'payload-too-large',
          maxBytes: MAX_SINK_BYTES
        }, 413, allowedOrigin);
      }
    }

    let receivedBytes = 0;
    try {
      if (request.body && typeof request.body.getReader === 'function') {
        const reader = request.body.getReader();
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          receivedBytes += value ? value.byteLength : 0;
          if (receivedBytes > MAX_SINK_BYTES) {
            try { await reader.cancel(); } catch { /* ignore cancel error */ }
            return jsonResponse({
              schema: 'avd-linecheck-sink/v1',
              ok: false,
              error: 'payload-too-large',
              maxBytes: MAX_SINK_BYTES
            }, 413, allowedOrigin);
          }
        }
      } else if (typeof request.arrayBuffer === 'function') {
        const buf = await request.arrayBuffer();
        receivedBytes = buf.byteLength;
        if (receivedBytes > MAX_SINK_BYTES) {
          return jsonResponse({
            schema: 'avd-linecheck-sink/v1',
            ok: false,
            error: 'payload-too-large',
            maxBytes: MAX_SINK_BYTES
          }, 413, allowedOrigin);
        }
      }
    } catch {
      return jsonResponse({ ok: false, error: 'bad-request' }, 400, allowedOrigin);
    }

    return jsonResponse({
      schema: 'avd-linecheck-sink/v1',
      ok: true,
      receivedBytes
    }, 200, allowedOrigin);
  } catch {
    return jsonResponse({ ok: false, error: 'internal-error' }, 500, allowedOrigin);
  }
}

function normalizeHeaders(rawHeaders) {
  const headers = new Headers();
  if (!rawHeaders) return headers;
  if (typeof rawHeaders.forEach === 'function') {
    rawHeaders.forEach((value, key) => {
      if (value !== undefined && value !== null) headers.set(String(key).toLowerCase(), String(value));
    });
    return headers;
  }
  if (typeof rawHeaders === 'object') {
    for (const [key, value] of Object.entries(rawHeaders)) {
      if (value !== undefined && value !== null) {
        headers.set(String(key).toLowerCase(), Array.isArray(value) ? value.join(', ') : String(value));
      }
    }
  }
  return headers;
}

function isSupportedBody(body) {
  return (
    typeof body === 'string' ||
    Buffer.isBuffer(body) ||
    body instanceof Uint8Array ||
    body instanceof ArrayBuffer
  );
}

async function handleAzureFunctionRequest(context, req, route = '/api/echo') {
  const allowedOrigin = parseAllowedOrigin(
    typeof process !== 'undefined' && process.env ? process.env.LINECHECK_ALLOWED_ORIGIN : undefined
  );
  const requestObj = req || {};
  const headers = normalizeHeaders(requestObj.headers);
  const method = String(requestObj.method || 'GET').toUpperCase();

  let targetUrl;
  try {
    if (typeof requestObj.url === 'string' && requestObj.url.trim() !== '') {
      const rawUrl = requestObj.url.trim();
      if (rawUrl.startsWith('/')) {
        targetUrl = new URL(rawUrl, 'https://localhost').href;
      } else {
        targetUrl = new URL(rawUrl).href;
      }
    } else {
      targetUrl = new URL(route, 'https://localhost').href;
    }
  } catch {
    const resHeaders = buildHeaders(allowedOrigin, { 'Content-Type': 'application/json; charset=utf-8' });
    context.res = {
      status: 400,
      headers: resHeaders,
      body: JSON.stringify({ ok: false, error: 'bad-request' })
    };
    return context.res;
  }

  let body;
  if (method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS') {
    const rawBody = requestObj.bufferBody !== undefined
      ? requestObj.bufferBody
      : (requestObj.rawBody !== undefined ? requestObj.rawBody : requestObj.body);
    if (rawBody !== undefined && rawBody !== null) {
      if (!isSupportedBody(rawBody)) {
        const resHeaders = buildHeaders(allowedOrigin, { 'Content-Type': 'application/json; charset=utf-8' });
        context.res = {
          status: 400,
          headers: resHeaders,
          body: JSON.stringify({ ok: false, error: 'bad-request' })
        };
        return context.res;
      }
      body = rawBody;
    }
  }

  const webRequest = new Request(targetUrl, {
    method,
    headers,
    ...(body !== undefined ? { body } : {})
  });
  const response = await handleProbeRequest(webRequest, {
    allowedOrigin: typeof process !== 'undefined' && process.env ? process.env.LINECHECK_ALLOWED_ORIGIN : undefined
  });

  const outHeaders = {};
  response.headers.forEach((value, key) => {
    outHeaders[key] = value;
  });

  context.res = {
    status: response.status,
    headers: outHeaders,
    body: response.status === 204 ? undefined : await response.text()
  };
  return context.res;
}

module.exports = Object.freeze({
  MAX_SINK_BYTES,
  parseAllowedOrigin,
  handleProbeRequest,
  handleAzureFunctionRequest
});
