---
title: "0018. Split project site (avd-ops.dev) and public demo hub (avd-ops.app)"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0018-split-project-site-and-public-demo-domains.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0018-split-project-site-and-public-demo-domains.md
---

# 0018. Split project site (avd-ops.dev) and public demo hub (avd-ops.app)

`avd-ops.dev` is the project site and documentation, while `avd-ops.app` is the unified public demo hub powered by a Cloudflare Worker.

## Context and Problem Statement

The family's interactive portals were spread across five `*.avd-ops.dev` subdomains and a raw GitHub Pages URL.

Visitors evaluating the toolkit expect a clear boundary between project documentation and the interactive demo, and a single entry point for the browser portals rather than five subdomains. Where should the public demo live, and how should it relate to the existing repo-hosted portals?

## Considered Options

Three options were weighed:

- Route `avd-ops.app/*` through a Cloudflare Worker to the existing repo-hosted GitHub Pages portals, keeping `avd-ops.dev` for the project site and docs
- Move all portal subdomains to `*.avd-ops.app` (`deploy.avd-ops.app`, `assess.avd-ops.app`, etc.)
- Build a separate demo application in a new repository and duplicate the portal code

## Decision Outcome

Chosen option: "Route `avd-ops.app/*` through a Cloudflare Worker to the existing repo-hosted GitHub Pages portals, keeping `avd-ops.dev` for the project site and docs".

Why: each repo keeps ownership of its own portal code (`avd-landing-zone`, `avd-current-state`, `avd-migrate`, `avd-benchmark`, `avd-linecheck`) per [decision 0002](0002-avd-ops-is-the-front-door.md), while `avd-ops.app` presents one unified demo hub (`/`, `/deploy/`, `/assess/`, `/migrate/`, `/status/`, `/benchmark/`, `/linecheck/`) backed by static Contoso-style sample data with zero auth, zero backend state, and zero Azure spend.

### Consequences

- Good, because `avd-ops.dev` stays strictly static documentation and governance on GitHub Pages, while `avd-ops.app` gives visitors one URL for every interactive demo.
- Good, because shared `/assets/*` on `avd-ops.app` proxy cleanly to `https://avd-ops.dev/assets/*`, keeping the design system in one place ([decision 0005](0005-one-app-shell-for-every-page.md)).
- Bad, because the `avd-ops.app` Cloudflare Worker (`workers/app-router/`) must be deployed and bound to the `avd-ops.app` zone before the new switcher links resolve live.

## More Information

Canonical portal URLs and the Cloudflare Worker router live in this repository.

- [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json) defines the canonical portal URLs (`https://avd-ops.app/...`) consumed by `scripts/site/shell.mjs`.
- `workers/app-router/` contains the Cloudflare Worker source, `wrangler.jsonc`, and unit tests.
- **Amendment ([Decision 0064](0064-federalavd-paste-back-deploy-stepper.md), 2026-12-23):** `/deploy/` now proxies canonical `https://avd-ops.dev/deploy/` (the standalone zero-credential, zero-network `Azure/FederalAVD` paste-back deployment stepper in `site/deploy/`) with HTTP CSP Level 3 (`connect-src 'none'`, `frame-ancestors 'none'`, `style-src 'self'`, `script-src 'self'`) and `Referrer-Policy: no-referrer` enforced by `workers/app-router/src/index.mjs`, while linking visibly to the legacy maintenance-mode `avd-landing-zone` portal.
- **Amendment (PR 4b Workbench Cutover, 2026-12-27):** Following [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md) and [Decision 0055](0055-avd-workbench-single-pane-of-glass.md), `/assistant/*`, `/deploy/*`, `/assess/*`, and `/status/*` promoted from `302` soak to permanent `301` redirects into `/workbench/*`, `/workbench/deploy/*`, `/workbench/assess/*`, and `/workbench/status/*` under exact HTTP `DEPLOY_CSP` (`form-action 'none'`), `Permissions-Policy`, `Referrer-Policy: no-referrer`, and pre-routing raw-URL percent-encoding `HTTP 400` canonicalization in `workers/app-router/`, with CSP-preserving rollback (`isZoneAPath`) intact. The top switcher consolidated to 5 tabs (`Docs | Workbench | Interrogate | Benchmark | Blog`), keeping `avd-current-state`'s standalone `/interrogate/` portal surfaced while ADR 0065 remains `proposed`. Bare `avd-ops.github.io` origins emit no HTTP CSP and no `frame-ancestors`, so canonical operator access uses header-enforcing `avd-ops.app`, loopback `buddy/server.py`, or operator SWA.
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (splits Zone B onto `workbench.avd-ops.app`, retains Zone A `/intake/` (Design Intake) and `/benchmark/` on `avd-ops.app`, and consolidates collector/toolkit repos into `avd-inspect` and `avd-toolkit`).

## Implementation Lessons

Completing the move across all seven proxied portals surfaced four operational requirements:

- **Routing is only half the move:** Upstream portals keep their own hardcoded `<nav class="switcher">`, in-page cross-links (`linecheck`, `assistant`), and hostname checks (`avd-swarm`'s `buddy/app/app.js` static simulation gate). Each repo's portal HTML and scripts must be updated alongside `workers/app-router/` so navigation does not bounce back to retired `*.avd-ops.dev` subdomains or `avd-ops.github.io`.
- **Every proxied repo needs GitHub Pages enabled and a `pages.yml` workflow:** Adding a route to `workers/app-router/src/routes.mjs` returns a GitHub Pages `404` (`avd-migrate`, `avd-benchmark`) until the upstream repo enables Pages (`build_type=workflow`) and publishes `site/` via `.github/workflows/pages.yml`.
- **Deleting `site/CNAME` does not clear GitHub Pages `cname`:** Actions-based Pages deployments store the custom domain in repository settings (`PUT /repos/{owner}/{repo}/pages` with `cname=""`), so `avd-ops.github.io/...` continues 301-redirecting to the old subdomain until cleared via the Pages API and removed from Cloudflare DNS.
- **Audit shell parity across every portal together:** Comparing all portals against `scripts/site/shell.mjs` in one pass caught missing switcher tabs (`Migrate` and `Status` on `deploy`; `Migrate` on `assess` and `status`), a missing `<header class="bar">` (`migrate`), and duplicate `.warn` banners below the header (`status`, `migrate`).
