/* Personal project, not for production, as is; not affiliated with the author's employer or Microsoft. MIT. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const {
  handleProbeRequest,
  handleAzureFunctionRequest,
  parseAllowedOrigin,
  MAX_SINK_BYTES
} = require('../../templates/azure-static-pages/api/shared/probe.js');
const echoFunction = require('../../templates/azure-static-pages/api/echo/index.js');
const sinkFunction = require('../../templates/azure-static-pages/api/sink/index.js');
const {
  measureSamples, measureParallelSamples, measureUntil, measureDownload,
  runProbePhases, probeOnce, sameOriginDnsHint, detectWebClientCapabilities,
  resolveProbeEndpointUrl, probeEchoTiming, measureUpload
} = require('../../site/linecheck/engine.js');

test('sample runner times successful probes and counts stalls without calling them passes', async () => {
  let clock = 0;
  let calls = 0;
  const durations = [1, 10, 20, 30];
  const result = await measureSamples({
    probe: async () => { clock += durations[calls++]; },
    now: () => clock,
    samples: 3
  });

  assert.equal(calls, 4, 'one warm-up plus three timed samples');
  assert.equal(result.status, 'reached');
  assert.equal(result.median, 20);
  assert.equal(result.jitter, 10);
  assert.equal(result.stalls, 0);
});

test('a stalled sample is not bridged when calculating jitter', async () => {
  let clock = 0;
  let calls = 0;
  const result = await measureSamples({
    probe: async () => {
      calls++;
      if (calls === 1) { clock += 1; return; }
      if (calls === 3) throw new Error('timeout');
      clock += calls === 2 ? 10 : 20;
    },
    now: () => clock,
    samples: 3
  });
  assert.equal(result.stalls, 1);
  assert.equal(result.jitter, null);
});

test('portal-style regional latency stops on the first failed timed sample', async () => {
  let calls = 0;
  const result = await measureSamples({
    probe: async () => { calls++; if (calls === 3) throw new Error('timeout'); },
    now: () => 10,
    samples: 5,
    stopOnStall: true
  });
  assert.equal(calls, 3, 'one warm-up, one timed success, then the failing sample');
  assert.equal(result.status, 'blocked');
  assert.equal(result.median, null);
  assert.equal(result.stalls, 1);
});

test('a failed warm-up or all failed samples is blocked, never a passing zero', async () => {
  const warmup = await measureSamples({ probe: async () => { throw new Error('timeout'); }, now: () => 0, samples: 2 });
  assert.equal(warmup.status, 'blocked');
  assert.equal(warmup.median, null);
  let calls = 0;
  const stalled = await measureSamples({
    probe: async () => { calls++; if (calls > 1) throw new Error('timeout'); },
    now: () => 0,
    samples: 2
  });
  assert.equal(stalled.status, 'blocked');
  assert.equal(stalled.stalls, 2);
  assert.equal(stalled.median, null);
});

test('browser probe is a credential-free opaque HEAD request with a deadline', async () => {
  let request;
  let cleared = false;
  const result = await probeOnce('example.microsoft.com', {
    fetchImpl: async (url, options) => { request = { url, options }; return {}; },
    now: () => 12,
    nonce: () => 'sample',
    setTimer: (callback) => { assert.equal(typeof callback, 'function'); return 7; },
    clearTimer: (id) => { cleared = id === 7; }
  });

  assert.equal(result, 0);
  assert.match(request.url, /^https:\/\/example\.microsoft\.com\//);
  assert.equal(request.options.method, 'HEAD');
  assert.equal(request.options.mode, 'no-cors');
  assert.equal(request.options.credentials, 'omit');
  assert.equal(request.options.referrerPolicy, 'no-referrer');
  assert.equal(request.options.cache, 'no-store');
  assert.equal(cleared, true);
});

test('regional-style probes can use GET to match the deployment portal', async () => {
  let method;
  await probeOnce('eastus.api.cognitive.microsoft.com', {
    method: 'GET',
    fetchImpl: async (_url, options) => { method = options.method; return {}; },
    now: () => 0,
    nonce: () => 'sample',
    setTimer: () => 1,
    clearTimer: () => {}
  });
  assert.equal(method, 'GET');
});

test('parallel reachability samples preserve individual timings and fail closed', async () => {
  let calls = 0;
  const result = await measureParallelSamples({
    probe: async () => { calls++; if (calls === 1) return 1; if (calls === 3) throw new Error('blocked'); return calls * 10; },
    samples: 3
  });
  assert.equal(result.status, 'reached');
  assert.deepEqual(result.samples, [20, 40]);
  assert.equal(result.stalls, 1);
  const unknown = await measureParallelSamples({ probe: async () => { throw new Error('blocked'); }, samples: 2 });
  assert.equal(unknown.status, 'blocked');
});

test('loaded samples stop when the download finishes', async () => {
  let calls = 0;
  let stopDownload;
  const stop = new Promise((resolve) => { stopDownload = resolve; });
  const result = await measureUntil({
    probe: async () => { calls++; if (calls === 2) stopDownload(); return calls * 10; },
    stop,
    samples: 8
  });
  assert.equal(calls, 2);
  assert.deepEqual(result.samples, [10]);
});

test('download sufficiency retries on cache hit, uses first-to-last-byte timing, and caps fast bursts at 67 Mbit/s', async () => {
  const caches = [];
  const entries = [
    [{ transferSize: 0, responseStart: 10, responseEnd: 20 }],
    [{ transferSize: 8388608, responseStart: 400, responseEnd: 600 }]
  ];
  const fast = await measureDownload({ path: 'blobs/8m.bin', bytes: 8388608 }, {
    url: 'https://linecheck.avd-ops.dev/blobs/8m.bin',
    fetchImpl: async (_url, opts) => {
      caches.push(opts.cache);
      return { ok: true, arrayBuffer: async () => new ArrayBuffer(8388608) };
    },
    getEntries: () => entries[caches.length - 1]
  });
  assert.deepEqual(caches, ['default', 'reload'], 'cache hit triggers a reload fetch');
  assert.equal(fast.status, 'measured');
  assert.equal(fast.elapsed, 200, 'uses responseEnd - responseStart rather than cold-edge TTFB');
  assert.equal(fast.capped, true);
  assert.equal(fast.reportedMbps, 67);
  assert.equal(fast.loadedLatencyEligible, false);

  const sustained = await measureDownload({ path: 'blobs/8m.bin', bytes: 8388608 }, {
    url: 'https://linecheck.avd-ops.dev/blobs/8m.bin',
    fetchImpl: async () => ({ ok: true, arrayBuffer: async () => new ArrayBuffer(8388608) }),
    getEntries: () => [{ transferSize: 8388608, responseStart: 100, responseEnd: 4100 }]
  });
  assert.equal(sustained.status, 'measured');
  assert.equal(sustained.capped, false);
  assert.equal(sustained.loadedLatencyEligible, true);
  assert.equal(Math.round(sustained.reportedMbps), 17);
});

test('phased run completes with a verdict when all hosts time out inside the deadline', async () => {
  let clock = 0;
  const phasesSeen = [];
  const res = await runProbePhases({
    targets: [
      { id: 'client.sign-in', host: 'login.microsoftonline.com', purpose: 'Microsoft Entra sign-in', required: true },
      { id: 'client.portal', host: 'windows.cloud.microsoft', purpose: 'Windows App web portal', required: true }
    ],
    regions: [
      { id: 'eastus', name: 'East US', geo: 'Americas' },
      { id: 'westeurope', name: 'West Europe', geo: 'Europe' }
    ],
    regionMap: {
      hostTemplate: '{region}.api.cognitive.microsoft.com',
      measurement: { method: 'GET', samples: 3, timeoutMs: 100, concurrency: 2, top: 5 }
    },
    targetRegionId: 'eastus',
    deadlineMs: 500,
    now: () => clock,
    probeImpl: async () => {
      clock += 60;
      throw new Error('timeout');
    },
    onProgress: (phase) => phasesSeen.push(phase)
  });

  assert.equal(res.hostResults.length, 2);
  assert.ok(res.hostResults.every((h) => h.result.status === 'blocked'));
  assert.equal(res.regionResults.length, 2);
  assert.ok(res.regionResults.every((r) => r.result.status !== 'reached'));
  assert.ok(phasesSeen.includes('Reachability'));
});

test('measureSamples and runProbePhases calculate warmUpMs and setupMs overhead', async () => {
  let clock = 0;
  let calls = 0;
  const durations = [320, 20, 22, 18];
  const sampleRes = await measureSamples({
    probe: async () => {
      const d = durations[calls++];
      clock += d;
      return d;
    },
    now: () => clock,
    samples: 3
  });
  assert.equal(sampleRes.warmUpMs, 320);
  assert.equal(sampleRes.median, 20);
  assert.equal(sampleRes.setupMs, 300);

  let fetchCalls = 0;
  const fetchDurations = [290, 30, 32, 28, 30];
  let fetchClock = 0;
  const phased = await runProbePhases({
    targets: [
      { id: 'client.sign-in', host: 'login.microsoftonline.com', purpose: 'Microsoft Entra sign-in', required: true }
    ],
    regions: [],
    regionMap: { hostTemplate: '{region}.api.cognitive.microsoft.com', measurement: { method: 'GET', samples: 1, timeoutMs: 100, concurrency: 1 } },
    now: () => fetchClock,
    probeImpl: async () => {
      const d = fetchDurations[Math.min(fetchCalls++, fetchDurations.length - 1)];
      fetchClock += d;
      return {};
    }
  });
  assert.equal(phased.hostResults.length, 1);
  assert.equal(phased.hostResults[0].result.status, 'reached');
  assert.equal(phased.hostResults[0].result.warmUpMs, 290);
  assert.equal(phased.hostResults[0].result.median, 30);
  assert.equal(phased.hostResults[0].result.setupMs, 260);
});

test('sameOriginDnsHint extracts domainLookupEnd - domainLookupStart when positive', () => {
  assert.equal(sameOriginDnsHint([]), null);
  assert.equal(sameOriginDnsHint([{ domainLookupStart: 10, domainLookupEnd: 10 }]), null);
  assert.equal(sameOriginDnsHint([{ domainLookupStart: 5, domainLookupEnd: 29.4 }]), 24);
  assert.equal(sameOriginDnsHint([{ domainLookupStart: 10, domainLookupEnd: 185 }]), 175);
});

test('detectWebClientCapabilities checks WebCodecs, Clipboard, and Multi-screen APIs without prompting', async () => {
  const full = await detectWebClientCapabilities({
    VideoDecoder: {
      isConfigSupported: async (cfg) => ({ supported: cfg.codec.startsWith('avc1') || cfg.codec.startsWith('av01') })
    },
    navigator: { clipboard: { readText: async () => '', writeText: async () => {} } },
    getScreenDetails: async () => ({})
  });
  assert.deepEqual(full, {
    webCodecs: true,
    h264: true,
    av1: true,
    clipboard: true,
    multiScreen: true
  });

  const minimal = await detectWebClientCapabilities({
    VideoDecoder: null,
    navigator: {},
    getScreenDetails: null
  });
  assert.deepEqual(minimal, {
    webCodecs: false,
    h264: false,
    av1: false,
    clipboard: false,
    multiScreen: false
  });
});

test('v2a server probe handles /echo with Timing-Allow-Origin and /sink up to 16 MiB without storing or reflecting identity', async () => {
  const preflight = await handleProbeRequest(
    new Request('https://probe.example/echo', { method: 'OPTIONS' }),
    { allowedOrigin: undefined }
  );
  assert.equal(preflight.status, 204);
  assert.equal(preflight.headers.get('Timing-Allow-Origin'), '*');
  assert.equal(preflight.headers.get('Access-Control-Allow-Origin'), null, 'same-origin default omits CORS');

  const echoRes = await handleProbeRequest(
    new Request('https://probe.example/echo', { method: 'GET' }),
    { allowedOrigin: undefined }
  );
  assert.equal(echoRes.status, 200);
  assert.equal(echoRes.headers.get('Timing-Allow-Origin'), '*');
  assert.equal(echoRes.headers.get('Cache-Control'), 'no-store');
  const echoBody = await echoRes.json();
  assert.deepEqual(echoBody, { schema: 'avd-linecheck-echo/v1', ok: true, status: 200 });

  const overRes = await handleProbeRequest(new Request('https://probe.example/sink', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/octet-stream',
      'Content-Length': String(MAX_SINK_BYTES + 1)
    },
    body: new Uint8Array(16)
  }), { allowedOrigin: undefined });
  assert.equal(overRes.status, 413);

  let clock = 0;
  const seenEntriesNames = [];
  const echoTiming = await probeEchoTiming('https://probe.example/echo', {
    fetchImpl: (url, init) => {
      clock += 48;
      return handleProbeRequest(new Request(url, init), { allowedOrigin: undefined });
    },
    getEntriesByName: (name) => {
      seenEntriesNames.push(name);
      return [{
        domainLookupStart: 2,
        domainLookupEnd: 11,
        connectStart: 11,
        secureConnectionStart: 21,
        connectEnd: 35,
        requestStart: 35,
        responseStart: 47
      }];
    },
    now: () => clock
  });
  assert.equal(echoTiming.status, 'reached');
  assert.equal(echoTiming.proxyIntercepted, false);
  assert.equal(echoTiming.dnsMs, 9);
  assert.equal(echoTiming.tcpMs, 24);
  assert.equal(echoTiming.tlsMs, 14);
  assert.equal(echoTiming.ttfbMs, 12);
  assert.deepEqual(seenEntriesNames, ['https://probe.example/echo']);

  // Proxy block page returning 200 HTML instead of avd-linecheck-echo/v1 is flagged as intercepted
  const intercepted = await probeEchoTiming('https://probe.example/echo', {
    fetchImpl: async () => new Response('<html>Blocked by corporate proxy</html>', { status: 200 }),
    getEntriesByName: () => [],
    now: () => 20
  });
  assert.equal(intercepted.status, 'intercepted');
  assert.equal(intercepted.proxyIntercepted, true);

  let upClock = 0;
  const upload = await measureUpload('https://probe.example/sink', {
    bytes: 524288,
    fetchImpl: (url, init) => {
      upClock += 250;
      return handleProbeRequest(new Request(url, init), { allowedOrigin: undefined });
    },
    now: () => upClock
  });
  assert.equal(upload.status, 'measured');
  assert.equal(upload.bytes, 524288);
  assert.equal(upload.durationMs, 250);
  assert.equal(upload.mbps, 16.8);
});

test('Azure Functions v3 adapter (echo/sink) normalizes headers, supports rawBody/bufferBody, and rejects plain-object POST bodies', async () => {
  const echoCtx = {};
  await echoFunction(echoCtx, {
    method: 'GET',
    headers: { 'X-Custom-Header': 'ok' }
  });
  assert.equal(echoCtx.res.status, 200);
  assert.equal(echoCtx.res.headers['timing-allow-origin'], '*');
  assert.equal(echoCtx.res.headers['access-control-allow-origin'], undefined);
  assert.deepEqual(JSON.parse(echoCtx.res.body), { schema: 'avd-linecheck-echo/v1', ok: true, status: 200 });

  const rawBodyCtx = {};
  await sinkFunction(rawBodyCtx, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    rawBody: Buffer.from('123456')
  });
  assert.equal(rawBodyCtx.res.status, 200);
  assert.deepEqual(JSON.parse(rawBodyCtx.res.body), {
    schema: 'avd-linecheck-sink/v1',
    ok: true,
    receivedBytes: 6
  });

  const bufferBodyCtx = {};
  await handleAzureFunctionRequest(bufferBodyCtx, {
    method: 'POST',
    headers: { 'content-type': 'application/octet-stream' },
    bufferBody: new Uint8Array(12),
    body: { shouldNotUse: true }
  }, '/api/sink');
  assert.equal(bufferBodyCtx.res.status, 200);
  assert.deepEqual(JSON.parse(bufferBodyCtx.res.body), {
    schema: 'avd-linecheck-sink/v1',
    ok: true,
    receivedBytes: 12
  });

  const plainObjCtx = {};
  await sinkFunction(plainObjCtx, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: { unexpected: 'object' }
  });
  assert.equal(plainObjCtx.res.status, 400);
  assert.deepEqual(JSON.parse(plainObjCtx.res.body), { ok: false, error: 'bad-request' });
  const normalizedPlainHeaders = Object.fromEntries(
    Object.entries(plainObjCtx.res.headers).map(([k, v]) => [k.toLowerCase(), v])
  );
  assert.equal(normalizedPlainHeaders['x-content-type-options'], 'nosniff');
});

test('probe.js enforces same-origin restrictions and LINECHECK_ALLOWED_ORIGIN validation', async () => {
  assert.equal(parseAllowedOrigin('https://contoso.example'), 'https://contoso.example');
  for (const bad of ['', '*', 'http://contoso.example', 'https://contoso.example/', 'https://contoso.example/sub', 'https://u:p@contoso.example']) {
    assert.equal(parseAllowedOrigin(bad), null, `must reject ${bad}`);
  }

  const crossSite = await handleProbeRequest(new Request('https://probe.example/api/sink', {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream', 'Sec-Fetch-Site': 'cross-site' },
    body: new Uint8Array(8)
  }), { allowedOrigin: undefined });
  assert.equal(crossSite.status, 400);
  assert.equal((await crossSite.json()).error, 'cross-site-disallowed');

  const badType = await handleProbeRequest(new Request('https://probe.example/api/sink', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}'
  }), { allowedOrigin: undefined });
  assert.equal(badType.status, 400);
  assert.equal((await badType.json()).error, 'unsupported-content-type');

  const withOrigin = await handleProbeRequest(new Request('https://probe.example/api/echo', {
    method: 'GET'
  }), { allowedOrigin: 'https://contoso.example' });
  assert.equal(withOrigin.status, 200);
  assert.equal(withOrigin.headers.get('Access-Control-Allow-Origin'), 'https://contoso.example');
  assert.equal(withOrigin.headers.get('Vary'), 'Origin');
  assert.equal(withOrigin.headers.get('Access-Control-Allow-Credentials'), null);

  const corsBadType = await handleProbeRequest(new Request('https://probe.example/api/sink', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}'
  }), { allowedOrigin: 'https://contoso.example' });
  assert.equal(corsBadType.status, 400);
  assert.equal((await corsBadType.json()).error, 'unsupported-content-type');
  assert.equal(corsBadType.headers.get('Access-Control-Allow-Origin'), 'https://contoso.example');
  assert.equal(corsBadType.headers.get('Vary'), 'Origin');
  assert.equal(corsBadType.headers.get('X-Content-Type-Options'), 'nosniff');

  const corsCrossSiteOk = await handleProbeRequest(new Request('https://probe.example/api/sink', {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream', 'Sec-Fetch-Site': 'cross-site' },
    body: new Uint8Array(8)
  }), { allowedOrigin: 'https://contoso.example' });
  assert.equal(corsCrossSiteOk.status, 200);
  assert.equal((await corsCrossSiteOk.json()).ok, true);
  assert.equal(corsCrossSiteOk.headers.get('Access-Control-Allow-Origin'), 'https://contoso.example');
  assert.equal(corsCrossSiteOk.headers.get('Vary'), 'Origin');
});

test('probeEchoTiming and measureUpload normalize /echo, <origin>, <origin>/api, and relative /api/* paths safely', async () => {
  assert.equal(resolveProbeEndpointUrl('https://probe.example/echo', 'echo'), 'https://probe.example/echo');
  assert.equal(resolveProbeEndpointUrl('https://probe.example', 'echo'), 'https://probe.example/api/echo');
  assert.equal(resolveProbeEndpointUrl('https://probe.example/api', 'echo'), 'https://probe.example/api/echo');
  assert.equal(resolveProbeEndpointUrl('https://probe.example/api/', 'sink'), 'https://probe.example/api/sink');
  assert.equal(
    resolveProbeEndpointUrl('/api/echo', 'echo', { baseUrl: 'https://contoso.azurestaticapps.net/linecheck/' }),
    'https://contoso.azurestaticapps.net/api/echo'
  );
  assert.equal(resolveProbeEndpointUrl('http://probe.example/echo', 'echo'), null);
  assert.equal(resolveProbeEndpointUrl('https://user@probe.example/echo', 'echo'), null);
  assert.equal(resolveProbeEndpointUrl('//probe.example/echo', 'echo', { baseUrl: 'https://contoso.azurestaticapps.net/' }), null);
  assert.equal(resolveProbeEndpointUrl('https://probe.example/other', 'echo'), null);
  assert.equal(
    resolveProbeEndpointUrl('http://localhost:7071/api/echo', 'echo', { allowLocalHttp: true }),
    'http://localhost:7071/api/echo'
  );

  for (const input of ['https://probe.example', 'https://probe.example/api', '/api/echo']) {
    const fetchedUrls = [];
    const entryNames = [];
    let clock = 0;
    const res = await probeEchoTiming(input, {
      baseUrl: 'https://probe.example/linecheck/',
      fetchImpl: (url, init) => {
        fetchedUrls.push(url);
        clock += 15;
        return handleProbeRequest(new Request(url, init), { allowedOrigin: undefined });
      },
      getEntriesByName: (name) => {
        entryNames.push(name);
        return [{ requestStart: 1, responseStart: 10 }];
      },
      now: () => clock
    });
    assert.equal(res.status, 'reached', `${input} reached`);
    assert.deepEqual(fetchedUrls, ['https://probe.example/api/echo']);
    assert.deepEqual(entryNames, ['https://probe.example/api/echo']);
  }

  for (const input of ['https://probe.example', 'https://probe.example/api', '/api/sink']) {
    const fetchedUrls = [];
    let clock = 0;
    const up = await measureUpload(input, {
      bytes: 4096,
      baseUrl: 'https://probe.example/linecheck/',
      fetchImpl: (url, init) => {
        fetchedUrls.push(url);
        clock += 100;
        return handleProbeRequest(new Request(url, init), { allowedOrigin: undefined });
      },
      now: () => clock
    });
    assert.equal(up.status, 'measured', `${input} uploaded`);
    assert.equal(up.bytes, 4096);
    assert.deepEqual(fetchedUrls, ['https://probe.example/api/sink']);
  }

  let blockedFetchCalled = false;
  const blockedEcho = await probeEchoTiming('http://insecure.example/echo', {
    fetchImpl: async () => { blockedFetchCalled = true; return new Response('{}'); }
  });
  assert.equal(blockedEcho.status, 'blocked');
  assert.equal(blockedFetchCalled, false);

  const blockedUpload = await measureUpload('https://user:pass@probe.example/api/sink', {
    fetchImpl: async () => { blockedFetchCalled = true; return new Response('{}'); }
  });
  assert.equal(blockedUpload.status, 'blocked');
  assert.equal(blockedFetchCalled, false);
});
