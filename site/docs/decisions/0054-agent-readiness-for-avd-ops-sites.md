---
title: "0054. Align avd-ops.dev and avd-ops.app with Cloudflare Agent Readiness (Tier 1)"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0054-agent-readiness-for-avd-ops-sites.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0054-agent-readiness-for-avd-ops-sites.md
---

# 0054. Align avd-ops.dev and avd-ops.app with Cloudflare Agent Readiness (Tier 1)

Align avd-ops.dev and avd-ops.app with Tier 1 of Cloudflare Agent Readiness using an open MIT crawl policy, static Markdown companions, discovery manifests, and Worker content negotiation.

## Context and Problem Statement

Live isitagentready.com scans scored both avd-ops.dev and avd-ops.app at Level 0/5 due to missing robots.txt rules, sitemaps, Markdown negotiation, Link headers, and discovery manifests.

Cloudflare's [Agent Readiness framework](https://blog.cloudflare.com/agent-readiness/) (`isitagentready.com`) evaluates sites across Discoverability, Content Accessibility, Bot Access Control, Protocol Discovery, and Commerce (ignored for non-commerce sites). Baseline scans run on 2026-12-21 via `https://isitagentready.com/mcp` (`scan_site`) reported:

- **`https://avd-ops.dev` (`content` profile):** Level **0/5** — `robots.txt` (`404`), `sitemap.xml` (`404`), HTTP `Link:` headers (none; GitHub Pages grey-clouded), `dnsAid` (none), `Accept: text/markdown` negotiation (none), AI bot rules (missing), and `Content-Signal` (missing). In addition, `site/llms.txt` was copied verbatim from repo-root `llms.txt`, so its relative links pointed to `docs/knowledge/*.md` (`404` on the live site).
- **`https://avd-ops.app` (`all` profile):** Level **0/5** — `robots.txt` returned `200`, but contained *only* Cloudflare's Managed Content Signals comment preamble with zero `User-agent:` directives because `workers/app-router/src/routes.mjs` returned `404`. `sitemap.xml`, `Link:` headers, `Accept: text/markdown`, AI bot rules, `Content-Signal`, `api-catalog`, `agent-skills`, `ai-catalog.json`, `mcpServerCard`, `a2aAgentCard`, and `webMcp` all failed.

Both zones already use Cloudflare authoritative DNS, while `avd-ops.dev` serves directly from GitHub Pages (grey-cloud) and `avd-ops.app` serves through the `workers/app-router` Cloudflare Worker (orange-cloud) per [decision 0018](0018-split-project-site-and-public-demo-domains.md). How should both sites align with Agent Readiness without adding unnecessary protocols, backend state, or paid services?

## Considered Options

Three scope tiers were weighed alongside three edge-routing options for avd-ops.dev.

**Scope tiers:**

- **Tier 0 (core only):** `robots.txt`, `sitemap.xml`, AI bot rules, `Content-Signal`, `Link:` headers, `Accept: text/markdown`, and fixed `llms.txt`. Minimal, but misses Agent Skills discovery, ARD manifests, and browser WebMCP tools on the interactive hub.
- **Tier 1 (chosen):** Tier 0 plus `llms-full.txt`, static `.md` companions for `avd-ops.dev` pages, `/.well-known/agent-skills/index.json` (RFC v0.2.0 with SHA-256 digests), `/.well-known/ai-catalog.json` (ARD v0.9), and read-only WebMCP browser tools on `avd-ops.app` (`/`, `/customizer/`). Zero backend state, zero fake endpoints.
- **Tier 2 (Tier 1 + live MCP/API/Search):** Adds a stateless `/mcp` endpoint, SEP-2127 server card, RFC 9727 `api-catalog`, and `/.well-known/search`. Deferred until a real query API justifies maintaining an MCP transport.

**`avd-ops.dev` edge strategy:**

- **Keep grey-cloud GitHub Pages only:** Cannot emit custom HTTP `Link:` headers or `Accept: text/markdown` negotiation.
- **Add a second Cloudflare Worker for `avd-ops.dev`:** Doubles Worker maintenance for a static site.
- **Generate all static files in `site/` plus document Cloudflare free-tier proxy settings (chosen):** Keeps `avd-ops.dev` static and testable in GitHub Pages CI while unlocking `Link:` headers and Markdown for Agents through zero-code Cloudflare edge settings.

## Decision Outcome

Chosen option: Tier 1 agent readiness with an open MIT crawl policy, static site artifacts, Worker negotiation on avd-ops.app, and documented Cloudflare free-tier edge steps for avd-ops.dev.

Why: `avd-ops` is an MIT-licensed community research project built to be read, audited, and forked by humans and AI agents alike. Publishing accurate machine-readable representations and explicit open permissions maximizes usefulness without introducing auth, commerce, or stubbed endpoints.

1. **Open MIT crawl and Content-Signal policy:** Both `avd-ops.dev/robots.txt` and `avd-ops.app/robots.txt` declare `Content-Signal: ai-train=yes, search=yes, ai-input=yes` and explicit `Allow: /` rules for `User-agent: *`, AI search crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Amzn-SearchBot`, `DuckAssistBot`, `Meta-WebIndexer`), and AI training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`, `Applebot-Extended`, `CCBot`, `Bytespider`, `Amazonbot`), plus `Sitemap:` and `Agentmap:` directives.
2. **`avd-ops.dev` static artifacts (generated in CI and Pages):**
   - `scripts/site/build-docs.mjs` emits a companion `.md` file alongside every published HTML docs page (with relative `.md` links and GitHub links for unpublished repo files) and adds `<link rel="alternate" type="text/markdown" href="...">` in `<head>`.
   - `scripts/site/build-agent-readiness.mjs` generates `site/robots.txt`, `site/sitemap.xml`, `site/index.md`, two public-safe skills under `site/.well-known/agent-skills/`, `site/.well-known/agent-skills/index.json` (RFC v0.2.0 with exact `sha256:` digests), and `site/.well-known/ai-catalog.json` (ARD v0.9).
   - `scripts/site/build-llms.mjs` keeps repo-root `llms.txt` intact for KB validation while rewriting `site/llms.txt` so published docs point to live `https://avd-ops.dev/docs/*.md` URLs and repo-only KB files point to `https://github.com/avd-ops/avd-ops/blob/main/...`, and concatenates `site/index.md` plus `site/docs/**/*.md` into `site/llms-full.txt`.
   - `scripts/site/shell.mjs` adds relative `<link rel="describedby" href="${up}llms.txt" type="text/plain">` and `<link rel="ai-catalog" href="${up}.well-known/ai-catalog.json" type="application/ai-catalog+json">` to every page.
3. **`avd-ops.app` Cloudflare Worker (`workers/app-router/`):**
   - Serves `/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/index.md`, `/customizer/index.md`, `/.well-known/agent-skills/index.json`, `/.well-known/agent-skills/avd-ops-demo-hub/SKILL.md`, `/.well-known/ai-catalog.json`, and `/.well-known/ard.json`.
   - Negotiates `Accept: text/markdown` on `/` and `/customizer/` with `Content-Type: text/markdown; charset=utf-8`, `Vary: Accept`, and RFC 8288 `Link:` headers on both HTML and Markdown responses.
   - Loads `site/assets/webmcp.js` (zero network calls, `window.toolManager` with `document.modelContext` fallback) on the hub and customizer to expose read-only demo discovery and adopter theme CSS generation tools. `avd-ops.dev` stays pure Brand v3 and does not load `webmcp.js`.
4. **Deliberately excluded protocols:** Neither site fakes OAuth/OIDC discovery, `auth.md`, `x402`/`MPP`/`UCP`/`ACP`/`AP2` commerce, Web Bot Auth outbound signing, A2A Agent Cards, or unbacked MCP endpoints.

### Consequences

- Good, because agents stop hitting `404` links in `avd-ops.dev/llms.txt` and can consume clean Markdown companions or `llms-full.txt` instead of shell-wrapped HTML.
- Good, because `avd-ops.app` passes discoverability, content negotiation, bot access control, Agent Skills, ARD, and WebMCP checks directly from the Worker with zero backend state.
- Good, because every generated artifact is deterministically verified in CI (`--check`, `check-llms-route.mjs`, `tests/agent-readiness.test.mjs`, and `workers/app-router/test/router.test.mjs`).
- Bad, because `avd-ops.dev` still requires one-time manual Cloudflare dashboard changes (below) before HTTP `Link:` headers and `Accept: text/markdown` negotiation go live on the origin.
- Bad, because `avd-ops.app` still requires one-time repository secrets (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`) for automated `.github/workflows/deploy-app-router.yml` deploys and a one-time review of Cloudflare's Managed `robots.txt` toggle.

## Manual Cloudflare Edge Checklist (Owner-Gated)

All Cloudflare edge steps are now applied and verified on both zones; this section remains as the reproducible reference for forks and disaster recovery.

On `avd-ops.dev` (Cloudflare **Free Website** plan), built-in `content_converter` (Markdown for Agents) is not editable (`"editable": false`). Instead, Free-tier **Transform Rules** rewrite `Accept: text/markdown` requests directly to the static Markdown companions published from `site/` at `$0`.

### 1. Cloudflare proxy and Free-tier Transform Rules on `avd-ops.dev`

1. In Cloudflare DNS for `avd-ops.dev`, set **SSL/TLS encryption mode** to **Full (strict)**, then switch the 4 `@` `A`, 4 `@` `AAAA`, and `www` `CNAME` GitHub Pages records from **DNS only (grey cloud)** to **Proxied (orange cloud)**. Keep the `_github-pages-challenge-avd-ops` `TXT` record DNS-only.
2. Add three **URL Rewrite Rules** (`http_request_transform`) to serve native static Markdown companions whenever `Accept` requests `text/markdown` (excluding `text/markdown;q=0`):
   - Homepage (`/` or `/index.html`) -> `/index.md`
   - Docs pages (`/docs/*.html`, excluding `/docs/graph.html`) -> `concat(substring(http.request.uri.path, 0, -5), ".md")`
   - Docs section indexes (`/docs/repos/` or `/docs/decisions/`) -> `concat(http.request.uri.path, "index.md")`
3. Add four **Response Header Transform Rules** (`http_response_headers_transform`):
   - `/`, `/index.html`, `/index.md`: set `Link` to `</llms.txt>; rel="describedby"; type="text/plain", </.well-known/ai-catalog.json>; rel="ai-catalog"; type="application/ai-catalog+json", </index.md>; rel="alternate"; type="text/markdown"` and `Vary: Accept`.
   - `/docs/*`: set `Vary: Accept`.
   - `/.well-known/ai-catalog.json`: set `Content-Type: application/ai-catalog+json; charset=utf-8` and `Access-Control-Allow-Origin: *`.
   - `/.well-known/agent-skills/*`: set `Access-Control-Allow-Origin: *`.

### 2. Deploy `workers/app-router` and check Managed `robots.txt` on `avd-ops.app`

1. Automated deploys run via `.github/workflows/deploy-app-router.yml` whenever `workers/app-router/**` changes on `main` (or via `workflow_dispatch`). Set `CLOUDFLARE_API_TOKEN` (Cloudflare's **Edit Cloudflare Workers** template scoped to `avd-ops.app`) and `CLOUDFLARE_ACCOUNT_ID` in repository secrets or the `cloudflare-app-router` GitHub environment. As a manual local fallback from a terminal authenticated with Wrangler:
   ```powershell
   git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops 2>$null; Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only; npx wrangler deploy --config workers/app-router/wrangler.jsonc
   ```
2. In Cloudflare **AI Crawl Control** for `avd-ops.app`, confirm **Managed `robots.txt`** does not overwrite or prepend conflicting directives to the Worker's `200 OK` `/robots.txt`.
3. Verify `https://avd-ops.app/robots.txt` starts with `User-agent: *` and includes `Content-Signal: ai-train=yes, search=yes, ai-input=yes`, `Sitemap:`, and `Agentmap:`.

### 3. Re-scan both sites

Run `https://isitagentready.com/` (or call `POST https://isitagentready.com/api/scan`) against:

- `https://avd-ops.dev` (`content` and `all` profiles)
- `https://avd-ops.app` (`all` profile)

## Implementation Lessons

Live verification reached Level 5/5 (content) and Level 4/5 (all) on avd-ops.dev and Level 4/5 (all) on avd-ops.app using Cloudflare Free-plan Transform Rules.

- **GitHub Pages excludes `.well-known/` by default:** `actions/upload-pages-artifact@v5` passes `--exclude=.[^/]*` to `tar` unless `include-hidden-files: true` is set. After PR 318 merged, `/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/llms-full.txt`, `/index.md`, and `/docs/*.md` all served `200 OK`, while `/.well-known/ai-catalog.json` and `/.well-known/agent-skills/index.json` returned `404`. PR 320 added `include-hidden-files: true` (guarded by `tests/agent-readiness.test.mjs`), resolving the exclusion while keeping `.git` and `.github` excluded.
- **Free-plan Transform Rules replace paid/gated Markdown for Agents:** On `avd-ops.dev` (`Free Website` plan), `content_converter` is not editable (`"editable": false`). Rewriting `Accept: text/markdown` requests directly to static `site/index.md` and `site/docs/**/*.md` files via `http_request_transform` plus setting `Link`, `Vary: Accept`, `Content-Type: application/ai-catalog+json; charset=utf-8`, and `Access-Control-Allow-Origin: *` via `http_response_headers_transform` passes `markdownNegotiation`, `linkHeaders`, `agentSkills`, and `ard` at `$0`.
- **Clean `robots.txt` on both proxied zones:** Once `workers/app-router` served `200 OK` on `avd-ops.app/robots.txt` and `avd-ops.dev` served static `site/robots.txt` behind Cloudflare proxy, neither zone showed a prepended Managed `robots.txt` comment preamble.
- **Automated monorepo-subdirectory Worker deploy:** `.github/workflows/deploy-app-router.yml` uses SHA-pinned `cloudflare/wrangler-action` with `workingDirectory: workers/app-router`, runs `node --test workers/app-router/test/router.test.mjs` before deploying, and uses a secret-presence guard (`env:` bindings, no `${{ ... }}` interpolation in `run:`) so forks without `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` skip deploys cleanly instead of failing CI.
- **Final verified live `isitagentready.com/mcp` scores (2026-12-21):**
  - `https://avd-ops.dev` (`content`): **Level 0/5 -> Level 5/5 (Agent-Native)** (`robotsTxt`, `sitemap`, `linkHeaders`, `markdownNegotiation`, `robotsTxtAiRules`, `contentSignals` all passing; 14 signals).
  - `https://avd-ops.dev` (`all`): **Level 0/5 -> Level 4/5 (Agent-Integrated)** (adds `agentSkills` v0.2.0 with 2 skills and `ard` v0.9 with 3 valid entries).
  - `https://avd-ops.app` (`all`): **Level 0/5 -> Level 4/5 (Agent-Integrated)** (adds `agentSkills` v0.2.0, `webMcp` imperative API with 2 tools, and `ard` v0.9 with 3 valid entries).

## More Information

Live scan evidence, protocol specifications, and related repository decisions.

- [Cloudflare Blog: Introducing the Agent Readiness score](https://blog.cloudflare.com/agent-readiness/)
- [Agent Readiness Scanner (`isitagentready.com`)](https://isitagentready.com/)
- [Agent Skills Discovery RFC v0.2.0](https://github.com/cloudflare/agent-skills-discovery-rfc)
- [Agentic Resource Discovery (`ai-catalog.json`)](https://agenticresourcediscovery.org/)
- [Content Signals](https://contentsignals.org/)
- [WebMCP](https://webmachinelearning.github.io/webmcp/)
- [Decision 0018: Split project site (avd-ops.dev) and public demo hub (avd-ops.app)](0018-split-project-site-and-public-demo-domains.md)
- `workers/app-router/` — Worker source, Wrangler config, and unit tests
- **PR 4b Workbench cutover manifest (`2026-12-27`):** Following live verification and explicit owner sign-off waiving the `48 h` soak timer, `/.well-known/workbench-deploy-manifest.json` (`renderWorkbenchDeployManifestJson()`) now sets `soakRedirects: []`, records permanent `301` redirects for `/assistant/*`, `/deploy/*`, `/assess/*`, and `/status/*` under `permanentRedirects`, and lists all six Zone A route patterns under `cspProfiles.zoneA.routes` (`form-action 'none'`). `PORTAL_ROUTES`, `sitemap.xml`, `llms.txt`, `ai-catalog.json`, `hub.mjs`, `customizer.mjs`, `shell.mjs`, `repos.json`, and `webmcp.js` now consolidate to the 5 standalone/root portals (`/workbench/`, `/interrogate/`, `/benchmark/`, `/linecheck/`, `/customizer/`) ([Decision 0055](0055-avd-workbench-single-pane-of-glass.md)).
- **Agent Plugins 1.0 bundle on `WS2` (`2026-12-28`):** Adds `.github/plugin/marketplace.json` (`"source": "."`, `"strict": false`, downward `./site/.well-known/agent-skills/*` paths with zero `..` traversal), `plugins/avd-ops/plugin.json` (omitting `plugin.schema.json` to allow `skills` and `"mcpServers": "mcp.json"` with zero duplicate `SKILL.md` sources), and `plugins/avd-ops/mcp.json` matching `templates/mcp/avd-admin.mcp.example.json` 1:1 across the read-only 3-server stdio triad (`azure-mcp`, `avd-estate-rag`, and `avd-swarm-mcp --egress-mode redacted` with server-side `isPerson: false` and zero autonomous Azure writes; see [AI-ready AVD toolkit](../getting-started/ai-ready-toolkit.md)).
