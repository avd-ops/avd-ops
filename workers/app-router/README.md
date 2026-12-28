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
| `/assets/*` | `https://avd-ops.dev/assets/*` |
| `/deploy/*` | `https://avd-ops.dev/deploy/*` |
| `/assess/*` | `https://avd-ops.github.io/avd-current-state/portal/*` |
| `/interrogate/*` | `https://avd-ops.github.io/avd-current-state/interrogate/*` |
| `/privacy`, `/privacy/`, `/privacy.html` | Permanent `301` redirect to `https://avd-ops.dev/privacy.html` |
| `/legal`, `/legal/`, `/legal.html` | Permanent `301` redirect to `https://avd-ops.dev/legal.html` |
| `/migrate/*` | Redirects to Decision `0034` (`https://avd-ops.dev/docs/decisions/0034-consolidate-control-planes-and-park-layers.html`) |
| `/status/*` | `https://avd-ops.github.io/avd-current-state/status/*` |
| `/benchmark/*` | `https://avd-ops.github.io/avd-benchmark/portal/*` |
| `/linecheck/*` | `https://avd-ops.dev/linecheck/*` |
| `/workbench/*` | `https://avd-ops.github.io/avd-swarm/*` |
| `/assistant/*` | Temporary `302` redirect to `/workbench/*` |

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
