---
title: "0070. Establish GDPR and ePrivacy zero-tracking compliance baseline"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0070-gdpr-and-eprivacy-compliance-baseline.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0070-gdpr-and-eprivacy-compliance-baseline.md
---

# 0070. Establish GDPR and ePrivacy zero-tracking compliance baseline

Establish a zero-tracking, no-banner GDPR and ePrivacy baseline across avd-ops.dev and avd-ops.app, disable Workers observability, and remove Google Fonts everywhere.

## Context and Problem Statement

Public docs and demo portals previously left GDPR disclosures, Workers telemetry persistence, click-gating, and Google Fonts in artifacts misaligned with a zero-tracking posture.

- `avd-ops.dev` and `avd-ops.app` publish no dedicated GDPR/ePrivacy privacy notice covering controller identity, lawful bases, recipients, international transfers, retention criteria, or data-subject rights.
- Some client views previously triggered automatic third-party `api.github.com` fetches or persisted non-essential cache/setup keys (`avd-ops-checklist-cache`, `avd-ops-adopter-setup`) in `localStorage` on load without user action.
- `workers/app-router/wrangler.jsonc` did not explicitly disable Cloudflare Workers observability, logs, and traces persistence, and edge responses lacked HSTS, `Permissions-Policy`, and `frame-ancestors 'none'` hardening on HTML/Markdown/proxied routes.
- [Decision 0007](0007-starters-not-a-theme-repo.md) carved out Google Fonts CDN hosts inside `templates/artifact.html`, creating an avoidable external font CDN leak path that contradicts the zero-external-CDN posture of `avd-ops.dev`.

## Considered Options

Three options were weighed across ePrivacy compliance, operational telemetry, artifact portability, and maintenance overhead.

- **Option A -- Add a cookie/consent banner and keep telemetry:** Adds dark-pattern/banner friction and consent-state storage for a static research site that does not need analytics, cookies, or background API calls.
- **Option B -- Publish a privacy notice without changing runtime behavior:** Leaves auto-fetches, legacy `localStorage` writes, Workers log persistence, missing security headers, and the artifact Google Fonts carve-out unaddressed.
- **Option C (Chosen) -- Zero-tracking, no-banner compliance baseline:** Remove all non-essential client storage and auto-fetches, disable Workers observability, harden headers and SVG/CSS handling, remove Google Fonts everywhere (amending [Decision 0007](0007-starters-not-a-theme-repo.md)), and publish `site/privacy.html`.

## Decision Outcome

Chosen option: Option C -- enforce a verified zero-tracking, no-banner baseline across site chrome, Workers, client scripts, templates, and docs.

### 1. Privacy notice, lawful bases, and sole contact channel

Publish `site/privacy.html` (linked from `site/legal.html`, `scripts/site/shell.mjs` System nav and footer, `site/linecheck/`, `site/deploy/`, `workers/app-router` hub/customizer footers, and `scripts/site/build-agent-readiness.mjs`), with HTTP 301 redirects from `/privacy{,/,.html}` and `/legal{,/,.html}` on `avd-ops.app`:

- **Separated lawful bases:** GDPR Art. 6(1)(f) with explicit legitimate-interest rationale (Art. 13(1)(d)) covers transient edge/origin transport metadata for delivery, TLS security, and abuse/DDoS protection plus voluntary general inquiries; Art. 6(1)(c) covers handling statutory GDPR rights requests (Arts. 15--22).
- **Sole rights contact:** Direct GDPR rights requests strictly to the dedicated privacy role mailbox published in `site/privacy.html`. GitHub Private Vulnerability Reporting stays strictly for security bug reports, never as a GDPR rights fallback.
- **Narrow rule carve-out:** Repo rules permit that single dedicated role mailbox and official Cloudflare/GitHub privacy-policy links inside `site/privacy.html` only. Knowledge base files under `docs/knowledge/` continue to contain zero literal email addresses.
- **Art. 27 assessment:** Record that an EU/EEA representative is not designated under the Art. 27(2)(a) exception because processing is occasional, excludes Art. 9/10 data, and poses low risk; revisit if scope changes.
- **Independent controllers:** Adopters deploying open-source `avd-ops` scripts or templates into their own Azure tenants remain independent data controllers for their own environments.

### 2. No-banner, zero-tracking, and client-side hardening (DS v3.1.1)

Bump the design system version headers (`avd-ops.css`, `avd-ops-shell.css`, `avd-ops-portal.css`, `theme.js`) to `v3.1.1` and enforce zero non-essential cookies, beacons, or auto-triggered external requests:

- **Strictly six `localStorage` keys on `avd-ops`-owned pages:** `avd-ops-theme`, `avd-ops-devmode`, `avd-ops-adopter-theme`, `avd-ops-deploy-runin`, `avd-linecheck-pack`, and `avd-ops-checklist-ticks`, each written only on explicit user click/toggle and never transmitted to `avd-ops`. Legacy keys (`avd-ops-checklist-cache`, `avd-ops-adopter-setup`) are no longer written and are removed automatically if present.
- **Click-triggered third-party calls only:** Move `api.github.com` fetches on `metrics.html` and `checklist.html` strictly behind explicit user click handlers using `credentials: 'omit'` and `referrerPolicy: 'no-referrer'`, with in-memory-only caching/cooldowns and strict output URL/`full_name` validation.
- **Customizer, SVG, and `/deploy/` hygiene:** Remove raw `cfg.customCss` injection in `theme.js` (regenerate from validated tokens), enforce CSS escaping and strict SVG element/attribute allowlisting in `customizer-core.js` and MIME/extension checks in `customizer.js`, add `autocomplete="off"` on `/deploy/` admin credential inputs, and complete the best-effort `pagehide` in-memory/DOM wipe (explicitly documented as best-effort, not cryptographic erasure).
- **Zero Google Fonts everywhere (amending [Decision 0007](0007-starters-not-a-theme-repo.md)):** Remove the `FONTS` constant and all external Google Fonts `<link>` tags from `scripts/site/build-kit.mjs`, regenerate `templates/artifact.html` to use local/system fallback stacks, assert zero external font CDN hosts in `tests/kit.test.mjs`, and update repo instructions and `docs/design-system.md`.

### 3. Workers observability disabled, HTTP headers, and undeployed probe guardrails

Set explicit zero-telemetry defaults in `workers/app-router/wrangler.jsonc` (`observability.enabled: false`, `logs.enabled: false`, `logs.persist: false`, `traces.enabled: false`, `traces.persist: false`) and tighten HTTP response headers:

- **Observability tradeoff:** Disabling Workers Logs and Traces persistence gives up historical edge request telemetry and post-hoc debugging in exchange for zero app-side log storage. Any platform logs captured before disabling expire under Cloudflare's default retention window.
- **Response headers:** Apply `Strict-Transport-Security` (`max-age=31536000; includeSubDomains`) and `Permissions-Policy` (excluding `display-capture` so `/linecheck/` screen capture continues working), enforce strict CSP on `/`, `/customizer/`, Markdown, and 404/405 responses, and preserve-and-replace `frame-ancestors 'none'` on proxied `/linecheck/*`, `/benchmark/*`, and `/assets/*` responses.
- **Retired `workers/linecheck-probe` -> optional SWA managed Function:** `workers/linecheck-probe/` has been retired per [Decision 0080](0080-adopter-azure-github-only-boundary.md) and replaced by an optional zero-dependency Node 22 Azure Static Web Apps managed Function template under `templates/azure-static-pages/api/` (disabled by default unless `SWA_ENABLE_LINECHECK_API == 'true'`). Its `host.json` disables Application Insights live metrics, dependency tracking, performance counters, and console logging, while `shared/probe.js` emits `Referrer-Policy: no-referrer` and `Strict-Transport-Security: max-age=31536000` on every response and omits CORS headers by default.

### 4. Sibling proxied demo audit scope

The key-by-key `localStorage` inventory in `site/privacy.html` covers pages owned directly by `avd-ops` (`avd-ops.dev`, `avd-ops.app/`, `/customizer/`, `/deploy/`, `/linecheck/`). Proxied sibling demos sharing the `avd-ops.app` origin (`/workbench/*`, `/interrogate/*`, `/benchmark/*`) currently receive Worker `connect-src 'self'` CSP on `/workbench/*` and `/interrogate/*` and are tracked for a follow-up sibling privacy audit in their respective repositories.

### 5. Owner-actioned Cloudflare control-plane pre-merge prerequisites (Track 6)

Before merging or publishing live updates, the repository owner completes five control-plane checks using the Cloudflare dashboard (never committing account IDs, zone IDs, or personal forwarding addresses):

1. Configure Cloudflare Email Routing for the dedicated privacy role mailbox published in `site/privacy.html` so mail forwards to the owner's private inbox without exposing the destination address.
2. Confirm Cloudflare Web Analytics / RUM is disabled on `<docs-domain>` and `<app-domain>` so no automatic beacon script is injected.
3. Confirm Workers Logs, Traces, and persistence settings on `<app-router-worker>` match `observability.enabled = false` and allow any prior platform logs to age out under default retention.
4. Confirm edge TLS/HSTS settings and any bot-mitigation rules that may issue strictly necessary cookies (`__cf_bm`, `cf_clearance`) match the statements in `site/privacy.html`.
5. After merge, verify `https://avd-ops.dev/privacy.html` returns HTTP 200 and `https://avd-ops.app/privacy` returns HTTP 301 to `https://avd-ops.dev/privacy.html`.

## Consequences

Visitors receive transparent GDPR disclosures with zero non-essential cookies or auto-fetches, while operators trade persistent edge logs for reduced privacy exposure.

- **Good:** Eliminates external font CDN leaks everywhere, including copied Claude artifacts built from `templates/artifact.html`.
- **Good:** Removes unrequested `api.github.com` calls and non-essential `localStorage` writes on load without adding a cookie-consent banner.
- **Good:** Centralizes security headers, CSP `frame-ancestors 'none'`, redirects, and zero-observability configuration in the `avd-ops.app` router Worker.
- **Bad:** Debugging production Worker routing anomalies must rely on reproducible requests and local tests rather than persisted Workers Logs/Traces.
- **Bad:** Artifacts generated from `templates/artifact.html` fall back to system fonts when brand fonts are not installed locally.

## Falsifiers and Revisit Triggers

Concrete scope, platform, or sibling-demo changes that require revisiting the no-banner baseline, Art. 27 exemption, or zero-telemetry posture.

- Revisit the no-banner posture if any `avd-ops`-owned page introduces analytics, accounts, non-essential cookies, or server-side user data storage.
- Revisit the Art. 27(2)(a) assessment if processing becomes regular, high-risk, or involves Art. 9/10 data.
- Revisit the `localStorage` scope boundary as soon as sibling demos (`/workbench/*`, `/interrogate/*`, `/benchmark/*`) complete their follow-up privacy audits.

## More Information

Related architecture decisions covering issue forms, shared chrome, domain separation, agent readiness, the deploy stepper, and CAF privacy boundaries.

- Amends [0007](0007-starters-not-a-theme-repo.md) (removes the Google Fonts CDN carve-out from `templates/artifact.html`).
- Related governance, shell, and routing decisions: [0004](0004-submissions-are-github-issue-forms.md), [0005](0005-one-app-shell-for-every-page.md), [0018](0018-split-project-site-and-public-demo-domains.md), [0054](0054-agent-readiness-for-avd-ops-sites.md), and [0080](0080-adopter-azure-github-only-boundary.md).
- Related privacy-boundary and portal decisions: [0064](0064-federalavd-paste-back-deploy-stepper.md) and [0067](0067-caf-naming-tagging-and-governance-bindings.md).
