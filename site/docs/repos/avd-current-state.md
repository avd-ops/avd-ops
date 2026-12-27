---
title: "avd-current-state"
summary: "What is there now: read-only PowerShell that collects an AVD environment across all five control planes, validates it and writes redacted C11 facts"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-current-state.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-current-state.md
---

# avd-current-state

What is in an estate right now, read-only: the collector and the validator across all five control planes.

Read-only PowerShell that answers what is in an AVD environment today across Azure, Entra ID, Intune, Microsoft 365 and Power Platform, whether an estate is ready for a deployment, and whether the deployment landed correctly ([decision 0010](../decisions/0010-expand-assess-and-current-state-across-five-control-planes.md)).

> **Portal note:** This repo owns the standalone **`/interrogate/`** header tab and remains upstream source for the **`/workbench/assess/`** paste-back portal and read-only **`/workbench/status/`** estate dashboard (permanent `301` from `/assess/` and `/status/`). The standards, methods, and shared contracts they score against live in [avd-assess](avd-assess.md) (published at `avd-ops.dev/standards/`).

The repo is the source of truth: [avd-ops/avd-current-state](https://github.com/avd-ops/avd-current-state). This page says where it fits.

## What it does

It collects evidence, checks a deployment before and after across selected control planes, and never changes anything.

- The collector builds a portable evidence package of the AVD workload and the five control planes (`azure`, `entra`, `intune`, `m365` and `power-platform`), degrading gracefully to `unknown` for any plane skipped or unconsented.
- The validator runs preflight and post-deployment checks across `-Planes` and writes a pass/fail report, optionally reading the stage handoff manifests (`entra-manifest.json`, `intune-manifest.json`, `m365-manifest.json`, `azure-outputs.json`, `power-platform-manifest.json`).
- Only `GET`, `Get-` and `Test-` calls with zero write scopes, pinned in `rebuild/scope.json` and guarded in CI. Nothing is created, changed or deleted.
- The facts script turns packages into one redacted snapshot (contract C11) with plane-scoped namespaces (`c11.entra.*`, `c11.intune.*`, `c11.m365.*`, `c11.powerPlatform.*` and Azure paths): counts, public values and pseudonyms, no names or IDs, and `-StatusReport` emits a redacted five-plane Markdown and single-file offline HTML estate status dashboard.
- Under [decision 0036](../decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) and [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), the [any-estate current-state spec](https://github.com/avd-ops/avd-ops/blob/main/docs/any-estate-current-state-spec.md) is **unblocked** to expand collection, `C11` fingerprinting, validation, and drift detection to any Azure AVD or VDI deployment (including Citrix, Nerdio, Omnissa, Login VSI / Login Enterprise, Parallels, and released Liquidware tools) and remove remaining `avdlz-*` / `vdpool-` coupling.
- Under [decision 0051](../decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md), it serves as the universal read-only documentation layer over both `avd-landing-zone` and [Azure/FederalAVD](https://github.com/Azure/FederalAVD) estates, adding provenance footers, `Report Complete` trailers, opt-in `-Log` transcripts, and `FederalAVD` resource discovery.

## How it fits

Its redacted facts feed the brain, and its validator and assessment portal check the five-plane landing zone.

- Its C11 facts feed [avd-second-brain](avd-second-brain.md); avd-swarm sees them only as cited evidence from the brain.
- The validator checks a [avd-landing-zone](avd-landing-zone.md) deployment before and after across [avd-entra](avd-landing-zone.md), [avd-intune](avd-landing-zone.md), [avd-m365](avd-landing-zone.md), [avd-azure](avd-landing-zone.md) and [avd-power-platform](avd-landing-zone.md), and the assessment portal (`https://avd-ops.app/workbench/assess/`) and estate status dashboard (`https://avd-ops.app/workbench/status/`) render five-plane posture, as-is diagrams (exportable as SVG, Mermaid `.mmd` and Draw.io `.drawio`) and plane-grouped C24 remediation plans.
- Under [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md) (Eligible #2 Hybrid Split, PR 4b cutover `2026-12-27`), `avd-current-state` retains upstream ownership of `site/portal/`, `site/status/`, `site/assets/portal-theme.js`, and the `avdcs-portal-state/v1` and `avd-status-bundle/v1` schemas, while `/assess*` and `/status*` permanently `301`-redirect to `/workbench/assess*` and `/workbench/status*` under HTTP `DEPLOY_CSP` (`form-action 'none'`). `avd-current-state`'s standalone `/interrogate/` portal holds the repo's header switcher tab. Bare `avd-ops.github.io` origins emit no HTTP CSP and no `frame-ancestors`, so canonical operator access uses header-enforcing `avd-ops.app`, loopback `buddy/server.py`, or operator-hosted Azure Static Web Apps.

## Read more in the repo

The repo has the full detail. Start here:

- [README and quick start](https://github.com/avd-ops/avd-current-state/blob/main/README.md)
- [Interrogate portal](https://avd-ops.app/interrogate/)
- [Estate status dashboard](https://avd-ops.app/workbench/status/)
- [Assessment portal](https://avd-ops.app/workbench/assess/)
