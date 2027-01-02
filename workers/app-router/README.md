# avd-ops.app Worker (`app-router`)

Routes `https://avd-ops.app/` as the unified public demo hub on static Contoso sample data (zero auth, no user data is stored by the app, zero Azure spend; Cloudflare and GitHub still handle standard infrastructure transport metadata during delivery), while `https://avd-ops.dev/` remains the project site and documentation.

## Routes

| Path | Upstream |
|---|---|
| `/` | Static demo hub (`src/hub.mjs`; strict `HUB_CSP` with no `'unsafe-inline'` or `data:`; supports `Accept: text/markdown`, `Vary: Accept`, and RFC 8288 `Link:` headers) |
| `/index.md` | Static demo hub Markdown companion (`src/agent.mjs`) |
| `/customizer/` | Adopter Theme Customizer (`src/customizer.mjs`; `HUB_CUSTOMIZER_CSP` allowing `style-src 'self' 'unsafe-inline'` and `img-src 'self' data:` for local preview; supports `Accept: text/markdown`, `Vary: Accept`, and RFC 8288 `Link:` headers) |
| `/customizer/index.md` | Adopter Theme Customizer Markdown companion (`src/agent.mjs`) |
| `/robots.txt` | RFC 9309 crawl rules with open MIT `Content-Signal` and explicit AI crawler rules |
| `/sitemap.xml` | Sitemaps 0.9 XML index of the demo hub and portal routes |
| `/llms.txt` | `llmstxt.org` directory for `avd-ops.app` linking `avd-ops.dev/llms.txt` |
| `/.well-known/agent-skills/index.json` | Agent Skills Discovery RFC v0.2.0 index with SHA-256 digest |
| `/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md` | Public-safe skill for navigating the zero-auth demo hub |
| `/.well-known/ai-catalog.json` (alias `/.well-known/ard.json`) | ARD v0.9 capability manifest (`application/ai-catalog+json`) |
| `/.well-known/workbench-deploy-manifest.json` | Tier 0 Trust Zone A/B deploy, redirect, and CSP manifest (`src/agent.mjs`) |
| `/assets/*` | `https://avd-ops.dev/assets/*` on `avd-ops.app` (preserves upstream CSP with `frame-ancestors 'none'`, falling back to `ASSET_MINIMAL_CSP` when upstream omits HTTP CSP); `https://avd-ops.github.io/avd-toolkit/assets/*` on `workbench.avd-ops.app` (`ASSET_MINIMAL_CSP`: `default-src 'none'; script-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`, `referrer-policy: no-referrer`) |
| `/inspect-assets/*` | `https://avd-ops.github.io/avd-inspect/assets/*` on `avd-ops.app` (`ASSET_MINIMAL_CSP`, `referrer-policy: no-referrer`) |
| `/toolkit-assets/*` | `https://avd-ops.github.io/avd-toolkit/assets/*` on `avd-ops.app` (`ASSET_MINIMAL_CSP`, `referrer-policy: no-referrer`) |
| `/deploy/*` | `https://avd-ops.dev/deploy/*` (Zone A `DEPLOY_CSP`) |
| `/assess/*` | `https://avd-ops.github.io/avd-inspect/portal/*` (Zone A `DEPLOY_CSP`; rewrites `../assets/` HTML tag refs to `/inspect-assets/`) |
| `/status/*` | `https://avd-ops.github.io/avd-inspect/status/*` (Zone A `DEPLOY_CSP`; rewrites `../assets/` HTML tag refs to `/inspect-assets/`) |
| `/intake/*` | `https://avd-ops.github.io/avd-inspect/interrogate/*` (`INTAKE_CSP`; rewrites `../assets/` HTML tag refs to `/inspect-assets/` on `200 text/html`; permanent `301` from `/interrogate/*` on both `avd-ops.app` and `workbench.avd-ops.app`) |
| `/benchmark/*` | `https://avd-ops.github.io/avd-toolkit/benchmark/*` (`BENCHMARK_CSP`; rewrites `../assets/` HTML tag refs to `/toolkit-assets/` on `200 text/html`) |
| `/linecheck/*` | `https://avd-ops.dev/linecheck/*` |
| `https://workbench.avd-ops.app/*` | `https://avd-ops.github.io/avd-toolkit/workbench/*` (Zone B `WORKBENCH_CSP` Level 3 on core shell; `/deploy/*`, `/assess/*`, `/status/*` 301-redirect to `https://avd-ops.app/...` with Zone A `DEPLOY_CSP`) |
| `/workbench/*` | Permanent `301` redirect to `https://workbench.avd-ops.app/*` (`/workbench/{deploy,assess,status}/*` redirect `301` to `/{deploy,assess,status}/*` with Zone A `DEPLOY_CSP` preserved) |
| `/assistant/*` | Permanent `301` redirect to `https://workbench.avd-ops.app/*` |
| `/privacy`, `/privacy/`, `/privacy.html` | Permanent `301` redirect to `https://avd-ops.dev/privacy.html` |
| `/legal`, `/legal/`, `/legal.html` | Permanent `301` redirect to `https://avd-ops.dev/legal.html` |
| `/migrate/*` | Redirects to Decision `0034` (`https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html`) |

Requests with unsafe raw paths (percent-encoded route-control prefixes `/workbench`, `/assess`, `/status`, `/deploy`, double-encoding `%25`, `%00`, backslashes, `..`, or malformed `%ZZ`) fail closed before routing with `HTTP 400`, `Cache-Control: no-store`, and Zone A `DEPLOY_CSP`.

Proxied CSS/JS/MJS subresources (`.css`, `.js`, `.mjs` and `text/css`/`*javascript` responses) return `Cache-Control: public, max-age=0, must-revalidate`, strip `Expires`, forward `If-None-Match` and `If-Modified-Since` for `304` revalidation, and set `cf.cacheTtlByStatus['200-299'] = 0` so 4-hour browser cache and edge-cache TTLs cannot cause SRI skew after deploys.

Error responses (`>= 400`) on asset routes (`/assets/*`, `/inspect-assets/*`, `/toolkit-assets/*`) and CSS/JS/MJS subresources set `Cache-Control: no-store`, strip `ETag` and `Expires`, and pass `cf.cacheTtlByStatus['400-599'] = 0` so transient `404`s are not cached.

## Security, Caching & Amplification Controls (`ECO-M04`)

- **Workers plan tier and amplification posture:** `avd-ops-app` runs on the Cloudflare Workers Free tier (`100,000` requests/day hard cap, zero paid overage) fronting static GitHub Pages origins (`100 GB/mo` soft bandwidth guideline). Accepted-risk threshold: sustained traffic below `50,000` requests/day needs no Worker-side state or external rate limiter; if sustained probing approaches the daily cap or GitHub Pages soft bandwidth limit, enable a Cloudflare Dashboard WAF rate-limit rule on `avd-ops.app/*` and `workbench.avd-ops.app/*` (without adding stateful Durable Objects or KV).
- **`max-age=0` SRI skew trade-off:** Revalidating `.css`/`.js`/`.mjs` responses (`max-age=0, must-revalidate` + `cf.cacheTtlByStatus['200-299'] = 0` + forwarded `If-None-Match` / `If-Modified-Since`) prevents SRI hash mismatches after deploys at the cost of extra conditional `304` hits to upstream Pages. Keep this trade-off while Free-tier headroom holds; revisit immutable hashed asset filenames if traffic scales.
- **Absent-CSP fallback split:** Direct `/assets/*` responses fall back to `ASSET_MINIMAL_CSP` (`script-src 'none'`, `object-src 'none'`, `base-uri 'none'`, `form-action 'none'`, `frame-ancestors 'none'`) when upstream omits an HTTP CSP header. `/linecheck/*` intentionally keeps the `"frame-ancestors 'none'"` fallback because `site/linecheck/index.html` is served by GitHub Pages (no HTTP CSP header) and enforces its full `script-src 'self'` and Microsoft probe `connect-src` allowlist via `<meta http-equiv="Content-Security-Policy">`.
- **Upstream redirect and CORS hygiene:** Proxied fetches set `redirect: 'manual'`. Only a same-upstream HTTPS trailing-slash redirect for a non-slash request path is rewritten back to the Worker origin (`cache-control: no-store` with the route's security headers); all other upstream `3xx` responses (cross-origin, arbitrary paths, protocol downgrades, or missing/invalid `Location`) fail closed with `502 Bad Gateway` (`304 Not Modified` passes through untouched). Upstream `Access-Control-*` headers are stripped on proxied responses; only Worker-generated discovery routes (`/.well-known/*`) emit `access-control-allow-origin: *`.
- **WebMCP and agent-skills integrity boundary:** `agent.mjs` computes `sha256:` dynamically at runtime for transport integrity against the live `SKILL.md` body, not against repository tampering. Integrity against tampering relies on `main`-only protected deployments (`cloudflare-app-router` environment) and CI tests (`tests/webmcp.test.mjs`) asserting zero DOM/eval/network sinks in `site/assets/webmcp.js`, valid digest calculation, and exact tool-list parity between `renderDemoHubSkillMd()` and `registerAvdOpsWebMcpTools()`.

## Test and deploy

Run unit tests locally with Node:

```bash
node --test workers/app-router/test/router.test.mjs
```

### Automated deploy (GitHub Actions)

`.github/workflows/deploy-app-router.yml` runs the unit tests and deploys `avd-ops-app` on every push to `main` touching `workers/app-router/**` (or via `workflow_dispatch`). To enable deploys on this repo or a fork, configure two secrets in the `main`-only `cloudflare-app-router` GitHub environment (rather than repository-level secrets):

- `CLOUDFLARE_API_TOKEN` — created from Cloudflare's **Edit Cloudflare Workers** template, scoped to the `avd-ops.app` zone (covering `avd-ops.app` and `workbench.avd-ops.app`).
- `CLOUDFLARE_ACCOUNT_ID` — your Cloudflare account ID.

Forks without those secrets stay green: the workflow runs the unit tests and cleanly skips the deploy step on pushes (while failing fast on manual `workflow_dispatch`).

### Manual local fallback

Only if you need to run a deploy directly from a local machine authenticated with Wrangler:

```bash
npx wrangler deploy --config workers/app-router/wrangler.jsonc
```
