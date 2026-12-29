---
title: "0080. Adopter Azure, Entra, and GitHub-only hosting boundary"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0080-adopter-azure-github-only-boundary.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0080-adopter-azure-github-only-boundary.md
---

# 0080. Adopter Azure, Entra, and GitHub-only hosting boundary

Keep Cloudflare strictly for maintainer-hosted public demos while ensuring every adopter portal, template, script, and workflow runs on Azure, Microsoft Entra ID, and GitHub only.

## Context and Problem Statement

Adopters cloning avd-ops previously encountered a Cloudflare probe Worker, a Worker-only theme customizer, and hardcoded avd-ops.dev and avd-ops.app links.

Under [Decision 0018](0018-split-project-site-and-public-demo-domains.md) and [Decision 0054](0054-agent-readiness-for-avd-ops-sites.md), the maintainer-operated public sites (`avd-ops.dev` and `avd-ops.app`) use Cloudflare DNS, Transform Rules, and `workers/app-router/`. Over time, three adopter-facing friction points crept in:

- `workers/linecheck-probe/` assumed an adopter deploying the optional Linecheck echo/sink probe would provision a Cloudflare Worker account.
- The adopter theme customizer (`/customizer/`) was served dynamically by `workers/app-router/` rather than as a static page in `site/`, and `site/assets/theme.js` injected an inline `<style>` tag incompatible with strict `style-src 'self'` headers.
- Build and shell scripts hardcoded `https://avd-ops.dev` and `https://avd-ops.app` origins without an explicit validated override for self-hosted Azure Static Web Apps or GitHub Pages clones.

How should `avd-ops` separate maintainer demo infrastructure from adopter self-hosting so adopters never require any account outside Azure, Microsoft Entra ID, and GitHub?

## Considered Options

Three hosting boundary options were evaluated across maintainer demo operations, adopter self-hosting friction, and external account dependencies.

- **Option 1 -- Require adopters to provision Cloudflare accounts for optional probe and customizer parity:** Keeps existing Worker code untouched, but forces enterprise and lab adopters into an extra vendor account and billing plane outside Azure and GitHub.
- **Option 2 -- Retire Cloudflare from maintainer public demos as well:** Eliminates `workers/app-router/` completely, but breaks the unified `avd-ops.app` demo hub and Tier 1 Agent Readiness negotiation established in [Decision 0018](0018-split-project-site-and-public-demo-domains.md) and [Decision 0054](0054-agent-readiness-for-avd-ops-sites.md).
- **Option 3 -- Strict maintainer-vs-adopter hosting split (chosen):** Retain Cloudflare strictly for maintainer-hosted `avd-ops.dev` and `avd-ops.app` public demos while delivering 100% Azure, Entra, and GitHub-only parity across all adopter portals, templates, scripts, and CI guardrails.

## Decision Outcome

Chosen option: "Option 3 -- Strict maintainer-vs-adopter hosting split", keeping adopter paths Azure, Entra, and GitHub only.

Why: Adopters should be able to fork, build, brand, and deploy every `avd-ops` portal and optional backend using only their existing GitHub repository and Azure subscription, verified by automated CI tests on every pull request.

1. **Retire `workers/linecheck-probe/` in favor of an optional Azure SWA managed Function (`templates/azure-static-pages/api/`):** Delete `workers/linecheck-probe/` and provide a zero-dependency Node 22 Azure Functions template (`echo` and `sink`, opt-in via `vars.SWA_ENABLE_LINECHECK_API == 'true'`). The probe emits security headers (`Timing-Allow-Origin: *`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Strict-Transport-Security: max-age=31536000`) on all responses, omits CORS headers by default (same-origin on SWA, rejecting `Sec-Fetch-Site: cross-site` and non-`application/octet-stream` `/sink` payloads), validates optional `LINECHECK_ALLOWED_ORIGIN` strictly (`https:` origin only, `Vary: Origin`, never credentials), and disables Application Insights live metrics, dependency tracking, and performance counters in `host.json`. `site/linecheck/engine.js` replaces legacy `linecheck.avd-ops.dev` parser fallbacks with `https://localhost/` and resolves `/echo`, `<origin>`, and `<origin>/api` probe URLs cleanly.
2. **Full Azure Static Web Apps parity (`templates/azure-static-pages/`):** Add `staticwebapp.config.json` (`apiRuntime: "node:22"`, `trailingSlash: "always"`, strict per-route CSPs ordering `/linecheck/steps` before `/linecheck/*` and `connect-src 'none'` on `/deploy`, `frame-ancestors 'none'`, zero header-setting rules on `/api/*`). Harden `deploy-pages-swa.yml` with SHA-pinned `actions/setup-node` and `Azure/static-web-apps-deploy`, offline archive generation via `scripts/deploy/build-offline-archive.mjs`, OIDC token masking, and `skip_api_build: true`. Document SWA Free quotas, Azure Functions Consumption shared free grants, App Insights billing caveats, and single-tenant Entra ID guidance (preferring Azure Container Apps Easy Auth or SWA Standard custom `openIdIssuer` over SWA Free `/.auth/login/aad`).
3. **Standalone static customizer and self-hosted origin independence:** Ship `site/customizer/index.html` with strict CSP and no inline scripts or styles while keeping `site/index.html`, `site/design/index.html`, and templates pure Brand v3. Update `site/assets/theme.js` to apply adopter tokens through CSP-safe CSSOM (`document.documentElement.style.setProperty`) on non-`avd-ops.dev` origins only. Add `parseHttpsOrigin` in `scripts/site/origin.mjs` so `AVD_OPS_SITE_ORIGIN` and `AVD_OPS_APP_ORIGIN` allow self-hosted builds to rewrite canonical and deploy links cleanly while preserving byte-identical maintainer defaults.
4. **Automated CI guardrail (`tests/adopter-no-third-party.test.mjs`):** Enforce that `workers/linecheck-probe/` stays absent, adopter surfaces (`site/{deploy,linecheck,customizer,assets}/`, `templates/`, `scripts/deploy/`) contain zero third-party runtime URLs outside an explicit Microsoft/Azure/GitHub allowlist, and SWA configs and probe handlers preserve all security invariants.

### Consequences

- Good, because adopters never need a Cloudflare account or any third-party runtime dependency to self-host static portals, apply custom branding, or run the optional Linecheck probe.
- Good, because `avd-ops.dev` and `avd-ops.app` public demos remain undisturbed on their existing maintainer edge configuration.
- Bad, because optional SWA managed Functions share the subscription-wide Azure Functions Consumption free grant and SWA Free 100 GB/month outbound egress quota, requiring adopters to leave `SWA_ENABLE_LINECHECK_API` off on public apps unless fronted by WAF or rate limiting.
- Bad, because single-tenant Entra ID enforcement on hosted sites requires Azure Container Apps Easy Auth ([Adopt AVD Workbench (.app)](../getting-started/workbench-adopter-onboarding.md)) or SWA Standard (`$9/mo`) rather than SWA Free built-in AAD auth.

## More Information

Related decisions, onboarding guides, and automated CI checks enforcing the adopter Azure and GitHub-only boundary.

- Related hosting, shell, and domain decisions: [0005](0005-one-app-shell-for-every-page.md), [0018](0018-split-project-site-and-public-demo-domains.md), [0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [0032](0032-decouple-adopter-operations-from-github-actions.md), and [0054](0054-agent-readiness-for-avd-ops-sites.md).
- Related portal, privacy, and Linecheck docs: [0064](0064-federalavd-paste-back-deploy-stepper.md), [0070](0070-gdpr-and-eprivacy-compliance-baseline.md), [avd-linecheck](../repos/avd-linecheck.md), and [Adopt AVD Workbench (.app)](../getting-started/workbench-adopter-onboarding.md).
