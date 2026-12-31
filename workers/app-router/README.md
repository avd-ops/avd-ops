# avd-ops.app Worker (`app-router`)

Routes `https://avd-ops.app/` as the unified public demo hub on static Contoso sample data (zero auth, no user data is stored by the app, zero Azure spend; Cloudflare and GitHub still handle standard infrastructure transport metadata during delivery), while `https://avd-ops.dev/` remains the project site and documentation.

## Routes

| Path | Upstream |
|---|---|
| `/` | Static demo hub (`src/hub.mjs`; supports `Accept: text/markdown`, `Vary: Accept`, and RFC 8288 `Link:` headers) |
| `/index.md` | Static demo hub Markdown companion (`src/agent.mjs`) |
| `/customizer/` | Adopter Theme Customizer (`src/customizer.mjs`; supports `Accept: text/markdown`, `Vary: Accept`, and RFC 8288 `Link:` headers) |
| `/customizer/index.md` | Adopter Theme Customizer Markdown companion (`src/agent.mjs`) |
| `/robots.txt` | RFC 9309 crawl rules with open MIT `Content-Signal` and explicit AI crawler rules |
| `/sitemap.xml` | Sitemaps 0.9 XML index of the demo hub and portal routes |
| `/llms.txt` | `llmstxt.org` directory for `avd-ops.app` linking `avd-ops.dev/llms.txt` |
| `/.well-known/agent-skills/index.json` | Agent Skills Discovery RFC v0.2.0 index with SHA-256 digest |
| `/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md` | Public-safe skill for navigating the zero-auth demo hub |
| `/.well-known/ai-catalog.json` (alias `/.well-known/ard.json`) | ARD v0.9 capability manifest (`application/ai-catalog+json`) |
| `/.well-known/workbench-deploy-manifest.json` | Tier 0 Trust Zone A/B deploy, redirect, and CSP manifest (`src/agent.mjs`) |
| `/assets/*` | `https://avd-ops.dev/assets/*` on `avd-ops.app` (preserves upstream CSP with `frame-ancestors 'none'`); `https://avd-ops.github.io/avd-toolkit/assets/*` on `workbench.avd-ops.app` (`ASSET_MINIMAL_CSP`: `default-src 'none'; script-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`, `referrer-policy: no-referrer`) |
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

## Test and deploy

Run unit tests locally with Node:

```bash
node --test workers/app-router/test/router.test.mjs
```

### Automated deploy (GitHub Actions)

`.github/workflows/deploy-app-router.yml` runs the unit tests and deploys `avd-ops-app` on every push to `main` touching `workers/app-router/**` (or via `workflow_dispatch`). To enable deploys on this repo or a fork, configure two secrets at the repository level or in the `cloudflare-app-router` GitHub environment:

- `CLOUDFLARE_API_TOKEN` — created from Cloudflare's **Edit Cloudflare Workers** template, scoped to the `avd-ops.app` zone (or your fork's zone).
- `CLOUDFLARE_ACCOUNT_ID` — your Cloudflare account ID.

Forks without those secrets stay green: the workflow runs the unit tests and cleanly skips the deploy step on pushes (while failing fast on manual `workflow_dispatch`).

### Manual local fallback

Only if you need to run a deploy directly from a local machine authenticated with Wrangler:

```bash
npx wrangler deploy --config workers/app-router/wrangler.jsonc
```
