---
title: "avd-linecheck"
summary: "Archived read-only: browser network check folded into avd-ops (site/linecheck/, ADR 0056, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-linecheck.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-linecheck.md
---

# avd-linecheck

Archived read-only ([ADR 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md), [ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the browser network check now lives directly in `avd-ops` (`site/linecheck/`).

Published at [avd-ops.app/linecheck/](https://avd-ops.app/linecheck/) (proxying `https://avd-ops.dev/linecheck/`), it measures HTTPS reachability, regional round-trip latency, serial jitter, cold connection setup time, and download sufficiency from the browser, then builds a scrubbed summary or JSON export a user can share with a helpdesk.

Under [Decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (Fold 1 pilot) and [Decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), the static app, workload packs, specification, scripts, and tests live directly in `avd-ops` (`site/linecheck/`, `apps/linecheck-spikes/`, `docs/linecheck-spec.md`, `scripts/linecheck/`, `tests/linecheck/`). The standalone repo is archived in `avd-archive`.

## What it does

It measures what a browser can honestly test from the user's network and names what it could not test.

- Ships workload packs for Azure Virtual Desktop in Commercial (`avd`) and US Government (`avd-gov`), Windows 365 in Commercial (`w365`) and US Government (`w365-gov`), Microsoft Teams VDI (`teams`), Microsoft 365 Core (`m365`), and a generic check (`generic`).
- Ranks Azure regions by browser HTTPS round-trip time, judges the target region against cited round-trip bands, and flags proxy, tunnel, TLS-inspection setup overhead, and inside-the-session vantage caveats.
- Exports a scrubbed helpdesk JSON result (with optional before-and-after comparison and pre-filled helpdesk link builder) and an assessment intake record (`avd-assess-user-network/v1`), plus text-first guided steps for client logs and Shortpath verification.

## How it fits

It reuses the shared portal engine and feeds client-network evidence into assessments and support tickets.

- Shares the portal engine (`core.js`, `bands.js`, `probe.js`, `redact.js`) and design system with [avd-inspect](avd-inspect.md) and [avd-toolkit](avd-toolkit.md) (`portals/`).
- Reads its pinned AVD endpoint map and round-trip threshold claims from `avd-toolkit/standards/`, and exports `network.client` intake records that an administrator can attach to an assessment.

## Read more in the repo

Active source and live portal are hosted directly from `avd-ops`.

- [Live network check portal](https://avd-ops.app/linecheck/)
- [Linecheck specification](https://github.com/avd-ops/avd-ops/blob/main/docs/linecheck-spec.md)
- [Archive snapshot in avd-archive](https://github.com/avd-ops/avd-archive)
