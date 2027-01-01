import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';
import { renderSiteLlmsTxt, renderSiteLlmsFullTxt } from './build-llms.mjs';
import { getSiteOrigins } from './origin.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const site = resolve(root, 'site');
const { siteOrigin } = getSiteOrigins();
const expectedLlms = renderSiteLlmsTxt();
const expectedFull = renderSiteLlmsFullTxt();

const LLMS_ROUTES = {
  '/llms.txt': 'llms.txt',
  '/llms-full.txt': 'llms-full.txt',
};

const server = createServer((request, response) => {
  const filename = request.url && Object.hasOwn(LLMS_ROUTES, request.url) ? LLMS_ROUTES[request.url] : null;
  if (filename) {
    response.writeHead(200, { 'content-type': 'text/plain; charset=utf-8' });
    response.end(readFileSync(resolve(site, filename)));
    return;
  }
  response.writeHead(404).end();
});

server.listen(0, '127.0.0.1');
await once(server, 'listening');
try {
  const { port } = server.address();

  const llmsRes = await fetch(`http://127.0.0.1:${port}/llms.txt`);
  const llmsBody = await llmsRes.text();
  assert.equal(llmsRes.status, 200, 'GET /llms.txt should return 200');
  assert.equal(llmsBody, expectedLlms, 'GET /llms.txt should match renderSiteLlmsTxt()');
  assert.match(llmsBody, /^# /, '/llms.txt should start with H1');
  assert.ok(llmsBody.includes(`Base URL: ${siteOrigin}/`), '/llms.txt should declare Base URL');
  assert.ok(!/\]\(docs\/knowledge\//.test(llmsBody), '/llms.txt should not leave raw docs/knowledge/ links');

  const escapedOrigin = siteOrigin.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const urlRe = new RegExp(`\\]\\((${escapedOrigin}\\/[^)\\s]+)\\)`, 'g');
  for (const [, url] of llmsBody.matchAll(urlRe)) {
    const pathname = new URL(url).pathname.replace(/^\//, '');
    const target = resolve(site, pathname || 'index.html');
    assert.ok(existsSync(target), `site/llms.txt URL ${url} must map to existing site/${pathname}`);
  }

  const fullRes = await fetch(`http://127.0.0.1:${port}/llms-full.txt`);
  const fullBody = await fullRes.text();
  assert.equal(fullRes.status, 200, 'GET /llms-full.txt should return 200');
  assert.equal(fullBody, expectedFull, 'GET /llms-full.txt should match renderSiteLlmsFullTxt()');
  assert.ok(fullBody.length > llmsBody.length, '/llms-full.txt should contain full published docs');

  console.log('OK');
} finally {
  server.close();
  await once(server, 'close');
}
