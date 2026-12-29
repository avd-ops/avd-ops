---
title: "avd-linecheck"
summary: "End-user browser network check: measures reachability, regional latency, jitter, setup overhead and download sufficiency from the user's device with zero sign-in"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-linecheck.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-linecheck.md
---

# avd-linecheck

A one-button browser network check for people who work on a virtual desktop, running entirely on the user's device with no sign-in or server.

Published at [avd-ops.app/linecheck/](https://avd-ops.app/linecheck/) (proxying `https://avd-ops.dev/linecheck/`), it measures HTTPS reachability, regional round-trip latency, serial jitter, cold connection setup time and download sufficiency from the browser, then builds a scrubbed summary or JSON export a user can share with a helpdesk.

Under [Decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (Fold 1 pilot), the static app, workload packs, specification, scripts, and tests now live directly in `avd-ops` (`site/linecheck/`, `apps/linecheck-spikes/`, `docs/linecheck-spec.md`, `scripts/linecheck/`, `tests/linecheck/`). Per [Decision 0080](../decisions/0080-adopter-azure-github-only-boundary.md), the retired `workers/linecheck-probe/` Worker is replaced by an optional Azure Static Web Apps managed Function template in `templates/azure-static-pages/api/` (off by default). The standalone repository [avd-ops/avd-linecheck](https://github.com/avd-ops/avd-linecheck) is slated for read-only archival after live verification on `https://avd-ops.app/linecheck/`.

## What it does

It measures what a browser can honestly test from the user's network and names what it could not test.

- Ships workload packs for Azure Virtual Desktop in Commercial (`avd`) and US Government (`avd-gov`), Windows 365 in Commercial (`w365`) and US Government (`w365-gov`), Microsoft Teams VDI (`teams`), Microsoft 365 Core (`m365`), and a generic check (`generic`).
- Ranks Azure regions by browser HTTPS round-trip time, judges the target region against cited round-trip bands, and flags proxy, tunnel, TLS-inspection setup overhead and inside-the-session vantage caveats.
- Exports a scrubbed helpdesk JSON result (with optional before-and-after comparison and pre-filled helpdesk link builder) and an assessment intake record (`avd-assess-user-network/v1`), plus text-first guided steps for client logs and Shortpath verification.

## How it fits

It reuses the shared portal engine and feeds client-network evidence into assessments and support tickets.

- Shares the portal engine (`core.js`, `bands.js`, `probe.js`, `redact.js`) and design system with the [avd-landing-zone](avd-landing-zone.md) and [avd-current-state](avd-current-state.md) portals.
- Reads its pinned AVD endpoint map and round-trip threshold claims from [avd-assess](avd-assess.md), and exports `network.client` intake records that an administrator can attach to an assessment.

## Read more in the repo

The repo has the full detail. Start here:

- [Live network check portal](https://avd-ops.app/linecheck/)
- [README and quick start](https://github.com/avd-ops/avd-linecheck/blob/main/README.md)
- [Design specification](https://github.com/avd-ops/avd-linecheck/blob/main/docs/spec.md)
